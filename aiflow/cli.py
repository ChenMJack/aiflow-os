"""CLI 入口（§1.3 双入口之一）。"""
from __future__ import annotations

import argparse
import json
import sys
import time
from importlib.metadata import PackageNotFoundError, version as _pkg_version
import pathlib
from pathlib import Path

from aiflow.tools.ping import ping as ping_tool


def _get_version() -> str:
    try:
        return _pkg_version("aiflow")
    except PackageNotFoundError:
        # Portable runtime: source tree is on PYTHONPATH, not installed as a distribution.
        for candidate in (
            Path(__file__).resolve().parents[1] / "VERSION",
            Path(__file__).resolve().parents[2] / "VERSION",
        ):
            try:
                value = candidate.read_text(encoding="utf-8").strip()
            except OSError:
                continue
            if value:
                return value
        return "0.0.0+unknown"


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="aiflow", description="aiflow CLI + MCP.")
    p.add_argument("--version", action="version", version=f"aiflow {_get_version()}")
    sub = p.add_subparsers(dest="cmd", metavar="<command>")

    sp_ping = sub.add_parser("ping", help="call ping tool")
    sp_ping.add_argument("-m", "--message", default=None)

    sp_serve = sub.add_parser("serve", help="start MCP server (stdio)")
    sp_serve.add_argument("--check", action="store_true")
    sp_serve.add_argument(
        "--json", action="store_true", help="with --check: print JSON (stale exits 1)"
    )

    sp_ssh = sub.add_parser("ssh-run", help="run a command on target host")
    sp_ssh.add_argument("--profile", required=True)
    sp_ssh.add_argument("command")
    sp_ssh.add_argument("--timeout", type=int, default=60)

    sp_scp = sub.add_parser("scp-put", help="upload a file to target host")
    sp_scp.add_argument("--profile", required=True)
    sp_scp.add_argument("src")
    sp_scp.add_argument("dst")

    sp_git = sub.add_parser("git", help="git primitives (CLI; moved out of MCP)")
    git_sub = sp_git.add_subparsers(dest="git_cmd", metavar="<subcommand>")
    g_status = git_sub.add_parser("status", help="git status --porcelain")
    g_status.add_argument("--profile", required=True)
    g_diff = git_sub.add_parser("diff", help="git diff")
    g_diff.add_argument("--profile", required=True)
    g_diff.add_argument("--staged", action="store_true")
    g_conf = git_sub.add_parser("conflicts", help="list unresolved conflict files")
    g_conf.add_argument("--profile", required=True)
    g_commit = git_sub.add_parser("commit", help="commit files (enforces write_paths)")
    g_commit.add_argument("--profile", required=True)
    g_commit.add_argument("--message", required=True)
    g_commit.add_argument("files", nargs="*")
    g_push = git_sub.add_parser("push", help="push to remote (force always denied)")
    g_push.add_argument("--profile", required=True)
    g_push.add_argument("--remote", default="origin")
    g_push.add_argument("--branch", default="")
    g_push.add_argument("--force", action="store_true")
    g_apply = git_sub.add_parser("apply-strategy", help="apply ours/theirs to one file")
    g_apply.add_argument("--profile", required=True)
    g_apply.add_argument("--file", required=True)
    g_apply.add_argument("--strategy", required=True, choices=["ours", "theirs"])

    sp_build = sub.add_parser("build", help="build the project locally")
    sp_build.add_argument("--profile", required=True)
    sp_build.add_argument("--timeout", type=int, default=600)
    side = sp_build.add_mutually_exclusive_group()
    side.add_argument("--host", dest="side", action="store_const", const="host",
                      help="Profile v2: build build.host kit")
    side.add_argument("--target", dest="side", action="store_const", const="target",
                      help="Profile v2: build build.target kit")
    sp_build.set_defaults(side=None)

    sp_run = sub.add_parser("run", help="run host process or target systemd service")
    sp_run.add_argument("--profile", required=True)
    run_side = sp_run.add_mutually_exclusive_group()
    run_side.add_argument("--host", dest="side", action="store_const", const="host",
                          help="run profile.run.host command (default)")
    run_side.add_argument("--target", dest="side", action="store_const", const="target",
                          help="restart profile run.target/deploy service on board")
    sp_run.add_argument("--timeout", type=int, default=30)
    sp_run.add_argument("--background", action="store_true",
                        help="host: start detached and return pid + log")
    sp_run.add_argument("--lines", type=int, default=100,
                        help="target: journal lines after restart")
    sp_run.set_defaults(side="host")

    sp_test = sub.add_parser("test", help="run tester test scripts in a sandbox")
    test_sub = sp_test.add_subparsers(dest="test_cmd", metavar="<subcommand>", required=True)
    sp_test_run = test_sub.add_parser("run", help="execute a test script and normalize test-run")
    sp_test_run.add_argument("--script", required=True)
    sp_test_run.add_argument("--task-id", default=None, help="default: handoffs/T-.../ parent dir")
    sp_test_run.add_argument("--plan", default="test-plan.md")
    sp_test_run.add_argument("--timeout", type=float, default=60.0)
    sp_test_run.add_argument("--out", default=None, help="write normalized test-run.json (vault/data//tmp/aiflow-*)")
    sp_test_run.add_argument("--vault-root", default=None)
    sp_test_run.add_argument("--data-root", default=None)

    sp_fanout = sub.add_parser("fanout", help="plan read-only subagent fan-out (no execution)")
    fanout_sub = sp_fanout.add_subparsers(dest="fanout_cmd", metavar="<subcommand>", required=True)
    sp_fanout_plan = fanout_sub.add_parser("plan", help="group inputs into bounded read-only agents")
    sp_fanout_plan.add_argument("--project", required=True)
    sp_fanout_plan.add_argument("--input", action="append", required=True,
                                help="file/dir/glob under code_root (repeatable)")
    sp_fanout_plan.add_argument("--max-agents", type=int, default=4)
    sp_fanout_plan.add_argument("--max-files", type=int, default=10)
    sp_fanout_plan.add_argument("--role", default="project-analyst")
    sp_fanout_plan.add_argument("--vault-root", default=None)

    sp_debug = sub.add_parser("debug", help="attach gdbserver + cross gdb to target process")
    sp_debug.add_argument("--profile", required=True)
    sp_debug.add_argument("--pid", type=int, default=None)
    sp_debug.add_argument("--process", default=None, help="process name for pgrep -f")
    sp_debug.add_argument("--port", type=int, default=None)
    sp_debug.add_argument("--timeout", type=int, default=60)

    sp_deploy = sub.add_parser(
        "deploy",
        help="deploy/flash via profile.deploy.adapter (ssh/keil/jlink/openocd/stlink/platformio)",
    )
    sp_deploy.add_argument("--profile", required=True)
    sp_deploy.add_argument("--no-rebuild", action="store_true", help="skip build; flash only")
    sp_deploy.add_argument("--timeout", type=int, default=600)
    sp_deploy.add_argument(
        "--artifact",
        default=None,
        help="explicit local artifact override (adapters that don't support it fail clearly)",
    )
    sp_deploy.add_argument(
        "--preflight", action="store_true",
        help="read-only: SSH/dir/service/remote sha/backup/policy checks; no upload",
    )

    sp_measure = sub.add_parser(
        "measurement",
        help="record a physical measurement (oscilloscope/multimeter/logic analyzer/...)",
    )
    sp_measure.add_argument(
        "--instrument", required=True,
        choices=[
            "oscilloscope", "multimeter", "logic_analyzer", "spectrum_analyzer",
            "power_supply", "current_probe", "temperature", "other",
        ],
    )
    sp_measure.add_argument("--target", required=True)
    sp_measure.add_argument("--observed", default="", help="empty = request state (waiting for user)")
    sp_measure.add_argument("--unit", default="")
    sp_measure.add_argument("--expected", default="")
    sp_measure.add_argument("--notes", default="")
    sp_measure.add_argument("--label", default="")
    sp_measure.add_argument("--attachment", default="", help="local path to image/csv/log")
    sp_measure.add_argument("--task-id", default=None)
    sp_measure.add_argument("--db", default=None)

    sp_collect = sub.add_parser("collect", help="collect a tool-side evidence bundle")
    sp_collect.add_argument("--profile", required=True)
    sp_collect.add_argument("--include", default=None,
                            help="comma list: service_logs,dmesg,versions,profile")
    sp_collect.add_argument("--lines", type=int, default=200)

    sp_diff = sub.add_parser("diff", help="compare two collect bundles (dev vs field)")
    sp_diff.add_argument("dev_bundle")
    sp_diff.add_argument("field_bundle")
    sp_diff.add_argument("--json", action="store_true")

    sp_company = sub.add_parser("company", help="company data isolation (show/purge)")
    company_sub = sp_company.add_subparsers(dest="company_cmd", metavar="<subcommand>")
    sp_company_show = company_sub.add_parser("show", help="show company config + workspace dir")
    sp_company_show.add_argument("--profile", required=True)
    sp_company_show.add_argument("--json", action="store_true")
    sp_company_purge = company_sub.add_parser(
        "purge", help="delete <data-root>/workspaces (dry-run by default)"
    )
    sp_company_purge.add_argument("--data-root", required=True)
    sp_company_purge.add_argument("--company", default=None,
                                  help="also purge matching vault/projects entries")
    sp_company_purge.add_argument("--vault-root", default=None)
    sp_company_purge.add_argument("--yes", action="store_true")
    sp_company_purge.add_argument("--confirm", default=None, help="repeat the company name to confirm deletion")
    sp_company_purge.add_argument("--json", action="store_true")
    sp_company_init = company_sub.add_parser(
        "init", help="create vault/companies/<name>/{RULES.md,rules/,knowledge/}",
    )
    sp_company_init.add_argument("name")
    sp_company_init.add_argument("--vault-root", default=None)
    sp_company_init.add_argument("--dry-run", action="store_true")
    sp_company_init.add_argument("--json", action="store_true")

    sp_case = sub.add_parser("case", help="case file save/list/show/search")
    case_sub = sp_case.add_subparsers(dest="case_cmd", metavar="<subcommand>")
    sp_case_save = case_sub.add_parser("save", help="save a redacted case file (tool-side)")
    sp_case_save.add_argument("--profile", default=None, help="optional; resolved from cwd when omitted")
    sp_case_save.add_argument("--title", required=True)
    sp_case_save.add_argument("--symptom", required=True, help="the user's original words")
    sp_case_save.add_argument("--board", default="")
    sp_case_save.add_argument("--evidence", action="append", default=[])
    sp_case_save.add_argument("--hypothesis", default="")
    sp_case_save.add_argument("--experiment", default="")
    sp_case_save.add_argument("--conclusion", default="")
    sp_case_save.add_argument("--fix", default="")
    sp_case_save.add_argument("--verification", default="")
    sp_case_save.add_argument("--regression", default="")
    sp_case_save.add_argument("--unknown", default="")
    sp_case_save.add_argument("--tag", action="append", dest="tags", default=[])

    sp_case_list = case_sub.add_parser("list", help="list saved cases (newest first)")
    sp_case_list.add_argument("--profile", default=None, help="optional; resolved from cwd when omitted")
    sp_case_list.add_argument("--limit", type=int, default=50)
    sp_case_list.add_argument("--json", action="store_true")

    sp_case_show = case_sub.add_parser("show", help="show one case file")
    sp_case_show.add_argument("--profile", default=None, help="optional; resolved from cwd when omitted")
    sp_case_show.add_argument("case_id")
    sp_case_show.add_argument("--json", action="store_true")

    sp_case_search = case_sub.add_parser("search", help="keyword search saved cases")
    sp_case_search.add_argument("--profile", default=None, help="optional; resolved from cwd when omitted")
    sp_case_search.add_argument("query")
    sp_case_search.add_argument("--limit", type=int, default=20)
    sp_case_search.add_argument("--json", action="store_true")

    sp_recall = sub.add_parser("recall", help="anchor-aware recall across project memory")
    sp_recall.add_argument("--project", default=None)
    sp_recall.add_argument(
        "--all-projects", action="store_true",
        help="search the vault-wide projects/index.json (run `project index build --all` first)",
    )
    sp_recall.add_argument("--query", required=True, help="keyword, or anchor:uart / @uart")
    sp_recall.add_argument(
        "--rag", action="store_true",
        help="allow memory/code RAG (auto skips it for anchor: queries)",
    )
    sp_recall.add_argument(
        "--strategy", choices=["auto", "lexical", "hybrid", "rerank"], default="auto",
        help="retrieval strategy; hybrid/rerank enable RAG explicitly",
    )
    sp_recall.add_argument(
        "--expand", action="store_true",
        help="deterministic synonym/ordinal expansion (no model)",
    )
    sp_recall.add_argument(
        "--expand-anchors", action="store_true",
        help="also expand from matching memory anchors (experimental)",
    )
    sp_recall.add_argument("--limit", type=int, default=10)
    sp_recall.add_argument("--vault-root", default=None)
    sp_recall.add_argument("--data-root", default=None)

    sp_runtime = sub.add_parser("runtime", help="manage portable runtime add-ons (RAG)")
    runtime_sub = sp_runtime.add_subparsers(dest="runtime_cmd", metavar="<subcommand>", required=True)
    sp_rag_addon = runtime_sub.add_parser(
        "add-rag", help="install/remove/status the optional RAG add-on for a runtime"
    )
    sp_rag_addon.add_argument("--runtime", default=None, help="runtime dir (default: auto-detect)")
    mode = sp_rag_addon.add_mutually_exclusive_group()
    mode.add_argument("--status", action="store_true", help="show whether the add-on is installed")
    mode.add_argument("--remove", action="store_true", help="remove the add-on")
    sp_rag_addon.add_argument("--from", dest="addon", default=None, help="RAG add-on archive")
    sp_rag_addon.add_argument("--model-from", dest="model_from", default=None,
                              help="optional bge-m3 model archive")
    sp_rag_addon.add_argument("--remove-model", action="store_true",
                              help="with --remove: also delete the model installed by the add-on")
    sp_rag_addon.add_argument("--dry-run", action="store_true")
    sp_rag_addon.add_argument("--yes", action="store_true", help="required to modify the runtime")
    sp_rag_addon.add_argument("--force", action="store_true", help="replace an existing model")
    sp_rag_addon.add_argument("--timeout", type=int, default=1800)

    sp_knowledge = sub.add_parser("knowledge", help="project knowledge (tool-side)")
    knowledge_sub = sp_knowledge.add_subparsers(dest="knowledge_cmd", metavar="<subcommand>")
    sp_knowledge_add = knowledge_sub.add_parser("add", help="add architecture/decision/glossary/session")
    sp_knowledge_add.add_argument("--profile", default=None)
    sp_knowledge_add.add_argument(
        "--kind", required=True,
        choices=["architecture", "decision", "glossary", "session"],
    )
    sp_knowledge_add.add_argument("--title", required=True)
    sp_knowledge_add.add_argument("--file", default=None, help="read body from this file")
    sp_knowledge_add.add_argument("--text", default=None, help="body text (mutually exclusive with --file)")
    sp_knowledge_add.add_argument("--source", default="")
    sp_knowledge_add.add_argument("--json", action="store_true")
    sp_knowledge_list = knowledge_sub.add_parser("list", help="list knowledge files/sections/sessions")
    sp_knowledge_list.add_argument("--profile", default=None)
    sp_knowledge_list.add_argument("--json", action="store_true")
    sp_knowledge_search = knowledge_sub.add_parser("search", help="keyword search knowledge")
    sp_knowledge_search.add_argument("query")
    sp_knowledge_search.add_argument("--profile", default=None)
    sp_knowledge_search.add_argument("--limit", type=int, default=20)
    sp_knowledge_search.add_argument("--json", action="store_true")

    sp_reference = sub.add_parser("reference", help="external reference index (tool-side)")
    reference_sub = sp_reference.add_subparsers(dest="reference_cmd", metavar="<subcommand>")
    sp_reference_add = reference_sub.add_parser("add", help="register a file (path only by default)")
    sp_reference_add.add_argument("--profile", default=None)
    sp_reference_add.add_argument("--path", required=True)
    sp_reference_add.add_argument("--title", default="")
    sp_reference_add.add_argument(
        "--type", dest="ref_type", default="other",
        choices=["datasheet", "doc", "log", "image", "other"],
    )
    sp_reference_add.add_argument("--copy", action="store_true", help="copy into tool-side references/")
    sp_reference_add.add_argument("--json", action="store_true")
    sp_reference_list = reference_sub.add_parser("list", help="list references")
    sp_reference_list.add_argument("--profile", default=None)
    sp_reference_list.add_argument("--json", action="store_true")
    sp_reference_index = reference_sub.add_parser("index", help="refresh reference metadata (no RAG)")
    sp_reference_index.add_argument("--profile", default=None)
    sp_reference_index.add_argument("--json", action="store_true")

    sp_dmesg = sub.add_parser("dmesg", help="fetch kernel logs from target")
    sp_dmesg.add_argument("--profile", required=True)
    sp_dmesg.add_argument("--lines", type=int, default=100)

    sp_serial = sub.add_parser("serial", help="read a local serial port (MCU logs)")
    sp_serial.add_argument("--profile", default=None)
    sp_serial.add_argument("--port", default=None, help="COM3 / /dev/ttyUSB0")
    sp_serial.add_argument("--baudrate", type=int, default=115200)
    sp_serial.add_argument("--timeout", type=float, default=5.0)
    sp_serial.add_argument("--max-bytes", type=int, default=8192)
    sp_serial.add_argument("--list", action="store_true", help="list local serial ports")

    sp_logs = sub.add_parser("logs", help="fetch service logs from target")
    sp_logs.add_argument("--profile", required=True)
    sp_logs.add_argument("--service", required=True)
    sp_logs.add_argument("--lines", type=int, default=100)

    sp_brief = sub.add_parser(
        "brief", help="read-only project brief (verified/inferred/unknown)"
    )
    sp_brief.add_argument("project_dir", nargs="?", default=None)
    sp_brief.add_argument("--profile", default=None)
    sp_brief.add_argument(
        "--project", default=None,
        help="vault project name; resolve its profile from state.yaml",
    )
    sp_brief.add_argument("--vault-root", default=None)
    sp_brief.add_argument("--data-root", default=None)
    sp_brief.add_argument(
        "--delta", action="store_true",
        help="only changed/unknown files from project.state.json (requires --project)",
    )
    sp_brief.add_argument("--json", action="store_true")

    sp_doc = sub.add_parser("doctor", help="check local/project/target environment")
    sp_doc.add_argument("--profile", default=None)
    sp_doc.add_argument("--target", action="store_true")
    sp_doc.add_argument("--json", action="store_true")

    sp_onboard = sub.add_parser(
        "onboard", help="prepare a project: profile + vault attach + seed, then show next actions",
    )
    sp_onboard.add_argument("project_dir", nargs="?", default=None)
    sp_onboard.add_argument("--name", default=None)
    sp_onboard.add_argument("--vault-root", default=None)
    sp_onboard.add_argument("--data-root", default=None)

    sp_init = sub.add_parser("init", help="scan a project dir and generate a profile.yaml draft")
    sp_init.add_argument("project_dir")
    sp_init.add_argument(
        "--output", default=None,
        help="output directory (default: <AIFLOW_DATA_DIR or tool data>/workspaces/<name>_<hash>); "
             "not a .yaml file",
    )
    sp_init.add_argument("--force", action="store_true")
    sp_init.add_argument(
        "--json", action="store_true",
        help="accepted for consistency (output is JSON by default)",
    )

    from aiflow.tools.project import INDUSTRIES as _INDUSTRIES, MODES as _MODES
    sp_project = sub.add_parser(
        "project", help="project pointers in vault (attach; code stays in place)"
    )
    project_sub = sp_project.add_subparsers(dest="project_cmd", metavar="<subcommand>")
    sp_attach = project_sub.add_parser(
        "attach", help="create PROJECT.md/state.yaml/index.yaml under vault/"
    )
    sp_attach.add_argument("code_root")
    sp_attach.add_argument("--name", default=None)
    sp_attach.add_argument("--company", default="personal")
    sp_attach.add_argument("--industry", default="linux", choices=list(_INDUSTRIES))
    sp_attach.add_argument("--mode", default="standard", choices=list(_MODES))
    sp_attach.add_argument("--docs-path", action="append", default=[])
    sp_attach.add_argument("--vault-root", default=None)
    sp_attach.add_argument("--data-root", default=None)
    sp_attach.add_argument("--dry-run", action="store_true")
    sp_migrate = project_sub.add_parser(
        "migrate", help="move knowledge/cases/references to vault (default dry-run)"
    )
    sp_migrate.add_argument("--project", required=True)
    sp_migrate.add_argument("--workspace", default=None)
    sp_migrate.add_argument("--vault-root", default=None)
    sp_migrate.add_argument("--data-root", default=None)
    sp_migrate.add_argument("--yes", action="store_true", help="actually move; default dry-run")
    sp_rollback = project_sub.add_parser("rollback", help="restore a migration manifest")
    sp_rollback.add_argument("--project", required=True)
    sp_rollback.add_argument("--manifest", required=True)
    sp_rollback.add_argument("--vault-root", default=None)
    from aiflow.tools.memory import CONFIDENCE as _MEM_CONF, TYPES as _MEM_TYPES
    sp_remember = project_sub.add_parser("remember", help="write a memory candidate (default dry-run)")
    sp_remember.add_argument("--project", required=True)
    sp_remember.add_argument("--type", required=True, choices=list(_MEM_TYPES))
    sp_remember.add_argument("--title", required=True)
    sp_remember.add_argument("--summary", required=True)
    sp_remember.add_argument("--details", default="")
    sp_remember.add_argument("--source", default="")
    sp_remember.add_argument("--anchor", action="append", default=[])
    sp_remember.add_argument("--confidence", default="inferred", choices=list(_MEM_CONF))
    sp_remember.add_argument("--task", default="")
    sp_remember.add_argument("--vault-root", default=None)
    sp_remember.add_argument("--yes", action="store_true")
    sp_memory = project_sub.add_parser("memory", help="memory files (list)")
    memory_sub = sp_memory.add_subparsers(dest="memory_cmd", metavar="<subcommand>", required=True)
    sp_mem_list = memory_sub.add_parser("list", help="list knowledge/requirements files")
    sp_mem_list.add_argument("--project", required=True)
    sp_mem_list.add_argument("--vault-root", default=None)
    sp_mem_backfill = memory_sub.add_parser(
        "backfill", help="import existing handoffs/knowledge into memory.jsonl"
    )
    sp_mem_backfill.add_argument("--project", required=True)
    sp_mem_backfill.add_argument("--vault-root", default=None)
    sp_mem_backfill.add_argument("--dry-run", action="store_true")
    sp_mem_index = memory_sub.add_parser(
        "index", help="build the vector index for memory.jsonl (RAG addon)"
    )
    sp_mem_index.add_argument("--project", required=True)
    sp_mem_index.add_argument("--vault-root", default=None)
    sp_mem_supersede = memory_sub.add_parser(
        "supersede", help="mark a memory record superseded (dry-run unless --yes)"
    )
    sp_mem_supersede.add_argument("--project", required=True)
    sp_mem_supersede.add_argument("--id", required=True)
    sp_mem_supersede.add_argument("--by", default=None, help="replacement memory id")
    sp_mem_supersede.add_argument("--reason", default="")
    sp_mem_supersede.add_argument("--vault-root", default=None)
    sp_mem_supersede.add_argument("--yes", action="store_true")
    sp_mem_merge = memory_sub.add_parser(
        "merge", help="merge an older memory into a newer one (dry-run unless --yes)",
    )
    sp_mem_merge.add_argument("--project", required=True)
    sp_mem_merge.add_argument("--from", dest="older", required=True, help="older memory id")
    sp_mem_merge.add_argument("--into", dest="newer", required=True, help="authoritative memory id")
    sp_mem_merge.add_argument("--reason", default="")
    sp_mem_merge.add_argument("--vault-root", default=None)
    sp_mem_merge.add_argument("--yes", action="store_true")
    sp_mem_import = memory_sub.add_parser(
        "import-docs", help="import markdown docs into memory (section-level)",
    )
    sp_mem_import.add_argument("--project", required=True)
    sp_mem_import.add_argument(
        "--path", action="append", required=True,
        help="markdown file or directory (repeatable)",
    )
    sp_mem_import.add_argument("--max-files", type=int, default=200)
    sp_mem_import.add_argument("--dry-run", action="store_true")
    sp_mem_import.add_argument("--vault-root", default=None)
    sp_mem_due = memory_sub.add_parser(
        "due", help="list memory records due for review"
    )
    sp_mem_due.add_argument("--project", required=True)
    sp_mem_due.add_argument("--vault-root", default=None)
    sp_mem_due.add_argument("--today", default=None, help="YYYY-MM-DD (default: today)")
    sp_mem_doctor = memory_sub.add_parser(
        "doctor", help="memory health: counts/duplicates/RAG guard (read-only)"
    )
    sp_mem_doctor.add_argument("--project", required=True)
    sp_mem_doctor.add_argument("--vault-root", default=None)
    sp_mem_conflicts = memory_sub.add_parser(
        "conflicts", help="read-only conflict/merge suggestions"
    )
    sp_mem_conflicts.add_argument("--project", required=True)
    sp_mem_conflicts.add_argument("--vault-root", default=None)
    sp_cands = project_sub.add_parser(
        "candidates", help="memory candidates generated by conductor stage finish",
    )
    cands_sub = sp_cands.add_subparsers(dest="candidates_cmd", metavar="<subcommand>", required=True)
    sp_cand_list = cands_sub.add_parser("list", help="list pending candidate files")
    sp_cand_list.add_argument("--project", required=True)
    sp_cand_list.add_argument("--vault-root", default=None)
    sp_cand_confirm = cands_sub.add_parser(
        "confirm", help="write pending candidates to memory (default dry-run)",
    )
    sp_cand_confirm.add_argument("--project", required=True)
    sp_cand_confirm.add_argument("--file", required=True, help="file name from `candidates list`")
    sp_cand_confirm.add_argument("--id", default=None, help="confirm only one candidate id")
    sp_cand_confirm.add_argument("--vault-root", default=None)
    sp_cand_confirm.add_argument("--yes", action="store_true", help="actually write; default dry-run")
    sp_cand_discard = cands_sub.add_parser(
        "discard", help="mark pending candidates discarded (default dry-run)",
    )
    sp_cand_discard.add_argument("--project", required=True)
    sp_cand_discard.add_argument("--file", required=True, help="file name from `candidates list`")
    sp_cand_discard.add_argument("--id", default=None, help="discard only one candidate id")
    sp_cand_discard.add_argument("--reason", default="", help="optional discard reason")
    sp_cand_discard.add_argument("--vault-root", default=None)
    sp_cand_discard.add_argument("--yes", action="store_true", help="actually write; default dry-run")
    sp_proj_index = project_sub.add_parser(
        "index", help="project memory index (build/show): tasks/files/evidence refs",
    )
    index_sub = sp_proj_index.add_subparsers(dest="index_cmd", metavar="<subcommand>", required=True)
    for _name, _help in (("build", "scan handoffs/events and write knowledge/index.json"),
                         ("show", "read the existing index")):
        _p = index_sub.add_parser(_name, help=_help)
        _p.add_argument("--project", default=None)
        _p.add_argument("--all", action="store_true", help="use the vault-wide projects/index.json")
        _p.add_argument("--vault-root", default=None)
    _p = index_sub.add_parser("graph", help="task/file/role/stage graph from the project index")
    _p.add_argument("--project", required=True)
    _p.add_argument("--format", choices=["json", "mermaid"], default="json")
    _p.add_argument("--vault-root", default=None)
    sp_sync_profile = project_sub.add_parser(
        "sync-profile",
        help="align profile.project.name with the vault project name (default dry-run)",
    )
    sp_sync_profile.add_argument("--project", required=True)
    sp_sync_profile.add_argument("--vault-root", default=None)
    sp_sync_profile.add_argument("--yes", action="store_true", help="actually write; default dry-run")

    from aiflow.core.state_machine import PHASES as _PHASES
    from aiflow.core.vault_schema import ROLES as _ROLES
    sp_state = sub.add_parser("state", help="read/update vault project state")
    state_sub = sp_state.add_subparsers(dest="state_cmd", metavar="<subcommand>", required=True)
    sp_state_show = state_sub.add_parser("show", help="print state.yaml as JSON")
    sp_state_show.add_argument("--project", required=True)
    sp_state_show.add_argument("--vault-root", default=None)
    sp_state_show.add_argument("--data-root", default=None)
    sp_state_show.add_argument(
        "--json", action="store_true", help="accepted for consistency (output is JSON by default)",
    )
    sp_state_set = state_sub.add_parser("set", help="update phase/role/mode/playbook")
    sp_state_set.add_argument("--project", required=True)
    sp_state_set.add_argument("--phase", choices=list(_PHASES), default=None)
    sp_state_set.add_argument("--role", choices=list(_ROLES), default=None)
    sp_state_set.add_argument("--mode", choices=list(_MODES), default=None)
    sp_state_set.add_argument("--playbook", default=None)
    sp_state_set.add_argument("--vault-root", default=None)
    sp_state_set.add_argument("--data-root", default=None)
    sp_state_set.add_argument("--dry-run", action="store_true")
    sp_state_update = state_sub.add_parser(
        "update", help="update file-level project.state.json (changed files only)",
    )
    sp_state_update.add_argument("--project", required=True)
    sp_state_update.add_argument("--vault-root", default=None)
    sp_state_update.add_argument("--data-root", default=None)
    sp_state_update.add_argument(
        "--read", action="append", default=None,
        help="mark a file as read now (repeatable)",
    )
    sp_state_update.add_argument(
        "--understood", action="append", default=None,
        help="mark a file as understood (repeatable)",
    )
    sp_state_update.add_argument("--summary", default=None)
    sp_state_update.add_argument("--task", default=None)
    sp_state_update.add_argument("--stage", default=None)
    sp_state_update.add_argument(
        "--next", action="append", default=None, dest="next_actions",
        help="append a next action (repeatable)",
    )
    sp_state_update.add_argument("--max-files", type=int, default=200)
    sp_state_update.add_argument("--dry-run", action="store_true")
    sp_state_update.add_argument("--json", action="store_true")

    sp_budget = sub.add_parser(
        "budget", help="show effective role/mode/industry budgets (min + sources)",
    )
    budget_sub = sp_budget.add_subparsers(dest="budget_cmd", metavar="<subcommand>", required=True)
    sp_b_show = budget_sub.add_parser(
        "show", help="print min(role, mode, industry) tool/token limits and sources",
    )
    sp_b_show.add_argument("--project", default=None)
    sp_b_show.add_argument("--role", default=None)
    sp_b_show.add_argument("--mode", choices=list(_MODES), default=None)
    sp_b_show.add_argument("--industry", choices=list(_INDUSTRIES), default=None)
    sp_b_show.add_argument("--vault-root", default=None)
    sp_b_show.add_argument("--json", action="store_true")

    sp_rules = sub.add_parser(
        "rules", help="read-only rule sources/precedence (personal/company/project/packs)",
    )
    rules_sub = sp_rules.add_subparsers(dest="rules_cmd", metavar="<subcommand>", required=True)
    sp_rules_show = rules_sub.add_parser("show", help="show precedence + source files")
    sp_rules_show.add_argument("--project", required=True)
    sp_rules_show.add_argument("--vault-root", default=None)
    sp_rules_show.add_argument("--json", action="store_true")

    sp_skills = sub.add_parser("skills", help="role skill packs (list/resolve)")
    skills_sub = sp_skills.add_subparsers(dest="skills_cmd", metavar="<subcommand>", required=True)
    sp_skills_list = skills_sub.add_parser("list", help="list vault/skills/*/SKILL.md")
    sp_skills_list.add_argument("--vault-root", default=None)
    sp_skills_list.add_argument("--json", action="store_true")
    sp_skills_resolve = skills_sub.add_parser(
        "resolve", help="resolve role + stage skills for a company/industry",
    )
    sp_skills_resolve.add_argument("--role", required=True)
    sp_skills_resolve.add_argument("--stage", default=None)
    sp_skills_resolve.add_argument("--playbook", default=None)
    sp_skills_resolve.add_argument("--project", default=None)
    sp_skills_resolve.add_argument("--company", default="")
    sp_skills_resolve.add_argument("--industry", default="")
    sp_skills_resolve.add_argument("--vault-root", default=None)
    sp_skills_resolve.add_argument("--json", action="store_true")

    from aiflow.core.handoff_gate import NEXT_STAGES as _NEXT_STAGES
    sp_handoff = sub.add_parser("handoff", help="task handoffs (frontmatter + quality gate)")
    handoff_sub = sp_handoff.add_subparsers(dest="handoff_cmd", metavar="<subcommand>", required=True)
    sp_h_init = handoff_sub.add_parser("init", help="create handoffs/<task>/task.md (draft)")
    sp_h_init.add_argument("--project", required=True)
    sp_h_init.add_argument("--task", required=True)
    sp_h_init.add_argument("--vault-root", default=None)
    sp_h_init.add_argument("--force", action="store_true")
    sp_h_check = handoff_sub.add_parser("check", help="check the quality gate for next stage")
    sp_h_check.add_argument("--project", required=True)
    sp_h_check.add_argument("--task", required=True)
    sp_h_check.add_argument(
        "--next-stage", required=True,
        help="legacy gate (development/review/test/git) or any playbook stage id (architecture/risks/adr/...)",
    )
    sp_h_check.add_argument("--vault-root", default=None)
    sp_h_list = handoff_sub.add_parser("list", help="list tasks and handoff statuses")
    sp_h_list.add_argument("--project", required=True)
    sp_h_list.add_argument("--vault-root", default=None)
    sp_h_list.add_argument(
        "--json", action="store_true", help="accepted for consistency (output is JSON by default)",
    )
    sp_h_add = handoff_sub.add_parser(
        "add", help="add an ad-hoc follow-up artifact (auto frontmatter)"
    )
    sp_h_add.add_argument("--project", required=True)
    sp_h_add.add_argument("--task", required=True)
    sp_h_add.add_argument("--file", required=True, help="report file, or - for stdin")
    sp_h_add.add_argument("--name", default=None, help="artifact name (default: source filename)")
    sp_h_add.add_argument("--role", default="conductor")
    sp_h_add.add_argument("--status", default="ready_for_review")
    sp_h_add.add_argument("--vault-root", default=None)
    sp_h_add.add_argument("--force", action="store_true")

    sp_stage = sub.add_parser(
        "stage",
        help="atomic handoff gate + state advance (legacy workflow; playbooks use `aiflow conductor stage`)",
        epilog="Playbook/conductor stages: use `aiflow conductor stage start|finish`. "
               "This command is for the legacy workflow gate.",
    )
    stage_sub = sp_stage.add_subparsers(dest="stage_cmd", metavar="<subcommand>", required=True)
    sp_advance = stage_sub.add_parser(
        "advance", help="check the gate, then atomically update phase/role"
    )
    sp_advance.add_argument("--project", required=True)
    sp_advance.add_argument("--task", required=True)
    sp_advance.add_argument("--next-stage", required=True, choices=list(_NEXT_STAGES))
    sp_advance.add_argument("--phase", choices=list(_PHASES), default=None)
    sp_advance.add_argument("--role", choices=list(_ROLES), default=None)
    sp_advance.add_argument("--vault-root", default=None)
    sp_advance.add_argument("--dry-run", action="store_true")

    sp_role = sub.add_parser("role", help="vault roles (list/show/validate)")
    role_sub = sp_role.add_subparsers(dest="role_cmd", metavar="<subcommand>", required=True)
    sp_role_list = role_sub.add_parser("list", help="list roles under vault/roles")
    sp_role_list.add_argument("--vault-root", default=None)
    sp_role_list.add_argument("--json", action="store_true",
                              help="accepted for consistency (list always emits JSON)")
    sp_role_show = role_sub.add_parser("show", help="show one role.yaml")
    sp_role_show.add_argument("name")
    sp_role_show.add_argument("--vault-root", default=None)
    sp_role_validate = role_sub.add_parser("validate", help="validate all roles against schema")
    sp_role_validate.add_argument("--vault-root", default=None)
    sp_role_guard = role_sub.add_parser("guard", help="check forbidden_actions/tools whitelist")
    sp_role_guard.add_argument("--role", required=True)
    sp_role_guard.add_argument("--action", required=True)
    sp_role_guard.add_argument("--tool", default=None)
    sp_role_guard.add_argument("--vault-root", default=None)
    sp_role_eval = role_sub.add_parser("eval", help="role evaluation harness")
    eval_sub = sp_role_eval.add_subparsers(dest="eval_cmd", metavar="<subcommand>", required=True)
    sp_eval_list = eval_sub.add_parser("list", help="list eval scenarios")
    sp_eval_list.add_argument("role")
    sp_eval_list.add_argument("--vault-root", default=None)
    sp_eval_record = eval_sub.add_parser("record", help="record one scenario score (0-2 x 6)")
    sp_eval_record.add_argument("--role", required=True)
    sp_eval_record.add_argument("--scenario", required=True)
    for _dim in (
        "reads-context", "evidence", "missed-risks",
        "overreach", "actionable", "questions",
    ):
        sp_eval_record.add_argument(f"--{_dim}", type=int, required=True, dest=_dim.replace("-", "_"))
    sp_eval_record.add_argument("--notes", default="")
    sp_eval_record.add_argument("--vault-root", default=None)
    sp_eval_record.add_argument("--label", default="baseline",
                                help="baseline or an independent label (e.g. independent-2026-11-28)")
    sp_eval_summary = eval_sub.add_parser("summary", help="average scores per dimension")
    sp_eval_summary.add_argument("--role", required=True)
    sp_eval_summary.add_argument("--vault-root", default=None)
    sp_eval_summary.add_argument("--label", default="baseline")
    sp_eval_coverage = eval_sub.add_parser("coverage", help="check scenario/score coverage")
    sp_eval_coverage.add_argument("--vault-root", default=None)
    sp_eval_coverage.add_argument("--label", default="baseline")

    sp_playbook = sub.add_parser("playbook", help="vault playbooks (list/show/validate)")
    playbook_sub = sp_playbook.add_subparsers(dest="playbook_cmd", metavar="<subcommand>", required=True)
    sp_pb_list = playbook_sub.add_parser("list", help="list playbooks under vault/playbooks")
    sp_pb_list.add_argument("--vault-root", default=None)
    sp_pb_list.add_argument("--json", action="store_true",
                            help="accepted for consistency (list always emits JSON)")
    sp_pb_show = playbook_sub.add_parser("show", help="show one playbook yaml")
    sp_pb_show.add_argument("name")
    sp_pb_show.add_argument("--vault-root", default=None)
    sp_pb_validate = playbook_sub.add_parser("validate", help="validate all playbooks + role refs")
    sp_pb_validate.add_argument("--vault-root", default=None)

    from aiflow.tools.conductor import INTENTS as _INTENTS
    sp_cond = sub.add_parser(
        "conductor",
        help="start/resume conductor flow (brief/doctor/analyze + playbook + task/state)",
    )
    cond_sub = sp_cond.add_subparsers(dest="conductor_cmd", metavar="<subcommand>", required=True)
    sp_c_start = cond_sub.add_parser(
        "start",
        help="one command: profile -> brief/doctor/analyze -> playbook/task/state -> packet",
    )
    sp_c_start.add_argument("--profile", default=None)
    sp_c_start.add_argument(
        "--project", default=None,
        help="vault project name (letters/digits/._-, not a path); "
             "omit to reuse the attached project or profile.name",
    )
    sp_c_start.add_argument("--intent", choices=list(_INTENTS), default="onboard")
    sp_c_start.add_argument("--task", default=None)
    sp_c_start.add_argument("--playbook", default=None)
    sp_c_start.add_argument(
        "--quick", action="store_true",
        help="fast small change: 1-stage quick_change; skips brief/doctor/analyze/UI",
    )
    sp_c_start.add_argument(
        "--reuse-requirement-from", default=None,
        help="continuation round: copy an approved requirement.md from this task "
             "and skip the requirement stage",
    )
    sp_c_start.add_argument(
        "--route-reason", default=None,
        help="why this playbook/role plan was chosen (recorded in route_choice)",
    )
    sp_c_start.add_argument(
        "--route-candidate", action="append", default=None, dest="route_candidates",
        help="candidate playbook shown in the selection panel; repeatable",
    )
    sp_c_start.add_argument(
        "--chosen-by", choices=["user", "auto", "fallback"], default=None,
        help="who chose the route (recorded in route_choice)",
    )
    sp_c_start.add_argument("--vault-root", default=None)
    sp_c_start.add_argument("--data-root", default=None)
    sp_c_start.add_argument(
        "--company", default=None,
        help="company name; omitted keeps existing state (default personal on first attach)",
    )
    sp_c_start.add_argument(
        "--industry", default=None, choices=list(_INDUSTRIES),
        help="industry; omitted keeps existing state (default linux on first attach)",
    )
    sp_c_start.add_argument(
        "--mode", default=None, choices=list(_MODES),
        help="mode; omitted keeps existing state (default standard on first attach)",
    )
    sp_c_start.add_argument("--no-analyze", action="store_true")
    sp_c_start.add_argument("--no-attach", action="store_true")
    sp_c_start.add_argument("--dry-run", action="store_true")
    sp_c_start.add_argument("--json", action="store_true")
    sp_c_suggest = cond_sub.add_parser(
        "suggest",
        help="read-only: suggest playbook/role/route from state + brief (user confirms)",
    )
    sp_c_suggest.add_argument("--profile", default=None)
    sp_c_suggest.add_argument("--project", default=None)
    sp_c_suggest.add_argument("--vault-root", default=None)
    sp_c_suggest.add_argument("--data-root", default=None)
    sp_c_suggest.add_argument("--json", action="store_true")
    sp_c_status = cond_sub.add_parser(
        "status",
        help="read-only project status (phase/stage/role/next; same source as dashboard)",
    )
    sp_c_status.add_argument("--profile", default=None)
    sp_c_status.add_argument("--project", default=None)
    sp_c_status.add_argument("--vault-root", default=None)
    sp_c_status.add_argument("--data-root", default=None)
    sp_c_status.add_argument("--json", action="store_true")
    sp_c_lock = cond_sub.add_parser(
        "lock",
        help="inspect or release the stage lock (recovery after a failed finish)",
    )
    lock_sub = sp_c_lock.add_subparsers(
        dest="lock_cmd", metavar="<action>", required=True,
    )
    for _action in ("status", "release"):
        sp_lock_action = lock_sub.add_parser(_action)
        sp_lock_action.add_argument("--project", required=True)
        sp_lock_action.add_argument("--vault-root", default=None)
        sp_lock_action.add_argument("--json", action="store_true")
    sp_c_gate = cond_sub.add_parser(
        "gate",
        help="inspect or approve playbook user_gates",
    )
    gate_sub = sp_c_gate.add_subparsers(
        dest="gate_cmd", metavar="<action>", required=True,
    )
    sp_gate_status = gate_sub.add_parser("status")
    sp_gate_status.add_argument("--project", required=True)
    sp_gate_status.add_argument("--vault-root", default=None)
    sp_gate_status.add_argument("--json", action="store_true")
    sp_gate_approve = gate_sub.add_parser("approve")
    sp_gate_approve.add_argument("--project", required=True)
    sp_gate_approve.add_argument("--gate", required=True)
    sp_gate_approve.add_argument("--reason", default="")
    sp_gate_approve.add_argument("--vault-root", default=None)
    sp_gate_approve.add_argument("--json", action="store_true")
    sp_c_ctx = cond_sub.add_parser(
        "context",
        help="one call: modules + symbol/file hits for a query",
    )
    sp_c_ctx.add_argument("query")
    sp_c_ctx.add_argument("--profile", default=None)
    sp_c_ctx.add_argument("--top-k", type=int, default=10)
    sp_c_ctx.add_argument("--json", action="store_true")
    sp_c_stage = cond_sub.add_parser("stage", help="stage start/finish (handoff/state/events)")
    stage_sub = sp_c_stage.add_subparsers(dest="stage_cmd", metavar="<subcommand>", required=True)
    sp_s_start = stage_sub.add_parser("start", help="create stage handoff files + set role/event")
    sp_s_start.add_argument("--project", required=True)
    sp_s_start.add_argument("--stage", required=True)
    sp_s_start.add_argument("--task", default=None)
    sp_s_start.add_argument("--vault-root", default=None)
    sp_s_start.add_argument("--data-root", default=None)
    sp_s_start.add_argument("--dry-run", action="store_true")
    sp_s_start.add_argument("--json", action="store_true")
    sp_s_finish = stage_sub.add_parser("finish", help="validate outputs + set status/event")
    sp_s_finish.add_argument("--project", required=True)
    sp_s_finish.add_argument("--stage", required=True)
    sp_s_finish.add_argument("--task", default=None)
    sp_s_finish.add_argument(
        "--status",
        choices=["draft", "needs_user_answers", "ready_for_review", "verified",
                 "approved", "changes_requested", "done", "blocked"],
        default="ready_for_review",
    )
    sp_s_finish.add_argument("--evidence", action="append", default=[])
    sp_s_finish.add_argument(
        "--tool-calls", type=int, default=None,
        help="this stage role's own tool calls (exclude subagent calls)",
    )
    sp_s_finish.add_argument(
        "--tokens", type=int, default=None,
        help="model tokens used in this stage (reported by CC; optional)",
    )
    sp_s_finish.add_argument("--vault-root", default=None)
    sp_s_finish.add_argument("--data-root", default=None)
    sp_s_finish.add_argument(
        "--usage-transcript", default=None,
        help="import this CC transcript for the stage's time window (real token usage)",
    )
    sp_s_finish.add_argument(
        "--usage-latest", action="store_true",
        help="import the newest transcript under ~/.claude/projects/<project-root>",
    )
    sp_s_finish.add_argument(
        "--usage-cc-project-root", default=None,
        help="directory where Claude Code was started (defaults to profile root)",
    )
    sp_s_finish.add_argument(
        "--usage-force", action="store_true",
        help="re-import usage even if this transcript/stage/role already has an event",
    )
    sp_s_finish.add_argument(
        "--allow-placeholder", action="store_true",
        help="allow finishing a stage whose output is still the stage-start template",
    )
    sp_s_finish.add_argument(
        "--allow-budget", action="store_true",
        help="accept tool_calls/tokens over the role+mode budget (otherwise finish is rejected)",
    )
    sp_s_finish.add_argument(
        "--allow-loop", action="store_true",
        help="accept changes_requested beyond playbook max_review_loops "
             "(otherwise finish is rejected)",
    )
    sp_s_finish.add_argument(
        "--report", default=None,
        help="role report file to write into the stage's first Markdown output ('-' = stdin)",
    )
    sp_s_finish.add_argument(
        "--repair-frontmatter", action="store_true",
        help="re-add default frontmatter when a Markdown output lost it (writes warning/event)",
    )
    sp_s_finish.add_argument(
        "--lean-escape", action="store_true",
        help="explicit L0/L1 escape: skip predecessor/role lifecycle checks (records event)",
    )
    sp_s_finish.add_argument(
        "--lean-reason", default=None,
        help="why the escape is needed (required with --lean-escape)",
    )
    sp_s_finish.add_argument(
        "--allow-skip-role", action="store_true",
        help="allow lean_escape on L2+ with explicit user approval",
    )
    sp_s_finish.add_argument("--dry-run", action="store_true")
    sp_s_finish.add_argument("--json", action="store_true")

    sp_c_role = cond_sub.add_parser(
        "role", help="record role lifecycle events (role_start/role_end) for the workbench",
    )
    role_sub = sp_c_role.add_subparsers(dest="role_cmd", metavar="<subcommand>", required=True)
    sp_r_start = role_sub.add_parser("start", help="record role_start before dispatching a role")
    for _p in (sp_r_start,):
        _p.add_argument("--project", required=True)
        _p.add_argument("--stage", required=True)
        _p.add_argument("--role", required=True)
        _p.add_argument("--task", default=None)
        _p.add_argument(
            "--tool", action="append", default=[],
            help="tool capability the subagent will get; checked against role.yaml tools whitelist",
        )
        _p.add_argument(
            "--allow-hat", action="store_true",
            help="allow a dispatched role that differs from the stage role (explicit hat)",
        )
        _p.add_argument(
            "--execution", choices=["hat", "agent"], default=None,
            help="execution form; default from the playbook stage (hat|agent)",
        )
        _p.add_argument(
            "--reason", default=None,
            help="why this execution/role was chosen (recorded in role_start)",
        )
        _p.add_argument(
            "--allow-execution-override", action="store_true",
            help="allow execution to differ from the stage plan (requires --reason)",
        )
        _p.add_argument("--vault-root", default=None)
        _p.add_argument("--data-root", default=None)
        _p.add_argument("--dry-run", action="store_true")
        _p.add_argument("--json", action="store_true")
    sp_r_end = role_sub.add_parser("end", help="record role_end with tool calls/artifacts")
    sp_r_end.add_argument("--project", required=True)
    sp_r_end.add_argument("--stage", required=True)
    sp_r_end.add_argument("--role", required=True)
    sp_r_end.add_argument(
        "--status", choices=["done", "blocked", "changes_requested", "needs_user_answers"],
        default="done",
    )
    sp_r_end.add_argument("--tool-calls", type=int, default=None)
    sp_r_end.add_argument("--artifact", action="append", default=[])
    sp_r_end.add_argument("--report", default=None)
    sp_r_end.add_argument("--task", default=None)
    sp_r_end.add_argument("--vault-root", default=None)
    sp_r_end.add_argument("--data-root", default=None)
    sp_r_end.add_argument("--dry-run", action="store_true")
    sp_r_end.add_argument("--json", action="store_true")

    sp_edit = sub.add_parser("edit", help="safe YAML asset edit (dry-run/version/rollback)")
    edit_sub = sp_edit.add_subparsers(dest="edit_cmd", metavar="<subcommand>", required=True)
    for _kind in ("role", "playbook", "state"):
        _p = edit_sub.add_parser(_kind, help=f"edit {_kind} YAML from a file")
        _p.add_argument("name")
        _p.add_argument("--from", dest="from_file", required=True)
        _p.add_argument("--vault-root", default=None)
        _p.add_argument("--yes", action="store_true", help="actually write; default dry-run")
        _p.add_argument("--force", action="store_true", help="allow unsafe state phase transition")
    sp_edit_history = edit_sub.add_parser("history", help="list saved versions")
    sp_edit_history.add_argument("kind", choices=["role", "playbook", "state"])
    sp_edit_history.add_argument("name")
    sp_edit_history.add_argument("--vault-root", default=None)
    sp_edit_rollback = edit_sub.add_parser("rollback", help="restore a saved version")
    sp_edit_rollback.add_argument("kind", choices=["role", "playbook", "state"])
    sp_edit_rollback.add_argument("name")
    sp_edit_rollback.add_argument("--version", default=None)
    sp_edit_rollback.add_argument("--vault-root", default=None)
    sp_edit_rollback.add_argument("--yes", action="store_true", help="actually write; default dry-run")
    sp_edit_rollback.add_argument("--force", action="store_true", help="allow unsafe phase transition")
    sp_edit_pending = edit_sub.add_parser(
        "pending", help="pending drafts saved when a stage lock blocks apply",
    )
    pending_sub = sp_edit_pending.add_subparsers(dest="pending_cmd", metavar="<subcommand>", required=True)
    sp_pending_list = pending_sub.add_parser("list", help="list pending drafts")
    sp_pending_list.add_argument("--vault-root", default=None)
    sp_pending_list.add_argument("--json", action="store_true")
    sp_pending_apply = pending_sub.add_parser("apply", help="apply the latest pending draft")
    sp_pending_apply.add_argument("kind", choices=["role", "playbook", "state"])
    sp_pending_apply.add_argument("name")
    sp_pending_apply.add_argument("--vault-root", default=None)
    sp_pending_apply.add_argument("--yes", action="store_true", help="actually write; default dry-run")
    sp_edit_create = edit_sub.add_parser("create", help="create a new role/playbook (default dry-run)")
    create_sub = sp_edit_create.add_subparsers(dest="create_kind", metavar="<kind>", required=True)
    for _kind in ("role", "playbook"):
        _p = create_sub.add_parser(_kind, help=f"create a new {_kind}")
        _p.add_argument("name")
        _p.add_argument("--from", dest="from_file", default=None)
        _p.add_argument("--vault-root", default=None)
        _p.add_argument("--yes", action="store_true", help="actually write; default dry-run")
        _p.add_argument("--force", action="store_true", help="overwrite existing (requires --from)")
    sp_edit_delete = edit_sub.add_parser("delete", help="move role/playbook to trash (default dry-run)")
    delete_sub = sp_edit_delete.add_subparsers(dest="delete_kind", metavar="<kind>", required=True)
    for _kind in ("role", "playbook"):
        _p = delete_sub.add_parser(_kind, help=f"delete a {_kind}")
        _p.add_argument("name")
        _p.add_argument("--vault-root", default=None)
        _p.add_argument("--yes", action="store_true", help="actually move to trash; default dry-run")
    sp_edit_serve = edit_sub.add_parser("serve", help="local YAML edit UI (loopback + token)")
    sp_edit_serve.add_argument("--host", default="127.0.0.1")
    sp_edit_serve.add_argument("--port", type=int, default=8766)
    sp_edit_serve.add_argument("--vault-root", default=None)
    sp_edit_serve.add_argument("--token", default=None, help="fixed token (default: random)")

    sp_ui = sub.add_parser("ui", help="local edit UI daemon (ensure/status/stop)")
    ui_sub = sp_ui.add_subparsers(dest="ui_cmd", metavar="<subcommand>", required=True)
    sp_ui_ensure = ui_sub.add_parser("ensure", help="start the local UI if not running")
    sp_ui_ensure.add_argument("--vault-root", default=None)
    sp_ui_ensure.add_argument("--port", type=int, default=8766)
    sp_ui_ensure.add_argument("--project", default=None, help="open /session/<project> after ensure")
    sp_ui_ensure.add_argument("--open", action="store_true", help="open the browser after ensure")
    sp_ui_ensure.add_argument("--json", action="store_true")
    sp_ui_status = ui_sub.add_parser("status", help="show UI pid/health/url")
    sp_ui_status.add_argument("--port", type=int, default=8766)
    sp_ui_status.add_argument("--json", action="store_true")
    sp_ui_stop = ui_sub.add_parser("stop", help="stop the UI daemon")
    sp_ui_stop.add_argument("--json", action="store_true")
    sp_ui_request = ui_sub.add_parser("request", help="write a session request + prompt (no state write)")
    sp_ui_request.add_argument("--project", required=True)
    sp_ui_request.add_argument("--intent", choices=list(_INTENTS), default="onboard")
    sp_ui_request.add_argument("--playbook", default=None)
    sp_ui_request.add_argument("--note", default="")
    sp_ui_request.add_argument("--profile", default=None)
    sp_ui_request.add_argument("--vault-root", default=None)
    sp_ui_request.add_argument("--json", action="store_true")
    sp_ui_requests = ui_sub.add_parser("requests", help="list session requests")
    sp_ui_requests.add_argument("--status", choices=["pending", "accepted", "cancelled"], default=None)
    sp_ui_requests.add_argument("--vault-root", default=None)
    sp_ui_requests.add_argument("--json", action="store_true")
    sp_ui_accept = ui_sub.add_parser("accept", help="start conductor for a pending request (--yes writes)")
    sp_ui_accept.add_argument("request_id")
    sp_ui_accept.add_argument("--profile", default=None)
    sp_ui_accept.add_argument("--data-root", default=None)
    sp_ui_accept.add_argument("--vault-root", default=None)
    sp_ui_accept.add_argument("--yes", action="store_true", help="actually run conductor start")
    sp_ui_accept.add_argument("--json", action="store_true")

    sp_pack = sub.add_parser("pack", help="industry packs (list/show/validate)")
    pack_sub = sp_pack.add_subparsers(dest="pack_cmd", metavar="<subcommand>", required=True)
    sp_pack_list = pack_sub.add_parser("list", help="list packs under packs/")
    sp_pack_list.add_argument("--root", default=None)
    sp_pack_list.add_argument("--json", action="store_true",
                              help="accepted for consistency (list always emits JSON)")
    sp_pack_show = pack_sub.add_parser("show", help="show one pack.yaml")
    sp_pack_show.add_argument("name")
    sp_pack_show.add_argument("--root", default=None)
    sp_pack_show.add_argument("--vault-root", default=None)
    sp_pack_validate = pack_sub.add_parser("validate", help="validate packs + docs + requires + refs")
    sp_pack_validate.add_argument("--root", default=None)
    sp_pack_validate.add_argument("--vault-root", default=None)
    sp_pack_validate.add_argument("--aiflow-version", default=None)

    sp_export = sub.add_parser("export", help="export a vault project (no code; redacted)")
    sp_export.add_argument("--project", required=True)
    sp_export.add_argument("--vault-root", default=None)
    sp_export.add_argument("--out", default=None)
    sp_export.add_argument("--dry-run", action="store_true")
    sp_export.add_argument("--force", action="store_true")
    sp_export.add_argument("--encrypt", action="store_true", help="AES-GCM encrypt the tar.gz bundle")
    sp_export.add_argument("--passphrase-file", default=None, help="passphrase file (or AIFLOW_PASSPHRASE)")

    sp_audit = sub.add_parser("audit", help="read the local audit log")
    audit_sub = sp_audit.add_subparsers(dest="audit_cmd", metavar="<subcommand>", required=True)
    sp_audit_list = audit_sub.add_parser("list", help="list recent audit events")
    sp_audit_list.add_argument("--limit", type=int, default=50)
    sp_audit_list.add_argument("--json", action="store_true")

    sp_dashboard = sub.add_parser("dashboard", help="read-only project dashboard")
    sp_dashboard.add_argument("--project", default=None, help="project name; omit with --serve for multi-project")
    sp_dashboard.add_argument("--vault-root", default=None)
    sp_dashboard.add_argument("--html", default=None, help="write a static HTML file")
    sp_dashboard.add_argument("--json", action="store_true")
    sp_dashboard.add_argument("--events", type=int, default=20)
    sp_dashboard.add_argument("--serve", action="store_true", help="run a local read-only HTTP dashboard")
    sp_dashboard.add_argument("--host", default="127.0.0.1", help="loopback host (default: 127.0.0.1)")
    sp_dashboard.add_argument("--port", type=int, default=8765)
    sp_dashboard.add_argument("--refresh", type=int, default=10, help="auto-refresh seconds; 0 disables")

    sp_usage = sub.add_parser("usage", help="offline transcript usage import/report")
    usage_sub = sp_usage.add_subparsers(dest="usage_cmd", metavar="<subcommand>", required=True)
    sp_u_status = usage_sub.add_parser("status", help="read-only usage summary")
    sp_u_status.add_argument("--project", required=True)
    sp_u_status.add_argument("--vault-root", default=None)
    sp_u_status.add_argument("--json", action="store_true")
    sp_u_import = usage_sub.add_parser("import", help="import a CC transcript JSONL")
    sp_u_import.add_argument("--project", required=True)
    sp_u_import.add_argument("--transcript", default=None)
    sp_u_import.add_argument(
        "--latest", action="store_true",
        help="pick the newest transcript under ~/.claude/projects/<cc-project-root>",
    )
    sp_u_import.add_argument(
        "--cc-project-root", default=None,
        help="directory where Claude Code was started (used with --latest)",
    )
    sp_u_import.add_argument(
        "--since", default=None,
        help="only count rows at/after this ISO timestamp (stage window)",
    )
    sp_u_import.add_argument(
        "--until", default=None,
        help="only count rows at/before this ISO timestamp (stage window)",
    )
    sp_u_import.add_argument(
        "--force", action="store_true",
        help="re-import even if the same transcript/task/stage/role was imported",
    )
    sp_u_import.add_argument(
        "--no-subagents", dest="include_subagents", action="store_false",
        help="exclude <session>/subagents/*.jsonl from token totals",
    )
    sp_u_import.add_argument("--task", default=None)
    sp_u_import.add_argument("--stage", default=None)
    sp_u_import.add_argument("--role", default=None)
    sp_u_import.add_argument("--session", default=None)
    sp_u_import.add_argument("--source", default="transcript", choices=["transcript"])
    sp_u_import.add_argument("--vault-root", default=None)
    sp_u_import.add_argument("--dry-run", action="store_true")
    sp_u_import.add_argument("--json", action="store_true")
    sp_u_report = usage_sub.add_parser("report", help="aggregate usage events")
    sp_u_report.add_argument("--project", required=True)
    sp_u_report.add_argument("--task", default=None)
    sp_u_report.add_argument("--stage", default=None)
    sp_u_report.add_argument("--by", choices=["stage", "role", "model", "session"], default="stage")
    sp_u_report.add_argument("--vault-root", default=None)
    sp_u_report.add_argument("--json", action="store_true")

    sp_career = sub.add_parser("career", help="career loop (status/reflect/due/mentor/review)")
    career_sub = sp_career.add_subparsers(dest="career_cmd", metavar="<subcommand>", required=True)
    sp_career_status = career_sub.add_parser("status", help="show career manifest summary")
    sp_career_status.add_argument("--vault-root", default=None)
    sp_career_reflect = career_sub.add_parser("reflect", help="write a task reflection (default dry-run)")
    sp_career_reflect.add_argument("--task", required=True)
    sp_career_reflect.add_argument("--title", required=True)
    sp_career_reflect.add_argument("--summary", required=True)
    sp_career_reflect.add_argument("--teach-back", action="append", default=[])
    sp_career_reflect.add_argument("--architecture", default="")
    sp_career_reflect.add_argument("--cross-industry", default="")
    sp_career_reflect.add_argument("--question", action="append", default=[])
    sp_career_reflect.add_argument("--vault-root", default=None)
    sp_career_reflect.add_argument("--yes", action="store_true")

    sp_career_due = career_sub.add_parser("due", help="read-only review queue (questions/learning/quarter)")
    sp_career_due.add_argument("--as-of", default=None, help="YYYY-MM-DD (default: today)")
    sp_career_due.add_argument("--vault-root", default=None)

    sp_career_mentor = career_sub.add_parser("mentor", help="mentor session packet/close")
    mentor_sub = sp_career_mentor.add_subparsers(dest="mentor_cmd", metavar="<subcommand>", required=True)
    sp_mentor_open = mentor_sub.add_parser("open", help="create a mentor packet (default dry-run)")
    sp_mentor_open.add_argument("--date", dest="date_str", default=None)
    sp_mentor_open.add_argument("--force", action="store_true")
    sp_mentor_open.add_argument("--vault-root", default=None)
    sp_mentor_open.add_argument("--yes", action="store_true")
    sp_mentor_close = mentor_sub.add_parser("close", help="close a mentor session with feedback")
    sp_mentor_close.add_argument("--date", dest="date_str", required=True)
    sp_mentor_close.add_argument("--feedback", required=True, help="path under mentor/<date>/")
    sp_mentor_close.add_argument("--summary", default="")
    sp_mentor_close.add_argument("--vault-root", default=None)
    sp_mentor_close.add_argument("--yes", action="store_true")

    sp_career_review = career_sub.add_parser("review", help="write a quarterly career review (default dry-run)")
    sp_career_review.add_argument("--quarter", default=None, help="YYYY-Qn (default: current)")
    sp_career_review.add_argument("--summary", default="")
    sp_career_review.add_argument("--force", action="store_true")
    sp_career_review.add_argument("--vault-root", default=None)
    sp_career_review.add_argument("--yes", action="store_true")

    sp_career_question = career_sub.add_parser("question", help="answer/drop a career question")
    sp_career_question.add_argument("--id", dest="question_id", required=True)
    sp_career_question.add_argument("--status", required=True, choices=["answered", "dropped", "open"])
    sp_career_question.add_argument("--note", default="")
    sp_career_question.add_argument("--vault-root", default=None)
    sp_career_question.add_argument("--yes", action="store_true")

    sp_career_learning = career_sub.add_parser("learning", help="add/update a learning item")
    sp_career_learning.add_argument("--id", dest="learning_id", required=True)
    sp_career_learning.add_argument("--topic", default="")
    sp_career_learning.add_argument("--status", required=True, choices=["todo", "in_progress", "done", "deferred"])
    sp_career_learning.add_argument("--review-at", default=None, help="YYYY-MM-DD (default: +30d)")
    sp_career_learning.add_argument("--vault-root", default=None)
    sp_career_learning.add_argument("--yes", action="store_true")

    sp_career_import = career_sub.add_parser(
        "import", help="sync competency-map.md / learning-plan.md tables into career.yaml (dry-run)"
    )
    sp_career_import.add_argument("--competency", default=None)
    sp_career_import.add_argument("--learning", default=None)
    sp_career_import.add_argument("--review-at", default=None, help="default review_at for new learning items")
    sp_career_import.add_argument("--vault-root", default=None)
    sp_career_import.add_argument("--yes", action="store_true")

    from aiflow.tools.scaffold import TEMPLATES as _SCAFFOLD_TEMPLATES
    sp_scaffold = sub.add_parser("scaffold", help="new-project scaffold (dry-run by default)")
    scaffold_sub = sp_scaffold.add_subparsers(dest="scaffold_cmd", metavar="<subcommand>", required=True)
    sp_scaffold_create = scaffold_sub.add_parser("create", help="scaffold into a new/empty dir")
    sp_scaffold_create.add_argument("--dest", required=True)
    sp_scaffold_create.add_argument("--template", required=True, choices=sorted(_SCAFFOLD_TEMPLATES))
    sp_scaffold_create.add_argument("--name", default=None)
    sp_scaffold_create.add_argument("--dry-run", action="store_true")
    sp_scaffold_create.add_argument("--yes", action="store_true")
    sp_scaffold_rollback = scaffold_sub.add_parser("rollback", help="remove files created by scaffold")
    sp_scaffold_rollback.add_argument("--dest", required=True)
    sp_scaffold_rollback.add_argument("--manifest", default=None)
    sp_scaffold_rollback.add_argument("--dry-run", action="store_true")
    sp_scaffold_rollback.add_argument("--yes", action="store_true")

    sp_import = sub.add_parser("import", help="import a vault project bundle (dry-run by default)")
    sp_import.add_argument("--bundle", required=True)
    sp_import.add_argument("--project", default=None)
    sp_import.add_argument("--vault-root", default=None)
    sp_import.add_argument("--dry-run", action="store_true")
    sp_import.add_argument("--yes", action="store_true")
    sp_import.add_argument("--decrypt", action="store_true", help="decrypt an AIFLOW-ENC1 bundle")
    sp_import.add_argument("--passphrase-file", default=None, help="passphrase file (or AIFLOW_PASSPHRASE)")

    from aiflow.tools.docs import DOC_TYPES as _DOC_TYPES
    sp_docs = sub.add_parser("docs", help="generate/lint project docs from templates")
    docs_sub = sp_docs.add_subparsers(dest="docs_cmd", metavar="<subcommand>", required=True)
    sp_docs_new = docs_sub.add_parser("new", help="create a doc from a template (default dry-run)")
    sp_docs_new.add_argument("--project", required=True)
    sp_docs_new.add_argument("--type", required=True, choices=list(_DOC_TYPES))
    sp_docs_new.add_argument("--title", required=True)
    sp_docs_new.add_argument("--task", default="")
    sp_docs_new.add_argument("--vault-root", default=None)
    sp_docs_new.add_argument("--yes", action="store_true")
    sp_docs_lint = docs_sub.add_parser("lint", help="check titles/sections/local links")
    sp_docs_lint.add_argument("--project", required=True)
    sp_docs_lint.add_argument("--vault-root", default=None)

    sp_analyze = sub.add_parser("analyze", help="scan project and build symbol index (project.yaml)")
    sp_analyze.add_argument("profile")
    sp_analyze.add_argument("--force", action="store_true")

    sp_retrieve = sub.add_parser("retrieve", help="retrieve relevant code snippets for a query")
    sp_rag = sub.add_parser("rag", help="RAG knowledge base management")
    rag_sub = sp_rag.add_subparsers(dest="rag_cmd", required=True)
    sp_rag_index = rag_sub.add_parser("index", help="build or update RAG index")
    sp_rag_index.add_argument("profile", nargs="?", default=None, help="path to profile.yaml (optional, auto-detected)")
    sp_rag_index.add_argument("--force", action="store_true", help="force rebuild")
    sp_rag_index.add_argument(
        "--max-files", type=int, default=None,
        help="index at most N files (bounded run for large projects)",
    )
    sp_rag_index.add_argument(
        "--max-chunks", type=int, default=None,
        help="embed at most N code chunks (bounded run; prevents multi-GB memory spikes)",
    )
    sp_rag_index.add_argument(
        "--batch-size", type=int, default=32,
        help="embedding batch size (default 32; lower uses less peak memory)",
    )
    sp_rag_index_ds = rag_sub.add_parser("index-datasheet", help="build or update RAG index for PDF datasheets")
    sp_rag_index_ds.add_argument("profile", nargs="?", default=None, help="path to profile.yaml")
    sp_rag_index_ds.add_argument("--path", help="path to PDF file or directory (default: scan project root)")

    sp_rag_search_ds = rag_sub.add_parser("search-datasheet", help="search datasheet RAG knowledge base")
    sp_rag_search_ds.add_argument("profile", nargs="?", default=None, help="path to profile.yaml")
    sp_rag_search_ds.add_argument("query", help="search query")
    sp_rag_search_ds.add_argument("--top-k", type=int, default=5)

    sp_rag_status = rag_sub.add_parser("status", help="show RAG index status and embedding dimension")
    sp_rag_status.add_argument("profile", nargs="?", default=None, help="path to profile.yaml")

    sp_rag_search = rag_sub.add_parser("search", help="search RAG knowledge base")
    sp_rag_search.add_argument("profile", nargs="?", default=None, help="path to profile.yaml (optional, auto-detected)")
    sp_rag_search.add_argument("query", help="search query")
    sp_rag_search.add_argument("--top-k", type=int, default=5)
    sp_retrieve.add_argument("profile")
    sp_retrieve.add_argument("query")
    sp_retrieve.add_argument("--top-k", type=int, default=10)

    sp_start = sub.add_parser("start", help="start a workflow and block until it reaches a gate")
    sp_start.add_argument("workflow_name", help="workflow name or 'auto'")
    sp_start.add_argument("--intent", default="debug_crash", help="intent when workflow is auto")
    sp_start.add_argument("--project", default="default")
    sp_start.add_argument("--db", default=None)
    sp_start.add_argument("--profile", default=None)
    sp_start.add_argument("--log-file", default=None)
    sp_start.add_argument("--symptom", default="")
    sp_start.add_argument("--service", default="")

    sp_status = sub.add_parser("status", help="get task status")
    sp_status.add_argument("task_id")
    sp_status.add_argument("--db", default=None)

    sp_resume = sub.add_parser(
        "resume", help="compact project recovery packet (state + summary + memory)"
    )
    sp_resume.add_argument(
        "--project", default=None,
        help="vault project name; omit to resolve from cwd/profile",
    )
    sp_resume.add_argument("--vault-root", default=None)
    sp_resume.add_argument("--data-root", default=None)
    sp_resume.add_argument("--limit", type=int, default=8)
    sp_resume.add_argument(
        "--delta", action="store_true",
        help="append changed/unknown files from project.state.json",
    )
    sp_resume.add_argument("--json", action="store_true")

    sp_cancel = sub.add_parser("cancel", help="cancel a running task")
    sp_cancel.add_argument("task_id")
    sp_cancel.add_argument("--db", default=None)

    sp_submit = sub.add_parser("submit", help="submit a gate answer")
    sp_submit.add_argument("task_id")
    sp_submit.add_argument("gate_id")
    sp_submit.add_argument("--answer", required=True)
    sp_submit.add_argument("--db", default=None)

    sp_policy = sub.add_parser("policy", help="manage policy rules")
    policy_sub = sp_policy.add_subparsers(dest="policy_cmd", metavar="<subcommand>")

    sp_show = policy_sub.add_parser("show", help="show effective policy")
    sp_show.add_argument("--profile", default=None)
    sp_show.add_argument("--json", action="store_true")

    sp_set = policy_sub.add_parser("set", help="set a policy rule")
    sp_set.add_argument("action")
    sp_set.add_argument("--mode", required=True, choices=["allow", "deny", "always_ask", "ask_once_then_allow"])
    sp_set.add_argument("--scope", required=True, choices=["project", "global"])
    sp_set.add_argument("--profile", default=None)

    sp_revoke = policy_sub.add_parser("revoke", help="remove a policy rule")
    sp_revoke.add_argument("action")
    sp_revoke.add_argument("--scope", required=True, choices=["project", "global"])
    sp_revoke.add_argument("--profile", default=None)

    sp_approve = policy_sub.add_parser("approve", help="mark ask_once_then_allow as approved")
    sp_approve.add_argument("action")
    sp_approve.add_argument("--scope", required=True, choices=["project", "global"])
    sp_approve.add_argument("--profile", default=None)

    # ---- 阶段 5：观测 ----
    sp_list = sub.add_parser("list", help="list tasks")
    sp_list.add_argument("--db", default=None)
    sp_list.add_argument("--status", default=None)
    sp_list.add_argument("--project", default=None)
    sp_list.add_argument("--limit", type=int, default=20)

    sp_show2 = sub.add_parser("show", help="show task detail + summary.md")
    sp_show2.add_argument("task_id")
    sp_show2.add_argument("--db", default=None)

    sp_logs2 = sub.add_parser("task-logs", help="list artifacts of a task with content preview")
    sp_logs2.add_argument("task_id")
    sp_logs2.add_argument("--db", default=None)
    sp_logs2.add_argument("--preview-lines", type=int, default=30)

    sp_stats = sub.add_parser("stats", help="global statistics")
    sp_stats.add_argument("--db", default=None)
    sp_stats.add_argument("--json", action="store_true")

    sp_ledger = sub.add_parser(
        "ledger", help="summarize session ledger (bytes/tokens/retries)"
    )
    sp_ledger.add_argument("--profile", default=None)
    sp_ledger.add_argument("--db", default=None)
    sp_ledger.add_argument("--json", action="store_true")

    sp_setup = sub.add_parser("setup", help="register aiflow into global Claude Code config")
    sp_setup.add_argument(
        "--install-cc-skills", action="store_true",
        help="install cc_skills/ into ~/.claude/skills (opt-in)",
    )
    sp_setup.add_argument(
        "--uninstall-cc-skills", action="store_true",
        help="remove aiflow-installed cc skills",
    )
    sp_setup.add_argument(
        "--uninstall-mcp", action="store_true",
        help="remove the aiflow MCP entry from ~/.claude.json",
    )
    sp_setup.add_argument(
        "--dry-run", action="store_true",
        help="show planned writes without changing files",
    )
    sp_setup.add_argument(
        "--force", action="store_true",
        help="replace/remove conflicting skills, or overwrite seed files",
    )
    sp_setup.add_argument(
        "--seed-vault", action="store_true",
        help="copy default roles/playbooks into the vault (missing only; --force overwrites)",
    )
    sp_setup.add_argument(
        "--seed-status", action="store_true",
        help="read-only: compare vault assets with the seed (missing/outdated/modified)",
    )
    sp_setup.add_argument(
        "--seed-upgrade", action="store_true",
        help="safely add missing / update unmodified seed files (dry-run unless --yes)",
    )
    sp_setup.add_argument(
        "--yes", action="store_true",
        help="with --seed-upgrade: apply changes (modified files still need --force)",
    )
    sp_setup.add_argument(
        "--vault-root", default=None,
        help="vault root for --seed-vault (default: AIFLOW_VAULT_ROOT or tool vault/)",
    )
    sp_setup.add_argument(
        "--default-workspace", default=None,
        help="persist default vault/data roots from <workspace> (expects <workspace>/vault and <workspace>/data; writes ~/.aiflow/defaults.yaml)",
    )
    sp_setup.add_argument(
        "--show-defaults", action="store_true",
        help="read-only: show effective vault/data roots and defaults file",
    )
    sp_setup.add_argument(
        "--ui-autostart", action="store_true",
        help="write defaults.yaml ui.autostart=true (opt-in; UI daemon not auto-started here)",
    )
    sp_setup.add_argument(
        "--no-ui-autostart", action="store_true",
        help="write defaults.yaml ui.autostart=false",
    )
    sp_setup.add_argument("--ui-port", type=int, default=None, help="with --ui-autostart: default UI port")
    sp_setup.add_argument(
        "--status", action="store_true",
        help="read-only: runtime/MCP/skills/RAG status + next actions",
    )
    sp_setup.add_argument(
        "--json", action="store_true",
        help="with --status/--seed-vault: print JSON instead of text",
    )
    sp_setup.add_argument(
        "--strict", action="store_true",
        help="with --status: exit 1 if there are issues",
    )

    sp_installer = sub.add_parser("installer", help="local install/uninstall wizard (loopback + token)")
    sp_installer.add_argument("--host", default="127.0.0.1")
    sp_installer.add_argument("--port", type=int, default=8768)
    sp_installer.add_argument("--token", default=None, help="fixed token (default: random)")
    sp_installer.add_argument("--root", default=None, help="aiflow repo/runtime root (default: auto-detect)")
    sp_installer.add_argument("--open", action="store_true", help="open the wizard in a browser")

    sp_hooks = sub.add_parser("hooks", help="opt-in Claude Code write guard (P4-6)")
    hooks_sub = sp_hooks.add_subparsers(dest="hooks_cmd", metavar="<subcommand>", required=True)

    def _add_hooks_targets(parser: argparse.ArgumentParser) -> None:
        parser.add_argument("--home", default=None, help="home dir to install under (default: ~)")
        parser.add_argument("--settings", default=None, help="settings.json path (default: <home>/.claude/settings.json)")
        parser.add_argument("--vault-root", default=None, help="vault root used to derive protected company roots")
        parser.add_argument("--data-root", default=None, help="data root used to derive protected company roots")
        parser.add_argument("--allow-root", action="append", default=[], help="extra root a subagent may write (repeatable)")
        parser.add_argument("--allow-glob", action="append", default=[], help="extra glob a subagent may write (repeatable)")
        parser.add_argument(
            "--conductor-root", action="append", default=None,
            help="project root a 'general-purpose' conductor subagent may write/build (repeatable)",
        )

    sp_h_install = hooks_sub.add_parser("install", help="install PreToolUse write guard (dry-run unless --yes)")
    _add_hooks_targets(sp_h_install)
    sp_h_install.add_argument("--yes", action="store_true", help="actually write; default is dry-run")

    sp_h_status = hooks_sub.add_parser("status", help="show write guard install status")
    sp_h_status.add_argument("--home", default=None)
    sp_h_status.add_argument("--settings", default=None)
    sp_h_status.add_argument("--json", action="store_true",
                             help="accepted for consistency (status always emits JSON)")

    sp_h_uninstall = hooks_sub.add_parser("uninstall", help="remove the aiflow write guard (dry-run unless --yes)")
    sp_h_uninstall.add_argument("--home", default=None)
    sp_h_uninstall.add_argument("--settings", default=None)
    sp_h_uninstall.add_argument("--yes", action="store_true", help="actually write; default is dry-run")

    sp_h_refresh = hooks_sub.add_parser("refresh-policy", help="rebuild write-policy.json from registries (dry-run unless --yes)")
    _add_hooks_targets(sp_h_refresh)
    sp_h_refresh.add_argument("--yes", action="store_true", help="actually write; default is dry-run")

    sp_clean = sub.add_parser("clean", help="clean expired artifacts or purge all traces")
    sp_clean.add_argument("--db", default=None)
    sp_clean.add_argument("--artifacts-days", type=int, default=90)
    sp_clean.add_argument("--yes", action="store_true", help="actually delete (default: dry-run)")
    sp_clean.add_argument("--purge", action="store_true", help="completely remove legacy .aiflow directory from project (if exists)")
    sp_clean.add_argument("--global-cache", action="store_true", help="also purge ~/.aiflow global cache/models")

    sp_daemon = sub.add_parser("daemon", help="run/stop the background task daemon")
    daemon_sub = sp_daemon.add_subparsers(dest="daemon_cmd", metavar="<subcommand>")
    sp_d_start = daemon_sub.add_parser("start", help="run the daemon loop in foreground")
    sp_d_start.add_argument("--db", default=None)
    sp_d_start.add_argument("--interval", type=float, default=2.0)
    sp_d_stop = daemon_sub.add_parser("stop", help="stop a running daemon (SIGTERM)")
    sp_d_stop.add_argument("--db", default=None)
    sp_d_status = daemon_sub.add_parser("status", help="show daemon status")
    sp_d_status.add_argument("--db", default=None)

    return p


def _ensure_db(db_path: str) -> None:
    from aiflow.core.state import init_db
    if not Path(db_path).exists():
        init_db(db_path)


def _record_cli(
    tool: str,
    result,
    started_at: float,
    *,
    profile: str | None = None,
    project_dir: str | None = None,
    action: str | None = None,
) -> None:
    """CLI 高层命令也写 session ledger（与 MCP 同一套事件）。"""
    from aiflow.core import ledger

    payload = result.to_dict() if hasattr(result, "to_dict") else result
    ledger.record_tool(
        tool, payload, started_at=started_at, profile_path=profile,
        project_dir=project_dir, action=action,
    )


def _project_root_from_profile(profile: str | None) -> Path | None:
    if not profile:
        return None
    try:
        from aiflow.core.profile import load_profile
        return load_profile(profile).root
    except Exception:
        return None


def _cmd_ping(message: str | None) -> int:
    r = ping_tool(message)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_serve(check: bool, as_json: bool = False) -> int:
    from aiflow import mcp_server
    if check:
        names = mcp_server.list_tool_names()
        current = getattr(mcp_server, "compute_code_fingerprint", lambda: "unknown")()
        status = getattr(mcp_server, "read_serve_status", lambda: {})()
        suffix = ""
        alive = bool(status) and getattr(mcp_server, "pid_alive", lambda p: False)(status.get("pid"))
        stale = False
        running = None
        if status and alive:
            stale = getattr(mcp_server, "status_is_stale", lambda s, c: False)(status, current)
            running = {
                "pid": status.get("pid"),
                "started_at": status.get("started_at"),
                "fingerprint": status.get("fingerprint"),
                "alive": True,
                "stale": stale,
            }
            suffix = (
                f"; running_server pid={status.get('pid')}"
                f" started_at={status.get('started_at')}"
                f" fingerprint={status.get('fingerprint')}"
                f" current={current} stale={stale}"
            )
        elif status:
            running = {
                "pid": status.get("pid"),
                "started_at": status.get("started_at"),
                "fingerprint": status.get("fingerprint"),
                "alive": False,
                "stale": None,
            }
            suffix = (
                f"; running_server none (stale status pid={status.get('pid')})"
                f"; current_fingerprint={current}"
            )
        else:
            suffix = f"; running_server none; current_fingerprint={current}"

        actions: list[str] = []
        if stale:
            actions.append(
                "run the same command via the `aiflow` CLI to use new code now"
            )
            actions.append(
                "reload the VS Code window / start a new CC session to restart the MCP server"
            )

        if as_json:
            print(json.dumps({
                "ok": not stale,
                "tools": names,
                "count": len(names),
                "current_fingerprint": current,
                "running": running,
                "next_actions": actions,
            }, ensure_ascii=False))
        else:
            head = "STALE" if stale else "OK"
            print(f"aiflow serve --check {head}: {len(names)} tool(s) exposed: {names}{suffix}")
            for action in actions:
                print(f"next: {action}")
        # stale 时返回非零，脚本/agent 才能发现“跑的是旧代码”；不自动重启。
        return 1 if stale else 0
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


def _cmd_git(args) -> int:
    from aiflow.tools import git as git_tool

    cmd = getattr(args, "git_cmd", None)
    if cmd == "status":
        r = git_tool.git_status(args.profile)
    elif cmd == "diff":
        r = git_tool.git_diff(args.profile, staged=args.staged)
    elif cmd == "conflicts":
        r = git_tool.git_list_conflicts(args.profile)
    elif cmd == "commit":
        r = git_tool.git_commit(args.profile, args.message, args.files or None)
    elif cmd == "push":
        r = git_tool.git_push(
            args.profile, remote=args.remote, branch=args.branch, force=args.force,
        )
    elif cmd == "apply-strategy":
        r = git_tool.git_apply_strategy(args.profile, args.file, args.strategy)
    else:
        print(
            "error: git subcommand required "
            "(status/diff/conflicts/commit/push/apply-strategy)",
            file=sys.stderr,
        )
        return 2
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_build(profile: str, timeout: int, side: str | None = None) -> int:
    from aiflow.tools.build import build
    t0 = time.monotonic()
    r = build(profile, timeout=timeout, side=side)
    _record_cli("build", r, t0, profile=profile)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_fanout(args) -> int:
    from aiflow.tools.fanout import plan_fanout

    if args.fanout_cmd != "plan":
        return 2
    result = plan_fanout(
        args.project,
        args.input,
        vault_root=args.vault_root,
        max_agents=args.max_agents,
        max_files_per_agent=args.max_files,
        role=args.role,
    )
    print(result.to_json())
    return 0 if result.ok else 1


def _cmd_test(args) -> int:
    from aiflow.tools.test_runner import run_test_script

    if args.test_cmd != "run":
        return 2
    result = run_test_script(
        args.script,
        task_id=args.task_id,
        plan=args.plan,
        timeout=args.timeout,
        out=args.out,
        vault_root=args.vault_root,
        data_root=args.data_root,
    )
    print(result.to_json())
    if not result.ok:
        return 1
    return 0 if result.data.get("exit_code") == 0 and not result.data.get("timed_out") else 1


def _cmd_run(
    profile: str, side: str, timeout: int, background: bool, lines: int,
) -> int:
    from aiflow.tools.run import run
    t0 = time.monotonic()
    r = run(
        profile, side=side, timeout=timeout,
        background=background, lines=lines,
    )
    _record_cli("run", r, t0, profile=profile, action=side)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_deploy(
    profile: str, rebuild: bool, timeout: int, artifact: str | None = None,
    preflight: bool = False,
) -> int:
    from aiflow.tools.deploy import deploy
    t0 = time.monotonic()
    r = deploy(profile, rebuild=rebuild, timeout=timeout, artifact=artifact, preflight=preflight)
    _record_cli("deploy", r, t0, profile=profile)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_measurement(
    instrument: str, target: str, observed: str,
    unit: str, expected: str, notes: str, label: str,
    attachment: str, task_id: str | None, db: str,
) -> int:
    from aiflow.tools.measurement import record_physical_measurement
    t0 = time.monotonic()
    r = record_physical_measurement(
        instrument, target, observed,
        unit=unit, expected=expected, notes=notes, label=label,
        attachment_path=attachment, task_id=task_id, db=db,
    )
    _record_cli("measurement", r, t0)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_logs(profile: str, service: str, lines: int) -> int:
    from aiflow.tools.telemetry import service_logs
    t0 = time.monotonic()
    r = service_logs(profile, service, lines)
    _record_cli("logs", r, t0, profile=profile)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_debug(
    profile: str, pid: int | None, process: str | None,
    port: int | None, timeout: int,
) -> int:
    from aiflow.tools.debug_gdbserver import gdbserver_attach
    t0 = time.monotonic()
    r = gdbserver_attach(
        profile, pid=pid, process_name=process, port=port, timeout=timeout,
    )
    _record_cli("debug", r, t0, profile=profile)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_serial(
    profile: str | None, port: str | None, baudrate: int,
    timeout: float, max_bytes: int, list_ports_flag: bool,
) -> int:
    from aiflow.tools.serial import list_serial_ports, serial_read

    t0 = time.monotonic()
    if list_ports_flag:
        payload = {"ok": True, "ports": list_serial_ports()}
        _record_cli("serial", payload, t0, profile=profile, action="list_ports")
        print(json.dumps({"ports": payload["ports"]}, ensure_ascii=False))
        return 0
    if not port and profile:
        from aiflow.core.profile import load_profile
        try:
            prof = load_profile(profile)
        except Exception as e:
            payload = {"ok": False, "errors": [{"type": "env", "message": str(e)}]}
            _record_cli("serial", payload, t0, profile=profile)
            print(json.dumps(payload, ensure_ascii=False))
            return 1
        for item in (prof.telemetry or []):
            if isinstance(item, dict) and item.get("type") == "serial":
                port = item.get("port")
                baudrate = int(item.get("baudrate") or baudrate)
                break
    if not port:
        payload = {
            "ok": False,
            "errors": [{"type": "env", "message": "serial port missing: pass --port or set telemetry serial"}],
        }
        _record_cli("serial", payload, t0, profile=profile)
        print(json.dumps(payload, ensure_ascii=False))
        return 2
    r = serial_read(port, baudrate=baudrate, timeout_sec=timeout, max_bytes=max_bytes)
    _record_cli("serial", r, t0, profile=profile)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_collect(profile: str, include: str | None, lines: int) -> int:
    from aiflow.tools.collect import collect
    t0 = time.monotonic()
    r = collect(profile, include=include, lines=lines)
    _record_cli("collect", r, t0, profile=profile)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_diff(dev_bundle: str, field_bundle: str, as_json: bool) -> int:
    from aiflow.tools.envdiff import diff_bundles, render_diff

    t0 = time.monotonic()
    r = diff_bundles(dev_bundle, field_bundle)
    _record_cli("diff", r, t0)
    if as_json or not r.ok:
        print(r.to_json())
    else:
        print(render_diff(r.data))
    return 0 if r.ok else 1


def _cmd_recall(args) -> int:
    from aiflow.tools.recall import recall

    if not args.all_projects and not args.project:
        print("error: pass --project <p> or --all-projects", file=sys.stderr)
        return 2
    result = recall(
        args.project or "",
        args.query,
        vault_root=args.vault_root,
        data_root=args.data_root,
        limit=args.limit,
        all_projects=bool(args.all_projects),
        with_rag=bool(getattr(args, "rag", False)),
        expand=bool(getattr(args, "expand", False)),
        anchor_expand=bool(getattr(args, "expand_anchors", False)),
        strategy=str(getattr(args, "strategy", "auto") or "auto"),
    )
    print(result.to_json())
    return 0 if result.ok else 1


def _cmd_runtime(args) -> int:
    from aiflow.tools.rag_addon import addon_status, install_addon, remove_addon

    if args.runtime_cmd != "add-rag":
        return 2
    if args.status:
        result = addon_status(runtime_dir=args.runtime)
    elif args.remove:
        result = remove_addon(
            runtime_dir=args.runtime,
            dry_run=args.dry_run,
            yes=args.yes,
            remove_model=args.remove_model,
        )
    elif not args.addon:
        print("aiflow runtime add-rag: --from is required unless --status/--remove", file=sys.stderr)
        return 2
    else:
        result = install_addon(
            args.addon,
            runtime_dir=args.runtime,
            model_archive=args.model_from,
            dry_run=args.dry_run,
            yes=args.yes,
            force=args.force,
            timeout=args.timeout,
        )
    print(result.to_json())
    return 0 if result.ok else 1


def _cmd_case(args) -> int:
    from aiflow.tools.casefile import list_cases, save_case, search_cases, show_case

    t0 = time.monotonic()
    profile = _profile_or_resolve(getattr(args, "profile", None))
    if not profile:
        print(
            "error: no profile found; pass --profile <path> or run aiflow init",
            file=sys.stderr,
        )
        return 2
    cmd = getattr(args, "case_cmd", None)
    if cmd == "search":
        r = search_cases(profile, args.query, limit=args.limit)
        _record_cli("case", r, t0, profile=profile, action="search")
        if args.json or not r.ok:
            print(r.to_json())
        elif not r.data["matches"]:
            print("(no matches)")
        else:
            for match in r.data["matches"]:
                print(f"{match['id']}  [{match['score']}]  {match['title']}")
                if match["snippet"]:
                    print(f"  {match['snippet']}")
        return 0 if r.ok else 1
    if cmd == "list":
        r = list_cases(profile, limit=args.limit)
        _record_cli("case", r, t0, profile=profile, action="list")
        if args.json or not r.ok:
            print(r.to_json())
        elif not r.data["cases"]:
            print("(no cases)")
        else:
            for case in r.data["cases"]:
                print(f"{case['id']}  {case['created_at']}  {case['title']}")
        return 0 if r.ok else 1
    if cmd == "show":
        r = show_case(profile, args.case_id)
        _record_cli("case", r, t0, profile=profile, action="show")
        if args.json or not r.ok:
            print(r.to_json())
        else:
            print(r.data["content"], end="")
            if not r.data["content"].endswith("\n"):
                print()
        return 0 if r.ok else 1
    if cmd == "save":
        r = save_case(
            profile,
            title=args.title,
            symptom=args.symptom,
            board=args.board,
            evidence=args.evidence,
            hypothesis=args.hypothesis,
            experiment=args.experiment,
            conclusion=args.conclusion,
            fix=args.fix,
            verification=args.verification,
            regression=args.regression,
            unknown=args.unknown,
            tags=args.tags,
        )
        _record_cli("case", r, t0, profile=profile, action="save")
        print(r.to_json())
        return 0 if r.ok else 1
    print("error: case subcommand required (save|list|show|search)", file=sys.stderr)
    return 2


def _profile_or_resolve(profile: str | None) -> str | None:
    """CLI 可选 --profile：缺省时按 cwd 向上解析（与 rag 命令一致）。"""
    if profile:
        return profile
    from aiflow.core.profile import resolve_profile_path
    found = resolve_profile_path()
    return str(found) if found else None


def _cmd_knowledge(args) -> int:
    from aiflow.tools.knowledge import add_knowledge, list_knowledge, search_knowledge

    t0 = time.monotonic()
    profile = _profile_or_resolve(getattr(args, "profile", None))
    if not profile:
        print("error: no profile found; pass --profile <path> or run aiflow init", file=sys.stderr)
        return 2
    cmd = getattr(args, "knowledge_cmd", None)
    if cmd == "add":
        if bool(args.file) == bool(args.text):
            print("error: pass exactly one of --file or --text", file=sys.stderr)
            return 2
        if args.file:
            try:
                body = Path(args.file).read_text(encoding="utf-8")
            except (OSError, UnicodeError) as e:
                print(f"error: cannot read {args.file}: {e}", file=sys.stderr)
                return 1
            source = args.source or str(Path(args.file).resolve())
        else:
            body = args.text
            source = args.source or "user"
        r = add_knowledge(profile, kind=args.kind, title=args.title, text=body, source=source)
        _record_cli("knowledge", r, t0, profile=profile, action="add")
        if args.json or not r.ok:
            print(r.to_json())
        else:
            print(
                f"knowledge added: {r.data['kind']} {r.data['title']!r} -> "
                f"{r.data['path']} (redacted {r.data['redacted_hits']})"
            )
        return 0 if r.ok else 1
    if cmd == "list":
        r = list_knowledge(profile)
        _record_cli("knowledge", r, t0, profile=profile, action="list")
        if args.json or not r.ok:
            print(r.to_json())
        else:
            for item in r.data["files"]:
                print(f"{item['kind']}: {item['path']}")
                for section in item["sections"]:
                    print(f"  - {section}")
            for session in r.data["sessions"]:
                print(f"session: {session['created_at']}  {session['title']}  {session['path']}")
            if not r.data["files"] and not r.data["sessions"]:
                print("(no knowledge)")
        return 0 if r.ok else 1
    if cmd == "search":
        r = search_knowledge(profile, args.query, limit=args.limit)
        _record_cli("knowledge", r, t0, profile=profile, action="search")
        if args.json or not r.ok:
            print(r.to_json())
        elif not r.data["matches"]:
            print("(no matches)")
        else:
            for match in r.data["matches"]:
                print(f"{match['kind']}  {match['path']}:{match['line']}  [{match['score']}]")
                if match["snippet"]:
                    print(f"  {match['snippet']}")
        return 0 if r.ok else 1
    print("error: knowledge subcommand required (add|list|search)", file=sys.stderr)
    return 2


def _cmd_reference(args) -> int:
    from aiflow.tools.reference import add_reference, index_references, list_references

    t0 = time.monotonic()
    profile = _profile_or_resolve(getattr(args, "profile", None))
    if not profile:
        print("error: no profile found; pass --profile <path> or run aiflow init", file=sys.stderr)
        return 2
    cmd = getattr(args, "reference_cmd", None)
    if cmd == "add":
        r = add_reference(
            profile,
            path=args.path,
            title=args.title,
            ref_type=args.ref_type,
            copy=args.copy,
        )
        _record_cli("reference", r, t0, profile=profile, action="add")
        if args.json or not r.ok:
            print(r.to_json())
        else:
            entry = r.data["reference"]
            where = entry.get("stored_path") or entry.get("source_path")
            dup = " (already indexed)" if r.data.get("duplicate") else ""
            print(f"reference added: {entry['title']}{dup} -> {where}")
        return 0 if r.ok else 1
    if cmd == "list":
        r = list_references(profile)
        _record_cli("reference", r, t0, profile=profile, action="list")
        if args.json or not r.ok:
            print(r.to_json())
        elif not r.data["references"]:
            print("(no references)")
        else:
            for entry in r.data["references"]:
                where = entry.get("stored_path") or entry.get("source_path")
                print(f"{entry['id']}  {entry['type']}  {entry['title']}  {where}")
        return 0 if r.ok else 1
    if cmd == "index":
        r = index_references(profile)
        _record_cli("reference", r, t0, profile=profile, action="index")
        if args.json or not r.ok:
            print(r.to_json())
        else:
            print(
                f"references indexed: {r.data['refreshed']}/{r.data['count']} "
                f"(missing {r.data['missing']}, rag_eligible {r.data['rag_eligible']})"
            )
        return 0 if r.ok else 1
    print("error: reference subcommand required (add|list|index)", file=sys.stderr)
    return 2


def _cmd_company(args) -> int:
    from aiflow.tools.company import company_info, init_company, purge_company_data

    t0 = time.monotonic()
    cmd = getattr(args, "company_cmd", None)
    if cmd == "init":
        r = init_company(
            args.name, vault_root=args.vault_root, dry_run=args.dry_run,
        )
        _record_cli("company", r, t0, action="init")
        print(r.to_json())
    elif cmd == "show":
        r = company_info(args.profile)
        _record_cli("company", r, t0, profile=args.profile, action="show")
        if args.json or not r.ok:
            print(r.to_json())
        else:
            data = r.data
            print(f"company:        {data.get('name') or '(none)'}")
            print(f"data_root:      {data.get('data_root') or '(global)'}")
            print(f"workspace_dir:  {data.get('workspace_dir')}")
            print(f"purge_on_switch:{data.get('purge_on_switch')}")
    elif cmd == "purge":
        r = purge_company_data(
            args.data_root, yes=args.yes,
            company=args.company, vault_root=args.vault_root,
            confirm=args.confirm,
        )
        _record_cli("company", r, t0, action="purge")
        print(r.to_json())
    else:
        print("error: company subcommand required (init/show/purge)", file=sys.stderr)
        return 2
    return 0 if r.ok else 1


def _cmd_dmesg(profile: str, lines: int) -> int:
    from aiflow.tools.telemetry import dmesg
    t0 = time.monotonic()
    r = dmesg(profile, lines=lines)
    _record_cli("dmesg", r, t0, profile=profile)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_brief(
    project_dir: str | None,
    profile: str | None,
    as_json: bool,
    project: str | None = None,
    vault_root: str | None = None,
    data_root: str | None = None,
    delta: bool = False,
) -> int:
    _ = data_root
    if delta:
        from aiflow.tools.project_state import brief_delta, render_delta

        if not project:
            print(json.dumps({
                "ok": False,
                "errors": [{"type": "env", "message": "--delta requires --project"}],
            }, ensure_ascii=False))
            return 2
        r = brief_delta(project, vault_root=vault_root)
        if as_json:
            print(r.to_json())
        elif r.ok:
            print(render_delta(r.data))
        else:
            print(r.to_json(), file=sys.stderr)
        return 0 if r.ok else 1

    from aiflow.tools.brief import brief, render_brief

    if project and not profile:
        from aiflow.tools.state import load_state

        st = load_state(project, vault_root=vault_root)
        if not st.ok:
            print(st.to_json())
            return 1
        state = (st.data or {}).get("state") or {}
        profile = str(
            ((state.get("project") or {}).get("execution") or {}).get("profile") or ""
        ) or None
        if not profile:
            print(json.dumps({
                "ok": False,
                "errors": [{"type": "env", "message": f"project {project!r} has no execution.profile"}],
            }, ensure_ascii=False))
            return 1
    if not profile:
        # 与 doctor 一致：cwd/项目目录能解析到 profile 时自动使用，避免误报 deploy gaps。
        from aiflow.core.profile import resolve_profile_path
        found = resolve_profile_path(Path(project_dir) if project_dir else Path.cwd())
        profile = str(found) if found else None
    t0 = time.monotonic()
    r = brief(project_dir=project_dir, profile_path=profile)
    _record_cli("brief", r, t0, profile=profile, project_dir=project_dir)
    if as_json or not r.ok:
        print(r.to_json())
    else:
        print(render_brief(r.data))
    return 0 if r.ok else 1


def _cmd_doctor(profile: str | None, target: bool, as_json: bool) -> int:
    from aiflow.doctor.checks import run_doctor
    from aiflow.doctor.report import render
    if not profile:
        # 与 MCP doctor 一致：cwd 能解析到 profile 时自动使用。
        from aiflow.core.profile import resolve_profile_path
        found = resolve_profile_path(Path.cwd())
        profile = str(found) if found else None
    if target and not profile:
        print("error: --target requires --profile", file=sys.stderr)
        return 2
    t0 = time.monotonic()
    report = run_doctor(profile, check_target_host=target)
    _record_cli("doctor", report, t0, profile=profile)
    if as_json:
        # 与其他 CLI 命令一致：ok/tool_name/data/errors 信封；
        # 具体检查项在 data 下（此前是顶层，脚本按统一信封解析会失败）。
        from aiflow.core.result import make_failure, make_success
        payload = report.to_dict()
        if report.ready_ok:
            result = make_success("doctor", data=payload)
        else:
            errors = [
                {"type": "env", "message": f"{i.name}: {i.message}"}
                for i in report.items if i.status == "fail"
            ] or [
                {"type": "env", "message": f"doctor: not ready: {m}"}
                for m in (report.ready or {}).get("missing", [])
            ] or [{"type": "env", "message": "doctor: NEEDS ATTENTION"}]
            result = make_failure("doctor", data=payload, errors=errors)
        print(result.to_json())
    else:
        print(render(report))
    return 0 if report.ready_ok else 1


def _cmd_analyze(profile: str, force: bool) -> int:
    from aiflow.cognition.analyze import analyze_project
    r = analyze_project(profile, force=force)
    print(r.to_json())
    return 0 if r.ok else 1


def _format_setup_result(result) -> str:
    data = result.to_dict()
    if result.ok:
        payload = data.get("data", {})
        prefix = "DRY-RUN" if payload.get("dry_run") else "OK"
        return f"[{prefix}] " + json.dumps(payload, ensure_ascii=False)
    return "[FAILED] " + json.dumps(data.get("errors", []), ensure_ascii=False)


def _render_setup_status(data: dict) -> str:
    mcp = data.get("mcp") or {}
    skills = data.get("skills") or {}
    rag = data.get("rag") or {}
    py = data.get("python") or {}
    rt = data.get("runtime") or {}
    lines = [
        f"aiflow setup status (v{data.get('aiflow_version')})",
        f"python: {py.get('version')} {py.get('executable')}",
        f"runtime: {'green ' + str(rt.get('launcher')) if rt.get('is_green') else rt.get('expected_command')}",
        "",
        f"MCP: registered={mcp.get('registered')} command_exists={mcp.get('command_exists')} "
        f"matches_expected={mcp.get('matches_expected')} stale={mcp.get('stale')}",
        f"  config: {mcp.get('config')}",
        f"  command: {mcp.get('command') or '(none)'}",
        f"  expected: {rt.get('expected_command')}",
        "",
        f"skills: installed={len(skills.get('installed') or [])} "
        f"missing={skills.get('missing') or []} outdated={skills.get('outdated') or []}",
        f"  root: {skills.get('root')}",
        "",
        f"RAG: available={rag.get('available')} missing={rag.get('missing') or []}",
        "",
        "next actions:",
    ]
    actions = data.get("actions") or []
    lines += [f"- {a}" for a in actions] if actions else ["- none"]
    return "\n".join(lines)


def _cmd_setup(
    install_cc_skills: bool = False,
    uninstall_cc_skills: bool = False,
    uninstall_mcp: bool = False,
    dry_run: bool = False,
    force: bool = False,
    status: bool = False,
    json_out: bool = False,
    strict: bool = False,
    seed_vault: bool = False,
    vault_root: str | None = None,
    seed_status: bool = False,
    seed_upgrade: bool = False,
    yes: bool = False,
    default_workspace: str | None = None,
    show_defaults: bool = False,
    ui_autostart: bool = False,
    no_ui_autostart: bool = False,
    ui_port: int | None = None,
) -> int:
    """注册全局 MCP；可选安装/卸载全局 CC skills；可单独移除 MCP 条目。"""
    from aiflow.tools import cc_skills
    from aiflow.core import defaults as path_defaults

    if ui_autostart or no_ui_autostart:
        if show_defaults or default_workspace or status or seed_vault or install_cc_skills or uninstall_cc_skills or uninstall_mcp:
            print("error: --ui-autostart/--no-ui-autostart cannot be combined with other setup actions", file=sys.stderr)
            return 2
        result = path_defaults.set_ui_autostart(
            ui_autostart, port=ui_port, dry_run=dry_run,
        )
        if json_out:
            print(json.dumps(result, ensure_ascii=False))
        else:
            state = "planned" if result["dry_run"] else "written"
            print(f"ui.autostart {state}: {result['path']}")
            print(f"  autostart: {result['content'].get('ui', {}).get('autostart')}")
            if ui_port is not None:
                print(f"  port:      {ui_port}")
            print("  由 `aiflow ui ensure` 或 VS Code task 读取；setup 不会自动启动常驻进程。")
        return 0

    if show_defaults:
        if default_workspace or status or seed_vault or install_cc_skills or uninstall_cc_skills or uninstall_mcp:
            print("error: --show-defaults cannot be combined with other setup actions", file=sys.stderr)
            return 2
        effective = {
            "defaults_file": str(path_defaults.defaults_path()),
            "configured": path_defaults.load_defaults(),
            "effective_vault_root": str(path_defaults.resolve_vault_root()),
            "effective_data_root": str(path_defaults.resolve_data_root()),
        }
        if json_out:
            print(json.dumps(effective, ensure_ascii=False))
        else:
            print(f"defaults file:        {effective['defaults_file']}")
            print(f"configured vault:     {effective['configured'].get('vault_root') or '(none)'}")
            print(f"configured data:      {effective['configured'].get('data_root') or '(none)'}")
            print(f"effective vault root: {effective['effective_vault_root']}")
            print(f"effective data root:  {effective['effective_data_root']}")
        return 0

    if default_workspace:
        if status or seed_vault or install_cc_skills or uninstall_cc_skills or uninstall_mcp:
            print("error: --default-workspace cannot be combined with other setup actions", file=sys.stderr)
            return 2
        vault, data = path_defaults.workspace_defaults(default_workspace)
        if not vault.is_dir():
            print(f"error: vault directory not found: {vault}", file=sys.stderr)
            return 2
        if not data.is_dir():
            print(f"error: data directory not found: {data}", file=sys.stderr)
            return 2
        result = path_defaults.write_defaults(vault, data, dry_run=dry_run)
        if json_out:
            print(json.dumps(result, ensure_ascii=False))
        else:
            state = "planned" if result["dry_run"] else "written"
            print(f"default workspace {state}: {result['path']}")
            print(f"  vault_root: {vault}")
            print(f"  data_root:  {data}")
            if result["dry_run"]:
                print("  (--dry-run: no file changed)")
            else:
                print("  新进程（CLI/MCP）将默认使用这些路径；已有 MCP 需重启后生效。")
        return 0

    if (seed_vault or seed_status or seed_upgrade) and (
        status or install_cc_skills or uninstall_cc_skills or uninstall_mcp
    ):
        print(
            "error: seed flags cannot be combined with --status/--install/--uninstall flags",
            file=sys.stderr,
        )
        return 2
    if (seed_status or seed_upgrade) and seed_vault:
        print("error: --seed-vault cannot be combined with --seed-status/--seed-upgrade", file=sys.stderr)
        return 2

    if seed_status or seed_upgrade:
        from aiflow.core.paths import default_vault_root
        from aiflow.core.vault_seed import seed_status as do_seed_status
        from aiflow.core.vault_seed import seed_upgrade as do_seed_upgrade

        target = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
        if seed_status:
            result = do_seed_status(target)
        else:
            result = do_seed_upgrade(
                target, dry_run=dry_run or not yes, force=force,
            )
        if json_out:
            print(json.dumps(result, ensure_ascii=False))
        elif not result.get("ok"):
            print(f"error: {result.get('error')}", file=sys.stderr)
        elif seed_status:
            print(f"seed status: {result['vault']}")
            for state, count in sorted((result.get("counts") or {}).items()):
                print(f"  {state}: {count}")
            for entry in result.get("entries") or []:
                if entry.get("status") != "current":
                    print(f"  {entry['status']:16} {entry['path']}")
        else:
            mode = "planned" if result.get("dry_run") else "done"
            print(f"seed upgrade {mode}: {result['vault']}")
            for path in result.get("copied") or []:
                print(f"  copy {path}")
            for path in result.get("conflicts") or []:
                print(f"  conflict (use --force to overwrite) {path}")
            for state, count in sorted((result.get("counts") or {}).items()):
                print(f"  {state}: {count}")
        return 0 if result.get("ok") else 1

    if seed_vault:
        from aiflow.core.paths import default_vault_root
        from aiflow.core.vault_seed import seed_vault as do_seed

        target = Path(vault_root).expanduser().resolve() if vault_root else default_vault_root()
        result = do_seed(target, force=force, dry_run=dry_run)
        if json_out:
            print(json.dumps(result, ensure_ascii=False))
        else:
            state = "planned" if result.get("dry_run") else "done"
            print(f"vault seed {state}: {result.get('vault')}")
            print(f"  source: {result.get('source')}")
            for item in result.get("seeded") or []:
                print(f"  seeded {item.get('name')}: {item.get('files')} file(s)")
            for item in result.get("skipped") or []:
                print(f"  skipped {item.get('name')}: {item.get('reason')}")
            for warning in result.get("warnings") or []:
                print(f"  warning: {warning}")
            if not result.get("ok"):
                print(f"  error: {result.get('error')}", file=sys.stderr)
        return 0 if result.get("ok") else 1

    if status and (install_cc_skills or uninstall_cc_skills or uninstall_mcp):
        print("error: --status cannot be combined with install/uninstall flags", file=sys.stderr)
        return 2
    if status:
        result = cc_skills.setup_status()
        if json_out:
            print(result.to_json())
        elif result.ok:
            print(_render_setup_status(result.data))
        else:
            print(_format_setup_result(result))
        if not result.ok:
            return 1
        return 1 if (strict and int(result.data.get("issues") or 0) > 0) else 0

    if install_cc_skills and (uninstall_cc_skills or uninstall_mcp):
        print(
            "error: --install-cc-skills and --uninstall-* are mutually exclusive",
            file=sys.stderr,
        )
        return 2

    if uninstall_cc_skills or uninstall_mcp:
        ok = True
        if uninstall_mcp:
            result = cc_skills.unregister_mcp(dry_run=dry_run)
            print(_format_setup_result(result))
            ok = ok and result.ok
        if uninstall_cc_skills:
            result = cc_skills.uninstall_cc_skills(dry_run=dry_run, force=force)
            print(_format_setup_result(result))
            ok = ok and result.ok
        return 0 if ok else 1

    ok = True
    result = cc_skills.register_mcp(dry_run=dry_run)
    print(_format_setup_result(result))
    ok = ok and result.ok

    if install_cc_skills:
        result = cc_skills.install_cc_skills(dry_run=dry_run, force=force)
        print(_format_setup_result(result))
        ok = ok and result.ok

    return 0 if ok else 1


def _cmd_hooks(args) -> int:
    """P4-6：安装/卸载/检查 Claude Code write guard（默认 dry-run）。"""
    from aiflow.tools import hooks

    cmd = args.hooks_cmd
    if cmd == "install":
        result = hooks.install(
            home=args.home,
            settings_path=args.settings,
            dry_run=not args.yes,
            vault_root=args.vault_root,
            data_root=args.data_root,
            extra_allowed=args.allow_root,
            extra_globs=args.allow_glob,
            conductor_roots=args.conductor_root,
        )
    elif cmd == "uninstall":
        result = hooks.uninstall(
            home=args.home,
            settings_path=args.settings,
            dry_run=not args.yes,
        )
    elif cmd == "refresh-policy":
        result = hooks.refresh_policy(
            home=args.home,
            dry_run=not args.yes,
            vault_root=args.vault_root,
            data_root=args.data_root,
            extra_allowed=args.allow_root,
            extra_globs=args.allow_glob,
            conductor_roots=args.conductor_root,
        )
    elif cmd == "status":
        result = hooks.status(home=args.home, settings_path=args.settings)
    else:
        return 2

    print(result.to_json())
    return 0 if result.ok else 1


def _cmd_rag_index(
    profile: str | None,
    force: bool,
    max_files: int | None = None,
    max_chunks: int | None = None,
    batch_size: int = 32,
) -> int:
    if not profile:
        from aiflow.core.profile import resolve_profile_path
        p = resolve_profile_path()
        if not p:
            print("❌ 当前目录未找到关联的 profile.yaml，请先执行 aiflow init .")
            return 1
        profile = str(p)
        print(f"🔍 自动找到当前项目配置: {profile}")
    from aiflow.cognition.rag.indexer import build_index
    r = build_index(
        profile, force=force, max_files=max_files,
        max_chunks=max_chunks, batch_size=batch_size,
    )
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_rag_search(profile: str | None, query: str, top_k: int) -> int:
    if not profile:
        from aiflow.core.profile import resolve_profile_path
        p = resolve_profile_path()
        if not p:
            print("❌ 当前目录未找到关联的 profile.yaml，请先执行 aiflow init .")
            return 1
        profile = str(p)
        print(f"🔍 自动找到当前项目配置: {profile}")
    from aiflow.cognition.rag.retriever import search_code
    r = search_code(profile, query, top_k=top_k)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_rag_index_ds(profile: str | None, pdf_path: str | None) -> int:
    if not profile:
        from aiflow.core.profile import resolve_profile_path
        p = resolve_profile_path()
        if not p:
            print("❌ 当前目录未找到关联的 profile.yaml，请先执行 aiflow init .")
            return 1
        profile = str(p)
        print(f"🔍 自动找到当前项目配置: {profile}")
    from aiflow.cognition.rag.indexer import build_datasheet_index
    r = build_datasheet_index(profile, pdf_path=pdf_path)
    print(r.to_json())
    return 0 if r.ok else 1

def _cmd_rag_search_ds(profile: str | None, query: str, top_k: int) -> int:
    if not profile:
        from aiflow.core.profile import resolve_profile_path
        p = resolve_profile_path()
        if not p:
            print("❌ 当前目录未找到关联的 profile.yaml，请先执行 aiflow init .")
            return 1
        profile = str(p)
        print(f"🔍 自动找到当前项目配置: {profile}")
    from aiflow.cognition.rag.retriever import search_datasheet
    r = search_datasheet(profile, query, top_k=top_k)
    print(r.to_json())
    return 0 if r.ok else 1

def _cmd_rag_status(profile: str | None) -> int:
    if not profile:
        from aiflow.core.profile import resolve_profile_path
        p = resolve_profile_path()
        if not p:
            print("❌ 当前目录未找到关联的 profile.yaml，请先执行 aiflow init .")
            return 1
        profile = str(p)
        print(f"🔍 自动找到当前项目配置: {profile}")
    from aiflow.cognition.rag.retriever import rag_status
    r = rag_status(profile)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_retrieve(profile: str, query: str, top_k: int) -> int:
    from aiflow.cognition.retrieve import retrieve_context
    r = retrieve_context(profile, query, top_k=top_k)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_init(project_dir: str, output: str | None, force: bool) -> int:
    from aiflow.tools.init import init_project
    r = init_project(project_dir, output_dir=output, force=force)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_project(args) -> int:
    from aiflow.tools.project import attach_project
    if args.project_cmd == "attach":
        r = attach_project(
            args.code_root,
            name=args.name,
            company=args.company,
            industry=args.industry,
            mode=args.mode,
            docs_paths=args.docs_path,
            vault_root=args.vault_root,
            data_root=args.data_root,
            dry_run=args.dry_run,
        )
        print(r.to_json())
        return 0 if r.ok else 1
    if args.project_cmd == "migrate":
        from aiflow.tools.migrate import migrate_project
        r = migrate_project(
            args.project,
            vault_root=args.vault_root,
            workspace=args.workspace,
            data_root=args.data_root,
            dry_run=not args.yes,
        )
        print(r.to_json())
        return 0 if r.ok else 1
    if args.project_cmd == "rollback":
        from aiflow.tools.migrate import rollback_migration
        r = rollback_migration(
            args.project, args.manifest, vault_root=args.vault_root,
        )
        print(r.to_json())
        return 0 if r.ok else 1
    if args.project_cmd == "remember":
        from aiflow.tools.memory import remember
        r = remember(
            args.project, type=args.type, title=args.title, summary=args.summary,
            details=args.details, source=args.source, anchors=args.anchor,
            confidence=args.confidence, task=args.task,
            vault_root=args.vault_root, yes=args.yes,
        )
        print(r.to_json())
        return 0 if r.ok else 1
    if args.project_cmd == "memory":
        from aiflow.tools.memory import list_memory
        from aiflow.tools.memory_store import backfill_memory

        if args.memory_cmd == "list":
            r = list_memory(args.project, vault_root=args.vault_root)
        elif args.memory_cmd == "backfill":
            r = backfill_memory(
                args.project, vault_root=args.vault_root, dry_run=args.dry_run,
            )
        elif args.memory_cmd == "index":
            from aiflow.cognition.rag.memory_index import build_memory_index

            r = build_memory_index(args.project, vault_root=args.vault_root)
        elif args.memory_cmd == "supersede":
            from aiflow.tools.memory_store import supersede_memory

            r = supersede_memory(
                args.project, args.id, by=args.by, reason=args.reason,
                vault_root=args.vault_root, dry_run=not args.yes,
            )
        elif args.memory_cmd == "merge":
            from aiflow.tools.memory_store import merge_memory

            r = merge_memory(
                args.project, args.older, args.newer, reason=args.reason,
                vault_root=args.vault_root, dry_run=not args.yes,
            )
        elif args.memory_cmd == "import-docs":
            from aiflow.tools.memory_store import import_docs_memory

            r = import_docs_memory(
                args.project, args.path, vault_root=args.vault_root,
                dry_run=args.dry_run, max_files=args.max_files,
            )
        elif args.memory_cmd == "due":
            from aiflow.tools.memory_store import due_memory

            r = due_memory(
                args.project, today=args.today, vault_root=args.vault_root,
            )
        elif args.memory_cmd == "doctor":
            from aiflow.tools.memory_store import doctor_memory

            r = doctor_memory(args.project, vault_root=args.vault_root)
        elif args.memory_cmd == "conflicts":
            from aiflow.tools.memory_store import memory_conflicts

            r = memory_conflicts(args.project, vault_root=args.vault_root)
        else:
            print(
                "error: project memory <subcommand> required "
                "(list/backfill/import-docs/index/supersede/merge/due/doctor/conflicts)",
                file=sys.stderr,
            )
            return 2
        print(r.to_json())
        return 0 if r.ok else 1
    if args.project_cmd == "candidates":
        from aiflow.tools.memory_candidates import (
            confirm_candidates,
            discard_candidates,
            list_candidates,
        )

        if args.candidates_cmd == "list":
            r = list_candidates(args.project, vault_root=args.vault_root)
        elif args.candidates_cmd == "confirm":
            r = confirm_candidates(
                args.project, args.file,
                candidate_id=args.id,
                vault_root=args.vault_root,
                yes=args.yes,
            )
        elif args.candidates_cmd == "discard":
            r = discard_candidates(
                args.project, args.file,
                candidate_id=args.id,
                reason=args.reason,
                vault_root=args.vault_root,
                yes=args.yes,
            )
        else:
            print("error: project candidates <subcommand> required (list/confirm/discard)", file=sys.stderr)
            return 2
        print(r.to_json())
        return 0 if r.ok else 1
    if args.project_cmd == "index":
        from aiflow.tools.project_index import (
            build_global_index,
            build_graph,
            build_index,
            show_global_index,
            show_index,
        )

        if args.index_cmd == "build":
            if args.all:
                r = build_global_index(vault_root=args.vault_root)
            elif args.project:
                r = build_index(args.project, vault_root=args.vault_root)
            else:
                print("error: pass --project <p> or --all", file=sys.stderr)
                return 2
        elif args.index_cmd == "show":
            if args.all:
                r = show_global_index(vault_root=args.vault_root)
            elif args.project:
                r = show_index(args.project, vault_root=args.vault_root)
            else:
                print("error: pass --project <p> or --all", file=sys.stderr)
                return 2
        elif args.index_cmd == "graph":
            r = build_graph(
                args.project, vault_root=args.vault_root, fmt=args.format,
            )
        else:
            print("error: project index <subcommand> required (build/show)", file=sys.stderr)
            return 2
        print(r.to_json())
        return 0 if r.ok else 1
    if args.project_cmd == "sync-profile":
        from aiflow.tools.project import sync_profile_name
        r = sync_profile_name(
            args.project,
            vault_root=args.vault_root,
            yes=args.yes,
        )
        print(r.to_json())
        return 0 if r.ok else 1
    print("error: project <subcommand> required "
          "(attach/migrate/rollback/remember/memory/candidates/sync-profile)",
          file=sys.stderr)
    return 2


def _cmd_state(args) -> int:
    from aiflow.tools.state import load_state, set_state
    if args.state_cmd == "show":
        r = load_state(args.project, vault_root=args.vault_root)
    elif args.state_cmd == "set":
        r = set_state(
            args.project,
            phase=args.phase,
            role=args.role,
            mode=args.mode,
            playbook=args.playbook,
            vault_root=args.vault_root,
            dry_run=args.dry_run,
        )
        # PROJECT.md 是派生视图：state set 后同步 phase/role/playbook。
        if r.ok and not args.dry_run:
            loaded = load_state(args.project, vault_root=args.vault_root)
            if loaded.ok:
                from aiflow.tools.project import update_project_md
                update_project_md(
                    args.project,
                    loaded.data["state"],
                    vault_root=args.vault_root,
                )
    elif args.state_cmd == "update":
        from aiflow.tools.project_state import state_update

        r = state_update(
            args.project,
            vault_root=args.vault_root,
            read=args.read,
            understood=args.understood,
            summary=args.summary,
            task=args.task,
            stage=args.stage,
            next_actions=args.next_actions,
            max_files=args.max_files,
            dry_run=args.dry_run,
        )
    else:
        print("error: state <subcommand> required (show/set/update)", file=sys.stderr)
        return 2
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_handoff(args) -> int:
    from aiflow.tools.handoff import add_handoff, check_handoff, init_handoff, list_handoffs
    if args.handoff_cmd == "init":
        r = init_handoff(
            args.project, args.task,
            vault_root=args.vault_root, force=args.force,
        )
    elif args.handoff_cmd == "check":
        r = check_handoff(
            args.project, args.task, args.next_stage,
            vault_root=args.vault_root,
        )
    elif args.handoff_cmd == "list":
        r = list_handoffs(args.project, vault_root=args.vault_root)
    elif args.handoff_cmd == "add":
        text = sys.stdin.read() if args.file == "-" else None
        r = add_handoff(
            args.project, args.task,
            text=text,
            source_path=None if args.file == "-" else args.file,
            name=args.name,
            role=args.role,
            status=args.status,
            vault_root=args.vault_root,
            force=args.force,
        )
    else:
        print("error: handoff <subcommand> required (init/check/list/add)", file=sys.stderr)
        return 2
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_docs(args) -> int:
    from aiflow.tools.docs import lint_docs, new_doc
    if args.docs_cmd == "new":
        r = new_doc(
            args.project, args.type, args.title, task=args.task,
            vault_root=args.vault_root, yes=args.yes,
        )
    elif args.docs_cmd == "lint":
        r = lint_docs(args.project, vault_root=args.vault_root)
    else:
        print("error: docs <subcommand> required (new/lint)", file=sys.stderr)
        return 2
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_import(args) -> int:
    from aiflow.core.crypto import resolve_passphrase
    from aiflow.tools.importer import import_bundle
    try:
        passphrase = resolve_passphrase(args.passphrase_file) if args.decrypt else None
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "errors": [{"type": "env", "message": str(exc)}]},
                         ensure_ascii=False))
        return 1
    r = import_bundle(
        args.bundle, vault_root=args.vault_root, project=args.project,
        dry_run=(args.dry_run or not args.yes),
        decrypt=args.decrypt, passphrase=passphrase,
    )
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_scaffold(args) -> int:
    from aiflow.tools.scaffold import rollback_scaffold, scaffold_project
    if args.scaffold_cmd == "create":
        r = scaffold_project(
            args.dest, args.template, name=args.name,
            dry_run=(args.dry_run or not args.yes),
        )
    elif args.scaffold_cmd == "rollback":
        r = rollback_scaffold(
            args.dest, manifest_path=args.manifest,
            dry_run=(args.dry_run or not args.yes),
        )
    else:
        print("error: scaffold <subcommand> required (create/rollback)", file=sys.stderr)
        return 2
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_career(args) -> int:
    from aiflow.tools.career import (
        due, import_markdown, learning_update, mentor_close, mentor_open,
        question_update, reflect, review, status,
    )
    if args.career_cmd == "status":
        r = status(vault_root=args.vault_root)
    elif args.career_cmd == "reflect":
        r = reflect(
            args.task, args.title, args.summary,
            teach_backs=args.teach_back, architecture=args.architecture,
            cross_industry=args.cross_industry, questions=args.question,
            vault_root=args.vault_root, yes=args.yes,
        )
    elif args.career_cmd == "due":
        r = due(as_of=args.as_of, vault_root=args.vault_root)
    elif args.career_cmd == "mentor":
        if args.mentor_cmd == "open":
            r = mentor_open(
                date_str=args.date_str, force=args.force,
                vault_root=args.vault_root, yes=args.yes,
            )
        else:
            r = mentor_close(
                date_str=args.date_str, feedback=args.feedback,
                summary=args.summary, vault_root=args.vault_root, yes=args.yes,
            )
    elif args.career_cmd == "review":
        r = review(
            quarter=args.quarter, summary=args.summary, force=args.force,
            vault_root=args.vault_root, yes=args.yes,
        )
    elif args.career_cmd == "question":
        r = question_update(
            args.question_id, args.status, note=args.note,
            vault_root=args.vault_root, yes=args.yes,
        )
    elif args.career_cmd == "learning":
        r = learning_update(
            args.learning_id, args.status, topic=args.topic,
            review_at=args.review_at, vault_root=args.vault_root, yes=args.yes,
        )
    elif args.career_cmd == "import":
        r = import_markdown(
            competency_path=args.competency, learning_path=args.learning,
            review_at=args.review_at, vault_root=args.vault_root, yes=args.yes,
        )
    else:
        print("error: career <subcommand> required", file=sys.stderr)
        return 2
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_usage(args) -> int:
    from aiflow.tools.usage import (
        render_report,
        usage_import,
        usage_report,
        usage_status,
    )

    if args.usage_cmd == "status":
        r = usage_status(project=args.project, vault_root=args.vault_root)
    elif args.usage_cmd == "import":
        r = usage_import(
            transcript=args.transcript,
            project=args.project,
            task=args.task,
            stage=args.stage,
            role=args.role,
            session=args.session,
            source=args.source,
            vault_root=args.vault_root,
            dry_run=args.dry_run,
            latest=args.latest,
            cc_project_root=args.cc_project_root,
            since=args.since,
            until=args.until,
            force=args.force,
            include_subagents=getattr(args, "include_subagents", True),
        )
    else:
        r = usage_report(
            project=args.project,
            task=args.task,
            stage=args.stage,
            by=args.by,
            vault_root=args.vault_root,
        )
    if args.json:
        print(r.to_json())
    elif r.ok:
        if args.usage_cmd == "import":
            print(json.dumps(r.data, ensure_ascii=False, indent=2))
        else:
            print(render_report(r.data))
    else:
        print(r.to_json(), file=sys.stderr)
    return 0 if r.ok else 1


def _cmd_dashboard(args) -> int:
    from aiflow.tools.dashboard import dashboard, serve_dashboard
    if args.serve:
        if args.html or args.json:
            print("error: --serve cannot be combined with --html/--json", file=sys.stderr)
            return 2
        r = serve_dashboard(
            args.project,
            vault_root=args.vault_root,
            event_limit=args.events,
            host=args.host,
            port=args.port,
            refresh_seconds=args.refresh,
        )
        print(r.to_json())
        return 0 if r.ok else 1
    if not args.project:
        print("error: --project is required unless --serve is used", file=sys.stderr)
        return 2
    r = dashboard(
        args.project, vault_root=args.vault_root, html_out=args.html,
        as_json=args.json, event_limit=args.events,
    )
    if r.ok and not args.html and not args.json:
        print(r.data.get("text", ""))
    else:
        print(r.to_json())
    return 0 if r.ok else 1


def _cmd_export(args) -> int:
    from aiflow.core.crypto import resolve_passphrase
    from aiflow.tools.export import export_project
    try:
        passphrase = resolve_passphrase(args.passphrase_file) if args.encrypt else None
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "errors": [{"type": "env", "message": str(exc)}]},
                         ensure_ascii=False))
        return 1
    r = export_project(
        args.project, vault_root=args.vault_root, out=args.out,
        dry_run=args.dry_run, force=args.force,
        encrypt=args.encrypt, passphrase=passphrase,
    )
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_audit(args) -> int:
    from aiflow.core.audit import audit_path, read_audit

    if args.audit_cmd != "list":
        return 2
    rows = read_audit(args.limit)
    print(json.dumps({
        "ok": True,
        "data": {"path": str(audit_path()), "events": rows, "count": len(rows)},
    }, ensure_ascii=False))
    return 0


def _cmd_pack(args) -> int:
    from aiflow.core.paths import TOOL_ROOT
    from aiflow.tools.packs import list_packs, show_pack, validate_packs

    vault_root = getattr(args, "vault_root", None)
    if vault_root is None:
        candidate = TOOL_ROOT / "vault"
        if candidate.is_dir():
            vault_root = candidate

    if args.pack_cmd == "list":
        r = list_packs(root=args.root)
    elif args.pack_cmd == "show":
        r = show_pack(args.name, root=args.root, vault_root=vault_root)
    elif args.pack_cmd == "validate":
        r = validate_packs(
            root=args.root, vault_root=vault_root,
            aiflow_version=getattr(args, "aiflow_version", None),
        )
    else:
        print("error: pack <subcommand> required (list/show/validate)", file=sys.stderr)
        return 2
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_stage(args) -> int:
    from aiflow.tools.stage import advance_stage
    if args.stage_cmd == "advance":
        r = advance_stage(
            args.project, args.task, args.next_stage,
            phase=args.phase, role=args.role,
            vault_root=args.vault_root, dry_run=args.dry_run,
        )
    else:
        print("error: stage <subcommand> required (advance)", file=sys.stderr)
        return 2
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_role(args) -> int:
    from aiflow.tools.roles import list_roles, show_role, validate_roles
    if args.role_cmd == "list":
        r = list_roles(vault_root=args.vault_root)
    elif args.role_cmd == "show":
        r = show_role(args.name, vault_root=args.vault_root)
    elif args.role_cmd == "validate":
        r = validate_roles(vault_root=args.vault_root)
    elif args.role_cmd == "guard":
        from aiflow.tools.roles import guard_role
        r = guard_role(
            args.role, args.action, tool=args.tool, vault_root=args.vault_root,
        )
    elif args.role_cmd == "eval":
        from aiflow.tools.role_eval import coverage, list_scenarios, record_score, summarize
        if args.eval_cmd == "list":
            r = list_scenarios(args.role, vault_root=args.vault_root)
        elif args.eval_cmd == "record":
            scores = {
                "reads_context": args.reads_context,
                "evidence": args.evidence,
                "missed_risks": args.missed_risks,
                "overreach": args.overreach,
                "actionable": args.actionable,
                "questions": args.questions,
            }
            r = record_score(
                args.role, args.scenario, scores,
                notes=args.notes, vault_root=args.vault_root, label=args.label,
            )
        elif args.eval_cmd == "summary":
            r = summarize(args.role, vault_root=args.vault_root, label=args.label)
        elif args.eval_cmd == "coverage":
            r = coverage(vault_root=args.vault_root, label=args.label)
        else:
            print("error: role eval <subcommand> required (list/record/summary/coverage)", file=sys.stderr)
            return 2
    else:
        print("error: role <subcommand> required (list/show/validate)", file=sys.stderr)
        return 2
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_edit(args) -> int:
    from aiflow.tools.asset_edit import (
        KINDS, create_asset, delete_asset, edit, history, rollback,
    )

    cmd = args.edit_cmd
    if cmd == "serve":
        from aiflow.tools.edit_server import serve_edit
        result = serve_edit(
            host=args.host, port=args.port,
            vault_root=args.vault_root, token=args.token,
        )
        print(result.to_json())
        return 0 if result.ok else 1
    if cmd == "create":
        result = create_asset(
            args.create_kind, args.name,
            from_file=args.from_file, vault_root=args.vault_root,
            yes=args.yes, force=args.force,
        )
    elif cmd == "delete":
        result = delete_asset(
            args.delete_kind, args.name,
            vault_root=args.vault_root, yes=args.yes,
        )
    elif cmd == "pending":
        from aiflow.tools.pending import apply_pending, list_pending
        if args.pending_cmd == "list":
            result = list_pending(vault_root=args.vault_root)
        elif args.pending_cmd == "apply":
            result = apply_pending(
                args.kind, args.name,
                vault_root=args.vault_root, yes=args.yes,
            )
        else:
            print("error: edit pending <subcommand> required (list/apply)", file=sys.stderr)
            return 2
    elif cmd in KINDS:
        result = edit(
            cmd,
            args.name,
            from_file=args.from_file,
            vault_root=args.vault_root,
            yes=args.yes,
            force=args.force,
        )
    elif cmd == "history":
        result = history(args.kind, args.name, vault_root=args.vault_root)
    elif cmd == "rollback":
        result = rollback(
            args.kind,
            args.name,
            version=args.version,
            vault_root=args.vault_root,
            yes=args.yes,
            force=args.force,
        )
    else:
        return 2
    print(result.to_json())
    return 0 if result.ok else 1


def _cmd_playbook(args) -> int:
    from aiflow.tools.playbooks import list_playbooks, show_playbook, validate_playbooks
    if args.playbook_cmd == "list":
        r = list_playbooks(vault_root=args.vault_root)
    elif args.playbook_cmd == "show":
        r = show_playbook(args.name, vault_root=args.vault_root)
    elif args.playbook_cmd == "validate":
        r = validate_playbooks(vault_root=args.vault_root)
    else:
        print("error: playbook <subcommand> required (list/show/validate)", file=sys.stderr)
        return 2
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_conductor(args) -> int:
    from aiflow.tools.conductor import (
        conductor_context,
        conductor_gate_approve,
        conductor_gate_status,
        conductor_lock_release,
        conductor_lock_status,
        conductor_role_end,
        conductor_role_start,
        conductor_stage_finish,
        conductor_stage_start,
        conductor_start,
        conductor_status,
        conductor_suggest,
    )
    if args.conductor_cmd == "status":
        r = conductor_status(
            profile=args.profile,
            project=args.project,
            vault_root=args.vault_root,
            data_root=args.data_root,
        )
        if args.json:
            print(r.to_json())
        elif r.ok:
            print(r.data.get("text") or r.to_json())
        else:
            print(r.to_json(), file=sys.stderr)
        return 0 if r.ok else 1
    if args.conductor_cmd == "suggest":
        r = conductor_suggest(
            profile=args.profile,
            project=args.project,
            vault_root=args.vault_root,
            data_root=args.data_root,
        )
        if args.json:
            print(r.to_json())
        elif r.ok:
            print(r.data.get("markdown") or r.to_json())
        else:
            print(r.to_json(), file=sys.stderr)
        return 0 if r.ok else 1
    if args.conductor_cmd == "stage":
        if args.stage_cmd == "start":
            r = conductor_stage_start(
                project=args.project,
                stage_id=args.stage,
                task=args.task,
                vault_root=args.vault_root,
                dry_run=args.dry_run,
            )
        else:
            r = conductor_stage_finish(
                project=args.project,
                stage_id=args.stage,
                task=args.task,
                status=args.status,
                evidence=args.evidence or None,
                tool_calls=args.tool_calls,
                tokens=getattr(args, "tokens", None),
                vault_root=args.vault_root,
                dry_run=args.dry_run,
                allow_placeholder=getattr(args, "allow_placeholder", False),
                allow_budget=getattr(args, "allow_budget", False),
                allow_loop=getattr(args, "allow_loop", False),
                report=args.report,
                repair_frontmatter=getattr(args, "repair_frontmatter", False),
                lean_escape=getattr(args, "lean_escape", False),
                lean_reason=getattr(args, "lean_reason", None),
                allow_skip_role=getattr(args, "allow_skip_role", False),
                usage_transcript=getattr(args, "usage_transcript", None),
                usage_latest=getattr(args, "usage_latest", False),
                usage_cc_project_root=getattr(args, "usage_cc_project_root", None),
                usage_force=getattr(args, "usage_force", False),
            )
        if args.json:
            print(r.to_json())
        elif r.ok:
            print(r.data.get("markdown") or r.to_json())
            for warning in r.data.get("warnings") or []:
                print(f"WARNING: {warning}", file=sys.stderr)
        else:
            print(r.to_json(), file=sys.stderr)
        return 0 if r.ok else 1
    if args.conductor_cmd == "role":
        if args.role_cmd == "start":
            r = conductor_role_start(
                project=args.project,
                stage_id=args.stage,
                role=args.role,
                task=args.task,
                tools=args.tool or None,
                allow_hat=args.allow_hat,
                execution=args.execution,
                reason=args.reason,
                allow_execution_override=args.allow_execution_override,
                vault_root=args.vault_root,
                dry_run=args.dry_run,
            )
        else:
            r = conductor_role_end(
                project=args.project,
                stage_id=args.stage,
                role=args.role,
                status=args.status,
                tool_calls=args.tool_calls,
                artifacts=args.artifact or None,
                report=args.report,
                task=args.task,
                vault_root=args.vault_root,
                dry_run=args.dry_run,
            )
        print(r.to_json())
        return 0 if r.ok else 1
    if args.conductor_cmd == "context":
        r = conductor_context(profile=args.profile, query=args.query, top_k=args.top_k)
        if args.json:
            print(r.to_json())
        elif r.ok:
            print(r.data.get("markdown") or r.to_json())
        else:
            print(r.to_json(), file=sys.stderr)
        return 0 if r.ok else 1
    if args.conductor_cmd == "lock":
        fn = conductor_lock_status if args.lock_cmd == "status" else conductor_lock_release
        r = fn(project=args.project, vault_root=args.vault_root)
        if args.json:
            print(r.to_json())
        elif not r.ok:
            print(r.to_json(), file=sys.stderr)
        else:
            data = r.data or {}
            if args.lock_cmd == "status":
                print(
                    f"lock: present={data.get('present')} fresh={data.get('fresh')} "
                    f"stage={(data.get('lock') or {}).get('stage')}"
                )
            else:
                print(f"lock released: {data.get('released')}")
        return 0 if r.ok else 1
    if args.conductor_cmd == "gate":
        if args.gate_cmd == "status":
            r = conductor_gate_status(project=args.project, vault_root=args.vault_root)
        else:
            r = conductor_gate_approve(
                project=args.project, gate=args.gate,
                reason=args.reason, vault_root=args.vault_root,
            )
        if args.json:
            print(r.to_json())
        elif not r.ok:
            print(r.to_json(), file=sys.stderr)
        else:
            if args.gate_cmd == "status":
                for gate in r.data.get("gates") or []:
                    state = "approved" if gate.get("approved") else "pending"
                    print(f"{gate.get('id')}: {state} (blocking={gate.get('blocking')})")
            else:
                print(f"gate approved: {r.data.get('gate')}")
        return 0 if r.ok else 1
    r = conductor_start(
        profile=args.profile,
        project=args.project,
        intent=args.intent,
        task=args.task,
        playbook=args.playbook,
        quick=args.quick,
        vault_root=args.vault_root,
        data_root=args.data_root,
        company=args.company,
        industry=args.industry,
        mode=args.mode,
        analyze=not args.no_analyze,
        attach=not args.no_attach,
        dry_run=args.dry_run,
        reuse_requirement_from=args.reuse_requirement_from,
        route_reason=args.route_reason,
        route_candidates=args.route_candidates,
        chosen_by=args.chosen_by,
    )
    if args.json:
        print(r.to_json())
    elif r.ok:
        print(r.data.get("packet") or r.to_json())
        for warning in r.data.get("warnings") or []:
            print(f"WARNING: {warning}", file=sys.stderr)
    else:
        print(r.to_json(), file=sys.stderr)
    return 0 if r.ok else 1


def _cmd_start(workflow_name: str, project: str, db: str, profile: str | None, log_file: str | None, symptom: str, service: str = "", intent: str = "debug_crash") -> int:
    from aiflow.core import runner, state
    _ensure_db(db)
    params: dict = {}
    if profile:
        params["profile"] = profile
    if log_file:
        params["local_log_path"] = log_file
    if symptom:
        params["symptom"] = symptom
    if service:
        params["service"] = service
    r = runner.start_workflow(db, workflow_name, project, params=params, intent=intent)
    if not r.ok:
        print(r.to_json())
        return 1
    task_id = r.data["task_id"]
    terminal = ("awaiting_input", "succeeded", "failed", "cancelled")
    deadline = time.time() + 60.0
    final_status = None
    while time.time() < deadline:
        t = state.get_task(db, task_id)
        if t.ok and t.data["status"] in terminal:
            final_status = t.data["status"]
            break
        time.sleep(0.1)
    if final_status is None:
        print(f"warning: task {task_id} did not reach a gate within 60s", file=sys.stderr)
    print(r.to_json())
    return 0 if final_status != "failed" else 1


def _cmd_status(task_id: str, db: str) -> int:
    from aiflow.core import state
    _ensure_db(db)
    r = state.get_task(db, task_id)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_cancel(task_id: str, db: str) -> int:
    from aiflow.core import runner
    _ensure_db(db)
    r = runner.cancel_task(db, task_id)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_submit(task_id: str, gate_id: str, answer_json: str, db: str) -> int:
    from aiflow.core import runner, state
    _ensure_db(db)
    try:
        answer = json.loads(answer_json)
    except Exception as e:
        print(f"error parsing answer JSON: {e}", file=sys.stderr)
        return 2
    r = runner.submit_gate(db, task_id, gate_id, answer)
    if not r.ok:
        print(r.to_json())
        return 1
    terminal = ("succeeded", "failed", "cancelled")
    deadline = time.time() + 60.0
    while time.time() < deadline:
        t = state.get_task(db, task_id)
        if t.ok and t.data["status"] in terminal:
            break
        time.sleep(0.1)
    print(r.to_json())
    return 0


# ---------------------------------------------------------------------------
# policy
# ---------------------------------------------------------------------------

def _cmd_policy_show(profile: str | None, as_json: bool) -> int:
    from aiflow.core.policy import make_policy_store
    root = _project_root_from_profile(profile)
    store = make_policy_store(root)
    data = store.show()
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    lines = [
        f"global:  {data['global_path']}",
        f"project: {data['project_path']}",
        "",
        "== global rules ==",
    ]
    if not data["global_rules"]:
        lines.append("  (none)")
    else:
        for k, v in data["global_rules"].items():
            lines.append(f"  {k}: mode={v['mode']} approved={v['approved']}")
    lines.append("")
    lines.append("== project rules ==")
    if not data["project_rules"]:
        lines.append("  (none)")
    else:
        for k, v in data["project_rules"].items():
            lines.append(f"  {k}: mode={v['mode']} approved={v['approved']}")
    print("\n".join(lines))
    return 0


def _cmd_policy_set(action: str, mode: str, scope: str, profile: str | None) -> int:
    from aiflow.core.policy import make_policy_store
    root = _project_root_from_profile(profile)
    if scope == "project" and root is None:
        print("error: --scope project requires --profile", file=sys.stderr)
        return 2
    store = make_policy_store(root)
    try:
        store.set_rule(action, mode, scope)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"policy rule set: {action} = {mode} ({scope})")
    return 0


def _cmd_policy_revoke(action: str, scope: str, profile: str | None) -> int:
    from aiflow.core.policy import make_policy_store
    root = _project_root_from_profile(profile)
    if scope == "project" and root is None:
        print("error: --scope project requires --profile", file=sys.stderr)
        return 2
    store = make_policy_store(root)
    if store.revoke(action, scope):
        print(f"policy rule revoked: {action} ({scope})")
        return 0
    print(f"policy rule not found: {action} ({scope})", file=sys.stderr)
    return 1


def _cmd_policy_approve(action: str, scope: str, profile: str | None) -> int:
    from aiflow.core.policy import make_policy_store
    root = _project_root_from_profile(profile)
    if scope == "project" and root is None:
        print("error: --scope project requires --profile", file=sys.stderr)
        return 2
    store = make_policy_store(root)
    if store.mark_approved(action, scope):
        print(f"policy rule approved: {action} ({scope})")
        return 0
    print(f"policy rule not found: {action} ({scope}) — set it first", file=sys.stderr)
    return 1


# ---------------------------------------------------------------------------
# 阶段 5：list / show / task-logs / stats / clean
# ---------------------------------------------------------------------------

def _cmd_list(db: str, status: str | None, project: str | None, limit: int) -> int:
    from aiflow.core import state
    _ensure_db(db)
    r = state.list_tasks(db, status=status, project=project, limit=limit)
    if not r.ok:
        print(r.to_json())
        return 1
    tasks = r.data["tasks"]
    if not tasks:
        print(f"(no tasks; db={db})")
        return 0
    print(f"{'task_id':<28} {'status':<16} {'project':<16} {'current_node':<20} {'tokens':>7}")
    print("-" * 92)
    for t in tasks:
        print(f"{t['task_id']:<28} {t['status']:<16} {t['project']:<16} "
              f"{(t.get('current_node') or '-'):<20} {t['token_used']:>7}")
    return 0


def _cmd_show(task_id: str, db: str) -> int:
    from aiflow.core import state, summary
    _ensure_db(db)
    t = state.get_task(db, task_id)
    if not t.ok:
        print(t.to_json())
        return 1

    md = summary.generate_summary(db, task_id)
    if md is None:
        print(f"error: cannot generate summary for {task_id}", file=sys.stderr)
        return 1
    print(md)

    # 如果磁盘上有 summary.md 就提示路径
    art_dir = Path(db).parent / "artifacts" / task_id
    md_path = art_dir / "summary.md"
    if md_path.exists():
        print(f"\n[summary file: {md_path}]")
    return 0


def _cmd_task_logs(task_id: str, db: str, preview_lines: int) -> int:
    from aiflow.core import state
    _ensure_db(db)
    t = state.get_task(db, task_id)
    if not t.ok:
        print(t.to_json())
        return 1

    arts = state.list_artifacts(db, task_id)
    if not arts.ok:
        print(arts.to_json())
        return 1
    items = arts.data["artifacts"]
    if not items:
        print(f"(no artifacts for {task_id})")
        return 0

    print(f"# Artifacts of {task_id} ({len(items)} total)")
    for a in items:
        size = a.get("size_bytes") or 0
        print(f"\n## [{a['type']}] {a.get('node') or '-'} — {size} bytes")
        print(f"   path: {a['path']}")
        p = Path(a["path"])
        if p.exists() and p.is_file():
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
                lines = text.splitlines()
                if len(lines) > preview_lines:
                    preview = lines[:preview_lines]
                    print(f"   preview (first {preview_lines} of {len(lines)} lines):")
                else:
                    preview = lines
                    print(f"   content ({len(lines)} lines):")
                for line in preview:
                    print(f"     {line}")
            except Exception as e:
                print(f"   (cannot read: {e})")
        else:
            print("   (file missing on disk)")
    return 0


def _cmd_stats(db: str, as_json: bool) -> int:
    from aiflow.core import state
    _ensure_db(db)

    all_tasks = state.list_tasks(db, limit=10000)
    if not all_tasks.ok:
        print(all_tasks.to_json())
        return 1
    tasks = all_tasks.data["tasks"]

    total = len(tasks)
    by_status: dict[str, int] = {}
    by_workflow: dict[str, int] = {}
    total_tokens = 0
    for t in tasks:
        by_status[t["status"]] = by_status.get(t["status"], 0) + 1
        by_workflow[t["workflow_name"]] = by_workflow.get(t["workflow_name"], 0) + 1
        total_tokens += t["token_used"]

    finished = [t for t in tasks if t["status"] in ("succeeded", "failed")]
    succeeded = sum(1 for t in finished if t["status"] == "succeeded")
    success_rate = (succeeded / len(finished)) if finished else 0.0

    result = {
        "total_tasks": total,
        "by_status": by_status,
        "by_workflow": by_workflow,
        "total_tokens": total_tokens,
        "success_rate": round(success_rate, 3),
    }

    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    print(f"total tasks:   {total}")
    print(f"total tokens:  {total_tokens}")
    print(f"success rate:  {success_rate:.1%} ({succeeded}/{len(finished)} finished)")
    print()
    print("by status:")
    for k, v in sorted(by_status.items()):
        print(f"  {k:<20} {v}")
    print()
    print("by workflow:")
    for k, v in sorted(by_workflow.items()):
        print(f"  {k:<20} {v}")
    return 0


def _cmd_ledger(profile: str | None, db: str | None, as_json: bool) -> int:
    from aiflow.core import ledger

    if profile:
        path = ledger.ledger_path_for_profile(profile)
    elif db:
        path = ledger.ledger_path_for_db(db)
    else:
        from aiflow.core.paths import default_workspace_dir

        path = ledger.ledger_path_for_workspace(default_workspace_dir())

    summary = ledger.summarize(path)
    if as_json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    print(f"ledger: {summary['path']}")
    print(f"tool calls:   {summary['tool_calls']}")
    print(f"output bytes: {summary['output_bytes']}")
    print(f"llm tokens (legacy): {summary['llm_tokens']}")
    print(f"retries:      {summary['retries']}")
    if summary["by_tool"]:
        print("by tool:")
        for name, count in summary["by_tool"].items():
            print(f"  {name:<12} {count}")
    return 0


def _cmd_clean(db: str, artifacts_days: int, yes: bool, purge: bool = False, global_cache: bool = False, proj_root: Path | None = None) -> int:
    """默认按 artifacts-days 清理过期日志；如果 purge=True，则彻底无痕卸载。"""
    if purge:
        import shutil
        if proj_root is not None:
            targets = [proj_root / ".aiflow"]
            print("=== 准备清理项目痕迹 ===")
            for t in targets:
                if t.exists():
                    print(f"  - 删除 {t}")
                    if yes:
                        if t.is_dir():
                            shutil.rmtree(t)
                        else:
                            t.unlink()
        else:
            print("=== 跳过项目目录清理（未指定 proj_root）===")
        
        # 清理全局 CC 配置
        claude_json = Path.home() / ".claude.json"
        if claude_json.exists():
            try:
                import json
                cdata = json.loads(claude_json.read_text(encoding="utf-8"))
                if "mcpServers" in cdata and "aiflow" in cdata["mcpServers"]:
                    print(f"  - 从全局 CC 配置中移除 aiflow")
                    if yes:
                        del cdata["mcpServers"]["aiflow"]
                        claude_json.write_text(json.dumps(cdata, indent=2, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass

        if global_cache:
            from aiflow.core.paths import DATA_DIR, TOOL_ROOT
            global_dir = DATA_DIR
            vault_dir = (TOOL_ROOT / "vault").resolve()
            gd = global_dir.resolve()
            if gd == vault_dir or vault_dir in gd.parents or gd in vault_dir.parents:
                print("refuse: DATA_DIR overlaps vault/; vault is never deleted")
                return 2
            if global_dir.exists():
                print(f"  - 删除全局资产目录 {global_dir}")
                if yes:
                    shutil.rmtree(global_dir)
                    
        if not yes:
            print("\n当前为 dry-run 模式，未实际删除。请加上 --yes 执行真删。")
        else:
            print("\n✅ 清理完成，aiflow 已无痕卸载！")
        return 0

    # 以下是原有的过期日志清理逻辑

    import sqlite3
    from datetime import datetime, timedelta, timezone

    _ensure_db(db)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=artifacts_days)).isoformat(timespec="seconds")

    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT artifact_id, path, created_at FROM artifacts WHERE created_at < ?",
            (cutoff,),
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        print(f"nothing to clean (cutoff={cutoff})")
        return 0

    print(f"would remove {len(rows)} artifact(s) older than {cutoff}:")
    to_delete_files: list[str] = []
    to_delete_ids: list[str] = []
    for r in rows:
        p = Path(r["path"])
        exists = p.exists()
        print(f"  [{r['created_at']}] {r['path']} (file exists: {exists})")
        to_delete_files.append(r["path"])
        to_delete_ids.append(r["artifact_id"])

    if not yes:
        print()
        print("dry-run: pass --yes to actually delete")
        return 0

    # 真删：先删文件，再删 DB 行
    deleted_files = 0
    for fp in to_delete_files:
        try:
            p = Path(fp)
            if p.exists():
                p.unlink()
                deleted_files += 1
        except Exception:
            pass

    conn = sqlite3.connect(db)
    try:
        conn.executemany(
            "DELETE FROM artifacts WHERE artifact_id = ?",
            [(aid,) for aid in to_delete_ids],
        )
        conn.commit()
    finally:
        conn.close()

    print()
    print(f"deleted {deleted_files} file(s), {len(to_delete_ids)} db row(s)")
    return 0


def _cmd_daemon_start(db: str, interval: float) -> int:
    from aiflow import daemon
    _ensure_db(db)
    r = daemon.start_daemon(db, interval=interval)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_daemon_stop(db: str) -> int:
    from aiflow import daemon
    _ensure_db(db)
    r = daemon.stop_daemon(db)
    print(r.to_json())
    return 0 if r.ok else 1


def _cmd_daemon_status(db: str) -> int:
    from aiflow import daemon
    _ensure_db(db)
    r = daemon.daemon_status(db)
    print(r.to_json())
    return 0 if r.ok else 1


def main(argv: list[str] | None = None) -> int:
    from aiflow.core.paths import default_db_path

    parser = _build_parser()
    args = parser.parse_args(argv)
    if hasattr(args, "db") and args.db is None:
        args.db = default_db_path()

    if args.cmd == "ping":
        return _cmd_ping(args.message)
    if args.cmd == "serve":
        return _cmd_serve(args.check, getattr(args, "json", False))
    if args.cmd == "ssh-run":
        return _cmd_ssh_run(args.profile, args.command, args.timeout)
    if args.cmd == "scp-put":
        return _cmd_scp_put(args.profile, args.src, args.dst)
    if args.cmd == "git":
        return _cmd_git(args)
    if args.cmd == "build":
        return _cmd_build(args.profile, args.timeout, args.side)
    if args.cmd == "test":
        return _cmd_test(args)
    if args.cmd == "fanout":
        return _cmd_fanout(args)
    if args.cmd == "runtime":
        return _cmd_runtime(args)
    if args.cmd == "run":
        return _cmd_run(
            args.profile, args.side, args.timeout, args.background, args.lines,
        )
    if args.cmd == "deploy":
        return _cmd_deploy(
            args.profile, not args.no_rebuild, args.timeout, args.artifact,
            preflight=getattr(args, "preflight", False),
        )
    if args.cmd == "measurement":
        return _cmd_measurement(
            args.instrument, args.target, args.observed,
            args.unit, args.expected, args.notes, args.label,
            args.attachment, args.task_id, args.db,
        )
    if args.cmd == "logs":
        return _cmd_logs(args.profile, args.service, args.lines)
    if args.cmd == "collect":
        return _cmd_collect(args.profile, args.include, args.lines)
    if args.cmd == "diff":
        return _cmd_diff(args.dev_bundle, args.field_bundle, args.json)
    if args.cmd == "company":
        return _cmd_company(args)
    if args.cmd == "case":
        return _cmd_case(args)
    if args.cmd == "recall":
        return _cmd_recall(args)
    if args.cmd == "knowledge":
        return _cmd_knowledge(args)
    if args.cmd == "reference":
        return _cmd_reference(args)
    if args.cmd == "dmesg":
        return _cmd_dmesg(args.profile, args.lines)
    if args.cmd == "serial":
        return _cmd_serial(
            args.profile, args.port, args.baudrate,
            args.timeout, args.max_bytes, args.list,
        )
    if args.cmd == "debug":
        return _cmd_debug(
            args.profile, args.pid, args.process, args.port, args.timeout,
        )
    if args.cmd == "brief":
        return _cmd_brief(
            args.project_dir, args.profile, args.json, args.project,
            args.vault_root, args.data_root, args.delta,
        )
    if args.cmd == "doctor":
        return _cmd_doctor(args.profile, args.target, args.json)
    if args.cmd == "onboard":
        from aiflow.tools.start import start_project

        r = start_project(
            args.project_dir, name=args.name,
            vault_root=args.vault_root, data_root=args.data_root,
        )
        print(r.to_json())
        return 0 if r.ok else 1
    if args.cmd == "init":
        return _cmd_init(args.project_dir, args.output, args.force)
    if args.cmd == "project":
        return _cmd_project(args)
    if args.cmd == "state":
        return _cmd_state(args)
    if args.cmd == "budget":
        from aiflow.tools.budget import budget_show

        if args.budget_cmd != "show":
            print("error: budget <subcommand> required (show)", file=sys.stderr)
            return 2
        r = budget_show(
            project=args.project,
            role=args.role,
            mode=args.mode,
            industry=args.industry,
            vault_root=args.vault_root,
        )
        if args.json:
            print(r.to_json())
        elif r.ok:
            d = r.data
            mb = d.get("mode_budget") or {}
            ib = d.get("industry_budget") or {}
            print(
                f"budget: {d.get('project') or '(no project)'} "
                f"mode={d.get('mode') or '-'} industry={d.get('industry') or '-'}"
            )
            print(
                f"mode {d.get('mode') or '-'}: "
                f"max_tool_calls={mb.get('max_tool_calls')} "
                f"max_tokens={mb.get('max_tokens')} "
                f"({d.get('mode_budget_source')})"
            )
            print(
                f"industry {d.get('industry') or '-'}: "
                f"max_tool_calls={ib.get('max_tool_calls')} "
                f"max_tokens={ib.get('max_tokens')}"
            )
            for name, b in (d.get("roles") or {}).items():
                print(
                    f"role {name}: max_tool_calls={b.get('max_tool_calls')} "
                    f"max_tokens={b.get('max_tokens')} "
                    f"(role={b.get('role_max_tool_calls')})"
                )
        else:
            print(r.to_json(), file=sys.stderr)
        return 0 if r.ok else 1
    if args.cmd == "rules":
        from aiflow.tools.rules import show_rules
        if args.rules_cmd != "show":
            print("error: rules <subcommand> required (show)", file=sys.stderr)
            return 2
        r = show_rules(args.project, vault_root=args.vault_root)
        if args.json:
            print(r.to_json())
        elif r.ok:
            print(r.data.get("markdown") or r.to_json())
        else:
            print(r.to_json(), file=sys.stderr)
        return 0 if r.ok else 1
    if args.cmd == "skills":
        from aiflow.tools.skills import list_skills, render_text as render_skills, resolve_skills
        if args.skills_cmd == "list":
            r = list_skills(vault_root=args.vault_root)
            if args.json:
                print(r.to_json())
            else:
                for skill in r.data.get("skills") or []:
                    print(f"{skill['name']}: {skill['skill_md']}  {skill.get('description') or ''}")
                for warning in r.warnings:
                    print(f"WARNING: {warning}", file=sys.stderr)
        elif args.skills_cmd == "resolve":
            company, industry, playbook = args.company, args.industry, args.playbook
            if args.project:
                from aiflow.tools.state import load_state
                sr = load_state(args.project, vault_root=args.vault_root)
                if sr.ok:
                    st = sr.data["state"]
                    p = st.get("project") or {}
                    company = company or str(p.get("company") or "")
                    industry = industry or str(st.get("industry") or "")
                    playbook = playbook or str(p.get("playbook") or "")
            r = resolve_skills(
                role=args.role, stage=args.stage, playbook=playbook,
                company=company, industry=industry, vault_root=args.vault_root,
            )
            if args.json:
                print(r.to_json())
            elif r.ok:
                print(render_skills(r.data))
            else:
                print(r.to_json(), file=sys.stderr)
        else:
            print("error: skills <subcommand> required (list/resolve)", file=sys.stderr)
            return 2
        return 0 if r.ok else 1
    if args.cmd == "handoff":
        return _cmd_handoff(args)
    if args.cmd == "stage":
        return _cmd_stage(args)
    if args.cmd == "role":
        return _cmd_role(args)
    if args.cmd == "playbook":
        return _cmd_playbook(args)
    if args.cmd == "conductor":
        return _cmd_conductor(args)
    if args.cmd == "edit":
        return _cmd_edit(args)
    if args.cmd == "installer":
        from aiflow.tools.installer_server import serve_installer
        _url, err = serve_installer(
            host=args.host, port=args.port, token=args.token,
            root=args.root, open_browser=args.open,
        )
        if err:
            print(json.dumps({"ok": False, "error": err}, ensure_ascii=False))
            return 1
        return 0
    if args.cmd == "ui":
        from aiflow.tools.ui_daemon import ensure_ui, status_ui, stop_ui
        if args.ui_cmd == "ensure":
            data, err = ensure_ui(
                vault_root=args.vault_root,
                port=args.port,
                open_browser=args.open,
                project=args.project,
            )
            if err:
                print(json.dumps({"ok": False, "error": err}, ensure_ascii=False))
                return 1
            print(json.dumps({"ok": True, "data": data}, ensure_ascii=False))
            return 0
        if args.ui_cmd == "status":
            data = status_ui(port=args.port)
            print(json.dumps({"ok": True, "data": data}, ensure_ascii=False))
            return 0
        if args.ui_cmd == "stop":
            print(json.dumps({"ok": True, "data": stop_ui()}, ensure_ascii=False))
            return 0
        from aiflow.tools import ui_bridge
        if args.ui_cmd == "request":
            r = ui_bridge.request_session(
                args.project, intent=args.intent, playbook=args.playbook,
                note=args.note, profile=args.profile, vault_root=args.vault_root,
            )
            if args.json:
                print(r.to_json())
            elif r.ok:
                print(ui_bridge.render_text(r.data))
            else:
                print(r.to_json(), file=sys.stderr)
            return 0 if r.ok else 1
        if args.ui_cmd == "requests":
            r = ui_bridge.list_requests(vault_root=args.vault_root, status=args.status)
            if args.json:
                print(r.to_json())
            else:
                for item in r.data.get("requests") or []:
                    print(f"{item['id']}  {item['status']}  {item['project']}  {item['playbook']}")
                if not r.data.get("requests"):
                    print("(no requests)")
            return 0 if r.ok else 1
        if args.ui_cmd == "accept":
            r = ui_bridge.accept_request(
                args.request_id, vault_root=args.vault_root,
                profile=args.profile, data_root=args.data_root, yes=args.yes,
            )
            if args.json:
                print(r.to_json())
            elif r.ok:
                print(ui_bridge.render_text(r.data))
            else:
                print(r.to_json(), file=sys.stderr)
            return 0 if r.ok else 1
        return 2
    if args.cmd == "pack":
        return _cmd_pack(args)
    if args.cmd == "export":
        return _cmd_export(args)
    if args.cmd == "audit":
        return _cmd_audit(args)
    if args.cmd == "dashboard":
        return _cmd_dashboard(args)
    if args.cmd == "usage":
        return _cmd_usage(args)
    if args.cmd == "career":
        return _cmd_career(args)
    if args.cmd == "scaffold":
        return _cmd_scaffold(args)
    if args.cmd == "import":
        return _cmd_import(args)
    if args.cmd == "docs":
        return _cmd_docs(args)
    if args.cmd == "analyze":
        return _cmd_analyze(args.profile, args.force)
    if args.cmd == "retrieve":
        return _cmd_retrieve(args.profile, args.query, args.top_k)
    if args.cmd == "rag":
        if args.rag_cmd == "index":
            return _cmd_rag_index(
                args.profile, args.force,
                max_files=args.max_files, max_chunks=args.max_chunks,
                batch_size=args.batch_size,
            )
        if args.rag_cmd == "search":
            return _cmd_rag_search(args.profile, args.query, args.top_k)
        if args.rag_cmd == "index-datasheet":
            return _cmd_rag_index_ds(args.profile, getattr(args, "path", None))
        if args.rag_cmd == "search-datasheet":
            return _cmd_rag_search_ds(args.profile, args.query, args.top_k)
        if args.rag_cmd == "status":
            return _cmd_rag_status(args.profile)
        parser.parse_args(["rag", "--help"])
        return 2
    if args.cmd == "start":
        return _cmd_start(args.workflow_name, args.project, args.db, args.profile, args.log_file, args.symptom, args.service, args.intent)
    if args.cmd == "status":
        return _cmd_status(args.task_id, args.db)
    if args.cmd == "resume":
        from aiflow.tools.resume import resume_project

        project = args.project
        if not project:
            from aiflow.tools.conductor import conductor_status

            st = conductor_status(vault_root=args.vault_root)
            if not st.ok:
                print(st.to_json(), file=sys.stderr)
                return 1
            project = str((st.data or {}).get("project") or "")
        r = resume_project(
            project,
            vault_root=args.vault_root,
            data_root=args.data_root,
            limit=args.limit,
        )
        delta_data = None
        if args.delta:
            from aiflow.tools.project_state import brief_delta, render_delta

            dr = brief_delta(project, vault_root=args.vault_root)
            if not dr.ok:
                print(dr.to_json(), file=sys.stderr)
                return 1
            delta_data = dr.data
            if r.ok:
                r.data["delta"] = delta_data
        if args.json:
            print(r.to_json())
        elif r.ok:
            print(r.data.get("text") or r.to_json())
            if delta_data:
                print(render_delta(delta_data))
        else:
            print(r.to_json(), file=sys.stderr)
        return 0 if r.ok else 1
    if args.cmd == "cancel":
        return _cmd_cancel(args.task_id, args.db)
    if args.cmd == "submit":
        return _cmd_submit(args.task_id, args.gate_id, args.answer, args.db)
    if args.cmd == "policy":
        if args.policy_cmd == "show":
            return _cmd_policy_show(args.profile, args.json)
        if args.policy_cmd == "set":
            return _cmd_policy_set(args.action, args.mode, args.scope, args.profile)
        if args.policy_cmd == "revoke":
            return _cmd_policy_revoke(args.action, args.scope, args.profile)
        if args.policy_cmd == "approve":
            return _cmd_policy_approve(args.action, args.scope, args.profile)
        parser.parse_args(["policy", "--help"])
        return 2
    if args.cmd == "list":
        return _cmd_list(args.db, args.status, args.project, args.limit)
    if args.cmd == "show":
        return _cmd_show(args.task_id, args.db)
    if args.cmd == "task-logs":
        return _cmd_task_logs(args.task_id, args.db, args.preview_lines)
    if args.cmd == "stats":
        return _cmd_stats(args.db, args.json)
    if args.cmd == "ledger":
        return _cmd_ledger(args.profile, args.db, args.json)
    if args.cmd == "setup":
        return _cmd_setup(
            args.install_cc_skills, args.uninstall_cc_skills,
            args.uninstall_mcp, args.dry_run, args.force,
            getattr(args, "status", False), getattr(args, "json", False),
            getattr(args, "strict", False),
            getattr(args, "seed_vault", False), getattr(args, "vault_root", None),
            getattr(args, "seed_status", False), getattr(args, "seed_upgrade", False),
            getattr(args, "yes", False),
            getattr(args, "default_workspace", None),
            getattr(args, "show_defaults", False),
            getattr(args, "ui_autostart", False),
            getattr(args, "no_ui_autostart", False),
            getattr(args, "ui_port", None),
        )
    if args.cmd == "hooks":
        return _cmd_hooks(args)
    if args.cmd == "clean":
        return _cmd_clean(args.db, args.artifacts_days, args.yes, getattr(args, 'purge', False), getattr(args, 'global_cache', False), proj_root=Path.cwd())
    if args.cmd == "daemon":
        if args.daemon_cmd == "start":
            return _cmd_daemon_start(args.db, args.interval)
        if args.daemon_cmd == "stop":
            return _cmd_daemon_stop(args.db)
        if args.daemon_cmd == "status":
            return _cmd_daemon_status(args.db)
        parser.parse_args(["daemon", "--help"])
        return 2

    parser.print_help()
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
