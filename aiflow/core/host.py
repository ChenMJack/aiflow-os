"""Host 抽象（契约 §7.2 / §9）。

位置：aiflow/core/host.py —— local / ssh / win 三种执行环境的统一接口。
依赖：aiflow.core.result（make_not_implemented）。
被依赖：阶段 1 起的 tools/*（ssh_run / scp_put / build 等通过 Host 执行）。

阶段 0 范围：
  - Host 抽象接口（ABC）定义
  - LocalHost / SshHost / WinHost 三个 dataclass 空壳
  - get_host(profile) 返回 not_implemented
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from aiflow.core.result import ToolResult, make_not_implemented


class Host(ABC):
    """执行环境的抽象。阶段 1 起 tools/* 统一通过 Host 调用。"""

    @abstractmethod
    def run(self, argv: list[str], **kwargs: Any) -> ToolResult:
        ...

    @abstractmethod
    def put(self, src: str, dst: str) -> ToolResult:
        ...

    @abstractmethod
    def get(self, src: str, dst: str) -> ToolResult:
        ...


@dataclass
class LocalHost(Host):
    """本机执行。阶段 1 补。"""
    name: str = "local"

    def run(self, argv: list[str], **kwargs: Any) -> ToolResult:
        return make_not_implemented("host.run", message="LocalHost.run — stage 1")

    def put(self, src: str, dst: str) -> ToolResult:
        return make_not_implemented("host.put", message="LocalHost.put — stage 1")

    def get(self, src: str, dst: str) -> ToolResult:
        return make_not_implemented("host.get", message="LocalHost.get — stage 1")


@dataclass
class SshHost(Host):
    """通过 SSH 到目标板/构建服务器。阶段 1 补。"""
    host: str
    user: str
    port: int = 22
    name: str = "ssh"

    def run(self, argv: list[str], **kwargs: Any) -> ToolResult:
        return make_not_implemented("host.run", message="SshHost.run — stage 1")

    def put(self, src: str, dst: str) -> ToolResult:
        return make_not_implemented("host.put", message="SshHost.put — stage 1")

    def get(self, src: str, dst: str) -> ToolResult:
        return make_not_implemented("host.get", message="SshHost.get — stage 1")


@dataclass
class WinHost(Host):
    """Windows PC 侧执行（MCU 阶段 7）。"""
    name: str = "win"

    def run(self, argv: list[str], **kwargs: Any) -> ToolResult:
        return make_not_implemented("host.run", message="WinHost.run — stage 7")

    def put(self, src: str, dst: str) -> ToolResult:
        return make_not_implemented("host.put", message="WinHost.put — stage 7")

    def get(self, src: str, dst: str) -> ToolResult:
        return make_not_implemented("host.get", message="WinHost.get — stage 7")


def get_host(profile: dict[str, Any] | None = None) -> ToolResult:
    """根据 profile 返回对应的 Host 实例。阶段 1 补。"""
    return make_not_implemented("get_host", message="get_host — stage 1")
