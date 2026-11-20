"""debug_crash 的 4 个节点（从 graphs/debug_crash.py 原样搬入并注册）。
位置：aiflow/nodes/debug_crash_nodes.py —— 阶段 9 起节点统一在 nodes/，由 engine 注册。
依赖：core/llm.py、core/state.py、tools/telemetry.py、core/workflow_engine.py。
被依赖：core/runner.py（经 engine 或 graphs shim）、tests。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from aiflow.core import llm, state
from aiflow.core.workflow_engine import register_node
from aiflow.tools.telemetry import service_logs
from aiflow.tools.serial import serial_read
from aiflow.tools.core_dump import core_dump_info, core_dump_backtrace

# 顺序即分类优先级：更具体的信号在前，core_dumped 作兜底放最后
# （"Illegal instruction (core dumped)" 应先归 illegal_instr 而非 core_dumped）
_CRASH_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("segfault",       re.compile(
        r"segmentation fault|\bsegfault\b|\bSIGSEGV\b|\bSIGBUS\b|段错误"
        r"|\bSEGV\b|status=11\b", re.I)),
    ("illegal_instr",  re.compile(r"illegal instruction|\bSIGILL\b", re.I)),
    ("aborted",        re.compile(r"\baborted\b|\bSIGABRT\b", re.I)),
    ("core_dumped",    re.compile(r"\bcore dumped\b|核心已转储", re.I)),
    ("panic",          re.compile(r"\b(kernel panic|panic)\b", re.I)),
    ("oom",            re.compile(r"\b(out of memory|oom-killer|oom_kill)\b", re.I)),
    ("assertion",      re.compile(r"\bassertion (failed|`.*' failed)", re.I)),
    ("qt_error",       re.compile(r"\b(QObject|QWidget|QGuiApplication)\b.*\b(crash|abort|terminate)\b", re.I)),
    ("fatal",          re.compile(r"\bFATAL\b|\bfatal error\b", re.I)),
    ("app_error",      re.compile(r"\bERROR\b|\bcritical\b", re.I)),
    ("timeout",        re.compile(r"\btimeout\b|\btimed out\b", re.I)),
    ("signal",         re.compile(r"\bSIG(TERM|KILL|ABRT|QUIT|ILL)\b")),
]


_CN_SEG_RE = re.compile(r"[\u4e00-\u9fff]+")
_ASCII_WORD_RE = re.compile(r"[A-Za-z_]\w{1,}")
# 软信号阈值：中文 bigram / ASCII 症状词合计命中 >= 此值才判"症状可能还在"
_VERIFY_SOFT_HIT_THRESHOLD = 2


def _symptom_tokens(symptom: str) -> tuple[list[str], list[str]]:
    """拆症状为 (ascii 词, 中文 2-gram)。中文用 bigram，无依赖、无词典。"""
    words: list[str] = []
    for w in _ASCII_WORD_RE.findall(symptom):
        if w not in words:
            words.append(w)
    bigrams: list[str] = []
    for seg in _CN_SEG_RE.findall(symptom):
        for i in range(len(seg) - 1):
            bg = seg[i:i + 2]
            if bg not in bigrams:
                bigrams.append(bg)
    return words, bigrams


def _resolve_service(state_dict: dict[str, Any]) -> str:
    """解析要拉的 service 名：params.service > profile.telemetry 首个 service_logs > "ssh"。"""
    params = state_dict.get("params", {}) or {}
    explicit = (params.get("service") or "").strip()
    if explicit:
        return explicit
    profile_path = params.get("profile")
    if profile_path:
        try:
            from aiflow.core.profile import load_profile
            prof = load_profile(profile_path)
            for t in (prof.raw.get("telemetry") or []):
                if isinstance(t, dict) and t.get("type") == "service_logs" and t.get("service"):
                    return str(t["service"])
        except Exception:
            pass
    return "ssh"


def _artifact_dir(db_path: str, task_id: str) -> Path:
    p = Path(db_path).parent / "artifacts" / task_id
    p.mkdir(parents=True, exist_ok=True)
    return p


def _collect_one_evidence(
    req,
    profile_path: str | None,
    state_dict: dict[str, Any],
) -> tuple[dict[str, Any], str]:
    """采集单条证据，返回 (entry, text_fragment)。失败不抛异常（R29）。"""
    entry: dict[str, Any] = {
        "source": req.source, "reason": req.reason,
        "ok": False, "raw": None, "error": None, "skipped": False,
    }
    text_fragment = ""
    try:
        if req.source == "jlink":
            from aiflow.tools.debug_jlink import run_jlink_script, get_default_script
            import tempfile, os
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".jlink", mode="w", encoding="utf-8") as tmp:
                    tmp.write(get_default_script(profile_path))
                    tmp_path = tmp.name
                r = run_jlink_script(profile_path, tmp_path, timeout=req.timeout)
                if r.ok and r.data.get("output"):
                    entry["ok"] = True
                    entry["raw"] = r.data["output"][:8000]
                    text_fragment = f"\n\n=== [{req.source}] {req.reason} ===\n{r.data['output']}\n"
                else:
                    entry["error"] = (r.errors[0].get("message") if r.errors else "jlink returned no output")
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass

        elif req.source == "gdb":
            from aiflow.tools.debug_gdb import gdb_attach
            service = _resolve_service(state_dict)
            if service and service != "ssh":
                r = gdb_attach(profile_path, service, timeout=req.timeout)
                if r.ok and r.data.get("backtrace"):
                    entry["ok"] = True
                    entry["raw"] = r.data["backtrace"][:8000]
                    text_fragment = f"\n\n=== [{req.source}] {req.reason} ===\n{r.data['backtrace']}\n"
                else:
                    entry["error"] = (r.errors[0].get("message") if r.errors else "gdb returned no backtrace")
            else:
                entry["error"] = "service unresolved (ssh); gdb skipped"

        elif req.source == "serial_tail":
            from aiflow.tools.serial import serial_read
            sp = (state_dict.get("params") or {}).get("serial_port")
            baud = (state_dict.get("params") or {}).get("baudrate", 115200)
            if sp:
                r = serial_read(sp, baudrate=baud, timeout_sec=req.timeout)
                if r.ok and (r.data.get("text") or "").strip():
                    entry["ok"] = True
                    entry["raw"] = r.data["text"][:8000]
                    text_fragment = f"\n\n=== [{req.source}] {req.reason} ===\n{r.data['text']}\n"
                else:
                    entry["error"] = "serial read returned empty"
            else:
                entry["skipped"] = True
                entry["error"] = "no serial_port configured"

        elif req.source == "core_dump":
            from aiflow.tools.core_dump import core_dump_info, core_dump_backtrace
            info = core_dump_info(profile_path)
            if info.ok and info.data.get("candidates"):
                core_path = info.data["candidates"][0]["path"]
                bt = core_dump_backtrace(profile_path, core_path)
                if bt.ok:
                    entry["ok"] = True
                    entry["raw"] = (bt.data.get("backtrace") or "")[:8000]
                    text_fragment = f"\n\n=== [{req.source}] {req.reason} ===\n{bt.data.get('backtrace', '')}\n"
                else:
                    entry["error"] = "core_dump_backtrace failed"
            else:
                entry["error"] = "no core dump found"

        elif req.source == "journalctl":
            from aiflow.tools.telemetry import service_logs, dmesg
            service = _resolve_service(state_dict)
            r = service_logs(profile_path, service, lines=200)
            if r.ok and r.data.get("logs"):
                entry["ok"] = True
                entry["raw"] = r.data["logs"][:8000]
                text_fragment = f"\n\n=== [{req.source}] {req.reason} ===\n{r.data['logs']}\n"
            else:
                rd = dmesg(profile_path, lines=100)
                if rd.ok and rd.data.get("logs"):
                    entry["source"] = "dmesg"
                    entry["ok"] = True
                    entry["raw"] = rd.data["logs"][:8000]
                    text_fragment = f"\n\n=== [dmesg] {req.reason} ===\n{rd.data['logs']}\n"
                else:
                    entry["error"] = "journalctl and dmesg both failed"

        elif req.source == "vision":
            entry["skipped"] = True
            entry["error"] = "vision evidence handled by collect_physical node"

        else:
            entry["error"] = f"unknown evidence source: {req.source}"
    except Exception as e:
        entry["error"] = f"collect failed: {type(e).__name__}: {e}"
    return entry, text_fragment


@register_node("collect_evidence")
def node_collect_evidence(state_dict: dict[str, Any]) -> dict[str, Any]:
    db_path = state_dict["db_path"]
    task_id = state_dict["task_id"]
    params = state_dict["params"]

    local_log = params.get("local_log_path")
    serial_port = params.get("serial_port")

    # 如果没给本地文件，看看有没有串口配置
    if not local_log and not serial_port:
        profile_path = params.get("profile")
        if profile_path:
            from aiflow.core.profile import load_profile
            try:
                prof = load_profile(profile_path)
                for t in (prof.raw or {}).get("telemetry", []):
                    if t.get("type") == "serial" and t.get("port"):
                        serial_port = t["port"]
                        params["baudrate"] = t.get("baudrate", 115200)
                        break
            except Exception:
                pass # profile 读不到就跳过，走 SSH 兜底

    serial_fallback: dict[str, Any] | None = None

    if serial_port:
        baud = params.get("baudrate", 115200)
        r = serial_read(serial_port, baudrate=baud, timeout_sec=5.0)
        
        if not r.ok or not (r.data.get("text") or "").strip():
            from aiflow.tools.serial import sniff_serial_ports
            sniff_r = sniff_serial_ports(baudrate=baud, timeout_sec=1.0)
            if sniff_r.ok and sniff_r.data.get("active_port"):
                auto_port = sniff_r.data["active_port"]
                auto_text = sniff_r.data.get("text", "")
                if auto_text.strip():
                    logs_text = auto_text
                    service_name = f"serial:{auto_port} (auto-detected)"
                    serial_fallback = {
                        "configured_port": serial_port,
                        "active_port": auto_port,
                        "reason": "configured port returned no data",
                    }
                else:
                    logs_text = f"FAILED serial read from {serial_port} and auto-sniff found no data"
                    service_name = f"serial:{serial_port}"
            else:
                logs_text = f"FAILED serial read: {r.raw_tail}"
                service_name = f"serial:{serial_port}"
        else:
            logs_text = r.data["text"]
            service_name = f"serial:{serial_port}"
    elif local_log:
        p = Path(local_log)
        if not p.exists():
            raise FileNotFoundError(f"local log not found: {local_log}")
        logs_text = p.read_text(encoding="utf-8", errors="replace")
        service_name = f"local:{p.name}"
    else:
        profile_path = params.get("profile")
        if not profile_path:
            raise ValueError("params.profile or params.local_log_path is required")
        service_name = _resolve_service(state_dict)
        r = service_logs(profile_path, service_name, lines=100)
        logs_text = r.data.get("logs", "") if r.ok else f"FAILED: {r.raw_tail}"

    # 可选：采集 core dump（仅 SSH 场景，且 params.collect_core_dump=True 时）
    core_dump_meta: dict[str, Any] = {"requested": bool(params.get("collect_core_dump")), "ok": False}
    if core_dump_meta["requested"] and not local_log and not serial_port:
        profile_path = params.get("profile")
        if profile_path:
            info = core_dump_info(profile_path)
            if info.ok:
                core_dump_meta["info"] = info.data
                candidates = info.data.get("candidates", [])
                if candidates:
                    core_path = candidates[0]["path"]
                    bt = core_dump_backtrace(profile_path, core_path)
                    if bt.ok:
                        core_dump_meta["ok"] = True
                        core_dump_meta["backtrace_method"] = bt.data.get("method")
                        core_dump_meta["backtrace"] = bt.data.get("backtrace", "")[:8000]
                        logs_text += "\n\n===== CORE DUMP BACKTRACE =====\n" + core_dump_meta["backtrace"]
                    else:
                        core_dump_meta["error"] = "backtrace failed"
                else:
                    core_dump_meta["error"] = "no core file found"
            else:
                core_dump_meta["error"] = "info query failed"

    art_dir = _artifact_dir(db_path, task_id)
    log_path = art_dir / "service_logs.txt"
    log_path.write_text(logs_text, encoding="utf-8")

    state.write_artifact(
        db_path, task_id, node="collect_evidence", type="runtime_log",
        path=str(log_path), size_bytes=len(logs_text.encode("utf-8")),
    )

    return {
        "collect": {
            "service": service_name,
            "log_path": str(log_path),
            "line_count": len(logs_text.splitlines()),
            "tool_ok": True,
            "core_dump": core_dump_meta,
            "serial_fallback": serial_fallback,
        }
    }


@register_node("analyze_crash")
def node_analyze_crash(state_dict: dict[str, Any]) -> dict[str, Any]:
    db_path = state_dict["db_path"]
    task_id = state_dict["task_id"]
    collect = state_dict.get("collect", {})
    log_path = collect.get("log_path")

    if not log_path or not Path(log_path).exists():
        return {"analyze": {"ok": False, "reason": "no log artifact",
                            "hypothesis": "无法分析：缺少日志"}}

    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    
    # === 证据矩阵调度：按症状选证据源，结构化回流（阶段 15 第二批） ===
    profile_path = state_dict["params"].get("profile")
    ptype = ""
    if profile_path:
        try:
            from aiflow.core.profile import load_profile
            prof = load_profile(profile_path)
            ptype = prof.raw.get("project", {}).get("type", "")
        except Exception as e:
            state_dict.setdefault("warnings", []).append(f"profile load failed: {e}")

    symptom = state_dict["params"].get("symptom", "")
    
    # 阶段 16：优先使用 LLM 解析语义标签，实现零硬编码
    semantic_tags = []
    if symptom.strip():
        try:
            from aiflow.core.llm import classify_symptom
            tag_result = classify_symptom(ptype, symptom)
            if tag_result.get("ok"):
                semantic_tags = tag_result.get("tags", [])
                if semantic_tags:
                    state_dict.setdefault("warnings", []).append(f"LLM语义解析命中: {semantic_tags}")
        except Exception as e:
            state_dict.setdefault("warnings", []).append(f"LLM语义解析失败，回退至关键词规则: {e}")

    from aiflow.core.evidence import select_evidence
    if state_dict["params"].get("local_log_path"):
        # 离线回放：只分析给定日志，不再 attach gdb / 拉 journalctl（S4）
        requests = []
        state_dict.setdefault("warnings", []).append(
            "local_log_path replay: live evidence sources skipped"
        )
    else:
        requests = select_evidence(
            ptype, symptom, text, state_dict["params"] or {}, semantic_tags
        )

    evidence_package: dict[str, Any] = {"ptype": ptype, "sources": []}
    for req in requests:
        entry, fragment = _collect_one_evidence(req, profile_path, state_dict)
        evidence_package["sources"].append(entry)
        # 注意：这里不再把 fragment 拼进 text，防止干扰日志正则
        if entry.get("error") and not entry.get("skipped"):
            state_dict.setdefault("warnings", []).append(f"evidence {req.source}: {entry['error']}")

    has_valid_evidence = any(s.get("ok") for s in evidence_package["sources"])

    if not text.strip():
        if not has_valid_evidence:
            return {"analyze": {
                "ok": False,
                "reason": "empty log and all evidence sources failed",
                "rule_hits": 0,
                "llm_ok": False,
                "evidence_package": evidence_package,
                "warnings": state_dict.get("warnings", []),
                "hypothesis": "【拦截】日志为空，且所有自动证据采集均失败。请检查串口连接、调试器连接、设备电源。",
            }}
        else:
            # 日志为空，但抓到了调试器现场！
            text = "【注意：常规日志为空，但调试器已成功抓取现场寄存器/堆栈。请依据补全的上下文进行分析。】"

    lines = text.splitlines()

    hits: list[dict[str, Any]] = []
    seen_types: set[str] = set()
    for idx, line in enumerate(lines):
        for name, rx in _CRASH_PATTERNS:
            if rx.search(line):
                hits.append({"line_no": idx + 1, "type": name, "text": line.strip()[:200]})
                seen_types.add(name)
                break

    suspect_lines: list[dict[str, Any]] = []
    for h in hits[:10]:
        lo = max(0, h["line_no"] - 3)
        hi = min(len(lines), h["line_no"] + 2)
        for i in range(lo, hi):
            suspect_lines.append({
                "line_no": i + 1,
                "is_hit": i + 1 == h["line_no"],
                "text": lines[i].rstrip()[:240],
            })

    rule_hypothesis = "未发现明显崩溃关键字" if not hits else f"规则命中 {len(hits)} 处，类型: {sorted(seen_types)}"

    symptom = state_dict["params"].get("symptom", "")
    
    # 提取硬件背景，防止 LLM 瞎猜（如把射频配网猜成 Wi-Fi/BLE）
    profile_path = state_dict["params"].get("profile")
    hw_context = ""
    if profile_path:
        try:
            from aiflow.core.profile import load_profile
            prof = load_profile(profile_path)
            ptype = prof.raw.get("project", {}).get("type", "")
            chip = prof.raw.get("project", {}).get("chip", "")
            board = prof.raw.get("project", {}).get("board", "")
            if ptype or chip:
                hw_context = f"[硬件背景：{ptype} | 芯片: {chip} | 板子: {board}] "
        except Exception:
            pass

    # 提取 JLink 等物理现场证据，供大模型参考
    evidence_context = ""
    if evidence_package and "sources" in evidence_package:
        for src in evidence_package["sources"]:
            if src.get("ok") and src.get("raw"):
                evidence_context += f"\n\n=== [{src['source']}] 物理现场寄存器/堆栈 ===\n{src['raw']}"
    
    combined_symptom = f"{hw_context}{symptom}"
    # P2-10（AN）：证据作为独立参数传入，不拼进 symptom，保持症状/证据边界。
    llm_result = llm.analyze_crash_logs(
        text, symptom=combined_symptom, evidence=evidence_context
    )
    tokens_used = llm_result.get("tokens_used", 0)

    analysis = {
        "ok": True,
        "rule_hits": len(hits),
        "pattern_types": sorted(seen_types),
        "hits": hits[:20],
        "suspect_lines": suspect_lines,
        "rule_hypothesis": rule_hypothesis,
        "llm_ok": llm_result.get("ok", False),
        "llm_hypothesis": llm_result.get("hypothesis", ""),
        "llm_causes": llm_result.get("suspected_causes", []),
        "llm_next_steps": llm_result.get("next_steps", []),
        "llm_error": llm_result.get("error"),
        "tokens_used": tokens_used,
        "evidence_package": evidence_package,
        "warnings": state_dict.get("warnings", []),
    }

    if analysis["llm_ok"] and analysis["llm_hypothesis"]:
        analysis["hypothesis"] = analysis["llm_hypothesis"]
    else:
        analysis["hypothesis"] = rule_hypothesis

    art_dir = _artifact_dir(db_path, task_id)
    analysis_path = art_dir / "analysis.json"
    analysis_path.write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
    state.write_artifact(
        db_path, task_id, node="analyze_crash", type="analysis",
        path=str(analysis_path), size_bytes=analysis_path.stat().st_size,
    )

    if tokens_used > 0:
        state.update_task(db_path, task_id, token_used_delta=tokens_used)

    return {"analyze": analysis}


@register_node("review_gate")
def node_review_gate(state_dict: dict[str, Any]) -> dict[str, Any]:
    if state_dict.get("gates", {}).get("g-review"):
        return {}

    collect = state_dict.get("collect", {})
    analyze = state_dict.get("analyze", {})
    llm_ok = analyze.get("llm_ok", False)

    text = (
        f"已采集 {collect.get('line_count', 0)} 行日志；"
        f"规则命中 {analyze.get('rule_hits', 0)} 处；"
        f"LLM {'已分析' if llm_ok else '未参与'}。\n"
        f"假设：{analyze.get('hypothesis', 'N/A')}\n继续吗？"
    )

    return {
        "_gate": {
            "gate_id": "g-review",
            "gate_type": "review_diff",
            "question": {
                "text": text,
                "artifact_ref": collect.get("log_path"),
                "context_summary": f"service={collect.get('service')}, tokens={analyze.get('tokens_used', 0)}",
            },
            "options": [
                {"value": "accept", "label": "继续"},
                {"value": "reject", "label": "终止"},
            ],
        }
    }


@register_node("verify")
def node_verify(state_dict: dict[str, Any]) -> dict[str, Any]:
    """验证：拉新日志，检查 crash pattern 与症状片段是否消失。

    无 profile → 兼容旧行为（不拉日志、ok=True、标注 skipped）。
    有 profile → 硬信号（crash pattern）+ 软信号（中文 bigram / ASCII 症状词）判定；
                 判定不通过 → 先自动回 propose_fix（最多 verify_max_retries 次，默认 2）；
                 用尽后挂 g-verify-failed gate 等人决定；日志拉取失败直接挂 gate。
    不调 DS（确定性优先）；中文只做 2-gram 软信号，语义判断留阶段 11。
    """
    analyze = state_dict.get("analyze", {})
    params = state_dict.get("params", {}) or {}
    task_id = state_dict.get("task_id", "")
    profile_path = params.get("profile")

    if not profile_path:
        return {"verify": {
            "ok": True,
            "skipped": True,
            "reason": "no profile, verify skipped",
            "summary": f"任务 {task_id} 完成。{analyze.get('hypothesis', '')}",
        }}

    gates = state_dict.get("gates", {}) or {}
    accepted = gates.get("g-verify-failed", {}).get("value") == "accept"

    # ========== 优先判断是否走串口验证（MCU 场景） ==========
    serial_port = params.get("serial_port")
    baud = params.get("baudrate", 115200)
    if not serial_port and profile_path:
        try:
            from aiflow.core.profile import load_profile
            prof = load_profile(profile_path)
            for t in (prof.raw or {}).get("telemetry", []):
                if t.get("type") == "serial" and t.get("port"):
                    serial_port = t["port"]
                    baud = t.get("baudrate", baud)
                    break
        except Exception:
            pass

    text = ""
    serial_fallback: dict[str, Any] | None = None

    if serial_port:
        # 走串口读取分支
        from aiflow.tools.serial import serial_read
        service = f"serial:{serial_port}"
        r = serial_read(serial_port, baudrate=baud, timeout_sec=5.0)
        
        if not r.ok:
            if accepted:
                return {"verify": {"ok": False, "accepted_by_human": True,
                                   "reason": f"serial read failed: {r.raw_tail[:300]}",
                                   "summary": "串口读取失败，人工已放行"}}
            return {"_gate": {
                "gate_id": "g-verify-failed",
                "gate_type": "review_diff",
                "question": {
                    "text": f"验证阶段串口读取失败（{service}）：{r.raw_tail[:200]}\n"
                            "无法确认症状是否消失。继续（accept）还是终止（reject）？",
                    "context_summary": "serial_fetch_failed",
                },
                "options": [
                    {"value": "accept", "label": "继续到总结"},
                    {"value": "reject", "label": "终止任务"},
                ],
            }}
            
        text = r.data.get("text", "") or ""
        
        # 自动救场：如果配置的串口没数据，尝试盲扫其他串口
        if not text.strip():
            from aiflow.tools.serial import sniff_serial_ports
            sniff_r = sniff_serial_ports(baudrate=baud, timeout_sec=1.0)
            if sniff_r.ok and sniff_r.data.get("active_port"):
                auto_port = sniff_r.data["active_port"]
                auto_text = sniff_r.data.get("text", "")
                if auto_text.strip():
                    text = auto_text
                    service = f"serial:{auto_port} (auto-detected)"
                    serial_fallback = {
                        "configured_port": serial_port,
                        "active_port": auto_port,
                        "reason": "configured port returned no data",
                    }

        if not text.strip():
            # 串口读到空数据，阻断假成功
            if accepted:
                return {"verify": {"ok": False, "accepted_by_human": True,
                                   "reason": "serial log empty",
                                   "summary": "串口无输出，人工已放行"}}
            return {"_gate": {
                "gate_id": "g-verify-failed",
                "gate_type": "review_diff",
                "question": {
                    "text": f"验证阶段串口（{service}）无数据。\n无法确认症状是否消失。继续（accept）还是终止（reject）？",
                    "context_summary": "serial_log_empty",
                },
                "options": [
                    {"value": "accept", "label": "继续到总结"},
                    {"value": "reject", "label": "终止任务"},
                ],
            }}

    else:
        # 走原有的 SSH 分支
        service = _resolve_service(state_dict)
        deploy_info = state_dict.get("deploy", {}) or {}
        since = deploy_info.get("completed_at") if deploy_info.get("ok") else None
        r = service_logs(profile_path, service, lines=100, since=since)
        if not r.ok:
            if accepted:
                return {"verify": {"ok": False, "accepted_by_human": True,
                                   "reason": f"log fetch failed: {r.raw_tail[:300]}",
                                   "summary": "日志拉取失败，人工已放行"}}
            return {"_gate": {
                "gate_id": "g-verify-failed",
                "gate_type": "review_diff",
                "question": {
                    "text": f"验证阶段拉取日志失败（service={service}）：{r.raw_tail[:200]}\n"
                            "无法确认症状是否消失。继续（accept）还是终止（reject）？\n"
                            "（当前无自动重试循环，reject 即终止任务）",
                    "context_summary": "log_fetch_failed",
                },
                "options": [
                    {"value": "accept", "label": "继续到总结"},
                    {"value": "reject", "label": "终止任务"},
                ],
            }}

        text = r.data.get("logs", "") or ""
    lines = text.splitlines()
    crash_hits: list[dict[str, Any]] = []
    for idx, line in enumerate(lines):
        for name, rx in _CRASH_PATTERNS:
            if rx.search(line):
                crash_hits.append({"line_no": idx + 1, "type": name, "text": line.strip()[:200]})
                break

    symptom = params.get("symptom", "")
    ascii_words, cn_bigrams = _symptom_tokens(symptom)
    low = text.lower()
    ascii_hit = [w for w in ascii_words if w.lower() in low]
    cn_hit = [b for b in cn_bigrams if b in text]
    soft_hits = len(ascii_hit) + len(cn_hit)

    ok = (not crash_hits) and soft_hits < _VERIFY_SOFT_HIT_THRESHOLD

    db_path = state_dict.get("db_path")
    result = {
        "ok": ok,
        "service": service,
        "line_count": len(lines),
        "crash_hits": len(crash_hits),
        "crash_samples": crash_hits[:5],
        "symptom": symptom,
        "symptom_ascii_hit": ascii_hit,
        "symptom_cn_hit": cn_hit,
        "soft_hits": soft_hits,
        "serial_fallback": serial_fallback,
    }

    if db_path:
        art_dir = _artifact_dir(db_path, task_id)
        log_path = art_dir / "verify_logs.txt"
        log_path.write_text(text, encoding="utf-8")
        state.write_artifact(
            db_path, task_id, node="verify", type="runtime_log",
            path=str(log_path), size_bytes=len(text.encode("utf-8")),
        )
        result["log_path"] = str(log_path)

    if ok:
        result["summary"] = "新日志无 crash 命中，症状片段未出现，验证通过"
        return {"verify": result}

    if accepted:
        result["accepted_by_human"] = True
        result["summary"] = "验证未通过，人工已放行"
        return {"verify": result}

    detail = []
    if crash_hits:
        detail.append(f"crash 命中 {len(crash_hits)} 处（{sorted({h['type'] for h in crash_hits})}）")
    if cn_hit:
        detail.append(f"症状片段仍在：{cn_hit}")
    if ascii_hit:
        detail.append(f"症状词仍在：{ascii_hit}")

    # 自动重试：回 propose_fix 重新生成 patch（最多 verify_max_retries 次）
    # P0-7：verify 用独立计数键 "propose_fix:verify"，不共享 build/apply 的预算
    retry_counts = state_dict.get("retry_counts", {}) or {}
    already = int(retry_counts.get("propose_fix:verify", 0))
    max_retries = int(params.get("verify_max_retries", 2))

    if already < max_retries:
        result["auto_retry"] = f"attempt {already + 1}/{max_retries}"
        result["retry_reason"] = "；".join(detail)
        return {
            "_retry_from": "propose_fix",
            "_retry_kind": "verify",  # P0-7：与上面读取的 "propose_fix:verify" 一致
            "max_retries": max_retries,
            "verify": result,
        }

    # 重试用尽，人工兜底
    return {"_gate": {
        "gate_id": "g-verify-failed",
        "gate_type": "review_diff",
        "question": {
            "text": f"验证未通过（自动重试已用尽 {max_retries} 次）：" + "；".join(detail) + "\n"
                    "继续（accept 放行到总结）还是终止（reject）？",
            "context_summary": f"crash_hits={len(crash_hits)}, soft_hits={soft_hits}, retries={already}",
        },
        "options": [
            {"value": "accept", "label": "继续到总结"},
            {"value": "reject", "label": "终止任务"},
        ],
    }}
