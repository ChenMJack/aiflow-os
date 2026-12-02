# Phase 4：RAG 绿色运行时外挂包（计划）

> 层级：L2 计划｜状态：✅ 离线实现；✅ Linux 真实构建/验收 PASS；✅ Windows 实机 PASS（F1/F2/F3 已处理；全量 1623 passed + 51 skipped, 0 failed）｜最后更新：2026-11-30
> 上位：`docs/DECISIONS.md` ADR-081、`docs/PHASE4_BACKLOG.md` §1、`docs/PORTABLE_DISTRIBUTION.md` §2B
> 规则：先 ADR + 测试计划，再实现；真实构建/下载前需用户确认。

---

## 1. 要解决的问题

P4-4 绿色运行时（`runtime/`，python-build-standalone 3.11 + `pylib/`，48MB）**只含 core，不含 RAG**。
现有 RAG 离线包是 cp310、面向 `.venv` 的 `install.sh --with-rag` 路径：

| 包 | 目标 | 现状 |
|---|---|---|
| `aiflow-<ver>-wheels-*-cp310-rag-cpu.tar.gz`（1.8G） | 系统 Python venv | ✅ 已产/已验收（2026-11-24/25） |
| `aiflow-<ver>-runtime-*-cp311.tar.gz`（48MB） | 零 pip 绿色运行时 | ✅ core 已验收（P4-4） |
| **RAG 运行时外挂包（本计划）** | 上述 cp311 runtime | ❌ 不存在 |

**缺口**：公司电脑无 Python / 禁用 venv 时，绿色运行时无法启用 RAG。

---

## 2. 范围

### 做

1. `aiflow/tools/rag_addon.py`：外挂包清单校验、安装/卸载/状态、归档安全解压。
2. `aiflow runtime add-rag`（CLI 子命令）：默认 dry-run？否 —— 显式 `--yes` 才写；`--dry-run` 可预览。
3. `scripts/bundle_rag_addon.sh` + `scripts/bundle_rag_addon.ps1`（Windows 后续）。
4. 契约测试（不联网、不落大数据）。
5. Linux 真实构建 + runtime 冒烟验收；Windows 真机验收单列。

### 不做

- 不改 `bundle_runtime` / `make_bundle` 默认产包行为。
- 不把 RAG 依赖并入 core runtime。
- 不做 CUDA（首版 CPU-only）。
- 不自动联网下载 bge-m3。
- 不拆 Python 包/插件框架；`aiflow[rag]` venv 路径保留。
- 不做 OCR（沿用 ADR-045）。

---

## 3. 包布局与清单

### 3.1 依赖包

```text
aiflow-<ver>-rag-addon-<os>-<arch>-cp311-cpu.tar.gz
└── rag/
    ├── ADDON.json
    ├── SHA256SUMS
    └── wheels/*.whl        # lancedb, sentence-transformers, torch(cpu),
                            # transformers, pymupdf, pdfplumber, tree-sitter...
```

`ADDON.json`（schema v1）：

```json
{
  "schema": 1,
  "kind": "rag-addon",
  "aiflow_version": "0.1.0",
  "python_version": "3.11",
  "implementation": "cp",
  "os": "linux",
  "arch": "x86_64",
  "cpu_torch": true,
  "packages": ["lancedb", "sentence-transformers", "..."],
  "wheel_count": 0,
  "total_bytes": 0,
  "model": {"required": true, "name": "bge-m3", "archive": "aiflow-0.1.0-models-bge-m3.tar.gz"},
  "git_commit": "...",
  "built_at": "..."
}
```

### 3.2 模型包（可选、单独）

```text
aiflow-<ver>-models-bge-m3.tar.gz
└── models/bge-m3/...        # 约 2.2G，MIT
```

模型包与依赖包分开：用户可自备模型、可复用旧包、可跳过重新下载 2.2G。

---

## 4. 安装/卸载语义

```bash
# 预览（默认不写）
aiflow runtime add-rag --from dist/...-rag-addon-linux-x86_64-cp311-cpu.tar.gz --dry-run

# 安装依赖 + 模型
aiflow runtime add-rag --from ...-rag-addon....tar.gz \
  --model-from dist/aiflow-0.1.0-models-bge-m3.tar.gz --yes

# 只装依赖（模型已存在或用户自备）
aiflow runtime add-rag --from ...-rag-addon....tar.gz --yes

# 状态 / 卸载
aiflow runtime add-rag --status
aiflow runtime add-rag --remove --yes
```

规则：

1. 目标 runtime 默认从 `aiflow` 启动器所在目录识别；`--runtime DIR` 显式覆盖。
2. 校验 `ADDON.json`：`schema/kind/python_version/implementation/os/arch` 必须匹配；不匹配拒绝。
3. 安装：运行时自带 `python -m pip --no-index --find-links rag/wheels --target runtime/pylib`；
   失败则回退到逐 whl 解压（纯 zip，不执行包代码）。
4. 模型：解压到 `runtime/app/data/models/bge-m3`；若设置 `AIFLOW_DATA_DIR`，用 `$AIFLOW_DATA_DIR/models/bge-m3`。
5. 幂等：重复安装覆盖 `pylib` 同名文件前记录 manifest；已有模型默认保留（`--force` 才覆盖）。
6. 写 `runtime/RAG.json`（版本/时间/包列表/model 路径/来源 sha256），供 `--status` 与卸载。
7. 卸载：按 `RAG.json` 删除本包安装的顶层目录/文件（不删 `pylib` 中 core 依赖）；模型默认保留，`--remove-model` 才删；删除后 `aiflow serve --check` 仍为 10 工具。
8. 全程不写公司项目；只改工具侧 runtime 目录。

---

## 5. 测试计划（先写测试，再实现）

### 5.1 契约测试（不联网，✅ 已实现 14 条）

`tests/contract/test_rag_addon.py`：

1. `ADDON.json` schema：缺字段/错 kind/错 python/错 os/arch → 拒绝并给出可读错误。
2. 归档安全：`../`、绝对路径、越界 symlink 被拒绝（复用 portable runtime 的安全解压断言）。
3. dry-run：不创建/修改任何文件；报告将安装的 wheel 数、模型大小、目标路径。
4. 安装（fake whl + fake model）：`pylib/` 出现假模块、`RAG.json` 正确、模型落到预期路径。
5. 幂等：二次安装不重复、不丢原 pylib 文件；`--force` 才覆盖模型。
6. 卸载：只删 `RAG.json` 记录项；core 文件保留；`--remove-model` 才删模型。
7. 版本不匹配：cp310 包装 cp311 runtime → 拒绝，错误含 `expected/actual`。
8. 无 RAG 的 core runtime：`python -I -c "import lancedb"` 失败，`aiflow serve --check` 仍 10 工具（证明默认关闭）。
9. `bundle_rag_addon` 的 plan/dry-run：不调用 pip、不下载、文件名/清单符合约定。
10. `rag/SHA256SUMS` 与 wheel 不符 → 拒绝安装。

### 5.2 单元测试（可选）

`tests/unit/test_rag_addon_manifest.py`：清单生成/校验、sha256 汇总、路径归一化。

### 5.3 真实验收（2026-11-30：Linux PASS）

Linux：

0. ✅ 用当前 HEAD 重建 runtime（含 P4-10 CLI、setup 修复、嵌套 rag 修复）。
1. ✅ `bundle_rag_addon.sh --torch-version 2.14.1 --out dist`：524MB / 74 wheels；模型包 1.3GB（解压 2.2GB）。
2. ✅ 解压 runtime → `serve --check`（10 工具，无 RAG）；`setup --dry-run` 指向 `runtime/aiflow`。
3. ✅ `runtime add-rag`：38,676 文件；`doctor` → `rag_deps=ok`、`rag_model=ok`。
4. ✅ `rag index-datasheet`：2 文件 / 106 页 / 164 块 / ready / dim 1024 / 约 200s；检索命中与 C6 基线一致（SPI p54/p53、引脚 p20/p18、NVIC p8、RF_CH p21、CE/CSN p7、ADC p48）。
5. ✅ `--remove`：pylib 2.0GB → 49MB；模型保留；doctor 回到 warn；`serve --check` 仍 10 工具。

证据：`docs/PHASE4_P4-10_REPORT.md` §4。

Windows（2026-11-30，基线 HEAD `6007623` + 修复）：首跑发现 F2（默认 addon 72 wheels 缺 `overrides`，marker `python_full_version < '3.12'` 未按目标 3.11 解析）与 F1（文档路径无法覆盖启动器已加载的 `pylib\yaml\_yaml.cp311-win_amd64.pyd`）。已修复并复验：F1 将 ping/project/memory/handoff_gate 的 yaml 改为惰性导入；F2 构建器按目标 Python 环境做 marker 闭包补齐。最终 runtime 70,128,128 B / addon 73 wheels；文档原命令 `.\aiflow.cmd runtime add-rag` 安装 PASS、`doctor` OK；索引 2 文件/106 页/164 块/1024 维，6/6 检索命中；卸载后 10 工具。证据：`docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`。

---

## 6. 实施顺序（每个原子单元停下报告）

1. **[完成]** ADR-081 + 本计划。
2. **[完成]** `rag_addon.py` 清单/校验/安全解压 + 契约测试（不联网）。
3. **[完成]** `runtime add-rag` CLI + 安装/卸载/状态 + 契约测试。
4. **[完成]** `bundle_rag_addon.sh` 构建脚本 + dry-run 测试。
5. **[完成]** Linux 真实构建 + 验收（2026-11-30 PASS；见 `docs/PHASE4_P4-10_REPORT.md` §4）。
6. **[完成]** Windows 真机验收 PASS（2026-11-30）：F1（惰性 yaml）与 F2（marker 闭包）已修复；文档原命令安装、doctor、检索均通过；空闲主机全量 1623 passed + 51 skipped, 0 failed。见 `docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`。

证据：`docs/PHASE4_P4-10_REPORT.md`、`tests/contract/test_rag_addon.py`（19 passed；另含 runtime setup/embedder/doctor 回归测试）。

---

## 7. 风险与回退

| 风险 | 处理 |
|---|---|
| cp311 缺关键 wheel（torch/lancedb） | 构建前 `pip download --dry-run` 式探测；不行则 pin 兼容版本或升级运行时 Python |
| 2GB 下载/构建时间长 | 默认不产；显式参数；支持 `--from-dir` 复用已有 wheels |
| 模型路径与 `AIFLOW_DATA_DIR` 冲突 | 以 `core.paths.MODELS_DIR` 为准；embedder 同源解析 |
| pip 在 standalone Python 不可用 | 回退纯 whl 解压；契约测试覆盖 |
| 卸载误删 core 依赖 | 只按 `RAG.json` 记录删除；卸载后 10 工具冒烟 |
| 体积/隐私 | 默认关闭；不自动下载；公司数据不进包 |

回退：删除本计划新增文件即可；core runtime 与 venv RAG 路径不受影响。

---

_最后更新：2026-11-30｜Linux + Windows 实机 PASS；Windows 全量 1623 passed + 51 skipped, 0 failed（F3 已消除）。_