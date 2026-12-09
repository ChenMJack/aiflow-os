# 当前状态（唯一证据/状态源）

> 层级：L2 状态｜状态：✅ 当前有效｜最后更新：2026-12-09
> 本文只写**当前焦点、证据、未证明项、下一步**；历史见 `docs/archive/2026-12-09-reset/STATUS.md` 与 `docs/archive/`。

---

## 0. 当前焦点

见 `docs/FOCUS.md`：**收窄为“嵌入式项目侧车”，验证相对“CC + 原生 auto memory + 好的
AGENTS.md/CLAUDE.md”的多会话价值；验证前停止新增功能。**

- 阶段：文档/结构 reset 完成 + 方向收窄（ADR-099）→ 待做 2–3 次真实会话验证。
- 核心赌注：项目配方（build/run/flash/debug）、结构化记忆、零写入/可移植。
- 明确不做：通用 AI OS/多 agent、通用 RAG/图谱、新角色/剧本/UI/RAG 默认路径、
  小评测集调参、无假设的测试。

---

## 1. 已验证（证据）

### 1.1 真实 A/B：Tool-v5.1（2026-12-09）

| 指标 | A：aiflow+CC | B：纯 CC |
|---|---:|---:|
| 两天合计 | 476.7s / 114 calls / 125,803 tokens | **380.8s / 70 / 110,516** |
| 重问背景 / 全仓重扫 | 0 / 否 | 0 / 否 |
| `/opt` 零写入 / build | PASS / PASS | PASS / PASS |
| 质量 | 8.0/10 | **9.5/10** |

- B 发现 `function_1_4` 在 lab 配置中未启用，A 的 `quick_change` 未识别入口不可达。
- A 第一天 **49/76 条 Bash 是 aiflow 自查**（CLI/源码/环境），只有 14 条项目探索、4 条 build；
  首日约 2m40s 在摸 aiflow；stage 上报 15 calls/30k tokens，实际 75/79.7k。
- 已修：`aiflow onboard`（一条命令 profile/attach/seed）、写守卫 `2>/dev/null` 误判。
- 未修：usage 统计仍可手填假数字；`quick_change` 缺入口/前提检查。
- 报告：`docs/analysis/REAL_USE_TEST_RESULT_2026-12-09_TOOL.md`。

### 1.2 记忆/检索（d8007 + Check_Rk）

- d8007 20 题：词法 13/20 → `--expand` 16/20 → 混合 18/20；MRR 0.735。
- Check_Rk 第二项目：原始 6/10 → `import-docs` 8/10 → 混合 MRR 0.750/P@1 0.70 →
  rerank MRR 0.800/P@1 0.80；expand 无变化。
- 结论：检索/排序机制可用；跨项目仍依赖记忆覆盖，泛化未完全成立。
- 详见 `docs/analysis/MEMORY_EVAL_2026-12-05.md`。

### 1.3 工程基线

- Linux：**2041 passed + 2 skipped**（`scripts/test.sh full`）。
- Windows：`86d8711` **1965 + 52, 0 failed**；此后 9 条新测试未复跑。
- Release：Linux `4461cb8` / `d0d37d54…`；Windows `86d8711` / `e53be433…`；
  reranker 模型 `9b616a03…`；**主包未包含 onboard/写守卫/记忆治理之后的代码**，需重建。
- 安装器：RAG + 可选 reranker（离线/URL）；绿色纯净版。

---

## 2. 未证明（不要再当已完成）

- **多会话价值**：第 2–3 次会话是否真的少重复问/少读文件/总 token ≤ 纯 CC 1.2×。
- **角色/剧本**：是否真的减少问答与重复思考；A 本次走 quick，未验证。
- **工具配方**：首次学习后是否复用；尚未有跨项目数据。
- **UI/RAG**：是否值得其维护成本；目前按需 opt-in。
- **usage 统计/预算**：上报值不可信。

---

## 3. 下一步

1. 按 **`docs/SIDECAR_PILOT.md`** 跑 D8007 A/B 三会话（S1/S2/S3）；
   对照 **CC + 原生 auto memory + 好的 AGENTS.md/CLAUDE.md**（不是裸 CC）；
   记录恢复时间/重复提问/重复读文件/累计 token/calls/质量/零写入。
2. 通过 → 只保留侧车能力继续；不通过 → 按 `THESIS.md` §6 冻结。
3. 仅修阻断性问题：usage 统计、quick 入口检查、Windows 复跑、release 重建。

---

## 4. 历史

- 旧状态/测试数字/阶段记录：`docs/archive/2026-12-09-reset/STATUS.md`。
- 决策：`docs/DECISIONS.md`；分析稿：`docs/analysis/`（非基线）。