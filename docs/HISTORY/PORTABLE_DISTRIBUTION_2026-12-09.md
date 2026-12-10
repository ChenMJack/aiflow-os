# 便携分发与离线包

> 层级：L2 操作｜状态：✅ 当前有效（v4.3：唯一“绿色纯净版”运行方式；RAG 可选外挂）｜最后更新：2026-12-04
> **v4 说明**：可移植的第一优先级是 `vault/`（角色/剧本/记忆），不是 Python 运行时。RAG 改为**可选独立包**，不再默认 1.8G；本体包保持小。旧 C3/C6 标签为历史。
> 上位：`docs/BLUEPRINT.md`、`docs/VAULT.md`、`docs/ONBOARDING.md`。
> 目标：**用户在任意公司电脑上，用绿色纯净版 + 可选配件包，不联网也能装好；不污染系统；删除目录即卸载。**

---

## 0. 当前唯一方式（2026-12-04 收敛）

- 用户只需要 **绿色纯净版**：GitHub Releases → 解压 → 运行 `runtime/aiflow-installer`。
- **不再提供 `.venv` / core / wheels 安装路线**；§2A、§3、§4-§10 中相关 venv/wheels 内容保留为历史记录。
- 发布资产：`green-pure`（按平台）、RAG addon、bge-m3 模型、`SHA256SUMS`。
- 为什么叫“绿色”：自带 Python、解压即用、不写系统 Python/注册表/全局 pip、可整体复制、删除目录即卸载。
- 开发/测试也用绿色纯净版：runtime **默认包含 pytest**（`--dev` 仅为兼容保留），运行 `scripts/test.sh` / `scripts/test.ps1`。
- **git clone 即用（2026-12-04 起）**：仓库根 `aiflow-installer` 首次自动下载/校验/解压对应平台 runtime 到 `./runtime`；runtime 启动器自动识别仓库源码，同一个目录既能使用也能开发。

---

## 1. 现实约束（先说实话）

- Python venv **不能直接跨机器/跨路径复制**：里面有绝对路径；Windows/Linux 原生库也不同。
- RAG CPU-only 依赖约 1-2GB（无 nvidia/triton）；CUDA 版约 4-5GB；模型 bge-m3 约 2.2GB（MIT）。aiflow embedder 固定 CPU，推荐 `--cpu-torch`。
- Windows 和 Linux 的 wheels 平台相关，必须各打一份。
- 真正“完全不 pip”需要内嵌 Python 运行时（python-build-standalone / Windows embeddable）；**Linux 已实现（§2B）**，Windows 仍后置。
- **当前状态（2026-11-25，C3 已实现）**：
  - 统一入口 `scripts/bundle_core.sh` / `scripts/bundle_wheels.sh`（Windows 对应 `.ps1`）；旧 `scripts/pack_wheels.sh` / `pack_offline.sh` 已改为委托新脚本的兼容 wrapper，不再维护两套布局。
  - Linux core 本体包 + wheels 配件包已**实际产出**；临时 venv 用 `--no-index` 安装后 `aiflow serve --check` = **10 tools**。
  - Windows core + wheels 包已于 2026-11-24 真机验收：`accept_windows.ps1` RESULT: PASS @ e6c8657；`install.ps1 -Offline` → 10 tools；真实 `~/.claude.json` 未变。
  - **Windows RAG CPU 包（2026-11-25）**：1.7G；`accept_windows.ps1 -WithRag -TorchVersion 2.14.1` RESULT: PASS @ 407000a；`torch 2.14.1+cpu`；无 nvidia；`embed_texts` 1024 维；真实 `~/.claude.json` 未变。
  - `scripts/uninstall.sh` / `uninstall.ps1` 已实现，默认 dry-run。
  - RAG 包双平台均已实产：Linux CPU 1.8G、Windows RAG CPU 1.7G（CPU-only）。

---

## 2. 两层方案

### A. 离线 wheels + 本地 venv（历史，已停用）
- 组件：本体源码 + `wheels/`（平台相关）+ 安装脚本。
- 安装：`./install.sh --offline` / `.\install.ps1 -Offline`。
- 特点：仍会 pip，但**只装进工具目录的 `.venv`**，无网络、不碰系统 pip/配置；`PIP_CACHE_DIR` 也指向 `.venv/.pip-cache`。
- 适合：公司电脑有 Python 3.10+、无外网；体积可控。

### B. 绿色纯净版：内嵌 Python（唯一方式）
- 组件：python-build-standalone 3.11（Linux）+ app 源码 + core 依赖 + 启动脚本。
- 构建：`scripts/bundle_runtime.sh --out dist`（联网）；慢网/离线用 `--asset-file <install_only_stripped.tar.gz>`。
- **完全离线重建**：已有解压 runtime 时用 `--from-runtime <dir> --skip-deps`（复用其 pylib，不访问 PyPI）；只刷新 app 并重打包。
- 产物：`aiflow-<ver>-green-pure-linux-x86_64-cp311.tar.gz`（约 50MB，解压 150-200MB）+ `.sha256`。
- 使用：解压后 `./runtime/aiflow-installer` 或 `./runtime/aiflow ...`；不依赖系统 Python、不需要 pip。
- 开发：`scripts/bundle_runtime.py --dev --unpack-to runtime` 构建运行时；runtime 默认含 pytest，`scripts/test.sh|ps1` 直接用 `runtime/python`，不再使用 `.venv`。
- 边界：只含 core；RAG/models 仍走独立配件包；**Windows `.cmd` 已实机验收（2026-11-28，P4-4 PASS）**。
- **P4-10 RAG 外挂包（Linux + Windows 实机验收 PASS）**：`aiflow runtime add-rag --from <addon> [--model-from <models>] --yes`；构建 `scripts/bundle_rag_addon.sh`（默认不产、CPU-only、约 2GB + 2.2GB 模型单独包）。见 `docs/archive/phases/PHASE4_P4-10_REPORT.md`、`docs/archive/windows-legacy/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`、ADR-081。
- **普通 CC 自举/绿色流程**：`docs/ONBOARDING.md`（解压 → 打开 runtime 根目录 → 复制提示词 → 重启）；完整命令历史见 `docs/archive/onboarding-legacy/BOOTSTRAP_GREEN.md`。
- 证据：`docs/archive/phases/PHASE4_P4-4_REPORT.md`、`docs/archive/phases/PHASE4_P4-10_REPORT.md`、ADR-076。

### C. 本体包 vs 配置包（跨平台边界）

| 内容 | 跨平台？ | 说明 |
|---|---|---|
| `app/`（aiflow 源码、cc_skills、packs、docs） | ✅ 同一份 | 所有平台共用同一仓库源码 |
| `python/`（内嵌解释器） | ❌ 每平台一份 | python-build-standalone 按 OS 下载 |
| `pylib/`（依赖 wheel） | ❌ 每平台一份 | 如 Windows 的 pywin32 |
| 启动器 / 安装器 | ❌ 每平台一份 | `aiflow.cmd`/`aiflow` + `aiflow-installer.cmd`/`aiflow-installer` |
| RAG addon | ❌ 平台相关 | Linux/Windows 各有默认资产，安装器按平台预填 |
| bge-m3 模型 | ✅ 跨平台 | release 只发一份 |

**结论**：源码通用，但**发布产物按平台各一份**；用户下载自己系统的包即可。Windows 与 Linux 都必须各自构建/测试/验收（跨平台门，见 `docs/STATUS.md` §3）。

**git clone 模式**：仓库根 `aiflow-installer` 首次自动下载对应平台 runtime 到 `./runtime`；runtime 启动器自动识别 `<repo>/runtime` 并运行仓库源码，所以同一个目录既能日常使用也能开发。`vault/`、`data/` 在仓库根且被 gitignore。

---

## 3. 当前发布包（用户实际操作）

| 包 | 内容 | 大小 | 放置 |
|---|---|---|---|
| **绿色纯净版** | 自带 Python + app + 安装器 + core 依赖 | 约 50MB | GitHub Releases / U 盘/云盘 |
| **RAG addon** | RAG wheels（CPU） | 约 550MB | release / U 盘/云盘；可选 |
| **bge-m3 模型** | 嵌入模型 | 约 1.3GB | release / U 盘/云盘；可选 |

历史包（core 源码包 / wheels venv 包）已从发布与文档主路径移除，仅保留在 git 历史与归档中。

---

## 4. 构建脚本

> 历史（2026-12-04）：§4.0-§4.3 的 core/wheels/make_bundle 脚本已删除（ADR-097）；以下保留为历史记录。
> 当前构建/验收入口：
> - `scripts/bundle_runtime.py` / `.sh`：绿色纯净版（`--dev` 含 pytest，`--unpack-to` 解压到 `runtime/`）
> - `scripts/bundle_rag_addon.sh` / `.py`：RAG addon
> - `scripts/uninstall.sh|ps1`：卸载 MCP/skills 注册项
> - `scripts/accept_windows.ps1`：Windows 绿色纯净版验收

### 4.0 `scripts/make_bundle.sh` / `make_bundle.ps1`（历史）
- **一条命令产齐当前平台的包**：
  - Linux/macOS：`./scripts/make_bundle.sh --out dist` → core + 当前平台 wheels + RAG CPU（`data/models/bge-m3` 存在时）。
  - Windows：`.\scripts\make_bundle.ps1 -Out dist`。2026-11-25 实测：`-NoRag` 产 core+wheels；默认产 RAG CPU 1.7G；`SHA256SUMS`/`DEPLOY.txt` 齐全。
- 选项：`--no-rag` 跳过 RAG；`--rag-cuda` 产 CUDA 版；`--no-verify` 跳过 core wheels 自检；`--torch-version` 指定 CPU torch。
- 压缩：Linux 下自动优先 `pigz`（多核 gzip），没有则回退 `gzip`；RAG 包的 bge-m3 模型约 2.2GB，是主要耗时项。
- 输出 `dist/SHA256SUMS` + `dist/DEPLOY.txt`（含解压/安装命令）。
- 下面 4.1/4.2 是分步入口，排错或只产某一类包时用。

### 4.1 `scripts/bundle_core.sh` / `bundle_core.ps1`
- 前置：`pytest -q` 通过；默认要求干净工作区（`--allow-dirty` / `-AllowDirty` 可覆盖，仍会包含未跟踪源码）。
- 收集：`git ls-files --cached --others --exclude-standard`（没有 git 时用 `find` 回退）；排除 `data/`、`dist/`、`.venv/`、`wheels/*`（保留 `.gitkeep`）、`__pycache__`、`*.egg-info`、`.pytest_cache`、`.claude/`、`rag/`。
- 输出：`dist/aiflow-<version>-core.tar.gz`（Windows `.zip`）+ `.sha256` sidecar。
- 内置 `VERSION`、`BUNDLE.json`、`SHA256SUMS`。

```bash
./scripts/bundle_core.sh --out dist
```

### 4.2 `scripts/bundle_wheels.sh` / `bundle_wheels.ps1`
- 参数：`--os linux|windows`、`--arch`、`--python-version`、`--extras core,dev`、`--with-rag`、`--cpu-torch`、`--torch-version`、`--from-dir`、`--rag-from-dir`、`--format tar.gz|zip`、`--dry-run`、`--no-verify`。
- 下载：`pip download --only-binary=:all:`（含 pip/setuptools/wheel）；Windows 交叉下载使用 `--platform win_amd64 --python-version 310 --implementation cp`，标注 cross，不能替代 Windows 真机验收。
- 输出：`dist/aiflow-<version>-wheels-<os>-<arch>-cp<py>.tar.gz|zip` + `.sha256`。
- 包内：`wheels/*.whl`、`wheels/BUNDLE.json`、`wheels/MANIFEST.txt`、`wheels/SHA256SUMS`。
- 自检（默认）：临时 venv + `pip install --no-index --find-links wheels -e .[extras]` → `aiflow --version` + `serve --check` = 10 tools。
- `BUNDLE.json` 字段：`schema/kind/version/os/arch/python_version/implementation/extras/with_rag/cpu_torch/wheel_count/total_bytes/pip_version/git_commit/built_at`。
- RAG 包独立命名：默认 `-rag`；加 `--cpu-torch` 为 `-rag-cpu`，**不会覆盖 core wheels 包**。
- Windows >2GB 归档：`bundle_wheels.ps1` / `bundle_core.ps1` 使用 `scripts/zip_util.ps1`（`tar.exe`/Zip64）；PS 5.1 `Compress-Archive` 对 >2GB 报“流太长”。
- `--cpu-torch` 使用 `https://download.pytorch.org/whl/cpu` + `torch==<ver>+cpu` 约束：aiflow embedder 固定 `device="cpu"`，不需要 CUDA；可省掉 nvidia/triton 约 4-5GB。

```bash
# Linux core（已实测）
./scripts/bundle_wheels.sh --os linux --python-version 3.10 --extras core,dev --out dist

# Windows（建议在 Windows 上原生执行；Linux 上只能交叉下载；2026-11-25 已真机验收）
./scripts/bundle_wheels.ps1 -Os windows -PythonVersion 3.10 -Extras "core,dev" -Out dist

# 只打包已有 wheels（不联网）
./scripts/bundle_wheels.sh --from-dir /path/to/wheels --no-verify --out dist
```

### 4.3 兼容 wrapper（旧命令）
- `scripts/pack_wheels.sh` → `bundle_wheels.sh --extras ...`；
- `scripts/pack_offline.sh` → `bundle_wheels.sh --with-rag --os ...`；
- 两者都打印 `DEPRECATED`，不再各自维护布局。

### 4.4 `scripts/uninstall.sh` / `uninstall.ps1`
- 默认 dry-run；`--yes` 才执行。
- 移除 `~/.claude.json` 的 `mcpServers.aiflow`（保留其他 server/字段、原子写、权限保留、坏 JSON 不动）。
- 移除 aiflow 安装的 CC skills（复用 `uninstall_cc_skills`；用户技能保留；改过的技能需 `--force`）。
- 可选 `--remove-tool-dir <绝对路径>`：仅当目录含 `pyproject.toml`（`name = "aiflow"`）且含 `aiflow/`；拒绝 `/`、`$HOME`、相对路径。
- 不碰公司项目、不碰 `pip.conf`；`data/` 清理只提醒（`company purge` / `clean --purge --global-cache`）。
- 新增 `aiflow setup --uninstall-mcp`（可单独摘 MCP 条目）。

```bash
./scripts/uninstall.sh                 # dry-run
./scripts/uninstall.sh --yes           # 移除 MCP + skills
./scripts/uninstall.sh --yes --remove-tool-dir ~/aiflow
```

---

## 5. Bundle 结构

```text
dist/
├── aiflow-0.1.0-core.tar.gz            # 本体包（Windows 为 .zip）
│   └── aiflow-0.1.0/
│       ├── VERSION  BUNDLE.json  SHA256SUMS
│       ├── install.sh / install.ps1
│       ├── scripts/（bundle_*.sh/.ps1、uninstall.sh/.ps1、bundle_meta.py）
│       ├── pyproject.toml  README.md  CLAUDE.md ...
│       ├── aiflow/ cc_skills/ skills/ profiles/ docs/ scripts/ tests/
│       └── wheels/.gitkeep
│
├── aiflow-0.1.0-wheels-linux-x86_64-cp310.tar.gz
│   └── wheels/
│       ├── *.whl（含 pip/setuptools/wheel；实测 43 个，约 17MB）
│       ├── BUNDLE.json
│       ├── MANIFEST.txt
│       └── SHA256SUMS
│
└── aiflow-0.1.0-wheels-linux-x86_64-cp310-rag-cpu.tar.gz   # 可选（默认不产；CUDA 版为 -rag）
    └── wheels/rag/
        ├── wheels/*.whl          # CPU torch + RAG 依赖
        └── models/bge-m3/...     # 约 2.2GB；install.sh --with-rag 会复制到 data/models/
```

安装方式：解压本体包 → 解压配件包到 `aiflow/`（内容落进 `wheels/`）→ `./install.sh --offline` / `.\install.ps1 -Offline`。

---

## 6. 安装流程（新公司）

1. 解压本体包到工具目录（不放进公司项目）。
2. 解压对应平台配件包到 `aiflow/`（`wheels/` 目录）。
3. 运行 `./install.sh --offline` / `.\install.ps1 -Offline`（可选 `--skip-bundle-check` / `-SkipBundleCheck`）；装了 RAG 包时加 `--with-rag` / `-WithRag`，脚本会把 `wheels/rag/models/bge-m3` 复制到工具侧 `data/models/bge-m3`（已存在则保留）。
4. `aiflow setup`（+ 可选 `--install-cc-skills`）。
5. `aiflow serve --check`；重启 CC。
6. 打开公司项目 → 第二个对话懒初始化。
7. 离开：`./scripts/uninstall.sh --yes`（可选 `--remove-tool-dir`），再按提示 `company purge` / `clean --purge --global-cache`。

---

## 7. 不污染系统的约束

- 所有依赖装进 `<aiflow>/.venv`；
- `PIP_CACHE_DIR` 指向 `<aiflow>/.venv/.pip-cache`；离线模式不需要缓存；
- 不写 `pip.conf`、`~/.bashrc`、公司项目 `.gitignore`；
- 全局写入仅限 `~/.aiflow/` 下的配置/策略/默认值/token/pid/备份（含 `policy.global.yaml`、`defaults.yaml`）、`~/.claude.json` 的 MCP 条目（`aiflow setup` 写，`--uninstall-mcp` 移除）、可选 `~/.claude/skills/`（`--install-cc-skills`）；均 opt-in、可卸载；
- `data/` 工具侧；`vault/` 是资产；`company purge` 可清公司数据；
- 构建/运行产物在 profile 指定的工具侧 `build_dir`。

---

## 8. 镜像与下载

- 除安装器在线下载外，不在脚本里偷偷测速/切换；用显式优先级：
  - `PIP_INDEX_URL` 环境变量优先；
  - 否则 pip 自身配置/默认源；
  - 失败时打印备用镜像列表，让用户/CC 选。
- 安装器在线下载例外：对候选 URL 只做 Range 1KB 小探测（短超时），按延迟选择并在页面显示结果；下载失败自动切下一个候选，全部不可用则不留半成品（见 §12）。
- RAG 模型：`HF_ENDPOINT` / ModelScope 可配置；默认 hf-mirror。
- **2026-12-03 本机连通性实测**：`git clone`、`api.github.com`、`codeload.github.com` 可用；`raw.githubusercontent.com` 超时，`github.com` HTTP/2 curl 超时但 HTTP/1.1 可用。在线修复优先 `git`，下载压缩包优先 `codeload`，不要依赖 raw host。
- **2026-12-04 本机文件选择器**：`zenity` 因 snap `libpthread` 冲突报 symbol lookup error；Linux 文件选择改为优先 tkinter，zenity/kdialog 仅作回退。
- **2026-12-04 绿色纯净版重建验证**：用现有 runtime `--from-runtime --skip-deps` 重建 Linux 包（48MB，655 files，smoke `aiflow 0.1.0`）；包内 `aiflow-installer --help` 正常，安装向导 `/check` 通过（package-marker/aiflow-package/cc-skills-manifest/version）。
- 公司网络策略可能禁止外网；离线包是第一选择。

---

## 9. 验收（2026-11-24）

- [x] Linux：本体包 + wheels 配件包 → `--no-index` 安装成功 → `aiflow serve --check` = 10 tools。
- [x] `git status` 在公司项目为空（安装/卸载不写公司仓库）。
- [x] `~/.config/pip/pip.conf` mtime 未变。
- [x] uninstall 后 `~/.claude.json` 无 aiflow 条目；只删 aiflow skills；用户技能保留。
- [x] 包内 SHA256 / 版本 / 平台 / Python 版本齐全且可校验。
- [x] Windows 与 Linux 各跑一次：Linux 已实测；**Windows 真机 core+wheels 2026-11-24 通过**（`accept_windows.ps1` → `RESULT: PASS`，HEAD `e6c8657`）；**Windows RAG 2026-11-25 通过**（HEAD `407000a`；入口见 `docs/archive/windows-legacy/WINDOWS_ACCEPTANCE.md`）。**测试数见 `docs/STATUS.md`。**
- [x] Windows C6 复验（2026-11-25，HEAD `7505ecd`）：`accept_windows.ps1 -WithRag` PASS；wirelessLed 2 PDF 离线索引 106 页/164 块/1024 维；见 `docs/archive/windows-legacy/WINDOWS_ACCEPTANCE.md` §10。**测试数见 `docs/STATUS.md`。**
- [x] Linux RAG CPU 包：`dist/aiflow-0.1.0-wheels-linux-x86_64-cp310-rag-cpu.tar.gz`（1.8G）→ 离线 `install.sh --offline --with-rag` → 10 tools；`torch 2.14.1+cpu`；无 nvidia；`embed_texts` 1024 维 norm=1.0。
- [x] Windows RAG 包：`dist/aiflow-0.1.0-wheels-windows-x86_64-cp312-rag-cpu.zip`（1.7G）→ `accept_windows.ps1 -WithRag -TorchVersion 2.14.1` → `RESULT: PASS` @ `407000a`；`torch 2.14.1+cpu`；无 nvidia；`embed_texts` 1024 维；真实 `~/.claude.json` 未变。

**“断网”验证口径**：本机 `unshare -n` 不可用（权限不足），因此用 `pip --no-index` 证明安装过程不访问索引；这比“拔网线”弱一档，已在验收中如实标注。2026-11-25 Windows RAG 验收进一步用 `PIP_NO_INDEX=1` + `PIP_FIND_LINKS=<本地 wheels>` 完成构建与安装。

---

## 10. 排期（用户 2026-11-24 确认）

| 项 | 状态 | 何时做 |
|---|---|---|
| Linux core 本体包 + wheels 包 | ✅ 已实测 | 2026-11-24 C3 |
| `install.ps1 -Offline` + `bundle_*.ps1` + `uninstall.ps1` + `accept_windows.ps1` | ✅ Windows 真机 core+wheels 实测（`RESULT: PASS` @ e6c8657；10 tools；隔离 profile）；RAG 实测（PASS @ 407000a） | 已完成 2026-11-24 / 2026-11-25 |
| RAG 配件包（`--with-rag --cpu-torch`） | ✅ Linux CPU 1.8G + Windows RAG CPU 1.7G 均已实产并验证（10 tools；torch 2.14.1+cpu；无 nvidia；embed 1024 维；Windows PASS @ 407000a） | 完成 2026-11-25 |
| 内嵌 Python（零 pip） | ✅ Linux + Windows 已实现/验收（P4-4；Linux 48MB，Windows 67MB） | 公司电脑无 Python / venv 被策略禁止时 |

> Windows core+wheels+RAG 均已验收；RAG 配件包不阻塞 C5 或真实项目。

---

## 11. 可视化安装/卸载（Target，2026-12-03 用户澄清）

> 现状：CLI 脚本 + 绿色纯净版已可用；**可视化安装器 MVP 已实现（2026-12-03）**：`aiflow installer --open` 启动本地 loopback 向导，可注册/卸载 MCP、安装/卸载 CC skills、补 vault、开关 UI autostart；RAG addon 仍走 `aiflow runtime add-rag`，在线下载/进度条尚未做。

**目标形态**

- 每个平台一个可执行入口（Windows `.exe`/`.cmd`、Linux AppImage/脚本），双击/运行后打开本地安装页面（Web 优先，避免再引入 PyQt 依赖）。
- 安装向导：
  1. 选择安装目录（默认用户目录，不写公司项目）；
  2. core 本体包校验；
  3. 可选 RAG mod 包：在线（镜像源、进度条）或离线（提示把压缩包放到指定目录，再解包校验）；
  4. 注册 MCP / skills（可勾选 CC 及其他 harness）；
  5. 自检 `serve --check` + `setup --status`，失败给可读原因。
- 卸载向导：列出将移除的 MCP 条目、skills、runtime、`~/.aiflow`、可选 data/vault；默认 dry-run，确认后执行，保留用户明确要保留的 vault。
- 大包（RAG/模型）不塞进本体包；放 U 盘/云盘/在线镜像，安装器只做校验、解包、进度。
- 镜像源参考已有文档（华为云 pip、hf-mirror/ModelScope），不在脚本里偷偷测速。

**多 harness**

- 公共面是 **MCP + CLI**：aiflow 的执行/记忆/状态不依赖 CC。
- CC 的 skills/conductor 是 CC 专属指令层；Codex/Workbuddy/DeepSeek harness 需要各自的等价指令包或最小提示词，不能假设零成本兼容。
- 安装器可多选“注册到哪些 harness”；未验证的 harness 标 experimental，不阻塞 CC。

**当前 MVP（2026-12-03，Phase 1）**

- 两个启动器：Linux/macOS `aiflow-installer`、Windows `aiflow-installer.cmd`；绿色纯净版包根目录也会生成对应启动器。
- `aiflow installer --open`：本地 `127.0.0.1:8768` 引导式向导；POST 需要 token。
- **主页面三个入口**：完整性检查 / 安装 / 卸载；安装必须先检查，卸载可直接进入。
- **检查页**：repo 用 `git fsck` + 缺失跟踪文件；runtime/zip 用 `RUNTIME.json`/`aiflow`/`cc_skills`/`SHA256SUMS`；通过后出现“下一步：安装”。
- **在线修复（git 包）**：检查失败且检测到 git 时，检查页提供“在线修复”：`git fetch --all --prune` 后只 `git checkout -- <缺失的跟踪文件>`，不改用户已有改动；无 git/zip 包提示重新下载解压。
- **安装三步**：1) 选择目标（CC 默认勾选，其他 harness 灰置）；2) 可选配件包（**勾选后才显示**；离线包用“浏览…”调用当前系统文件选择器：Windows PowerShell、Linux tkinter（回退 zenity/kdialog）、macOS osascript；在线下载可填 addon URL（可选模型 URL/sha256），后台下载并显示进度；未勾选默认跳过；离线/在线 RAG 均需绿色纯净版）；3) 确认并执行注册 MCP、安装 CC skills、补 vault seed、可选 RAG/UI autostart。每步可回上一步。
- **卸载页**：列出 MCP 条目、CC skills、UI autostart、本体、vault、data；勾选要移除的 MCP/skills（至少一项），vault/data 默认保留；完成页提示手动删除 aiflow 本体文件夹，并给出 data 清理命令。
- 未做：损坏 git 的重克隆、在线下载 core、下载解压进度（当前是字节进度）、模型选择、其它 harness 配置（Codex MCP MVP 已做）；在线 RAG 默认预填 release v0.1.0 URL（env/defaults 可覆盖；addon 按平台选择）。
- RAG addon 仍用 `aiflow runtime add-rag --from ... --yes`；安装器只显示状态，不下载大包。

**不做**

- 不把安装器做成远程服务；只绑本机、token/确认。
- 不默认下载大包；不默认 RAG。
- 不用安装器写公司项目或改全局 pip/终端配置。

---

## 12. GitHub release 资产与默认源规划（2026-12-05 更新）

> 目的：给在线安装一个**固定默认 URL**，用户不需要手填；镜像测速只用于 pip/模型备用源。

**仓库规划（2026-12-04 确认）**

| 仓库 | 可见性 | 内容 |
|---|---|---|
| `aiflow-os` | 公开/私有 | 代码、docs、scripts、release 资产（green-pure/RAG/models） |
| `aiflow-vault` | **私有** | `vault/` 角色/剧本/项目记忆/个人知识 |
| `aiflow-addons`（可选） | 公开/私有 | RAG/模型等大包单独管理 |

- 主仓库：[`ChenMJack/aiflow-os`](https://github.com/ChenMJack/aiflow-os)，与已有 AIFlow 项目区分，强调“个人项目操作系统”。
- CLI/import 仍叫 `aiflow`；若以后发布 PyPI 包，包名用 `aiflow-os`（`aiflow` 已被占用），import 不变。
- 默认 URL 形态使用 `https://github.com/ChenMJack/aiflow-os/releases/download/<tag>/<asset>`。

**当前资产（本地 `dist/`）**

| 资产 | 本地文件 | 大小 | 用途 |
|---|---|---|---|
| 绿色纯净版（Linux） | `aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz` | 55,278,910 B | Linux 解压即用（Python + 安装器 + pytest）；2026-12-08 晚按 `4461cb8` 重建并上传 |
| 绿色纯净版（Windows） | `aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip` | 80,423,385 B | Windows 解压即用（Python + 安装器 + pytest）；2026-12-09 按 `86d8711` 重建（含 rerank/安装器选项）并上传 |
| RAG addon | `aiflow-0.1.0-rag-addon-linux-x86_64-cp311-cpu.tar.gz` | 524M | 运行时可选的 RAG wheels |
| models | `aiflow-0.1.0-models-bge-m3.tar.gz` | 1.3G | bge-m3 模型 |
| reranker 模型（可选） | `aiflow-0.1.0-models-bge-reranker-base.tar.gz` | 944M | 可选 cross-encoder，供 `recall --strategy rerank`；**Linux/Windows 通用**（safetensors + tokenizer，MIT） |

每个资产旁保留 `.sha256`；release 同时上传 `SHA256SUMS`。

2026-12-08：Linux 本体已按 `4461cb8` 重建并上传（55,278,910 B，sha256 `d0d37d541d53d76a1c46359bae7136b7490805dc32fd5a647808926f7dcc8011`），包含 `--strategy`/稳健融合/rerank/`--expand` 与安装器 reranker 选项；Windows 当时仍为 2026-12-08 包（80,405,344 B，sha256 `0d1df96f3224ebe92cdec906aeb2b6498267c668f9239e7a57a559f97a4437d8`），2026-12-09 已重建并上传，见下；RAG addon/models 未变。

2026-12-09：Windows 本体已按 `86d8711` 重建（80,423,385 B，sha256 `e53be433224a2ef4bf110563f3fc0427c005ab0251a3da4b1048c431004768f0`），`accept_windows.ps1 -SkipTests` PASS，包内关键文件与工作区 **CRLF 归一后内容一致**（Windows 包使用 CRLF）；已上传 release，`SHA256SUMS` Windows 行已更新，公网下载 sha256 一致。
2026-12-08 另上传可选 reranker 模型 `aiflow-0.1.0-models-bge-reranker-base.tar.gz`（989,230,527 B，sha256 `9b616a0306429b3e72703abc281745b67b2233f948f1d5234850230bffd32c15`）；它平台无关，依赖 RAG addon 的 `sentence-transformers`/torch。
安装器第 2 步已支持可选“语义重排模型”：勾选 RAG 后可填离线包或在线 URL，下载/校验/安装到 runtime `app/data/models/bge-reranker-base`；不勾选则跳过。
历史 core / wheels / 旧 runtime 资产已删除（2026-12-04），不再提供 venv 安装路线。

**已发布（2026-12-04，已收敛）**

- Release：<https://github.com/ChenMJack/aiflow-os/releases/tag/v0.1.0>（tag `v0.1.0`）。
- 资产：6 个文件（Linux/Windows 本体、Linux/Windows addon、bge-m3、bge-reranker-base）+ 各自 `.sha256` + `SHA256SUMS`，共 13 个；`SHA256SUMS` 六项。
  （2026-12-08 前为 5 个文件/11 个资产；reranker 模型为可选追加。）
- Release 标题/正文已改为“绿色纯净版”，并说明为什么叫绿色；仓库简介同步。
- 补传/重传：`gh release upload v0.1.0 <file> --clobber`。

**Windows 绿色纯净版（✅ 已按最新 main 重建/发布 2026-12-05）**

> v0.1.0 的 Linux 包与 Windows zip 均已按 2026-12-09 的 `main` 重建（含 recall `--strategy`/rerank/`--expand`、安装器 reranker 选项）；Windows zip 已重传，下表 SHA 为最新；addon 未重建。

| 资产 | 本地文件 | 大小 | SHA-256 |
|---|---|---|---|
| Windows 绿色纯净版 | `aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip` | 80,423,385 B | `e53be433224a2ef4bf110563f3fc0427c005ab0251a3da4b1048c431004768f0` |
| Windows RAG addon | `aiflow-0.1.0-rag-addon-windows-x86_64-cp311-cpu.tar.gz` | 436,460,269 B | `c8adfe34d57927c4949a2d0d978e97d06e7a6debc02404b313efbcb664c93a04` |

- 验收：`accept_windows.ps1 -RuntimeZip ... -SkipTests` → `RESULT: PASS`（2026-12-08，HEAD `638782d`；全量 1950 passed + 52 skipped）；公网下载 sha256 与 `SHA256SUMS` 一致。
- 已上传：zip + `.sha256` + 合并后的 `SHA256SUMS`；release 同时包含 Linux green-pure、Windows zip、Linux/Windows addon、models。
- RAG：`accept_windows.ps1 -WithRag -RagAddon ... -RagModel ...` → PASS（torch 2.14.1+cpu、embedding 1024）；安装器默认 URL 已按平台选择。

**Linux 绿色纯净版重发（✅ 已完成 2026-12-05）**

> 结果：Linux 包已按最新 `main` 重建并重传（54,326,130 B，sha256 `5cfe9de6…`），包含 pytest 与 2026-12-05 体验层功能；Windows zip 同样已按最新 `main` 重建并重传（79,836,168 B，sha256 `8edc2d5c…`）。
> 背景：此前 release 的 Linux 包是旧构建（不含 pytest、旧启动器）。代码已让 runtime 默认包含 pytest。以下步骤保留为复现记录。

> **2026-12-08 实测（避免再次卡住）**：本机从 GitHub 下载 python-build-standalone 可能长时间挂起（连接建立、0 字节）。若目标只是重建**本体包**：
> - 不重新下载 GitHub 大包：用现有 `runtime/python` 建一个只含 `python/` 的临时 runtime，再 `python3 scripts/bundle_runtime.py --os linux --from-runtime <临时runtime> --out dist`（**不要加 `--skip-deps`**，让脚本从 PyPI 装 4 个基础依赖：pyyaml/mcp/pyserial/pytest；加了会把 2GB 的 RAG pylib 打进包）。
> - 国内网络可临时用镜像：`PIP_INDEX_URL=https://repo.huaweicloud.com/repository/pypi/simple PIP_TRUSTED_HOST=repo.huaweicloud.com`（只作用于本次命令，不改全局 pip 配置）。
> - **addon/模型包不重建**：RAG addon、models 已在 GitHub release，本轮只更新 `aiflow-<ver>-green-pure-<os>` 本体包；`SHA256SUMS` 里 addon/models 行保持不变。
> - 包内验收：`aiflow --version`、`serve --check`（隔离 HOME 避开正在跑的旧 server）；直接 `python -m pytest` 需 `PYTHONPATH=runtime/pylib`（启动器/`test.sh` 已自动设置）。

1. **同步**（Linux 仓库）：
   ```bash
   git remote -v          # origin 必须是 https://github.com/ChenMJack/aiflow-os.git
   git switch main
   git pull --ff-only
   git log --oneline -3   # 必须包含 529513c 或更新提交
   git status --porcelain # 应为空
   ```
2. **构建 + 解压到 ./runtime**（需要系统 Python 3.10+ 和网络；不创建 `.venv`）：
   ```bash
   export PYTHONIOENCODING=utf-8
   python3 --version
   if [ -e runtime ]; then mv runtime "runtime.bak-$(date +%Y%m%d-%H%M%S)"; fi
   python3 scripts/bundle_runtime.py --os linux --out dist --unpack-to runtime
   ./runtime/aiflow --version
   ./runtime/aiflow serve --check            # 应显示 10 tools
   ./runtime/python/bin/python3 -m pytest --version   # 必须成功（确认 pytest 已包含）
   ```
   离线可用 `--asset-file <python-build-standalone>`；若用 `--from-runtime --skip-deps` 复用旧 pylib，必须确认 `runtime/pylib/pytest` 存在，否则测试会失败。
3. **全量测试**：
   ```bash
   scripts/test.sh full                       # 0 failed；记下 passed/skipped 汇总行
   ```
4. **生成 Linux 资产 + 合并 SHA256SUMS**：
   ```bash
   cd dist
   sha256sum aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz \
     > aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz.sha256
   curl -fsSL https://github.com/ChenMJack/aiflow-os/releases/download/v0.1.0/SHA256SUMS -o SHA256SUMS
   NEW=$(awk '{print $1}' aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz.sha256)
   python3 - "$NEW" <<'PY'
   import sys, pathlib
   new = sys.argv[1]
   p = pathlib.Path("SHA256SUMS")
   lines = p.read_text(encoding="utf-8").splitlines()
   out = [f"{new}  aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz"
          if line.endswith("  aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz") else line
          for line in lines]
   p.write_text("\n".join(out) + "\n", encoding="utf-8")
   print(p.read_text(encoding="utf-8"))
   PY
   grep -c . SHA256SUMS                        # 必须是 5 行
   grep windows-x86_64 SHA256SUMS              # 必须仍是 8edc2d5c…（本体）+ c8adfe34…（addon），不要改
   ```
5. **上传**（`gh` 需已登录；`--clobber` 替换同名资产）：
   ```bash
   gh release upload v0.1.0 \
     dist/aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz \
     dist/aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz.sha256 \
     dist/SHA256SUMS --clobber
   ```
6. **更新 release 说明**：把正文中的
   “Windows 包已含 pytest；Linux 资产为旧构建，下次重建后同样包含。”
   改为 “Windows 与 Linux 包均已含 pytest。”，并同步 Linux 资产大小。
   ```bash
   gh release view v0.1.0 --json body -q .body > release-body.md
   # 编辑 release-body.md 后：
   gh release edit v0.1.0 --notes-file release-body.md
   ```
7. **更新仓库文档并提交**（按分支纪律）：
   - `docs/STATUS.md` §3 Linux 基线（用实际汇总行）、§7 把“Linux 资产重发”标完成、页脚；
   - 本文 §12 的 Linux 资产哈希/大小；
   - 短分支 → ff-only 合回 `main` → `git push origin main`。
8. **公网校验**：
   ```bash
   curl -fL -o /tmp/linux.tar.gz \
     https://github.com/ChenMJack/aiflow-os/releases/download/v0.1.0/aiflow-0.1.0-green-pure-linux-x86_64-cp311.tar.gz
   sha256sum /tmp/linux.tar.gz
   grep linux-x86_64 dist/SHA256SUMS
   ```
   两者必须一致。

**建议默认 URL 形态**

```text
https://github.com/ChenMJack/aiflow-os/releases/download/<tag>/<asset>
```

安装器读取顺序（已实现 2026-12-04，`resolve_rag_urls`）：

1. `AIFLOW_RAG_ADDON_URL` / `AIFLOW_RAG_MODEL_URL` 环境变量；
2. `~/.aiflow/defaults.yaml` 的 `rag.addon_url` / `rag.model_url`；
3. release 固定默认 URL（`v0.1.0` 已写死；addon 按平台选择，模型包跨平台）；
4. URL 输入框始终可编辑：页面预填解析结果，全部缺失时显示空输入作为 fallback。

**镜像测速与失败切换（2026-12-04 已集成）**

- 候选顺序：主 URL → 环境变量 `AIFLOW_RAG_ADDON_FALLBACK_URLS` / `AIFLOW_RAG_MODEL_FALLBACK_URLS` → `~/.aiflow/defaults.yaml` 的 `rag.addon_fallback_urls` / `rag.model_fallback_urls` → release 官方 URL 兜底（自动去重）。
- 探测：Range `bytes=0-1023`、单源 3s 超时；按延迟排序，选最快可达源；页面显示当前源。
- 下载：按排序依次尝试；`.part` 临时文件，失败/校验不过即删除并切下一个；全部失败报“所有候选源…”，不进入下一步。
- 内置备用源：目前只有 release 官方资产；其它镜像需通过上述 env/defaults 显式配置（不偷偷全量下载）。

**手动实测（2026-12-04）**

- 华为云 PyPI：`https://repo.huaweicloud.com/repository/pypi/simple` — 页面 0.10s，1MB 约 0.2s（~1MB/s）。
- hf-mirror：`https://hf-mirror.com` — config 0.80s；bge-m3 1MB 2.78s（~377KB/s）。
- ModelScope：`https://modelscope.cn` — 页面 0.34s；文档建议优先。
- PyTorch CPU：`https://download.pytorch.org/whl/cpu` — 1.04s。
- GitHub codeload/API：0.88s/0.32s；`raw.githubusercontent.com` 超时。
- 安装器做“小测速”时应只测 HEAD/小范围，不偷偷全量下载；失败再切备用并显示结果。

**发布后验收**

1. release 资产 + SHA256SUMS 可下载；
2. 安装器默认 URL 安装 RAG，无需用户输入；
3. 故意填错/慢源时能测速并切换；
4. 失败时回到离线包/URL fallback，不半安装。