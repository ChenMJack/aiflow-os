# 整体状态与指标

> 层级：L2 状态｜状态：✅ 当前有效｜最后更新：2026-11-25
> 用途：只记录**当前真实状态/指标/能力**；历史批次（P0/P1/P2）见 `docs/archive/HISTORY.md`，旧快照见 `docs/archive/PROGRESS_2026-11-24.md`。
> 当前断点/下一步见 `RESUME.md`；路线见 `docs/ROUTE.md`。

---

## 0. 一句话状态

**P0/P1/P2 全清零 ｜ W0-W6 完成 ｜ Stage B 三切片完成（TestTool Qt / upper_pc_sim3 Python / D86 IAR） ｜ Stage C C1/C2/C3/C4/C6 完成（C5 按需，见 ROUTE） ｜ MCP 10 工具 ｜ Linux 1232 passed + 1 skipped（含 doctor/init +4）；Windows 1211 passed + 18 skipped（2026-11-25 HEAD 7505ecd；C4/C6/LLM 后；Windows C6 复验通过；本次 +4 未在 Windows 复跑）。**

---

## 1. 已验证能力（真实环境）

| 场景 | 已验证 | 未验证/边界 |
|---|---|---|
| D8013 Qt/Linux | host/target build、SSH deploy、service restart、gdbserver debug、apport core、logs/dmesg | — |
| HC32 Keil | UV4 build、JLink `VerifyBin`、serial、debug_jlink regs、policy | — |
| D500 IAR/LPC | IAR 7.3 build 0 errors | 无设备：flash/debug/serial |
| D86 IAR/LPC17xx | IAR 7.3 build 0 errors | 无板：flash/debug/serial |
| TestTool Qt/C++ | host/target build、SSH deploy、systemd transient unit、GUI 窗口 | 按钮/串口/PLC/Wi-Fi 未测 |
| upper_pc_sim3 Python/PyQt5 | brief/doctor/run --host、GUI 窗口 | 无 build adapter（G7）；不部署 |
| OpenOCD/ST-Link/PlatformIO | 薄 adapter + mock | 真机 |
| Python/Node/Rust/未知 | brief/doctor/run --host + fallback | 无 build 闭环 |

---

## 2. 当前指标

| 指标 | 当前真实值 | 备注 |
|---|---|---|
| Linux 测试 | **1232 passed + 1 skipped**（全量 ~34s；C6 +16、doctor 2 + init 2） | skipped 为 Windows-only；C3 55 + C4 15 + C6 16 + doctor 2 + init 2；内部 LLM 退役删减 81 条 |
| Windows 测试 | **1211 passed + 18 skipped** | 2026-11-25 HEAD 7505ecd；C4/C6/LLM 后复验；Linux-only 正确 skip；doctor/init +4 未在 Windows 复跑 |
| MCP 工具数 | **10** | brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow |
| CLI 顶层子命令 | 按 `aiflow --help` | case/company/diff/rag/ledger/... |
| 真实 profile | D8013 / TestTool / upper_pc_sim3 / D86 | 工具侧 `data/workspaces/`；D500 模板 |
| P0/P1/P2 未修 | **0 / 0 / 0** | 历史见 archive |
| 无痕契约测试 | T-1.1~T-1.5 | ✅ |
| session ledger | `ledger.jsonl` | D8013 只读 4 calls/14,478B/0 tokens；W-5.4 autonomous 10,113 tokens |

---

## 3. Stage C 状态

| 组 | 内容 | 状态 |
|---|---|---|
| C1 | onboarding/usage/role CC skills + PLAYBOOK | ✅ `cc_skills/` + manifest；11 条契约测试；安装器 C2 已实现 |
| C2 | MCP profile 自动解析 + `setup --install-cc-skills` | ✅ 父目录/嵌套解析（取最深）；9 个 MCP 工具 profile 可选；安装器 44 条契约测试 |
| C3 | 便携 bundle（core/RAG，Win/Linux）+ uninstall | ✅ core/wheels（Linux 实测 `--no-index` → 10 tools；Windows 真机 `accept_windows.ps1` PASS @ e6c8657）；RAG 包独立 `-rag/-rag-cpu` 命名、模型复制、`--cpu-torch`；**Linux RAG CPU 1.8G + Windows RAG CPU 1.7G 均已实产并验证**（10 tools + 1024 维 embed；Windows PASS @ 407000a）；`make_bundle.sh/.ps1` 一键产包（core+wheels+RAG CPU）；uninstall 默认 dry-run；55 条契约测试 + Windows 平台兼容修复（Zip64/PS 5.1） |
| C4 | knowledge/references/sessions 命令 | ✅ `knowledge add/list/search`、`reference add/list/index`、brief `read_first`；默认只记路径/`--copy` 复制；脱敏/原子写/purge；15 条契约测试 |
| C5 | 角色/路由扩展（architect/developer/qa…） | 🚧 基础三角色/router 已落（C1）；manager/product 与评估集待 C5 |
| C6 | datasheet/RAG 离线/真实 PDF/OCR | ✅ 修复 `embed_query` 缺失；HC32L110 69 页 + SI24R1 37 页离线索引（106 页/164 块）；向量+关键词重排检索命中；扫描/混合 PDF 显式 `ocr_required`/`partial`；旧 512→1024 自动迁移（`rag status`）；OCR 不做（ADR-045）；16 条测试；**Windows 复验 2026-11-25（7505ecd）**：106 页/164 块/1024 维、检索一致、code 107/1024、datasheet 164/1024 |

**原则**：C1-C4、C6 已完成；C5 按 `docs/FUTURE_BACKLOG.md` 的触发条件与真实项目证据。

---

## 4. 已知缺口

- D86/D500 实板烧写/串口/调试；W6-2 薄 adapter 真机。
- Windows 离线安装：core+wheels 2026-11-24 PASS @ e6c8657；RAG 2026-11-25 PASS @ 407000a（`torch 2.14.1+cpu`；embed 1024；见 `docs/WINDOWS_ACCEPTANCE.md`）。
- RAG 配件包：Linux CPU 1.8G + Windows RAG CPU 1.7G 均已实产并验证；磁盘约 34G 可用。
- 扫描版 PDF OCR 未做（C6 已明确边界：`not_implemented` + `ocr_required`；ADR-045）；行业故障集未做。
- MCP server 更新需重启（G2 只检测 stale，不热重载）。
- 基础角色 skill（architect/developer/qa）已落；manager/product 待 C5；项目知识库 C4 已落；自动知识沉淀仍默认关闭。

---

## 5. 更新纪律

- 本文件只写**当前真实值**；历史批次写 `docs/archive/HISTORY.md`。
- 测试数/能力矩阵每次批次结束更新；不估算。
- 路线/阶段状态以 `docs/ROUTE.md` 为准；本文件不重复路线细节。