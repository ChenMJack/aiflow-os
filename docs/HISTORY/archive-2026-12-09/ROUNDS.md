# RESUME 历史轮次快照（归档）

> **ARCHIVED 2026-11-24**：这是 2026-11-24 之前 RESUME 的完整快照（P2/W6/S/G/Stage B 轮次）。当前断点见 `RESUME.md`；不要从本文接手。
>
> 层级：L2 历史｜状态：🗄️ 归档｜最后更新：2026-11-24
> 用途：让下一个对话 5 分钟内知道"现在做到哪、下一步、有什么阻塞"。
> **历史归档**：旧轮次、P0/P1 记录、旧分组表 → `docs/archive/HISTORY.md`。接手时不要读历史。

---

## 最后更新
2026-11-21

## 当前任务
**Stage C 设计基线（2026-11-21）：新增 5 份产品化文档——`PRODUCT_MODEL.md`（四层模型/生命周期/差距）、`PLAYBOOK_NEW_COMPANY.md`（第一/第二个对话、懒初始化、离开）、`PORTABLE_DISTRIBUTION.md`（本体+Win/Linux 配件+RAG 包、uninstall）、`PROJECT_KNOWLEDGE.md`（knowledge/references/sessions）、`CC_SKILLS_AND_ROLES.md`（角色/路由，不是多 Agent）。** G8/Stage B 三切片已完成；Windows **1167 + 3 skipped**，Linux **1169 + 1 skipped**。下一步 C1（onboarding/usage/role skills）与 C2（MCP profile 自动解析）。

## 接手草稿（2026-11-20，待指挥官确认）

- **身份**：A（在本仓库开发 aiflow）。
- **基线**：`git status --porcelain` 为空（接手时）；`pytest -q` → Linux **1169 passed + 1 skipped**；Windows **1167 passed + 3 skipped**（2026-11-21，G8 后）。
- **断点**：P0/P1/P2 全清零；W0-W6、Stage B 三切片、W-5.4、S1-S4、G1-G8 完成；Stage C 设计基线已落，C1-C6 待实现；W2 D500 无设备。
- **上一组（已完成）**：P2 组 B（adapter/构建一致性）**P2-4 ✅ → P2-18 ✅ → P2-10 ✅**。
- **上一组（已完成）**：P2 组 D（一致性收尾）**P2-5 ✅ → P2-14 ✅ → P2-15 ✅ → P2-13 ✅**。
- **上一组（已完成）**：P2 组 E（知识外置）**P2-2 ✅ → P2-3 ✅**。
- **本轮组（2026-11-20 续，指挥官已确认）**：P2 最终组 **P2-7 ✅ → P2-8 ✅ → P2-11 ✅ → P2-16 ✅（组完成）**。
- **本轮组（2026-11-20，指挥官已确认）**：W6-4 case 复用最小闭环 **W6-4a ✅（case 模型 + save）→ W6-4b ✅（list/show）→ W6-4c ✅（search）**。纯 Linux、工具侧、只读检索；模板外置 `skills/case_file/template.md`。
- **当前组（2026-11-20，指挥官已确认，组完成）**：小缺陷收尾 **S1 ✅（verify 串口救场结构化）→ S2 ✅（install.ps1 对齐）→ S3 ✅（sniff 精确超时）**。
- **W-5.4（2026-11-20，已完成）**：首次回放 failed（7,488 tokens）；S4 ✅（local_log_path 跳过 select_evidence）；重跑到达 review gate（10,113 tokens / +1 MCP call / 0 retries / 998-char patch）。
- **G1（2026-11-20，已完成）**：gdb/gdbserver PID 解析正确性（systemd MainPID → safe pgrep）；修复 W-5.4 发现的“gdb 抓到 bash PID”。
- **G2（2026-11-20，已完成）**：MCP server 代码指纹 + stale 检测；工具返回 stale warning/next_action，`serve --check` 显示运行中 server 状态；不自动热重载。
- **Stage B 首切片（2026-11-20，已完成）**：`Check_Rk/TestTool` 只加工具侧 profile 完成 host/target build + deploy + GUI；踩坑沉淀为第一条真实 case。
- **G3（2026-11-20，已完成）**：Windows 进程探活统一到 `core.process.pid_alive`；修复 `mcp_server` 重复使用 `os.kill(pid,0)` 导致的 Windows 莫名 KeyboardInterrupt/进程被杀。
- **G4（2026-11-20，已完成）**：Windows 测试可移植性；POSIX-only 测试 skipif，路径断言用 `tmp_path`/`Path`，平台相关断言分支；6 条失败清零。
- **G5-G8（2026-11-20/21，已完成）**：G5 install 测试 GBK 解码；G6 `core/proc.py` 统一子进程解码；G7 空 `build.adapter` 不再默认 cmake；G8 无 `deploy` 段不再默认 ssh。
- **Stage B 2/3（2026-11-21，已完成）**：upper_pc_sim3（Python/PyQt5，仅 profile，run --host）；D86（IAR/LPC17xx，仅 profile，build 0 errors）。
- **Stage C（2026-11-21，设计基线）**：onboarding/便携分发/项目知识/CC 角色 5 份文档；待实现 C1-C6。
- **上一组（已完成）**：P2 性能组 **P2-17 ✅ → P2-9 ✅ → P2-1 ✅**：
  1. P2-17 ✅：`resolve_profile_path` 增加 O(1) 索引（`WORKSPACES_DIR/index.json`）。
  2. P2-9 ✅：LanceDB 改为 `merge_insert` 增量更新。
  3. P2-1 ✅：删除 `locks.py` 死存根 + `graphs/git_merge.py` 死代码 + `test_locks.py`（过时存根测试）。
- **节奏**：每条按红 → 绿 → 文档同步，提交前确认；P 编号边界停下报告。

## 接手草稿（2026-11-20 Windows 会话，G5/G6 完成）

- **身份**：A（在本仓库开发 aiflow）；平台 Windows，`E:\aiflow\aiflow-git`，master，接手 HEAD `d440c9b`（G4）。
- **接手 sanity**：关键文档齐全；P0 12/12、P1 19/19、P2 20/20 在 ARCHITECTURE §8 / PROGRESS §1-§2 / RESUME 一致；`git status --porcelain` 为空。
- **接手基线证据**：`pytest -q` → **1146 passed, 3 skipped, 1 failed**（93.41s）。
- **G5（指挥官确认，本轮组）**：修 `tests/contract/test_install_pip_index.py::test_default_mirror_is_passed_with_dash_i_not_exported`。
  - 根因：`_run()` 的 `subprocess.run(..., text=True)` 未指定 `encoding`，Windows 以 GBK 解码 `install.sh` 的 UTF-8 中文 → reader 线程 `UnicodeDecodeError` → `stdout=None` → `TypeError`。属 G4 同类残留（第 7 条）。
  - 红：先只加 `errors="replace"` → `AssertionError`（输出乱码），不是 `TypeError`；绿：加 `encoding="utf-8"` → 2 passed。
  - 全量：**1147 passed, 3 skipped**（94.30s）。
  - 文档：`docs/environment.md` 测试可移植性规则、`TESTING.md` T-5.40、`RESUME.md`、`docs/ROUTE.md` 测试数字对齐（1148 → 1149/Windows 1147）。
- **后续**：生产代码 `aiflow/**` 的 `subprocess.run(text=True)` 解码问题已由 **G6** 统一修复（`core/proc.py` + 19 文件 35 处迁移）。

本轮 Windows 真机（HC32）：
- `deploy_jlink` 增加 `VerifyBin`：`.bin` 直接校验；`.axf/.elf` 用 `deploy.fromelf` 转 bin；拿不到校验镜像失败关闭。
- 成功标记接受 `Verify successful` / `Verify OK`；真机 `verify_ok=true`。
- profile 增加 `deploy.fromelf/base_address/verify_bin`；模板已更新。
- 串口：COM17（CH340）+ 9600，抓到 `=== SIM1 GATEWAY ===` 等启动行。
- 残留 `.mcp.json`/`CLAUDE.md`/`.aiflow`/`.claude/settings.local.json` 移到
  `data/workspaces/wirelessLed_c00b24ab/cleanup_backup_20261119/`（未删除，可恢复）。

上一轮 W3 代码侧：
- `aiflow/tools/build_iar.py`：`IarBuild.exe <ewp> -build <config>`；同时看 returncode + `Errors: N`，0 errors 才成功；artifact 多候选解析。
- `aiflow/tools/deploy_jlink.py`：生成工具侧 `.jlink` 脚本（device/si/speed/connect/halt/loadfile/r/g/exit）；`Verify OK` 才算成功；policy ask/deny 阻断。
- `doctor`：`mcu-iar` 检查 exe/project/config 路径，缺项进 missing。
- `aiflow serial --port/--baudrate/--list`（或从 profile telemetry 读串口），真机 COM 验证留 Windows。
- 测试：`test_build_iar.py`、`test_deploy_jlink.py`、`test_doctor_v2.py`；全量 **911 passed**。
- **未做**：Windows 真机 build/flash/串口、doctor CMSIS 版本探测。

上一轮 W1 收尾（W1-4/5/6）：
- `dmesg` CLI 新增并真机拉取内核日志。
- `aiflow debug`：gdbserver `--once --attach` + 交叉 gdb；`sysroot_mode: target` 从板端读库，真机符号化到 `main.c:236`/`winMain.c:3790`；返回 19 线程、`thread apply all bt`、`info registers`，detach 不杀进程。
- `core_dump`：识别 apport `/var/crash/*.crash`；读服务 `LimitCORE=infinity`，纠正 SSH shell `ulimit -c=0` 的误报；`.crash` 不伪装成 ELF core，返回 apport-unpack / gdbserver 下一步。
- 全量 **897 passed**。

上一轮 W1-3：
- `deploy_ssh` 读 `deploy.service/settle_seconds/artifact/port`；restart_cmd 缺失时派生 `systemctl restart <svc>`；失败返回 policy_denied。
- artifact 解析：绝对路径 → root 相对 → build_target/build_host/扁平 build_dir 相对。
- 部署后 settle → `systemctl is-active` → 本次 `journalctl --since`；inactive 返回 failure + next_actions。
- **真机事实**：远端 sha256 与本地 `build-target/D8013.bin` 完全一致；`main_application` active，MainPID 102028，启动 12:12:46；旧进程忽略 SIGTERM，systemd 在 stop-sigterm 超时后 SIGKILL，新进程正常启动。
- 全量 **886 passed**。

上一轮 W1-2：
- 新增 `aiflow/tools/run.py`：host argv 化执行（前台超时 / `--background` 返回 pid+log）；target restart → settle → `systemctl is-active` → `journalctl`。
- `ssh_run` 补 `deploy.port`；CLI 新增 `run --host/--target --timeout --background --lines`。
- policy：`run=allow`（本地进程，仍过危险命令底线）；target 用 `restart_service`（ask/deny 阻断）。
- 真实：`run --host` 前台 3s 超时（GUI 持续运行），后台返回 pid 并成功终止；全量 **880 passed**。

上一轮 W1-1：
- `Profile.select_build(side)` + `build(..., side=)` 双 kit 选择；v1 调用 side 明确报错。
- `QMakeAdapter` 消费绝对 qmake、`-spec`、`qmake_args`、`DEFINES`、`build_dir`、`toolchain.path`；artifact 用 `build.target`。
- CLI `build --host/--target` 互斥；MCP `build(..., side=None)`。
- **实测事实**：TQ3568 qmake 不支持 `-sysroot`；sysroot 已由 mkspec/QT_SYSROOT 注入 Makefile（`CFLAGS/CXXFLAGS/LFLAGS`），profile 的 `build.sysroot` 只用于 doctor/debug。已记 ADR-019。
- 全量 **865 passed**。

上一轮 W0 收尾：
- `aiflow/core/profile.py` 支持 version 1/2；v2 解析 `build.host/target`、`deploy.service/port/settle_seconds`，并把 target 映射到扁平 `build` 兼容旧路径。
- `data/workspaces/D8013_4c091c10/profile.yaml`（工具侧、gitignored）；`profiles/templates/d8013-qmake.yaml` 脱敏模板。
- `doctor` 对 v2 逐侧检查 qmake/pro_file/sysroot，`ready` 增加 `unknown`。
- 安全点：measurement 无 db 落工具侧；deploy_keil 过 policy（ask/deny 阻断）；debug_jlink ask 阻断；telemetry service 白名单 + `shlex.quote`。
- 全量测试 **856 passed**（原 842 + 14）。

上一轮（同日前半）：
- 新增 `docs/OPERATING_MODEL.md`（项目接管 7 步 / tool-first / 问用户 vs 自己查 / profile 闭环 / 证据 / Token / RAG）
- 新增 `docs/ROUTE.md`（当前 W0-W6，唯一路线）
- 新增 `docs/PROFILES.md`（Profile v2 + D8013/D500/HC32 真实例子）
- 新增 `docs/WORKFLOWS.md`（三条真实闭环 + 验收 + 失败处理）
- 新增 `docs/EVIDENCE_AND_RAG.md`（证据模型 / case / 数据 / RAG / Token）
- 重构 `ARCHITECTURE.md`（brief/doctor + Profile v2 + adapter/capability + evidence/autonomous）
- 增补 `CONVERSATION_RULES.md` §八（R37-R43 工具优先/项目接管/问用户/证据/Token/数据）
- 更新 `CLAUDE.md`（入口读法 + 工具优先 8 条）

## 任务状态
✅ 文档 CC 原生化 ｜ ✅ 文档按新路线重构 ｜ ✅ P0 12/12 ｜ ✅ P1 19/19（质量债清零） ｜ 🟡 W0（D8013/HC32 profile；D500 模板已就绪，真机 pending） ｜ ✅ W1（D8013 真机闭环） ｜ 🟡 W2（D500 无设备；代码+单测完成） ｜ ✅ W3（HC32 真机 build/flash/serial） ｜ ✅ W4 ｜ ✅ W5 ｜ 🟡 W6-1 ✅ `diff`、W6-2 ✅ 薄适配器、W6-3 ✅ 公司数据隔离、W6-4 ✅ case 复用（save/list/show/search）；datasheet/行业集可选 ｜ ✅ Stage B 三切片（TestTool Qt/C++、upper_pc_sim3 Python、D86 IAR/C，均仅 profile） ｜ ✅ P2 20/20（P2-12/P2-6/P2-20/P2-19 ✅ 安全/副作用组；P2-17/P2-9/P2-1 ✅ 性能组；P2-4/P2-18/P2-10 ✅ 组 B；P2-5/P2-14/P2-15/P2-13 ✅ 组 D；P2-2/P2-3 ✅ 组 E；P2-7/P2-8/P2-11/P2-16 ✅ 最终组 4/4）

## 环境状态
- **主机/VM**：Ubuntu 22.04，192.168.31.66（旧地址 192.168.31.220）；`/opt/App` 真实项目；Qt Creator kit 已确认。
- **RK3568**：192.168.31.172，root 免密；`main_application.service`；gdb/gdbserver 9.2；core=apport/`LimitCORE=infinity`。
- **Windows**：192.168.31.56（DESKTOP-EHH195D，用户 PC）；IAR 7.3/9.2、Keil UV4 5.41、JLink V9.80；项目 `E:\Temp_MJ\D500\main\V218`、`E:\aiflow\test\wirelessLed`。**凭据不落盘**；后续优先 SSH key。
- 详见 `docs/environment.md` 和 `docs/PROFILES.md`。

## 阻塞点
无。

## 未决问题（按优先级）
0. **IAR 版本**：D500 用 IAR 7.3 headless 构建 0 errors；IAR 9.2 因 CMSIS 缺 `core_cmFunc.h` 失败。`build_iar` 必须由 profile 显式指定 `exe`，不要默认最新。
0.1 **core dump**：目标板 `core_pattern=apport`、`coredumpctl` 未安装、SSH shell `ulimit -c=0`、服务 `LimitCORE=infinity`。优先 `/var/crash` + gdbserver；不擅自改公司设备。
0.2 **无痕残留**：**已清理（2026-11-19 移入 `data/workspaces/wirelessLed_c00b24ab/cleanup_backup_20261119/`；2026-11-21 复检 `E:\aiflow\test` 已无 `.mcp.json` / `CLAUDE.md` / `settings.local.json`）**；仓库 `profiles/.aiflow/`、`profiles/test-upload.txt` 已删除；`measurement.py` 无 db 时写 CWD `.aiflow/measurements` **已修**，新增 `tests/contract/test_no_trace_measurement.py`。
0.3 **质量债**：P0 12/12、P1 19/19、P2 20/20 全部清零（含 P2-16）；不阻塞 W 路线。
0.4 **工具面/内部 DS**：W5-1 已把 MCP 收敛到 10 个高层工具；W5-2 已完成 evidence 默认 + session ledger；W-5.4 autonomous 回放基线已记录（10,113 tokens，到达 review gate）；G2 增加 MCP 代码指纹/stale 检测（重启后生效）。Stage B 首切片 TestTool 仅 profile 闭环通过。
0.5 **D8013 target qmake 不支持 `-sysroot`**：sysroot 已由 kit 的 mkspec/QT_SYSROOT 注入 Makefile；不要再给 qmake 传 `-sysroot`（ADR-019）。
0.6 **`build.adapter: ""` 被默认成 `cmake`**：**已修（G7，2026-11-21）**。v1 解析保留显式空串；未写键/null 仍默认 cmake；v1 空 adapter 不判校验错误；`doctor.ready` 不再列 build；`build()` / `deploy_ssh._run_build` 不再回退 cmake。契约 T-5.42。
0.7 **`deploy` 段缺省默认成 `ssh`**：**已修（G8，2026-11-21）**。没有 `deploy` 段（或 `deploy: {}`）→ `adapter == ""`，`doctor.ready` 不再列 deploy，`deploy()` 明确报 “no deploy adapter configured”；写了 deploy 段但省略 adapter 键的旧 profile 仍默认 ssh。契约 T-5.43。
0.8 **推送与环境地址（2026-11-21）**：**已同步**。Linux `origin/master` = `c3c820d`，Windows 的 6 个提交已在本地仓库；VM 地址已从 `192.168.31.220` 变为 `192.168.31.66`（ping 通）。Windows 侧无 SSH key/agent 只影响其非交互 push，后续同步可手动 push 或先配置 key。

## W4 接手草稿（2026-11-19，接手时快照；W4-1/W4-2 已修复对应项）

- **身份**：A（在本仓库开发 aiflow）。
- **基线证据**：接手时 `git status --porcelain` 为空、`pytest -q` → 920 passed；W6-3 后 **995 passed**；P0 12/12、P1 16/19（剩 P1-6/7/18）、P2 0/20（质量债，不阻塞 W 路线）。
- **当前路线**：W0-W3 已完成（D8013 真机、HC32 真机；D500 无设备暂缓）；本轮 W4 泛化。
- **勘察到的现状**：
  - `aiflow/core/profile.py` 已能加载 v1/v2；v2 解析 `build.host/target`，`run/debug/probe/telemetry/capabilities` 仍为原始 dict。
  - adapter 注册表只有 build/deploy/debug/telemetry/vcs 五类；无统一 `detect/validate/capabilities` 契约与 capability descriptor。
  - `aiflow/tools/init.py` 能识别 mcu-keil / mcu-iar / qt-qmake 等；`_detect_project_type` 不返回 `linux-qmake`（仅 doctor 兼容）。
  - `aiflow/workflows/mcu_debug_crash.yaml` 的 `requires` 只认 `mcu-keil`/`mcu-generic` + v1 字段 `build.keil.uv4_path`；`mcu-iar` 与 v2 `build.target.exe` 不匹配。
  - 无 `aiflow brief` 命令；`init` 承担扫描/草稿，尚未输出 verified/inferred/unknown 三栏与模块图。
  - `profiles/templates/` 缺 D500 IAR v2 模板（现只有 d8013-qmake / hc32l110-v1 / hc32l110-v2 / rk3568-demo）。
- **W4 拆组**：
  - **W4-1 ✅（本轮完成）** Profile v2 契约 + 三项目同 schema：
    - `aiflow/core/profile.py` 新增 `validate_profile` / `validate_profile_file` / `ProfileValidation` / `ProfileIssue`，以及 `Profile.unknowns` / `run_side()` / `debug_target`。
    - 新增 `profiles/templates/d500-iar-v2.yaml`（IAR 7.3 + JLink，与 D8013/HC32 同 schema）。
    - 新增 `tests/contract/test_profile_v2_schema.py`（11 条）：三模板同 schema、结构违约 error、未知类型 fallback、只读校验。
    - 边界：core 不维护"已知 project.type"列表（架构红线 4）；类型映射契约留给 W4-2（ADR-025）。
  - **W4-2 ✅（本轮完成）** init 类型 ↔ adapter/workflow 映射契约：
    - `aiflow/workflows/*.yaml` 新增 `selection` 段；`workflow_engine` 删除 `_SELECT_RULES`，改为数据驱动选链（`select_workflow(..., search_dir=None)`）。
    - `requires.profile_fields_any`：每组 OR，兼容 v1 `build.keil.*` 与 v2 `build.target.*`；`mcu_debug_crash` 接受 `mcu-iar`/`mcu-gcc`/`mcu-platformio`。
    - `aiflow/tools/init.py` 新增 `KNOWN_PROJECT_TYPES` / `build_adapter_for_type`；无 adapter 的类型（make/python/node/rust/unknown/platformio）显式输出 `adapter: ""`，不再伪装 cmake/make。
    - 新增 `tests/contract/test_project_type_mapping.py`（8 条）：selection 数据驱动、类型覆盖/无闭环、v2 requires 接受 D500/HC32、`start_workflow` 集成。
  - **W4-3 ✅（本轮完成）** Adapter 契约 + capability descriptor：
    - `registry` 新增 `ADAPTER_ACTIONS` / `AdapterCapability` / `capabilities()` / `contract_errors()`；注册时校验未知 action。
    - `BuildAdapter` / `DeployAdapter` 新增 `actions` / `required_fields` / `detect()` / `validate()`；qmake/iar/keil/ssh/jlink 声明必需字段。
    - `profile.validate_profile` 改为消费 adapter 的 `validate()`（core 删除 `_BUILD_ADAPTER_REQUIRED` / `_DEPLOY_ADAPTER_REQUIRED`）。
    - `aiflow/tools/adapters.py` 按前缀发现并加载内置 adapter；`doctor` 输出 `adapters` capability。
    - 新增 `tests/contract/test_adapter_contract.py`（8 条）；`test_registry` fixture 修复注册表恢复，避免同进程清理污染。
  - **W4-4 ✅（本轮完成）** `brief` 命令 + 无 adapter fallback：
    - 新增 `aiflow/tools/brief.py`：verified / inferred / unknown 三栏、commands、modules、entry、versions、fallback。
    - 新增 CLI `aiflow brief <dir> [--profile P] [--json]`；只读，不写项目/不建 `.aiflow`。
    - 无 profile / 未知类型 / 无 adapter：仍返回 ok（`fallback=True`），给出 init/doctor 建议。
    - 跨平台 profile（Linux 读 Windows root）：不失败，root 缺失进 unknown。
    - 新增 `tests/contract/test_brief_fallback.py`（6 条）。
  - **W4 全部完成**；下一步 W5。
- **已发现的不一致**：
  - `docs/ROUTE.md` §0 "856 tests" 已在 W4-1 文档同步中修正（W4 完成后 **953**）。
  - `docs/PROGRESS.md` §2 "CLI 顶层子命令数 23" 与实际不符，W4-4 修正为 **30**。
  - W4-1 报告过的 `mcu_debug_crash` requires 只认 v1 字段 / 不含 `mcu-iar`：**W4-2 已修复**。
- **本轮组**：W4-4 完成，**W4 全部结束**；下一步 W5（新对话）。
- **本轮修改的文件**：`aiflow/tools/brief.py`（新）、`aiflow/tools/init.py`（`scan_project`）、`aiflow/cli.py`、`tests/contract/test_brief_fallback.py`（新）、`docs/ROUTE.md`、`docs/OPERATING_MODEL.md`、`docs/PROFILES.md`、`docs/WORKFLOWS.md`、`docs/PROGRESS.md`、`TESTING.md`、`CLAUDE.md`、`DECISIONS.md`（ADR-028）、`RESUME.md`。

## W5-1（2026-11-19，已完成）

**决策**（指挥官确认）：MCP 严格 10 工具；workflow 多路复用；RAG 移 CLI；collect 最小实现。

- **MCP**：`aiflow/mcp_server.py` 重写为 10 个工具；新增 `brief/run/serial/debug/collect/workflow`；移除 ping（保留非工具函数）、gdb_attach、debug_jlink、rag_*、ssh_run、scp_put、init、analyze、retrieve、start/get/submit/cancel/list/artifacts、git_*、policy_*、task_*、measurement。
- **workflow 多路复用**：`action=start|status|submit|cancel|list|artifacts`，参数沿用 `start_workflow`。
- **collect**：`aiflow/tools/collect.py`，工具侧 bundle（journal/dmesg/versions/profile_summary/summary）+ `evidence_id`；只读项目。
- **CLI**：新增 `aiflow git`（status/diff/conflicts/commit/push/apply-strategy）与 `aiflow collect`；RAG 已有 CLI。
- **测试**：`tests/contract/test_mcp_surface.py`（5 条）、`tests/contract/test_collect_bundle.py`（2 条）；更新 `test_mcp_server`/`test_mcp_namespace`/`test_ping_cli_mcp`。
- **下一步**：W5-2（已完成）、W5-3 安全/无痕。

**本轮修改的文件**：`aiflow/mcp_server.py`、`aiflow/cli.py`、`aiflow/tools/collect.py`（新）、`tests/contract/test_mcp_surface.py`（新）、`tests/contract/test_collect_bundle.py`（新）、`tests/unit/test_mcp_server.py`、`tests/unit/test_mcp_namespace.py`、`tests/contract/test_ping_cli_mcp.py`、`README.md`、`CLAUDE.md`、`docs/ROUTE.md`、`docs/PROGRESS.md`、`docs/OPERATING_MODEL.md`、`docs/WORKFLOWS.md`、`docs/EVIDENCE_AND_RAG.md`、`TESTING.md`、`DECISIONS.md`（ADR-029）、`RESUME.md`。

## W5-2（2026-11-19，已完成）

- **evidence 默认**：`workflow(action="start")` 默认 `mode="evidence"`，返回明确错误且不调用 `runner.start_workflow`；显式 `mode="autonomous"` 才启动（CLI `aiflow start` 仍是 autonomous）。
- **session ledger**：`aiflow/core/ledger.py` 写工具侧 `data/workspaces/<name>_<hash>/ledger.jsonl`：
  - `tool` 事件：tool/action/ok/duration_ms/output_bytes；
  - `llm_tokens` 事件：`state.update_task(token_used_delta=...)` 统一记账；
  - `retry` 事件：runner 的 `_apply_retry` 按 `(target, kind)` 记账。
- **MCP 接线**：10 个工具都用 `_finish()` 记录 tool 事件；`workflow` 记录 action。
- **CLI**：`aiflow ledger [--profile/--db] [--json]` 汇总。
- **测试**：`tests/contract/test_evidence_mode.py`（4 条）、`tests/contract/test_session_ledger.py`（4 条）。
- **D8013 只读取证基线（已记录）**：`brief + doctor + collect + logs` → 4 tool calls、14,478 output bytes、0 内部 LLM tokens、0 retries（`data/workspaces/D8013_4c091c10/ledger.jsonl`）。未执行 build/deploy/重启。
- **W-5.4 缺口**：W1 autonomous 当时没有 ledger，token 数无法数值对比；后续 autonomous 运行会进同一账本。

**本轮修改的文件**：`aiflow/core/ledger.py`（新）、`aiflow/core/state.py`、`aiflow/core/runner.py`、`aiflow/mcp_server.py`、`aiflow/cli.py`、`aiflow/tools/brief.py`（有 profile 时不再把 init gaps 当 unknown）、`tests/contract/test_session_ledger.py`（新）、`tests/contract/test_evidence_mode.py`（新）、`tests/contract/test_brief_fallback.py`、`README.md`、`CLAUDE.md`、`docs/ROUTE.md`、`docs/PROGRESS.md`、`docs/OPERATING_MODEL.md`、`docs/WORKFLOWS.md`、`docs/EVIDENCE_AND_RAG.md`、`TESTING.md`、`DECISIONS.md`（ADR-030）、`RESUME.md`。

## W5-3（2026-11-20，已完成）

- **P1-11 daemon**：`daemon_loop` 不再 `except Exception: pass`；记录 `logger.exception`，连续失败达 `max_failures`（默认 5）后停止；成功一次清零；`max_polls` 仅测试用。
- **P1-19 JLink**：`user_execute_script` 自动执行失败/输出含 `Error`/缺 profile 时，降级人工 gate 前写入 `warnings`，不静默 pass。
- **无痕指引**：`init` 生成的 `profile.md` 不再让用户编辑 `.aiflow/profile.yaml`；改为工具侧 profile 并给 doctor 命令。
- **残留注释**：`analyze.py` / `project_knowledge.py` / `policy.py` 的 `.aiflow/` 路径说明改为工具侧；删除 RAG 未使用的 `_DB_DIR = ".aiflow/rag_db"`。
- **测试**：`test_daemon_resilience.py`（2）、`test_user_execute_script_warnings.py`（3）、`test_no_trace_init_guidance.py`（1）。
- **P1 进度**：16/19；剩 P1-6/7/18（质量债，不阻塞 W 路线）。
- **W5 完成**；下一步 W6（可选）或 P1-6/7/18。

**本轮修改的文件**：`aiflow/daemon.py`、`aiflow/nodes/mcu_nodes.py`、`aiflow/tools/init.py`、`aiflow/cognition/analyze.py`、`aiflow/core/project_knowledge.py`、`aiflow/core/policy.py`、`aiflow/cognition/rag/indexer.py`、`aiflow/cognition/rag/retriever.py`、`tests/unit/test_daemon_resilience.py`（新）、`tests/unit/test_user_execute_script_warnings.py`（新）、`tests/contract/test_no_trace_init_guidance.py`（新）、`ARCHITECTURE.md`、`docs/ROUTE.md`、`docs/PROGRESS.md`、`TESTING.md`、`DECISIONS.md`（ADR-031）、`RESUME.md`。

## W6-1（2026-11-20，已完成）

- **`aiflow/tools/envdiff.py`**：`diff_bundles(dev, field)` 只读比较 collect bundle：
  - `versions.json`：Python / adapter actions / 其他版本字段；
  - `profile_summary.json`：project/board/chip/build/deploy/probe/telemetry；
  - `summary.json entries`：evidence 的 ok/error/bytes。
- **输出**：`differences`（area/path/kind/severity）、`summary`（total/warn/by_area）、`next_actions`；CLI `aiflow diff <dev> <field> [--json]`，并记入 session ledger。
- **测试**：`tests/contract/test_env_diff.py`（5 条）。
- **残留清理**：删除勘察时误建的空 `data/workspaces/D8013_4c091c10/aiflow.db` 与 `/tmp/aiflow_baseline_*`；未动 ledger/collect/profile/policy。
- **未做**：日志内容逐行 diff（当前到文件/条目级别）；W6-2/3/4 待定。

**本轮修改的文件**：`aiflow/tools/envdiff.py`（新）、`aiflow/cli.py`、`tests/contract/test_env_diff.py`（新）、`README.md`、`CLAUDE.md`、`docs/ROUTE.md`、`docs/PROGRESS.md`、`docs/OPERATING_MODEL.md`、`docs/EVIDENCE_AND_RAG.md`、`TESTING.md`、`DECISIONS.md`（ADR-032）、`RESUME.md`。

## W6-3（2026-11-20，已完成）

- **`Profile.company`**：解析 `name` / `data_root` / `purge_on_switch`；相对 data_root 按 profile 目录解析。
- **`workspace_dir`**：`paths.workspace_dir_for(root, data_root)`；`Profile.workspace_dir` 优先 company root，否则全局 `data/workspaces`。ledger/collect 已改用该方法。
- **`aiflow/tools/company.py`**：`company_info()`、`purge_company_data()`；purge 默认 dry-run，只删 `<data-root>/workspaces`，拒绝 `/`、`$HOME`、cwd、工具根、全局 DATA_DIR、symlink。
- **CLI**：`aiflow company show --profile <p> [--json]` / `aiflow company purge --data-root <p> [--yes]`；记入 ledger。
- **测试**：`test_profile_company.py`（4）、`test_company_isolation.py`（6）。
- **未做**：加密；`resolve_profile_path` 不扫描 company roots（公司 profile 需显式 `--profile`）。
- **下一步**：W6-2/4 或 P1-6/7/18。

**本轮修改的文件**：`aiflow/core/paths.py`、`aiflow/core/profile.py`、`aiflow/core/ledger.py`、`aiflow/tools/collect.py`、`aiflow/tools/company.py`（新）、`aiflow/cli.py`、`tests/unit/test_profile_company.py`（新）、`tests/contract/test_company_isolation.py`（新）、`README.md`、`CLAUDE.md`、`docs/ROUTE.md`、`docs/PROGRESS.md`、`docs/PROFILES.md`、`docs/OPERATING_MODEL.md`、`docs/EVIDENCE_AND_RAG.md`、`TESTING.md`、`DECISIONS.md`（ADR-033）、`RESUME.md`。

## W6-2（2026-11-20，已完成）

**目标**：OpenOCD / ST-Link / PlatformIO 薄适配器，mock 测试为主，真机后续。

**已确认范围**：
- PlatformIO：build + upload 两层（`pio run` / `pio run -t upload`）。
- ST-Link：同时覆盖 `st-flash`（Linux）与 `ST-LINK_CLI.exe`（Windows），由 `probe.cli` 选择、缺省按 exe 名推断。

**实现**：
- `aiflow/tools/build_platformio.py`：`pio run [-e env]`；`build.exe` 必填；env 走 `build.platformio.env`；成功需 `SUCCESS`；产物扫 `.pio/build/<env>/firmware.*`。
- `aiflow/tools/deploy_platformio.py`：policy 门禁；rebuild=True 先 build、失败不 upload；成功需 `SUCCESS`。
- `aiflow/tools/deploy_openocd.py`：`openocd -f <iface> -f <target> -c "program <fw> [addr] verify reset exit"`；`.bin` 必填 `base_address`；必须见 `Verified OK`（`deploy.verify_marker` 可覆盖）。
- `aiflow/tools/deploy_stlink.py`：`st-flash --reset write <fw> <addr>` / `ST-LINK_CLI.exe -c SWD -P <fw> <addr> -V -Rst`；`probe.cli` 选择或按 exe 名推断，推断失败显式报错；必须见工具校验标记。
- `aiflow/tools/init.py`：`mcu-platformio → platformio`；生成 build/deploy 块不再标 "not implemented"。
- 模板：`platformio-stm32-v2.yaml` / `openocd-stm32-v2.yaml` / `stlink-stm32-v2.yaml`。
- 测试：`test_build_platformio.py`（7）、`test_deploy_platformio.py`（9）、`test_deploy_openocd.py`（10）、`test_deploy_stlink.py`（10）、`test_w6_2_adapters.py`（6）；全量 **1036 passed**。

**设计约束（已落实）**：烧写 adapter 必须过 `policy.check(action="deploy")`，`ask/deny` 阻断；工具专属字段走 `profile.raw`（不改 `profile.py`）；成功判定 fail-closed，不只看 returncode。

**未做**：真机验证（成功标记/参数可能随工具版本变化）；OpenOCD/ST-Link 的 GDB server debug adapter；pyocd。

**本轮修改的文件**：`aiflow/tools/build_platformio.py`（新）、`aiflow/tools/deploy_platformio.py`（新）、`aiflow/tools/deploy_openocd.py`（新）、`aiflow/tools/deploy_stlink.py`（新）、`aiflow/tools/init.py`、`aiflow/tools/deploy.py`、`aiflow/cli.py`、`profiles/templates/platformio-stm32-v2.yaml`（新）、`openocd-stm32-v2.yaml`（新）、`stlink-stm32-v2.yaml`（新）、`tests/unit/test_build_platformio.py`（新）、`test_deploy_platformio.py`（新）、`test_deploy_openocd.py`（新）、`test_deploy_stlink.py`（新）、`tests/contract/test_w6_2_adapters.py`（新）、`tests/contract/test_project_type_mapping.py`、`docs/ROUTE.md`、`docs/PROGRESS.md`、`docs/PROFILES.md`、`docs/extending.md`、`TESTING.md`、`DECISIONS.md`（ADR-034）、`RESUME.md`。

## P1-6（2026-11-20，已完成）

- **`aiflow/cognition/rag/indexer.py`**：`_chunk_code_file` 从固定 50 行改为按语言选策略：
  - C/C++ 等大括号语言：顶层块边界；多行函数签名与函数体同块；注释/字符串里的 `{}` 不计数；`#define … {` 不开始块；`namespace` / `extern "C"` 包装层保留内部函数边界。
  - Python：顶层 `def`/`class` 边界；装饰器跟随下一个 def。
  - 其他文件：回退固定 50 行窗口（旧行为）。
  - 超大块（>200 行）按 100 行窗口再切，首块保留签名。
- **测试**：`tests/unit/test_rag_indexer_chunking.py`（12 条）；全量 **1048 passed**。
- **未做**：tree-sitter（需新增依赖，未批准）；符号索引正则跨行是另一个问题，不在 P1-6 范围。
- **下一步**：P1-7（embedder 单例缓存）。

**本轮修改的文件**：`aiflow/cognition/rag/indexer.py`、`tests/unit/test_rag_indexer_chunking.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`docs/EVIDENCE_AND_RAG.md`、`docs/VISION.md`、`TESTING.md`、`RESUME.md`。

## P1-7（2026-11-20，已完成）

- **`aiflow/cognition/rag/embedder.py`**：真实加载逻辑抽到 `_load_model()`；`get_model()` 用 `_MODEL_CACHE` + `_MODEL_LOCK` 做进程内单例：
  - 已加载直接返回同一实例；
  - 加载失败不写缓存，下一次调用重试；
  - 锁内加载，并发调用只触发一次。
- **测试**：`tests/unit/test_embedder_cache.py`（4 条：缓存命中 / 失败重试 / embed_texts 复用 / 并发）；全量 **1052 passed**。
- **未做**：显式卸载模型（长期进程内存占用可接受，不做 eviction）。
- **下一步**：P1-18（classify_symptom 评估集）。

**本轮修改的文件**：`aiflow/cognition/rag/embedder.py`、`tests/unit/test_embedder_cache.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`docs/EVIDENCE_AND_RAG.md`、`docs/VISION.md`、`TESTING.md`、`RESUME.md`。

## P1-18（2026-11-20，已完成）

- **评估集**：`tests/evaluation/cases/symptom_cases.yaml`，126 条（6 标签各 14 + 24 负面 + 18 多标签）；字段 `id/kind/project_type/symptom/expected/why`。
- **指标 harness**：`tests/evaluation/test_symptom_classification.py`
  - 数据集契约（唯一 id、合法标签、覆盖、负面/多标签数量）；
  - exact-match / micro-P/R/F1 / 负面准确率；
  - 离线关键词基线（默认 CI，micro-F1 ≥0.55、负面 ≥0.85）；
  - 真实 LLM 评估 opt-in（`AIFLOW_RUN_LLM_EVAL=1`，exact ≥0.85、负面 ≥0.90）。
- **知识补充**：`skills/symptom_keywords/default.yaml` 增加 `comm_failure` 词表（原先缺失）。
- **实测（2026-11-20）**：真实 LLM 126 条 → exact 0.873（110/126）、负面 0.958（23/24）、micro-F1 0.925；离线基线 exact 0.706、micro-F1 0.768、负面 1.0。
- **未做/限制**：真实 LLM 评估不在 CI 常跑（网络/成本/外发）；模型或 prompt 变更后需手动重跑；16 条误分类多为多标签召回与单/多标签边界歧义。
- **下一步**：W6-4（可选）或 P2。

**本轮修改的文件**：`tests/evaluation/test_symptom_classification.py`（新）、`tests/evaluation/cases/symptom_cases.yaml`（新）、`skills/symptom_keywords/default.yaml`、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`docs/VISION.md`、`docs/EVIDENCE_AND_RAG.md`、`TESTING.md`、`DECISIONS.md`（ADR-035）、`RESUME.md`。

## P2-12（2026-11-20，已完成）

- **问题**：`redact()` 先做 alias 替换再扫内置密钥规则；alias 若切断密钥（如 `sk-abcdefghijklmnop...` 前缀被换成 `<PROJ_KEY>`），内置规则匹配不到，尾部泄漏。
- **修复**：顺序改为 内置密钥（原始文本）→ alias → custom → 内置密钥二次扫描 → 内网 IP；同一密钥 label 在 `hits` 中去重。
- **测试**：`tests/unit/test_redact_alias_secret_order.py`（5 条：alias 拆密钥、alias 拆密码、alias 拼密钥、custom 拼密钥、非密钥 alias 保持）；旧 `test_redact.py` 全绿。
- **取舍**：密钥形状的字符串不再被 alias 语义化——安全优先（ADR-036）。
- **下一步**：P2-6（`_get_api_key` 只读 `DEEPSEEK_API_KEY`）。

**本轮修改的文件**：`aiflow/core/redact.py`、`tests/unit/test_redact_alias_secret_order.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`DECISIONS.md`（ADR-036）、`RESUME.md`。

## P2-6（2026-11-20，已完成）

- **问题**：`_get_api_key` 在 `DEEPSEEK_API_KEY` 缺失时会读 `~/.claude/settings.json` / `~/.claude.json`，取 `ANTHROPIC_AUTH_TOKEN`，越界消费 CC 凭据。
- **修复**：只读环境变量 `DEEPSEEK_API_KEY`；缺失返回 `None`，`_get_client` 抛 `LLMNotConfigured`（错误信息改为 "Please set DEEPSEEK_API_KEY."）；删除无用的 `pathlib.Path` 导入。
- **测试**：`tests/unit/test_llm_api_key_source.py`（7 条：环境变量、缺失、不读两种 CC 配置、不读配置里的 DEEPSEEK key、环境变量优先、无 key 抛错）；旧 `test_llm.py` 全绿。
- **取舍**：不再复用 CC token；旧用法需显式 `export DEEPSEEK_API_KEY=...`（ADR-037）。
- **下一步**：P2-20（`debug_jlink.run_jlink_script` 子进程组清理）。

**本轮修改的文件**：`aiflow/core/llm.py`、`tests/unit/test_llm_api_key_source.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`DECISIONS.md`（ADR-037）、`RESUME.md`。

## P2-20（2026-11-20，已完成）

- **问题**：`run_jlink_script` 用 `subprocess.run(timeout=...)`，超时只杀直接子进程；JLink 派生的子进程可能残留。
- **修复**：POSIX 下 `Popen(start_new_session=True)` 建独立进程组；超时 `os.killpg(os.getpgid(pid), SIGKILL)` 杀整组；killpg 失败（进程已退出）回退 `p.kill()`；二次 `communicate(timeout=5)` 回收输出。Windows 无 `killpg` 时回退 `p.kill()`。
- **测试**：`tests/unit/test_jlink_process_group.py`（4 条：新会话+杀组、killpg 失败回退、正常结束解析、Popen OSError）；旧 `test_jlink_returncode.py` 的 fixture 从 mock `subprocess.run` 改为 mock `Popen`（不删/不放宽断言）。
- **下一步**：P2-19（`serial_read` reader thread + queue）。

**本轮修改的文件**：`aiflow/tools/debug_jlink.py`、`tests/unit/test_jlink_process_group.py`（新）、`tests/unit/test_jlink_returncode.py`、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-19（2026-11-20，已完成）

- **问题**：`serial_read` 主线程轮询 `read(in_waiting or 1)`；底层 read 阻塞时 `timeout_sec` 被拖长（实测 0.1s 超时耗时 0.55s），`max_bytes` 也会被单个 chunk 超过。
- **修复**：reader thread 把数据放入 `queue.Queue`；主线程按 `deadline = monotonic() + timeout_sec` 取，`queue.get(timeout=remaining)`；关闭串口唤醒阻塞 read；`max_bytes` 精确截断；返回值新增 `elapsed_sec` / `timed_out` / `truncated`。
- **测试**：`tests/unit/test_serial_reader_thread.py`（4 条：慢 read 下按时返回、数据汇总、max_bytes 精确、打开失败）；`test_collect_evidence_serial.py` 仍绿。
- **未做**：`sniff_serial_ports` 仍是旧轮询（P2-19 只覆盖 `serial_read`）。
- **下一步**：P2 性能组（P2-17 profile O(1) 索引、P2-9 LanceDB 增量、P2-1 死代码清理）。

**本轮修改的文件**：`aiflow/tools/serial.py`、`tests/unit/test_serial_reader_thread.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-17（2026-11-20，已完成）

- **问题**：`resolve_profile_path` 每次调用都 `iterdir()` 全部 `WORKSPACES_DIR`，逐个读 `profile.yaml` 匹配 `project.root`；MCP 每次工具调用都可能触发线性扫描。
- **修复**：新增 `WORKSPACES_DIR/index.json`（`{root_abs: workspace_dir_name}`）：
  - 命中索引：只读目标 `profile.yaml` 校验 root（O(1)），不再扫描；
  - 索引缺失/目录不存在/root 不匹配：回退一次线性扫描，并原子重建索引（`tmp` + `os.replace`）；
  - 索引损坏或写失败：静默回退，不改变解析结果；索引只落工具侧，项目目录零写入。
- **测试**：`tests/unit/test_profile_index.py`（4 条：首次建索引且二次不扫描、miss 回退重建、过期条目忽略并修复、项目目录零写入）。
- **下一步**：P2-9（LanceDB `merge_insert` 增量更新）。

**本轮修改的文件**：`aiflow/core/profile.py`、`tests/unit/test_profile_index.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-9（2026-11-20，已完成）

- **问题**：`build_index` 每次 `drop_table + create_table` 全量重建；与"增量索引"承诺矛盾，`drop` 成功后崩溃会留下空索引。
- **修复**：工具侧 `rag_db/<name>/index_manifest.json` 记录 `file → 内容指纹`：
  - 未变化文件跳过向量化；有变化文件先按 `file` 删除旧行，再用 `merge_insert("id")` upsert；
  - 已删除文件清理其行；`id = <相对路径>#<块序号>`，避免重复行；
  - manifest 在表写入成功后原子更新；`--force` 或旧库无 manifest（首次迁移）才走一次全量重建。
- **测试**：`tests/unit/test_rag_index_incremental.py`（4 条：首建 id/manifest、未变化不向量化且不 drop、变更 upsert 无重复、删除文件清行）。
- **下一步**：P2-1（删 `locks.py` 死存根 + `graphs/git_merge.py` 死代码）。

**本轮修改的文件**：`aiflow/cognition/rag/indexer.py`、`tests/unit/test_rag_index_incremental.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-1（2026-11-20，已完成）

- **问题**：`aiflow/core/locks.py` 的 4 个 API 全部 `not_implemented`，真实锁在 `state.py`，两套锁并存；`aiflow/graphs/git_merge.py` 是未注册的旧 shim，与 `nodes/git_merge_nodes.py` 重复。
- **修复**：删除 `locks.py`、`graphs/git_merge.py`，以及只测存根的 `tests/unit/test_locks.py`；`state.py` 成为唯一锁实现。
- **测试**：`tests/contract/test_dead_code_removed.py`（3 条：两个模块不存在/不可 import；包内无源文件重新引用）。
- **说明**：测试净 +1（+3 新契约，−2 过时存根测试），不违反"测试只增不减"的防线目标（被删测试只覆盖已删除的 `not_implemented` 存根）。
- **下一步**：P2 其余 13 条（建议新对话重新分组）。

**本轮修改的文件**：`aiflow/core/locks.py`（删）、`aiflow/graphs/git_merge.py`（删）、`tests/unit/test_locks.py`（删）、`tests/contract/test_dead_code_removed.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-4（2026-11-20，已完成）

- **问题**：`DeployAdapter` 基类有 `artifact` 参数，SSH/JLink/OpenOCD/StLink 使用，Keil/PlatformIO 静默忽略；MCP/CLI 不暴露该参数，用户无法通过统一接口指定部署源。
- **修复**：
  - 基类新增 `artifact_supported: bool = True` 与 `artifact_override_error()`；
  - Keil/PlatformIO 声明 `artifact_supported = False`，收到显式 artifact 时返回明确 env 失败（不再静默忽略）；
  - MCP `deploy(..., artifact=None)` 与 CLI `deploy --artifact` 暴露并透传。
- **测试**：`tests/unit/test_deploy_artifact_contract.py`（4 条：标志声明、Keil 拒绝、PlatformIO 拒绝、MCP 透传）。
- **未做**：SSH 的部署源优先级仍为 build 产物 > 显式 artifact > profile（未改变既有行为）。
- **下一步**：P2-18（`build_qmake` 多 `.pro` 明确失败）。

**本轮修改的文件**：`aiflow/tools/deploy.py`、`aiflow/tools/deploy_keil.py`、`aiflow/tools/deploy_platformio.py`、`aiflow/mcp_server.py`、`aiflow/cli.py`、`tests/unit/test_deploy_artifact_contract.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-18（2026-11-20，已完成）

- **问题**：`build_qmake._find_pro` 在根目录多个 `.pro` 时静默取排序第一个，只在 `raw_tail` 写一行 note；用户可能在不知情时构建了错误工程。
- **修复**：`_find_pro` 返回 `(pro, error)`；多个 `.pro` 且未配置 `build.pro_file` 时返回 `make_failure`，错误列出文件名，`next_actions` 指向 `build.pro_file`，且不执行 qmake/make；显式配置后正常构建。
- **测试**：`tests/unit/test_build_qmake.py`（新增 2 条：歧义失败且不执行命令、显式选择成功）。
- **下一步**：P2-10（breakpoint snippets 拼接 + `analyze_crash_logs` 独立 evidence 参数）。

**本轮修改的文件**：`aiflow/tools/build_qmake.py`、`tests/unit/test_build_qmake.py`、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-10（2026-11-20，已完成）

- **问题（AL）**：`generate_breakpoint_script` 读 `retrieved["text"]` / `snippets_text`，但这两个键不存在，`snippets` 恒为空，LLM 生成 JLink 脚本时没有代码上下文。
- **问题（AN）**：`analyze_crash` 把物理证据拼进 `symptom`，症状/证据边界丢失；`text.startswith("\n\n=== [jlink]")` 是永远为 False 的死代码。
- **修复**：
  - `mcu_nodes._snippets_from_retrieved`：从 `retrieved["results"]` 取前 10 条 `snippet` 拼接；
  - `llm.analyze_crash_logs(..., evidence="")`：证据与日志一次脱敏（随机 marker 分隔，保证 alias 一致），证据进独立 `<untrusted_data source="hardware_evidence">` 块；
  - `analyze_crash` 节点改为 `evidence=evidence_context`，删除死代码分支。
- **测试**：`test_mcu_nodes.py`（1 条）、`test_llm.py`（1 条）、`test_debug_crash_evidence.py`（新，1 条）。
- **下一步**：P2 其余 10 条（P2-2/3/5/7/8/11/13/14/15/16），需指挥官再分组。

**本轮修改的文件**：`aiflow/nodes/mcu_nodes.py`、`aiflow/core/llm.py`、`aiflow/nodes/debug_crash_nodes.py`、`tests/unit/test_mcu_nodes.py`、`tests/unit/test_llm.py`、`tests/unit/test_debug_crash_evidence.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-5（2026-11-20，已完成，无代码改动）

- **原问题**：33 个 MCP 工具平铺，建议按 namespace 分组、每组 ≤10。
- **现状**：W5-1 已把 MCP 收敛为 10 个高层工具；`tests/contract/test_mcp_surface.py` 断言恰好 10 个且旧工具不再暴露；`AIFLOW_MCP_NAMESPACE` 只改 server 名前缀、不改工具名。
- **结论**：分组目标（避免 33 平铺）已达成，不再拆子 server（与集中式 10 工具决策一致）；登记 `TESTING.md` T-5.19。
- **证据**：`pytest tests/contract/test_mcp_surface.py tests/unit/test_mcp_namespace.py -v` → 10 passed。
- **下一步**：P2-14（`git_merge.yaml` 已有，核实关闭）。

**本轮修改的文件**：`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`（无代码/测试改动）。

## P2-14（2026-11-20，已完成，无代码改动）

- **原问题**：`_SELECT_RULES` 含 `git_merge` 但 `workflows/` 缺 `git_merge.yaml`，选链后会找不到工作流（结论 AV）。
- **现状**：W4-2 已补 `aiflow/workflows/git_merge.yaml`（selection 数据驱动），8 个节点齐全；`select_workflow(any, "git_merge") == "git_merge"`；runner 无冲突与双 gate 路径均通过。
- **结论**：问题已消解，登记 `TESTING.md` T-5.20。
- **证据**：`pytest tests/unit/test_runner.py -k git_merge -v` → 2 passed；`pytest tests/unit/test_workflow_engine.py -k select_workflow -v` → 7 passed。
- **下一步**：P2-15（移除 `mcu-generic` 虚假支持声明）。

**本轮修改的文件**：`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`（无代码/测试改动）。

## P2-15（2026-11-20，已完成）

- **问题**：`mcu_debug_crash.yaml` 的 selection/requires 广告 `mcu-generic`，但 `init._detect_project_type` 从不产出该类型（结论 BA）——承诺了不存在的能力。
- **修复**：从 `selection.project_types` 与 `requires.project_type` 移除 `mcu-generic`；未识别 MCU 项目应显式配置 profile。
- **测试**：`tests/contract/test_project_type_mapping.py` 新增 1 条（YAML 不含 mcu-generic；`select_workflow("mcu-generic","debug_crash") is None`）。
- **下一步**：P2-13（移除 `ai_suggest` 空壳选项）。

**本轮修改的文件**：`aiflow/workflows/mcu_debug_crash.yaml`、`tests/contract/test_project_type_mapping.py`、`docs/WORKFLOWS.md`、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-13（2026-11-20，已完成）

- **问题**：`conflict_strategy` gate 提供 `ai_suggest`（"看 AI 建议"），但 `apply_strategy` 把它和 `manual` 同等处理，没有任何 AI 建议逻辑——UI 暴露了未实现能力（结论 AQ）。
- **修复（选择移除）**：`gate._ALLOWED_VALUES.conflict_strategy` 去掉 `ai_suggest`；`strategy_gate` 只提供 ours/theirs/manual；`apply_strategy` 仅 `manual` 走人工路径。
- **测试**：`test_gate.py` 参数化改为拒绝 `ai_suggest`；新增 `tests/unit/test_git_merge_nodes.py`（1 条，选项只含可执行策略）。
- **下一步**：P2 其余 6 条（P2-2/3/7/8/11/16），需指挥官再分组。

**本轮修改的文件**：`aiflow/core/gate.py`、`aiflow/nodes/git_merge_nodes.py`、`tests/unit/test_gate.py`、`tests/unit/test_git_merge_nodes.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-2（2026-11-20，已完成）

- **问题**：`summary._STATE_SUMMARIZERS` 用 workflow 名称硬编码渲染器映射；新 workflow 想复用/换摘要必须改 Python（红线 4）。
- **修复**：
  - 三个 workflow YAML 增加 `summary: <renderer-key>`（mcu→debug_crash、qt→qt_debug_crash、git_merge→git_merge）；
  - `summary.py` 改为 `_SUMMARY_RENDERERS`（键由 YAML 引用），`generate_summary` 读 workflow YAML 的 `summary` 选择渲染器，未知/缺失回退 generic；
  - `_SELECT_RULES` 已在 W4-2 外置，无需再改。
- **测试**：`tests/unit/test_summary_externalized.py`（3 条）；`test_summary.py` 改用真实 workflow 名；`test_summarize_node.py` 跟随重命名。
- **下一步**：P2-3（`init` 启发式允许 `profile.scan_hints` 覆盖）。

**本轮修改的文件**：`aiflow/core/summary.py`、`aiflow/workflows/mcu_debug_crash.yaml`、`aiflow/workflows/qt_debug_crash.yaml`、`aiflow/workflows/git_merge.yaml`、`tests/unit/test_summary_externalized.py`（新）、`tests/unit/test_summary.py`、`tests/unit/test_summarize_node.py`、`docs/WORKFLOWS.md`、`DECISIONS.md`、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-3（2026-11-20，已完成）

- **问题**：`init` 的 `_WRITE_HINTS`/`_READONLY_HINTS`/`_detect_project_type` 是硬编码启发式，用户无法按项目布局覆盖（结论 AW）。
- **修复**：启发式保留为默认；新增 `profile.scan_hints` 覆盖：
  - `write_dirs` / `readonly_dirs`：替换默认目录分类；
  - `skip_dirs`：扫描与递归构建标记探测都跳过；
  - `project_type`：强制类型，并在 `gaps` 记录来源；
  - `init --force` 读已有 profile 的 `scan_hints` 并写回新 profile；`brief` 也消费 hints。
- **测试**：`tests/unit/test_init_scan_hints.py`（5 条）；文档 `docs/PROFILES.md` 增加 schema。
- **下一步**：P2 其余 4 条（P2-7/8/11/16），需指挥官再分组。

**本轮修改的文件**：`aiflow/tools/init.py`、`aiflow/tools/brief.py`、`tests/unit/test_init_scan_hints.py`（新）、`docs/PROFILES.md`、`DECISIONS.md`、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-7（2026-11-20，已完成）

- **问题**：`install.sh` 默认 `EXTRAS="core,dev,rag"`，rag 拉 sentence-transformers/PyTorch（~2GB），与 README“默认 core,dev”不符（结论 AZ）。
- **修复**：默认改为 `EXTRAS="core,dev"`；`--with-rag` 显式启用（README 原本已如此描述）。
- **测试**：`tests/contract/test_install_defaults.py`（默认 extras + `bash -n` 语法，2 条）。
- **下一步**：P2-8（`DoctorReport` 增加 `info` 状态）。

**本轮修改的文件**：`install.sh`、`tests/contract/test_install_defaults.py`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-8（2026-11-20，已完成）

- **问题**：`_add_env_profile` 把 `env_timezone` / `env_locale` / `env_shell` / `env_encoding` 标为 `warn`，而 `ok = all(status == "ok")`，正常环境永远报 NEEDS ATTENTION（结论 AY）。
- **修复**：
  - `DoctorReport.ok` 改为 `all(status in ("ok", "info"))`——`info` 只记录环境特征，不参与成功判定；
  - `_add_env_profile` 四个 `env_*` 全部改 `info`；`CheckItem` 状态注释补 `info`；
  - `report.render` 增加 `info → [i]` 符号（对齐 `flutter doctor` 的 `[i]`）。
- **测试**：`tests/unit/test_doctor_info_status.py`（5 条：env_* 为 info、info 不破坏 ok、warn/fail 仍破坏 ok、渲染 `[i]` + OK、to_dict 保留 info）。
- **未做**：`ready.fully_ready` 等其它 `ok` 语义不变。
- **下一步**：P2-11（`collect_evidence` 自动救场信息结构化）。

**本轮修改的文件**：`aiflow/doctor/checks.py`、`aiflow/doctor/report.py`、`tests/unit/test_doctor_info_status.py`（新）、`tests/unit/test_env_adaptation.py`、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-11（2026-11-20，已完成）

- **问题**：`collect_evidence` 在配置串口无数据、自动扫描切到其它串口时，把 `[Aiflow 自动救场: ...]` 拼进 `logs_text`，落入 `service_logs.txt` 并进入 `analyze_crash` 的 LLM 输入（结论 AO）。
- **修复**：
  - `logs_text = auto_text`，日志文件只保留纯硬件输出；
  - 新增 `collect.serial_fallback = {configured_port, active_port, reason}` 结构化字段；未发生切换时为 `None`。
- **测试**：`tests/unit/test_collect_serial_fallback.py`（2 条：救场时日志纯净 + 字段完整；正常读取时字段为 None）。
- **未做**：`verify` 节点（`debug_crash_nodes.py` 约 566 行）仍有同类拼接，不在 P2-11 范围，已记入 `IDEAS.md`。
- **下一步**：P2-16（`install.sh` 的 `PIP_INDEX_URL` 覆盖打印提示）。

**本轮修改的文件**：`aiflow/nodes/debug_crash_nodes.py`、`tests/unit/test_collect_serial_fallback.py`（新）、`IDEAS.md`（新）、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## P2-16（2026-11-20，已完成）

- **问题**：`install.sh` 在 `PIP_INDEX_URL` 未设置时 `export` 华为云镜像，改变用户默认源且无提示（结论 R9-7）。
- **修复**：
  - 删除 `export PIP_INDEX_URL`；镜像/用户源存入本地 `PIP_INDEX`，只通过 `pip install -i "$PIP_INDEX"` 作用于本次安装；
  - 未设置时打印“使用华为云镜像加速；如需默认/私有源，请先 export PIP_INDEX_URL=<url>”；已设置时打印沿用值；
  - usage 的 Environment 段补充 `PIP_INDEX_URL`。
- **测试**：`tests/contract/test_install_pip_index.py`（2 条：未设置时 `-i` 默认镜像且打印提示、脚本无 `export`；用户设置时沿用用户源且不出现 huaweicloud）。
- **未做**：`install.ps1:7` 仍设置 `$env:PIP_INDEX_URL`（同类问题，已记入 `IDEAS.md`，不在 P2-16 范围）。
- **下一步**：P2 最终组完成、质量债清零；下一步由指挥官决定（W6-4 datasheet RAG / 行业故障集 / case 复用，或 `docs/archive/ROADMAP.md` 发展路线）。

**本轮修改的文件**：`install.sh`、`tests/contract/test_install_pip_index.py`（新）、`IDEAS.md`、`ARCHITECTURE.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## W6-4a（2026-11-20，已完成）

- **问题**：`docs/EVIDENCE_AND_RAG.md` §4 承诺 `<workspace>/cases/` 与“相似症状先检索 case file”，但 `aiflow/` 无任何 case 代码，`data/workspaces/` 无 `cases/` 目录。
- **修复**：
  - 新增 `skills/case_file/template.md`（正文模板外置）与 `aiflow/tools/casefile.py`（加载/填充/脱敏/原子写）；
  - 新增 `aiflow case save`：YAML frontmatter（id/title/created_at/project/board/symptom/evidence/tags）+ 模板正文；
  - 写入 `<workspace_dir>/cases/case-<UTC>.md`；自由文本先 `redact()`；`mkstemp` + `os.replace`；项目目录零写入；
  - `--title` / `--symptom` 必填；模板缺失/占位未填显式失败。
- **测试**：`tests/contract/test_case_save.py`（6 条：frontmatter/工具侧无痕、脱敏、必填、模板缺失、无临时文件、CLI）。
- **未做**：`case list/show`（W6-4b）、`case search`（W6-4c）。
- **下一步**：W6-4b（list/show）。

**本轮修改的文件**：`aiflow/tools/casefile.py`（新）、`skills/case_file/template.md`（新）、`aiflow/cli.py`、`tests/contract/test_case_save.py`（新）、`README.md`、`docs/EVIDENCE_AND_RAG.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## W6-4b（2026-11-20，已完成）

- **问题**：case 只能写入，不能列出/查看；“相似症状先检索”仍无入口。
- **修复**：
  - `list_cases`：只读扫描 `<workspace>/cases/*.md`，解析 frontmatter，按 `created_at` 倒序；`--limit`；坏文件跳过并进 `warnings`；目录不存在返回空列表；
  - `show_case`：按 id 返回原文 + metadata；严格 id 白名单 + `resolve()` 父目录校验，拒绝路径穿越；缺失给 `case list` next_action；
  - CLI `aiflow case list/show`，支持 `--json`；人类输出分别按行/原文打印。
- **测试**：`tests/contract/test_case_list_show.py`（7 条：倒序、空/limit、坏文件 warning、show 原文、路径穿越拒绝、缺失 next_actions、CLI）。
- **未做**：`case search`（W6-4c）。
- **下一步**：W6-4c（case search）。

**本轮修改的文件**：`aiflow/tools/casefile.py`、`aiflow/cli.py`、`tests/contract/test_case_list_show.py`（新）、`README.md`、`docs/EVIDENCE_AND_RAG.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## W6-4c（2026-11-20，已完成）

- **问题**：case 没有检索入口，“下次相似症状先检索 case file”无法执行。
- **修复**：
  - `search_cases`：只读扫描 `*.md`，大小写不敏感匹配标题/症状/正文/标签；按命中次数倒序（同分按 created_at 倒序）；`--limit`；无命中返回空列表；坏文件进 `warnings`；空 query 显式失败；
  - 返回 `id/title/created_at/board/score/snippet`，snippet 截取命中前后文并压缩空白；
  - CLI `aiflow case search "<keyword>" [--limit] [--json]`；人类输出 id/score/title + snippet。
- **测试**：`tests/contract/test_case_search.py`（6 条：大小写/正文命中、limit 与排序、空 query、无命中+坏文件、项目零写入、CLI）。
- **未做**：向量/语义检索（按“不默认通用 RAG”保持关键词；case 数量足够后再评估）。
- **下一步**：W6-4 case 复用组完成；后续由指挥官决定（datasheet RAG / 行业故障集，或 `docs/archive/ROADMAP.md` 发展路线）。

**本轮修改的文件**：`aiflow/tools/casefile.py`、`aiflow/cli.py`、`tests/contract/test_case_search.py`（新）、`README.md`、`docs/EVIDENCE_AND_RAG.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。

## S1（2026-11-20，已完成）

- **问题**：verify 节点串口自动救场仍把 `[Aiflow 自动救场: ...]` 拼进日志（与 P2-11 的 collect_evidence 同类），污染 `verify_logs.txt`。
- **修复**：救场时 `text = auto_text`；写入 `verify.serial_fallback = {configured_port, active_port, reason}`；service 仍标记 auto-detected。
- **测试**：`tests/unit/test_verify_serial_fallback.py`（1 条：结构化字段、日志纯净）。
- **未做**：S2 `install.ps1`、S3 `sniff_serial_ports`。
- **下一步**：S2（install.ps1 对齐 install.sh）。

**本轮修改的文件**：`aiflow/nodes/debug_crash_nodes.py`、`tests/unit/test_verify_serial_fallback.py`（新）、`IDEAS.md`、`docs/PROGRESS.md`、`TESTING.md`、`RESUME.md`。

## S2（2026-11-20，已完成）

- **问题**：`install.ps1` 全局设置 `$env:PIP_INDEX_URL`/`$env:PIP_TRUSTED_HOST`，且默认安装 `[core,dev,rag]`（rag ~2GB），与 P2-7 后的 `install.sh`/README 不一致。
- **修复**：
  - 改为读取 `$env:PIP_INDEX_URL`（未设置时本次用华为云镜像）并打印提示；通过 `pip install -i/--trusted-host` 传参，不覆盖全局环境；
  - 默认 `core,dev`；新增 `-WithRag` 显式启用 rag；
  - 同步 README 安装段与 `docs/environment.md` 说明。
- **测试**：`tests/contract/test_install_ps1.py`（3 条静态契约：无全局 env 覆盖、默认 extras + switch、`-i/--trusted-host` + 提示）；本机无 `pwsh`，未做语法执行。
- **未做**：S3 `sniff_serial_ports`。
- **下一步**：S3（sniff 精确超时）。

**本轮修改的文件**：`install.ps1`、`tests/contract/test_install_ps1.py`（新）、`IDEAS.md`、`README.md`、`docs/environment.md`、`docs/PROGRESS.md`、`TESTING.md`、`RESUME.md`。

## S3（2026-11-20，已完成）

- **问题**：`sniff_serial_ports` 仍是固定 `timeout=0.1` 的轮询，短超时（如 0.02s）会被单次 read 拖长（P2-19 只修了 `serial_read`）。
- **修复**：用单调 `deadline`；每次 read 前把 `ser.timeout` 设为 `min(0.1, remaining)`；空读的 sleep 也不超过剩余预算。
- **测试**：`tests/unit/test_sniff_serial_timeout.py`（2 条：read timeout 不超过预算、active_port/text 行为不变）。
- **未做**：无（P2-19 遗留的 sniff 轮询已收口）。
- **下一步**：小缺陷收尾组完成；由指挥官决定（真机验证 / W-5.4 token 基线 / 可选能力）。

**本轮修改的文件**：`aiflow/tools/serial.py`、`tests/unit/test_sniff_serial_timeout.py`（新）、`docs/PROGRESS.md`、`TESTING.md`、`RESUME.md`。

## S4（2026-11-20，已完成）

- **问题**：W-5.4 首次离线回放（`params.local_log_path`）时，`analyze_crash` 仍按 profile 触发 live evidence 矩阵，实际执行了 `gdb` attach 与 `journalctl`（只读、已 detach，无 build/deploy/修改），违背“离线回放”前提。
- **修复**：`params.local_log_path` 存在时 `requests=[]`，不调用 `select_evidence`；写 warning `local_log_path replay: live evidence sources skipped`。
- **测试**：`tests/unit/test_analyze_local_replay.py`（1 条：`select_evidence` 不得被调用、evidence_package.sources 为空、warning 存在）。
- **未做**：W-5.4 重跑。
- **下一步**：重跑 W-5.4（符号索引已建）。

**本轮修改的文件**：`aiflow/nodes/debug_crash_nodes.py`、`tests/unit/test_analyze_local_replay.py`（新）、`docs/PROGRESS.md`、`TESTING.md`、`RESUME.md`。

## W-5.4（2026-11-20，已完成）

- **目标**：建立 D8013 autonomous 回放的 token/调用基线，与 W5-2 只读 evidence 基线对比；W1 历史基线缺失，明示不伪造。
- **执行**：`qt_debug_crash` + `local_log_path`（已有 journal），符号索引已建；任务 `20261120-153843-ee2d38` 到达 `review_diff` gate（未 accept、未 apply/build/deploy）。
- **数据**：
  - **10,113 LLM tokens**（analyze 6,719 + propose 3,394）；ledger 增量 +10,113 tokens / +1 MCP call / +334 output bytes / 0 retries；
  - 检索 10 条、二次定位 5 条、patch 998 字符；
  - 只读基线：4 calls / 14,478B / 0 tokens / 0 retries；
  - run#1（无索引）：failed，7,488 tokens，无 patch。
- **Caveat（必须保留）**：
  - 正在运行的 MCP server 启动于 14:46（S4 提交前），重跑仍加载旧代码 → live `gdb`/`journalctl` 再次被触发（只读、已 detach）；S4 已单测，端到端需重启 server 后验证。
  - gdb 抓到的是 `bash` PID（1120846），不是 `main_application`；**已由 G1 修复**（先 systemd MainPID，fallback pgrep 排除 `$$`/`$PPID`）。
- **S4 端到端复验（2026-11-20，CLI 新进程）**：task `20261120-154728-209d38` → `awaiting_input` at `review_diff`，`evidence_package.sources=[]`，warning `local_log_path replay: live evidence sources skipped`；6,361 tokens（propose 3,055）、retrieved 10；未 accept/apply。
- **下一步**：真机验证（W2/W6-2）或 datasheet/行业集。

**本轮修改的文件**：`TESTING.md`、`docs/EVIDENCE_AND_RAG.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`RESUME.md`、`IDEAS.md`。

## G1（2026-11-20，已完成）

- **问题**：`gdb_attach` / `gdbserver_attach --process` 用 `pgrep -f "<name>" | head -1`，会匹配到执行脚本的 `bash -c "... <name> ..."` 包装进程；W-5.4 回放中 gdb 实际 attach 到 `bash` PID（1120846），不是 `main_application`。
- **修复**：
  - 进程名解析顺序：数字 PID 直用 → `systemctl show -p MainPID --value` → `pgrep -f -- <name> | grep -vx "$$" | grep -vx "$PPID" | head -1`；
  - `debug_gdb` 与 `debug_gdbserver` 同步修复；参数仍经 `shlex.quote`，注入测试保持通过。
- **测试**：`tests/unit/test_debug_gdb.py`、`test_debug_gdbserver.py`、`test_gdb_attach_injection.py`（16 条）。
- **板端复验（2026-11-20）**：`aiflow debug --profile ... --process main_application` → `pid=102028`（MainPID），栈 `winMain/app_init/main`，`[Inferior 1 (process 102028) detached]`；artifact `artifacts/gdbserver-20261120-154714.log`。证明不再 attach 到 bash。
- **未做**：MCP 路径需下次 CC 重启后加载 G1（当前 MCP server 仍是旧进程）。
- **下一步**：由指挥官决定（真机验证 / datasheet / 行业集）。

**本轮修改的文件**：`aiflow/tools/debug_gdb.py`、`aiflow/tools/debug_gdbserver.py`、`tests/unit/test_debug_gdb.py`、`tests/unit/test_debug_gdbserver.py`、`IDEAS.md`、`docs/PROGRESS.md`、`TESTING.md`、`RESUME.md`。

## G8（2026-11-21，已完成）

- **问题**：profile 没有 `deploy` 段时，loader 用 `d_raw.get("adapter", "ssh")` 默认成 `ssh`；`doctor.ready` 误报可 deploy（D86 profile），`aiflow deploy` 还会先派发到 ssh 再报 `deploy.host missing`。
- **修复**：
  - `profile.load`：`deploy` 缺失或空映射 → `adapter == ""`；非空 deploy 段省略 adapter 键 → 仍默认 `ssh`（旧 profile 兼容）。
  - `tools/deploy.deploy`：空 adapter 直接失败并给 next_actions，不再 `or "ssh"` 派发。
- **测试**：`tests/contract/test_profile_no_deploy.py`（5 条）；Windows 全量 **1167 passed + 3 skipped**。
- **真实复验**：D86 profile → doctor `Can run` 不再列 deploy，`Missing: deploy.adapter (jlink / openocd)`；`deploy --no-rebuild` → `no deploy adapter configured` + next_actions。
- **文档**：`TESTING.md` T-5.43 / SB-8 更新；`docs/PROFILES.md` §3.6；`docs/PROGRESS.md`；`RESUME.md` 0.7 标已修。无新增 ADR。

**本轮修改的文件**：`aiflow/core/profile.py`、`aiflow/tools/deploy.py`、`tests/contract/test_profile_no_deploy.py`、`TESTING.md`、`docs/PROFILES.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`RESUME.md`。

## G7（2026-11-21，已完成）

- **问题**：Stage B 第 2 切片发现 `build.adapter: ""`（W4-2 的“无构建闭环”）被 v1 解析默认成 `cmake`；`doctor.ready` 误报可 build，`aiflow build` 实际走 cmake 并报 `no build steps or command`。
- **修复**：
  - `profile._parse_build_config`：显式空串保留为 `""`；只有键缺失或 `null` 才回退 `default_adapter`（旧 v1 兼容 cmake）。
  - `profile._check_build_side`：v1 扁平 build 的空 adapter 是合法 fallback，不再判 error；v2 host/target 侧仍要求显式 adapter。
  - `tools/build.build`：空 adapter 直接失败并给 next_actions，不再 `or "cmake"` 派发。
  - `tools/deploy_ssh._run_build`：空 adapter 抛 `AdapterNotFoundError`，走既有失败路径。
- **测试**：新增 `tests/contract/test_profile_empty_adapter.py`（7 条）；Windows 全量 **1162 passed + 3 skipped**。
- **真实复验**：`upper_pc_sim3` profile → doctor `Can run` 只剩 deploy/measurement；`aiflow build` → `no build adapter configured (profile.build.adapter is empty)` + next_actions。
- **文档**：`TESTING.md` T-5.42；`docs/PROGRESS.md` 测试数；`RESUME.md` 0.6 标已修。无新增 ADR（执行 ADR-026/W4-2 既有决策）。

**本轮修改的文件**：`aiflow/core/profile.py`、`aiflow/tools/build.py`、`aiflow/tools/deploy_ssh.py`、`tests/contract/test_profile_empty_adapter.py`、`TESTING.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`RESUME.md`。

## G6（2026-11-20，已完成）

- **问题**：生产代码 19 个文件、35 处 `subprocess.run(..., text=True)` 依赖平台默认编码。Windows GBK 环境下，工具输出 UTF-8（Git Bash / Linux 工具）会抛 `UnicodeDecodeError`；反过来硬编码 `encoding="utf-8"` 又会把 Keil/UV4/IAR 的 GBK 中文日志打成乱码。
- **修复**：
  - 新增 `aiflow/core/proc.py`：`decode_output`（bytes 按 UTF-8 → GBK → Latin-1 严格回退；`None`→""，`str` 原样透传）+ `run_capture`（bytes 捕获后替换为已解码文本，`input=<str>` 编码 UTF-8）。
  - 19 个文件 35 处迁移到 `run_capture`；超时分支（`run.py`、`debug_gdbserver.py`）改用 `decode_output(e.stdout/e.stderr)`；后台 `Popen` 日志改为二进制写入（原始字节）。
  - 现有 `monkeypatch.setattr(<模块>.subprocess, "run", ...)` 打桩继续生效（所有模块共享同一 `subprocess` 模块对象；替身返回 `str` 时原样透传）。
- **测试**：新增 `tests/contract/test_proc_decode.py`（8 条：UTF-8/GBK 回退、None/str、坏字节不抛、`input` 编码、替身透传）。
- **验收**：Windows 全量 **1155 passed + 3 skipped**（G5 后 1147 + 8）；真实 GBK 字节冒烟 `cmd /c echo 华为云` → 解码为 `华为云`（码点 0x534e/0x3a/0x91）。
- **文档**：`docs/environment.md` 第二部分第 6 条“生产代码子进程输出解码”；`TESTING.md` T-5.41；`DECISIONS.md` ADR-040（并修正 ADR-039 的过期数字）；`docs/PROGRESS.md`；`IDEAS.md` 移除已修项。
- **未做**：Windows 真机工具（UV4/IAR/JLink）的中文日志未逐一回归；逻辑上走同一回退链。

**本轮修改的文件**：`aiflow/core/proc.py`、`aiflow/core/host.py`、`aiflow/doctor/checks.py`、`aiflow/nodes/qt_debug_nodes.py`、`aiflow/tools/{build,build_iar,build_keil,build_ninja,build_platformio,build_qmake,debug_gdbserver,deploy_jlink,deploy_keil,deploy_openocd,deploy_platformio,deploy_ssh,deploy_stlink,git,run,ssh}.py`、`tests/contract/test_proc_decode.py`、`docs/environment.md`、`TESTING.md`、`docs/PROGRESS.md`、`IDEAS.md`、`RESUME.md`。

## G4（2026-11-20，已完成）

- **问题**：Windows 首次全量 6 条失败（Linux 全绿）：`test_jlink_process_group` 用 `monkeypatch.setattr(os, "name", "posix")` 模拟平台，Windows 无 `os.getpgid` 且 `pathlib` 仍生成 `WindowsPath`；`test_profile_company` 硬编码 `/tmp/...` 与 `/` 分隔符。
- **修复**：
  - POSIX-only 两个超时测试加 `@pytest.mark.skipif(os.name != "posix", ...)`；
  - 成功路径去掉平台模拟，`start_new_session` 断言按 `os.name` 分支；
  - company 测试改用 `tmp_path`/`Path`/`resolve()`，不再硬编码 `/tmp` 或分隔符。
- **文档**：`docs/environment.md` 第 5 条“测试可移植性”；`DECISIONS.md` ADR-039；`TESTING.md` T-5.39。
- **验收**：Linux 8 条相关测试通过；Windows 全量应为 **1144 passed + 6 skipped**（无 bash；3 install + 2 POSIX-only + 1 LLM）。
- **下一步**：Windows 重新 pull，基线绿后开 Stage B Python。

**本轮修改的文件**：`tests/unit/test_jlink_process_group.py`、`tests/unit/test_profile_company.py`、`docs/environment.md`、`DECISIONS.md`、`TESTING.md`、`docs/PROGRESS.md`、`RESUME.md`。

## G3（2026-11-20，已完成）

- **问题**：G2 的 `mcp_server.pid_alive` 使用 `os.kill(pid, 0)` 探活；Windows 上这是 `TerminateProcess`，会杀掉目标进程（包括 pytest / MCP server 自己），表现为“用户没操作却 KeyboardInterrupt / 进程消失”。`daemon.py` 此前已为同一坑做过 `OpenProcess + GetExitCodeProcess` 修复。
- **修复**：新增 `aiflow/core/process.py`，`pid_alive` 统一入口（Windows 安全实现，POSIX 才用 os.kill(pid,0)）；`daemon` 与 `mcp_server` 共用；新增回归测试 `test_pid_alive_delegates_to_safe_helper`。
- **文档**：`docs/environment.md` 增加跨平台探活避坑与排查命令；`DECISIONS.md` ADR-038；`TESTING.md` T-5.38。
- **规则**：新增任何进程探活代码只调用 `aiflow.core.process.pid_alive`；`rg "os\.kill\([^,]+, 0\)" aiflow/` 只应命中 `core/process.py` 的 POSIX 分支。
- **下一步**：Windows 重新 pull 后，预期 **1144 passed + 6 skipped**（无 bash），再开 Stage B Python 切片。

**本轮修改的文件**：`aiflow/core/process.py`（新）、`aiflow/daemon.py`、`aiflow/mcp_server.py`、`tests/unit/test_daemon.py`、`tests/contract/test_mcp_stale_detection.py`、`docs/environment.md`、`DECISIONS.md`、`TESTING.md`、`docs/PROGRESS.md`、`RESUME.md`。

## G2（2026-11-20，已完成）

- **问题**：长驻 `aiflow serve` 不会加载新代码（W-5.4 复验中 S4 未生效）。整包热重载不安全，不能假装能做到。
- **修复**：
  - `mcp_server` 启动时对 `aiflow/**/*.py` 计算指纹（相对路径 + mtime + size）；
  - 每次工具返回时对比；变化则追加 `warnings`（`aiflow server stale...`）与 `next_actions`（重启 MCP server/CC）；
  - `run()` 写 `data/serve_status.json`（pid/fingerprint/started_at/namespace），退出清理；`serve --check` 报告运行中 server 的 `stale` 状态；dead pid 显示为 stale status。
- **未做**：自动 hot reload（会丢当前请求/状态，明确不做）。
- **测试**：`tests/contract/test_mcp_stale_detection.py`（7 条：指纹变化、stale warning、fresh 无 warning、状态 roundtrip、缺失状态、pid_alive、serve --check）。
- **生效方式**：当前 MCP server 仍需下次 CC 重启加载 G2；之后若再改 `.py`，工具结果会提示 stale。

**本轮修改的文件**：`aiflow/mcp_server.py`、`aiflow/cli.py`、`tests/contract/test_mcp_stale_detection.py`（新）、`README.md`、`docs/OPERATING_MODEL.md`、`docs/PROGRESS.md`、`TESTING.md`、`RESUME.md`。

## Stage B 首切片：Check_Rk/TestTool（2026-11-20，已完成）

- **目标**：从未接过的真实项目，只加 profile，完成 `brief/doctor → host build → target build → deploy → 运行`。
- **项目**：`/opt/App/Check_Rk/v1/TestTool/TestTool`（Qt Widgets + serialport/network，`TestTool.pro`）。
- **profile**：`data/workspaces/TestTool_ec8cf674/profile.yaml`（工具侧）；host Qt 5.14.2 / target TQ3568 Qt 5.15.4；`deploy.service=testtool`。
- **结果**：
  - host build ✅（`build-host/TestTool`）；target build ✅（`build-target/TestTool`）；
  - SSH deploy ✅（scp `/userdata/TestTool/TestTool`）；`systemd-run --unit=testtool --collect` 启动 transient unit；`service_active=true`；
  - `wmctrl -l` 见窗口 **“产线测试工具”**；新实例无字体警告（`QT_QPA_FONTDIR=/opt/EmbedSky/lib/fonts`）。
- **踩坑（已沉淀 case）**：独立 GUI 用 `nohup/setsid &` 挂 SSH 下启动会让远端 `bash -c` 等后台子进程，deploy 不返回；必须用 `systemd-run` transient unit 真正脱离。case：`case-20261120T081608298950Z`。
- **边界**：只验证构建/部署/进程/窗口；面板按钮、串口、PLC、Wi-Fi 功能未验证。
- **结论**：同一 Qt/qmake 工具链下，“换项目只改 profile”成立；非 Qt 工具链的泛化仍需后续切片。
- **本轮修改的文件（仓库内）**：`docs/PROFILES.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。工具侧：`data/workspaces/TestTool_ec8cf674/{profile.yaml,policy.yaml,cases/...}`。

## Stage B 第 2 切片：upper_pc_sim3（2026-11-21，已完成）

- **目标**：Windows 上的非 Qt 工具链 Python 项目，只加 profile，跑通 `brief → doctor → run --host`。
- **项目**：HC32 Keil 工程的上位机 `upper_pc_sim3`（PyQt5 GUI，串口 + 网关协议 + 节点配置）；原件 `C:\Users\PC\Desktop\wireless led\test\wirelessLed_sim3\tools\upper_pc_sim3`。
- **拷贝**（指挥官确认“只拷源码”）：`E:\aiflow\test\wirelessLed_sim3\tools\upper_pc_sim3`，36 个文件 / 358KB，不含 `build/`（41M）与 `dist/`（37M）；原件未改。
- **profile**：`data/workspaces/upper_pc_sim3_574f4de0/profile.yaml`；`project.type=python`、`build.adapter=""`、`run.host.command` 指向系统 Python 3.14（自带 PyQt5）、`args=["main.py"]`、`cwd="."`。
- **结果**：
  - `brief` ✅ 三栏 + fallback；`inferred.entry=main.py`；unknown：无构建系统/非 git/无 README；
  - `doctor` ✅ profile 加载；唯一 Missing `deploy.host`（Python 上位机不部署，属预期）；cmake/toolchain 警告与本项目无关；
  - `run --host --background` ✅ PID 存活、`Responding=True`、窗口标题 **“车间无线 LED 寻料配置工具”**；验证后 `taskkill /T` 终止；GUI 无 stdout，日志 0 字节；
  - 依赖 ✅ 未装任何包（系统 3.14 已有 PyQt5）；aiflow venv 无 PyQt5 不受影响。
- **发现的契约不一致（已由 G7 修复）**：`profile.py` v1 解析曾把显式 `build.adapter: ""` 回退成 `cmake` → `doctor` 误报可 build；现保留空 adapter，`aiflow build` 明确报 adapter 缺失。详见 §未决问题 0.6。
- **case**：`case-20261121T003956127679Z`（PyQt5 上位机只加 profile 闭环，GUI 证据）；`case search "上位机"` 命中。
- **边界**：只验证启动/进程/窗口；串口联调（COM17/9600）、网关协议、节点网格未验证。
- **本轮修改的文件（仓库内）**：`docs/PROFILES.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。工具侧：`data/workspaces/upper_pc_sim3_574f4de0/{profile.yaml,profile.md,cases/...}`、`E:\aiflow\test\wirelessLed_sim3\`。

## Stage B 第 3 切片：D86（2026-11-21，已完成）

- **目标**：从未接过的 IAR/C 工程，只加 profile，跑通 `brief → doctor → build`（第三切片需不同芯片/工具链/语言）。
- **项目**：`E:\Temp_MJ\D86\V009`（LPC17xx，IAR 工程，双配置 `Flash` / `Debuf_Flash`）。
- **拷贝**（指挥官确认“拷贝后 build”）：`E:\aiflow\test\D86\V009`（不含 `PRJ/Flash`、`PRJ/Debuf_Flash` 生成物，3.9MB）+ 上级共享 `D86/lib`、`D86/Font`；原件未动。
- **profile**：`data/workspaces/V009_fcf000bc/profile.yaml`（v2，`build.target.adapter=iar`、IAR 7.3、`PRJ/D86.ewp`、`config=Flash`）。
- **结果**：
  - `brief` ✅ 识别 `mcu-iar`，`entry=SOURCE/Src/main.c`，`fallback=false`；
  - `doctor` ✅ `Missing: (none)`；
  - `build` ✅ **exit 0，Errors: 0，Warnings: 690**（~26s），产物 `PRJ/Flash/Exe/D86-firmware_V009c.bin`（139,446 B）。
- **踩坑（已沉淀 case）**：工程根实际是 `D86/`，`V009/` 只是版本目录；`.ewp` 的 include 指向上级 `..\..\lib\NXP\...`，只拷 `V009` 会 88 errors（首错 `type.h: cannot open source file "LPC17XX.h"`）。case `case-20261121T005452391582Z`。
- **发现（已由 G8 修复）**：`deploy` 段缺省曾被默认成 `ssh` → doctor 误报可 deploy；现在无 deploy 段即“无部署闭环”（未决 0.7）。
- **边界**：D86 实板未连接；deploy/flash/serial/debug 未验证。
- **本轮修改的文件（仓库内）**：`docs/PROFILES.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`TESTING.md`、`RESUME.md`。工具侧：`data/workspaces/V009_*`、`E:\aiflow\test\D86\`。

## Stage C 设计基线（2026-11-21，已完成文档）

- **目标**：新公司从零到日常，用户只回答选项/物理事实，CC 执行；项目零写入；可离线；角色/分析在 CC skill 层。
- **新增文档**：
  - `docs/PRODUCT_MODEL.md`：四层模型（CC 大脑 / CC skills / aiflow 工具 / 数据知识）、生命周期、能力差距、路线 C1-C6。
  - `docs/PLAYBOOK_NEW_COMPANY.md`：第一个对话（安装/注册/API/重启）、第二个对话（懒初始化/日常）、工具完善、离开。
  - `docs/PORTABLE_DISTRIBUTION.md`：本体包 + Win/Linux 配件包 + RAG 包；离线 wheels + 本地 venv 优先；uninstall；不污染系统。
  - `docs/PROJECT_KNOWLEDGE.md`：knowledge/references/sessions 布局、brief 聚合、检索顺序、脱敏/purge。
  - `docs/CC_SKILLS_AND_ROLES.md`：onboarding/usage/router/roles；角色不是多 Agent；aiflow 只提供证据/工具。
- **关键判断**：
  - 角色/路由属 CC skill 层，不做 aiflow 内部 LLM 节点；不引入多 Agent（ADR-041）。
  - 便携先做离线 wheels + 本地 venv；内嵌 Python 作为后续（ADR-042）。
  - aiflow 默认不配 LLM；evidence 模式永久可用（ADR-043）。
  - 项目初始化懒执行：第二个对话先 `brief/doctor`，无 profile 由 CC 执行 `aiflow init`。
- **未实现（C1-C6）**：onboarding/usage/role skill 文件、MCP profile 自动解析、bundle/uninstall 脚本、knowledge/reference 命令、RAG 离线包/真实 PDF。
- **下一步**：C1/C2（文档/skill + profile 自动解析），再做 C3 打包。

## 下一轮操作

### 第 1 步：接手（只读，不写）

按 `CONVERSATION_RULES.md` R1 六步。重点读：
1. `docs/WHAT_IT_IS.md`（全文）
2. `RESUME.md` 顶部 + §下一轮操作
3. `ARCHITECTURE.md` §2/§3；`CONVERSATION_RULES.md` §零/§一/§三/§四
4. `docs/OPERATING_MODEL.md` + `docs/ROUTE.md`（全文）
5. `docs/PROFILES.md` / `docs/WORKFLOWS.md` / `docs/EVIDENCE_AND_RAG.md`（按任务）

读完一句话总结"这个项目是什么、当前路线是什么、下一步做什么"。

### 第 2 步：sanity check（只报告，不修改）

- 文档是否存在（`README.md` §7 索引）。
- `docs/ROUTE.md` 的 W0-W6 与 `PROGRESS.md` 是否一致。
- 三份真实 profile（D8013/D500/HC32）是否存在、路径是否可达。
- 当前 `git status` 是否干净（文档改动除外）。

报告完停下。

### 第 3 步：确认本轮做哪个 W（R1.6）

**当前断点：Stage C 设计基线完成（5 份文档）；G1-G8、Stage B 三切片、W0-W6 完成；Linux 1169+1 skipped / Windows 1167+3 skipped；C1-C6 待实现。板端 TestTool 已停，D8013 保持停止。**

**建议顺序：Stage B 首切片已完成；下一步可做第 2/3 个 Stage B 项目（最好非 Qt 工具链）、真机验证（W2/W6-2），或 datasheet RAG / 行业故障集。**

- W0-W5：✅ 完成（详见 `docs/ROUTE.md`）。
- W6-1：✅ `aiflow diff`；W6-2：✅ OpenOCD/ST-Link/PlatformIO 薄适配器（mock）；W6-3：✅ 公司数据隔离。
- W6-4：✅ case 复用（save/list/show/search）；datasheet RAG / 行业故障集可选。
- 质量债：P0 12/12、P1 19/19、P2 20/20 全部清零。

### 第 4 步：执行（tool-first）

- 先 `brief`/`doctor`；再 build/run/deploy/logs/debug；再测试；最后才自己查。
- 未知项一次问用户；工具没有的能力，自己查后回填 profile。
- 证据引用；不可逆动作确认；不写公司仓库。
- 每个 W 完成时更新 `RESUME.md`/`PROGRESS.md`/`TESTING.md`。

### 约束

- 旧 P0/P1/P2 是质量债，不是主线；不要用旧 P 编号替代 W 路线。
- 不复制公司项目进 aiflow；profile 指向原路径。
- 不把密码/密钥写进 profile/docs；Windows 后续优先 SSH key。
- 不改公司 `.ewp`/`.uvprojx`/`.gitignore`；需要时先问。
- 不 push，除非指挥官明确批准。

## Windows 交接（2026-11-19）

**结果（Windows 会话）**：
- 全量 **920 passed**（原 917 + 3 个 deploy_jlink 新增测试）。
- 工具侧 profile：`data/workspaces/wirelessLed_c00b24ab/profile.yaml`（Gateway / COM8 / fromelf / base 0x0）。
- `doctor`：无 Missing；Windows GBK 控制台打印 `✓` 会 `UnicodeEncodeError`，需 `PYTHONIOENCODING=utf-8`。
- `build --target`：UV4 **0 Error(s), 0 Warning(s)**，`Objects/build_Gateway.log`。
- `deploy`：发现并修复误判——JLink Commander 不输出 `Verify OK`；改为 `loadfile + VerifyBin`，V9.80 标记 `Verify successful.`。真机 `verify_ok=true`。
- 探针：J-Link S/N 69610500、VTref 3.219V、Cortex-M0 r0p1；烧写前 PC `0x1E90` / LR `0x1E89` / SP `0x200003B8`。
- 串口：**COM17**（CH340），**9600**（固件 `APP_UART_BAUD=9600`）；复位后抓到
  `=== SIM1 GATEWAY ===` / `STATUS: NOT PAIRED (default CH60)` / `RF: CH=60 RX=A0FFFF TX=A00000 AA=off`。
- 无痕残留已清理：`.mcp.json` / `CLAUDE.md` / `.aiflow/` / `.claude/settings.local.json`
  移至工具侧 `data/workspaces/wirelessLed_c00b24ab/cleanup_backup_20261119/`（未删除，可恢复）。
- 测试耗时：920 tests ≈ 103s；最慢 `test_doctor.py::test_local_checks_basic` 13.77s，其余均 ≤3.9s。

**目标**：在 Windows 原生跑 HC32 Keil/JLink/COM。**D500 暂无设备**，本轮不做 D500 真机。

1. Windows 在 `E:\aiflow\aiflow-git` 执行 `git pull origin master`（Linux 侧最新提交会推到内部 bare repo）。
2. `.venv\Scripts\activate`；`pytest -q` 应 **920 passed**。
3. 建 HC32 工具侧 profile：复制 `profiles/templates/hc32l110-v2.yaml` 到
   `data/workspaces/wirelessLed_<hash>/profile.yaml`，按实际 COM 口/路径改。
   - v2 写法：`build.target.exe=UV4.exe`、`project=wirelessLed.uvprojx`、`target_name=Gateway`；
     `build_keil` / `deploy_keil` **同时兼容 v1 `build.keil.*` 与 v2 `build.target.*`**。
4. 真机顺序：
   - `aiflow build --profile <p> --target`（UV4，0 Error(s)）
   - `aiflow deploy --profile <p>`（deploy.adapter=jlink，Verify OK）
   - `aiflow serial --list` / `aiflow serial --port COMx --baudrate 115200`
   - MCU 调试首版用 `debug_jlink`（regs）；完整 JLinkGDBServer 可作为后续
5. 烧写前确认板子/探针；policy 的 `deploy`/`ask` 需 `aiflow policy approve`。
6. `E:\aiflow\test\wirelessLed\.mcp.json` / `CLAUDE.md` 是历史残留，清理前需用户批准。

**不要在 Windows 侧改核心代码**；代码以 Linux master 为准，两边用 git 同步。

---

## Windows 交接（2026-11-20，Stage B Python）

> **已完成（2026-11-21）**：见 §Stage B 第 2 切片：upper_pc_sim3。以下为当时的交接原文，保留备查。

**目标**：Stage B 第 2 个切片——Windows 上的 Python 项目，只加工具侧 profile，跑通 `brief → doctor → run`（build 视 adapter 支持）。
**前置**：Linux 侧最近 commit 未 push；Windows `E:\aiflow\aiflow-git` 可能落后。Stage B 只加 profile，不依赖新核心代码；若要 G2/case，需先批准 push。

1. 打开 CC：`cd E:\aiflow\aiflow-git`；`.venv\Scripts\activate`；`pytest -q` 确认基线（Linux 为 1149 passed + 1 skipped；Windows 无 `bash` 时 3 条 install + 2 条 POSIX-only + 1 条 LLM 自动 skip，应为 **1144 passed + 6 skipped**；有 Git Bash 则为 1147 passed + 3 skipped）。
2. 只读侦察：
   ```powershell
   aiflow brief <项目根目录> --json
   aiflow init <项目根目录>     # 生成工具侧 profile，不在项目目录建 .aiflow
   ```
3. 检查 profile：`project.type` 应为 `python`（或实际类型）；`build.adapter` 可能为空（W4-2：python/node/rust/make 无闭环，`adapter: ""`）。**不要为了“能 build”直接改核心**；先用 fallback：`run --host` / 原语 + CC 分析，记录缺口。
4. 验证：
   ```powershell
   aiflow doctor --profile <p>          # missing/unknown 必须明确
   aiflow run --profile <p> --host      # 或 profile run.host.command
   ```
   失败或无 adapter：按 `docs/OPERATING_MODEL.md` fallback，记录 `IDEAS.md`/case；确需 adapter 时按 `docs/extending.md` 提方案，先报告。
5. 沉淀真实 case（若 Windows 仓库有 W6-4）：`aiflow case save --profile <p> ...`。
6. Windows 注意：`chcp 65001` / `$env:PYTHONIOENCODING="utf-8"`；改依赖前退出 CC（WinError 32）；不写项目 `.gitignore`/`.mcp.json`/`.aiflow`；profile 在工具侧 `data/workspaces/`。

**验收**：brief 三栏 + doctor 无未解释 missing + `run --host` 有真实输出；仅新增 profile/记录，不改核心代码。Stage B MVT 还差第 3 个项目。

---

## 最近两轮摘要
- **2026-11-21 G8**：无 `deploy` 段不再默认 ssh（解析/doctor/deploy 对齐）；T-5.43（5 条）；1167 passed + 3 skipped。
- **2026-11-21 Stage B 第 3 切片**：D86（IAR 7.3 / LPC17xx / C）拷 `V009` + 上级 `lib`/`Font`，只加 profile，brief/doctor/build 闭环（Errors: 0）；case 记录工程根陷阱；发现 0.7（已修）。
- **2026-11-21 G7**：显式 `build.adapter: ""` 不再默认 cmake（解析/校验/doctor/build/deploy 对齐）；T-5.42（7 条）；1162 passed + 3 skipped。
- **2026-11-21 Stage B 第 2 切片**：`upper_pc_sim3`（HC32 上位机，PyQt5）源码拷工具侧，只加 profile，brief/doctor/run 闭环，GUI 窗口证据。
- **2026-11-20 G6**：生产代码子进程解码统一（`core/proc.py`：UTF-8→GBK→Latin-1 回退）；19 文件 35 处迁移；1155 passed + 3 skipped。
- **2026-11-20 G5**：install 测试脚手架显式 `encoding="utf-8"`（Windows GBK 解码崩溃）；Windows 1147 passed + 3 skipped。
- **2026-11-20 G4**：Windows 测试可移植性（POSIX-only skip、tmp_path/Path、平台分支）；6 条失败清零；1149 passed + 1 skipped。
- **2026-11-20 G3**：Windows 进程探活统一 `core.process.pid_alive`（修复 os.kill(pid,0) 回归）；1149 passed + 1 skipped。
- **2026-11-20 Stage B 首切片**：Check_Rk/TestTool 只加 profile 完成 host/target build + deploy + GUI；第一条真实 case。
- **2026-11-20 G2**：MCP 代码指纹 + stale 检测（warning/next_action + serve --check 状态）；7 tests；1148 passed + 1 skipped。
- **2026-11-20 G1 + S4 复验**：板端 PID 102028（MainPID）；S4 离线回放 sources=[] / 6,361 tokens / review gate。
- **2026-11-20 W-5.4**：D8013 autonomous 回放 10,113 tokens / +1 MCP call / 0 retries，到达 review gate（run#1 failed 7,488）；只读基线 4 calls/14,478B/0 tokens。
- **2026-11-20 S4**：local_log_path 回放跳过 live evidence；1 test；1140 passed + 1 skipped。
- **2026-11-20 S3**：sniff_serial_ports 精确 deadline/timeout；2 tests；1139 passed + 1 skipped。**小缺陷收尾组完成。**
- **2026-11-20 S2**：install.ps1 默认 core,dev / `-WithRag` / pip 源不覆盖全局；3 tests；1137 passed + 1 skipped。
- **2026-11-20 S1**：verify 串口救场结构化（日志纯净 + `verify.serial_fallback`）；1 test；1134 passed + 1 skipped。
- **2026-11-20 W6-4c**：case search（关键词/命中排序/limit/warnings）；6 tests；1133 passed + 1 skipped。**W6-4 case 复用组完成。**
- **2026-11-20 W6-4b**：case list/show（倒序/limit/warnings/路径穿越拒绝）；7 tests；1127 passed + 1 skipped。
- **2026-11-20 W6-4a**：case save（模板外置/脱敏/原子写/项目零写入）；6 tests；1120 passed + 1 skipped。
- **2026-11-20 P2-16**：install.sh 不再 export `PIP_INDEX_URL`，改 `pip install -i` + 提示；2 tests；1114 passed + 1 skipped。**P2 20/20 完成，质量债清零。**
- **2026-11-20 P2-11**：collect_evidence 串口救场信息结构化（日志纯净 + `collect.serial_fallback`）；2 tests；1112 passed + 1 skipped。
- **2026-11-20 P2-8**：doctor 增加 `info` 状态（env_* 用 info、不计入 ok、渲染 `[i]`）；5 tests；1110 passed + 1 skipped。
- **2026-11-20 P2-7**：install.sh 默认 `core,dev`（rag 需 `--with-rag`）；2 tests；1105 passed + 1 skipped。
- **2026-11-20 P2-19**：serial_read reader thread + queue（timeout 精确、max_bytes 封顶）；4 tests；1075 passed + 1 skipped。**安全/副作用组完成。**
- **2026-11-20 P2-20**：JLink 超时进程组清理（start_new_session + killpg，失败回退 kill）；4 tests；1071 passed + 1 skipped。
- **2026-11-20 P2-6**：API key 只读 `DEEPSEEK_API_KEY`，不读 CC 配置；7 tests；1067 passed + 1 skipped。
- **2026-11-20 P2-12**：脱敏安全优先（内置密钥先扫原始文本 + alias/custom 后二次扫描）；5 tests；1060 passed + 1 skipped。
- **2026-11-20 P1-18**：classify_symptom 评估集 126 条 + harness；离线基线默认、真实 LLM opt-in（exact 0.873/负面 0.958）；1055 passed + 1 skipped。**P1 清零。**
- **2026-11-20 P1-7**：embedder 模块级单例缓存（失败不缓存、并发只加载一次）；4 tests；1052 passed。
- **2026-11-20 P1-6**：RAG 代码分块改为函数边界（C/C++ 大括号、Python def/class；回退窗口）；12 tests；1048 passed。
- **2026-11-20 W6-2**：OpenOCD/ST-Link/PlatformIO 薄适配器（build/flash；fail-closed 校验；policy 门禁；init 映射 + 3 模板）；1036 tests passed。
- **2026-11-20 W6-3**：`Profile.company` + per-company workspace + `aiflow company show/purge`；995 tests passed。
- **2026-11-20 W6-1**：`aiflow diff` collect bundle 环境对比（versions/profile/evidence + next_actions）；残留清理；985 tests passed。
- **2026-11-20 W5-3**：P1-11 daemon 连续失败上限；P1-19 JLink 降级 warnings；init 生成文档无 `.aiflow` 指引；980 tests passed。**W5 完成。**
- **2026-11-19 W5-2**：MCP workflow 默认 evidence（autonomous 显式）；session ledger + `aiflow ledger`；D8013 只读基线 4 calls/14,478B/0 tokens；974 tests passed。
- **2026-11-19 W5-1**：MCP 收敛到 10 工具；workflow 多路复用；collect 最小证据包；RAG/git/policy 移 CLI；965 tests passed。
- **2026-11-19 W4-4**：`aiflow brief` 三栏（verified/inferred/unknown）+ 无 profile/adapter fallback + 只读；CLI `--json`；953 tests passed。**W4 完成。**
- **2026-11-19 W4-3**：adapter `actions`/`required_fields`/`detect`/`validate` + capability descriptor；core 删除 adapter 字段表；doctor 输出 adapters；947 tests passed。
- **2026-11-19 W4-2**：workflow `selection` 外置（删除 `_SELECT_RULES`）+ `profile_fields_any` 兼容 v1/v2 + init 类型→adapter/workflow 映射契约；939 tests passed。
- **2026-11-19 W4-1**：`validate_profile` 结构契约 + `Profile.unknowns/run_side/debug_target` + D500 IAR v2 模板 + 三项目同 schema 契约测试；931 tests passed。
- **2026-11-19 Windows 真机（HC32）**：UV4 0 Error(s)；JLink `loadfile + VerifyBin`（`Verify successful.`）；串口 COM17/9600 抓到 GATEWAY 启动行；残留移入工具侧备份；920 tests passed。
- **2026-11-19 W3 代码侧**：deploy_keil 烧写前删旧 flash log；W3 其余能力已具备；912 tests passed；真机 Windows pending。
- **2026-11-19 W2 代码侧**：IarBuild（双判据）+ JLink flash（Verify OK）+ doctor IAR 路径检查 + serial CLI；911 tests passed；真机 Windows pending。
- **2026-11-19 W1 收尾**：gdbserver debug + apport core + dmesg CLI；真机 19 线程/符号化栈/寄存器、apport `.crash` + LimitCORE=infinity；897 tests passed。
- **2026-11-19 W1-3**：deploy service 语义（settle/is-active/journal）+ artifact build_dir 解析；真机部署 hash 一致、active；886 tests passed。
- **2026-11-19 W1-2**：`run --host/--target`；host 真实前台/后台验证，target service 逻辑单测；ssh 端口支持；880 tests passed。
- **2026-11-19 W1-1**：`build --host/--target` 双 kit + QMakeAdapter 参数；D8013 host/target 真实构建成功；865 tests passed。
- **2026-11-19 W0 收尾**：Profile v2 兼容加载 + D8013 工具侧 profile/模板 + 4 个安全点 + `doctor` v2/unknown；856 tests passed。
- **2026-11-19 文档重构**：新增 OPERATING_MODEL/ROUTE/PROFILES/WORKFLOWS/EVIDENCE_AND_RAG；重构 ARCHITECTURE；增补 CONVERSATION_RULES §八；更新 CLAUDE 入口。

## 历史
→ `docs/archive/HISTORY.md`（旧轮次、P0/P1 记录、分组表；接手不读）

---

_本文件每轮对话结束前必须更新。不更新的后果是：下一个对话失忆。_

_最后更新：2026-11-21｜Stage C 设计基线（PRODUCT_MODEL/PLAYBOOK/PORTABLE/PROJECT_KNOWLEDGE/CC_SKILLS）；G1-G8、Stage B 三切片完成；Linux 1169+1 / Windows 1167+3。_