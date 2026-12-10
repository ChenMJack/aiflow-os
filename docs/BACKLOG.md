# BACKLOG：想法与触发条件（不是承诺）

> 层级：L2 账本｜状态：🚧 待评估｜最后更新：2026-12-10
> 规则：新想法先写这里，标触发条件；不现场做。只有 `docs/NOW.md` 的目标可以直接做。
> 历史/已完成项在 `docs/HISTORY/`，不在这里重复。

---

## 1. 当前收口（文档重构后）

| 项 | 触发 | 说明 |
|---|---|---|
| doc lint / 文档契约测试 | 文档重构完成前 | 默认 3 份、无 redirect 引用、build 路径唯一、基线带 fast/full、文档预算 |
| 新 CC 冷启动演练 | 文档重构后 | 只给新文档 + 一个真实任务，检查复述 PURPOSE、读对参考、用 `aiflow build`、遇冲突停下 |
| build/profile target 发现性 | 文档验收后 | qmake init 注释 target 骨架；doctor/conductor 提示 `build.target`；`aiflow build --target` next_actions |
| recipes / delta behavior 回滚 | 文档验收后 | `state.recipes` 是 display-only，`aiflow build` 不读；按 PURPOSE/ARCHITECTURE 决定回滚或收窄 |
| measure.py tool-call 去重 | 下一次成本结论前 | 当前会重复计数 transcript replay；v6 S1 230→130、S2 36→28、S3 43→24 |
| 第二项目/第二家公司冷启动 | 文档与 build 修正后 | 验证跨公司连续性；没有它不宣称跨公司成立 |

## 2. 阻断性问题（可随时修）

| 项 | 触发 | 说明 |
|---|---|---|
| usage 统计可信化 | 任何依赖预算/看板的判断 | `stage finish` 不应允许手填大数字；未上报记 unknown，或由 CC 上报真实 usage |
| release 主包重建 | 发布前 | 主包早于 onboard/写守卫/记忆治理；Linux 可本机重建，Windows 需真机 |
| Windows 新测试 | 发布前/跨平台门 | 索引治理/合并/健康行/import-docs/onboard |
| 原生 CC 基线对比 | 验证前 | 对照必须含 auto memory + 好的 AGENTS.md/CLAUDE.md；裸 CC 不算 |

## 3. 侧车能力（验证通过后按需）

| 项 | 触发 | 说明 |
|---|---|---|
| 项目模型增量 schema | 第 2 个项目接入 | 构建/运行/烧写/调试/环境/板子/模块/风险/未知项；增量更新 |
| 项目专用 playbook | 同类任务重复 2 次以上 | 3 基础模式 + 项目检查清单；不要 9 个通用剧本 |
| 记忆增量索引 | 索引重建 > 1 分钟或频繁 stale | `memory index --incremental`；删除/修改回退全量 |
| 记忆图谱/分层检索 | 记忆 > 数百条 | 项目模型→任务→文件/符号→证据；预算内返回 |
| 冲突合并自动化 | conflicts/due 频繁 | 已有 `memory merge`；只在建议明确时半自动 |

## 4. 已否决（不要重开）

- 自治多 Agent 投票/协商；通用 workflow DSL；aiflow 内部 LLM；默认大 RAG 包；未授权写公司项目。
- `project.state.recipes` 作为 build 执行通道；项目根 `build-*.sh`；手跑 qmake/make 替代 `aiflow build`。
- 用单次 A/B/功能存在证明价值；为小评测集调参；用 proxy metric 当唯一 gate。
- 12 角色/全部剧本/UI/RAG/career/packs 作为默认路径。

## 5. 记录规则

- 新想法写这里，不直接改核心；触发条件满足 + `docs/NOW.md` 允许，才立项。
- 被真实使用验证后，升级为 `DECISIONS.md` 决策或 `OPERATIONS.md` 路径。
- 被证明不成立，标“已否决 + 理由”，历史在 `docs/HISTORY/`。