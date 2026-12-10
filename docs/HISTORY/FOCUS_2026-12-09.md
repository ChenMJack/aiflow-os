# FOCUS：当前唯一目标

> 层级：L0 锚点｜状态：✅ 当前有效｜最后更新：2026-12-09
> 规则：同一时间只允许一个目标；新想法写 `docs/BACKLOG.md`，不现场做。

---

## 当前目标（2026-12-09 → 2026-12-23）

**让 aiflow 真正能日常用：默认路径 lean、文档可读、文件级状态可续接；
成本接近纯 CC。验证前不加角色/UI/RAG。**

### 假设

如果默认路径只用 3–5 个通用角色 + 一个文件级 `project.state` + `brief --delta`，
那么第 2–3 次进入同一项目会明显少重复读/少重复问，总成本接近纯 CC + 手写笔记；
角色/交接只在多文件/高风险时启用，不会把日常小改动拖贵。

### 三条工作线（按顺序）

1. **文档收敛**
   - 默认只读 5 份：`CLAUDE.md`、`THESIS.md`、`FOCUS.md`、`STATUS.md`、`ARCHITECTURE.md`。
   - 参考文档只留 5 份：`PROFILES`、`OPERATIONS`、`ROLES`、`CONDUCTOR`、`ONBOARDING`。
   - `docs/analysis/**`、`docs/archive/**` 默认不读；旧指向删除/重定向。
   - 不再新增分析文档；结论写进上述 5 份或 ADR。

2. **默认路径 lean**
   - `aiflow onboard`：profile + attach + 轻量 seed；不默认 12 角色/9 剧本。
   - `conductor start` 默认 quick/单 CC；完整角色显式 `--playbook`。
   - 不让 CC 读 aiflow 源码/help；一条命令拿到 brief/next。
   - 小改动直接做；多文件/高风险才加 reviewer/architect。

3. **文件级 state + delta（核心缺口）**
   - `project.state.json`：文件 hash/mtime/摘要/符号/`last_read`/`understood`、
     recipes、decisions、constraints、open_questions、sessions、next。
   - `aiflow brief --delta` / `resume --delta`：只输出变更/未知/建议阅读（≤5 文件），
     启动包 ≤2k tokens。
   - `aiflow state update`：会话结束一条命令；只处理变更文件；≤1 分钟。
   - 只更新变更文件（git diff + hash）；不重扫未变文件。

### 成功判据

- 2 个项目 × 3 次会话：0 次背景重问；未变更文件重复读明显下降；
  总 tokens ≤ 纯 CC+手写笔记的 1.2×；质量不降；状态维护 ≤1 分钟/次。
- 多文件/高风险任务：角色/交接至少捕获 1 个单 CC 漏掉的问题，或阻止 1 次假完成。
- 公司项目零写入；build 通过；vault 可带走/purge。

### 失败判据

- 仍 2× 以上成本，或状态维护 >1 分钟/次。
- 角色只增加成本、没有额外问题捕获。
- 连续性只能靠 git diff，不能靠 state/记忆。
- 文档继续膨胀，读文档比干活久。

失败 → 只保留配方/零写入/看门狗；不再扩角色/UI/RAG。

### 本次明确不做

- 不新增角色/剧本/UI/RAG/career 功能。
- 不写每项目 skill；不做通用记忆平台/RAG/图谱/多 Agent。
- 不默认全量分析；不默认完整角色流程。
- 不用单次会话/单次 A/B 下结论。
- 不再新增分析文档。

### 下一步（按顺序）

1. ✅ 文档收敛：5 份入口 + 5 份参考；旧分析/归档默认不读。
2. 默认 lean：`onboard`/`conductor start`/`brief` 去掉重路径。
3. 文件级 state/delta：schema + scan/update + brief --delta。
4. 2 项目 × 3 会话验证；不达标就收缩。
5. 只有验证通过，才考虑 architect/tester/UI 等模块。

### 复查

- 复查日期：2026-12-23（或完成 3 次会话后，以先到者为准）。
- 只看：`THESIS.md` §5/§6、`STATUS.md` 证据、`DECISIONS.md` ADR-101。