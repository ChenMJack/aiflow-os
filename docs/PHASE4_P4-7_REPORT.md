# Phase 4 P4-7 报告：记忆/决策检索增强（recall）

> 层级：L2 报告｜状态：✅ 实现/测试完成｜日期：2026-11-28
> 上位：`docs/PHASE4_BACKLOG.md` P4-7、`docs/DECISIONS.md` ADR-074、`docs/STATUS.md` §1/§5/§7
> 边界：只读；无新依赖；不默认 RAG；不复制公司文档。

---

## 1. 结论

- 新增 `aiflow recall --project <p> --query <q>`，统一检索：
  - vault：`knowledge/`、`requirements/`、`cases/`；
  - workspace：`knowledge/`、`cases/`；
  - 两处 `references/index.json` 元数据。
- 关键词 + anchors（`anchor:uart` / `@uart`）；命中 anchors 加权；决策/code-map 按 `##` 分节。
- 返回 kind/title/path/line/score/anchors/snippet；只读。
- 新增 6 条契约测试；全量 **1595 passed + 1 skipped**。

## 2. 使用

```bash
aiflow recall --project <p> --query uart
aiflow recall --project <p> --query "anchor:dma"
aiflow recall --project <p> --query "@uart"
aiflow recall --project <p> --query uart --limit 5
```

结果按 score 倒序；`total` 为全部命中数，`count` 为返回数。

## 3. 评分

- 正文词频（每词最多 +5）；
- 标题命中 +3；
- anchors 精确命中 +5；
- `anchor:`/`@` 过滤：精确 anchors +6，正文命中 +1，未命中剔除。
- 决策/code-map 分节检索，避免整文件 anchors 串味。

## 4. 测试与冒烟

`tests/contract/test_recall.py`（6 条）：

- 跨 vault/workspace/references 命中；anchors 返回。
- `anchor:isr` / `@dma` 过滤。
- limit/无结果；缺项目/非法项目名。
- 只读：请求前后 vault+workspace 文件字节一致。
- CLI recall 走通。

全量：`pytest -q` → **1595 passed + 1 skipped**（2026-11-28）。

真实冒烟：`/tmp/aiflow-real-vault` 项目 `realcrash`，`--data-root /tmp/aiflow-real-data`，query `version` → 命中 1 条 session，workspace 解析正确。

## 5. 残余与后续

- 关键词 + anchors，不是语义检索；召回依赖 anchors 维护。
- 不建 RAG 索引；RAG 仍可选、默认关闭。
- 不跨项目全局搜索（隐私/噪声）；按项目隔离。
- 不搜 `vault/projects/<p>/docs/` 生成文档；如需再扩展。

---

_最后更新：2026-11-28｜P4-7 实现/测试/真实冒烟完成；未改动公司项目。_