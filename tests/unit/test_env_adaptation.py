"""环境适配测试：时间展示转本地时区、doctor 环境画像。"""
from __future__ import annotations

from datetime import datetime

from aiflow.core.summary import _fmt_time
from aiflow.doctor.checks import run_doctor


# ---------- _fmt_time ----------

def test_fmt_time_converts_to_local_preserving_instant():
    iso = "2026-11-06T06:04:02+00:00"
    out = _fmt_time(iso)
    # 不再原样带 ISO 的 T 分隔符和 +00:00 后缀（注意 CST 缩写本身含 T，不能笼统判 T）
    assert "T06:04:02" not in out
    assert "+00:00" not in out
    # 解析出的本地时间，显式标注本地时区后应等于原 UTC 时刻（时区无关断言）
    local_tz = datetime.now().astimezone().tzinfo
    dt = datetime.strptime(out[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=local_tz)
    assert dt == datetime.fromisoformat(iso)


def test_fmt_time_none():
    assert _fmt_time(None) == "-"


def test_fmt_time_bad_format_returns_raw_no_crash():
    out = _fmt_time("not-a-time")
    assert out == "not-a-time"


def test_fmt_time_bad_tz_suffix_no_crash():
    # astimezone 在某些极端输入下可能抛 OSError，确保不崩
    out = _fmt_time("2026-11-06T06:04:02+99:99")
    assert isinstance(out, str) and out


# ---------- doctor 环境画像 ----------

def test_doctor_env_profile_present():
    r = run_doctor()
    names = {i["name"] for i in r.to_dict()["items"]}
    assert {"env_timezone", "env_locale", "env_shell", "env_encoding"} <= names


def test_doctor_env_items_are_record_not_judge():
    """环境画像是 info（记录特征），不参与 ok 判定（P2-8）。"""
    r = run_doctor()
    env_items = [i for i in r.to_dict()["items"] if i["name"].startswith("env_")]
    assert env_items
    assert all(i["status"] == "info" for i in env_items)
