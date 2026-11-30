# Phase 4 P4-10 Windows RAG 绿色运行时验收记录

> 层级：L2 记录｜状态：✅ **PASS**（2026-11-30；修复 F1/F2 后文档路径与功能链路通过；全量 1623 passed + 51 skipped, 0 failed）｜日期：2026-11-30
> 上位：`docs/PHASE4_P4-10_REPORT.md`、`docs/PHASE4_RAG_ADDON_PLAN.md` §5.3、`docs/STATUS.md` §3
> 边界：未写公司项目；只写工具侧 runtime 目录、`E:\aiflow\p410-data`、`dist/`；Windows 工作树改动已提交为 `978d104`。
> 结论：Windows 绿色 RAG 可用。首跑发现 2 个 Windows 缺陷（F1 绿色启动器安装文件锁、F2 addon 漏 marker 依赖），已在 HEAD `6007623` 之上修复并复验：文档原命令 `.\aiflow.cmd runtime add-rag ... --yes` 成功，`doctor` 为 OK，检索命中 p54/p53。F3（主机满载导致的既有测试 120s 超时）已在空闲主机复跑消除：1623 passed + 51 skipped, 0 failed（235.77s）。

---

## 1. 结论

- 基线 HEAD：`6007623c23a5518d9265fee8d34153f4342f3802`；修复为本轮工作树改动（见 §5）。
- 全量测试（修复前，HEAD `6007623`）：**1618 passed + 51 skipped + 1 failed**（898.48s）；唯一失败为既有 `test_offline_assets` 的 120s 超时，根因是主机 CPU 100%（F3），不是代码回归。
- 全量测试（修复后，空闲主机，`fix/p4-10-windows-rag` @ `978d104`）：**1623 passed + 51 skipped, 0 failed**（235.77s；墙钟 14:00:56–14:04:55）。F3 消除。**该基线为 2026-11-30 测试清理/提速前；清理后需复跑（预计 1610 + 51）。**
- 修复后定向回归：**148 passed**（RAG addon / CLI / ping / project / memory / handoff / gate）。
- Runtime：PASS。最终包 70,128,128 B；`--version`、`serve --check` 10 工具、`setup --dry-run` 指向 `...\runtime\aiflow.cmd`。
- Addon：修复后默认构建自动得到 **73 wheels**（含 `overrides`）；无手工补包。
- 安装（文档原命令）：**PASS**。38,667 文件；无 `PermissionError`；模型保留。
- `doctor`：`rag_deps=ok`、`rag_model=ok`、`aiflow doctor: OK`。
- 索引/检索：ready / 2 文件 / 106 页 / 164 块 / dim 1024；6 条查询全部命中预期页。
- 卸载：38,667 文件删除、pylib 63MB、模型保留、`doctor` 回 warn、`serve --check` 仍 10 工具。

**判定**：Windows RAG **PASS**（功能 + 文档路径 + 全量测试 0 failed）。

---

## 2. 环境与资产

### 2.1 环境

- Windows 10 Pro 10.0.19045；16GB 内存（验收期间空闲 1.4~1.9GB）。
- **主机 CPU 100%**：13 个 `Code.exe` + VMware VM 等长期占用；进程创建约 0.3~0.75s/次（20 次 `/usr/bin/true` 6.3s）。
- 构建机 Python：`.venv` Python 3.12.10（仅跑 bundler）；目标运行时 Python 3.11.18。
- Git Bash；`PYTHONIOENCODING=utf-8`；未改系统 pip/pip.conf。
- 网络：`github.com` 不可达（curl 000）；PyPI / `download.pytorch.org` 可达。

### 2.2 输入资产

| 资产 | 大小 | sha256 |
|---|---|---|
| python-build-standalone（缓存复用） | 49,096,635 B | `3e4a35e3c238e5090d36bf95c041d9052bc82d6e298cb912ba7f70f6c66cf81a` |
| bge-m3 模型目录 `data/models/bge-m3` | 2.2GB（`model.safetensors` 2.27GB） | — |

### 2.3 路径

```text
仓库            E:\aiflow\aiflow-git
runtime（首跑）C:\Users\PC\AppData\Local\Temp\aiflow-p410-20261130-1110\runtime
runtime（修正）C:\Users\PC\AppData\Local\Temp\aiflow-p410b-20261130-1135\runtime
runtime（最终）C:\Users\PC\AppData\Local\Temp\aiflow-p410d-20261130-1335\runtime
数据目录        E:\aiflow\p410-data
profile         E:\aiflow\aiflow-git\data\workspaces\wirelessLed_c00b24ab\profile.yaml
PDF             E:\aiflow\aiflow-git\data\workspaces\wirelessLed_c00b24ab\references\
```

---

## 3. 产物

| 包 | 大小 | wheels | sha256 |
|---|---|---|---|
| **runtime（最终，含 F1 修复）** | 70,128,128 B | — | `5a874463e477e063b6541464ad16ab1541c8006eca94a4de2db35d9aec12b330` |
| runtime（仅 ping 修复，已废弃） | 70,128,477 B | — | `4a679aa7c132567c1563ca424115352073cfabe5597927ce72c3d3a85fe35dbd` |
| runtime（首跑，修复前） | 70,127,543 B | — | `684cb44b66c478a28e8a0e1a73ef4ec59c47abb55883143c2a2fd81e66fb9fb1` |
| **addon（最终，修复后默认构建）** | 436,460,278 B | 73 | `811093823b1221c8c4dbda81165c1926038a814a145c76e11dcb6d1cf1b4ed6b` |
| addon（首跑默认构建，缺 `overrides`） | 436,443,158 B | 72 | `283a1cb8ffd068139c6d1dbc6b46be346627b148a0bae413cb9866e4306bf741` |
| addon（手工补齐中间态） | 436,460,405 B | 73 | `3d52992ff1335ae0daff54bd98ee78436cef818e262da57017844d5a06e1ea9a` |
| **bge-m3 模型包** | 1,322,155,745 B | — | `ff711e1e93e4f4f354cd7cfc91c36985e9e259d02e9f0861550182668365601f` |

- 首跑默认 addon 原始包保留在 `E:\aiflow\tmp\p410-original-addon.tar.gz`。
- 最终 runtime 的 `copied_files=484`、`smoke="aiflow 0.1.0"`、`created_at=2026-11-30T05:27Z`。
- `dist/` 已 gitignore，不提交。

---

## 4. 验收步骤与证据

### 4.1 全量测试（Windows 真实基线，修复前）

```powershell
.venv\Scripts\python.exe -m pytest -q
```

```text
1 failed, 1618 passed, 51 skipped, 7 warnings in 898.48s (0:14:58)

FAILED tests/contract/test_offline_assets.py::test_core_bundle_contains_packs_and_excludes_personal
  subprocess.TimeoutExpired: bash scripts/bundle_core.sh ... --allow-dirty
  timed out after 120 seconds
```

- 失败测试是既有 P3-8 契约测试，非 P4-10 新增；单独复跑仍 120s 超时。
- 手工直接运行同一脚本：`bash scripts/bundle_core.sh --out <tmp> --allow-dirty` **exit 0，9m10s**，产出 1,043,607 B core 包。
- 根因是主机负载：`wmic cpu get loadpercentage` = **100**；20 次 `/usr/bin/true` 6.3s、20 次 `cmd /c exit` 7.5s。脚本按 483 个文件逐个 `mkdir`+`cp`，约 966 次进程创建，必然超过测试硬编码的 120s。
- 计数：旧基线 1600 passed + 51 skipped @ `35e41de`；本次含新增测试为 1619 项，1618 passed + 1 failed 数量吻合。
- 修复 F1/F2 新增 4 条契约测试；定向回归 **148 passed**。
- **修复后空闲主机全量复跑**（`date` 记录：14:00:56 开始，14:04:55 结束）：**1623 passed + 51 skipped, 0 failed**，pytest 计时 235.77s。F3 消失，`test_offline_assets` 通过。

### 4.2 重建 Windows runtime

GitHub 不可达，按 `docs/WINDOWS_ACCEPTANCE.md` §11.2 的慢网兜底使用缓存资产：

```powershell
python scripts\bundle_runtime.py --out dist --os windows `
  --asset-file "E:\aiflow\tmp\p44\cpython-3.11.18+20261124-x86_64-pc-windows-msvc-install_only.tar.gz"
```

- `ok=true`；`copied_files=484`；`requirements=[pyyaml>=6.0, mcp>=2.3,<3, pyserial>=3.5]`；`smoke="aiflow 0.1.0"`。
- 最终产物与 sha256 见 §3。

### 4.3 干净目录 runtime 验收（步骤 4）

```powershell
tar -xzf dist\...-runtime-windows-x86_64-cp311.tar.gz -C <clean>
cd <clean>\runtime
.\aiflow.cmd --version
.\aiflow.cmd serve --check
.\aiflow.cmd setup --dry-run
```

| 项 | 结果 |
|---|---|
| `--version` | `aiflow 0.1.0`，rc 0 |
| `serve --check` | `10 tool(s) exposed: brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow`；`running_server none`；`current_fingerprint=373abd7636860d46` |
| `setup --dry-run` | `command = C:\Users\PC\AppData\Local\Temp\aiflow-p410-20261130-1110\runtime\aiflow.cmd`（正确，不是 `python\bin`） |
| `RUNTIME.json` | `os=windows`、`python_version=3.11`、`launcher=aiflow.cmd`、requirements 3 项 |

### 4.4 构建 Windows RAG addon（步骤 3）

```powershell
$env:AIFLOW_PYTHON=".venv\Scripts\python.exe"
python scripts\bundle_rag_addon.py --repo-root . --out dist `
  --os windows --python-version 3.11 --torch-version 2.14.1 `
  --model-from data\models\bge-m3
```

**首跑结果（修复前）**：436,443,158 B / **72 wheels** / sha256 `283a1cb8…`；`torch-2.14.1+cpu-cp311-win_amd64` 已正确下载。

**缺陷 F2**：wheel 集缺 `overrides`。`lancedb 0.41.0` 的元数据为

```text
Requires-Dist: overrides>=0.7 ; python_full_version < '3.12'
```

Windows 本机构建时目标 Python 3.11、构建机 3.12；pip 的 `--python-version/--abi/--platform` 只影响 wheel 标签与 Requires-Python，**环境 marker 仍按构建机 3.12 求值**，因此没有下载 `overrides`。安装器 `pip --no-index` 失败并回退纯解压；运行期 `import lancedb` 报 `ModuleNotFoundError: No module named 'overrides'`，`doctor` 显示 `rag_deps` 未安装。

**修复**：`aiflow/tools/rag_addon_build.py` 新增目标环境 marker 闭包（`_target_marker_environment` / `_missing_marker_requirements` / `_complete_marker_wheels`）。下载后用目标 Python 3.11 的环境解析每个 wheel 的 `Requires-Dist`，对缺失依赖执行 `pip download --no-deps` 补齐，迭代到闭包稳定；`--from-dir` 离线路径只告警、不联网。

**修复后默认构建（最终产物）**：436,460,278 B / **73 wheels** / sha256 `81109382…`，含 `rag/wheels/overrides-7.7.0-py3-none-any.whl`。

### 4.5 安装 RAG（步骤 5）

**首跑（修复前）：FAIL。**

```text
wheel install failed: [Errno 13] Permission denied:
  C:\...\runtime\pylib\yaml\_yaml.cp311-win_amd64.pyd
```

- 已安装部分文件 5,092 个，pylib 64MB→650MB；`--remove --yes` 回退成功（5,092 文件）。
- **缺陷 F1**：`aiflow.cmd` 把 `pylib` 放进 `PYTHONPATH` 并 `python -m aiflow.cli`；`_build_parser()` 无条件导入 `aiflow.tools.project`、`aiflow.tools.memory`、`aiflow.core.handoff_gate`，这些模块在模块级 `import yaml`，于是启动时就加载了 `pylib/yaml/_yaml.cp311-win_amd64.pyd`。Windows 不允许覆盖已加载的 DLL/PYD，安装器的 pip 子进程与纯解压回退都会在同一个文件上失败。Linux 允许覆盖已映射的 `.so`，所以 Linux 验收不会暴露。

**修复**：把 yaml 改为惰性导入，使 CLI 启动（包括 `runtime add-rag`）不再加载 yaml：

- `aiflow/tools/ping.py`：`policy` 改为模块 `__getattr__` + 函数内导入；
- `aiflow/tools/project.py`、`aiflow/tools/memory.py`、`aiflow/core/handoff_gate.py`：`import yaml` 移入实际使用它的函数。

验证：绿色 runtime 内 `import aiflow.cli; _build_parser()` 后 `'yaml' in sys.modules` → **False**（见 `tests/contract/test_rag_addon.py::test_cli_import_does_not_load_yaml`）。

**修复后文档原命令（最终）：PASS。**

```powershell
$env:AIFLOW_DATA_DIR="E:\aiflow\p410-data"
.\aiflow.cmd runtime add-rag `
  --from dist\aiflow-0.1.0-rag-addon-windows-x86_64-cp311-cpu.tar.gz `
  --model-from dist\aiflow-0.1.0-models-bge-m3.tar.gz --yes
```

- `installed=true`、`installed_files=38667`；**无 PermissionError**。
- 唯一 warning：`model already exists; kept`（模型已存在）。
- `runtime add-rag --status`：`installed=true`、`model_present=true`、73 wheels。
- `doctor`：`[✓] rag_deps RAG 依赖已安装`、`[✓] rag_model RAG 模型已就位: E:\aiflow\p410-data\models\bge-m3`、`aiflow doctor: OK`。

### 4.6 真实 PDF 索引（步骤 6）

```powershell
$env:AIFLOW_DATA_DIR="E:\aiflow\p410-data"
$env:HF_HUB_OFFLINE="1"; $env:TRANSFORMERS_OFFLINE="1"
.\aiflow.cmd rag index-datasheet <profile.yaml> --path <references>
```

| 项 | 结果 |
|---|---|
| status | `ready` |
| files_indexed | 2（HC32L110C4UA 69 页 + Si24R1 37 页） |
| pages_total / pages_with_text | 106 / 106 |
| chunks_indexed | 164 |
| model | `bge-m3`，`dim=1024` |
| ocr_required | false |
| 耗时 | 约 9 分钟（Linux 基线约 200s；本机 CPU 满载 + 空闲内存 <1GB） |
| DB | `E:\aiflow\p410-data\rag_db\wirelessLed_datasheet` |

### 4.7 检索比对（步骤 7）

```powershell
.\aiflow.cmd rag search-datasheet <profile.yaml> "<query>"
```

| # | 查询 | top-1 | top-2 | 与 Linux/C6 基线 |
|---|---|---|---|---|
| 1 | `SPI 时序 参数` | **p54** | p53 | 一致 |
| 2 | `引脚定义 P00 P01` | **p20** | p18 | 一致 |
| 3 | `中断 优先级 NVIC` | **p8** | — | 一致 |
| 4 | `RF_CH register channel 2402` | **p21** | — | 一致 |
| 5 | `CE CSN pin function` | **p7** | — | 一致 |
| 6 | `ADC 时钟频率 寄存器` | **p48** | — | 一致 |

6/6 命中；未编造寄存器地址。修复后最终 runtime + 文档原命令安装的再次抽查：`SPI 时序 参数` → **p54 / p53**。

### 4.8 卸载回退（步骤 8）

```powershell
.\aiflow.cmd runtime add-rag --remove --yes
```

| 项 | 结果 |
|---|---|
| removed_files | 38,667 |
| pylib | 1.7GB → **63MB** |
| model | **保留**（`--remove-model` 未用）；`E:\aiflow\p410-data\models\bge-m3` 仍为 2.2GB |
| `RAG.json` | 已删除 |
| `doctor` | `NEEDS ATTENTION`；`[!] rag_deps 未安装 RAG 依赖`（回 warn） |
| `serve --check` | 仍 **10 tools**，`current_fingerprint=373abd7636860d46` |

注：卸载在修正版安装（`p410b`）上执行；最终版（`p410d`）安装后保持可用现场，未再卸载。

---

## 5. 发现的问题与处理

| # | 严重度 | 问题 | 处理 |
|---|---|---|---|
| F1 | 高 | Windows 上从绿色启动器执行 `runtime add-rag` 无法覆盖启动器已加载的 core `.pyd`（`yaml`） | ✅ 已修复：ping/project/memory/handoff_gate 的 yaml 改为惰性导入；新增 `test_cli_import_does_not_load_yaml`；文档原命令复验 PASS |
| F2 | 高 | Windows 本机构建 addon 漏掉 marker 依赖（`overrides`），wheel 集不完整 | ✅ 已修复：构建器按目标 Python 环境做 marker 闭包补齐；默认构建复验 73 wheels；新增 3 条契约测试 |
| F3 | 中（环境） | 既有测试 `test_offline_assets` 在 120s 内无法完成 | ✅ 已消除：空闲主机复跑 **1623 passed + 51 skipped, 0 failed**（235.77s）；未改代码 |

修复涉及文件：

```text
aiflow/tools/ping.py
aiflow/tools/project.py
aiflow/tools/memory.py
aiflow/core/handoff_gate.py
aiflow/tools/rag_addon_build.py
tests/contract/test_rag_addon.py
```

---

## 6. 建议的下一步

1. ✅ **已完成**：空闲主机全量 `pytest -q` → **1623 passed + 51 skipped, 0 failed**（235.77s；14:00:56–14:04:55）。
2. ✅ Linux 侧全量回归 **1673 passed + 1 skipped**；`978d104` + `782feb4` 已合入 master。
3. Windows 用户按修复后的 runtime/addon 使用文档原命令即可；旧 runtime（无 F1 修复）或旧 addon（72 wheels）仍会复现 §4.5/§4.4 的错误。

---

## 7. 现场保留

```text
C:\Users\PC\AppData\Local\Temp\aiflow-p410-20261130-1110\   # 首跑失败现场（RAG 已回退）
C:\Users\PC\AppData\Local\Temp\aiflow-p410b-20261130-1135\  # 修正版安装/索引/检索/卸载现场
C:\Users\PC\AppData\Local\Temp\aiflow-p410d-20261130-1335\  # 最终版：文档原命令安装 + doctor + 检索
E:\aiflow\p410-data\                                        # 隔离数据目录；模型保留；索引在 rag_db
E:\aiflow\tmp\p410-original-addon.tar.gz                    # 首跑默认 addon（72 wheels）
E:\aiflow\tmp\p410-wheels\                                  # 手工补齐的 73 wheels（中间态证据）
E:\aiflow\p410-pytest-windows.log                           # 全量测试日志
E:\aiflow\p410-retest-offline.log                            # 失败测试单跑日志
E:\aiflow\p410-runtime-build.log / build2.log / build3.log
E:\aiflow\p410-addon-build.log / rebuild.log / rebuild2.log
E:\aiflow\p410-addrag-install.log / install2.log / install3.log / install4.log / install5.log
E:\aiflow\p410-index.log / p410-search-1..6.log / p410-search-fixed.log
E:\aiflow\p410-doctor3.log / p410-doctor4.log / p410-doctor-after-remove.log
```

---

_最后更新：2026-11-30｜Windows RAG PASS：F1/F2 已修复并复验（文档原命令安装、doctor OK、检索 p54/p53）；空闲主机全量 1623 passed + 51 skipped, 0 failed（235.77s）。_