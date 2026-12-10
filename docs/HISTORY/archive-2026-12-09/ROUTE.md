# 当前开发路线：W0-W6 + Stage B/C

> 📋 层级：L1 路线｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-25
> **本文是当前开发的唯一路线。** 旧的 P0/P1/P2 是"质量债"（修已知缺陷）；`docs/archive/ROADMAP.md` 是长期扩展愿景。新对话不要拿旧 P 编号当主线。
> **上位文件**：`docs/WHAT_IT_IS.md`、`ARCHITECTURE.md`、`docs/PLAYBOOK_NEW_COMPANY.md`。

---

## 0. 当前状态（2026-11-25）

- **文档**：已完成 CC 原生化（`CONVERSATION_RULES.md`、`CLAUDE.md`），本次按新路线重构文档体系。
- **质量债**：P0 12/12、P1 19/19、P2 20/20 全部完成（脱敏/API key/JLink 进程组/serial reader/profile 索引/RAG 增量/死代码清理/deploy artifact/多 .pro/snippets 与 evidence/MCP 工具面/git_merge 工作流/mcu-generic 声明/ai_suggest 空壳/摘要渲染器/scan_hints/install 默认/doctor info/串口救场结构化/install pip 源）。W6-4 case 复用（save/list/show/search）、W-5.4 autonomous 回放基线、S1-S4、G1-G8 完成；Stage C 产品化 C1/C2/C3/C4/C6 已实现，C5 按需；datasheet RAG 真实验收完成（HC32L110/SI24R1 离线）。
- **真实环境已验证**：
  - **D8013 Qt/Linux**：`/opt/App/Temp/V025/FIRMWARE/D8013`，qmake；host Qt 5.14.2 / target TQ3568 Qt 5.15.4；目标板 RK3568 `192.168.31.172`，`main_application.service`，gdbserver 9.2，apport core。
  - **D500 IAR/LPC**：`E:\Temp_MJ\D500\main\V218\PRJ\D500.ewp`，LPC1765，配置 `Flash`/`Debuf_Flash`；IAR 7.3 headless 构建 0 errors（IAR 9.2 缺 `core_cmFunc.h`）。
  - **HC32 Keil**：`E:\aiflow\test\wirelessLed\wirelessLed.uvprojx`，HC32L110C4UA，targets `Gateway`/`Node`；UV4 0 errors；JLink V9.80 `loadfile + VerifyBin` → `Verify successful.`；串口 COM17/9600。
  - **Check_Rk/TestTool（Stage B 首切片）**：`/opt/App/Check_Rk/v1/TestTool/TestTool`，Qt qmake；只加工具侧 profile 即完成 host/target build、SSH deploy、systemd transient unit、GUI 窗口（详见 `docs/PROFILES.md` §3.4）。
  - **upper_pc_sim3（Stage B 第 2 切片）**：HC32 上位机，PyQt5；工具侧副本 `E:\aiflow\test\wirelessLed_sim3\tools\upper_pc_sim3`；只加 profile 即完成 brief/doctor/run --host（详见 `docs/PROFILES.md` §3.5）。
  - **D86（Stage B 第 3 切片）**：IAR / LPC17xx / C；工具侧副本 `E:\aiflow\test\D86\V009`（含上级 `lib/`、`Font/`）；只加 profile 完成 brief/doctor/build（IAR 7.3，0 errors；详见 `docs/PROFILES.md` §3.6）。
- **Stage C 产品化（2026-11-25，C1-C4、C6 已实现）**：目标是把“新公司从零到日常”变成 CC 驱动的流程；设计见 `docs/PRODUCT_MODEL.md`、`docs/PLAYBOOK_NEW_COMPANY.md`、`docs/PORTABLE_DISTRIBUTION.md`、`docs/EVIDENCE_AND_RAG.md`。C1/C2/C3/C4 已实现；C6 datasheet/RAG 真实 PDF 验证完成（HC32L110 69 页 + SI24R1 37 页，离线索引 164 块、检索命中、OCR 边界明确；见 `EVIDENCE_AND_RAG.md` §6.6）；C5 角色/路由按需。伪需求/未定义见 `docs/FUTURE_BACKLOG.md`。
- **代码**：Linux 1232 passed + 1 skipped（2026-11-25；C6 后 + doctor/init 4）；Windows 1211 passed + 18 skipped（2026-11-25 HEAD 7505ecd；C6 复验；doctor/init +4 未复跑）；架构方向正确；真实缺口见 §2。

### 0.1 命令状态（目标 vs 当前）

> `docs/PLAYBOOK_NEW_COMPANY.md`/`WORKFLOWS.md` 里的 `brief/run/flash/debug/serial/collect` 是**目标命令**，W1-W6 实现。新对话不要假设它们已存在；当前可用命令如下。

| 目标命令 | 当前可用 | 实现阶段 |
|---|---|---|
| `aiflow brief` | `aiflow brief <dir> [--profile <p>] [--json]`（verified/inferred/unknown + fallback） | ✅ W4-4 |
| `aiflow doctor --deep` | `aiflow doctor [--target]` | W0/W1 |
| `aiflow build --host/--target` | `aiflow build --profile <p> --host/--target`（v2 双 kit） | ✅ W1-1 |
| `aiflow run` | `aiflow run --profile <p> --host/--target` | ✅ W1-2 |
| `aiflow deploy` | `aiflow deploy --profile <p> --no-rebuild`（scp+mv+restart+is-active+journal） | ✅ W1-3 |
| `aiflow flash` | `aiflow deploy --profile <p>`（deploy.adapter=jlink，VerifyBin） | ✅ W3 HC32 真机；D500 无设备暂缓 |
| `aiflow debug` | `aiflow debug --profile <p> [--pid/--process]`（gdbserver + 交叉 gdb） | ✅ W1-5 |
| `aiflow serial` | `aiflow serial --port/--baudrate/--list`（或读 profile telemetry） | ✅ W3 HC32 COM17/9600 真机 |
| `aiflow collect` | `aiflow collect --profile <p> [--include ...]`（工具侧 bundle + evidence_id） | ✅ W5-1 |
| `aiflow rag` | `aiflow rag index/search`（代码）；`index-datasheet/search-datasheet --path <pdf\|dir>`（PDF，向量+关键词重排，OCR 边界）；`status`（维度/stale/next_action；旧 512→1024 自动迁移） | ✅ C6（真实 HC32L110/SI24R1 离线验收 + 旧索引迁移） |
| `aiflow diff` | `aiflow diff <dev-bundle> <field-bundle> [--json]`（versions/profile/evidence 差异 + next_actions） | ✅ W6-1 |
| `aiflow company` | `aiflow company show --profile <p>` / `aiflow company purge --data-root <p> [--yes]`（per-company root；purge 默认 dry-run） | ✅ W6-3 |
| 打包/卸载脚本 | `scripts/bundle_core.sh/.ps1`、`bundle_wheels.sh/.ps1`、`uninstall.sh/.ps1`、`accept_windows.ps1`、`zip_util.ps1`；`install.sh --offline` / `install.ps1 -Offline`；`aiflow setup --uninstall-mcp` | ✅ C3（Linux/Windows 实测；Windows core+wheels PASS @ e6c8657，RAG PASS @ 407000a） |

---

## 1. 路线原则（不可违背）

1. **真实闭环优先**：先把 D8013 / D500 / HC32 三条真实路径跑通，再抽象通用层。
2. **通用性靠 Profile + Adapter + Capability**：新公司/新项目只加配置/薄适配器，不改核心。
3. **工具优先、证据优先**：见 `docs/PLAYBOOK_NEW_COMPANY.md`；默认 MCP 是 evidence 模式。
4. **无痕**：项目知识在工具侧 `data/`；不写公司仓库；不复制项目；不改全局配置。
5. **不扩通用框架**：不扩 workflow engine、不做多 Agent、不默认通用代码 RAG、不保留 33 个平铺工具。
6. **没有 adapter 也能用**：`brief` + 原语（ssh/serial/run/collect）+ CC 自己分析，是永久退路。

---

## 2. 代码与真实环境的硬缺口（路线要解决的）

| # | 缺口 | 证据 | 对应 |
|---|---|---|---|
| 1 | QMakeAdapter 不读 Qt kit | `build_qmake.py` 只跑 `qmake <pro>`，缺 `-spec`/`DEFINES`/kit 路径 | ✅ W1-1 已修（真实 host/target 构建成功） |
| 2 | Profile 只有一套 build | `profile.py` 无 host/target | ✅ W1-1 已修（v2 host/target + `--host/--target`） |
| 3 | 没有 `run`/service 运行 | `build_x86` 只编译；`ssh_run` 不带 service env | W1 |
| 4 | Linux 调试不是 gdbserver | `debug_gdb.py` 用目标板 `gdb -p` | ✅ W1-5 已修（gdbserver + 交叉 gdb，真机 19 线程/栈/寄存器） |
| 5 | 部署无 service 语义 | `deploy_ssh.py` 无 is-active/settle | ✅ W1-3 已修（settle/is-active/journal；真机验证） |
| 6 | core dump 不匹配 apport | `core_dump.py` 查 `ulimit -c`/`core.*` | ✅ W1-6 已修（`*.crash` + apport + service LimitCORE；gdbserver 回退） |
| 7 | IAR 构建未实现 | `init.py` 的 `iar` 是 TODO；workflow 只允许 Keil | 🟡 W2-1 代码+单测；真机 Windows 验证 pending |
| 8 | MCU 无 JLink flash / 完整栈 | 只有 Keil `UV4 -f` / Commander `regs` | 🟡 W2-2 flash 代码+单测；完整 MCU gdb 首版用 debug_jlink |
| 9 | 33 工具 + 默认内部 DS | `mcp_server.py`；AUDIT 量化 schema 开销 | ✅ W5-1 收敛到 10 工具；W5-2 已断言默认 evidence（autonomous 需显式 `mode`） |
| 10 | 安全/无痕绕过 | `deploy_keil` 无 policy、`debug_jlink` ask 不阻断、`telemetry.service` 未 quote、`measurement.py` CWD `.aiflow` | ✅ W0 已修 |

---

## 3. W0-W6

### W0（1-2 天）：文档 + 清理 + 真实 profile

**目标**：让下一个对话能按本文档直接开工。

**当前状态（2026-11-19）**：W1 D8013 真机闭环完成；W3 HC32 Windows 真机完成（UV4 0 errors、JLink VerifyBin、COM17/9600）；Windows 残留已移工具侧备份；D500 无设备，W2 暂缓；W4 完成；W5-1 完成（MCP 10 工具面 + workflow 多路复用 + collect）；W5-2 完成（evidence 默认 + session ledger；D8013 只读基线 4 calls/14,478B/0 tokens）；W5-3 完成，W5 完成；W6-1 `aiflow diff`、W6-2 OpenOCD/ST-Link/PlatformIO 薄适配器（mock 测试）、W6-3 公司数据隔离（company data_root / purge）完成；W-5.4 autonomous 回放基线已记录（10,113 tokens，到达 review gate）；W1 历史对比仍不可数值化。

- 完成文档重构（OPERATING_MODEL / ROUTE / PROFILES / WORKFLOWS / EVIDENCE_AND_RAG + 入口更新）。
- 建三份真实 profile：D8013、D500 IAR、HC32 Keil（指向原路径，不复制项目）。
- 修 4 个无痕/安全点（见 §2 #10）；删除仓库残留 `profiles/.aiflow`、`profiles/test-upload.txt`。
- 清理 `E:\aiflow\test\wirelessLed\.mcp.json`、`CLAUDE.md`（旧测试残留，需用户批准）。
- 更新 `RESUME.md`/`PROGRESS.md`，旧 P 编号标"质量债"。

**验收**：
- 新对话读 `CLAUDE.md` + 本文 + OPERATING_MODEL，能说出"先 brief/doctor，再 tool-first，W1 先做 D8013"。
- D8013 profile 位于工具侧 `data/workspaces/D8013_4c091c10/profile.yaml`，能通过 `aiflow doctor --profile <该路径> --json`（profile 项 ok、`ready.missing`/`unknown` 明确）。
- 仓库 `git status` 除预期文档/配置外无残留。

### W1（1 周）：D8013 Qt/Linux 闭环

**目标**：用 aiflow 复现 Qt Creator 的构建/部署/运行/调试，不需要打开 GUI。

- `QtKitAdapter`：绝对 qmake、`-spec`、`DEFINES`、build dir、host/target 两套。
- `run`：host（x86，带 Qt Creator 参数）与 target（systemd service）。
- `deploy`：scp/rsync 到 `/userdata/D8013/Firmware`，`systemctl restart main_application`，settle 2s，`is-active`，`journalctl`。
- `debug`：gdbserver + 交叉 gdb（`aarch64-embedsky-linux-gnu-gdb`）+ sysroot，返回 `bt`/`info threads`/`info registers`。
- `core`：apport `/var/crash` + gdbserver 回退。
- `logs`/`dmesg`。

**验收**：
- `build --host` / `--target` 产出的 `D8013.bin` 与 Qt Creator 一致（命令/defines/spec）。
- `run --host` 用 `-i DEFINES+=X86 -i -v101b -GGPIO0_B1 GPIO0_B1` 跑通。
- `deploy` 后服务 active，`journalctl -u main_application` 有本次启动日志。
- `debug` 能 attach PID、抓全线程栈；`core` 能找到 apport crash 或用 gdbserver 抓栈。
- 记录工具调用次数/token，与手动 Qt Creator 对比。

### W2（1 周）：D500 IAR/LPC 闭环

**目标**：IAR 工程 headless 构建 + JLink 烧写 + MCU 调试。

- `IarBuildAdapter`：`IarBuild.exe` 7.3（profile 显式 exe）、`D500.ewp -build Flash`；返回 0 errors/N warnings/artifact。
- `doctor` 检测 IAR 版本 + CMSIS 头；9.2 缺 `core_cmFunc.h` 时提示"用 7.3"。
- `JLinkFlashAdapter`：`loadfile Flash/Exe/D500-firmware_V218.bin` + reset + go；device `LPC1765` 或 `Cortex-M3`。
- `McuGdbAdapter`：JLinkGDBServer + gdb/arm-none-eabi-gdb；返回栈/寄存器/变量/断点。
- 串口 reset/read。

**验收**：
- `build` 0 errors；artifact 路径正确。
- JLink 烧写 `Verify successful.`（Commander `VerifyBin`）或 `Verify OK`（Keil 日志）；复位后串口有启动输出。
- `debug` 能 halt/读 PC/LR/SP/栈；至少能抓一次崩溃现场。
- 不需要改 `.ewp`；不写公司仓库。

### W3（3-5 天）：HC32 Keil/JLink 闭环

**目标**：Keil 工程构建/烧写/串口/寄存器。

- 保留 `build_keil`（UV4 `-b`）；补 JLink 烧写替代 `UV4 -f`。
- 修 `deploy_keil` 旧 flash log / policy / `is-active`。
- `debug_mcu` 支持 JLink Commander `regs`（首版）+ JLinkGDBServer（可选）。
- 串口 reset/read。

**验收**：
- `build --target Gateway` 0 errors；JLink 烧写 `Verify successful.` / `Verify OK`。
- 串口有启动日志；`debug` 能读 PC/LR/SP。
- `deploy` 前有 policy/确认，不再直接烧写。

### W4（3-5 天）：泛化

**当前状态（2026-11-19）**：W4-1 ✅（`validate_profile` 结构契约、`Profile.unknowns/run_side/debug_target`、D500 IAR v2 模板、三项目同 schema 契约测试 `tests/contract/test_profile_v2_schema.py`）；W4-2 ✅（workflow `selection` 外置、`profile_fields_any` 兼容 v1/v2、init 类型→adapter/workflow 映射契约 `tests/contract/test_project_type_mapping.py`）；W4-3 ✅（adapter `actions`/`required_fields`/`detect`/`validate` + capability descriptor，`doctor` 输出 `adapters`；契约测试 `tests/contract/test_adapter_contract.py`）；W4-4 ✅（`aiflow brief` 三栏 + 无 profile/adapter fallback + 只读；契约测试 `tests/contract/test_brief_fallback.py`）。**W4 完成。**

**目标**：把三条真实闭环抽象成"换公司只换 profile"。

- `Profile v2`：host/target build、run、debug、probe、deploy.service、telemetry、capabilities/unknowns。
- Adapter 契约：`detect/validate/build/run/deploy/debug/collect` + capability descriptor。
- `brief` 扩展：模块图、入口、命令、版本、未知项。
- Fallback：没有 adapter 时仍能 brief + 原语 + CC 分析。
- 契约测试：每个 `init` 类型必须映射到 adapter/workflow，或明确"无闭环"。

**验收**：
- D8013/D500/HC32 三份 profile 能用同一 schema 表达。
- 新增一个"假项目"（不同路径/类型）只改 profile 就能 brief/doctor，不改核心。
- `init` 类型与 workflow `requires` 不再互相拒绝。

### W5（3-5 天）：证据模式 + Token

**当前状态（2026-11-19）**：W5-1 ✅（MCP 10 工具 + workflow 多路复用 + collect + 低层 CLI）；W5-2 ✅（MCP `workflow(action="start")` 默认 evidence，workflow 需显式 `mode="autonomous"`；session ledger 记录工具输出字节/重试；内部 LLM 已退役）；W5-3 ✅（P1-11 daemon 连续失败上限 + P1-19 JLink warnings + init 生成文档无 `.aiflow` 指引）。**W5 完成**；D8013 只读取证基线已记录（4 calls/14,478B/0 tokens）；W-5.4 autonomous 回放基线已记录（2026-11-20：10,113 tokens / +1 MCP call / 0 retries，到达 review gate）；W1 历史对比仍不可数值化。

**目标**：默认不重复烧 token，工具面可控。

- ✅ MCP 33 → 10（W5-1）：`brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow`；其余 CLI。
- evidence 模式默认；autonomous 模式仅 CLI/daemon。
- ✅ session ledger（W5-2）：工具输出字节、重试次数；`llm_tokens` 为历史字段；`aiflow ledger --json`。
- 修安全/无痕剩余项。

**验收**：
- `aiflow serve --check` 工具数 ≤10。
- 默认 MCP 工具不调用内部 DS（测试断言）。
- 一个 D8013 闭环的 token/调用次数有记录，并与 W1 基线对比。

### W6（可选）：现场证据包 / 其他公司

**当前状态（2026-11-20）**：W6-1 ✅ `aiflow diff`；W6-2 ✅ OpenOCD/ST-Link/PlatformIO 薄适配器（mock 测试，真机后续）；W6-3 ✅ 公司数据隔离（`Profile.company`、`workspace_dir`、`aiflow company show/purge`）；W6-4 ✅ case 复用（a save / b list-show / c search；模板外置、脱敏、原子写、只读检索、工具侧）。`collect` 最小包已在 W5-1 完成；datasheet RAG / 行业故障集可选。

- ✅ `collect`（W5-1）：journal/dmesg/versions/profile 最小包。
- ✅ dev vs field 环境 diff（W6-1）：`aiflow diff <dev-bundle> <field-bundle>`。
- ✅ OpenOCD/ST-Link/PlatformIO 薄适配器（W6-2）：`deploy_openocd`（program+verify）、`deploy_stlink`（st-flash / ST-LINK_CLI）、`build_platformio` / `deploy_platformio`（pio run / upload）；真机验证留后续。
- case 复用（W6-4）：✅ W6-4a `aiflow case save`（`<workspace>/cases/`、模板 `skills/case_file/template.md`、脱敏、原子写）；✅ W6-4b `case list/show`（倒序、warnings、路径穿越拒绝）；✅ W6-4c `case search`（关键词、命中次数排序、只读）。
- datasheet RAG、行业故障集（W6-4 余项，可选）。
- ✅ 公司数据隔离（W6-3）：per-company data root；`company purge` 只删 `<data-root>/workspaces`，默认 dry-run；加密未做。

### Stage C（产品化，C1-C4/C6 已完成，C5 按需）

**目标**：新公司/新电脑，从零到日常开发，用户只回答选项与物理事实，CC 执行；项目零写入；可离线。

| 组 | 内容 | 状态 |
|---|---|---|
| C1 | onboarding/usage/role **CC skills** + `PLAYBOOK_NEW_COMPANY.md` | ✅ `cc_skills/` onboarding/usage/router + architect/developer/qa；`tests/contract/test_cc_skills_layout.py`（11 条）；安装器 C2 已实现 |
| C2 | MCP 工具按 cwd 自动解析 profile；`aiflow setup --install-cc-skills` | ✅ 父目录/嵌套解析（取最深）；9 个 MCP 工具 profile 可选；`setup --install-cc-skills/--uninstall-cc-skills/--dry-run/--force`；44 条契约测试 |
| C3 | 便携分发：本体包 + Win/Linux 配件包 + RAG 包 + uninstall | ✅ core + wheels（Linux/Windows 实测离线 10 tools；Windows `accept_windows.ps1` PASS @ e6c8657）；RAG 包独立 `-rag/-rag-cpu` 命名、模型复制、`--cpu-torch`；**Linux RAG CPU 1.8G + Windows RAG CPU 1.7G 均已实产并验证**（Windows PASS @ 407000a）；`make_bundle.sh/.ps1` 一键产包；uninstall 默认 dry-run。见 `PORTABLE_DISTRIBUTION.md` |
| C4 | 项目知识库：knowledge/references/sessions + `aiflow knowledge/reference` | ✅ `knowledge add/list/search`（architecture/decision/glossary/session）、`reference add/list/index`（默认只记路径，`--copy` 才复制）、brief 聚合 `read_first`；脱敏/原子写/公司 purge；15 条契约测试 |
| C5 | 角色/路由：architect/developer/manager/qa/product + router + 回退 | 🚧 基础三角色/router 已落（C1）；manager/product 与评估集待 C5 |
| C6 | datasheet/RAG 离线包 + 真实 PDF 验证 + OCR 边界 | ✅ 修复 `embed_query` 缺失；真实 HC32L110+SI24R1 离线索引 164 块/106 页；混合检索（向量+关键词重排）；扫描/混合 PDF 显式 `ocr_required`/`partial`；**旧 512→1024 维度迁移**（`rag status` + 代码索引自动重建）；OCR 不做（ADR-045）；16 条新测试；**Windows 复验 2026-11-25（7505ecd）**：106 页/164 块/1024 维、检索一致 |

**原则**：角色/分析在 CC skill 层；aiflow 只做执行/证据；不引入多 Agent；不扩 workflow DSL。

---

## 4. 冻结/后置（不要现在做）

- 扩 workflow engine / 通用 workflow DSL。
- 多 Agent。
- 通用代码 RAG 默认路径（保留 datasheet RAG 可选）。
- 33 个平铺 MCP 工具。
- 大而全的 adapter zoo（只做 IAR/Keil/CMake/qmake/ssh/JLink/OpenOCD/ST-Link/PlatformIO 的最小集）。
- 复杂 token 预算引擎（先做 evidence 模式 + 10 工具）。
- 任何"改公司仓库/全局配置"的便利功能。

---

## 5. 状态更新规则

- **每个 W 完成时**：更新 `RESUME.md`（当前/下一步/阻塞）、`PROGRESS.md`（W 状态）、`TESTING.md`（验收）。
- **路线变更**：先报告指挥官，批准后改本文；不要擅自扩 W 或跳 W。
- **P 编号**：旧 P0/P1/P2 只作质量债；修 P 编号不改变 W 路线。
- **新项目**：先建 profile/brief，不急着改核心；确需新 adapter 时按 `docs/extending.md`。

---

## 6. 参考

- 操作方式：`docs/PLAYBOOK_NEW_COMPANY.md`
- 架构：`ARCHITECTURE.md`
- 真实 profile：`docs/PROFILES.md`
- 真实闭环：`docs/WORKFLOWS.md`
- 证据/RAG：`docs/EVIDENCE_AND_RAG.md`
- 长期愿景：`docs/archive/ROADMAP.md`

---

_最后更新：2026-11-25｜C1/C2/C3/C4/C6 已落（CC skills + profile 自动解析 + 便携 bundle/uninstall + 项目知识库 + datasheet RAG；Linux 1232 + 1 skipped（+4 doctor/init）；Windows 1211 + 18 skipped，core+wheels+RAG 与 C6 复验 PASS @ 7505ecd）；W0-W6、Stage B、G1-G8 完成。_