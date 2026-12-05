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
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import yaml

from aiflow.core import session_lock
from aiflow.core.result import make_failure, make_success
from aiflow.core.state_machine import PHASES, allowed_targets
from aiflow.core.vault_schema import INDUSTRIES, MODES, ROLES
from aiflow.tools.asset_edit import (
    KINDS, _asset_path, _vault_root, create_asset, delete_asset, history, rollback,
)
from aiflow.tools.ui_bridge import request_session

TOOL_NAME = "edit_serve"


def _pending_path(vault: Path, kind: str, name: str) -> Path:
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
    return vault / ".history" / "pending" / kind / name / f"{stamp}.yaml"


def _save_pending(vault: Path, kind: str, name: str, text: str) -> Path:
    path = _pending_path(vault, kind, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _lock_conflict(vault: Path, kind: str, name: str, text: str):
    """If a fresh stage lock exists, save a pending draft and return a failure."""
    locks = session_lock.active_locks(vault)
    if not locks:
        return None
    lock = locks[0]
    pending = _save_pending(vault, kind, name, text)
    message = (
        f"stage {lock.get('stage')!r} (project {lock.get('project')!r}) is running; "
        f"apply blocked. Saved pending draft: {pending}"
    )
    return make_failure(
        "edit",
        errors=[{"type": "policy", "message": message}],
        next_actions=[f"aiflow edit pending apply {kind} {name}"],
    )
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
.stage-card{display:flex;gap:12px;border:1px solid var(--line);border-radius:12px;padding:14px;
margin-bottom:10px;background:#fff;box-shadow:0 1px 2px rgba(15,23,42,.03)}
.stage-card.dragging{opacity:.45;border-style:dashed}
.stage-card .drag{cursor:grab;color:#94a3b8;font-size:22px;padding:4px 2px;user-select:none}
.stage-main{flex:1;min-width:0}
.stage-actions{display:flex;flex-direction:column;gap:4px;align-items:stretch;min-width:88px}
.stage-actions .btn{padding:4px 8px;font-size:12px}
.stage-actions a{font-size:12px;text-align:center}
.stage-index{font-size:12px;color:var(--muted);margin-bottom:4px}
#stage-list{min-height:60px}
.empty-stages{border:2px dashed #cbd5e1;border-radius:12px;padding:24px;text-align:center;color:var(--muted)}
.flow-track{display:block;overflow:auto;padding:8px 4px 18px}
.flow-row{display:flex;gap:22px;align-items:stretch;margin-bottom:30px;position:relative}
.flow-row.row-reverse{flex-direction:row-reverse}
.flow-row:last-child{margin-bottom:4px}
.flow-row > .flow-node{flex:1 1 0;min-width:220px;max-width:none}
.flow-row.connector-right::after{content:"";position:absolute;right:24px;bottom:-30px;height:30px;
border-right:2px dashed #cbd5e1}
.flow-row.connector-left::after{content:"";position:absolute;left:24px;bottom:-30px;height:30px;
border-left:2px dashed #cbd5e1}
.flow-toolbar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.flow-toolbar label{font-size:12px;color:var(--muted);display:flex;gap:6px;align-items:center}
.flow-toolbar select{border:1px solid #cbd5e1;border-radius:7px;padding:5px 8px;background:#fff}
.flow-toolbar .zoom{font-size:12px;color:#475569;min-width:42px;text-align:center}
body.focus-flow aside{display:none}
body.focus-flow main{max-width:none;padding:0;background:var(--bg)}
body.focus-flow .page-head,body.focus-flow .callout,body.focus-flow .legend,
body.focus-flow #stage-details,body.focus-flow .playbook-info,body.focus-flow details.card{display:none!important}
body.focus-flow .flow-section{position:fixed;inset:0;z-index:100;margin:0;border-radius:0;
padding:18px;display:flex;flex-direction:column;background:var(--bg);box-shadow:none}
body.focus-flow .flow-section .page-head{display:flex!important;margin-bottom:8px}
body.focus-flow .flow-track{flex:1;overflow:auto;padding:8px}
body.focus-flow .flow-row > .flow-node{min-height:130px}
.flow-node{position:relative;flex:0 0 228px;background:#fff;border:1px solid var(--line);
border-radius:14px;border-top:5px solid #64748b;box-shadow:0 2px 8px rgba(15,23,42,.05);
transition:transform .12s ease,box-shadow .12s ease;cursor:grab}
.flow-node:hover{transform:translateY(-2px);box-shadow:0 6px 18px rgba(15,23,42,.10)}
.flow-node.dragging{opacity:.45;border-style:dashed}
.flow-node.drop-target{outline:3px solid #93c5fd;outline-offset:2px}
.flow-node:not(:last-child)::after{content:"→";position:absolute;right:-19px;top:46%;color:#94a3b8;font-size:18px}
.flow-main{display:block;padding:14px 14px 10px;color:var(--ink);text-decoration:none}
.flow-main:hover{text-decoration:none}
.flow-top{display:flex;justify-content:space-between;align-items:center;gap:8px}
.flow-index{font-size:12px;color:#64748b;font-weight:700}
.flow-id{font-family:ui-monospace,Menlo,monospace;font-size:11px;color:#94a3b8;
background:#f8fafc;border-radius:5px;padding:1px 5px;max-width:120px;overflow:hidden;text-overflow:ellipsis}
.flow-role{font-size:17px;font-weight:700;margin:6px 0 4px}
.flow-note{font-size:12.5px;color:#64748b;line-height:1.45;min-height:36px}
.flow-meta{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.flow-meta span{font-size:11px;color:#475569;background:#f1f5f9;border-radius:999px;padding:2px 8px}
.flow-actions{display:flex;gap:4px;align-items:center;padding:0 10px 10px}
.flow-actions button{border:1px solid var(--line);background:#fff;border-radius:6px;padding:2px 7px;
font-size:12px;cursor:pointer}
.flow-actions button:hover{background:#f8fafc}
.flow-actions .drag{color:#94a3b8;font-size:18px;cursor:grab;margin-left:auto;padding:0 4px}
.role-define{border-top-color:#2563eb}.role-define .flow-role{color:#1d4ed8}
.role-design{border-top-color:#7c3aed}.role-design .flow-role{color:#6d28d9}
.role-build{border-top-color:#059669}.role-build .flow-role{color:#047857}
.role-quality{border-top-color:#d97706}.role-quality .flow-role{color:#b45309}
.role-deliver{border-top-color:#64748b}.role-deliver .flow-role{color:#475569}
.role-conductor{border-top-color:#0f172a}.role-conductor .flow-role{color:#0f172a}
.legend{display:flex;gap:14px;flex-wrap:wrap;margin:2px 0 16px;font-size:12.5px;color:#475569}
.legend span::before{content:"";display:inline-block;width:10px;height:10px;border-radius:3px;
margin-right:5px;vertical-align:-1px;background:var(--dot,#64748b)}
.legend .l-define{--dot:#2563eb}.legend .l-design{--dot:#7c3aed}.legend .l-build{--dot:#059669}
.legend .l-quality{--dot:#d97706}.legend .l-deliver{--dot:#64748b}.legend .l-conductor{--dot:#0f172a}
.callout{background:#eff6ff;border:1px solid #bfdbfe;border-radius:12px;padding:12px 16px;
font-size:13px;color:#1e3a8a;margin-bottom:16px}
.phase-bar{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0 4px}
.phase-step{font-size:11.5px;color:#64748b;background:#f1f5f9;border:1px solid #e2e8f0;
border-radius:999px;padding:3px 9px}
.phase-step.done{background:#ecfdf5;border-color:#a7f3d0;color:#047857}
.phase-step.active{background:#2563eb;border-color:#2563eb;color:#fff;font-weight:700}
.phase-step.blocked{background:#fef2f2;border-color:#fecaca;color:#b91c1c}
.project-card h2{margin-bottom:4px}
.project-meta{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}
.guide h2{margin-top:26px}
.guide p,.guide li{line-height:1.7}
.example-pair{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:10px 0}
.good,.bad{border-radius:10px;padding:12px 14px;font-size:13px}
.good{background:#ecfdf5;border-left:4px solid #059669}
.bad{background:#fef2f2;border-left:4px solid #b91c1c}
.good b{color:#047857}.bad b{color:#b91c1c}
.step-list{counter-reset:s;list-style:none;padding-left:0}
.step-list li{counter-increment:s;margin:8px 0;padding-left:34px;position:relative}
.step-list li::before{content:counter(s);position:absolute;left:0;top:0;width:24px;height:24px;
border-radius:50%;background:#dbeafe;color:#1d4ed8;font-weight:700;display:flex;
align-items:center;justify-content:center;font-size:12px}
.stage-detail{border-left:4px solid #cbd5e1}
.detail-head{display:flex;gap:10px;align-items:center;justify-content:space-between;margin-bottom:10px}
.detail-head b{font-size:15px}
@media(max-width:860px){.shell{display:block}aside{width:auto;height:auto;position:static}
main{padding:20px}.page-head{display:block}.actions{margin-top:10px}.stage-card{flex-wrap:wrap}}
"""

_STAGE_JS = """
(function(){
  var flow=document.getElementById('flow-track');
  var details=document.getElementById('detail-list');
  var hidden=document.getElementById('stages_json');
  var form=document.getElementById('playbook-form');
  var orient=document.getElementById('flow-orientation');
  var zoomLabel=document.getElementById('zoom-label');
  var focusBtn=document.getElementById('focus-flow');
  if(!flow||!details||!hidden) return;
  var meta=window.AIFLOW_ROLE_META||{};
  var LABELS={define:'定义',design:'设计',build:'实现',quality:'质量',deliver:'交付',conductor:'主 CC'};
  var newId=0;
  var zoom=parseFloat(localStorage.getItem('aiflow.flow.zoom')||'1')||1;
  function node(key){return flow.querySelector('[data-flow-key="'+key+'"]');}
  function pane(key){return details.querySelector('[data-detail-key="'+key+'"]');}
  function field(key,name){var p=pane(key);var el=p?p.querySelector('[data-field="'+name+'"]'):null;return el?el.value:'';}
  function orderKeys(){return [].slice.call(details.querySelectorAll('[data-detail-key]')).map(function(p){return p.getAttribute('data-detail-key');});}
  function updateCard(key){
    var n=node(key),p=pane(key); if(!n||!p) return;
    var role=field(key,'role'), id=field(key,'id');
    var info=meta[role]||{purpose:'（角色不存在）',category:'deliver'};
    n.className='flow-node role-'+info.category;
    var main=n.querySelector('.flow-main');
    main.setAttribute('href', role==='conductor'?'/':'/roles/'+encodeURIComponent(role));
    n.querySelector('[data-flow-role]').textContent=role||'（未选角色）';
    n.querySelector('[data-flow-note]').textContent=info.purpose||'';
    n.querySelector('[data-flow-id]').textContent=id;
    var outs=field(key,'outputs').split('\\n').filter(function(x){return x.trim();});
    n.querySelector('[data-flow-outputs]').textContent=outs.length+' 产物';
    n.querySelector('[data-flow-label]').textContent=LABELS[info.category]||info.category;
    var title=p.querySelector('[data-detail-title]');
    if(title) title.textContent='阶段 '+(role||'?')+'（'+(id||'?')+'）';
    var link=p.querySelector('[data-role-link]');
    if(link){link.textContent=role==='conductor'?'主 CC':'查看角色';link.href=role==='conductor'?'/':'/roles/'+encodeURIComponent(role);}
  }
  function reindex(){orderKeys().forEach(function(k,i){var n=node(k);if(n)n.querySelector('[data-flow-index]').textContent='#'+(i+1);});}
  function reorderDetails(order){order.forEach(function(k){var p=pane(k);if(p)details.appendChild(p);});}
  function serialize(){
    var stages=orderKeys().map(function(k){
      return {id:field(k,'id').trim(),role:field(k,'role'),entry:field(k,'entry').trim(),
        outputs:field(k,'outputs').split('\\n').map(function(x){return x.trim();}).filter(Boolean)};
    });
    hidden.value=JSON.stringify(stages);
    orderKeys().forEach(updateCard);
    reindex();
  }
  function mode(){
    var v=orient?orient.value:'auto';
    if(v!=='auto') return v;
    return orderKeys().length<=4?'ltr':'snake';
  }
  function renderLayout(){
    var order=orderKeys(), nodes=order.map(node), m=mode();
    if(!order.length){flow.innerHTML='<div class="empty-stages">还没有阶段，点“+ 添加阶段”。</div>';return;}
    var per=order.length;
    if(m==='snake'){
      var width=flow.clientWidth||900;
      per=Math.max(2,Math.min(order.length,Math.floor(width/270)));
    }
    flow.innerHTML='';
    var rows=Math.ceil(order.length/per);
    for(var r=0;r<rows;r++){
      var row=document.createElement('div');
      row.className='flow-row'+(m==='rtl'||(m==='snake'&&r%2===1)?' row-reverse':'');
      if(m==='snake'&&r<rows-1){row.classList.add(r%2===0?'connector-right':'connector-left');}
      nodes.slice(r*per,(r+1)*per).forEach(function(n){row.appendChild(n);});
      flow.appendChild(row);
    }
    order.forEach(function(k){var n=node(k);if(n)n.draggable=true;});
    reindex(); order.forEach(updateCard);
  }
  function applyOrder(order){reorderDetails(order);serialize();renderLayout();}
  function applyZoom(){
    zoom=Math.max(0.5,Math.min(1.6,Math.round(zoom*100)/100));
    flow.style.zoom=zoom;
    if(zoomLabel) zoomLabel.textContent=Math.round(zoom*100)+'%';
    localStorage.setItem('aiflow.flow.zoom',String(zoom));
  }
  details.addEventListener('input',function(e){var p=e.target.closest('[data-detail-key]');if(p){updateCard(p.getAttribute('data-detail-key'));serialize();}});
  details.addEventListener('change',function(e){var p=e.target.closest('[data-detail-key]');if(p){updateCard(p.getAttribute('data-detail-key'));serialize();}});
  flow.addEventListener('click',function(e){
    var n=e.target.closest('[data-flow-key]'); if(!n) return;
    var k=n.getAttribute('data-flow-key');
    if(e.target.matches('[data-up]')||e.target.matches('[data-down]')){
      var order=orderKeys(); var i=order.indexOf(k);
      if(e.target.matches('[data-up]')&&i>0){order.splice(i,1);order.splice(i-1,0,k);applyOrder(order);}
      if(e.target.matches('[data-down]')&&i<order.length-1){order.splice(i,1);order.splice(i+1,0,k);applyOrder(order);}
    } else if(e.target.matches('[data-del]')){
      if(confirm('删除该阶段？')){n.remove();var p=pane(k);if(p)p.remove();applyOrder(orderKeys());}
    }
  });
  var dragKey=null, overKey=null, overAfter=false;
  function clearDrop(){flow.querySelectorAll('.drop-target').forEach(function(n){n.classList.remove('drop-target');});}
  flow.addEventListener('dragstart',function(e){
    var n=e.target.closest('[data-flow-key]'); if(!n) return;
    dragKey=n.getAttribute('data-flow-key'); n.classList.add('dragging');
    if(e.dataTransfer){e.dataTransfer.effectAllowed='move';try{e.dataTransfer.setData('text/plain',dragKey);}catch(x){}}
  });
  flow.addEventListener('dragover',function(e){
    e.preventDefault(); if(!dragKey) return;
    var t=e.target.closest('[data-flow-key]'); if(!t) return;
    var k=t.getAttribute('data-flow-key'); if(k===dragKey) return;
    clearDrop(); t.classList.add('drop-target'); overKey=k;
    var rect=t.getBoundingClientRect();
    var reverse=t.closest('.flow-row')&&t.closest('.flow-row').classList.contains('row-reverse');
    overAfter=reverse?(e.clientX<rect.left+rect.width/2):(e.clientX>rect.left+rect.width/2);
  });
  flow.addEventListener('drop',function(e){
    e.preventDefault(); if(!dragKey||!overKey) return;
    var order=orderKeys(); var from=order.indexOf(dragKey); if(from<0) return;
    order.splice(from,1);
    var idx=order.indexOf(overKey); if(idx<0) idx=order.length-1;
    order.splice(overAfter?idx+1:idx,0,dragKey);
    dragKey=null; overKey=null; clearDrop(); applyOrder(order);
  });
  flow.addEventListener('dragend',function(){dragKey=null;overKey=null;clearDrop();flow.querySelectorAll('.dragging').forEach(function(n){n.classList.remove('dragging');});});
  var add=document.getElementById('add-stage');
  if(add){
    add.addEventListener('click',function(){
      newId+=1; var k='new'+newId;
      var ft=document.getElementById('flow-template').content.cloneNode(true);
      var dt=document.getElementById('detail-template').content.cloneNode(true);
      var fn=ft.querySelector('[data-flow-key]'); fn.setAttribute('data-flow-key',k);
      var dn=dt.querySelector('[data-detail-key]'); dn.setAttribute('data-detail-key',k);
      var count=orderKeys().length+1;
      dn.querySelector('[data-field=id]').value='stage_'+count;
      details.appendChild(dt); flow.appendChild(ft);
      updateCard(k); applyOrder(orderKeys());
    });
  }
  if(orient){orient.value=localStorage.getItem('aiflow.flow.orientation')||orient.value;
    orient.addEventListener('change',function(){localStorage.setItem('aiflow.flow.orientation',orient.value);renderLayout();});}
  var zi=document.getElementById('zoom-in'),zo=document.getElementById('zoom-out'),zf=document.getElementById('zoom-fit');
  if(zi)zi.addEventListener('click',function(){zoom+=0.1;applyZoom();});
  if(zo)zo.addEventListener('click',function(){zoom-=0.1;applyZoom();});
  if(zf)zf.addEventListener('click',function(){var n=orderKeys().length;zoom=n<=3?1:n<=5?0.9:n<=8?0.8:0.65;applyZoom();});
  flow.addEventListener('wheel',function(e){if(e.ctrlKey){e.preventDefault();zoom+=(e.deltaY<0?0.1:-0.1);applyZoom();}},{passive:false});
  if(focusBtn){focusBtn.addEventListener('click',function(){document.body.classList.toggle('focus-flow');focusBtn.textContent=document.body.classList.contains('focus-flow')?'退出全屏':'全屏流程';setTimeout(renderLayout,30);});}
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&document.body.classList.contains('focus-flow')){document.body.classList.remove('focus-flow');if(focusBtn)focusBtn.textContent='全屏流程';setTimeout(renderLayout,30);}});
  if(form) form.addEventListener('submit',function(){serialize();});
  applyZoom(); serialize(); renderLayout();
})();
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
    guide = ' class="active"' if active == "guide" else ""
    return (
        '<aside><div class="brand">aiflow<small>编排工作台 · local</small></div>'
        f'<a href="/"{home}>🏠 工作台</a>'
        f'<a href="/guide"{guide}>📘 使用指南</a>'
        f'<div class="navlabel">角色</div>{roles}'
        f'<div class="navlabel">剧本</div>{playbooks}'
        f'<div class="navlabel">项目</div>{projects or "<span class=small style=color:#64748b>（暂无）</span>"}'
        '</aside>'
    )


def _layout(title: str, body: str, assets: dict, active: str = "", refresh_seconds: int = 0) -> str:
    refresh = (
        f'<meta http-equiv="refresh" content="{int(refresh_seconds)}">'
        if refresh_seconds and refresh_seconds > 0 else ""
    )
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
{refresh}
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


def _load_playbook(vault: Path, name: str) -> dict | None:
    path = vault / "playbooks" / f"{name}.yaml"
    if not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return None
    return data if isinstance(data, dict) else None


_PHASE_FLOW = ("docs_only", "code_init", "requirement", "development", "review", "test", "done")


def _phase_bar(phase: str) -> str:
    phase = str(phase or "")
    steps = []
    current = _PHASE_FLOW.index(phase) if phase in _PHASE_FLOW else -1
    for index, name in enumerate(_PHASE_FLOW):
        if phase in ("blocked", "maintenance"):
            cls = "phase-step blocked" if index == 0 and phase == "blocked" else "phase-step"
        elif index < current:
            cls = "phase-step done"
        elif index == current:
            cls = "phase-step active"
        else:
            cls = "phase-step"
        steps.append(f'<span class="{cls}">{_esc(name)}</span>')
    if phase in ("blocked", "maintenance"):
        steps.append(f'<span class="phase-step blocked">{_esc(phase)}</span>')
    return f'<div class="phase-bar">{"".join(steps)}</div>'


def _load_state(vault: Path, name: str) -> dict | None:
    path = vault / "projects" / name / "state.yaml"
    if not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return None
    return data if isinstance(data, dict) else None


def _lines(value) -> list[str]:
    return [line.strip() for line in str(value or "").splitlines() if line.strip()]


def _select_field(label: str, name: str, value: str, options: list[str], help_text: str) -> str:
    opts = "".join(
        f'<option value="{_esc(opt)}"{" selected" if str(value) == opt else ""}>{_esc(opt or "（未设置）")}</option>'
        for opt in options
    )
    return (
        f'<div class="field"><label>{_esc(label)}</label>'
        f'<select name="{_esc(name)}">{opts}</select>'
        f'<div class="help">{help_text}</div></div>'
    )


def _state_form(assets: dict, name: str, state: dict, token: str, result=None) -> str:
    project = state.get("project") if isinstance(state.get("project"), dict) else {}
    phase = str(project.get("phase") or "")
    role = str(state.get("role") or "")
    mode = str(state.get("mode") or "")
    industry = str(state.get("industry") or "")
    playbook = str(project.get("playbook") or "")
    profile = str(((project.get("execution") or {}) if isinstance(project.get("execution"), dict) else {}).get("profile") or "")
    allowed = list(allowed_targets(phase)) if phase else list(PHASES)
    phase_options = list(dict.fromkeys([phase, *allowed])) if phase else list(PHASES)
    role_options = list(dict.fromkeys([role, *ROLES])) if role else list(ROLES)
    mode_options = list(dict.fromkeys([mode, *MODES])) if mode else list(MODES)
    industry_options = list(dict.fromkeys([industry, *INDUSTRIES])) if industry else list(INDUSTRIES)
    playbook_options = ["", *assets.get("playbook", [])]
    if playbook and playbook not in playbook_options:
        playbook_options.append(playbook)
    chips = "".join(f'<span class="chip">{_esc(item)}</span>' for item in allowed) or '<span class="muted">（无）</span>'
    body = f"""
<div class="page-head"><div><h1>项目：{_esc(name)}</h1>
<p class="sub">当前阶段、角色、模式与剧本。阶段只能按状态机允许的方向前进。</p></div>
<div class="actions"><a class="btn" href="/projects">← 项目列表</a>
<a class="btn" href="/edit/state/{_esc(name)}">YAML 高级模式</a>
<a class="btn" href="/history/state/{_esc(name)}">历史版本</a></div></div>
{_result_panel(result)}
<div class="card">{_phase_bar(phase)}
<p class="small muted" style="margin-bottom:0">蓝色=当前阶段，绿色=已完成；blocked/maintenance 单独显示。</p></div>
<div class="grid">
  <div class="card stat"><div class="l">当前阶段</div><div class="n">{_esc(phase or "?")}</div></div>
  <div class="card stat"><div class="l">当前角色</div><div class="n">{_esc(role or "?")}</div></div>
  <div class="card stat"><div class="l">模式/行业</div><div class="n" style="font-size:16px">{_esc(mode or "?")} / {_esc(industry or "?")}</div></div>
  <div class="card stat"><div class="l">当前任务</div><div class="n" style="font-size:16px">{_esc(project.get("active_task") or "—")}</div></div>
</div>
<div class="card"><b>可转阶段：</b>{chips}
<p class="small muted" style="margin-bottom:0">需要跳转/回退请用 YAML 高级模式；表单只提供状态机允许的下一步。</p></div>
<form method="post" data-dirty class="card">
<input type="hidden" name="token" value="{_esc(token)}">
<div class="section-title">项目状态</div>
<div class="form-grid">
  {_select_field("阶段 phase", "phase", phase, phase_options, "当前阶段；只列出状态机允许的下一步。")}
  {_select_field("当前角色 role", "role", role, role_options, "当前帽子/工作角色；不是历史 roles_used。")}
  {_select_field("模式 mode", "mode", mode, mode_options, "影响默认角色/预算/文档策略。")}
  {_select_field("行业 industry", "industry", industry, industry_options, "决定默认行业包/pack。")}
  {_select_field("剧本 playbook", "playbook", playbook, playbook_options, "主 CC 读取的阶段编排。")}
  {_role_field("当前任务 active_task", "active_task", project.get("active_task", ""), "任务号或简短描述；可为空。", kind="text", example="T-20261128-001")}
</div>
<div class="section-title">目标 / 技术栈 / 约束</div>
<div class="form-grid">
  {_role_field("目标 goals", "goals", project.get("goals", []), "一行一个；可验证的目标。", kind="textarea", rows=4)}
  {_role_field("技术栈 stack", "stack", project.get("stack", []), "一行一个；语言/框架/板卡/工具链。", kind="textarea", rows=4)}
  {_role_field("约束 constraints", "constraints", project.get("constraints", []), "一行一个；例如 no-trace、不能联网。", kind="textarea", rows=4)}
</div>
<div class="section-title">只读信息</div>
<div class="form-grid">
  <div class="field"><label>公司</label><input type="text" value="{_esc(project.get("company") or "")}" disabled></div>
  <div class="field"><label>代码根 code_root</label><input type="text" value="{_esc(project.get("root") or "")}" disabled></div>
  <div class="field"><label>执行 profile</label><input type="text" value="{_esc(profile)}" disabled></div>
  <div class="field"><label>更新时间</label><input type="text" value="{_esc(project.get("updated_at") or "")}" disabled></div>
</div>
<div class="actions" style="margin-top:22px">
  <button class="btn" type="submit" formaction="/projects/{_esc(name)}/preview">预览修改（不写入）</button>
  <button class="btn btn-primary" type="submit" formaction="/projects/{_esc(name)}/apply"
    data-confirm="确认保存并生效？会先备份当前版本。">保存并生效</button>
</div>
</form>
<details class="card"><summary>查看当前 YAML（只读）</summary>
<pre>{_esc(yaml.safe_dump(state, allow_unicode=True, sort_keys=False))}</pre></details>
"""
    return _layout(f"项目 {name}", body, assets, active=f"projects/{name}")


def _state_from_form(form: dict, original: dict) -> dict:
    state = dict(original)
    project = dict(state.get("project") or {})
    project["phase"] = str(form.get("phase") or project.get("phase") or "")
    project["playbook"] = str(form.get("playbook") or "")
    project["active_task"] = str(form.get("active_task") or "").strip()
    project["goals"] = _lines(form.get("goals"))
    project["stack"] = _lines(form.get("stack"))
    project["constraints"] = _lines(form.get("constraints"))
    project["updated_at"] = date.today().isoformat()
    state["project"] = project
    state["role"] = str(form.get("role") or state.get("role") or "")
    state["mode"] = str(form.get("mode") or state.get("mode") or "")
    state["industry"] = str(form.get("industry") or state.get("industry") or "")
    return state


def _role_options(roles: list[str], selected: str) -> str:
    options = list(roles)
    if "conductor" not in options:
        options.append("conductor")
    return "".join(
        f'<option value="{_esc(role)}"{" selected" if role == selected else ""}>{_esc(role)}</option>'
        for role in options
    )


_ROLE_CATEGORY = {
    "requirement": "define", "product": "define", "user": "define",
    "architect": "design", "tech_lead": "design",
    "developer": "build",
    "reviewer": "quality", "tester": "quality",
    "git": "deliver", "manager": "deliver", "mentor": "deliver",
    "project-analyst": "deliver", "conductor": "conductor",
}
_CATEGORY_LABEL = {
    "define": "定义", "design": "设计", "build": "实现",
    "quality": "质量", "deliver": "交付", "conductor": "主 CC",
}


def _role_meta(vault: Path, roles: list[str]) -> dict:
    meta = {}
    for role in roles:
        data = _load_role(vault, role) or {}
        meta[role] = {
            "purpose": str(data.get("purpose") or "（未填写职责）"),
            "category": _ROLE_CATEGORY.get(role, "deliver"),
        }
    meta["conductor"] = {
        "purpose": "主 CC 执行 patch/build/deploy 等副作用",
        "category": "conductor",
    }
    return meta


def _flow_node(stage: dict, key: str, index: int, meta: dict) -> str:
    role = str(stage.get("role") or "")
    info = meta.get(role) or {"purpose": "（角色不存在）", "category": "deliver"}
    outputs = stage.get("outputs") or []
    href = "/" if role == "conductor" else f"/roles/{role}"
    note = str(info.get("purpose") or "")[:90]
    return f"""
<div class="flow-node role-{_esc(info.get('category', 'deliver'))}" data-flow-key="{_esc(key)}" draggable="true">
  <a class="flow-main" href="{_esc(href)}">
    <div class="flow-top"><span class="flow-index" data-flow-index>#{index}</span>
      <span class="flow-id" data-flow-id>{_esc(stage.get('id', ''))}</span></div>
    <div class="flow-role" data-flow-role>{_esc(role or '（未选角色）')}</div>
    <div class="flow-note" data-flow-note>{_esc(note)}</div>
    <div class="flow-meta"><span data-flow-outputs>{len(outputs)} 产物</span>
      <span data-flow-label>{_esc(_CATEGORY_LABEL.get(info.get('category', 'deliver'), '交付'))}</span></div>
  </a>
  <div class="flow-actions">
    <button type="button" data-up title="上移">↑</button>
    <button type="button" data-down title="下移">↓</button>
    <button type="button" class="btn-danger" data-del title="删除">删除</button>
    <span class="drag" title="拖动排序">⠿</span>
  </div>
</div>"""


def _stage_detail(stage: dict, key: str, roles: list[str]) -> str:
    role = str(stage.get("role") or "")
    outputs = _list_text(stage.get("outputs") or [])
    return f"""
<div class="stage-detail card" data-detail-key="{_esc(key)}">
  <div class="detail-head"><b data-detail-title>阶段 {_esc(role or '?')}（{_esc(stage.get('id', '?'))}）</b>
    <a data-role-link href="/roles/{_esc(role) if role and role != 'conductor' else 'roles'}">查看角色</a></div>
  <div class="form-grid">
    <div class="field"><label>阶段 id</label>
      <input data-field="id" required value="{_esc(stage.get('id', ''))}" placeholder="requirement">
      <div class="help">小写字母/数字/下划线，唯一；用于 stage 引用。</div></div>
    <div class="field"><label>角色</label>
      <select data-field="role" required>{_role_options(roles, role)}</select>
      <div class="help">这一阶段由谁做；conductor 表示主 CC 自己执行副作用。</div></div>
    <div class="field"><label>进入条件 entry</label>
      <input data-field="entry" required value="{_esc(stage.get('entry', ''))}" placeholder="需求已确认 / 上一阶段 approved">
      <div class="help">人读的进入条件；aiflow 不执行它。</div></div>
    <div class="field"><label>产物 outputs（一行一个）</label>
      <textarea data-field="outputs" rows="3" placeholder="requirement.md">{_esc(outputs)}</textarea>
      <div class="help">下一阶段会消费这些文件。</div></div>
  </div>
</div>"""


def _flow_template(roles: list[str], meta: dict) -> str:
    role = roles[0] if roles else "conductor"
    info = meta.get(role) or {"purpose": "", "category": "deliver"}
    return f"""
<template id="flow-template">
  <div class="flow-node role-{_esc(info.get('category', 'deliver'))}" data-flow-key="new" draggable="true">
    <a class="flow-main" href="/roles/{_esc(role)}">
      <div class="flow-top"><span class="flow-index" data-flow-index>#</span>
        <span class="flow-id" data-flow-id></span></div>
      <div class="flow-role" data-flow-role>{_esc(role)}</div>
      <div class="flow-note" data-flow-note>{_esc(info.get('purpose', ''))}</div>
      <div class="flow-meta"><span data-flow-outputs>0 产物</span>
        <span data-flow-label>{_esc(_CATEGORY_LABEL.get(info.get('category', 'deliver'), '交付'))}</span></div>
    </a>
    <div class="flow-actions">
      <button type="button" data-up>↑</button><button type="button" data-down>↓</button>
      <button type="button" class="btn-danger" data-del>删除</button>
      <span class="drag">⠿</span>
    </div>
  </div>
</template>"""


def _detail_template(roles: list[str]) -> str:
    role = roles[0] if roles else "conductor"
    return f"""
<template id="detail-template">
  <div class="stage-detail card" data-detail-key="new">
    <div class="detail-head"><b data-detail-title>阶段</b>
      <a data-role-link href="/roles/{_esc(role)}">查看角色</a></div>
    <div class="form-grid">
      <div class="field"><label>阶段 id</label><input data-field="id" required value=""></div>
      <div class="field"><label>角色</label>
        <select data-field="role" required>{_role_options(roles, role)}</select></div>
      <div class="field"><label>进入条件 entry</label><input data-field="entry" required value=""></div>
      <div class="field"><label>产物 outputs（一行一个）</label>
        <textarea data-field="outputs" rows="3"></textarea></div>
    </div>
  </div>
</template>"""


def _playbook_form(assets: dict, name: str, playbook: dict, token: str, result=None, *, vault: Path) -> str:
    stages = playbook.get("stages") or []
    budgets = playbook.get("budgets") or {}
    roles = assets.get("role", [])
    meta = _role_meta(vault, roles)
    flow = "".join(
        _flow_node(stage if isinstance(stage, dict) else {}, f"s{i}", i + 1, meta)
        for i, stage in enumerate(stages)
    )
    details = "".join(
        _stage_detail(stage if isinstance(stage, dict) else {}, f"s{i}", roles)
        for i, stage in enumerate(stages)
    )
    import json
    initial_stages = json.dumps([
        {
            "id": str(stage.get("id") or ""),
            "role": str(stage.get("role") or ""),
            "entry": str(stage.get("entry") or ""),
            "outputs": [str(x) for x in (stage.get("outputs") or [])],
        }
        for stage in stages if isinstance(stage, dict)
    ], ensure_ascii=False)
    meta_json = json.dumps(meta, ensure_ascii=False).replace("</", "<\\/")
    body = f"""
<div class="page-head"><div><h1>剧本：{_esc(name)}</h1>
<p class="sub">{_esc(playbook.get("description") or "按阶段编排角色与产物。")}</p></div>
<div class="actions"><a class="btn" href="/playbooks">← 剧本列表</a>
<a class="btn" href="/edit/playbook/{_esc(name)}">YAML 高级模式</a>
<a class="btn" href="/history/playbook/{_esc(name)}">历史版本</a>
<form method="post" action="/playbooks/{_esc(name)}/delete" data-confirm="确认删除该剧本？会移到 .history/trash，可回滚。">
<input type="hidden" name="token" value="{_esc(token)}">
<button class="btn btn-danger" type="submit">删除剧本</button></form></div></div>
{_result_panel(result)}
<div class="callout"><b>先看流程：</b>点角色卡片进入角色编辑；拖动卡片或用 ↑/↓ 调整顺序；
<b>阶段细节、预算和保存</b>在下方滚动区域。</div>
<div class="legend">
  <span class="l-define">定义</span><span class="l-design">设计</span><span class="l-build">实现</span>
  <span class="l-quality">质量</span><span class="l-deliver">交付</span><span class="l-conductor">主 CC</span>
</div>
<section class="card flow-section">
  <div class="page-head" style="margin-bottom:8px"><div><h2>流程</h2>
    <p class="sub" style="margin:0">一条流：可切换方向/蛇形，可缩放；点卡片进角色，拖动排序。</p></div>
    <div class="flow-toolbar">
      <label>布局 <select id="flow-orientation">
        <option value="auto">自动（少则横排，多则蛇形）</option>
        <option value="ltr">左 → 右</option>
        <option value="rtl">右 → 左</option>
        <option value="snake">蛇形换行</option>
      </select></label>
      <button class="btn" type="button" id="zoom-out">−</button>
      <span class="zoom" id="zoom-label">100%</span>
      <button class="btn" type="button" id="zoom-in">+</button>
      <button class="btn" type="button" id="zoom-fit">适应</button>
      <button class="btn" type="button" id="focus-flow">全屏流程</button>
      <button class="btn btn-primary" type="button" id="add-stage">+ 添加阶段</button>
      <a class="btn" href="#stage-details">阶段细节 ↓</a>
    </div></div>
  <div class="flow-track" id="flow-track"><div class="flow-row">{flow}</div></div>
</section>
<form method="post" id="playbook-form" data-dirty>
<input type="hidden" name="token" value="{_esc(token)}">
<input type="hidden" name="stages_json" id="stages_json" value="{_esc(initial_stages)}">
<section class="card" id="stage-details">
  <h2>阶段细节</h2><p class="sub">这里改每阶段的 id/角色/进入条件/产物；上方卡片会同步更新。</p>
  <div id="detail-list">{details}</div>
</section>
<section class="card playbook-info">
  <h2>剧本信息与预算</h2>
  <div class="form-grid">
    <div class="field"><label>剧本名</label><input type="text" value="{_esc(name)}" disabled>
      <div class="help">文件名，不可在这里改。</div></div>
    {_role_field("版本", "version", playbook.get("version", 1), "整数；重要修改递增。", kind="number")}
    {_role_field("描述 description", "description", playbook.get("description", ""), "一句话说明这个剧本适用什么任务。", kind="textarea", rows=3, example="从需求到复审到提交的常规功能开发。")}
    {_role_field("最大复审轮数 max_review_loops", "max_review_loops", budgets.get("max_review_loops", 3), "复审回环上限。", kind="number")}
    {_role_field("每角色最多问题 max_questions_per_role", "max_questions_per_role", budgets.get("max_questions_per_role", 8), "1-8；避免追问爆炸。", kind="number")}
    {_role_field("最多提问轮数 max_question_rounds", "max_question_rounds", budgets.get("max_question_rounds", 3), "1-3；可选。", kind="number")}
  </div>
  <div class="actions" style="margin-top:22px">
    <button class="btn" type="submit" formaction="/playbooks/{_esc(name)}/preview">预览修改（不写入）</button>
    <button class="btn btn-primary" type="submit" formaction="/playbooks/{_esc(name)}/apply"
      data-confirm="确认保存并生效？会先备份当前版本。">保存并生效</button>
  </div>
</section>
</form>
{_flow_template(roles, meta)}
{_detail_template(roles)}
<script>window.AIFLOW_ROLE_META={meta_json};</script>
<script>{_STAGE_JS}</script>
<details class="card"><summary>查看当前 YAML（只读）</summary>
<pre>{_esc(yaml.safe_dump(playbook, allow_unicode=True, sort_keys=False))}</pre></details>
"""
    return _layout(f"剧本 {name}", body, assets, active=f"playbooks/{name}")


def _playbook_from_form(form: dict, original: dict) -> dict:
    import json

    raw = str(form.get("stages_json") or "[]")
    try:
        stages_raw = json.loads(raw)
    except ValueError as exc:
        raise ValueError(f"stages_json 不是合法 JSON: {exc}") from exc
    if not isinstance(stages_raw, list):
        raise ValueError("stages 必须是数组")
    stages = []
    for item in stages_raw:
        if not isinstance(item, dict):
            raise ValueError("每个 stage 必须是对象")
        outputs = item.get("outputs")
        if isinstance(outputs, str):
            outputs = [line.strip() for line in outputs.splitlines() if line.strip()]
        elif not isinstance(outputs, list):
            outputs = []
        stages.append({
            "id": str(item.get("id") or "").strip(),
            "role": str(item.get("role") or "").strip(),
            "entry": str(item.get("entry") or "").strip(),
            "outputs": [str(x).strip() for x in outputs if str(x).strip()],
        })

    def maybe_int(key: str, default: int) -> int:
        raw_value = str(form.get(key) or "").strip()
        return int(raw_value) if raw_value else default

    playbook = dict(original)
    playbook["version"] = maybe_int("version", original.get("version", 1))
    playbook["description"] = str(form.get("description") or "").strip()
    playbook["stages"] = stages
    budgets = {
        "max_review_loops": maybe_int("max_review_loops", 3),
        "max_questions_per_role": maybe_int("max_questions_per_role", 8),
    }
    rounds = str(form.get("max_question_rounds") or "").strip()
    if rounds:
        budgets["max_question_rounds"] = int(rounds)
    playbook["budgets"] = budgets
    return playbook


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
<a class="btn" href="/history/role/{_esc(name)}">历史版本</a>
<form method="post" action="/roles/{_esc(name)}/delete" data-confirm="确认删除该角色？会移到 .history/trash，可回滚。">
<input type="hidden" name="token" value="{_esc(token)}">
<button class="btn btn-danger" type="submit">删除角色</button></form></div></div>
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
        '<p class="sub">角色 = 一类工作的契约。先写清“读什么/交什么/禁止什么”，再让主 CC 派工。</p></div>'
        '<div class="actions"><a class="btn btn-primary" href="/new/role">新建角色</a></div></div>'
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
            f'<p class="muted">阶段顺序、每阶段角色、进入条件与产物。支持拖拽排序、增删阶段。</p>'
            f'<p class="actions"><a class="btn btn-primary" href="/playbooks/{_esc(name)}">打开编排</a>'
            f'<a class="btn" href="/edit/playbook/{_esc(name)}">YAML</a></p></div>'
        )
    body = (
        '<div class="page-head"><div><h1>剧本</h1>'
        '<p class="sub">剧本 = 阶段顺序 + 每阶段用哪个角色 + 产物。第二批会做拖拽卡片。</p></div>'
        '<div class="actions"><a class="btn btn-primary" href="/new/playbook">新建剧本</a></div></div>'
        '<div class="grid">' + ("".join(cards) or '<div class="card">（暂无剧本）</div>') + '</div>'
    )
    return _layout("剧本", body, assets, active="playbooks")


def _new_asset_form(assets: dict, kind: str, token: str, result=None) -> str:
    is_role = kind == "role"
    label = "角色" if is_role else "剧本"
    back = "/roles" if is_role else "/playbooks"
    pattern = r"[a-z][a-z0-9_-]*" if is_role else r"[a-z][a-z0-9_]*"
    body = f"""
<div class="page-head"><div><h1>新建{label}</h1>
<p class="sub">先创建最小可用{label}；创建后再进编辑页补职责、阶段、工具与禁止项。</p></div>
<div class="actions"><a class="btn" href="{back}">← {label}列表</a></div></div>
{_result_panel(result)}
<form method="post" action="/new/{kind}/apply" class="card">
<input type="hidden" name="token" value="{_esc(token)}">
<div class="form-grid">
  <div class="field"><label>名称</label>
    <input type="text" name="name" required pattern="{pattern}" placeholder="例如 {'reviewer' if is_role else 'feature_flow'}">
    <div class="help">小写字母开头；{'可含 - _' if is_role else '只含小写/数字/_'}；创建后改名需删掉重建。</div>
  </div>
</div>
<p class="actions"><button class="btn btn-primary" type="submit" data-confirm="确认创建？">创建{label}</button></p>
</form>
"""
    return _layout(f"新建{label}", body, assets, active="roles" if is_role else "playbooks")


def _start_page(assets: dict, token: str, result=None) -> str:
    projects = assets.get("state") or []
    playbooks = assets.get("playbook") or []
    project_opts = "".join(
        f'<option value="{_esc(name)}">{_esc(name)}</option>' for name in projects
    ) or '<option value="">（没有已 attach 的项目）</option>'
    playbook_opts = '<option value="">（按 intent 自动选）</option>' + "".join(
        f'<option value="{_esc(name)}">{_esc(name)}</option>' for name in playbooks
    )
    prompt = ""
    if result is not None and getattr(result, "ok", False):
        data = result.data or {}
        prompt = (
            f'<div class="card"><h2>启动提示词（复制给主 CC）</h2>'
            f'<pre>{_esc(data.get("prompt") or "")}</pre>'
            f'<p class="small muted">请求文件：{_esc(data.get("path") or "")}；'
            f'主 CC 也可运行 <code>aiflow ui accept {_esc(data.get("id") or "")} --yes</code>。</p></div>'
        )
    body = f"""
<div class="page-head"><div><h1>开始会话</h1>
<p class="sub">只生成请求和启动提示词，不直接控制 CC；由你或主 CC 确认后执行 conductor start。</p></div>
<div class="actions"><a class="btn" href="/">← 工作台</a></div></div>
{_result_panel(result)}
{prompt}
<form method="post" action="/start/apply" class="card">
<input type="hidden" name="token" value="{_esc(token)}">
<div class="form-grid">
  <div class="field"><label>项目</label><select name="project" required>{project_opts}</select></div>
  <div class="field"><label>意图 intent</label><select name="intent">
    <option value="onboard">onboard</option><option value="architecture">architecture</option>
    <option value="change">change</option><option value="bug">bug</option></select></div>
  <div class="field"><label>剧本（可选）</label><select name="playbook">{playbook_opts}</select></div>
</div>
<div class="field"><label>备注（可选）</label><textarea name="note" rows="3" placeholder="例如：先做架构评审，不改代码"></textarea></div>
<p class="actions"><button class="btn btn-primary" type="submit">生成启动提示词</button></p>
</form>
"""
    return _layout("开始会话", body, assets, active="home")


def _projects_page(assets: dict, vault: Path) -> str:
    cards = []
    for name in assets["state"]:
        state = _load_state(vault, name) or {}
        project = state.get("project") if isinstance(state.get("project"), dict) else {}
        phase = str(project.get("phase") or "")
        role = str(state.get("role") or "")
        mode = str(state.get("mode") or "")
        industry = str(state.get("industry") or "")
        task = str(project.get("active_task") or "")
        playbook = str(project.get("playbook") or "")
        allowed = list(allowed_targets(phase)) if phase else []
        next_chips = "".join(f'<span class="badge warn">{_esc(item)}</span>' for item in allowed)
        cards.append(
            f'<div class="card project-card"><div class="page-head" style="margin-bottom:4px">'
            f'<h2><a href="/projects/{_esc(name)}">{_esc(name)}</a></h2>'
            f'<span class="badge ok">{_esc(phase or "?")}</span></div>'
            f'<p class="muted">{_esc(project.get("company") or "personal")} · 剧本 {_esc(playbook or "未设置")}</p>'
            f'{_phase_bar(phase)}'
            f'<div class="project-meta"><span class="badge">角色 {_esc(role or "?")}</span>'
            f'<span class="badge">{_esc(mode or "?")}/{_esc(industry or "?")}</span>'
            f'<span class="badge">任务 {_esc(task or "—")}</span>'
            f'<span class="badge">更新 {_esc(project.get("updated_at") or "—")}</span></div>'
            f'<p class="small muted">下一步：{next_chips or "（无）"}</p>'
            f'<p class="actions" style="margin-bottom:0">'
            f'<a class="btn btn-primary" href="/projects/{_esc(name)}">打开项目状态</a>'
            f'<a class="btn" href="/edit/state/{_esc(name)}">YAML</a></p></div>'
        )
    body = (
        '<div class="page-head"><div><h1>项目</h1>'
        '<p class="sub">项目 state 决定主 CC 从哪个阶段、用哪个角色/剧本开始。'
        '打开卡片查看阶段进度和下一步。</p></div></div>'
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
<p class="actions"><a class="btn btn-primary" href="/start">开始会话</a>
<a class="btn" href="/guide">打开使用指南</a></p>
</section>
<section class="card"><h2>角色</h2><div class="chips">__ROLECHIPS__</div></section>
""".replace("__ROLES__", str(len(assets["role"]))).replace(
        "__PLAYBOOKS__", str(len(assets["playbook"]))
    ).replace("__PROJECTS__", str(len(assets["state"]))).replace(
        "__ROLECHIPS__",
        "".join(f'<a class="chip" href="/roles/{_esc(n)}">{_esc(n)}</a>' for n in assets["role"]),
    )
    return _layout("工作台", body, assets, active="home")


def _guide_page(assets: dict) -> str:
    body = """
<div class="page-head"><div><h1>使用指南</h1>
<p class="sub">从“改哪个文件”到“主 CC 怎么用”，先看这一页。</p></div></div>
<div class="callout"><b>一句话：</b>这个工作台改的是 aiflow 的“编排资产”（角色/剧本/项目 state），
不是公司代码。改完先预览，保存后由主 CC 在下一个阶段/新会话读取。</div>
<section class="card guide">
<h2>1. 它在 aiflow 的哪一环</h2>
<div class="flow">
  <div class="step"><b>① 编排（本工作台）</b><small>角色：谁来做、读什么、禁止什么<br>剧本：阶段顺序、每阶段角色、产物<br>项目 state：当前阶段/模式/任务</small></div>
  <div class="step"><b>② 执行（主 CC / conductor）</b><small>读 state + playbook + role，派只读子 agent，跑工具，收 handoff</small></div>
  <div class="step"><b>③ 查看（dashboard）</b><small>阶段、事件、交接、证据、审计</small></div>
</div>

<h2>2. 角色怎么改（先改 4 个字段就够）</h2>
<ol class="step-list">
  <li><b>purpose</b>：一句话说清这个角色为什么存在、边界在哪。</li>
  <li><b>inputs / outputs</b>：只给有界输入；输出写具体文件名和格式。</li>
  <li><b>forbidden_actions</b>：至少写一项，例如 write_project / deploy / commit。</li>
  <li><b>handoff</b>：交给谁、交哪些文件；这是和下一阶段的契约。</li>
</ol>
<div class="example-pair">
  <div class="good"><b>好例子</b><br>purpose：把需求转成可验证的 AC，不写代码。<br>
  inputs：state.yaml / requirement.md / 相关源码片段<br>
  outputs：requirement.md、接口表<br>
  forbidden：write_project / commit</div>
  <div class="bad"><b>常见坏例子</b><br>inputs：整个仓库<br>
  outputs：一份报告<br>
  forbidden：（空）<br>
  读：聊天全文 / 公司机密</div>
</div>
<p class="small muted">改完点“预览修改（不写入）”看 diff；确认后“保存并生效”。保存前自动备份，可在历史版本回滚。</p>

<h2>3. 剧本怎么排</h2>
<ul>
  <li>流程就是“阶段顺序”；每个阶段选一个角色，写进入条件和产物。</li>
  <li>颜色代表角色类别：<b>蓝=定义、紫=设计、绿=实现、橙=质量、灰=交付、黑=主 CC</b>。</li>
  <li>点角色卡片进入角色编辑；拖动卡片排序；蛇形模式用 ↑/↓。</li>
  <li>阶段不要太多：先 4-7 个；每个阶段只做一类事，产物要能被下一阶段直接消费。</li>
  <li>预算在下方：复审轮数、每角色问题数、提问轮数。</li>
</ul>

<h2>4. 项目 state 怎么走</h2>
<ul>
  <li>阶段只能按状态机前进；表单只列“允许的下一步”。要跳转/回退，用 YAML 高级模式并说明原因。</li>
  <li>role 是“当前帽子”，不是历史 roles_used；mode/industry 影响默认角色与行业包。</li>
  <li>active_task 写任务号；goals/stack/constraints 一行一个。</li>
  <li>项目卡片上的进度条：绿色=已完成，蓝色=当前。</li>
</ul>

<h2>5. 改完怎么生效</h2>
<ol class="step-list">
  <li>先 <b>预览修改</b>，看 diff 和校验错误；预览不写文件。</li>
  <li>点 <b>保存并生效</b>；写入前自动备份到 <code>vault/.history/</code>。</li>
  <li>主 CC 在<b>下一个阶段或新会话</b>读取新角色/剧本/state；已经启动的子 agent 不会热更新。</li>
  <li>如果主 CC 已经在跑，告诉它“重新读取 state/playbook/role”，或让它进入下一阶段。</li>
</ol>

<h2>6. 常见错误</h2>
<ul>
  <li><b>角色输入太大</b>：给全仓库会让子 agent 上下文爆炸；只给需要的文件。</li>
  <li><b>输出太虚</b>：“一份报告”无法交接；写清文件名/格式/验收点。</li>
  <li><b>禁止项为空</b>：至少写 write_project；配合 write guard 更稳。</li>
  <li><b>阶段太多/角色错配</b>：先少后多；测试/复审单独阶段，不要塞进开发。</li>
  <li><b>跳阶段</b>：状态机不允许；用 YAML 高级模式并记录原因。</li>
</ul>

<h2>7. 安全与回滚</h2>
<ul>
  <li>本地 UI 只绑 127.0.0.1；POST 需要启动 token；GET 只读。</li>
  <li>预览不写；保存/回滚才写；写入前备份。</li>
  <li>历史版本页可回滚；回滚也会先备份当前文件。</li>
  <li>公司代码不在这个 UI 里；公司项目写入只由主 CC 按授权 patch 执行。</li>
</ul>
<p class="actions"><a class="btn btn-primary" href="/roles">去改角色</a>
<a class="btn" href="/playbooks">去排剧本</a><a class="btn" href="/projects">看项目状态</a></p>
</section>
"""
    return _layout("使用指南", body, assets, active="guide")


def _session_page(assets: dict, vault: Path, project: str) -> str:
    from aiflow.tools.dashboard import build_dashboard

    data, err = build_dashboard(project, vault_root=vault)
    if err or data is None:
        return _layout("未找到", f"<p>{_esc(err or '项目不存在')}</p>", assets)
    locked = any(
        lock.get("project") == project
        for lock in session_lock.active_locks(vault)
    )
    edit_state = (
        "当前 stage 运行中：编辑只读或保存为 pending，stage finish 后才能 apply。"
        if locked else "当前没有运行中的 stage：可以编辑角色/剧本/项目状态。"
    )
    role_rows = "".join(
        f"<tr><td>{_esc(r.get('ts'))}</td><td>{_esc(r.get('stage'))}</td>"
        f"<td>{_esc(r.get('role'))}</td><td>{_esc(r.get('event'))}</td>"
        f"<td>{_esc(r.get('status') or '')}</td></tr>"
        for r in (data.get("role_events") or [])[-12:]
    ) or "<tr><td colspan='5'>（暂无角色事件）</td></tr>"
    event_rows = "".join(
        f"<tr><td>{_esc(e.get('ts'))}</td><td>{_esc(e.get('stage') or '')}</td>"
        f"<td>{_esc(e.get('role') or '')}</td><td>{_esc(e.get('event'))}</td>"
        f"<td>{_esc(e.get('status') or '')}</td></tr>"
        for e in (data.get("events") or [])[-12:]
    ) or "<tr><td colspan='5'>（暂无事件）</td></tr>"
    handoffs = data.get("active_handoff") or {}
    files = handoffs.get("files") or []
    file_rows = "".join(
        f"<li>{_esc(name)}: {_esc(status)}</li>"
        for name, status in sorted((handoffs.get("statuses") or {}).items())
    ) or "<li>（无 active task handoff）</li>"
    body = f"""
<div class="page-head"><div><h1>会话：{_esc(project)}</h1>
<p class="sub">当前剧本/阶段/角色与产物；只读。</p></div>
<div class="actions"><a class="btn" href="/projects">项目列表</a></div></div>
<div class="card"><h2>编辑</h2>
<p>{_esc(edit_state)}</p>
<p><a class="btn" href="/projects/{_esc(project)}">项目状态</a>
<a class="btn" href="/roles">角色</a>
<a class="btn" href="/playbooks">剧本</a></p>
<details><summary>内嵌：项目状态</summary>
<iframe src="/projects/{_esc(project)}" title="编辑项目状态" style="width:100%;height:760px;border:0;background:#fff"></iframe>
</details>
<details><summary>内嵌：角色</summary>
<iframe src="/roles" title="编辑角色" style="width:100%;height:760px;border:0;background:#fff"></iframe>
</details>
<details><summary>内嵌：剧本</summary>
<iframe src="/playbooks" title="编辑剧本" style="width:100%;height:760px;border:0;background:#fff"></iframe>
</details></div>
<div class="card">
<p><b>Phase</b> {_esc(data.get('phase') or '-')}　<b>Playbook</b> {_esc(data.get('playbook') or '-')}　<b>Task</b> {_esc(data.get('active_task') or '-')}</p>
<p><b>Stage</b> {_esc(data.get('active_stage') or '-')}　<b>Current role</b> {_esc(data.get('current_role') or '-')}　<b>Next</b> {_esc(data.get('next_stage') or '-')} / {_esc(data.get('next_role') or '-')}</p>
<p><b>Stage elapsed</b> {_esc(data.get('stage_elapsed_seconds') if data.get('stage_elapsed_seconds') is not None else '-')}s　<b>Stage tool calls</b> {_esc(data.get('stage_tool_calls', 0))}　<b>Stage tokens</b> {_esc(data.get('stage_tokens', 0))}　<b>Since</b> {_esc(data.get('stage_started_at') or '-')}</p>
<p><b>Code root</b> {_esc(data.get('code_root') or '-')}　<b>Pending candidates</b> {_esc(data.get('pending_candidates', 0))}</p>
</div>
<div class="card"><h2>Role timeline</h2>
<table><thead><tr><th>time</th><th>stage</th><th>role</th><th>event</th><th>status</th></tr></thead><tbody>{role_rows}</tbody></table></div>
<div class="card"><h2>Recent events</h2>
<table><thead><tr><th>time</th><th>stage</th><th>role</th><th>event</th><th>status</th></tr></thead><tbody>{event_rows}</tbody></table></div>
<div class="card"><h2>Active handoff</h2>
<ul>{file_rows}</ul>
<p class="sub">files: {len(files)}</p></div>
"""
    return _layout(f"会话 {project}", body, assets, refresh_seconds=2)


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
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-src 'self'",
            )
            self.end_headers()
            self.wfile.write(payload)

        def _redirect(self, path: str) -> None:
            self.send_response(303)
            self.send_header("Location", path)
            self.send_header("Content-Length", "0")
            self.end_headers()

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
            if path == "/guide":
                self._send(200, _guide_page(assets))
                return
            if path == "/start":
                self._send(200, _start_page(assets, token))
                return
            if path == "/new/role":
                self._send(200, _new_asset_form(assets, "role", token))
                return
            if path == "/new/playbook":
                self._send(200, _new_asset_form(assets, "playbook", token))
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
            if path.startswith("/playbooks/"):
                parts = path[len("/playbooks/"):].split("/")
                if len(parts) == 1 and parts[0]:
                    playbook = _load_playbook(vault, parts[0])
                    if playbook is None:
                        self._send(404, _layout("未找到", "<p>剧本不存在。</p>", assets))
                        return
                    self._send(200, _playbook_form(assets, parts[0], playbook, token, vault=vault))
                    return
            if path == "/projects":
                self._send(200, _projects_page(assets, vault))
                return
            if path.startswith("/session/"):
                parts = path[len("/session/"):].split("/")
                if len(parts) == 1 and parts[0]:
                    self._send(200, _session_page(assets, vault, parts[0]))
                    return
            if path.startswith("/projects/"):
                parts = path[len("/projects/"):].split("/")
                if len(parts) == 1 and parts[0]:
                    state = _load_state(vault, parts[0])
                    if state is None:
                        self._send(404, _layout("未找到", "<p>项目 state 不存在。</p>", assets))
                        return
                    self._send(200, _state_form(assets, parts[0], state, token))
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
            if apply:
                blocked = _lock_conflict(vault, "role", name, text)
                if blocked is not None:
                    self._send(409, _role_form(assets, name, role, token, result=blocked))
                    return
            result = _edit_from_text("role", name, text, vault_root=vault, yes=apply)
            self._send(200, _role_form(assets, name, role, token, result=result))

        def _handle_playbook_post(self, name: str, apply: bool, form: dict[str, str]):
            assets = self._assets()
            if not self._check_token(form):
                self._forbidden()
                return
            original = _load_playbook(vault, name)
            if original is None:
                self._send(404, _layout("未找到", "<p>剧本不存在。</p>", assets))
                return
            try:
                playbook = _playbook_from_form(form, original)
            except ValueError as exc:
                self._send(200, _playbook_form(assets, name, original, token,
                                                result=make_failure("edit", errors=[{"type": "env", "message": f"字段格式错误：{exc}"}]),
                                                vault=vault))
                return
            text = yaml.safe_dump(playbook, allow_unicode=True, sort_keys=False)
            if apply:
                blocked = _lock_conflict(vault, "playbook", name, text)
                if blocked is not None:
                    self._send(409, _playbook_form(assets, name, playbook, token, result=blocked, vault=vault))
                    return
            result = _edit_from_text("playbook", name, text, vault_root=vault, yes=apply)
            self._send(200, _playbook_form(assets, name, playbook, token, result=result, vault=vault))

        def _handle_state_post(self, name: str, apply: bool, form: dict[str, str]):
            assets = self._assets()
            if not self._check_token(form):
                self._forbidden()
                return
            original = _load_state(vault, name)
            if original is None:
                self._send(404, _layout("未找到", "<p>项目 state 不存在。</p>", assets))
                return
            state = _state_from_form(form, original)
            text = yaml.safe_dump(state, allow_unicode=True, sort_keys=False)
            if apply:
                blocked = _lock_conflict(vault, "state", name, text)
                if blocked is not None:
                    self._send(409, _state_form(assets, name, state, token, result=blocked))
                    return
            result = _edit_from_text("state", name, text, vault_root=vault, yes=apply)
            self._send(200, _state_form(assets, name, state, token, result=result))

        def do_POST(self):  # noqa: N802
            path = urlsplit(self.path).path
            assets = self._assets()
            if path == "/start/apply":
                form = self._form()
                if form is None:
                    self._send(413, _layout("请求过大", "<p class='bad'>请求体无效或过大。</p>", assets))
                    return
                if not self._check_token(form):
                    self._forbidden()
                    return
                result = request_session(
                    str(form.get("project") or "").strip(),
                    intent=str(form.get("intent") or "onboard").strip() or "onboard",
                    playbook=str(form.get("playbook") or "").strip() or None,
                    note=str(form.get("note") or ""),
                    vault_root=vault,
                )
                self._send(200, _start_page(assets, token, result=result))
                return
            if path in ("/new/role/apply", "/new/playbook/apply"):
                form = self._form()
                if form is None:
                    self._send(413, _layout("请求过大", "<p class='bad'>请求体无效或过大。</p>", assets))
                    return
                if not self._check_token(form):
                    self._forbidden()
                    return
                kind = "role" if path == "/new/role/apply" else "playbook"
                name = str(form.get("name") or "").strip()
                result = create_asset(kind, name, vault_root=vault, yes=True)
                if result.ok:
                    self._redirect(f"/roles/{name}" if kind == "role" else f"/playbooks/{name}")
                else:
                    self._send(200, _new_asset_form(assets, kind, token, result=result))
                return
            if path.startswith("/roles/") and path.endswith("/delete"):
                parts = path[len("/roles/"):].split("/")
                if len(parts) == 2 and parts[0]:
                    form = self._form()
                    if form is None or not self._check_token(form):
                        self._forbidden()
                        return
                    result = delete_asset("role", parts[0], vault_root=vault, yes=True)
                    if result.ok:
                        self._redirect("/roles")
                    else:
                        role = _load_role(vault, parts[0]) or {}
                        self._send(200, _role_form(assets, parts[0], role, token, result=result))
                    return
            if path.startswith("/playbooks/") and path.endswith("/delete"):
                parts = path[len("/playbooks/"):].split("/")
                if len(parts) == 2 and parts[0]:
                    form = self._form()
                    if form is None or not self._check_token(form):
                        self._forbidden()
                        return
                    result = delete_asset("playbook", parts[0], vault_root=vault, yes=True)
                    if result.ok:
                        self._redirect("/playbooks")
                    else:
                        playbook = _load_playbook(vault, parts[0]) or {}
                        self._send(200, _playbook_form(assets, parts[0], playbook, token, result=result, vault=vault))
                    return
            if path.startswith("/projects/") and path.endswith(("/preview", "/apply")):
                parts = path[len("/projects/"):].split("/")
                if len(parts) == 2 and parts[0]:
                    form = self._form()
                    if form is None:
                        self._send(413, _layout("请求过大", "<p class='bad'>请求体无效或过大。</p>", assets))
                        return
                    self._handle_state_post(parts[0], apply=parts[1] == "apply", form=form)
                    return
            if path.startswith("/playbooks/") and path.endswith(("/preview", "/apply")):
                parts = path[len("/playbooks/"):].split("/")
                if len(parts) == 2 and parts[0]:
                    form = self._form()
                    if form is None:
                        self._send(413, _layout("请求过大", "<p class='bad'>请求体无效或过大。</p>", assets))
                        return
                    self._handle_playbook_post(parts[0], apply=parts[1] == "apply", form=form)
                    return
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