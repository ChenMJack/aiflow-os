# SESSION HANDOFF（2026-12-09）：下一个对话从这里接

> 层级：一次性交接稿（非基线）｜状态：2026-12-09 当前断点
> **先读**：本文 → `docs/analysis/USER_VISION_2026-12-09.md`（你的原话全文）→
> `docs/THESIS.md` → `docs/FOCUS.md` → `docs/STATUS.md` → `docs/analysis/SIDECAR_PILOT_V2_2026-12-09.md` §9（v3）。
> **不要**把本文当任务清单机械执行；先回答 §2 的 5 个问题，答不出就问用户。

---

## 1. 用户现在的价值排序（当前事实，不是猜）

1. **跨公司连续性**是前提：角色、记忆、思维画像能带走。
2. **角色始终存在、按剧本缩放**：简单 1 个角色，复杂多个；主 CC 是 owner。
3. **成本曲线**：前期可以高，中期持平/略低，后期低；v3 已经做到 A/B 0.90×（result）/0.98×（parser）。
4. **理解/成长**是后续 skill 层，不是当前硬 gate。

用户最怕的是：**下一个 CC 不思考、只机械执行任务清单，把方向又带歪。**
所以本文的重点不是“还剩哪些 TODO”，而是“为什么要这样、什么算证据、什么时候停”。

## 2. 动手前必须回答的 5 个问题（写在回复里）

1. 这次改动服务哪条价值/哪个场景？（对照 `THESIS.md` §2/§7、`SCENARIOS.md`）
2. 当前证据是什么？（v3：A/B 0.90×/0.98×；质量 B ≥ A；S2 行为 bug；S3 覆盖差异）
3. 它会不会让默认路径变重？（1 文件是否又写 8 个 handoff？是否又上完整 onboarding？）
4. 什么算成功、什么算失败？（先写 pass/fail，再动手）
5. 什么证据会推翻这个改动？（如果答不出，说明还没想清楚，先问用户）

**答不出 5 条 → 不要改代码。** 先读文档/跑只读命令/用 `AskUserQuestion` 问用户。

## 3. 这次对话实际做了什么（事实）

### 3.1 已实现（代码）

- **Phase 0**：repo vault 的 10 个只读角色补 `read_only: true`，developer 预算 30→120；
  `tests/contract/test_role_contracts.py`；ADR-102。
- **Phase 1**：playbook schema 增加 `family/variant/ladder/complexity/when_to_use/not_for/
  min_roles/max_roles/cost_profile/user_gates/deprecated/replaced_by`；stage 增加
  `execution/gate/inputs/budget/model_hint`；新增 L1 `single_change`（developer hat）；
  9 条旧剧本加 metadata；`playbook list/show` 输出 `role_plan`；`conductor start`
  记录 `route_choice`（candidates/chosen_by/reason）；conductor SKILL 选路面板。
- **Phase 2**：`conductor role start --execution hat|agent`；hat 返回
  `role_skill_content`；只有 developer 可 hat；requirement/reviewer/architect/tester
  强制 agent；reviewer 永远 agent；`role_end` stage 校验；`stage finish` 前序/角色
  生命周期/execution 检查；`--lean-escape --lean-reason`；`stage_end` 记录 adherence。
- **Phase 3**：`aiflow/tools/bootstrap.py`；`conductor start` 内隐式、幂等、phase-neutral
  bootstrap，写 `knowledge/project-model.md` + `state.project.bootstrap`；不强迫 phase。
- **Phase 4**：`aiflow/tools/usage.py`；`aiflow usage status/import/report`；离线
  transcript 只存 counts；dashboard/resume 显示 usage；`--tokens` 只作 manual/unknown。
- **state/delta**：`aiflow/tools/project_state.py`；`state update`（只处理 git 变更）、
  `brief --delta`/`resume --delta`（≤5 建议阅读）；`project.state.json`。
- **摩擦修复**：`resume/brief/state/stage/role --data-root` 全部接受；
  `--reuse-requirement-from` 失败不再留空 task；`state.mode=code` 在 `state update`
  时归一化为 `standard`；S1 task-first（`onboard` → `conductor start --intent change
  --playbook single_change`，不跑完整 `existing_code_onboarding`）。

### 3.2 测试/验证

- `scripts/test.sh fast`：**1890 passed, 1 skipped, 193 deselected**（2026-12-09）。
  `STATUS.md` 里的 2041 passed 是更早的 full 口径，**未在本轮重跑**，不要当当前基线。
- v2 pilot：成本 FAIL（result 1.76× / parser 2.42×），质量混合。
- v3 pilot（task-first + 摩擦修复）：成本 **PASS**（result 0.90× / parser 0.98× /
  calls 0.96× / time 0.61×）；质量 **B 在 S2 更高**：
  - S2 B 发现“保存/取消按钮文字互换”的行为 bug（`conString_F3/F4` 取反），A 没发现；
    **已人工复核：B 是对的**。`_ID_BUTTON_F4=GUI_ID_OK`（保存）、
    `_ID_BUTTON_F3=GUI_ID_CANCEL`（取消）；创建按钮用的是正确映射，原 `ReDrawObject`
    把 `_ID_BUTTON_OK`（保存）设成 `conString_F3`（取消）、把 `_ID_BUTTON_CANCEL`
    设成 `conString_F4`（保存），确实写反。
  - S3：任务写的是“`winNetSet.c` **或** `winWifiSet.c`”，A 只改一个文件是合规的；
    B 多改一个属于**额外覆盖**，不是 A 的质量失败。A S3 成本更高（1.49M vs 0.81M）
    是效率问题，不是覆盖面问题；`resume --delta` 建议为空是相关候选缺口。

### 3.3 当前工作区

- Phase 0–4 + 摩擦修复已提交在 **`910489f`**（2026-12-09 18:12）；**未 push**。
- `git status --porcelain` 只剩 4 个未跟踪的 `docs/analysis/*.md`（USER_VISION/
  SESSION_HANDOFF/SIDECAR_PILOT_V2/VISION_RECALIBRATION）；没有“大量未提交改动”。
- `vault/` 被 gitignore；repo vault 有 `.bak-20261209` 备份；real vault 未动。
- pilot 在 `~/aiflow-lab/sidecar-pilot-v2-20261209` / `v3-20261209`；
  `/opt` 零写入哈希未变。
- 先跑 `git status --porcelain` / `git diff --stat` 看清，不要盲目提交/push。

## 4. 已验证 / 未证明（不要混淆）

**已验证**：连续性 0 重问；state/delta/roles/usage 机制能跑；`single_change` strict
adherence；`/opt` 零写入；host/target build；v3 成本达标。

**未证明 / 风险**：
- A 的质量优势：**没有**；S2 已确认 B 更好（按钮 bug 真实），S3 B 多改一个文件属额外覆盖、
  不构成 A 失败；A 仍有 S2 的“关联/行为检查”缺口。
- B 的 S2 按钮 bug 已人工复核：**B 对，A 漏**；不是 n=1 猜测（宏与创建/重绘对照见 §3.2）。
- `resume --delta` 在 S2 没有提示 GUI 内核/调用方，导致漏按钮 bug；S3 只改一个文件是合规的，
  不是范围错误。需要补“关联/依赖/行为”候选，但不要强制多改文件。
- strict adherence 目前只对显式写了 `execution` 的 stage（即 `single_change`）生效；
  旧 9 条剧本仍只警告。
- `state.mode=code` 来源未定位；v3 已归一化，但根因未知。
- 第二家公司/第二个真实项目的冷启动仍未验证。

## 5. 下一步（等用户明确要求再做）

**推荐**：优化 delta 的“关联/行为检查”，不是继续压成本、不是加角色。
- delta 除 changed/unknown 外，给“相关依赖/调用方/被调用方/GUI 内核/行为变更”候选；
- developer checklist 增加“行为变更”检查（按钮文本/顺序/返回值/调用方）；
- 保持 v3 的 task-first、轻 handoff、≤5 建议阅读；
- 再跑 **S2 聚焦**（关联/行为）验证质量；S3 作为可选回归，不要求多改文件；
  不追求更多功能。

**不要做**：
- 不加角色/UI/RAG/career/packs；不重写 runtime；不做通用 workflow DSL/语义路由。
- 不默认 heavy flow；1 文件不要写 8 个 handoff；不用手填 `--tokens` 做结论。
- 不在没有证据时宣称“质量更好”或“完成”。

## 6. 新对话的第一个 30 分钟（建议）

1. 读本文 + `USER_VISION_2026-12-09.md`（原话全文）+ `THESIS/FOCUS/STATUS` + v3 §9。
2. `git status --porcelain`、`git log --oneline -5`、`scripts/test.sh fast`。
3. 用你自己的话回答 §2 的 5 个问题；答不出就问用户。
4. 如果用户没给新目标：**不要开新功能**；先汇报当前断点/可选下一步，用 `AskUserQuestion` 让用户选。
5. 如果用户给了目标：先写 5 行 contract，再只做最小改动；改完更新一个事实源。

## 7. 防止“机械下一个 CC”的硬规则

- 本文不是任务清单；是“为什么/证据/停止条件”。引用结论必须带 file:line/命令/测试。
- 不确定就问，用 `AskUserQuestion`（2–4 选项 + Other；推荐项标“（推荐）”）。
- 用户说“简单/清楚”时可以少问；但**不要替用户假设价值排序**。
- 发现自己在“顺手多做/加功能/读一堆文档猜命令”→ 停，写 `BACKLOG` 或问用户。
- 被 write guard 拦截 → 停，不换 shell/python/heredoc 绕过。
- 部署/重启/烧写/推送/删除 → 先确认。
- 每次收工只更新一个事实源：`FOCUS` / `STATUS` / `DECISIONS` 之一。

## 8. 关键证据路径

- 原话：`docs/analysis/USER_VISION_2026-12-09.md`
- 分析/差距：`docs/analysis/VISION_RECALIBRATION_2026-12-09.md`
- v2/v3 pilot：`docs/analysis/SIDECAR_PILOT_V2_2026-12-09.md`（§9 是 v3）
- 决策：`docs/DECISIONS.md` ADR-102
- 当前状态：`docs/STATUS.md` §1.4 / §2
- 焦点：`docs/FOCUS.md`
- pilot 数据：`~/aiflow-lab/sidecar-pilot-v2-20261209/logs/`、
  `~/aiflow-lab/sidecar-pilot-v3-20261209/logs/`
- 角色/剧本：`vault/roles/`、`vault/playbooks/`（`single_change` 是 L1）
- 代码：`aiflow/tools/{conductor,playbooks,bootstrap,usage,project_state,state}.py`

---

_最后更新：2026-12-09｜交接给下一个对话；先读原话+本文+THESIS/FOCUS/STATUS+v3；先回答 5 个问题再动手。_