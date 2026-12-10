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

## 6. 扩题集复测（2026-12-08）

- 问题集：`docs/analysis/memory_eval_questions_paraphrase.yaml` 从 6 题扩到 **20 题**（p1–p6 原样保留，新增 p7–p20，覆盖产品/部署/最小防御/菜单回绕/加固/构建/服务验收）。
- 公平性：新增题目的 `expect_any` token 已逐条核对，均存在于 active memory 的 summary/anchors 中；不是“库里没有答案”的题。
- 命令（词法 / 混合）：

```bash
AIFLOW_DEV_REPO=$PWD PYTHONPATH=$PWD:runtime/pylib \
  runtime/python/bin/python3 scripts/memory_eval.py --project d8007-real \
  --questions docs/analysis/memory_eval_questions_paraphrase.yaml --top-k 5 \
  --vault-root /home/embedsky/aiflow-real-8007/vault [--rag]
```

### 6.1 汇总

| 模式 | recall@5 | memory hit |
|---|---:|---:|
| 词法（无 RAG） | **13/20（0.65）** | 19/20（0.95） |
| 混合（`--rag`） | **15/20（0.75）** | 20/20（1.0） |

对比旧 6 题（2026-12-05）：词法 3/6、混合 4/6；扩题后混合 0.75，说明旧结论“混合略优”在更大题集上成立，但**不是单调变好**。

### 6.2 逐题变化（词法 → 混合）

| 变化 | 题目 |
|---|---|
| 混合新增命中 | p1（入口）、p5（板卡 IP）、p6（开机第一步）、p7（产品）、p18（GUI 底层） |
| 混合回退 | p3（安全隐患）、p13（round 4 文件）、p14（加固要求） |
| 两种模式均未命中 | p12（统一写法宏）、p17（提交号） |

### 6.3 回退原因（top-5 实测）

- **p3**：词法第 5 位是 `scope: Scope 报告 — 指针/健壮性评审`（snippet 含 `malloc`）；混合后向量加分把 `Open questions`（含“野指针”，但不含 `malloc/strcpy/未判空/内存`）推到第 1，scope 文档掉出 top-5。
- **p13**：词法第 5 位是 `impact: round 4`（snippet 含 `winFilePath.c`）；混合后该记录被多篇 winOtherSetMenu 记录挤出。
- **p14**：词法命中 `requirement: 窗口文件防御性加固`；混合后 `D8007 部署流程要求` / `Scope 报告` 等被向量加分顶到前面。
- 结论：**向量按 `memory_id` 加分后不重排，会打乱原本正确的词法序**；缺的是 rerank（向量候选 → 二次排序），不是索引覆盖。

### 6.4 未命中题

- p12：期望 `TREEVIEW_SetWrapBoth`，该 token 只在 3 条记录里、且这些记录与题面（“统一写法/宏”）没有词法交集。
- p17：期望 `4db0514`，所在 followup 记录（`Git / build：TREEVIEW_SetWrapBoth 宏重构`）与题面（“提交号”）无词法交集；正文 token `commit:` 也未被问法命中。

### 6.5 下一步（有证据）

1. ✅ **混合检索 rerank（2026-12-08 已实现，见 §6.6）**：改为“词法序权威、向量只补空位/同分 tie-break”；20 题回归 ≥15 且 p3/p13/p14 不退化。
2. 扩到第二个项目 / 30–50 题；补“答案是否正确/是否过期”的人工判定。
3. 题面里可以把 `提交号/commit` 这类词加入同义归一（属于查询扩展，需单独评测）。
4. 可选 cross-encoder reranker（addon，未安装时 no-op）；先用真实使用数据决定是否需要。

### 6.6 稳健融合复测（2026-12-08）

实现：`recall --strategy auto|lexical|hybrid|rerank`；向量结果不再 `score += vector_score*20`，
而是——已有词法命中只附加 `vector_score`（同分 tie-break），向量-only 排在所有词法命中之后且只补空位；
合并后对摘要完全相同的记忆去重；输出带 `strategy` 与 `lexical_score/vector_score/rerank_score/sources`。

| 模式 | recall@5 | memory hit | MRR | precision@1 |
|---|---:|---:|---:|---:|
| 词法 | 13/20（0.65） | 19/20 | 0.520 | 0.45 |
| 混合（新融合） | **15/20（0.75）** | 20/20 | **0.545** | 0.45 |

逐题对比（相对词法）：
- 新增命中：p1（同分 tie-break 把 `Project analysis` 提到第 4）、p7（词法只有 2 条，向量补 3 条空位）。
- **p3/p13/p14 不再回退**：向量-only 分数低于所有词法命中，词法第 5 名保留。
- 仍失败：p12（“统一写法”与 `TREEVIEW_SetWrapBoth` 无词法交集）、p17（“提交号”与 `4db0514` 记录无交集）、
  p5/p6/p18（正确记录在词法 top-5 之外，但向量 top-5 也不含它们；见 §6.3 的相似度重叠）。

结论：在**不引入重模型**的前提下，`--rag` 从“净 +2 但 3 题回退”变为“净 +2 且零回退”；
下一步若仍要提升概念问法，应做查询扩展或可选 cross-encoder rerank，而不是继续调阈值。

### 6.7 本机 cross-encoder 实验（2026-12-08，未进发布包）

模型：`BAAI/bge-reranker-base`（ModelScope 下载，1.06GB，`data/models/bge-reranker-base`，gitignore）。
环境：CPU（8 核）、`sentence-transformers 6.3.0`，加载 2.8s、RSS 约 1.1GB。

两种接法对比（同一 20 题、top-5）：

| 方案 | recall@5 | MRR | precision@1 | 20 题耗时 |
|---|---:|---:|---:|---:|
| 词法 | 13 | 0.520 | 0.45 | — |
| 词法+向量（稳健融合） | **15** | 0.520–0.545 | 0.40–0.45 | 向量检索 + bge-m3 |
| 全候选并集 rerank（词法 20 + 向量 20 → reranker） | 14 | 0.650 | 0.60 | 2m43s |
| **只重排融合后 top-5** | **15** | **0.677** | **0.65** | **29.7s**（≈1.5s/问，含加载） |

关键结论：
- **reranker 擅长排序，不擅长召回**：p13/p14 从第 5/2 名直接升到第 1（0.99 / 0.99），p4/p8/p16 也回到第 1；
  MRR/P@1 显著提升。
- **全并集 rerank 反而掉 recall（15→14）**：p3 的证据在 doc snippet 里，reranker 看不到全文，
  被 risks 记录挤出 top-5；同时 20 题耗时 2m43s，不适合交互。
- **只重排融合后 top-5 是最佳接法**：候选集不变 → recall 不降（15/20），只改顺序；
  延迟约 1.5s/问，只有重模型成本。
- reranker 无法补“候选里没有”的题：p5/p6/p18/p12/p17 仍 miss；要解决需扩大候选或查询扩展。

已集成（2026-12-08）：`recall --strategy rerank` / `memory_eval --strategy rerank`。
实现只重排**融合后的 top-k**，不改变候选集；模型路径 `AIFLOW_RERANK_MODEL` 或
`data/models/bge-reranker-base`，未安装则回退 hybrid；模型不进基础包/发布包。

内存表现（本机 10GB、VS Code 约 3.3GB）：
- 两阶段实验（先 bge-m3 取候选，再单独进程 rerank）达到上表 15/20、MRR 0.677。
- 单进程 `recall --strategy rerank` 同时加载 bge-m3（2.2GB）+ reranker（1.1GB）时，
  系统可用内存从 ~4.0GB 继续下降；bge-m3 的 4GB 护栏会拒绝后续向量检索，
  此时退化为“词法 + 重排”（13/20、MRR 0.585、P@1 0.55）。
- 因此 rerank 默认护栏 `AIFLOW_RERANK_MIN_FREE_MB=2000`；内存不足时自动回退，
  不阻塞 recall。16GB 以上机器可同时启用 hybrid + rerank。

### 6.8 确定性同义/序数扩展（2026-12-08）

`recall --expand` 改为**同义词 + 中文序数归一**，不加载模型：
- 提交号/提交/版本号 → `commit`
- 统一写法/统一使用/封装 → `宏`、`helper`；写法 → `宏`
- 网络地址/地址 → `ip`（ASCII 整词边界，避免命中 `script`）
- 第 N 轮/项/步 → `round N` / `item N` / `step N`
- 查询里已出现的单字目标词（如“宏”）补回词表

展开词固定 +6（出现即加一次，不按次数刷分）；旧锚点扩展改为独立开关 `--expand-anchors`。

| 模式 | recall@5 | MRR | precision@1 |
|---|---:|---:|---:|
| 词法（无扩展） | 13 | 0.520 | 0.45 |
| 词法 + 同义扩展 | **16** | **0.710** | **0.65** |
| 混合（稳健融合，无扩展） | 15 | 0.545 | 0.45 |
| **混合 + 同义扩展** | **18** | **0.735** | **0.65** |
| 词法 + 旧锚点扩展 | 9 | 0.323 | 0.25 |

- 新增命中：p5（网络地址→ip）、p12（统一写法→宏/helper）、p17（提交号→commit）；p13 从第 5 升到第 1。
- 零回退；仍 miss：p6（开机→app_init，属于项目函数名，未做硬编码）、p18（图形界面→SDL，属于项目术语）。
- 旧锚点扩展在 20 题上明显有害（9/20），因此拆成独立开关、默认关闭。

### 6.9 holdout 验证（2026-12-08）

新造 10 题（`docs/analysis/memory_eval_questions_holdout.yaml`），避开调参用过的说法，
预期 token 已核对存在于 active memory。

| 模式 | recall@5 | MRR | precision@1 |
|---|---:|---:|---:|
| 词法（无扩展） | 7/10 | 0.508 | 0.40 |
| 词法 + `--expand` | **8/10** | **0.533** | 0.40 |

- 扩展补上 h7（“第三轮” → `round 3`），其余题无回退。
- 未命中 h1（aarch64）和 h9（host/target）是原有词法缺口，不是扩展造成。
- 混合模式未跑：当时 MemAvailable 3763MB < 4000MB 护栏；不能为一次评测关闭内存护栏。
- 结论：同义/序数扩展在这 10 题上**没有过拟合迹象**；但样本小、单项目，仍保持 opt-in，
  下一轮需要第二项目或更大 holdout。

### 6.10 第二项目 holdout（2026-12-09）

目的：换一个领域，验证检索/扩展是否只对 d8007 有效，**不拿它调参**。

- 项目：`/opt/App/Check_Rk/v1`（RK3568 Qt 产线测试工具，与 D8007 不同领域）。
- 方法：临时 vault `/tmp/aiflow-holdout2/vault`，`project attach` 后把真实文档
  `arch.md`/`User.md`/`file.md` 放到 `knowledge/sessions/` 与 `knowledge/code-map.md`，
  `project memory backfill` 得到 3 条记忆 + 3 份文档。
- 10 个问题覆盖平台/扩展方式/页面生命周期/防误操作/PLC/日志/资源管理/回环/断电保护/UI 方式；
  题集与复现步骤见 `docs/analysis/memory_eval_questions_checkrk.yaml`；预期 token 已核对存在于文档。

| 模式 | recall@5 | MRR | precision@1 |
|---|---:|---:|---:|
| 词法（无文档导入） | 6/10 | 0.483 | 0.40 |
| 词法 + `--expand`（无导入） | 6/10 | 0.483 | 0.40 |
| 文档导入后词法 | 8/10 | 0.683 | 0.60 |
| 文档导入后混合（`--rag`） | 8/10 | **0.750** | **0.70** |
| 文档导入后混合 + `--expand` | 8/10 | 0.750 | 0.70 |
| **文档导入后 rerank（`--strategy rerank` + `--expand`）** | **8/10** | **0.800** | **0.80** |

> 混合在内存 4547MB 时补跑；此前 3948MB 被 4GB 护栏拒绝。向量改善排序（MRR/P@1），不增加 recall；
> rerank 再把 MRR 0.750→0.800、P@1 0.70→0.80（recall 仍 8/10），10 题约 32s（含 bge-m3 + reranker 加载）。
> `--expand` 在这 10 题上仍无变化。

- **扩展没有回退**，但也没有带来增益：本次问法不包含调参用的同义/序数（提交号/统一写法/网络地址/第N轮）。
- 未命中 c3/c4/c6/c9 的原因是“问法 vs 文档措辞”差异：`误触` vs `防误操作/防抖`、
  `日志格式` vs `CSV`、`断电保护` 相关问题被大量 GPIO 记录稀释。
- 结论：**跨项目原始词法基线只有 6/10**；用 `memory import-docs` 导入真实文档后到 **8/10**，
  混合再把 MRR 从 0.683 提到 0.750、P@1 从 0.60 提到 0.70，rerank 再提到 MRR 0.800/P@1 0.80（recall 均不变）。
  仍低于 d8007 的 16/20，但差距主要来自记忆覆盖与问法差异；不在这 10 题上调参，
  下一步用真实项目使用验证，而不是继续加同义词或阈值。

### 6.11 文档导入 memory（2026-12-09）

命令：`aiflow project memory import-docs --project <p> --path <file-or-dir> [--dry-run]`

- 按 Markdown 标题与编号标题（`##` / `1.2 xxx`）切 section；
- summary 保留 section 正文，最多 600 字（不是只留首行）；
- anchors = 文件名 + 标题 + 行内代码 / 文件路径 / CamelCase / `GPIO\d+`；
- 走 `append_memory` 的 hash + summary 去重，可重复执行；
- `resume`/`brief` 的 recent memory 排除 `stage=docs-import`，避免 28 条文档记忆淹没任务记忆。

Check_Rk（第二项目，同一 10 题）两步对比：

| 导入方式 | recall@5 | MRR | P@1 |
|---|---:|---:|---:|
| 不导入（仅原文档） | 6/10 | 0.483 | 0.40 |
| 只存“标题+首行” | **3/10**（负结果） | 0.250 | 0.20 |
| **保留 section 正文（≤600 字）** | **8/10** | **0.683** | **0.60** |
| 保留正文 + 混合（`--rag`） | **8/10** | **0.750** | **0.70** |
| 保留正文 + rerank（`--strategy rerank`） | **8/10** | **0.800** | **0.80** |

- 只留首行会生成大量“空洞记忆”，把原本命中全文的文档挤出 top-5；**必须保留正文**。
- 保留正文后，`--expand` 仍是 8/10（无回退）；剩余 c8/c9 未命中（485 回环/GPIO28/97 被其他 GPIO 记录稀释）。
- 结论：文档导入能显著改善新项目冷启动（6→8），但前提是 section 内容完整；不作为默认自动导入，保持显式命令。

---

_最后更新：2026-12-09｜§6.11：`memory import-docs` 保留 section 正文后，Check_Rk 6/10→8/10、MRR 0.683；仅首行会降到 3/10。_