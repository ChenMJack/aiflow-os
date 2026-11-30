# FUTURE_BACKLOG：后置/待评估（v4）

> 层级：L2 状态｜状态：🚧 待评估｜最后更新：2026-11-27
> 规则：不在对话里凭感觉开工；到触发条件时先读本文，再结合真实项目证据问用户。

---

## 1. 触发条件

满足任一条件时，主动读本文并问用户：

1. Phase -1 完成，Go/No-Go 有结论；
2. 完成 2-3 个真实项目/任务；
3. 用户提出“测试/UI/多 Agent/自动进化”等新需求；
4. 某条 backlog 被真实项目反复触发（≥2 次）。

**问法**：给真实证据 + 2-3 方案与代价 + 建议做/不做；不直接实现。

---

## 2. 后置项

| 项 | 为什么后置 | 触发条件 |
|---|---|---|
| **Linux pack（driver/BSP、kernel-debug、userspace/Qt）** | 第一优先，不是后置；列在这里跟踪 | Phase 1 |
| **MCU pack** | 第二优先 | Phase 2（现有 MCU adapter 在 Phase 1 仍可用） |
| **Career 层（competency-map/learning-plan/reflections）** | 任务+学习并重；先最小闭环 | Phase 1 最小；Phase 2 完整 |
| **architect / tech_lead / mentor** | 12 个月架构主线；先帽子后角色 | Phase 1-2 |
| **文档生成/适配（PDF/Word/Excel/Wiki/原理图/BOM/DOORS）** | 小公司文档弱；先读后生成 | Phase 2 |
| **测试角色（UI/数据/通信）** | 复杂；核心闭环先稳定；骨架见 `PLAYBOOKS.md` §11.3 | Phase 3；真实测试需求 |
| **图表/可视化生成（Mermaid/HTML，架构图/逻辑图）** | 先文字/ASCII；生成器后置 | 角色分析需要图且文字不够 |
| **UI 编辑器/剧本可视化编辑** | 成本高；先只读看板 | Phase 2/3；看板不够用 |
| **角色库/流程图数据模型** | 先固定角色+剧本；先定义 schema 再谈 UI | Phase 2/3；需要增删/移动角色 |
| **VS Code 集成** | 本地网页够用 | 看板使用频繁 |
| **内嵌 Python 运行时** | 体积/原生库风险 | 公司机器无 Python / venv 被禁 |
| **多 Agent 并行（只读/有界）** | 成本/冲突 | 有可并行只读任务且串行太慢 |
| **全自动 UI 测试** | 脆弱/误报 | 半自动脚本稳定后；仅 smoke/stress |
| **OCR** | 依赖/体积/准确率 | 扫描版手册成为常态 |
| **动态剧本/运行时改角色** | 先固定 5 条 | 5 条剧本不够用 |
| **角色评估自动化** | 先人工 5 场景 | 角色数量 ≥6 |
| **模型路由优化** | 先 strong/default/fast | Phase -1 测出成本瓶颈 |
| **角色子 agent 写权限 hooks** | 先只读+报告；hooks 后置 | Phase -1 发现漂移；或需要子 agent 直接落盘 |
| **thinking-profile 维护/评估** | 先手工确认回写 | 3 个项目后看重复提问下降 |
| **project attach / vault 迁移 / export / scaffold CLI** | 先文档+Phase 1 迁移 | Phase 1（attach/迁移）/Phase 2（export）/Phase 3（scaffold） |
| **公司 Git 模板库** | 先单模板 | 遇到 2+ 公司流程 |
| **跨项目 personal 知识自动提升** | 默认手动 | 有稳定提升规则 |
| **RAG 默认包含** | 本体包要小 | 真实项目频繁用 RAG |
| ~~**qmake `CONFIG -= qt` 类型/工作流细分**~~ | ✅ 已做（2026-11-30，ADR-083）：`c-qmake` + `c_qmake_debug_crash` | — |
| ~~**onboarding → requirement/architect 路由桥接**~~ | ✅ 已做（2026-11-30，ADR-084）：playbook `next` 路由 + conductor 1.1 | — |
| **中文语义检索/RAG 代码索引** | retrieve 是词法；中文问法难命中英文注释 | 真实项目频繁中文查询且查不到 |
| **完全不 pip/零安装** | 离线 wheels 够用 | 公司策略禁止 venv |
| **Python 3.14 tarfile.extract filter** | 仅 7 条 DeprecationWarning，不影响验收；显式 `filter=` 需 3.12+ | 构建/测试机升 3.14+ 或 warning 变 error |

---

## 3. 未定义/需补设计

| 项 | 缺什么 | 触发 |
|---|---|---|
| 测试角色契约 | 骨架见 `PLAYBOOKS.md` §11.3；实现在 Phase 3 | Phase 3 |
| UI 事件 schema 细节 | 事件字段/聚合/页面 | Phase 2 |
| 角色评估集 | 每角色 5 场景/评分 | Phase 0-1 |
| 角色工具契约 | `tools` 白名单/能力描述/权限入口 | Phase 1 |
| 流程图/角色库 schema | 节点/边/角色引用/版本/dry-run | Phase 2 |
| Linux pack 契约 | driver/BSP、kernel-debug、userspace/Qt 子包；adapter/检查表 | Phase 1 |
| Career schema | 能力等级/学习计划/复盘/季度评审 | Phase 1 |
| 文档 adapter schema | PDF/Word/Excel/Wiki/原理图/BOM/DOORS | Phase 2 |
| thinking-profile 模板 | 分析顺序/输出/提问/证据/反模式 | Phase 0-1 |
| vault 迁移脚本 | move 规则/回滚/校验/MIGRATION.md | Phase 1 |
| 记忆检索 | 关键词/锚点/向量边界 | Phase 2 |
| 公司 Git 模板 | 平台/分支/PR/冲突 | Phase 3 |
| 多项目并发 | 两个主 CC 同时跑 | 真实需要 |
| 数据保留期 | 记忆/日志/导出保留多久 | 公司合规要求 |

---

## 4. 已否决（不要重开）

- 自治多 Agent 投票/协商。
- 通用 workflow DSL/执行器。
- aiflow 内部 LLM。
- 默认 1.8G RAG 包。
- 已有项目未授权写入。
- 把角色做成 aiflow Python 节点。
- 全行业/互联网 Web 通用；aiflow 只做嵌入式相关。
- 公司专属规范库；默认规范 + developer 按公司二次完善。
- 一次性做所有行业包；Linux → MCU → 其他，按真实项目触发。

---

## 5. 记录规则

- 新想法先写这里，标“待评估”，不直接改核心。
- 被真实项目验证后，升级为 `docs/BLUEPRINT.md` 的 Phase 条目或 `docs/DECISIONS.md` 的 ADR。
- 被证明不成立，标“已否决 + 理由”，不删除历史。

---

_最后更新：2026-11-30｜v4；旧 C5/Stage C 条目已归档；增补 Python 3.14 tarfile 告警。_