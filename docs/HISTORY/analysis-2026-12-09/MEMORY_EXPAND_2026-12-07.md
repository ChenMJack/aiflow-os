# 记忆检索：opt-in lexical 扩展评测（2026-12-07）

> 层级：分析稿（非基线）｜状态：首轮评测完成｜项目：d8007-real
> 目的：验证 `recall --expand`（模型无关）是否比默认词法检索更好；结果决定是否默认开。

---

## 1. 方法

- 数据集：`docs/analysis/memory_eval_questions_paraphrase.yaml` 的 6 个改写问题。
- 命令：`aiflow recall --project d8007-real --limit 5 --query <q>`，对比 `--expand` 开关。
- 命中判定：top 5 结果的 title/snippet/path 中出现 `expect_any` 任一词。
- **不加载任何模型**；RAG 关闭；只用 memory/索引/词法。

## 2. 结果

| 模式 | 命中 | 明细 |
|---|---:|---|
| 默认词法 | **4/6** | p1、p4、p5、p6 |
| `--expand` | **4/6** | p1、p2、p4、p5 |

- p2（“界面切换的代码在哪个文件？”）扩展后命中；p6（“开机后第一步做什么？”）扩展后丢失。
- 扩展词偏泛：`d8007`、`handoffs`、`architecture`、`firmware`、`common`、`gui` 等，容易把结果拉向泛化路径。
- 无净提升，当前不值得默认开。

**过滤泛化 token 后复测（2026-12-07）**：加入项目/目录/playbook 停用词和命中记录文档频率阈值后，
默认仍 **4/6**，`--expand` 仍 **4/6**（p2 命中、p1 丢失）；扩展词仍有 `analysis`、`board`、`md5`、`font`、
`xdialog` 等噪音。结论不变：保持 opt-in。

## 3. 结论

1. `recall --expand` 保留为 **opt-in**，默认关闭。
2. 泛化 token 过滤已经做了，仍无净提升；下一步若要继续，需要更好的候选选择（rerank/embedding）或更大的题集，而不是继续加词。
3. 本轮没有加载大模型；在 MemAvailable 低于护栏时不建议引入向量/rerank。

---

## 4. 2026-12-08 改版（后续）

`--expand` 已改为**确定性同义/序数扩展**（提交号→commit、统一写法→宏/helper、网络地址→ip、第四轮→round 4），
旧的“从命中记忆锚点补 token”拆为独立开关 `--expand-anchors`（20 题实测 9/20，默认关闭）。
20 题结果：词法 13→16、混合 15→18，MRR 0.735，零回退。
详见 `docs/analysis/MEMORY_EVAL_2026-12-05.md` §6.8。

---

_最后更新：2026-12-08｜旧锚点扩展拆为 `--expand-anchors`；`--expand` 改为同义/序数扩展，20 题混合 18/20。_