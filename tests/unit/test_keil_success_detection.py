"""P1-16 红阶段：KeilAdapter 成功判定不被旧日志误导。

对应审计结论 Z / R6-3：`log_path` 构建前不删除，`_ZERO_ERRORS_RE` 只搜日志文本、
不验证日志是否本次生成。增量构建（axf_updated 为空）时 `success` 退化为信任
`returncode==0` + 旧日志残留的 `0 Error(s)`，会误判成功。

修复方向：`build()` 在调 `_invoke_uv4` 之前删除旧日志；UV4 没写新日志时
`log_text=""`，`has_zero_errors=False`，不再误判。

对应 docs/HISTORY/TESTING_2026-11-30.md T-5.6。
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from aiflow.tools.build_keil import KeilAdapter


def _profile(root, uv4_path: str, project: str):
    return SimpleNamespace(
        root=str(root),
        raw={"build": {"adapter": "keil", "keil": {"uv4_path": uv4_path, "project": project}}},
    )


def _make_proj(tmp_path):
    p = tmp_path / "demo.uvprojx"
    p.write_text(
        '<?xml version="1.0"?>\n'
        "<Project>\n"
        "  <Targets>\n"
        "    <Target><TargetName>Gateway</TargetName></Target>\n"
        "  </Targets>\n"
        "</Project>\n",
        encoding="utf-8",
    )
    return p


# ---------------------------------------------------------------------------
# 红：旧日志残留，UV4 本次不写日志 -> 不能误判成功
# ---------------------------------------------------------------------------

def test_stale_log_not_trusted(tmp_path):
    """上次日志残留 `0 Error(s)`，本次 UV4 不写日志 -> 必须失败。

    当前实现会读到旧日志 -> has_zero_errors=True -> returncode==0 -> 误判成功。
    """
    proj = _make_proj(tmp_path)
    objects = proj.parent / "Objects"
    objects.mkdir()
    stale = objects / "build_Gateway.log"
    stale.write_text('"demo.axf" - 0 Error(s), 0 Warning(s).\n', encoding="utf-8")

    def fake_run(argv, **kw):
        # 模拟 UV4 没写日志（工程配置错误、没实际编译）
        return MagicMock(returncode=0, stdout="", stderr="")

    with patch("subprocess.run", side_effect=fake_run):
        r = KeilAdapter().build(_profile(tmp_path, "E:/fake/UV4.exe", str(proj)))

    assert not r.ok, "旧日志残留不应被当作本次构建成功"


def test_old_log_deleted_before_invoke(tmp_path):
    """调 UV4 之前旧日志必须已被删除（构建前删旧日志的硬断言）。"""
    proj = _make_proj(tmp_path)
    objects = proj.parent / "Objects"
    objects.mkdir()
    stale = objects / "build_Gateway.log"
    stale.write_text("0 Error(s)\n", encoding="utf-8")

    seen_exists: list[bool] = []

    def fake_run(argv, **kw):
        seen_exists.append(stale.exists())
        return MagicMock(returncode=0, stdout="", stderr="")

    with patch("subprocess.run", side_effect=fake_run):
        KeilAdapter().build(_profile(tmp_path, "E:/fake/UV4.exe", str(proj)))

    assert seen_exists == [False], (
        f"旧日志应在调 UV4 前被删除，实际调用时存在={seen_exists}"
    )


# ---------------------------------------------------------------------------
# 保护性：UV4 写本次日志 -> 正常成功；完全无日志 -> 失败
# ---------------------------------------------------------------------------

def test_fresh_log_trusted(tmp_path):
    """UV4 本次写了 `0 Error(s)` 日志 -> 成功（保护性，行为不变）。"""
    proj = _make_proj(tmp_path)
    objects = proj.parent / "Objects"
    objects.mkdir()
    log = objects / "build_Gateway.log"

    def fake_run(argv, **kw):
        log.write_text('"demo.axf" - 0 Error(s), 0 Warning(s).\n', encoding="utf-8")
        return MagicMock(returncode=0, stdout="", stderr="")

    with patch("subprocess.run", side_effect=fake_run):
        r = KeilAdapter().build(_profile(tmp_path, "E:/fake/UV4.exe", str(proj)))

    assert r.ok
    assert r.data["adapter"] == "keil"
    assert r.data["target"] == "Gateway"


def test_no_log_fails(tmp_path):
    """UV4 完全没写日志 -> 失败（保护性，当前已正确）。"""
    proj = _make_proj(tmp_path)
    objects = proj.parent / "Objects"
    objects.mkdir()

    def fake_run(argv, **kw):
        return MagicMock(returncode=0, stdout="", stderr="")

    with patch("subprocess.run", side_effect=fake_run):
        r = KeilAdapter().build(_profile(tmp_path, "E:/fake/UV4.exe", str(proj)))

    assert not r.ok
