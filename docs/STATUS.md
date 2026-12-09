# 当前状态（唯一证据/状态源）

> 层级：L2 状态｜状态：✅ 当前有效｜最后更新：2026-12-09
> 只写当前焦点、证据、未证明项、下一步；历史见 `docs/archive/`。

---

## 0. 当前焦点

见 `docs/FOCUS.md`：**让 aiflow 能日常用——默认 lean、文档可读、文件级 state/delta；
成本接近纯 CC。验证前不加角色/UI/RAG。**

- 阶段：产品方向已收窄（ADR-101）；下一步是默认路径/文档/state 三件事。
- 核心赌注：连续性（state+delta）、少量通用角色、项目配方、零写入。

---

## 1. 已验证（代码/证据）

### 1.1 代码已有（不是 Target）

- `aiflow onboard`：profile → vault attach → seed → next_actions（幂等，不建 task）。
- `aiflow brief`：verified/inferred/unknown、模块/入口、project docs、vault memory、
  known_code、memory health、RAG 状态。
- `aiflow resume`：state + handoff notes + known_code + recent memory + next。
- `aiflow conductor start`：quick/small/full playbook、stage/role start/end、
  `--reuse-requirement-from`、预算/复审门禁。
- `vault/`：roles/playbooks/projects/personal；memory.jsonl、index.json、handoff、state。
- 工具：build/run/deploy/serial/debug/logs/collect/workflow + write guard。
- 测试基线：**2041 passed + 2 skipped**（2026-12-09，Linux）。

### 1.2 Lean vs 重路径（2026-12-09 pilot）

- Lean 路径（无角色、`aiflow build`）：A 与纯 CC+AGENTS/NOTES 相比，
  uncached tokens 0.59×（含 setup 0.84×）。
- 完整角色流程：约 2.2× tokens / 3× calls / 4.4× 时间；无稳定质量优势。
- 日更小改动：约 2.8× tokens / 3.2× 时间。
- 记忆：A 与原生 auto memory + NOTES 等价；A 没有优势。
- 结论：**贵的是默认重路径，不是 aiflow 本身；lean 已接近成本约束。**

### 1.3 零写入

- 多次实测 `/opt` 零写入；write guard 已安装（best-effort，不是沙箱）。
- 注意：pilot 期间外部 QtCreator 重写过 `/opt` 下的 `.pro.user`，与两臂无关；
  以后基线排除 `*.pro.user`。

---

## 2. 未证明 / 当前缺口

1. **文件级 state/delta 不存在**：`brief` 是项目级，`known_code` 来自 memory 记录；
   没有“文件 hash/已读/已理解/变更/下次只读哪几个”的 map。
2. **默认路径仍重**：`vault_seed` 有 12 角色/9 剧本；`conductor start` 容易走完整 flow；
   小改动可能被拖贵。
3. **角色/交接真实价值未验证**：2026-12-08 修过 role skill/model/tools 传递，
   但没有在真实多文件任务上证明“捕获单 CC 漏掉的问题”。
4. **文档膨胀/漂移**：活跃 docs 多、analysis 多；代码已有功能文档没写对，
   文档描述的 Target 被当成 Current。
5. **成本统计不可信**：`stage finish --tokens` 可手填；CC 的 `total_cost_usd`
   在 DeepSeek 代理下按 Claude 价算，不是真实账单；看 token/重复读/延迟。
6. **DeepSeek 有效上下文**：V4.1 Flash 标称 1M，但 300–500K 后质量可能下降；
   不能把 1M 当“随便塞”。

---

## 3. 下一步（按 FOCUS）

1. ✅ 文档收敛：默认 5 份入口 + 5 份参考；analysis/archive 不读。
2. 默认 lean：`onboard`/`conductor start`/`brief` 去掉重路径；小改动默认 quick。
3. 文件级 state/delta：`project.state.json` + `brief --delta` + `state update`。
4. 2 项目 × 3 会话验证：成本 ≤1.2×、重复读下降、0 重问、质量不降。
5. 通过后再考虑 architect/tester/UI；不通过只留配方/零写入。

---

## 4. 参考

- 为什么/判据：`docs/THESIS.md`；当前目标：`docs/FOCUS.md`。
- 决策：`docs/DECISIONS.md`（ADR-101）；想法：`docs/BACKLOG.md`。
- 历史/分析：`docs/archive/**`、`docs/analysis/**`（非基线，默认不读）。

---

_最后更新：2026-12-09｜方向收窄为 lean + 连续性 state/delta；文档收敛；下一步实现/验证。_