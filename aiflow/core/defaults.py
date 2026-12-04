"""用户级默认路径（~/.aiflow/defaults.yaml）。

背景：持久工作集（vault + data）经常不在工具目录下。真实使用测试发现
CLI/MCP 默认落到 `TOOL_ROOT/vault` 与 `TOOL_ROOT/data`，用户必须每次传
`--vault-root/--data-root`，MCP 还会把知识落点漂到工具目录。

解析优先级（高 → 低）：
1. 环境变量 `AIFLOW_VAULT_ROOT` / `AIFLOW_DATA_DIR`
2. `~/.aiflow/defaults.yaml`（可用 `AIFLOW_HOME` 覆盖目录）
3. 工具目录 `TOOL_ROOT/vault`、`TOOL_ROOT/data`

只做路径解析与原子写入；不写项目目录。
"""
from __future__ import annotations

import os
from pathlib import Path

import yaml

# 与 aiflow/core/paths.py 的 TOOL_ROOT 保持一致（parents[2] = 仓库/运行时根）。
TOOL_ROOT = Path(__file__).resolve().parents[2]
DEFAULTS_FILE = "defaults.yaml"


def aiflow_home() -> Path:
    """用户配置目录：AIFLOW_HOME 优先，否则 ~/.aiflow。"""
    env = os.environ.get("AIFLOW_HOME")
    return Path(env).expanduser().resolve() if env else (Path.home() / ".aiflow")


def defaults_path() -> Path:
    return aiflow_home() / DEFAULTS_FILE


def load_defaults() -> dict[str, str]:
    """读取 defaults.yaml；坏文件/缺字段返回空 dict。"""
    path = defaults_path()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, str] = {}
    for key in ("vault_root", "data_root"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            out[key] = str(Path(value).expanduser().resolve())
    return out


def resolve_vault_root() -> Path:
    env = os.environ.get("AIFLOW_VAULT_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    configured = load_defaults().get("vault_root")
    if configured:
        return Path(configured)
    return TOOL_ROOT / "vault"


def resolve_data_root() -> Path:
    env = os.environ.get("AIFLOW_DATA_DIR")
    if env:
        return Path(env).expanduser().resolve()
    configured = load_defaults().get("data_root")
    if configured:
        return Path(configured)
    return TOOL_ROOT / "data"


def write_defaults(
    vault_root: str | Path,
    data_root: str | Path | None = None,
    *,
    dry_run: bool = False,
) -> dict:
    """写入 defaults.yaml（原子替换）；dry_run 只返回计划。"""
    vault = Path(vault_root).expanduser().resolve()
    payload: dict[str, str] = {"vault_root": str(vault)}
    if data_root is not None:
        payload["data_root"] = str(Path(data_root).expanduser().resolve())

    path = defaults_path()
    result = {
        "path": str(path),
        "content": payload,
        "dry_run": bool(dry_run),
        "written": False,
    }
    if dry_run:
        return result

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        yaml.safe_dump(payload, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    os.replace(tmp, path)
    result["written"] = True
    return result


def workspace_defaults(workspace: str | Path) -> tuple[Path, Path]:
    """把“持久工作集”展开成 (vault_root, data_root)：<workspace>/vault、<workspace>/data。"""
    root = Path(workspace).expanduser().resolve()
    return root / "vault", root / "data"


def _load_raw_defaults() -> dict:
    path = defaults_path()
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _url_list(value: object) -> list[str]:
    items: list[str] = []
    if isinstance(value, str):
        items = value.replace(",", " ").split()
    elif isinstance(value, (list, tuple)):
        for item in value:
            if isinstance(item, str):
                items.extend(item.replace(",", " ").split())
    out: list[str] = []
    for item in items:
        url = item.strip()
        if url and url not in out:
            out.append(url)
    return out


def rag_url_settings() -> dict[str, str]:
    """读取 defaults.yaml 的 rag.addon_url / rag.model_url（只读候选项）。"""
    raw = _load_raw_defaults()
    rag = raw.get("rag") if isinstance(raw.get("rag"), dict) else {}
    out: dict[str, str] = {}
    for key in ("addon_url", "model_url"):
        value = rag.get(key)
        if isinstance(value, str) and value.strip():
            out[key] = value.strip()
    return out


def rag_fallback_urls() -> dict[str, list[str]]:
    """读取 defaults.yaml 的 rag.addon_fallback_urls / rag.model_fallback_urls。"""
    raw = _load_raw_defaults()
    rag = raw.get("rag") if isinstance(raw.get("rag"), dict) else {}
    out: dict[str, list[str]] = {}
    for key in ("addon_fallback_urls", "model_fallback_urls"):
        urls = _url_list(rag.get(key))
        if urls:
            out[key] = urls
    return out


def ui_settings() -> dict[str, int | bool]:
    """读取 defaults.yaml 的 ui.autostart / ui.port（只读候选项）。"""
    path = defaults_path()
    raw: dict = {}
    if path.is_file():
        try:
            loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            if isinstance(loaded, dict):
                raw = loaded
        except (OSError, yaml.YAMLError):
            raw = {}
    ui = raw.get("ui") if isinstance(raw.get("ui"), dict) else {}
    try:
        port = int(ui.get("port") or 8766)
    except (TypeError, ValueError):
        port = 8766
    return {"autostart": bool(ui.get("autostart")), "port": port}


def set_ui_autostart(
    enabled: bool,
    *,
    port: int | None = None,
    dry_run: bool = False,
) -> dict:
    """写入/更新 defaults.yaml 的 ui.autostart / ui.port，保留其他字段。"""
    path = defaults_path()
    raw: dict = {}
    if path.is_file():
        try:
            loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            if isinstance(loaded, dict):
                raw = loaded
        except (OSError, yaml.YAMLError):
            raw = {}
    ui = raw.get("ui") if isinstance(raw.get("ui"), dict) else {}
    ui["autostart"] = bool(enabled)
    if port is not None:
        ui["port"] = int(port)
    raw["ui"] = ui
    result = {"path": str(path), "content": raw, "dry_run": bool(dry_run), "written": False}
    if dry_run:
        return result
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(yaml.safe_dump(raw, allow_unicode=True, sort_keys=False), encoding="utf-8")
    os.replace(tmp, path)
    result["written"] = True
    return result