# FOCUS：当前唯一目标

> 层级：L0 锚点｜状态：✅ 当前有效｜最后更新：2026-12-09
> 规则：同一时间只允许一个目标；新想法先写 `BACKLOG.md`，不现场做。

---

## 当前目标（2026-12-09 → 2026-12-23）

**收窄为“嵌入式项目侧车”，并验证它相对“CC + 原生 auto memory + 好的 AGENTS.md/CLAUDE.md”
的多会话价值；验证前停止新增功能。**

### 假设

把**项目配方（build/run/flash/debug）、项目模型、结构化记忆**做成低摩擦侧车后，
**第 2–3 次会话**的恢复时间、重复提问、重复文件读取会明显低于原生 CC 基线；
第一次 onboarding 成本可摊薄。角色/剧本/UI/RAG 不作为默认路径。

### 成功判据

在一个真实嵌入式项目、连续 2–3 次会话上：

- 对照基线：**CC + 原生 auto memory + 一份好的 AGENTS.md/CLAUDE.md**（不是裸 CC）；
- 0 次重复背景提问；恢复时间/重复读文件明显低于基线；
- 质量不低于基线；累计 token ≤ 基线 1.2 倍；
- 公司项目零写入；工具配方被复用；
- 每个会话都能说清“服务哪条 thesis/场景”。

### 失败判据

- 仍需大量手工维护（选剧本/填 stage/读 aiflow 源码）才有记忆；
- 第 2–3 次会话成本仍高于纯 CC+NOTES；
- 质量下降或需要为小任务上重流程。

失败 → **冻结 aiflow 功能开发**，保留 vault 作为个人笔记/证据库；不再用功能数量证明价值。

### 本次明确不做

- 不新增角色/剧本/UI/RAG 功能；
- 不重造原生 CC memory/skills/subagents/hooks，不重造 Serena/Aider/Repomix/J-Link 工具；
- 不做通用 RAG/图谱平台；文件 + 索引 + 生命周期优先；
- 不在小评测集上调参；
- 不重写业务代码；
- 不用单次 A/B 指标替代多会话判据。

### 下一步（按顺序）

1. ✅ 文档 reset（THESIS/SCENARIOS/SESSION_CONTRACT/FOCUS/ARCHITECTURE/STATUS/BACKLOG）。
2. 按 **`docs/SIDECAR_PILOT.md`** 跑 D8007 A/B 三会话（S1 改动、S2 恢复复查、S3 配方复用）。
3. 记录四指标 + 累计 token/calls + 质量；外部统计 usage。
4. 通过则继续侧车方向；不通过则按 THESIS §6 冻结。

### 复查

- 复查日期：2026-12-23（或完成 3 次会话后，以先到者为准）。
- 复查时只看：`THESIS.md` §6 判据、`STATUS.md` 证据、`DECISIONS.md` 决定。