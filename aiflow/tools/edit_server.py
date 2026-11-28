"""Local YAML edit UI（Phase 4 P4-2 UI）。

位置：aiflow/tools/edit_server.py
依赖：标准库 + aiflow.tools.asset_edit。
被依赖：cli.py、tests。

安全边界：
- 只绑 loopback；
- GET 只读；POST（preview/apply/rollback）必须带一次性 token；
- preview 默认 dry-run，apply/rollback 才写；
- 请求体上限 1MB；HTML 全转义；无外部 JS/CSS。
"""
from __future__ import annotations

import html
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import yaml

from aiflow.core.result import make_failure, make_success
from aiflow.tools.asset_edit import KINDS, _asset_path, _vault_root, history, rollback

TOOL_NAME = "edit_serve"
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}
_MAX_BODY = 1_000_000

_CSS = """
:root{--bg:#f5f7fb;--panel:#fff;--ink:#1f2937;--muted:#6b7280;--line:#e5e7eb;
--brand:#2563eb;--brand-dark:#1d4ed8;--ok:#047857;--bad:#b91c1c;--warn:#b45309;
--nav:#0f172a;--nav-ink:#cbd5e1}
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Noto Sans SC",sans-serif;
background:var(--bg);color:var(--ink);font-size:14px;line-height:1.55}
a{color:var(--brand);text-decoration:none} a:hover{text-decoration:underline}
.shell{display:flex;min-height:100vh}
aside{width:248px;flex:0 0 248px;background:var(--nav);color:var(--nav-ink);padding:20px 14px;
position:sticky;top:0;height:100vh;overflow:auto}
.brand{font-size:18px;font-weight:700;color:#fff;margin:0 0 6px}
.brand small{display:block;font-size:11px;color:#94a3b8;font-weight:400;margin-top:2px}
aside a{display:block;color:var(--nav-ink);padding:7px 10px;border-radius:7px;font-size:13.5px}
aside a:hover,aside a.active{background:#1e293b;color:#fff;text-decoration:none}
.navlabel{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:#64748b;margin:18px 10px 6px}
main{flex:1;min-width:0;padding:30px 38px;max-width:1220px}
h1{font-size:26px;margin:0 0 6px;letter-spacing:-.02em}
h2{font-size:18px;margin:0 0 12px}
.sub{color:var(--muted);margin:0 0 22px}
.page-head{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:18px}
.actions{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:20px;
box-shadow:0 1px 2px rgba(15,23,42,.04);margin-bottom:18px}
.hero{background:linear-gradient(135deg,#eef4ff,#fff 55%);border-color:#dbeafe}
.hero h1{font-size:30px}
.flow{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-top:16px}
.step{background:#fff;border:1px solid #dbeafe;border-radius:12px;padding:14px}
.step b{display:block;color:var(--brand-dark);margin-bottom:4px}
.step small{color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}
.stat{padding:16px}.stat .n{font-size:28px;font-weight:700;color:var(--brand-dark)}
.stat .l{color:var(--muted);font-size:13px}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{display:inline-block;background:#eff6ff;color:#1e40af;border:1px solid #bfdbfe;
border-radius:999px;padding:4px 10px;font-size:12.5px}
.chip:hover{text-decoration:none;background:#dbeafe}
.badge{display:inline-block;border-radius:999px;padding:2px 9px;font-size:12px;background:#f1f5f9;color:#475569}
.badge.ok{background:#ecfdf5;color:var(--ok)}.badge.warn{background:#fffbeb;color:var(--warn)}
.badge.bad{background:#fef2f2;color:var(--bad)}
.btn{display:inline-block;border:1px solid #cbd5e1;background:#fff;color:#0f172a;border-radius:9px;
padding:9px 14px;font-size:13.5px;cursor:pointer}
.btn:hover{background:#f8fafc;text-decoration:none}
.btn-primary{background:var(--brand);border-color:var(--brand);color:#fff}
.btn-primary:hover{background:var(--brand-dark)}
.btn-danger{background:#fff;border-color:#fecaca;color:var(--bad)}
.form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}
.field{display:flex;flex-direction:column;gap:5px}
.field label{font-weight:600;font-size:13.5px}
.field .help{color:var(--muted);font-size:12px;line-height:1.45}
.field .example{color:#64748b;font-size:11.5px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
input[type=text],input[type=number],select,textarea{width:100%;border:1px solid #cbd5e1;border-radius:8px;
padding:8px 10px;font:inherit;background:#fff;color:var(--ink)}
textarea{resize:vertical;min-height:88px}
textarea.code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px}
.row{display:flex;gap:14px;flex-wrap:wrap}.row>*{flex:1;min-width:180px}
.check{display:flex;gap:8px;align-items:center;font-weight:500}
.check input{width:16px;height:16px}
.section-title{font-size:15px;font-weight:700;margin:22px 0 10px;padding-top:18px;border-top:1px dashed var(--line)}
.section-title:first-of-type{border-top:0;padding-top:0;margin-top:0}
pre{background:#0f172a;color:#e2e8f0;padding:14px;border-radius:10px;overflow:auto;font-size:12.5px}
details summary{cursor:pointer;font-weight:600;color:var(--brand-dark)}
.panel-ok{border-left:4px solid var(--ok);background:#ecfdf5}
.panel-bad{border-left:4px solid var(--bad);background:#fef2f2}
.panel-warn{border-left:4px solid var(--warn);background:#fffbeb}
ul.clean{margin:6px 0 0;padding-left:20px}ul.clean li{margin:3px 0}
.muted{color:var(--muted)}.small{font-size:12px}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid var(--line);padding:8px;text-align:left}
th{font-size:12px;color:var(--muted);font-weight:600}
@media(max-width:860px){.shell{display:block}aside{width:auto;height:auto;position:static}
main{padding:20px}.page-head{display:block}.actions{margin-top:10px}}
"""


def _esc(value) -> str:
    return html.escape(str(value if value is not None else ""))


def _list_text(value) -> str:
    if not value:
        return ""
    if isinstance(value, str):
        return value
    return "\n".join(str(item) for item in value)


def _role_field(label: str, name: str, value, help_text: str, *, kind: str = "text",
                rows: int = 4, example: str = "") -> str:
    if kind == "textarea":
        control = f'<textarea name="{_esc(name)}" rows="{rows}">{_esc(_list_text(value))}</textarea>'
    elif kind == "number":
        control = f'<input type="number" name="{_esc(name)}" value="{_esc(value)}">'
    elif kind == "select":
        options = "".join(
            f'<option value="{_esc(opt)}"{" selected" if str(value) == opt else ""}>{_esc(opt)}</option>'
            for opt in ("default", "strong", "fast")
        )
        control = f'<select name="{_esc(name)}">{options}</select>'
    else:
        control = f'<input type="text" name="{_esc(name)}" value="{_esc(value)}">'
    extra = f'<div class="example">例：{_esc(example)}</div>' if example else ""
    return (
        f'<div class="field"><label>{_esc(label)}</label>{control}'
        f'<div class="help">{help_text}</div>{extra}</div>'
    )


def _sidebar(assets: dict, active: str = "") -> str:
    def links(items, prefix, current):
        out = []
        for name in items:
            cls = ' class="active"' if current == f"{prefix}/{name}" else ""
            out.append(f'<a href="/{prefix}/{_esc(name)}"{cls}>{_esc(name)}</a>')
        return "".join(out)

    roles = links(assets.get("role", []), "roles", active)
    playbooks = links(assets.get("playbook", []), "playbooks", active)
    projects = links(assets.get("state", []), "projects", active)
    home = ' class="active"' if active == "home" else ""
    return (
        '<aside><div class="brand">aiflow<small>编排工作台 · local</small></div>'
        f'<a href="/"{home}>🏠 工作台</a>'
        f'<div class="navlabel">角色</div>{roles}'
        f'<div class="navlabel">剧本</div>{playbooks}'
        f'<div class="navlabel">项目</div>{projects or "<span class=small style=color:#64748b>（暂无）</span>"}'
        '</aside>'
    )


def _layout(title: str, body: str, assets: dict, active: str = "") -> str:
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(title)} · aiflow</title>
<style>{_CSS}</style></head>
<body><div class="shell">{_sidebar(assets, active)}<main>{body}</main></div>
<script>
document.querySelectorAll('[data-confirm]').forEach(function(el){{
  el.addEventListener('click', function(e){{ if(!confirm(el.getAttribute('data-confirm'))) e.preventDefault(); }});
}});
let dirty=false;
document.querySelectorAll('form[data-dirty] input,form[data-dirty] textarea,form[data-dirty] select')
.forEach(function(el){{el.addEventListener('input',function(){{dirty=true;}});}});
window.addEventListener('beforeunload',function(e){{if(dirty){{e.preventDefault();e.returnValue='';}}}});
</script></body></html>"""


def _asset_list(vault: Path) -> dict:
    roles = sorted(p.parent.name for p in (vault / "roles").glob("*/role.yaml")) if (vault / "roles").is_dir() else []
    playbooks = sorted(p.stem for p in (vault / "playbooks").glob("*.yaml")) if (vault / "playbooks").is_dir() else []
    projects = sorted(
        p.name for p in (vault / "projects").iterdir()
        if p.is_dir() and (p / "state.yaml").is_file()
    ) if (vault / "projects").is_dir() else []
    return {"role": roles, "playbook": playbooks, "state": projects}


def _load_role(vault: Path, name: str) -> dict | None:
    path = vault / "roles" / name / "role.yaml"
    if not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return None
    return data if isinstance(data, dict) else None


def _result_panel(result) -> str:
    if result is None:
        return ""
    if result.ok:
        applied = not result.data.get("dry_run", True)
        cls, title = ("panel-ok", "已保存并生效" if applied else "预览通过（未写入）")
        extra = ""
        if result.data.get("backup"):
            extra = f'<p class="small">备份：<code>{_esc(result.data["backup"])}</code></p>'
        if result.data.get("changed") is False:
            extra += '<p class="small muted">内容没有变化。</p>'
        diff = result.data.get("diff")
        diff_html = f"<h3>YAML 差异</h3><pre>{_esc(diff)}</pre>" if diff else ""
        return f'<div class="card {cls}"><h2>{title}</h2>{extra}{diff_html}</div>'
    errors = "".join(
        f"<li>{_esc(e.get('message') if isinstance(e, dict) else e)}</li>"
        for e in (result.errors or [])
    )
    validation = "".join(f"<li>{_esc(e)}</li>" for e in result.data.get("validation_errors", []))
    diff = result.data.get("diff")
    diff_html = f"<h3>YAML 差异</h3><pre>{_esc(diff)}</pre>" if diff else ""
    return (
        f'<div class="card panel-bad"><h2>校验失败，未写入</h2>'
        f'<ul class="clean">{errors}{validation}</ul>{diff_html}</div>'
    )


def _field_help() -> dict:
    return {
        "purpose": "这个角色为什么存在；一句话说明职责边界，避免越权。",
        "stages": "适用的阶段，一行一个，例如 requirement / development / review / test。",
        "inputs": "需要读哪些文件/信息；只给有界输入，不要给全仓库。",
        "outputs": "必须交什么；写清文件名和格式，方便下一阶段消费。",
        "read_first": "动手前先读什么，例如 state.yaml、decisions.md、需求、README。",
        "do_not_read": "明确不让它读什么，例如聊天全文、公司机密、无关模块。",
        "tools": "允许使用的工具白名单（可选）；留空表示不限制。",
        "recommended_tools": "建议工具，不是权限边界；用于提示。",
        "forbidden_actions": "绝不允许的动作，例如 write_project / deploy / commit；至少一项。",
        "question_protocol": "提问批量、最多轮数、每轮最多问题数；避免追问爆炸。",
        "stop_rules": "预算/停止条件；至少填一项（工具调用数/时间/条件）。",
        "handoff": "交给谁、交哪些文件；这是与下一阶段的契约。",
    }


def _role_form(assets: dict, name: str, role: dict, token: str, result=None) -> str:
    help_text = _field_help()
    qp = role.get("question_protocol") or {}
    stop = role.get("stop_rules") or {}
    handoff = role.get("handoff") or {}
    read_only = bool(role.get("read_only"))
    ex = {
        "stages": "requirement\ndevelopment\nreview",
        "inputs": "state.yaml\nrequirement.md\nmain.cpp",
        "outputs": "requirement.md\nsummary.md",
        "read_first": "state.yaml\ndecisions.md",
        "do_not_read": "handoffs/old/\n公司机密/",
        "tools": "read\ngrep\nglob",
        "recommended_tools": "read\ngrep",
        "forbidden_actions": "write_project\ndeploy\ncommit",
        "handoff_to": "reviewer\ntester",
        "handoff_files": "summary.md\npatch.diff",
    }
    body = f"""
<div class="page-head"><div><h1>角色：{_esc(name)}</h1>
<p class="sub">这里是角色的“工作契约”：它读什么、交什么、不许做什么。改完先预览，再保存。</p></div>
<div class="actions"><a class="btn" href="/roles">← 角色列表</a>
<a class="btn" href="/history/role/{_esc(name)}">历史版本</a></div></div>
{_result_panel(result)}
<form method="post" data-dirty class="card">
<input type="hidden" name="token" value="{_esc(token)}">
<div class="section-title">基本信息</div>
<div class="form-grid">
  <div class="field"><label>角色名</label><input type="text" value="{_esc(name)}" disabled>
  <div class="help">目录名，不可在这里改。</div></div>
  {_role_field("版本", "version", role.get("version", 1), "整数；每次重要修改递增。", kind="number")}
  {_role_field("模型档位", "model", role.get("model", "default"), "default 适合大多数；strong 用于架构/复审；fast 用于轻量分析。", kind="select")}
</div>
<div class="section-title">职责与阶段</div>
{_role_field("职责 purpose", "purpose", role.get("purpose", ""), help_text["purpose"], kind="textarea", rows=3, example="在需求不清时，把用户原话转成可验证的 AC，不写代码。")}
{_role_field("适用阶段 stages", "stages", role.get("stages", []), help_text["stages"], kind="textarea", rows=4, example=ex["stages"])}
<div class="section-title">输入 / 输出</div>
<div class="form-grid">
  {_role_field("输入 inputs", "inputs", role.get("inputs", []), help_text["inputs"], kind="textarea", rows=5, example=ex["inputs"])}
  {_role_field("输出 outputs", "outputs", role.get("outputs", []), help_text["outputs"], kind="textarea", rows=5, example=ex["outputs"])}
  {_role_field("先读 read_first", "read_first", role.get("read_first", []), help_text["read_first"], kind="textarea", rows=4, example=ex["read_first"])}
  {_role_field("不要读 do_not_read", "do_not_read", role.get("do_not_read", []), help_text["do_not_read"], kind="textarea", rows=4, example=ex["do_not_read"])}
</div>
<div class="section-title">工具与禁止项</div>
<div class="form-grid">
  {_role_field("工具白名单 tools", "tools", role.get("tools", []), help_text["tools"], kind="textarea", rows=4, example=ex["tools"])}
  {_role_field("推荐工具 recommended_tools", "recommended_tools", role.get("recommended_tools", []), help_text["recommended_tools"], kind="textarea", rows=4, example=ex["recommended_tools"])}
  {_role_field("禁止动作 forbidden_actions", "forbidden_actions", role.get("forbidden_actions", []), help_text["forbidden_actions"], kind="textarea", rows=4, example=ex["forbidden_actions"])}
  <div class="field"><label class="check"><input type="checkbox" name="read_only" {"checked" if read_only else ""}> 只读角色</label>
  <div class="help">勾选后，角色不应写项目；配合 write guard 更稳。</div></div>
</div>
<div class="section-title">提问与预算</div>
<div class="form-grid">
  <div class="field"><label class="check"><input type="checkbox" name="batch" {"checked" if qp.get("batch", True) else ""}> 批量提问</label>
  <div class="help">{help_text["question_protocol"]}</div></div>
  {_role_field("最多轮数 max_rounds", "max_rounds", qp.get("max_rounds", 3), "1-3 轮；超过就带假设继续或标 unknown。", kind="number")}
  {_role_field("每轮最多问题", "max_questions_per_round", qp.get("max_questions_per_round", 8), "1-8 个；宁少勿多。", kind="number")}
  {_role_field("工具调用上限 max_tool_calls", "max_tool_calls", stop.get("max_tool_calls", ""), "可选；到上限就停。", kind="number")}
  {_role_field("时间上限（分钟）", "max_wall_minutes", stop.get("max_wall_minutes", ""), "可选；到上限就停。", kind="number")}
  {_role_field("停止条件 conditions", "conditions", stop.get("conditions", []), "可选；一行一个，例如 同一错误 3 次。", kind="textarea", rows=3)}
</div>
<div class="section-title">交接</div>
<div class="form-grid">
  {_role_field("交给谁 handoff.to", "handoff_to", handoff.get("to", []), "下一阶段角色，一行一个。", kind="textarea", rows=3, example=ex["handoff_to"])}
  {_role_field("交哪些文件 handoff.files", "handoff_files", handoff.get("files", []), "必须存在的文件，一行一个。", kind="textarea", rows=3, example=ex["handoff_files"])}
</div>
<div class="actions" style="margin-top:22px">
  <button class="btn" type="submit" formaction="/roles/{_esc(name)}/preview">预览修改（不写入）</button>
  <button class="btn btn-primary" type="submit" formaction="/roles/{_esc(name)}/apply"
    data-confirm="确认保存并生效？会先备份当前版本。">保存并生效</button>
</div>
</form>
<details class="card"><summary>查看当前 YAML（只读）</summary>
<pre>{_esc(yaml.safe_dump(role, allow_unicode=True, sort_keys=False))}</pre></details>
"""
    return _layout(f"角色 {name}", body, assets, active=f"roles/{name}")


def _roles_page(assets: dict, vault: Path) -> str:
    cards = []
    for name in assets["role"]:
        role = _load_role(vault, name) or {}
        stages = "、".join(_list_text(role.get("stages")).splitlines()[:4]) or "—"
        cards.append(
            f'<div class="card"><h2><a href="/roles/{_esc(name)}">{_esc(name)}</a></h2>'
            f'<p class="muted">{_esc(role.get("purpose") or "（未填写职责）")}</p>'
            f'<div class="chips"><span class="badge">版本 {_esc(role.get("version", "?"))}</span>'
            f'<span class="badge">模型 {_esc(role.get("model", "default"))}</span>'
            f'<span class="badge">阶段 {_esc(stages)}</span></div>'
            f'<p class="actions" style="margin-top:12px"><a class="btn" href="/roles/{_esc(name)}">编辑</a>'
            f'<a class="btn" href="/edit/role/{_esc(name)}">YAML</a></p></div>'
        )
    body = (
        '<div class="page-head"><div><h1>角色</h1>'
        '<p class="sub">角色 = 一类工作的契约。先写清“读什么/交什么/禁止什么”，再让主 CC 派工。</p></div></div>'
        '<div class="grid">' + ("".join(cards) or '<div class="card">（暂无角色）</div>') + '</div>'
    )
    return _layout("角色", body, assets, active="roles")


def _role_from_form(form: dict, original: dict) -> dict:
    def items(key: str) -> list[str]:
        return [line.strip() for line in str(form.get(key) or "").splitlines() if line.strip()]

    def maybe_int(key: str, default=None):
        raw = str(form.get(key) or "").strip()
        if not raw:
            return default
        return int(raw)

    role = dict(original)
    role["version"] = maybe_int("version", original.get("version", 1)) or 1
    role["purpose"] = str(form.get("purpose") or "").strip()
    role["stages"] = items("stages")
    model = str(form.get("model") or "default").strip()
    if model:
        role["model"] = model
    role["inputs"] = items("inputs")
    role["outputs"] = items("outputs")
    role["read_first"] = items("read_first")
    role["do_not_read"] = items("do_not_read")
    tools = items("tools")
    if tools:
        role["tools"] = tools
    else:
        role.pop("tools", None)
    role["recommended_tools"] = items("recommended_tools")
    role["forbidden_actions"] = items("forbidden_actions")
    if form.get("read_only"):
        role["read_only"] = True
    else:
        role.pop("read_only", None)
    role["question_protocol"] = {
        "batch": bool(form.get("batch")),
        "max_rounds": maybe_int("max_rounds", 3) or 3,
        "max_questions_per_round": maybe_int("max_questions_per_round", 8) or 8,
    }
    stop = {}
    calls = maybe_int("max_tool_calls")
    minutes = maybe_int("max_wall_minutes")
    conditions = items("conditions")
    if calls is not None:
        stop["max_tool_calls"] = calls
    if minutes is not None:
        stop["max_wall_minutes"] = minutes
    if conditions:
        stop["conditions"] = conditions
    role["stop_rules"] = stop
    role["handoff"] = {"to": items("handoff_to"), "files": items("handoff_files")}
    return role


def _playbooks_page(assets: dict) -> str:
    cards = []
    for name in assets["playbook"]:
        cards.append(
            f'<div class="card"><h2>{_esc(name)}</h2>'
            f'<p class="muted">阶段顺序与角色编排。拖拽编辑器在第二批，当前可先用 YAML 查看/编辑。</p>'
            f'<p class="actions"><a class="btn" href="/edit/playbook/{_esc(name)}">YAML 编辑</a></p></div>'
        )
    body = (
        '<div class="page-head"><div><h1>剧本</h1>'
        '<p class="sub">剧本 = 阶段顺序 + 每阶段用哪个角色 + 产物。第二批会做拖拽卡片。</p></div></div>'
        '<div class="grid">' + ("".join(cards) or '<div class="card">（暂无剧本）</div>') + '</div>'
    )
    return _layout("剧本", body, assets, active="playbooks")


def _projects_page(assets: dict) -> str:
    cards = []
    for name in assets["state"]:
        cards.append(
            f'<div class="card"><h2>{_esc(name)}</h2>'
            f'<p class="muted">项目 state：当前阶段/模式/角色/剧本。编辑仍走 YAML + 校验。</p>'
            f'<p class="actions"><a class="btn" href="/edit/state/{_esc(name)}">编辑 state</a></p></div>'
        )
    body = (
        '<div class="page-head"><div><h1>项目</h1>'
        '<p class="sub">项目 state 决定主 CC 从哪个阶段、用哪个角色/剧本开始。</p></div></div>'
        '<div class="grid">' + ("".join(cards) or '<div class="card">（真实 vault 暂无项目；用 `aiflow project attach` 创建）</div>') + '</div>'
    )
    return _layout("项目", body, assets, active="projects")


def _home_page(assets: dict) -> str:
    body = """
<section class="hero card">
<h1>aiflow 编排工作台</h1>
<p class="sub">这里改的是“谁来做、按什么顺序做、交什么”，不是公司代码。改完由主 CC 读取并执行。</p>
<div class="flow">
  <div class="step"><b>① 编排（本页）</b><small>角色 / 剧本 / 项目 state</small></div>
  <div class="step"><b>② 执行（主 CC）</b><small>派只读子 agent → 工具 → handoff</small></div>
  <div class="step"><b>③ 查看（dashboard）</b><small>阶段 / 事件 / 交接 / 证据</small></div>
</div>
</section>
<div class="grid">
  <div class="card stat"><div class="n">__ROLES__</div><div class="l">角色</div></div>
  <div class="card stat"><div class="n">__PLAYBOOKS__</div><div class="l">剧本</div></div>
  <div class="card stat"><div class="n">__PROJECTS__</div><div class="l">项目</div></div>
</div>
<section class="card"><h2>第一次使用</h2>
<ol class="clean">
  <li>左侧点一个 <b>角色</b>，按中文说明改字段；先点“预览修改”，确认 diff 再“保存并生效”。</li>
  <li>点 <b>剧本</b> 看阶段顺序；第二批会支持拖拽排序、增删阶段、选角色。</li>
  <li>点 <b>项目</b> 改 state；改完回到主 CC，用 conductor 读取新配置。</li>
</ol>
<p class="small muted">所有写入先备份到 vault/.history，可回滚；本 UI 只绑 127.0.0.1，POST 需要启动 token。</p>
</section>
<section class="card"><h2>角色</h2><div class="chips">__ROLECHIPS__</div></section>
""".replace("__ROLES__", str(len(assets["role"]))).replace(
        "__PLAYBOOKS__", str(len(assets["playbook"]))
    ).replace("__PROJECTS__", str(len(assets["state"]))).replace(
        "__ROLECHIPS__",
        "".join(f'<a class="chip" href="/roles/{_esc(n)}">{_esc(n)}</a>' for n in assets["role"]),
    )
    return _layout("工作台", body, assets, active="home")


def _handler_factory(vault: Path, token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "aiflow-edit/2.0"
        sys_version = ""

        def log_message(self, fmt, *args):
            pass

        def _send(self, status: int, body: str, content_type: str = "text/html; charset=utf-8") -> None:
            payload = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'",
            )
            self.end_headers()
            self.wfile.write(payload)

        def _assets(self) -> dict:
            return _asset_list(vault)

        def _form(self) -> dict[str, str] | None:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return None
            if length <= 0 or length > _MAX_BODY:
                return None
            raw = self.rfile.read(length).decode("utf-8", "replace")
            parsed = parse_qs(raw, keep_blank_values=True)
            return {key: values[-1] for key, values in parsed.items()}

        def _check_token(self, form: dict[str, str]) -> bool:
            return secrets.compare_digest(str(form.get("token") or ""), token)

        def _forbidden(self):
            assets = self._assets()
            self._send(403, _layout("无权限", '<div class="card panel-bad">token 无效或缺失。</div>', assets))

        def _asset_page(self, kind: str, name: str):
            assets = self._assets()
            if kind not in KINDS:
                self._send(404, _layout("未找到", "<p>未知类型。</p>", assets))
                return
            path = _asset_path(kind, name, vault)
            if not path.is_file():
                self._send(404, _layout("未找到", "<p>资产不存在。</p>", assets))
                return
            text = path.read_text(encoding="utf-8")
            body = f"""
<div class="page-head"><div><h1>{_esc(kind)} / {_esc(name)}</h1>
<p class="sub">高级模式：直接编辑 YAML。角色建议用表单页；这里保留给剧本/state 和高级修改。</p></div>
<div class="actions"><a class="btn" href="/">返回工作台</a></div></div>
<form method="post" class="card" data-dirty>
<input type="hidden" name="token" value="{_esc(token)}">
<input type="hidden" name="kind" value="{_esc(kind)}">
<input type="hidden" name="name" value="{_esc(name)}">
<textarea class="code" name="text" rows="26">{_esc(text)}</textarea>
<div class="actions" style="margin-top:14px">
<button class="btn" type="submit" formaction="/preview">预览（不写入）</button>
<button class="btn btn-primary" type="submit" formaction="/apply" data-confirm="确认保存？会先备份。">保存</button>
</div></form>
<p><a href="/history/{_esc(kind)}/{_esc(name)}">历史版本 / 回滚</a></p>
"""
            self._send(200, _layout(f"{kind}/{name}", body, assets, active=f"{kind}/{name}"))

        def _history_page(self, kind: str, name: str):
            assets = self._assets()
            result = history(kind, name, vault_root=vault)
            if not result.ok:
                self._send(400, _layout("历史错误", f"<pre>{_esc(result.to_json())}</pre>", assets))
                return
            rows = "".join(
                f"<tr><td>{_esc(v['version'])}</td><td>{_esc(v['mtime'])}</td><td>{_esc(v['size'])}</td>"
                f"<td><form method='post' action='/rollback'>"
                f"<input type='hidden' name='token' value='{_esc(token)}'>"
                f"<input type='hidden' name='kind' value='{_esc(kind)}'>"
                f"<input type='hidden' name='name' value='{_esc(name)}'>"
                f"<input type='hidden' name='version' value='{_esc(v['version'])}'>"
                f"<button class='btn btn-danger' type='submit' data-confirm='确认回滚到该版本？'>回滚</button></form></td></tr>"
                for v in result.data.get("versions", [])
            ) or "<tr><td colspan='4'>（暂无历史）</td></tr>"
            body = (
                f'<div class="page-head"><div><h1>历史：{_esc(kind)} / {_esc(name)}</h1>'
                f'<p class="sub">每次保存前都会备份；回滚也会先备份当前版本。</p></div>'
                f'<div class="actions"><a class="btn" href="/edit/{_esc(kind)}/{_esc(name)}">返回编辑</a></div></div>'
                f'<div class="card"><table><tr><th>版本</th><th>时间</th><th>大小</th><th></th></tr>{rows}</table></div>'
            )
            self._send(200, _layout(f"历史 {kind}/{name}", body, assets))

        def do_GET(self):  # noqa: N802
            path = urlsplit(self.path).path
            assets = self._assets()
            if path == "/healthz":
                self._send(200, '{"ok": true}', "application/json; charset=utf-8")
                return
            if path in ("/", "/index.html"):
                self._send(200, _home_page(assets))
                return
            if path == "/roles":
                self._send(200, _roles_page(assets, vault))
                return
            if path.startswith("/roles/"):
                parts = path[len("/roles/"):].split("/")
                if len(parts) == 1 and parts[0]:
                    role = _load_role(vault, parts[0])
                    if role is None:
                        self._send(404, _layout("未找到", "<p>角色不存在。</p>", assets))
                        return
                    self._send(200, _role_form(assets, parts[0], role, token))
                    return
            if path == "/playbooks":
                self._send(200, _playbooks_page(assets))
                return
            if path == "/projects":
                self._send(200, _projects_page(assets))
                return
            if path.startswith("/edit/"):
                parts = path[len("/edit/"):].split("/")
                if len(parts) == 2:
                    self._asset_page(parts[0], parts[1])
                    return
            if path.startswith("/history/"):
                parts = path[len("/history/"):].split("/")
                if len(parts) == 2:
                    self._history_page(parts[0], parts[1])
                    return
            self._send(404, _layout("未找到", "<p>页面不存在。</p>", assets))

        def _handle_role_post(self, name: str, apply: bool, form: dict[str, str]):
            assets = self._assets()
            if not self._check_token(form):
                self._forbidden()
                return
            original = _load_role(vault, name)
            if original is None:
                self._send(404, _layout("未找到", "<p>角色不存在。</p>", assets))
                return
            try:
                role = _role_from_form(form, original)
            except ValueError as exc:
                self._send(200, _role_form(assets, name, original, token,
                                           result=make_failure("edit", errors=[{"type": "env", "message": f"字段格式错误：{exc}"}])))
                return
            text = yaml.safe_dump(role, allow_unicode=True, sort_keys=False)
            result = _edit_from_text("role", name, text, vault_root=vault, yes=apply)
            self._send(200, _role_form(assets, name, role, token, result=result))

        def do_POST(self):  # noqa: N802
            path = urlsplit(self.path).path
            assets = self._assets()
            if path.startswith("/roles/") and path.endswith(("/preview", "/apply")):
                parts = path[len("/roles/"):].split("/")
                if len(parts) == 2 and parts[0]:
                    form = self._form()
                    if form is None:
                        self._send(413, _layout("请求过大", "<p class='bad'>请求体无效或过大。</p>", assets))
                        return
                    self._handle_role_post(parts[0], apply=parts[1] == "apply", form=form)
                    return
            if path not in ("/preview", "/apply", "/rollback"):
                self._send(404, _layout("未找到", "<p>未知 POST。</p>", assets))
                return
            form = self._form()
            if form is None:
                self._send(413, _layout("请求过大", "<p class='bad'>请求体无效或过大。</p>", assets))
                return
            if not self._check_token(form):
                self._forbidden()
                return
            kind = str(form.get("kind") or "")
            name = str(form.get("name") or "")
            if path == "/rollback":
                result = rollback(
                    kind, name, version=form.get("version") or None,
                    vault_root=vault, yes=True, force=True,
                )
            else:
                result = _edit_from_text(
                    kind, name, str(form.get("text") or ""),
                    vault_root=vault, yes=(path == "/apply"),
                )
            body = _result_panel(result) + (
                f'<p><a class="btn" href="/edit/{_esc(kind)}/{_esc(name)}">返回编辑</a> '
                f'<a class="btn" href="/history/{_esc(kind)}/{_esc(name)}">历史</a></p>'
            )
            self._send(200, _layout("编辑结果", body, assets))

        def _read_only(self):
            self._send(405, _layout("只读", "<p>只支持 GET/POST。</p>", self._assets()))

        do_PUT = _read_only  # noqa: N815
        do_PATCH = _read_only  # noqa: N815
        do_DELETE = _read_only  # noqa: N815

    return Handler


def _edit_from_text(kind: str, name: str, text: str, *, vault_root, yes: bool):
    """asset_edit.edit 只接受文件；UI 用临时文件复用同一校验/写路径。"""
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as handle:
        handle.write(text)
        tmp = Path(handle.name)
    try:
        from aiflow.tools.asset_edit import edit
        return edit(kind, name, from_file=tmp, vault_root=vault_root, yes=yes, force=False)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def create_edit_server(
    *,
    host: str = "127.0.0.1",
    port: int = 8766,
    vault_root=None,
    token: str | None = None,
) -> tuple[ThreadingHTTPServer | None, str, str | None]:
    if host not in _LOOPBACK_HOSTS:
        return None, "", f"refusing non-loopback host {host!r}; local-only"
    try:
        port_int = int(port)
    except (TypeError, ValueError):
        return None, "", f"invalid port: {port!r}"
    if not 0 <= port_int <= 65535:
        return None, "", f"invalid port: {port_int}"
    vault = _vault_root(vault_root)
    if not vault.is_dir():
        return None, "", f"vault not found: {vault}"
    generated = token or secrets.token_urlsafe(24)
    handler = _handler_factory(vault, generated)
    try:
        server = ThreadingHTTPServer((host, port_int), handler)
    except OSError as exc:
        return None, "", f"cannot bind {host}:{port_int}: {exc}"
    server.daemon_threads = True
    return server, generated, None


def serve_edit(*, host: str = "127.0.0.1", port: int = 8766, vault_root=None, token: str | None = None):
    server, token_value, err = create_edit_server(
        host=host, port=port, vault_root=vault_root, token=token,
    )
    if err:
        return make_failure(TOOL_NAME, errors=[{"type": "env", "message": err}])
    assert server is not None
    actual_host, actual_port = server.server_address[:2]
    print(
        f"aiflow edit: http://{actual_host}:{actual_port}/  token={token_value}  "
        "(local-only; Ctrl-C to stop)",
        file=sys.stderr,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return make_success(TOOL_NAME, data={"served": True, "host": actual_host, "port": actual_port})