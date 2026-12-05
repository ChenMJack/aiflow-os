# 记忆检索评测（d8007-real，2026-12-05）

> 层级：分析稿（非基线）｜状态：P1 首次评测｜问题集：`docs/analysis/memory_eval_questions_d8007.yaml`
> 目的：记忆库变厚后，检索是否真的更快/更准；为向量检索与生命周期提供基线。

---

## 1. 方法

- 项目：`d8007-real`（真实项目记忆：knowledge/handoffs/decisions/audits）。
- 问题集：10 个自然语言问题（入口/构建/最高风险/部署/IP/需求验收/补丁/指针审计/上次 change/结构）。
- 指标：`recall@5`（top-5 中是否出现期望证据 token）、`memory hit`（top-5 是否有 `memory.jsonl` 结果）。
- 命令：

```bash
AIFLOW_DEV_REPO=$PWD PYTHONPATH=$PWD:runtime/pylib \
  runtime/python/bin/python3 scripts/memory_eval.py \
  --project d8007-real \
  --questions docs/analysis/memory_eval_questions_d8007.yaml --top-k 5
```

- 数据准备：`aiflow project memory backfill --project d8007-real`（把已有 handoffs/requirements/knowledge 导入 `memory.jsonl`；44 个文件，可重复执行）。

---

## 2. 结果（三段对比）

| 阶段 | recall@5 | memory hit | 说明 |
|---|---:|---:|---|
| backfill 前（memory.jsonl 为空） | 2/10（20%） | 0/10（0%） | 旧文档/索引只能词法命中少数问题 |
| backfill 后（44 条记录） | 5/10（50%） | 6/10（60%） | memory 结果进入 top-5，但中文问法仍有词法缺口 |
| + CJK 2-gram 扩展 | **10/10（100%）** | **10/10（100%）** | 无依赖的 2-gram 让"入口/指针/结构"等问法命中 |

最终逐题：

| id | 问题 | hit | memory |
|---|---|---|---|
| q1 | 入口和初始化链 | ✅ | ✅ |
| q2 | 构建工程和部署链 | ✅ | ✅ |
| q3 | 指针/健壮性最高风险 | ✅ | ✅ |
| q4 | GUI 主循环/PLC 扫描 | ✅ | ✅ |
| q5 | 板卡 IP/部署目录 | ✅ | ✅ |
| q6 | 上次 change 验收标准 | ✅ | ✅ |
| q7 | P1–P6 补丁结论 | ✅ | ✅ |
| q8 | 内存安全/指针审计 | ✅ | ✅ |
| q9 | 上次 change 的窗口 | ✅ | ✅ |
| q10 | 项目结构/模块分层 | ✅ | ✅ |

---

## 3. 解释（中立）

- **backfill 是必需的第一步**：新记忆流对老项目是空的；不导入已有 handoffs/knowledge，检索不会变好。44 条记录覆盖了已有项目资产。
- **纯词法对中文问法不够**：中文问题按空格切分会变成一个长 token；加 2-gram 后，`入口`/`指针`/`结构` 等短词能命中，这是本轮从 50% 到 100% 的主要原因。2-gram 是无依赖、可解释的折中，不是语义理解。
- **10/10 只代表这 10 个问题**：问题与期望 token 是固定的，memory 里确实有对应证据；这不是通用语义检索基准，也不能证明向量/RAG 不必要。
- **memory 结果已进入 top-5**：说明 `recall` 的合并/排序（类型/新鲜度/锚点）工作正常；下一步应做"证据正确性"和"是否引用旧结论"的更严格评测。

---

## 4. 向量记忆索引与混合检索（2026-12-05）

- 建索引：`aiflow project memory index --project d8007-real` → 44 条，`data/rag_db/d8007-real_memory`（bge-m3 + LanceDB）。
- `recall --rag` 现在同时检索 memory LanceDB，并与词法结果按 `memory_id` 合并：已有记录加分，新记录标 `sources: ["memory-rag"]`。
- 10 题集：词法 10/10；混合仍 **10/10**（已饱和，不退化）。
- 同义改写 6 题（`memory_eval_questions_paraphrase.yaml`）：词法 **3/6**，混合 **4/6**；p2“界面切换”→“winOtherSetMenu” 被向量补上。
- p3“安全隐患”、p5“网络地址”仍 top-5 miss，但**直接向量查询**能命中：
  - `malloc 未判空` → 0.6535（Scope 报告）
  - `192.168.31.78 板卡 IP` → 0.5013（编译部署验证）

  说明索引覆盖没问题，缺的是“自然语言问法 → 正确记录的排序”；下一步是 rerank/查询扩展/扩题集。

---

## 5. 局限与下一步

- 固定 10 题 + 6 题改写、单项目；需要扩到 30-50 题和第二个项目。
- 期望 token 匹配不等于答案正确；需要人工/LLM 判定"引用是否正确、是否过期"。
- 向量索引已有，但自然语言改写仍可能排在 top-5 外；需要 rerank / 查询扩展。
- 尚未做记忆生命周期（supersede/review_at/冲突）；旧结论可能和新结论同时命中。下一步：
  1. rerank / 查询扩展，把“安全隐患→malloc”“网络地址→IP”这类排序补上；
  2. 生命周期（supersede/review_at/去重合并）；
  3. 扩题集 + 证据正确性判定。

---

_最后更新：2026-12-05｜P1 首次评测；命令复现见上；问题集与脚本已入库。_