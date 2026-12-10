# Phase 4 P4-10：RAG 绿色运行时外挂包（实现 + Linux 验收报告）

> 层级：L2 报告｜状态：✅ 离线实现；✅ Linux 真实构建/验收 PASS（2026-11-30）；✅ Windows 实机 PASS（2026-11-30，F1/F2/F3 已处理）｜最后更新：2026-11-30
> 上位：`docs/DECISIONS.md` ADR-081、`docs/PHASE4_RAG_ADDON_PLAN.md`
> 边界：Linux 已用真实 cp311 runtime + 真实 PDF 验收；Windows 已实机（2026-11-30，见 `docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`）；产物在 `dist/`（gitignored，不提交）。

---

## 1. 交付

| 文件 | 作用 |
|---|---|
| `aiflow/tools/rag_addon.py` | 清单校验、安全解压、wheel SHA256、安装/卸载/状态、RAG.json |
| `aiflow/tools/rag_addon_build.py` | 外挂包/模型包构建器；目标 Python/ABI 约束（cp311） |
| `aiflow/cli.py` | 新增 `aiflow runtime add-rag` |
| `scripts/bundle_rag_addon.sh` / `.py` | 构建入口（默认不产包、CPU-only） |
| `aiflow/tools/portable_runtime.py` | 修复嵌套 `aiflow/cognition/rag` 被误排除的打包 bug |
| `aiflow/cognition/rag/embedder.py` | 模型路径改用 `core.paths.MODELS_DIR`（尊重 `AIFLOW_DATA_DIR`） |
| `aiflow/doctor/checks.py` | 绿色运行时缺 RAG 时提示 `runtime add-rag`，不再提示 `pip -e` |
| `tests/contract/test_rag_addon.py` | 19 条离线契约测试（含 Windows marker/惰性 yaml 回归） |

---

## 2. 用法

```bash
# 预览（不写、不联网）
./scripts/bundle_rag_addon.sh --dry-run

# 真实构建（Linux；本次用 torch 2.14.1+cpu）
./scripts/bundle_rag_addon.sh --torch-version 2.14.1 --out dist

# 复用已有 wheels（离线构建）
./scripts/bundle_rag_addon.sh --from-dir <wheels-dir>

# 安装到绿色运行时
aiflow runtime add-rag --from dist/aiflow-0.1.0-rag-addon-linux-x86_64-cp311-cpu.tar.gz \
  --model-from dist/aiflow-0.1.0-models-bge-m3.tar.gz --yes

aiflow runtime add-rag --status
aiflow runtime add-rag --remove --yes [--remove-model]
```

**默认关闭**：`bundle_runtime` / `make_bundle` 行为未改；core runtime 仍约 48MB、10 工具、无 RAG。

---

## 3. 实现要点

- **清单校验**：`schema/kind/python_version/os/arch` 必须与 `RUNTIME.json` 匹配；不匹配拒绝。
- **安全解压**：拒绝 `../`、绝对路径、链接/设备；wheel 解压同样拒绝越界成员。
- **安装**：优先用运行时自带 `python -m pip --no-index --target pylib <wheels>`；pip 失败时回退纯 zip 解压（不执行包代码）。
- **模型**：默认保留已存在模型；`--force` 才替换；模型路径遵循 `AIFLOW_DATA_DIR`，否则 `runtime/app/data/models/bge-m3`。
- **可回退**：`RAG.json` 记录安装文件；`--remove` 只删记录项，core 文件不动；`--remove-model` 才删模型。
- **失败补偿**：wheel/模型中途失败时写部分 `RAG.json`，可用 `--remove` 回退。
- **绿色运行时 setup**：MCP 注册指向 `runtime/aiflow`（不是不存在的 `runtime/python/bin/aiflow`）。
- **cp311 下载**：Linux 构建也强制 `--python-version 311 --abi cp311`，不再误用构建机 3.10。

---

## 4. Linux 真实构建与验收（2026-11-30）

### 4.1 产物

| 包 | 大小 | sha256 |
|---|---|---|
| `aiflow-0.1.0-runtime-linux-x86_64-cp311.tar.gz` | 48MB | `ebf6430890742278da986cd43630638b5880cb970038716cf0823e9d333ad871` |
| `aiflow-0.1.0-rag-addon-linux-x86_64-cp311-cpu.tar.gz` | 524MB / 74 wheels | `e7d843298c714a7dcbf507b4ef68e5094544310ad6f5e405f6603bb963d89d09` |
| `aiflow-0.1.0-models-bge-m3.tar.gz` | 1.3GB（解压 2.2GB） | `c8f2de08a6e8fd81d96c82ab028046f2f3a84d1b5a0a16e786a92182a3f06499` |

- runtime：Python 3.11.18；pip 26.3；`serve --check` → 10 tools；`setup --dry-run` 注册 `.../runtime/aiflow`。
- addon：`torch-2.14.1+cpu-cp311`；`lancedb`/`sentence-transformers`/`pymupdf` 等全部 cp311/abi3。
- 构建时发现并修复：runtime 打包把任意 `rag` 目录都排除，导致 `aiflow.cognition.rag` 缺失；现在只排除顶层 `rag/`，嵌套模块保留（契约测试覆盖）。

### 4.2 安装

```bash
AIFLOW_DATA_DIR=<data> ./aiflow runtime add-rag \
  --from ...-rag-addon-linux-x86_64-cp311-cpu.tar.gz \
  --model-from ...-models-bge-m3.tar.gz --yes
```

结果：`installed=true`、`installed_files=38676`、模型 `installed_by_addon=true`；`pylib` 约 2.0GB，模型解压 2.2GB。
`doctor`：`rag_deps=ok`、`rag_model=ok`；`serve --check` 仍 10 tools。

### 4.3 索引与检索（HC32L110 + SI24R1，离线）

索引：`ready`、`files_indexed=2`、`pages_total=106`、`chunks_indexed=164`、耗时约 200s、`ocr_required=false`、模型 dim 1024。

| 查询 | top-1 / top-2 |
|---|---|
| `SPI 时序 参数` | p54 / p53 |
| `引脚定义 P00 P01` | p20 / p18 |
| `中断 优先级 NVIC` | p8 |
| `RF_CH register channel 2402` | p21 |
| `CE CSN pin function` | p7 |
| `ADC 时钟频率 寄存器` | p48 |

与 C6 基线一致；未编造寄存器地址。

### 4.4 卸载

`runtime add-rag --remove --yes`：删除 38,676 个记录文件；`pylib` 从 2.0GB 回到 49MB；模型默认保留；`doctor` 回到 warn（提示 `runtime add-rag`）；`serve --check` 仍 10 tools。

---

## 5. 测试

```text
pytest -q tests/contract/test_rag_addon.py   → 19 passed
pytest -q                                    → 1660 passed + 1 skipped（清理死测试后）
```

覆盖：清单/平台/版本匹配、归档穿越、wheel SHA256、dry-run 与 `--yes`、fake wheel + 模型安装、幂等、`--force`、pip 失败回退、卸载保留 core、模型显式删除、status/CLI、import 不加载 RAG、构建 dry-run/from-dir/模型单独打包、cp311 目标参数、Windows marker 闭包、CLI 启动不加载 yaml。

---

## 6. Windows 结果与剩余

1. **Windows 实机验收 PASS（2026-11-30）**：首跑发现 **F1**（绿色启动器 `runtime add-rag` 无法覆盖已加载的 core `.pyd`）与 **F2**（Windows 本机构建 addon 漏 `overrides`）；已修复（惰性 yaml + 构建器 marker 闭包）并复验：文档原命令安装成功、`doctor` OK、检索 p54/p53。详见 `docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`。
2. **Windows 基线**：修复后空闲主机 `pytest -q` → **1623 passed + 51 skipped, 0 failed**（235.77s；测试清理前基线）；修复前 1618 passed + 51 skipped + 1 failed（F3）已消除；修复新增 4 条契约测试，定向回归 148 passed。
3. **真实项目长期使用**：RAG 体积/索引耗时/卸载后的 pylib 覆盖风险需在真实项目观察。

### 6.1 Windows 实机结果摘要（2026-11-30，基线 HEAD `6007623` + 本轮 F1/F2 修复）

| 项 | 结果 |
|---|---|
| runtime（最终） | 70,128,128 B，sha256 `5a874463…`；`--version`、10 工具、`setup --dry-run` 均 PASS |
| addon（最终默认构建） | 436,460,278 B / 73 wheels / `81109382…`；含 `overrides`（F2 已修） |
| 首跑缺陷 | 默认 72 wheels 缺 `overrides`（F2）；文档路径 `PermissionError: ...pylib\yaml\_yaml.cp311-win_amd64.pyd`（F1）——均已修复 |
| 模型包 | 1,322,155,745 B，sha256 `ff711e1e…` |
| 安装（文档原命令） | **PASS**：38,667 文件；无 PermissionError；`doctor` → `rag_deps=ok`、`rag_model=ok` |
| 索引 | ready / 2 文件 / 106 页 / 164 块 / dim 1024 / ocr=false（约 9 分钟） |
| 检索 | 6/6 命中：p54/p53、p20/p18、p8、p21、p7、p48；修复后安装再抽查 p54/p53 |
| 卸载 | 38,667 文件；pylib 63MB；模型保留；`doctor` 回 warn；10 工具 |
| 定向测试 | 148 passed（含新增 4 条：marker 闭包 3 + CLI 不加载 yaml 1） |
| 全量测试（空闲主机） | ✅ 1623 passed + 51 skipped, 0 failed（235.77s；14:00:56–14:04:55） |

结论：**Windows RAG PASS**；全量测试 0 failed，F3 已消除。

---

## 7. 风险与回退

| 风险 | 现状 |
|---|---|
| cp311 缺 wheel | ✅ Linux 74 wheels / Windows 73 wheels；torch cp311 CPU 可用 |
| pip 在 standalone Python 不可用 | ✅ runtime pip 26.3 可用；仍有 unpack 回退 |
| runtime 打包漏模块 | ✅ 已修复嵌套 `rag/` 误排除并加测试 |
| Windows 文件锁（F1） | ✅ ping/project/memory/handoff_gate 的 yaml 改为惰性导入；`import aiflow.cli` 不加载 yaml 有测试 |
| 跨 Python marker 依赖（F2） | ✅ 构建器按目标 Python 环境补 marker 闭包；Windows 补上 `overrides`（72→73 wheels） |
| Windows 全量测试超时（F3） | ✅ 已消除：空闲主机 1623 passed + 51 skipped, 0 failed（235.77s） |
| 模型路径不一致 | ✅ embedder 改用 `MODELS_DIR`，与 doctor/安装器一致 |
| 2GB/2.2GB 体积 | 默认不产；模型单独；`--from-dir` 可复用 |
| 卸载误删 | 只按 `RAG.json` 记录删除；本次 38,676 文件删除后 core 10 工具正常 |

回退：`runtime add-rag --remove --yes`；core runtime 与 venv RAG 路径不受影响。

---

_最后更新：2026-11-30｜P4-10 Linux + Windows 实机 PASS（F1/F2 已修）；Windows 空闲主机全量 1623 passed + 51 skipped, 0 failed。_
