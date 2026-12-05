# Windows 支持与验收（当前）

> 层级：L2 操作｜状态：✅ 绿色纯净版已于 2026-12-04 重新构建/全量测试/验收 PASS；Windows 资产已上传 release｜最后更新：2026-12-04
> 本文合并旧 `docs/archive/windows-legacy/WINDOWS_ACCEPTANCE.md`、`docs/archive/windows-legacy/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`、`docs/archive/windows-legacy/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md` 的当前结论；完整历史日志在 `docs/archive/windows-legacy/`。
> 基线数字以 `docs/STATUS.md` §3 为准；本文不重复维护测试计数。

---

## 1. 当前结论

- **2026-12-04 绿色纯净版复跑 PASS**：Windows 上按本页准备 runtime（`.\aiflow-installer.cmd` 自动获取，或 `bundle_runtime.py --os windows --dev --unpack-to runtime` 离线构建）；`scripts\test.ps1 full` → **1812 passed + 50 skipped, 0 failed**（140.54s，HEAD 见 `git log -1`）；发布包 `dist\aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip`（79,795,871 B，sha256 `28ee4690…`，含 pytest，HEAD 见 `git log -1`）；`accept_windows.ps1 -RuntimeZip ... -SkipTests` → `RESULT: PASS`。
- **已发布**：GitHub release `v0.1.0` 已含 Windows zip + `.sha256` + 合并后的 `SHA256SUMS`；Linux green-pure、Linux/Windows addon、models 同时存在。
- **RAG 已完整**：Windows addon 已重建/上传；`accept_windows.ps1 -WithRag ...` → PASS（torch 2.14.1+cpu、embedding 1024）；安装器默认 URL 按平台选择。
- **git clone 即用**：仓库根 `aiflow-installer.cmd` 首次自动下载/校验/解压 runtime；runtime 启动器自动识别 `<repo>\runtime` 并运行仓库源码，同一个目录既能使用也能开发。
- **本轮修复**：`test.ps1` 补 pywin32 路径；测试隔离 `HOME`/`USERPROFILE` 防止误写真实 `~/.claude.json`；8 条 `uninstall.sh` 契约测试在 Windows 显式 skip；`accept_windows.ps1` 的 uninstaller 路径改为 `runtime\app\scripts`；runtime 默认含 pytest；RAG 安装跳过已满足/更新的 wheel，避免覆盖正在使用的 `.pyd`。
- **2026-12-05 新功能未复跑**：Codex MCP 勾选、stage token、跨项目索引、任务图谱、recall+RAG 融合、按模式预算只在 Linux 验证；Windows 需重跑全量 + `accept_windows.ps1`，并重建 Windows zip/addon（当前 release 的 Windows 包仍是 2026-12-04 构建）。
- **历史**：2026-11-30 的 Windows 绿色运行时与 RAG 外挂包验收 PASS，但那是 `.venv`/core+wheels 并存时期构建的，旧包/流程已不适用。
- **可选 RAG**：Windows addon 已发布并可在线下载；模型包跨平台。离线构建/验收见 §3.2。
- **历史缺陷记录**：F1（yaml `.pyd` 文件锁）、F2（addon marker 闭包）、F3（主机满载超时）见 §6 归档；`test_host.py::test_localhost_run_timeout` 满载偶发属同类。

---

## 2. 前提

- Windows 10/11 x64；PowerShell 5+；解压后的 runtime 目录可写。
- **运行**不要求系统 Python；绿色纯净版自带 Python 3.11。
- **构建**需要一个系统 Python（3.10+）和网络下载 python-build-standalone / 依赖；离线可用 `--asset-file`。
- 路径允许中文/空格（历史已验收）。
- 远端：`https://github.com/ChenMJack/aiflow-os.git`（public，pull 不需要账号）。

---

## 3. 快速验收

```powershell
# 解压后，在 runtime 根目录
.\aiflow.cmd --version
.\aiflow.cmd serve --check          # 10 tools + stale
.\aiflow.cmd setup --dry-run        # MCP 注册预演
.\aiflow.cmd setup                  # 写 ~/.claude.json
```

RAG（可选）：

```powershell
.\aiflow.cmd runtime add-rag --from .\aiflow-rag-addon-windows-x86_64-cp311-cpu.tar.gz
.\aiflow.cmd doctor
```

测试：

```powershell
.\scripts\test.ps1 full              # 全量；日常 fast
```

---

## 3.1 一条命令验收（脚本）

先换远端并同步。**旧的 Windows 克隆是从本地 bare 仓库拉下来的**，bare 已删除；不改远端会拉取失败。
仓库是 public，`fetch/pull` 不需要账号。

```powershell
git remote -v
# 如果 origin 不是 https://github.com/ChenMJack/aiflow-os.git：
git remote set-url origin https://github.com/ChenMJack/aiflow-os.git

git branch --show-current
# 如果还是 master：
git fetch origin
git switch -c main --track origin/main
# 如果本地 main 已存在但没跟踪远端：
git switch main
git branch --set-upstream-to=origin/main main

git status --porcelain          # 有本地改动先报告，不要直接 reset
git pull --ff-only
git log --oneline -3            # 记下 HEAD
```

准备运行环境（两种方式，选一）：

**只使用（推荐）**：仓库根运行 `.\aiflow-installer.cmd`。首次会自动从 release 下载对应 runtime、校验 SHA-256、解压到 `.\runtime`，不需要系统 Python。

**开发 / 离线构建**：需要系统 Python 3.10+ 和网络（或 `--asset-file`）：

```powershell
chcp 65001
$env:PYTHONIOENCODING = "utf-8"
if (Test-Path runtime) { Rename-Item runtime ("runtime.bak-" + (Get-Date -Format "yyyyMMdd-HHmmss")) }
python scripts\bundle_runtime.py --os windows --dev --unpack-to runtime
.\runtime\aiflow.cmd --version
.\runtime\aiflow.cmd serve --check          # 10 tools + stale
```

> runtime 现在默认包含 pytest（`--dev` 仅为兼容保留）；同一个 runtime 可直接跑测试。

测试与验收：

```powershell
.\scripts\test.ps1 full                     # 全量；日常 fast
.\scripts\accept_windows.ps1                # 用 .\runtime，默认先跑测试；成功 RESULT: PASS

# 或验收已构建的发布 zip（不再跑测试）：
.\scripts\accept_windows.ps1 -RuntimeZip dist\aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip -SkipTests
```

构建发布包（不含 pytest）：

```powershell
python scripts\bundle_runtime.py --os windows --out dist
# 产物：dist\aiflow-0.1.0-green-pure-windows-x86_64-cp311.zip + .sha256
```

可选 RAG（Windows addon 已发布；安装器会按平台预填默认 URL。离线构建/验收如下）：

```powershell
python scripts\bundle_rag_addon.py --repo-root . --os windows --torch-version 2.14.1 --out dist
.\scripts\accept_windows.ps1 -SkipTests -WithRag `
  -RagAddon dist\aiflow-0.1.0-rag-addon-windows-x86_64-cp311-cpu.tar.gz `
  -RagModel dist\aiflow-0.1.0-models-bge-m3.tar.gz
```

## 3.2 给 Windows CC 的直接提示词

```text
在 Windows 仓库打开 CC。先读 docs/READING_MAP.md、docs/STATUS.md §0/§3/§7、docs/WINDOWS.md。

0. 远端/同步
   - git remote -v：origin 必须是 https://github.com/ChenMJack/aiflow-os.git；不是就
     git remote set-url origin https://github.com/ChenMJack/aiflow-os.git
   - git branch --show-current：必须是 main；如果还是 master：
     git fetch origin; git switch -c main --track origin/main
     如果本地 main 已存在但没跟踪：git switch main; git branch --set-upstream-to=origin/main main
   - git status --porcelain：有本地改动先报告，不要 reset
   - git pull --ff-only; git log --oneline -3（记下 HEAD）

1. 环境
   chcp 65001; $env:PYTHONIOENCODING="utf-8"
   确认有系统 Python 3.10+（仅构建需要；运行不需要）

2. 准备 runtime
   只使用：仓库根 .\aiflow-installer.cmd（首次自动下载/校验/解压，无需系统 Python）
   离线构建：python scripts\bundle_runtime.py --os windows --dev --unpack-to runtime
   .\runtime\aiflow.cmd --version
   .\runtime\aiflow.cmd serve --check         （应显示 10 tools）

3. 全量测试
   .\scripts\test.ps1 full                    （无 FAIL；RAG datasheet 会 skip）

4. 发布包
   python scripts\bundle_runtime.py --os windows --out dist
   记下 dist\aiflow-<ver>-green-pure-windows-x86_64-cp311.zip 和 .sha256

5. 发布包验收
   .\scripts\accept_windows.ps1 -RuntimeZip <上一步 zip> -SkipTests
   期望输出 RESULT: PASS

6. 可选 RAG（只有用户要求时才做）
   python scripts\bundle_rag_addon.py --repo-root . --os windows --torch-version <ver> --out dist
   .\scripts\accept_windows.ps1 -SkipTests -WithRag -RagAddon <addon> -RagModel <模型包>

7. 回报
   贴回：HEAD、pytest 汇总行、accept_windows 的 RESULT/失败步骤、zip 路径 + sha256、完整报错。

约束：不要改脚本；不改公司项目；验收脚本已隔离 USERPROFILE/HOME，不要写真实配置文件；
不要 push；失败先报告，不要自行 reset/强推。
```

## 3.3 发布 Windows 资产

推荐在 Linux 上上传（`gh` 已登录）：

1. 把 `dist\aiflow-...-green-pure-windows-x86_64-cp311.zip` 和 `.sha256` 拷到 Linux 仓库的 `dist/`。
2. 重新生成 `SHA256SUMS`（Linux green-pure + Windows zip + addon + model），再：
   ```bash
   gh release upload v0.1.0 <windows.zip> <windows.zip>.sha256 SHA256SUMS --clobber
   ```
3. 更新 `docs/PORTABLE_DISTRIBUTION.md` §12 的资产表/说明。

Windows 本机也可安装 `gh` 登录后上传，但需要账号凭据；仓库 public 只保证拉取不需要凭据。

## 3.4 一条命令重建 Windows 发布包

```powershell
# 先确认 git status 为空、已 pull 最新 main
.\scripts\rebuild_windows_release.ps1
# 可选 RAG：
.\scripts\rebuild_windows_release.ps1 -WithRag -RagTorchVersion 2.14.1 `
  -RagModel C:\path\aiflow-0.1.0-models-bge-m3.tar.gz
```

脚本依次执行：构建 dev runtime（含 pytest）→ `scripts\test.ps1 full` → 构建发布 zip → `accept_windows.ps1 -RuntimeZip <zip> -SkipTests`，最后打印 zip 路径和 sha256。
**不上传**；把 zip + `.sha256` 拷到 Linux `dist/`，更新 5 行 `SHA256SUMS` 后用 `gh release upload v0.1.0 ... --clobber`。

---

## 4. Windows 特有注意

- 启动器使用 `-P`（不把当前目录加入 `sys.path`），并设置 pywin32 路径；不要手工 `cd` 到 `app/` 再启动。
- 绿色纯净版/`pylib` 下的 `.pyd` 文件在运行中可能被锁；安装/升级 addon 前先停止正在运行的 aiflow/MCP。
- 后台进程用 pid 文件；`aiflow ui`（未来）需要 `ui status/stop`，不要依赖 Windows 服务。
- 测试脚本支持 `.cmd`/`.bat`/`.exe`；`.sh` 在 Windows 上拒绝执行（跨平台门）。
- 跨平台代码要求见 `CLAUDE.md` §0：`pathlib`、`subprocess` 列表、`shell=False`、避免 POSIX-only、注意 CRLF/编码/权限/后台进程。

---

## 5. 故障排查

| 症状 | 常见原因 | 处理 |
|---|---|---|
| `PermissionError` 锁 `_yaml.*.pyd` | 运行中的进程仍加载 yaml | 停 MCP/CC，重开；确认入口惰性导入 |
| addon 安装后 `doctor` 缺依赖 | 构建机 marker 漏目标 Python | 用目标 3.11 重新构建 addon；检查 wheels 数 |
| 路径含中文/空格失败 | 启动器 `cd`/引号问题 | 使用 `aiflow.cmd`；不要手工拼路径 |
| 测试超时 | 主机满载/进程创建慢 | 空闲主机复跑，先排除环境 |

---

## 6. 历史

- 完整验收记录：`docs/archive/windows-legacy/WINDOWS_ACCEPTANCE.md`、`docs/archive/windows-legacy/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`、`docs/archive/windows-legacy/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`。
- 当前测试基线：`docs/STATUS.md` §3。

---

_最后更新：2026-12-04｜已改为绿色纯净版构建/验收流程；补充 GitHub 远端切换与 Windows 发布说明；历史日志在 archive。_