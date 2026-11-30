# Phase 4 P4-10：RAG 绿色运行时外挂包（离线实现报告）

> 层级：L2 报告｜状态：✅ 离线安装/构建器已实现；🚧 真实构建与实机验收待做｜最后更新：2026-11-28
> 上位：`docs/DECISIONS.md` ADR-081、`docs/PHASE4_RAG_ADDON_PLAN.md`
> 边界：本报告只覆盖**离线实现**；未联网、未产 1.8G 包、未做 Windows 实机。

---

## 1. 交付

| 文件 | 作用 |
|---|---|
| `aiflow/tools/rag_addon.py` | 清单校验、安全解压、安装/卸载/状态、RAG.json |
| `aiflow/tools/rag_addon_build.py` | 外挂包/模型包构建器（`plan_build`/`build`/CLI） |
| `aiflow/cli.py` | 新增 `aiflow runtime add-rag` |
| `scripts/bundle_rag_addon.sh` / `.py` | 构建入口（默认不产包） |
| `tests/contract/test_rag_addon.py` | 14 条离线契约测试 |

---

## 2. 用法

```bash
# 预览（不写、不联网）
./scripts/bundle_rag_addon.sh --dry-run

# 真实构建（联网 + 约 2GB；需用户确认）
./scripts/bundle_rag_addon.sh --torch-version <X.Y.Z>

# 复用已有 wheels（离线构建）
./scripts/bundle_rag_addon.sh --from-dir <wheels-dir>

# 安装到绿色运行时
aiflow runtime add-rag --from dist/aiflow-0.1.0-rag-addon-linux-x86_64-cp311-cpu.tar.gz \
  --model-from dist/aiflow-0.1.0-models-bge-m3.tar.gz --yes

aiflow runtime add-rag --status
aiflow runtime add-rag --remove --yes [--remove-model]
```

**默认关闭**：`bundle_runtime` / `make_bundle` 行为未改；core runtime 仍 48MB、10 工具、无 RAG。

---

## 3. 实现要点

- **清单校验**：`schema/kind/python_version/os/arch` 必须与 `RUNTIME.json` 匹配；不匹配拒绝。
- **安全解压**：拒绝 `../`、绝对路径、链接/设备；wheel 解压同样拒绝越界成员。
- **安装**：优先用运行时自带 `python -m pip --no-index --find-links ... --target pylib`；pip 不可用/失败时回退纯 zip 解压（不执行包代码）。
- **模型**：默认保留已存在模型；`--force` 才替换；模型路径遵循 `AIFLOW_DATA_DIR`，否则 `runtime/app/data/models/bge-m3`。
- **可回退**：`RAG.json` 记录安装文件；`--remove` 只删记录项，core 文件不动；`--remove-model` 才删模型。
- **失败补偿**：wheel/模型中途失败时写部分 `RAG.json`，可用 `--remove` 回退。
- **绿色运行时 setup**：修复 MCP 注册路径，指向 `runtime/aiflow`（不是不存在的 `runtime/python/bin/aiflow`）；新增 1 条契约测试。
- **不加载 RAG 依赖**：`import aiflow.tools.rag_addon` 不引入 lancedb/sentence-transformers（契约测试验证）。

---

## 4. 测试

```text
pytest -q tests/contract/test_rag_addon.py   → 14 passed
pytest -q                                    → 1665 passed + 1 skipped
```

覆盖：清单/平台/版本匹配、归档穿越、wheel SHA256 校验、dry-run 与 `--yes` 保护、fake wheel + 模型安装、幂等、`--force`、pip 失败回退、卸载保留 core、模型显式删除、status/CLI、import 不加载 RAG、构建 dry-run 与 `--from-dir` 打包、模型单独打包。

---

## 5. 未完成（需用户确认后做）

1. **重建 runtime**：先用当前 HEAD 跑 `scripts/bundle_runtime.sh`，确保 runtime 内含 P4-10 CLI（现有 48MB 包是旧代码）。
2. **真实构建**：cp311 CPU wheels 下载（约 2GB）→ 产 `-rag-addon-...-cp311-cpu.tar.gz` + 模型包。
3. **Linux 验收**：真实 runtime 安装 → `doctor` `rag_deps/rag_model=ok` → 用 HC32L110/SI24R1 PDF 索引/检索 → `--remove` 后回到 10 工具。
4. **Windows 验收**：真机另做；`.ps1` 构建/安装脚本按需补。
5. **文档回写**：验收通过后更新 `docs/STATUS.md` §0 Target 与 `docs/PORTABLE_DISTRIBUTION.md`。

---

## 6. 风险与回退

| 风险 | 现状 |
|---|---|
| cp311 缺 wheel | 构建前需实际下载验证；失败则 pin 版本或升级 runtime Python |
| pip 在 standalone Python 不可用 | 已验证有 `unpack` 回退 + 契约测试 |
| 2GB/2.2GB 体积 | 默认不产；模型包单独；`--from-dir` 可复用 |
| 卸载误删 | 只按 `RAG.json` 记录删除；core 文件保留测试 |
| 模型归属丢失 | 卸载时不删模型是默认；需要时 `--remove-model` 显式删 |

回退：删除本报告新增文件即可；core runtime、venv RAG 路径不受影响。

---

_最后更新：2026-11-28｜P4-10 离线部分完成；真实构建/验收未做。_