# Windows 真机验收（C3，历史操作参考）

> 层级：L2 操作｜状态：✅ 2026-11-25 Windows core+wheels+RAG 真机通过；2026-11-28 P4-4 绿色运行时验收 PASS｜最后更新：2026-11-28
> **v4 说明**：本文是执行层/打包的操作参考；C3/C6 标签为历史。当前产品/角色/记忆以 `docs/BLUEPRINT.md`、`docs/STATUS.md` 为准。
> 上位：`docs/PORTABLE_DISTRIBUTION.md` §9/§10、`TESTING.md` §8。
> 目标：在 Windows 上一条命令完成 C3 验收；不碰真实 `%USERPROFILE%\.claude.json`，不写公司项目。
> 结果：`RESULT: PASS` @ `407000a`；离线安装 → 10 tools；RAG `torch 2.14.1+cpu` / `embed_texts` 1024 维；真实 `~/.claude.json` 哈希未变。C6 Windows 复验 @ `7505ecd` 见 §10。**测试数见 `docs/STATUS.md`。**

---

## 1. 前提

- Windows 10/11，PowerShell 5.1+；
- Python 3.10+（`python` 在 PATH；建议仓库已有 `.venv`）；
- git；
- 联网（构建 wheels 需要 `pip download`）；**无网**时先用 `-WheelsDir` 指定已下载的 wheels 目录（仅 core；`-WithRag` 不支持 `-WheelsDir`）；完全离线构建可设 `PIP_NO_INDEX=1` + `PIP_FIND_LINKS=<wheels 目录>`；
- RAG 验收：先把 bge-m3 放到 `data\models\bge-m3`（从 Linux 拷 `model.safetensors`，或从 Linux RAG 包里的 `wheels/rag/models` 解出来）；
- 仓库路径按实际，示例为 `E:\aiflow\aiflow-git`。

---

## 2. 一条命令

```powershell
cd E:\aiflow\aiflow-git
chcp 65001
$env:PYTHONIOENCODING = "utf-8"

git status --porcelain          # 必须为空
git pull --ff-only
git log --oneline -3            # 记下 HEAD

.\.venv\Scripts\Activate.ps1    # 没有 .venv 就先 .\install.ps1
python -m pytest -q             # 无 FAIL 即可；bash 相关测试会自动 skip

.\scripts\accept_windows.ps1
```

无网时：

```powershell
.\scripts\accept_windows.ps1 -WheelsDir C:\path\to\wheels
```

只看安装/卸载、跳过 pytest（更快）：

```powershell
.\scripts\accept_windows.ps1 -SkipTests
```

保留临时目录用于排查：

```powershell
.\scripts\accept_windows.ps1 -KeepTemp
```

**RAG 验收**（先把 `data\models\bge-m3` 放好，2.2G）：

```powershell
.\scripts\accept_windows.ps1 -WithRag -TorchVersion 2.14.1
# 内存紧时：-SkipEmbed（仍检查模型 / torch +cpu / 无 nvidia）
```

> RAG 包含 2.2G 模型，zip >2GB；Windows 脚本使用 `scripts/zip_util.ps1`（`tar.exe`/Zip64），
> 不再依赖 `Compress-Archive`（PS 5.1 对 >2GB 报“流太长”）。

---

## 3. 脚本实际检查什么（对应 C-3.7）

| 步骤 | 检查 |
|---|---|
| 1 | `pytest -q` 无 FAIL（Windows 无 Git Bash 时 shell 测试 skip） |
| 2 | `bundle_wheels.ps1` 生成 Windows wheels + `BUNDLE.json`/`SHA256SUMS`；`bundle_core.ps1` 生成本体 zip；两者经 `scripts/zip_util.ps1`（`tar.exe`/Zip64）打包 |
| 3 | 两个 zip 解压到 `%TEMP%\aiflow-accept-<时间>` |
| 4 | `install.ps1 -Offline` 成功（`--no-index`，不联网） |
| 5 | `aiflow --version`；`aiflow serve --check` = **10 tools** |
| 5b | `-WithRag`：模型已复制、`torch +cpu`、无 nvidia/triton、`embed_texts` 1024 维 |
| 6 | `aiflow setup --install-cc-skills` 写入临时 profile；`uninstall.ps1` 只删 aiflow MCP/skills，保留用户技能 |
| 7 | 真实 `%USERPROFILE%\.claude.json` **哈希未变**；仓库 `git status` 干净 |

**隔离方式**：脚本在子进程里把 `USERPROFILE` / `HOME` 指向临时目录，结束后恢复。因此：

- 不会移除你真实 Windows CC 配置里的 aiflow 条目；
- 不会删除真实 `~/.claude/skills`；
- 不会写公司项目；
- 唯一仓库产物是 `dist/`（已被 `.gitignore` 忽略）。

---

## 4. 通过标准

脚本最后打印：

```text
RESULT: PASS
HEAD: <commit>
temp: C:\Users\...\Temp\aiflow-accept-...
```

即通过。RAG 验收的附加输出：

```text
[5b/7] RAG checks: model + torch +cpu + no nvidia + embed
torch: 2.14.1+cpu
embedding_dim: 1024
```

若 `RESULT: FAIL`：

- 记录失败步骤（`[N/7]`）、完整报错、`HEAD`；
- 脚本会保留临时目录并打印路径；
- **不要改脚本/项目来“让它过”**，先把输出贴回来。

---

## 5. 给 Windows CC 的直接提示词（复制粘贴）

```text
在 E:\aiflow\aiflow-git 打开 CC。先按 v4 入口接手：读 docs/BLUEPRINT.md、docs/STATUS.md、
ARCHITECTURE.md §3、docs/PORTABLE_DISTRIBUTION.md §9/§10、
docs/WINDOWS_ACCEPTANCE.md。

然后执行 Windows C3 验收：
1. cd E:\aiflow\aiflow-git; chcp 65001; $env:PYTHONIOENCODING="utf-8"
2. git status --porcelain（必须为空）→ git pull --ff-only → 记下 HEAD
3. .\.venv\Scripts\Activate.ps1（没有 .venv 就先 .\install.ps1）
4. python -m pytest -q（无 FAIL 即可；bash 测试会 skip）
5. .\scripts\accept_windows.ps1（需要 RAG 时先放好 data\models\bge-m3，再加 -WithRag -TorchVersion <ver>）
6. 把 HEAD、pytest 汇总行、脚本 RESULT/失败步骤和完整报错贴回来。

约束：
- 不改脚本、不改公司项目、不写真实 %USERPROFILE%\.claude.json；
- 不 push；失败先报告，不要“修到它过”。
```

---

## 6. 手工兜底（脚本不可用时）

```powershell
cd E:\aiflow\aiflow-git
.\scripts\bundle_core.ps1 -Out dist
.\scripts\bundle_wheels.ps1 -Os windows -PythonVersion 3.10 -Extras "core,dev" -Out dist

$E2E = "C:\Temp\aiflow-e2e-$(Get-Date -Format yyyyMMdd-HHmmss)"
New-Item -ItemType Directory -Force -Path $E2E | Out-Null
Expand-Archive .\dist\aiflow-0.1.0-core.zip -DestinationPath $E2E -Force
Expand-Archive .\dist\aiflow-0.1.0-wheels-windows-x86_64-cp310.zip -DestinationPath "$E2E\aiflow-0.1.0" -Force

$env:USERPROFILE = "$E2E\home"
$env:HOME = "$E2E\home"
New-Item -ItemType Directory -Force -Path $env:USERPROFILE | Out-Null

cd "$E2E\aiflow-0.1.0"
.\install.ps1 -Offline
.\.venv\Scripts\aiflow.exe --version
.\.venv\Scripts\aiflow.exe serve --check

.\scripts\uninstall.ps1 -Aiflow .\.venv\Scripts\aiflow.exe
.\scripts\uninstall.ps1 -Aiflow .\.venv\Scripts\aiflow.exe -Yes
```

---

## 7. 边界

- 默认验收 **core + core,dev**；加 `-WithRag` 验收 RAG（需先放 bge-m3）。
- `-WheelsDir` 只接受与目标 Windows/Python 匹配的 wheels；不匹配时 `install.ps1` 会报 `bundle platform mismatch`。`-WithRag` 不支持 `-WheelsDir`。
- 内嵌 Python（零 pip）不在本轮；仍需要系统 Python 3.10+。
- 2026-11-25 RAG 验收：`RESULT: PASS` @ `407000a`；Windows RAG CPU zip 1.7G；`torch 2.14.1+cpu`；`embedding_dim 1024`；真实 `~/.claude.json` 未变。
- 历史回填记录见 `docs/archive/PROGRESS.md`、`docs/archive/RESUME_PRE_V4.md`；当前状态见 `docs/STATUS.md`。

---

## 8. 2026-11-25 RAG 验收记录

- HEAD：`407000a`（基线 `359df9b` + 本地修复提交；已推送）
- 构建：`PIP_NO_INDEX=1 PIP_FIND_LINKS=E:\aiflow\rag-offline-wheels`，完全离线
- 结果：`RESULT: PASS`；`torch 2.14.1+cpu`；`embedding_dim 1024`；10 tools；真实 `~/.claude.json` 哈希未变
- 产物：
  - `aiflow-0.1.0-core.zip`（952K，`57705f051fdf8a45b248895b8c2bbaf826cb12543f6b04a512805fbfe6033738`）
  - `aiflow-0.1.0-wheels-windows-x86_64-cp312.zip`（22M，`4149a6f941c023b079dd8a3f04d716a9f5d99ad47e749e4ff17fafd7477e7b62`）
  - `aiflow-0.1.0-wheels-windows-x86_64-cp312-rag-cpu.zip`（1.7G，`b7b88a2458cca023324ed35e0ab6148659dc5cdda9e39cc7c2d3a204833d039e`）
- 模型：`data/models/bge-m3/model.safetensors`，2,271,064,456 B，SHA256 `993b2248881724788dcab8c644a91dfd63584b6e5604ff2037cb5541e1e38e7e`
---

## 9. C6 后旧 RAG 索引迁移（2026-11-25）

当前 embedding 是 `bge-m3` 1024 维；旧版本可能留有 512 维索引。旧索引在 `rag search` / `search-datasheet` 会明确报 `index_dim != model_dim`，不会静默返回错结果。

拉取最新代码后：

```powershell
chcp 65001
$env:PYTHONIOENCODING="utf-8"
.\.venv\Scripts\activate

# 1) 先看每个索引的维度/stale/next_action（只读）
aiflow rag status <profile.yaml>

# 2) 代码索引：自动识别 v1 manifest / 512 维表并整表重建
aiflow rag index <profile.yaml>

# 3) datasheet：每次全量重建；路径指向工具侧 references 或 PDF 目录
aiflow rag index-datasheet <profile.yaml> --path <workspace>\references
```

- 若 `rag status` 显示 `stale=false` 或 `exists=false`，无需处理。
- `ocr_required=true` 的 datasheet 不是维度问题，需外部 OCR 后导出文本型 PDF。
- Windows 全量测试：`.\.venv\Scripts\python.exe -m pytest -q`；RAG 环境有 pymupdf 会跑 C6 新测试，core-only 会按 `importorskip` 跳过。

---

## 10. 2026-11-25 C6 Windows 复验（HEAD 7505ecd）

- 代码：`7505ecd`（C6 datasheet + 512→1024 索引迁移）。
- 全量 pytest：**见 `docs/STATUS.md`**（Windows 基线）。
- Windows 验收：`accept_windows.ps1 -WithRag -TorchVersion 2.14.1 -SkipTests` → `RESULT: PASS` @ `7505ecd`；`torch 2.14.1+cpu`；`embedding_dim 1024`；10 tools；真实 `~/.claude.json` 未变。
- C6 样本：把 `wireless led\资料` 下的 HC32L110C4UA（69 页）与 SI24R1（37 页）用 `reference add --copy` 放入 `wirelessLed_c00b24ab\references`。
- 离线索引：`status=ready`、`files_indexed=2`、`pages_total=106`、`pages_with_text=106`、`chunks_indexed=164`、`dim=1024`、`ocr_required=false`，约 207s。
- 检索命中：HC32 SPI p54/p53、引脚 p20/p18、NVIC p8、存储区 p25、ADC p48；SI24R1 SPI p17/p18、RF_CH p21、CE/CSN p7；`output power setting` top-3 落 p27（p26 未进前三）；`GPIO 寄存器` 返回概述页，无编造寄存器地址。
- `rag status`：wirelessLed code 107 rows / 1024 / stale=false；datasheet 164 rows / 1024 / stale=false。

---

## 11. P4-4 绿色运行时（内嵌 Python）验收清单（2026-11-28 PASS）

> 目标：验证 `python-build-standalone + app + core 依赖 + aiflow.cmd` 在 **无系统 Python** 的 Windows 上可离线运行 10 工具。
> 与 §2~§6 的 C3 路径不同：**不装 pip、不用 wheels、不需要系统 Python 3.10+**。
> 上位：`docs/PHASE4_P4-4_REPORT.md`、`docs/DECISIONS.md` ADR-076。
> 实跑结果见 §11.7~§11.9 与 `docs/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`；当前 **已通过**。

### 11.1 前提

- Windows 10/11（`tar.exe` 自带；Git Bash 可选）。
- 构建机需要 **Python 3.10+**（仅用于跑 bundler，标准库即可）与**联网**（GitHub + PyPI）。
- 仓库已拉最新代码（`git pull --ff-only`），`git status --porcelain` 为空。
- **构建必须在 Windows 上执行**：`install_deps` 要运行包内 `python\python.exe` 装 Windows 依赖（`aiflow/tools/portable_runtime.py:345-348`）；Linux 无法交叉打包。
- 不碰公司项目；构建产物默认在仓库 `dist/`（已 gitignore）。

### 11.2 构建

```powershell
cd E:\aiflow\aiflow-git
chcp 65001
$env:PYTHONIOENCODING = "utf-8"
git status --porcelain          # 必须为空
git pull --ff-only
git log --oneline -1            # 记下 HEAD

# 先确认能选中 Windows 资产（只打印，不下载）
python scripts\bundle_runtime.py --out dist --os windows --dry-run

# 正式构建
python scripts\bundle_runtime.py --out dist --os windows
```

期望：

- 产物 `dist\aiflow-0.1.0-runtime-windows-x86_64-cp311.tar.gz` + `.sha256`。
- `RUNTIME.json`：`os=windows`、`python_version=3.11`、`launcher=aiflow.cmd`、`requirements` 3 项（pyyaml/mcp/pyserial）。
- 构建末尾 smoke 输出包含 `aiflow 0.1.0`。

慢网 / 离线：

- 资产慢：先手动下载 python-build-standalone 的 `*-x86_64-pc-windows-msvc-install_only.tar.gz`，再 `--asset-file <路径>`（仍需 PyPI 装依赖；可配 `PIP_INDEX_URL` 镜像）。
- 完全离线：先用 `pip download --platform win_amd64` 备好依赖，再设 `PIP_NO_INDEX=1` + `PIP_FIND_LINKS=<wheels>`；或先在有网构建机产出 tar.gz，目标机只解压运行（推荐）。

**可能问题（构建 smoke）**：`build()` 用 `subprocess.run([aiflow.cmd, "--version"])` 跑 smoke；Windows 上 `.cmd` 由系统 shell 启动，个别环境可能因执行/参数转义差异报 `WinError 193` 或找不到文件。若命中：

```powershell
python scripts\bundle_runtime.py --out dist --os windows --skip-smoke
# 然后按 11.3 手工验收
```

并记录该失败；不要为了让它过而改脚本。

### 11.3 干净目录验收（不依赖系统 Python）

```powershell
$E2E = "$env:TEMP\aiflow-p44-$(Get-Date -Format yyyyMMdd-HHmmss)"
New-Item -ItemType Directory -Force -Path $E2E | Out-Null
tar -xzf .\dist\aiflow-0.1.0-runtime-windows-x86_64-cp311.tar.gz -C $E2E
cd "$E2E\runtime"
echo $E2E      # 记下路径，下一步用
```

另开一个 **cmd** 窗口（不是 PowerShell），进入解压后的 `runtime\`，把 PATH 收窄到系统目录，证明不依赖系统 Python：

```cmd
cd /d "%TEMP%\aiflow-p44-<时间戳>\runtime"
set PATH=C:\Windows\System32;C:\Windows
where python
:: 期望：找不到 Python（信息: 用提供的模式无法找到文件）
aiflow.cmd --version
aiflow.cmd serve --check
```

逐项检查：

| # | 命令（在解压后的 `runtime\` 下） | 期望 |
|---|---|---|
| 1 | `.\aiflow.cmd --version` | `aiflow 0.1.0` |
| 2 | `.\aiflow.cmd serve --check` | `10 tool(s) exposed`，列表为 brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow；`running_server none` 时无 `stale=` 字段属正常 |
| 3 | `.\aiflow.cmd brief`（在空目录） | 正常返回（verified/inferred/unknown），不崩溃 |
| 4 | `type RUNTIME.json` | `os=windows`、`launcher=aiflow.cmd`、`requirements` 3 项 |
| 5 | `dir python\python.exe`、`dir pylib` | 均存在；`pylib` 含 yaml/mcp/serial |
| 6 | `git -C E:\aiflow\aiflow-git status --porcelain` | 空（`dist/` 被忽略） |
| 7 | 解压目录放在**含空格/中文**的路径再跑 #1/#2 | 同样通过（验证 `%ROOT%` 引号） |

### 11.4 不写真实配置

- 构建/运行只写解压目录与仓库 `dist/`；不写真实 `%USERPROFILE%\.claude.json`。
- 可选：验收前后对真实 `.claude.json` 取 sha256 比对。
- 不写公司项目；不在公司项目目录内解压/构建。

### 11.5 通过标准

同时满足即 PASS：

- 11.2 构建产出 tar.gz + sha256，`RUNTIME.json` 字段正确。
- 11.3 #1~#7 全过；`serve --check` 为 10 tools。
- 全程未安装 pip、未使用系统 Python 运行 aiflow。
- `git status` 干净；真实 `~/.claude.json` 未变。

失败时：记录失败步骤编号、完整报错、HEAD、解压目录路径；保留现场，**不要改脚本/项目来“让它过”**，先贴回分析。

### 11.6 残余风险

- 本机（Linux）`--dry-run --os windows` 因外网超时未确认资产名；构建机先跑 dry-run 确认。
- 构建 smoke 若在 `.cmd` 执行上报错，按 11.2 用 `--skip-smoke` 并手工验收；不是已确认缺陷。
- Windows Defender/杀软可能拦截或拖慢 `python.exe` / 解压；必要时加排除目录。
- 包只含 core，不含 RAG/models/torch；RAG 仍走独立配件包。
- 长路径（>260）可能失败；解压目录保持短路径。

### 11.7 2026-11-28 Windows 实跑记录（HEAD 4233a4b）

- **11.2 构建 PASS**：`aiflow-0.1.0-runtime-windows-x86_64-cp311.tar.gz`（70,073,743 B，sha256 `1d17426d…`）；`RUNTIME.json` 字段正确；smoke `aiflow 0.1.0`。
- **11.3 运行 FAIL**：#1、#3、#4、#5、#6 通过；**#2 `serve --check` 报 `ModuleNotFoundError: No module named 'pywintypes'`**；#7 的 #1 通过、#2 同 #2 失败。
- **根因**：`install_deps` 用 `pip --target pylib` 装入 pywin32，但 `pywin32.pth` 在 `PYTHONPATH` 下不生效，`pylib\win32\lib` 不在 `sys.path`；`mcp` 的 Windows 导入链触发缺模块。
- **诊断**：额外把 `pylib\win32;pylib\win32\lib` 加入 `PYTHONPATH` 后可输出 10 tools；证明 core/mcp 本身正常，缺陷在路径装配。
- **未改脚本**：按 11.5 失败规则保留现场，未修改 `portable_runtime.py` / 启动器；现场与完整证据见 `docs/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`。
- **其它**：本机 `NoDefaultCurrentDirectoryInExePath=1` 使裸 `aiflow.cmd` 不搜当前目录（`.\aiflow.cmd` 正常）；`brief` 的 Root 因启动器 `cd /d "%ROOT%"` 指向 runtime；`serve --check` 当前输出无 `stale=False`。

### 11.8 2026-11-28 修复（已重跑 PASS，见 §11.9）

- `aiflow/tools/portable_runtime.py` 的 `write_launcher`：
  - Windows：`PYTHONPATH` 追加 `pylib\win32`、`pylib\win32\lib`；`PATH` 前置 `pylib\pywin32_system32`，解决 `pywintypes`。
  - 两平台：去掉 `cd` / `cd /d`，改用 `python -P -m aiflow.cli`；不改变调用者 cwd（`brief`/profile 按 cwd 解析项目），`-P` 仍防 cwd 同名包遮蔽。
  - `PYTHONPATH` 改为覆盖：空段等于 cwd，会破坏 `-P` 隔离。
- 契约测试：新增 Windows launcher pywin32 路径断言；Linux 断言 `-P` 且无 `cd "$ROOT"`；`pytest -q` → 1649 passed + 1 skipped。
- Linux 用现有 runtime 包（`/tmp`）替换 launcher 后复验：`--version`、`serve --check` 10 工具、`brief` 根目录为调用者 cwd、cwd 同名包不遮蔽。
- Windows 重跑结果见 §11.9。

### 11.9 2026-11-28 修复后 Windows 重跑（PASS）

- HEAD `3f432f7`；重建 `aiflow-0.1.0-runtime-windows-x86_64-cp311.tar.gz`（70,078,723 B，sha256 `d9e8a80d…`）；smoke `aiflow 0.1.0`。
- 11.3 #1~#7 全过：`--version` → `aiflow 0.1.0`；`serve --check` → 10 tools（`running_server none` 时无 `stale=` 属正常）；空目录 `brief` 的 Root 为调用者 cwd；中文/空格路径 #1/#2 通过。
- `where python` 在收窄 PATH 下找不到；真实 `~/.claude.json` sha256 未变；`git status` 干净。
- 定向契约测试：`tests/contract/test_portable_runtime.py` → 7 passed + 1 skipped（from-runtime 全流程测试因依赖 POSIX shebang 假 python 在 Windows skip）。
- 完整 Windows `pytest -q`：1599 passed + 51 skipped，0 failed（2026-11-28，HEAD `3f432f7` + Windows 可移植性修复）；测试基线以 `docs/STATUS.md` §3 为准。
- 修复范围：docs CLI 用临时模板、role guard 用临时 vault、fanout/memory 输出 POSIX 相对路径、hooks allowed_glob 用临时路径、test-runner 兼容 Windows（无 `resource`；`.txt` 不再当可执行）、qmake fake 用 `.cmd`。
- **跨平台回归门**：本次 16 条是“Linux 全绿、Windows 红”的典型；后续测试改动必须双平台跑全量，不能只凭 Linux 结果判定完成（见 `docs/environment.md` §5.5）。

### 11.10 2026-11-28 最终重建（HEAD 35e41de）

- 资产重新下载：49,096,635 B，sha256 `3e4a35e3…`（南大镜像，与官方一致）。
- 包：70,084,271 B，sha256 `88153315…`；smoke `aiflow 0.1.0`。
- 快速验证：`--version`；`serve --check` 10 tools；收窄 PATH 下 `where python` 找不到。
- 包内 test_runner 含 Windows 分支（`.cmd/.bat` → `cmd /c`，`.exe` 直接，`.sh` 拒绝）。
- 全量 Windows `pytest -q`：1600 passed + 51 skipped, 0 failed；7 条 tarfile DeprecationWarning（Python 3.14）不影响。
- 完整 11.3 #1~#7 在 `3f432f7` 执行；本次仅快速验证（launcher 未变）。
