"""CLI 入口（§1.3 双入口之一）。"""
from __future__ import annotations

import argparse
import sys
from importlib.metadata import PackageNotFoundError, version as _pkg_version

from aiflow.tools.ping import ping as ping_tool


def _get_version() -> str:
    try:
        return _pkg_version("aiflow")
    except PackageNotFoundError:
        return "0.0.0+unknown"


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="aiflow", description="aiflow CLI + MCP.")
    p.add_argument("--version", action="version", version=f"aiflow {_get_version()}")
    sub = p.add_subparsers(dest="cmd", metavar="<command>")

    # ping
    sp_ping = sub.add_parser("ping", help="call ping tool")
    sp_ping.add_argument("-m", "--message", default=None)

    # serve
    sp_serve = sub.add_parser("serve", help="start MCP server (stdio)")
    sp_serve.add_argument("--check", action="store_true")

    # ssh-run
    sp_ssh = sub.add_parser("ssh-run", help="run a command on target host")
    sp_ssh.add_argument("--profile", required=True)
    sp_ssh.add_argument("command", help="shell command to run remotely")
    sp_ssh.add_argument("--timeout", type=int, default=60)

    # scp-put
    sp_scp = sub.add_parser("scp-put", help="upload a file to target host")
    sp_scp.add_argument("--profile", required=True)
    sp_scp.add_argument("src", help="local source path")
    sp_scp.add_argument("dst", help="remote destination path")

    # build
    sp_build = sub.add_parser("build", help="build the project locally")
    sp_build.add_argument("--profile", required=True)
    sp_build.add_argument("--timeout", type=int, default=600)

    # logs
    sp_logs = sub.add_parser("logs", help="fetch service logs from target")
    sp_logs.add_argument("--profile", required=True)
    sp_logs.add_argument("--service", required=True)
    sp_logs.add_argument("--lines", type=int, default=100)

    # doctor
    sp_doc = sub.add_parser("doctor", help="check local/project/target environment")
    sp_doc.add_argument("--profile", default=None, help="path to profile.yaml")
    sp_doc.add_argument(
        "--target", action="store_true", help="also check target host (requires --profile)"
    )
    sp_doc.add_argument("--json", action="store_true", help="print raw JSON instead of pretty text")

    # init
    sp_init = sub.add_parser("init", help="scan a project dir and generate a profile.yaml draft")
    sp_init.add_argument("project_dir", help="project directory to scan")
    sp_init.add_argument("--output", default=None, help="output dir (default: <project>/.aiflow)")
    sp_init.add_argument("--force", action="store_true", help="overwrite existing profile.yaml")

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


def _cmd_ssh_run(profile: str, command: str, timeout: int) -> int:
    from aiflow.tools.ssh import ssh_run
    r = ssh_run(profile, command, timeout=timeout)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_scp_put(profile: str, src: str, dst: str) -> int:
    from aiflow.tools.ssh import scp_put
    r = scp_put(profile, src, dst)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_build(profile: str, timeout: int) -> int:
    from aiflow.tools.build import build_cmake
    r = build_cmake(profile, timeout=timeout)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_logs(profile: str, service: str, lines: int) -> int:
    from aiflow.tools.telemetry import service_logs
    r = service_logs(profile, service, lines)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_doctor(profile: str | None, target: bool, as_json: bool) -> int:
    from aiflow.doctor.checks import run_doctor
    from aiflow.doctor.report import render

    if target and not profile:
        print("error: --target requires --profile", file=sys.stderr)
        return 2

    report = run_doctor(profile, check_target_host=target)
    if as_json:
        import json
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return 0 if report.ok else 1


def _cmd_init(project_dir: str, output: str | None, force: bool) -> int:
    from aiflow.tools.init import init_project
    r = init_project(project_dir, output_dir=output, force=force)
    print(r.to_json())
    return 0 if r.ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.cmd == "ping":
        return _cmd_ping(args.message)
    if args.cmd == "serve":
        return _cmd_serve(args.check)
    if args.cmd == "ssh-run":
        return _cmd_ssh_run(args.profile, args.command, args.timeout)
    if args.cmd == "scp-put":
        return _cmd_scp_put(args.profile, args.src, args.dst)
    if args.cmd == "build":
        return _cmd_build(args.profile, args.timeout)
    if args.cmd == "logs":
        return _cmd_logs(args.profile, args.service, args.lines)
    if args.cmd == "doctor":
        return _cmd_doctor(args.profile, args.target, args.json)
    if args.cmd == "init":
        return _cmd_init(args.project_dir, args.output, args.force)

    parser.print_help()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
