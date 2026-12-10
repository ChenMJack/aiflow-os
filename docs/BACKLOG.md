# BACKLOG：想法与触发条件（不是承诺）

> 层级：L2 账本｜状态：🚧 待评估｜最后更新：2026-12-10
> 规则：新想法先写这里，标触发条件；不现场做。只有 `docs/NOW.md` 的目标可以直接做。
> 历史/已完成项在 `docs/HISTORY/`，不在这里重复。每项必须有触发；没有触发的想法不施工。

---

## 1. Phase 7：契约硬化（代码，文档之后）

| 项 | 触发 | 说明 |
|---|---|---|
| 角色生命周期全剧本强制 | 下一次真实多角色任务 | 所有 worker stage 声明 `execution`；stage finish 默认要求 role start/end；artifact 存在/frontmatter/entry/build_ok；reviewer 无 role_start 一律拒绝 |
| stage finish 失败释放锁 | 第一次 finish 失败后等待 45 分钟 | 当前失败路径不释放锁；加 `conductor lock status/release` 或失败自动释放 |
| user_gates 运行时消费 | 下一次需求不清/不可逆操作 | required/optional/skip_if_clear 真正阻断/提问；`memory_confirmation` 不自动写 |
| packet 自包含 | 下一次子 agent 重读项目 | 补 SKILL 路径、stage.inputs、前置产物、生效预算、禁止项、证据规则；使用 stage budget/model_hint |
| 去掉隐式剧本路由 | 下一次用户没显式选剧本 | `_PLAYBOOK_BY_INTENT` 只作提示；非平凡必须面板选择并记录 `chosen_by=user` |
| bootstrap project-analyst hat 冲突 | 下一次 onboard | bootstrap 推荐 analyst hat，但 `HAT_ELIGIBLE` 只有 developer；二选一修代码或改建议 |
| chain 运行时或删词表 | 第一次需要多角色顺序执行 | 当前 `chain` 只是词表；没有执行器就不要在文档写成已支持 |
| 真实 token usage | 下一次成本结论 | 默认 transcript/agent usage；手填 `--tokens` 标 `unknown`，不得用于结论 |
| live vault 资产升级 | 下一次 `vault_seed` 变更 | seed 不覆盖已有文件；需要版本/漂移检测或显式 upgrade，否则真实 vault 会继续用旧 SKILL |

## 2. Phase 8：角色/剧本补全（有真实场景再做）

| 项 | 触发 | 说明 |
|---|---|---|
| debugger 窄恢复 | 用户批准或第一次真实歧义崩溃 | ADR-116 `[Target]`：agent-only/read-only，放 `debug_crash` hypothesis；kill：连续 2 次没捕获 developer 漏掉的假设 |
| `family: test` 剧本 | 第一次真实 UI/通信/压力测试 | tester 角色已存在但无剧本；先写一个最小 test playbook，不造空剧本 |
| `family: deliver` 剧本 | 第一次真实发布/PR/提交流程 | git 角色已存在但从未被派发；deliver stage 目前由 conductor 执行 |
| scaffold 的 git init + 文档目录 | 第一次新项目架构阶段 | `new_project_architecture` 目前只产出 docs-plan；scaffold 只写构建模板 |
| role 使用时自动更新记忆 | 第一次记忆漂移/健忘 | 角色结束自动 append memory candidate，但必须 gated（用户确认） |
| tester/git 接入流程 | 同 test/deliver 触发 | 角色是 library-only，不要让文档暗示已接线 |
| 角色/剧本可视化扩展 | 手工编辑经常出错且现有 edit UI 不够 | 现有 edit server 已能编辑角色/剧本/stage；插件系统暂不做 |

## 3. Phase 9：验证/分发

| 项 | 触发 | 说明 |
|---|---|---|
| 第二项目/第二家公司冷启动 | 文档阶段完成后 | PURPOSE 第一成功判据；没有它不宣称跨公司成立 |
| 带 B 臂成本测量 | 下一次成本结论 | v6 无 B 臂；1.69× 不能当受控结论；先做 measure.py 去重 |
| Windows 真机验收 | 发布前 | `scripts/accept_windows.ps1`；固定 `make` 选择等真机证据 |
| runtime/dist 重建 | 发布前 | 现有包早于 12-10 修正；解压运行时不会自动用仓库源码 |
| cc_skills/installer 去重 | 下次安装/用户确认安装面变化 | `cc_skills/roles/{architect,developer,qa}` 与 vault 重复；去重需 installer 支持 vault source |
| CI / pre-commit | 是否引入自动化门禁 | 当前只有用户级 write guard，测试/lint 靠人工脚本 |
| lab pilot prompts tool-first | 下一次 pilot | lab 是实验工件，不在仓库；重跑前单独更新 |
| `PURPOSE` 的“9 剧本” | 用户明确同意改词 | 签字文档，AI 不改；库存不是规格 |

## 4. 明确暂缓/已否决（不要重开）

- **插件系统**：暂缓。触发：角色/剧本多到手工编辑经常出错，且现有 edit UI 不够；kill：一年内没有第二次真实扩展需求。
- **可视化扩展**：暂缓。基础 edit UI 已有；不要为“看起来完整”再加。
- **自治多 Agent / 投票 / 通用 workflow DSL / aiflow 内部 LLM / 默认大 RAG**：已否决（ADR-109/113）。
- **`state.recipes` 作为 build 执行通道；项目根 `build-*.sh`；手跑 qmake/make 替代 `aiflow build`**：已否决（ADR-106/107/114）。
- **用单次 A/B、单点 bug、token 数字、proxy metric 定义产品价值**：已否决（ADR-110/111）。
- **12 角色/全部剧本/UI/RAG/career/packs 作为默认路径**：已否决（PURPOSE 反目标）。

## 5. 记录规则

- 新想法写这里，不直接改核心；触发条件满足 + `docs/NOW.md` 允许，才立项。
- 被真实使用验证后，升级为 `DECISIONS.md` 决策或 `OPERATIONS.md` 路径。
- 被证明不成立，标“已否决 + 理由”，历史在 `docs/HISTORY/`。