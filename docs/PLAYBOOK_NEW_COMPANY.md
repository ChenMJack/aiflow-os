# 新公司使用手册（从准备到离开）

> 层级：L2 操作｜状态：🚧 设计基线｜必读：用户首次使用｜最后更新：2026-11-24
> 上位：`docs/PRODUCT_MODEL.md`、`docs/PORTABLE_DISTRIBUTION.md`、`docs/EVIDENCE_AND_RAG.md`、`docs/FUTURE_BACKLOG.md`。
> 目标：**用户不敲命令**；CC 给选项、执行、验证；公司项目全程不知道 aiflow 存在。

---

## 0. 你要准备的三样东西

| 包 | 内容 | 放哪 |
|---|---|---|
| **本体包** | aiflow 源码 + 文档 + 模板 + 安装/卸载脚本 | GitHub/Gitee 私有仓库、U 盘、云盘 |
| **Windows 配件包** | Windows wheels + 可选内嵌 Python + RAG 模型 | U 盘/云盘（离线）；或在线安装 |
| **Linux 配件包** | Linux wheels + 可选内嵌 Python + RAG 模型 | U 盘/云盘（离线）；或在线安装 |

- 本体包小；配件包按需（core 小、RAG 大）。
- Windows/Linux 配件包不能混用。
- **一键产包**：Linux `./scripts/make_bundle.sh --out dist`；Windows `.\scripts\make_bundle.ps1 -Out dist`（core + 当前平台 wheels + RAG CPU；有 `data/models/bge-m3` 时）。详见 `docs/PORTABLE_DISTRIBUTION.md` §4.0。
- 工具更新后：先在开发机跑测试 → 重新打包配件 → push 本体/上传包 → 新公司可用同一流程。

---

## 1. 第一个对话：工具准备（aiflow 仓库）

打开 aiflow 仓库，CC 应读取本文件/`docs/PRODUCT_MODEL.md`，按下面顺序问选项并执行。

### 1.1 检查
- OS / 架构 / Python / git / 磁盘（RAG 需要约 4-6GB 余量）。
- 是否已有 `.venv`、`wheels/`、`data/models/bge-m3`。

### 1.2 安装方式（CC 问，用户选）
- **本体**：core / core+dev。
- **RAG**：要 / 不要（默认不要）。
- **网络**：在线 / 离线。
  - 在线：`./install.sh` 或 `.\install.ps1`（RAG：`--with-rag` / `-WithRag`）。
  - 离线：Linux `./install.sh --offline`；Windows `.\install.ps1 -Offline`（脚本已实现；真机验收入口 `scripts/accept_windows.ps1`，见 `docs/WINDOWS_ACCEPTANCE.md`）。配件包由 `scripts/bundle_wheels.sh` / `.ps1` 生成，解压到 `wheels/`。
- 镜像：默认华为云；不要偷偷测速；失败时给备用选项（见 `PORTABLE_DISTRIBUTION.md`）。

### 1.3 全局注册（CC 问）
- 是否执行 `aiflow setup`（写 `~/.claude.json` 的 MCP 条目；不写项目）。
- 是否安装全局 CC skills：`aiflow setup --install-cc-skills`（usage/router/onboarding；opt-in；只写 `~/.claude/skills`，可用 `--uninstall-cc-skills` 移除）。

### 1.4 API（默认不配）
- 问：aiflow 是否启用内部 LLM？
  - **默认否**：evidence 模式；CC 负责推理；build/run/deploy/serial/debug/logs/collect 可用。
  - 是：必须同时设 `AIFLOW_ENABLE_LLM=1` 和 `DEEPSEEK_API_KEY`；CC **不读取、不回显、不写盘**。
- 说明：CC/CCswitch 的 key 不会自动给 aiflow；aiflow 不读 CC 配置（ADR-037）。默认 evidence/测试都不使用 aiflow key；只有显式 `AIFLOW_ENABLE_LLM=1` 才可能调用内部 LLM。

### 1.5 自检与重启
```bash
aiflow --version
aiflow serve --check        # 10 tools + 代码指纹/stale
pytest -q                   # Linux 1294+2 skipped；Windows 1261+19 skipped（2026-11-25 真机验收）
```
结束语必须是：**“环境已就绪，请重启 CC / 重载窗口，再打开公司项目。”**

---

## 2. 第二个对话：项目初始化（懒执行）

在公司项目打开 CC。MCP 应出现 `aiflow`。用户第一句可以是：

> 用 aiflow 初始化这个项目，先做项目侦察。

CC 按下面执行（由 usage skill 约束）：

1. `brief` / `doctor`（MCP；省略 profile 时按 cwd 向上自动解析，嵌套项目取最深；显式 profile 优先）。
2. 如果没有 profile：
   - CC 执行 `aiflow init <项目根>`（CLI；写工具侧 `data/workspaces/.../profile.yaml`）；
   - 再次 `brief` / `doctor`。
3. CC 只问工具查不到的字段：
   - 工具链 exe（UV4/IarBuild/qmake/...）
   - project 文件（.uvprojx/.ewp/.pro/...）
   - target/config
   - board / chip / probe
   - deploy host / service / target_dir
   - serial port / baudrate
4. 填 profile；保证 `build_dir` 在工具侧。
5. `doctor` 到 Missing 明确（能修就修；不能就标 unknown）。
6. 可选 host build 冒烟；**不自动 flash/deploy**。
7. 可选沉淀：`aiflow case save` / `aiflow knowledge add` / `aiflow reference add`；进入需求。

> 项目目录零写入；profile/DB/artifacts 全在工具侧。

---

## 2.1 日常操作规则（合并自 OPERATING_MODEL）

**顺序固定**：
1. `brief` / `doctor`（+ knowledge/case）；
2. tool-first：`build → run → deploy/flash → serial/debug/logs`；
3. 工具输出不够，再跑测试/最小命令；
4. 最后才自己 `rg`/读文件/搜索。

**该问用户**：物理事实（IP/串口/探针/供电/接线/仪器读数/照片）、权限/合规、选择项（kit/config/target/service）、不可逆动作、凭据。  
**该自己查**：文件/构建系统/日志位置/工具版本/端口/git status/代码检索。  
**一次问清**：未知项一次列出，给默认建议 + 影响。

**Profile 闭环**：brief/doctor 发现未知 → 问用户 → 写回 profile → 再 doctor → 下次复用。  
**证据**：结论引用 evidence_id/artifact/raw_tail；不足说“未验证”。  
**不可逆**：flash/deploy/restart/改工程文件/加依赖，先确认。  
**无痕**：不写公司仓库，不建 `.mcp.json`/`.aiflow`/项目 `CLAUDE.md`，不改 `.gitignore`。  
**反模式**：一上来 grep 全仓、凭文件名猜构建、工具失败就改工程配置、只给结论不贴证据。

---

## 3. 日常开发

用户直接说需求，例如：
- “帮我编译并烧到板子”
- “串口没输出，查一下”
- “这个模块的架构是什么，给我一份分析”
- “按架构师视角评审这个改动”

CC 的固定顺序：
1. `brief` / knowledge / 相关 case；
2. 选角色（architect/developer/manager/qa/product；见 `PRODUCT_MODEL.md`）；
3. 选工具：build/run/deploy/serial/debug/logs/collect；必要时 workflow；
4. 不可逆动作先给选项/确认；
5. 结论引用 evidence/artifact；
6. 按需沉淀知识/case：`aiflow knowledge add/search`、`aiflow reference add/list/index`；默认只记路径，`--copy` 才复制。

---

## 4. 工具完善（回 aiflow 仓库）

- 把公司项目暴露的问题写成 IDEAS/case（脱敏）。
- 判断层次：
  - 项目/工具链参数 → profile；
  - 新工具链 → 薄 adapter + 模板 + 测试；
  - 新工序/知识 → workflow/skill；
  - 加载/调度/执行核心 bug → 核心代码 + 测试 + ADR。
- 红 → 绿 → 文档 → push。
- 公司机器 `git pull` → 重启 CC（G2 stale 检测）→ `pytest -q`。

---

## 5. 离开公司

1. 停掉你启动的服务/进程（systemd/transient/后台 GUI）。
2. 公司仓库 `git status` 必须干净；如用过 `apply_patch`，由你决定是否保留。
3. 卸载 aiflow 注册与技能：
   - `./scripts/uninstall.sh`（默认 dry-run；`--yes` 移除 `~/.claude.json` 的 aiflow 条目与 aiflow 安装的 CC skills）；
   - 需要删工具目录时显式 `--remove-tool-dir <绝对路径>`（有守卫）。
4. 清工具侧数据：
   - `aiflow company show --profile <p>` 看 data_root；
   - `aiflow company purge --data-root <p>`（默认 dry-run，`--yes` 才删）；
   - 全局 `aiflow clean`（dry-run；`--global-cache` 清 `~/.aiflow`）。
5. 删除为测试复制到工具侧的项目副本（如果有）。
6. 共享电脑上清除 `DEEPSEEK_API_KEY`。
7. 只带走：aiflow 源码/模板/脱敏 case；不带公司项目、日志、profile 中的 IP/路径。

---

## 6. 故障处理

| 现象 | 处理 |
|---|---|
| MCP 没出现 | 重启 CC/重载窗口；`aiflow serve --check` 看注册/指纹 |
| 工具返回 `server stale` | 代码已变；重启 CC/MCP server |
| 下载慢/失败 | 换镜像（显式 `PIP_INDEX_URL`）；不要偷偷测速；离线包 |
| Windows 乱码/WinError 32 | `chcp 65001`、`PYTHONIOENCODING=utf-8`；改依赖前退出 CC |
| 无 API | evidence 模式可用；默认硬关闭内部 LLM；只有 autonomous workflow 显式设 `AIFLOW_ENABLE_LLM=1` + `DEEPSEEK_API_KEY` 才用 |
| 公司禁止外发 | 不配 aiflow LLM；不把代码/日志发给外部；用 evidence + CC 本地推理 |
| profile 缺失/多项目 | 按 cwd 向上解析，嵌套项目取最深；显式 profile 覆盖；仍无 profile 时先 `aiflow init` |

---

## 7. 验收

- 用户全程只回答选项/物理事实，不手敲安装/配置命令。
- 第一个对话结束能明确“重启后可用”。
- 第二个对话第一句能完成项目初始化/侦察，第二句能直接提需求。
- 公司项目 `git status` 全程干净（除批准的 apply）。
- 离线包可在无网络机器安装（Linux 已实测：`--no-index` → 10 tools；Windows core+wheels PASS @ e6c8657、RAG PASS @ 407000a）；uninstall 后无残留。
- RAG 配件包为可选项，Linux CPU 1.8G / Windows RAG CPU 1.7G 均已实产并验证（见 `PORTABLE_DISTRIBUTION.md` §9/§10）。