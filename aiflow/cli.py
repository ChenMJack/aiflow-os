"""CLI 入口（§1.3 双入口之一）。

位置：aiflow/cli.py —— 终端入口，与 MCP 入口共用 tools/ 与 core/。
依赖：aiflow.tools.ping、标准库 importlib.metadata；延迟依赖 aiflow.mcp_server。
被依赖：pyproject.toml 的 [project.scripts]（aiflow = "aiflow.cli:main"）。

与 mcp_server.py 的接口约定（阶段 0 定死，勿改）：
  - list_tool_names() -> list[str]   # 返回已注册工具名，供 serve --check 打印
  - run() -> None                    # 启动 stdio MCP server，阻塞

版本号来源：importlib.metadata.version("aiflow")，从安装元数据读。
不使用 `from aiflow import __version__`——editable install 在
"仓库根目录名 == 包名" 时，console script 可能把 aiflow 解析成 namespace
包，导致 __init__.py 未执行、__version__ 不可见。用 metadata 是标准做法。
"""
from __future__ import annotations

import argparse
import sys
from importlib.metadata import PackageNotFoundError, version as _pkg_version

from aiflow.tools.ping import ping as ping_tool


def _get_version() -> str:
    try:
        return _pkg_version("aiflow")
    except PackageNotFoundError:  # 源码直接跑、未安装时
        return "0.0.0+unknown"


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="aiflow",
        description="aiflow: capability-layer toolpack (CLI + MCP).",
    )
    p.add_argument(
        "--version",
        action="version",
        version=f"aiflow {_get_version()}",
        help="print version and exit",
    )

    sub = p.add_subparsers(dest="cmd", metavar="<command>")

    sp_ping = sub.add_parser("ping", help="call the ping tool and print JSON")
    sp_ping.add_argument("-m", "--message", default=None, help="optional message")

    sp_serve = sub.add_parser("serve", help="start the MCP server (stdio)")
    sp_serve.add_argument(
        "--check",
        action="store_true",
        help="handshake check: print exposed tools and exit (non-blocking)",
    )

    return p


def _cmd_ping(message: str | None) -> int:
    r = ping_tool(message)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_serve(check: bool) -> int:
    from aiflow import mcp_server

    if check:
        names = mcp_server.list_tool_names()
        print(f"aiflow serve --check OK: {len(names)} tool(s) exposed: {names}")
        return 0
    mcp_server.run()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.cmd == "ping":
        return _cmd_ping(args.message)
    if args.cmd == "serve":
        return _cmd_serve(args.check)

    parser.print_help()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
