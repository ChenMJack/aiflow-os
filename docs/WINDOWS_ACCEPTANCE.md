# Windows 真机验收（C3，历史操作参考）

> 层级：L2 操作｜状态：✅ 2026-11-25 Windows core+wheels+RAG 真机通过｜最后更新：2026-11-27
> **v4 说明**：本文是执行层/打包的操作参考；C3/C6 标签为历史。当前产品/角色/记忆以 `docs/BLUEPRINT.md`、`docs/STATUS.md` 为准。
> 上位：`docs/PORTABLE_DISTRIBUTION.md` §9/§10、`TESTING.md` §8。
> 目标：在 Windows 上一条命令完成 C3 验收；不碰真实 `%USERPROFILE%\.claude.json`，不写公司项目。
> 结果：`RESULT: PASS` @ `407000a`；pytest 1261 passed + 19 skipped；离线安装 → 10 tools；RAG `torch 2.14.1+cpu` / `embed_texts` 1024 维；真实 `~/.claude.json` 哈希未变。C6 Windows 复验 @ `7505ecd` 见 §10。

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
- 全量 pytest：**1211 passed, 18 skipped**（Windows）。
- Windows 验收：`accept_windows.ps1 -WithRag -TorchVersion 2.14.1 -SkipTests` → `RESULT: PASS` @ `7505ecd`；`torch 2.14.1+cpu`；`embedding_dim 1024`；10 tools；真实 `~/.claude.json` 未变。
- C6 样本：把 `wireless led\资料` 下的 HC32L110C4UA（69 页）与 SI24R1（37 页）用 `reference add --copy` 放入 `wirelessLed_c00b24ab\references`。
- 离线索引：`status=ready`、`files_indexed=2`、`pages_total=106`、`pages_with_text=106`、`chunks_indexed=164`、`dim=1024`、`ocr_required=false`，约 207s。
- 检索命中：HC32 SPI p54/p53、引脚 p20/p18、NVIC p8、存储区 p25、ADC p48；SI24R1 SPI p17/p18、RF_CH p21、CE/CSN p7；`output power setting` top-3 落 p27（p26 未进前三）；`GPIO 寄存器` 返回概述页，无编造寄存器地址。
- `rag status`：wirelessLed code 107 rows / 1024 / stale=false；datasheet 164 rows / 1024 / stale=false。
