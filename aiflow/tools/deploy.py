"""deploy 工具（契约 §8 阶段 1 + 阶段 7 扩展）。

位置：aiflow/tools/deploy.py —— deploy 派发器。
依赖：aiflow.core.profile、aiflow.core.registry、aiflow.core.result。
被依赖：cli.py、mcp_server.py。

阶段 7 新增：
  - deploy 按 profile.deploy.adapter 从 registry 拿 adapter
  - adapter 新增只需 tools/deploy_<name>.py 文件，不改本文件
  - 具体 adapter 示例见 deploy_keil.py（MCU flash 烧写）

deploy.adapter 与 host 派发的关系：
  - deploy.adapter  决定"用哪个 deploy adapter"（ssh/keil/jlink/openocd/stlink/platformio）
  - deploy.host     非空 → SshHost（远程 SSH 部署）
  - deploy.host     空   → LocalHost（本机部署，含 MCU 本机烧写）
  - 二者互不干扰：keil + 空 host = LocalHost + keil adapter
"""
from __future__ import annotations

import importlib
import time
from abc import ABC, abstractmethod
from typing import Any

from aiflow.core import registry
from aiflow.core.profile import load_profile
from aiflow.core.result import ToolResult, make_failure


class DeployAdapter(ABC):
    """所有 deploy adapter 的基类。

    子类必须实现 deploy()，签名统一为 (profile, *, rebuild, timeout) -> ToolResult。
    注册方式：
        @registry.register_adapter("deploy", "<name>", description="...")
        class MyAdapter(DeployAdapter): ...

    W4-3 契约：actions/required_fields 进入 capability descriptor；
    validate() 返回 deploy 侧缺失字段（点路径）。
    """

    name: str = "abstract"
    actions: tuple[str, ...] = ("detect", "validate", "deploy")
    required_fields: dict[str, tuple[str, ...]] = {}
    # P2-4：artifact 语义统一。支持的 adapter 把显式 artifact 当作部署源覆盖；
    # 不支持的 adapter 必须明确失败，不能静默忽略。
    artifact_supported: bool = True

    def artifact_override_error(
        self, artifact: str | None, tool_name: str
    ) -> ToolResult | None:
        if not artifact or self.artifact_supported:
            return None
        return make_failure(
            tool_name,
            errors=[{
                "type": "env",
                "message": (
                    f"deploy adapter '{self.name}' does not support "
                    "artifact override"
                ),
            }],
            next_actions=[
                "omit artifact (use the adapter's profile/build settings), "
                "or choose an adapter that accepts an artifact path",
            ],
        )

    @classmethod
    def detect(cls, profile: Any) -> bool:
        return not cls.validate(profile)

    @classmethod
    def validate(cls, profile: Any) -> list[str]:
        missing: list[str] = []
        for name in cls.required_fields.get("deploy", ()):
            if not str(getattr(profile.deploy, name, "") or "").strip():
                missing.append(f"deploy.{name}")
        return missing

    @abstractmethod
    def deploy(
        self, profile: Any, *,
        rebuild: bool = True, timeout: int = 600,
        artifact: str | None = None,
    ) -> ToolResult:
        ...


def _ensure_adapter_loaded(adapter_name: str) -> None:
    """尝试 import aiflow.tools.deploy_<name> 触发注册。找不到静默忽略。"""
    try:
        importlib.import_module(f"aiflow.tools.deploy_{adapter_name}")
    except ModuleNotFoundError:
        pass


def deploy(
    profile_path: str,
    *,
    rebuild: bool = True,
    timeout: int = 600,
    artifact: str | None = None,
    preflight: bool = False,
) -> ToolResult:
    """根据 profile.deploy.adapter 派发到对应 adapter。

    rebuild=True: 先 build 再 flash（一步到位）
    rebuild=False: 只 flash（调试场景，改硬件配置不重编）
    """
    t0 = time.monotonic()
    tool_name = "deploy"

    try:
        prof = load_profile(profile_path)
    except Exception as e:
        return make_failure(
            tool_name,
            errors=[{"type": "env", "message": str(e)}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    adapter_name = (prof.deploy.adapter or "").strip()
    if not adapter_name:
        return make_failure(
            tool_name,
            errors=[{
                "type": "env",
                "message": "no deploy adapter configured (profile.deploy.adapter is empty)",
            }],
            next_actions=[
                "add a deploy section with adapter (ssh / jlink / keil / openocd / stlink / platformio)",
                "or omit deploy entirely if this project has no deploy closure",
            ],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    _ensure_adapter_loaded(adapter_name)

    try:
        cls = registry.resolve_adapter("deploy", adapter_name)
    except registry.AdapterNotFoundError as e:
        return make_failure(
            tool_name,
            errors=[{"type": "env", "message": str(e)}],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    if preflight:
        if adapter_name == "ssh":
            from aiflow.tools.deploy_ssh import preflight_ssh
            result = preflight_ssh(prof, artifact=artifact, timeout=min(timeout, 60))
            result.duration_ms = int((time.monotonic() - t0) * 1000)
            return result
        return make_failure(
            tool_name,
            errors=[{"type": "env", "message": f"preflight is not supported by adapter {adapter_name!r}"}],
            next_actions=["use the adapter's own validate/detect, or run deploy without --preflight"],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    instance = cls()
    if not isinstance(instance, DeployAdapter):
        return make_failure(
            tool_name,
            errors=[{
                "type": "env",
                "message": f"adapter {adapter_name} does not subclass DeployAdapter",
            }],
            duration_ms=int((time.monotonic() - t0) * 1000),
        )

    result = instance.deploy(prof, rebuild=rebuild, timeout=timeout, artifact=artifact)
    result.duration_ms = int((time.monotonic() - t0) * 1000)
    if result.tool_name != tool_name:
        result.tool_name = tool_name
    return result


def list_deploy_adapters() -> list[str]:
    """返回所有已注册的 deploy adapter 名。"""
    return registry.list_adapters("deploy")
