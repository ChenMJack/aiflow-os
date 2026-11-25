# RESUME：中断恢复点

> 层级：L2 状态｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-24
> 用途：让下一个对话 5 分钟内知道“现在做到哪、下一步、有什么阻塞”。
> **历史**：旧轮次 → `docs/archive/ROUNDS.md`；P0/P1/P2 批次 → `docs/archive/HISTORY.md`；接手不读。
> **未来待评估**：`docs/FUTURE_BACKLOG.md`（伪需求/未定义/未来方向；到触发条件先读再问）。

---

## 当前任务

**Stage C 产品化（2026-11-25）：C1/C2/C3 完成（含 Windows RAG 真机验收），下一步 C4-C6 按触发条件。**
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
- C4 项目知识、C5 角色扩展、C6 RAG 离线/OCR 先不做，等 `FUTURE_BACKLOG` 触发条件。

**本轮修改文件（2026-11-25 Windows RAG 收尾）**：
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

## 基线

- Linux：`pytest -q` → **1278 passed + 2 skipped**（2026-11-24 C3 后复验；本轮仅 Windows 侧脚本/测试门控，Linux 代码与 `.sh` 未改）。
- Windows：`pytest -q` → **1261 passed + 19 skipped**（2026-11-25；Git Bash 可见；3 条 Linux-only wheels 测试已正确 skip；proc_decode 偶发已加一次重试）。bash 不可见时 **1243 passed + 37 skipped**。
- `git status --porcelain`：为空；验收 HEAD = `407000a`（基线 `359df9b` + 2 个本地修复提交）；已推送 `master`（含本文档提交）。
- **MCP**：运行中 server（pid 288000，2026-11-24 启动）在 C3 代码改动后 `aiflow serve --check` 显示 **stale=True**；新对话前先重启 CC / `/mcp` 重连。

## 断点

- P0/P1/P2 全清零；W0-W6、Stage B 三切片、W-5.4、S1-S4、G1-G8 完成。
- Stage C **C1/C2/C3 已实现**；C4-C6 待实现（C4 知识库、C5 扩展角色、C6 RAG 离线）。
- C3 收尾完成：Linux/Windows core+wheels+RAG 均已实产并验收；Windows RAG PASS @ `407000a`。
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
0.4 **工具面/内部 DS**：MCP 10 工具；evidence 默认；W-5.4 基线已记录；G2 stale 检测；aiflow 默认不配 LLM。
0.5 **D8013 target qmake 不支持 `-sysroot`**：由 kit mkspec/QT_SYSROOT 注入（ADR-019）。
0.6 **G7**：显式空 `build.adapter` 不再默认 cmake（T-5.42）。
0.7 **G8**：无 `deploy` 段不再默认 ssh（T-5.43）。
0.8 **同步**：`origin/master` = HEAD（已推送；功能分支已合并删除）；VM 地址 `.178`；Windows 的提交已在 Linux 仓库。
0.9 **测试基线**：Linux **1278 passed + 2 skipped**；Windows **1261 passed + 19 skipped**（2026-11-25；3 条 Linux-only 已正确 skip；proc_decode 偶发已加一次重试）；`test_graphs_git_merge_shim_removed` 已修复。
0.10 **C3 收尾**：Windows core+wheels PASS @ e6c8657、RAG PASS @ 407000a；Linux RAG CPU 1.8G + Windows RAG CPU 1.7G 均已实产并验证。
0.11 **磁盘/环境**：`/` 剩约 34G；`.venv` 已从 CUDA torch 换成 `torch 2.14.1+cpu`，删除 nvidia/triton（6.2G→1.8G）；全量 1278 + 2 skipped，embed 1024 维正常。

## 下一轮操作

### 第 1 步：接手（只读）
1. `docs/WHAT_IT_IS.md`（含终局验收摘要）
2. `RESUME.md` 本文
3. `ARCHITECTURE.md` §2/§3；`CONVERSATION_RULES.md` §零/§一/§三/§四/§八
4. `docs/PRODUCT_MODEL.md`、`docs/PLAYBOOK_NEW_COMPANY.md`、`docs/ROUTE.md`、`docs/PORTABLE_DISTRIBUTION.md`
5. `docs/FUTURE_BACKLOG.md`（有角色/知识/RAG/打包新需求时必读）

### 第 2 步：C3 收尾
- **Windows 真机**：✅ 2026-11-24 core+wheels 通过（`RESULT: PASS` @ e6c8657）；✅ 2026-11-25 RAG 通过（`RESULT: PASS` @ 407000a；pytest 1261 + 19 skipped；`torch 2.14.1+cpu`；`embedding_dim 1024`）。复跑入口 `.\scripts\accept_windows.ps1`；RAG 加 `-WithRag -TorchVersion 2.14.1`；无网用 `-WheelsDir <dir>`（仅 core），快速验证用 `-SkipTests`，保留临时目录用 `-KeepTemp`。
- **RAG 包**：Linux CPU 1.8G、Windows RAG CPU 1.7G，均已实产并离线安装验证。Windows 需先把 bge-m3 放到 `data\models\bge-m3`；`bundle_wheels.ps1` 现在用 `scripts/zip_util.ps1`（tar.exe/Zip64）处理 >2GB 包。
- 文档已回填：`PORTABLE_DISTRIBUTION.md` §9/§10、`WINDOWS_ACCEPTANCE.md`、`EVIDENCE_AND_RAG.md` §6.5、`TESTING`/`PROGRESS`/`ROUTE`、`RESUME`。

### 第 3 步：C4-C6（等触发）
- 项目知识库、manager/product 角色、RAG 离线/OCR 按 `FUTURE_BACKLOG` 的触发条件再评估。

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
- 详细历史见 `docs/archive/ROUNDS.md` 的 Windows 交接节。

## 最近几轮摘要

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

_最后更新：2026-11-25｜C3 收尾完成（Linux/Windows core+wheels+RAG；Windows RAG `accept_windows.ps1 -WithRag` PASS @ 407000a，torch 2.14.1+cpu，embed 1024）；下一步 C4-C6 按触发条件。_