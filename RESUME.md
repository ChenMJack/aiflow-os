# RESUME：中断恢复点

> 层级：L2 状态｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-25
> 用途：让下一个对话 5 分钟内知道“现在做到哪、下一步、有什么阻塞”。
> **历史**：旧轮次 → `docs/archive/ROUNDS.md`；P0/P1/P2 批次 → `docs/archive/HISTORY.md`；接手不读。
> **未来待评估**：`docs/FUTURE_BACKLOG.md`（伪需求/未定义/未来方向；到触发条件先读再问）。

---

## 当前任务

**Stage C 产品化（2026-11-25）：C1/C2/C3/C4/C6 完成（含 Windows RAG 真机验收、项目知识库、HC32L110/SI24R1 真实 PDF 离线验收），下一步 C5 按需或真实新公司演练。**
- 设计基线：`docs/PRODUCT_MODEL.md`（四层模型/生命周期/差距/角色）、`docs/PLAYBOOK_NEW_COMPANY.md`（用户操作手册）、`docs/PORTABLE_DISTRIBUTION.md`（便携分发）。
- **C1（已完成）**：`cc_skills/` onboarding/usage/router + architect/developer/qa + manifest + 11 条契约测试。
- **C2（已完成）**：MCP 9 个工具 `profile` 可选，按 cwd 向上解析（嵌套项目取最深，显式 profile 优先）；`aiflow setup --install-cc-skills/--uninstall-cc-skills/--dry-run/--force`；44 条契约测试。
- **C3（已完成，Linux/Windows core+wheels+RAG 实测）**：
  - `scripts/bundle_core.sh/.ps1`、`bundle_wheels.sh/.ps1`、`bundle_meta.py`、`uninstall.sh/.ps1`；
  - `install.sh --offline` 增强（BUNDLE.json 兼容检查、`PIP_CACHE_DIR` 工具侧）；`install.ps1 -Offline`；
  - `aiflow setup --uninstall-mcp` + `cc_skills.unregister_mcp`；
  - 旧 `pack_wheels.sh` / `pack_offline.sh` 改为委托新脚本的兼容 wrapper；
  - **一键产包** `scripts/make_bundle.sh` / `.ps1`：core + 当前平台 wheels + RAG CPU（有模型时）+ `SHA256SUMS` / `DEPLOY.txt`；
  - 55 条契约测试（含 Windows 验收脚本静态测试）；Linux core/wheels 包实跑并通过离线安装自检（10 tools）。
  - **Linux RAG CPU 包（2026-11-24）**：`dist/...-rag-cpu.tar.gz` 1.8G；离线 `install.sh --offline --with-rag` → 10 tools；模型已复制；`torch 2.14.1+cpu`；无 nvidia；`embed_texts` 1024 维 norm=1.0。
  - **Windows core+wheels 真机（2026-11-24）**：`accept_windows.ps1` RESULT: PASS @ e6c8657；pytest 1254 passed + 16 skipped；`install.ps1 -Offline` → 10 tools；uninstall 隔离 profile；真实 `~/.claude.json` 哈希未变。
  - **RAG 打包修复（2026-11-24）**：RAG 包独立 `-rag` / `-rag-cpu` 命名（不再覆盖 core wheels）；`install.sh --with-rag` / `install.ps1 -WithRag` 自动把 `wheels/rag/models/bge-m3` 复制到 `data/models/bge-m3`；`--cpu-torch` 用 CPU 索引+约束，不拉 nvidia/triton。
  - **Windows RAG CPU 包（2026-11-25）**：`dist/aiflow-0.1.0-wheels-windows-x86_64-cp312-rag-cpu.zip` 1.7G；离线 `accept_windows.ps1 -WithRag -TorchVersion 2.14.1` → RESULT: PASS @ `407000a`；`torch 2.14.1+cpu`；无 nvidia/triton；`embed_texts` 1024 维 norm=1.0；模型从 Linux `model.safetensors` 拷入并校验 SHA256；真实 `~/.claude.json` 未变。
  - **Windows 打包/测试修复（2026-11-25）**：新增 `scripts/zip_util.ps1`（`tar.exe`/Zip64 优先，`Compress-Archive` 仅作小包回退），`bundle_wheels.ps1` / `bundle_core.ps1` 改用它；`accept_windows.ps1` 修复 PS 5.1 数组 splatting 与内嵌双引号；`make_bundle.ps1` / `bundle_wheels.ps1` 修复 PS 5.1 引号与命名 splatting（`make_bundle.ps1 -NoRag` / 带 RAG 均已实测）；3 条 Linux-only wheels 测试补 `LINUX_ONLY` 门控（Linux 仍运行）；proc_decode GBK 测试对 Windows `0xC0000005` 重试一次。
  - **RAG 状态**：Linux CPU 包（1.8G）与 Windows RAG CPU 包（1.7G）均已实产并验证。
- **C4（已完成，2026-11-25）**：`aiflow/tools/knowledge.py`（architecture/decision/glossary/session；redact/原子写）、`aiflow/tools/reference.py`（引用登记；默认只记路径，`--copy` 才复制；index 只刷元数据）、CLI `knowledge add/list/search` + `reference add/list/index`、`brief` 聚合 `read_first`；15 条 C4 契约测试；项目目录零写入，company purge 覆盖。
- **C6（已完成，2026-11-25）**：
  - 修复 `embed_query` 缺失：`rag search` 与 `rag search-datasheet` 不再 ImportError；
  - datasheet 索引输出页级统计（total/with_text/without_text/empty_pages/kind/chunks）并写 `datasheet_meta.json`；分块优先在换行/中文句号断开并保留 100 字符 overlap；
  - 纯扫描 PDF → `status=not_implemented` + `ocr_required=true`，不创建表；混合 PDF → `partial` + 空页 warnings；检索对 OCR-only 明确拒绝并给 `next_actions`；
  - 检索改为向量召回 + 确定性关键词重排（`score` hybrid，附 `vector_distance`/`keyword_score`）；
  - 旧 512→1024 维度迁移：代码 manifest v2（model 签名）、表维度不一致自动整表重建；`aiflow rag status` 报告维度/stale/`next_action`；检索维度不匹配给明确重建命令；
  - 真实验收：HC32L110 中文 69 页 + SI24R1 英文 37 页，离线索引 106 页/164 块（CPU 250s），SPI/引脚/NVIC/存储映射/ADC/SPI 命令/RF_CH/CE-CSN 命中；GPIO 寄存器级内容不在该数据手册，作为证据边界记录；本地旧 512 代码索引已实测重建为 1024；
  - 16 条新测试；全量 1228 + 1 skipped。
  - **Windows 复验（2026-11-25，HEAD 7505ecd）**：`accept_windows.ps1 -WithRag` PASS；pytest 1211 + 18 skipped；wirelessLed 的 references 拷入 HC32L110+SI24R1，离线索引 106 页/164 块/1024 维，检索命中与 Linux 一致；`rag status` code 107/1024、datasheet 164/1024。
- C5 角色扩展按需（manager/product 与评估集）。

**本轮修改文件（C6，2026-11-25）**：
- 修改：`aiflow/cognition/rag/embedder.py`（`embed_query`/`model_signature`）、`indexer.py`（页级统计/元数据/分块/OCR 边界/manifest v2/维度迁移）、`retriever.py`（检索入口/OCR 拒绝/关键词重排/维度检查/`rag_status`）、`aiflow/cli.py`（`rag status`）。
- 新增/修改测试：`tests/unit/test_rag_datasheet.py`（15 条）、`tests/unit/test_rag_index_incremental.py`（+1 条迁移测试）。
- 文档：`docs/EVIDENCE_AND_RAG.md` §6.3/§6.6/§10/§11、`docs/ROUTE.md`、`docs/PROGRESS.md`、`docs/PRODUCT_MODEL.md`、`TESTING.md`、`docs/FUTURE_BACKLOG.md`、`DECISIONS.md`（ADR-045）、`README.md`、`cc_skills/usage/SKILL.md`、`RESUME.md`。
- 真实验收产物（tool-side）：`data/workspaces/test-crash-app_0ad5e77e/{references,c6_index.log}`、`data/rag_db/test-crash-app_datasheet/`（106 页/164 块 + `datasheet_meta.json`）、`data/rag_db/test-crash-app/`（代码索引已从 512 迁到 1024）、`data/workspaces/ocr_probe/`（合成扫描 PDF 边界验证）。

**上一轮修改文件（C4，2026-11-25）**：
- 新增：`aiflow/tools/knowledge.py`、`aiflow/tools/reference.py`；`tests/contract/test_knowledge.py`、`test_reference.py`、`test_brief_knowledge.py`。
- 修改：`aiflow/cli.py`（knowledge/reference 命令 + profile 自动解析）、`aiflow/tools/brief.py`（knowledge 摘要 + read_first）。
- 文档：`docs/EVIDENCE_AND_RAG.md` §11、`docs/ROUTE.md`、`docs/PROGRESS.md`、`docs/PRODUCT_MODEL.md`、`TESTING.md`、`docs/FUTURE_BACKLOG.md`、`docs/PLAYBOOK_NEW_COMPANY.md`、`docs/PORTABLE_DISTRIBUTION.md`、`README.md`、`CLAUDE.md`、`cc_skills/usage/SKILL.md`、`RESUME.md`。

**上一轮修改文件（2026-11-25 Windows RAG 收尾）**：
- 新增：`scripts/zip_util.ps1`。
- 修改：`scripts/bundle_wheels.ps1`、`scripts/bundle_core.ps1`、`scripts/accept_windows.ps1`、`tests/contract/test_bundle_wheels.py`、`tests/contract/test_proc_decode.py`。
- 文档：`RESUME.md`、`docs/WINDOWS_ACCEPTANCE.md`、`docs/PORTABLE_DISTRIBUTION.md`、`TESTING.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`docs/PRODUCT_MODEL.md`、`docs/FUTURE_BACKLOG.md`、`DECISIONS.md`、`docs/EVIDENCE_AND_RAG.md`、`docs/environment.md`。

**本轮修改文件（C3）**：
- 新增：`scripts/bundle_meta.py`、`scripts/bundle_core.sh`、`bundle_core.ps1`、`bundle_wheels.sh`、`bundle_wheels.ps1`、`make_bundle.sh`、`make_bundle.ps1`、`uninstall.sh`、`uninstall.ps1`、`accept_windows.ps1`；`docs/WINDOWS_ACCEPTANCE.md`；`tests/contract/test_bundle_meta.py`、`test_bundle_core.py`、`test_bundle_wheels.py`、`test_install_offline.py`、`test_uninstall.py`、`test_setup_uninstall_mcp.py`、`test_windows_acceptance.py`、`test_make_bundle.py`。
- 修改：`install.sh`（离线元数据/缓存/`--wheels`/`--skip-bundle-check`）、`install.ps1`（`-Offline`/`-Wheels`/`-SkipBundleCheck`）、`aiflow/tools/cc_skills.py`（`unregister_mcp`）、`aiflow/cli.py`（`setup --uninstall-mcp`）、`scripts/pack_wheels.sh` / `pack_offline.sh`（DEPRECATED wrapper）、`cc_skills/onboarding/SKILL.md`。
- **Windows 验收修复（2026-11-24）**：`accept_windows.ps1` / `bundle_wheels.ps1` 的 PS 5.1 版本探测、`-FromDir` 传参、空 `--pip-version`、`-Extras` 数组归一；`bundle_core.sh` / `bundle_wheels.sh` sidecar 去 Git Bash binary-mode `*`；C3 测试按平台分支；新增 PS 5.1 回归测试。
- **RAG 打包修复（2026-11-24）**：`bundle_wheels.sh/.ps1` 的 RAG 包独立 `-rag` / `-rag-cpu` 命名（不覆盖 core）；`install.sh/.ps1` 把 `wheels/rag/models/bge-m3` 复制到 `data/models/bge-m3`；`--cpu-torch` 用 CPU 索引+约束，不拉 nvidia/triton；新增 5 条测试。
- 文档同步：`README.md`、`docs/PORTABLE_DISTRIBUTION.md`、`docs/PLAYBOOK_NEW_COMPANY.md`、`docs/ROUTE.md`、`docs/PROGRESS.md`、`docs/PRODUCT_MODEL.md`、`TESTING.md`、`docs/FUTURE_BACKLOG.md`、`DECISIONS.md`（ADR-042 实现状态）、`RESUME.md`。
- 产物（`dist/`，已被 .gitignore 忽略，不入库）：Linux `aiflow-0.1.0-core.tar.gz`（约 0.7MB）、`aiflow-0.1.0-wheels-linux-x86_64-cp310.tar.gz`（17MB/43 wheels）；Windows `aiflow-0.1.0-core.zip`（约 0.9MB）、`aiflow-0.1.0-wheels-windows-x86_64-cp312.zip`（约 22.6MB/43 wheels）+ 各自 `.sha256`。

## 本轮完成（2026-11-25，真实项目演练）

真实 Qt 工程 `/opt/App/Face_app/0_testcam/test_camera_qt` 演练 Phase 1-2；项目零写入。**结果（全部通过）**：
1. **零写入**：项目 6 文件路径/大小/mtime 哈希 `a4816a6f...` 前后一致，无 `build/`；`pip.conf` mtime 未变。
2. **brief/init**：无 profile brief 识别 `qt-qmake` 并给出 init 命令；`aiflow init` 生成工具侧 `data/workspaces/test_camera_qt_1a275219/profile.yaml`（v1），未写项目。
3. **profile/doctor/build**：手填 v2 host kit（`/usr/bin/qmake`、`test_camera_qt.pro`、`linux-g++`、工具侧 `build-host`）；doctor can_run build/deploy、missing deploy.host/target_dir、unknown 5 项；`build --host` exit 0，产物 47,040 B ELF。
4. **knowledge/reference**：4 条 knowledge + 2 本 PDF（默认只记路径，`2/2 rag_eligible`）；`brief read_first` 聚合 knowledge/references/session。
5. **RAG**：代码 3 文件/5 块/1024 维；datasheet 2 PDF/106 页/164 块/1024 维；`SPI` 命中 HC32 p11+SI24R1 p17/36，`Si24R1 CE pin` 命中 SI24R1 p7。
6. **缺口**：3 条记 `IDEAS.md`（doctor `rag_model` 路径误报；init v1 致 doctor 误报交叉编译器；datasheet 泛化中文 query 跨手册偏置），未擅自修。

**追加（IDEAS #1/#2 已修 + 文档清理）**：① doctor `rag_model` 改为工具侧 `data/models/bge-m3` 优先、`~/.aiflow/models` 回退；② qt-qmake 的 `init` 生成 v2 `build.host`（qmake/唯一 .pro/工具侧 build-dir），多个/缺失 .pro 或 qmake 不在 PATH 时写 gaps；各 +2 契约测试；全量 **1232 passed + 1 skipped**。文档清理：TESTING 旧计数 1212→1232、头/脚日期、`skills/<name>/prompt.md`→`cc_skills/`+`skills/`（WHAT_IT_IS/ARCHITECTURE §2/CONVERSATION_RULES §零，指挥官批准）。

**本轮修改文件**：`RESUME.md`、`IDEAS.md`、`README.md`、`ARCHITECTURE.md`、`CONVERSATION_RULES.md`、`TESTING.md`、`docs/WHAT_IT_IS.md`、`docs/WORKFLOWS.md`、`docs/FUTURE_BACKLOG.md`、`docs/PROGRESS.md`、`docs/ROUTE.md`、`docs/PRODUCT_MODEL.md`、`docs/PLAYBOOK_NEW_COMPANY.md`、`docs/PROFILES.md`；代码 `aiflow/doctor/checks.py`、`aiflow/tools/init.py`；测试 `tests/unit/test_doctor_rag_model.py`、`tests/unit/test_init_qmake_v2.py`。工具侧新增 `data/workspaces/test_camera_qt_1a275219/`、`test_camera_qt_initcheck/` 与 `data/rag_db/test_camera_qt{,_datasheet}/`。

## 基线

- Linux：`pytest -q` → **1232 passed + 1 skipped**（2026-11-25 C6 后 +4：doctor 2 + init 2；C4 +15、C6 +16；内部 LLM 退役删减 81 条）；`-m "not slow"` → **1225 + 1 skipped / 7 deselected**（约 26s）；全量约 34s。
- Windows：`pytest -q` → **1211 passed + 18 skipped**（2026-11-25，HEAD 7505ecd；C4/C6/LLM 退役后；Linux-only 正确 skip）。
- `git status --porcelain`：C6 提交后为空；`origin/master` = HEAD（推送后）。
- **MCP**：C6 未改 MCP 工具面；运行中 server 仍是旧进程，重启 CC 后生效。

## 断点

- P0/P1/P2 全清零；W0-W6、Stage B 三切片、W-5.4、S1-S4、G1-G8 完成。
- Stage C **C1/C2/C3/C4/C6 已实现**；C5 按需（manager/product 与评估集）。
- **真实项目演练（2026-11-25）**：`test_camera_qt` 全链路（brief/init/doctor/host build/knowledge/reference/RAG）通过，项目零写入；3 个缺口记 `IDEAS.md`，其中 #1/#2 已修（+4 测试，全量 1232）。
- C3 收尾完成：Linux/Windows core+wheels+RAG 均已实产并验收；Windows RAG PASS @ `407000a`。
- C4 完成：knowledge/reference 命令 + brief read_first；15 条契约测试。
- C6 完成：datasheet 页级统计/元数据、OCR 边界、hybrid 检索；HC32L110+SI24R1 离线真实验收；16 条测试；1228+1。
- **内部 LLM 退役（2026-11-25）**：删除 `core/llm.py`、`tools/vision.py`、LLM 节点与 prompts；debug workflows 改为 evidence-only；移除 `openai` core 依赖。
- W2 D500 无设备；D86 只验证 build，flash/debug/serial 未验证。
- TestTool / D8013 板端均已停止。

## 环境

- **主机/VM**：Ubuntu 22.04，`192.168.31.178`（静态；旧 `192.168.31.66` / `192.168.31.220`）；`/opt/App` 真实项目。
- **RK3568**：`192.168.31.172`，root 免密；`main_application.service`；gdb/gdbserver 9.2；apport core。
- **Windows**：`192.168.31.56`（DESKTOP-EHH195D）；IAR 7.3/9.2、Keil UV4 5.41、JLink V9.80；项目 `E:\Temp_MJ\D500\main\V218`、`E:\aiflow\test\wirelessLed`。
- **真实 profile**：D8013、TestTool、upper_pc_sim3、D86（工具侧 `data/workspaces/`）；D500 模板就绪，无设备。
- **磁盘**：`/` 约 88G，已用 50G，剩 **约 34G**（2026-11-24 清理后）；`.venv` 1.8G（CPU torch，无 nvidia/triton）、`data/models` 2.3G、`dist` 1.8G。Linux RAG CPU 包已产（1.8G）；Windows 侧 `dist/` 已产 core 0.95M + wheels 22M + RAG 1.7G（2026-11-25）。

## 未决问题

0. **IAR 版本**：D500 用 IAR 7.3；9.2 缺 `core_cmFunc.h`。`build_iar` 必须由 profile 显式指定 exe。
0.1 **core dump**：目标板 apport/`LimitCORE=infinity`；优先 `/var/crash` + gdbserver；不擅自改公司设备。
0.2 **无痕残留**：已清理；`E:\aiflow\test` 无 `.mcp.json`/`CLAUDE.md`/`settings.local.json`。
0.3 **质量债**：P0 12/12、P1 19/19、P2 20/20 清零。
0.4 **工具面/内部 LLM**：MCP 10 工具；evidence 默认；G2 stale 检测；内部 LLM 已退役（2026-11-25），aiflow 不调用 API。
0.5 **D8013 target qmake 不支持 `-sysroot`**：由 kit mkspec/QT_SYSROOT 注入（ADR-019）。
0.6 **G7**：显式空 `build.adapter` 不再默认 cmake（T-5.42）。
0.7 **G8**：无 `deploy` 段不再默认 ssh（T-5.43）。
0.8 **同步**：`origin/master` = HEAD（已推送；功能分支已合并删除）；VM 地址 `.178`；Windows 的提交已在 Linux 仓库。
0.9 **测试基线**：Linux **1232 passed + 1 skipped**（+4：doctor 2 + init 2）；Windows **1211 passed + 18 skipped**（2026-11-25，HEAD 7505ecd；本次 +4 未在 Windows 复跑；3 条 Linux-only 已正确 skip）；`test_graphs_git_merge_shim_removed` 已修复。
0.10 **C3 收尾**：Windows core+wheels PASS @ e6c8657、RAG PASS @ 407000a；Linux RAG CPU 1.8G + Windows RAG CPU 1.7G 均已实产并验证。
0.11 **磁盘/环境**：`/` 剩约 34G；`.venv` 已从 CUDA torch 换成 `torch 2.14.1+cpu`，删除 nvidia/triton（6.2G→1.8G）；embed 1024 维正常。
0.12 **C4**：knowledge add/list/search + reference add/list/index + brief read_first；15 条契约测试；全量 1212 + 1 skipped。

## 下一轮操作

### 第 1 步：接手（只读）
1. `docs/WHAT_IT_IS.md`（含终局验收摘要）
2. `RESUME.md` 本文
3. `ARCHITECTURE.md` §2/§3；`CONVERSATION_RULES.md` §零/§一/§三/§四/§八
4. `docs/PRODUCT_MODEL.md`、`docs/PLAYBOOK_NEW_COMPANY.md`、`docs/ROUTE.md`、`docs/PORTABLE_DISTRIBUTION.md`
5. `docs/FUTURE_BACKLOG.md`（有角色/知识/RAG/打包新需求时必读）

### 第 2 步：C4 已完成
- **Windows 真机**：✅ 2026-11-24 core+wheels 通过（`RESULT: PASS` @ e6c8657）；✅ 2026-11-25 RAG 通过（`RESULT: PASS` @ 407000a；pytest 1261 + 19 skipped；`torch 2.14.1+cpu`；`embedding_dim 1024`）；✅ 2026-11-25 C6 复验通过（`RESULT: PASS` @ 7505ecd；pytest 1211 + 18 skipped；wirelessLed 2 PDF 106 页/164 块/1024 维）。复跑入口 `.\scripts\accept_windows.ps1`；RAG 加 `-WithRag -TorchVersion 2.14.1`；无网用 `-WheelsDir <dir>`（仅 core），快速验证用 `-SkipTests`，保留临时目录用 `-KeepTemp`。
- **C4 状态**：knowledge/reference/brief 已落；C4 契约 15 条；项目目录零写入；company purge 覆盖。
- **RAG 包**：Linux CPU 1.8G、Windows RAG CPU 1.7G，均已实产并离线安装验证。Windows 需先把 bge-m3 放到 `data\models\bge-m3`；`bundle_wheels.ps1` 现在用 `scripts/zip_util.ps1`（tar.exe/Zip64）处理 >2GB 包。
- 文档已回填：`PORTABLE_DISTRIBUTION.md` §9/§10、`WINDOWS_ACCEPTANCE.md`、`EVIDENCE_AND_RAG.md` §6.5、`TESTING`/`PROGRESS`/`ROUTE`、`RESUME`。

### 第 3 步：C6 / 真实项目演练已完成；C5 按需
- **C6（已完成，2026-11-25）**：HC32L110/SI24R1 离线索引+检索通过；扫描/混合 PDF 边界明确；OCR 不做（ADR-045）；旧 512→1024 索引用 `aiflow rag status` 检查、`rag index`/`rag index-datasheet` 重建。复跑见 `EVIDENCE_AND_RAG.md` §6.6。
- **真实项目演练（已完成，2026-11-25）**：`/opt/App/Face_app/0_testcam/test_camera_qt`；brief（无 profile）→ init（工具侧 v1）→ 手填 v2 host kit → doctor → host build 0 → knowledge/reference → brief read_first → 代码 RAG（3 文件/5 块）→ datasheet RAG（2 PDF/106 页/164 块/1024 维）；项目 6 文件哈希前后一致，`pip.conf` mtime 未变；仓库仅 `RESUME.md`/`IDEAS.md` 改动。
- **C5（按需）**：manager/product 角色 + 评估集；只有真实管理/产品任务时才做。
- **下一步建议**：`IDEAS.md` #3 仅观察（datasheet 检索偏置）；可在另一个真实项目上继续 Phase 3-4 演练；C5 等真实管理/产品任务。

### 约束
- 不把角色做成 aiflow 内部 LLM 节点；不引入多 Agent。
- 不自动写知识/会话；默认 opt-in + redact。
- 不承诺零 pip；内嵌 Python 等触发条件。
- 不扩 workflow DSL；确定性调试继续走 YAML。
- 不可逆动作先确认；公司项目零写入。

## Windows 交接（摘要）

- 仓库 `E:\aiflow\aiflow-git`；`.venv\Scripts\activate`；`chcp 65001`；`PYTHONIOENCODING=utf-8`。
- 打开 CC 后读 `PLAYBOOK_NEW_COMPANY.md`；第二个对话第一句“用 aiflow 初始化这个项目”。
- 只加 profile；Python 无 build adapter 时用 `run --host` + fallback，不改核心。
- C3 Windows 脚本：`scripts\bundle_wheels.ps1`、`scripts\bundle_core.ps1`、`scripts\uninstall.ps1`、`scripts\accept_windows.ps1`、`scripts\zip_util.ps1`；runbook `docs/WINDOWS_ACCEPTANCE.md`。2026-11-24 core+wheels PASS @ e6c8657；2026-11-25 RAG PASS @ 407000a（torch 2.14.1+cpu / embed 1024）。PS 5.1 参数已显式传递、内嵌双引号已避开；>2GB 归档走 `zip_util.ps1`（tar.exe）。
- **C6 后 Windows 旧索引迁移**：先 `aiflow rag status <profile>`；`code` stale → `aiflow rag index <profile>`（自动整表重建）；`datasheet` stale → `aiflow rag index-datasheet <profile> --path <refs>`；没有旧索引则无需处理。Windows `pytest -q` 需在拉取 LLM 退役 + C6 后重跑（预计新增 16 条，Linux 基线 1228 + 1 skipped）。
- 详细历史见 `docs/archive/ROUNDS.md` 的 Windows 交接节。

## 最近几轮摘要

- **2026-11-25 真实项目演练**：`/opt/App/Face_app/0_testcam/test_camera_qt` 走通 brief（无 profile）→ init → 填 v2 host kit → doctor → host build（exit 0）→ knowledge/reference → brief read_first → 代码 RAG（3 文件/5 块/1024 维）→ datasheet RAG（HC32L110+SI24R1 106 页/164 块/1024 维，SPI/CE 命中）；项目 6 文件哈希前后一致、`pip.conf` mtime 未变；发现 3 个缺口（`IDEAS.md` #1-#3），其中 #1（doctor `rag_model` 路径）、#2（init v1→v2 host 骨架）已修并各 +2 测试，全量 1232 + 1 skipped。
- **2026-11-25 C6 Windows 复验**：`accept_windows.ps1 -WithRag` PASS @ 7505ecd；pytest 1211 + 18 skipped；wirelessLed 的 references 拷入 HC32L110+SI24R1，离线索引 106 页/164 块/1024 维，检索命中与 Linux 一致。
- **2026-11-25 C6**：修复 `embed_query`；datasheet 页级统计/`datasheet_meta.json`/分块 overlap；扫描→`not_implemented`+`ocr_required`、混合→`partial`；检索向量+关键词重排；旧 512→1024 迁移（manifest v2/`rag status`/自动重建）；HC32L110+SI24R1 离线 106 页/164 块真实验收；16 条测试；全量 1228 + 1 skipped。
- **2026-11-25 C4**：`knowledge add/list/search`（architecture/decision/glossary/session）、`reference add/list/index`（默认只记路径，`--copy` 才复制；index 只刷元数据）、`brief` 聚合 `read_first`；15 条契约测试；全量 1212 + 1 skipped；项目零写入，company purge 覆盖。
- **2026-11-25 Windows RAG 收尾**：Windows RAG CPU 包 1.7G（SHA256 `b7b88a24...`）；`accept_windows.ps1 -WithRag` PASS @ 407000a；torch 2.14.1+cpu；embed 1024；新增 `scripts/zip_util.ps1`（tar.exe/Zip64），修 `accept_windows.ps1` 的 PS 5.1 switch/引号问题；pytest 1261 + 19 skipped；Linux 代码/`.sh` 未改。
- **2026-11-24 C3**：便携 bundle（core/wheels + metadata + SHA256 + 临时 venv 离线自检）、`install.sh --offline` 增强、`install.ps1 -Offline`、`setup --uninstall-mcp`、`scripts/uninstall.sh/.ps1`（默认 dry-run + 工具目录守卫）；55 条契约测试（含 RAG 命名/模型复制/CPU torch/pigz）；Linux 包实测 10 tools；`pytest` 1278 + 2 skipped；Linux RAG CPU 包实产并验证（1.8G），Windows RAG 后续于 2026-11-25 完成。**Windows 真机 `accept_windows.ps1` PASS @ e6c8657，1254 passed + 16 skipped**。
- **2026-11-24 C2**：MCP 9 工具 profile 可选/按 cwd 向上解析（嵌套取最深）；`setup --install-cc-skills`（manifest + sha256 + dry-run/force/uninstall + 保留 `~/.claude.json` 权限）；44 条契约测试；Linux 1224 + 1 skipped。

## 历史

- `docs/archive/ROUNDS.md`：2026-11-24 前完整 RESUME 快照。
- `docs/archive/PROGRESS_2026-11-24.md`：旧 PROGRESS 快照。
- `docs/archive/HISTORY.md`：P0/P1/P2 批次/历史轮次。
- `docs/archive/AUDIT.md`：历史审计（按编号查）。
- `docs/archive/ROADMAP.md`：长期愿景（不是当前路线）。

---

_本文件每轮对话结束前必须更新。_

_最后更新：2026-11-25｜真实项目演练完成（test_camera_qt，项目零写入）；IDEAS #1/#2 已修，各 +2 测试，全量 1232 + 1 skipped；文档清理完成（TESTING 计数、头/脚日期、skills prompt 引用→cc_skills/skills）；下一步 IDEAS #3/#4 观察或继续 Phase 3-4/C5。_