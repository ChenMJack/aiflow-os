# 当前状态（唯一证据/状态源）

> 层级：L2 状态｜状态：✅ 当前有效｜最后更新：2026-12-10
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

### 1.4 Fresh v2/v3 A/B 三会话（2026-12-09）

- 场地：`~/aiflow-lab/sidecar-pilot-v2-20261209`；A/B 各 3 会话；`/opt` 零写入；host/target build 全 PASS。
- 功能：A/B 都 0 次背景重问；A 的 `project.state.json`、`resume --delta`、`state update`、`route_choice`、`role_start/end`、`adherence.strict` 均工作；B 的 AGENTS/NOTES 也工作。
- 成本：A/B result total **1.76×**；transcript parser total **2.42×**；tool calls 1.65×；时间 1.24×；uncached 0.94×（A 略低）。**FAIL ≤1.2×**。
- 质量：S1 等价；S2 B 更完整（`WM_GetId(0)`、free 后 `hData=0`）；S3 A 覆盖更广（helper 也守卫）但总 token 2.4×。**质量不稳定**。
- 摩擦：`resume/brief` 不接受 `--data-root`；`--reuse-requirement-from` 失败留空 task；`state.mode=code` 非法；S1 20 Write（handoff/memory）重。
- **v3 follow-up（修摩擦 + task-first）**：A/B result total **0.90×**、parser **0.98×**、calls 0.96×、时间 0.61× → **成本 PASS**；task-first 把 A S1 Write 20→1。质量 **S2 B 更好**：B 的“保存/取消按钮文字互换”bug 已人工复核为真；S3 B 多改一个文件属额外覆盖，不构成 A 失败；A 的缺口是 S2 关联/行为检查。下一步优化 delta 关联/行为检查。
- 详情：`docs/analysis/SIDECAR_PILOT_V2_2026-12-09.md`。

### 1.5 Delta behavior checklist（2026-12-10）

- 背景：v3 S2-A 漏掉 `winClock.c` 保存/取消按钮文字互换；人工复核为真。
- 改动：`render_delta` 增加 4 行 behavior check（成对映射 ID↔text、创建↔重绘、
  key↔handler、state↔return；不一致要 file:line；建议阅读是下限）；developer SKILL
  （`vault_seed`/`cc_skills`）同步；`tests/contract/test_project_state.py` 断言。
- 聚焦 probe（`sidecar-pilot-v4*`，同一 post-S1 状态）：
  v3 lean（无角色/无清单）**漏**；角色-only **漏**；角色+清单 **找到**；
  delta-only lean（无角色，清单仅在 delta）**找到**。
- 真实 harness（`claude -p`，只读白名单，无角色）：读到 delta checklist，找到同一按钮互换；
  result tokens 1,130,625（v3 S2-A 1,027,722，1.10×），tool calls 43 vs 59，
  墙钟 98.5s vs 86.5s，0 重问/0 重复整文件读。
- 边界：n=1、只读检测，未 Edit/build/runtime；两行修复未应用；`changed:0` vs
  `git diff +14/-1` 是 lab 重建 artifact（state 快照于 S1 未提交改动之后），不是 delta bug。
- 提交：`55c2a14`（分支 `delta-behavior-checklist`）；`scripts/test.sh fast` 1890 passed。

### 1.6 Build recipes（2026-12-10）

- 证据：v3 S3-A **50 Bash/74 calls/1.49M**；S3-B **13 Bash/22 calls/0.81M**。
  A 多花的主要是找 build 命令（`build-host/make.log`、`Makefile`、target qmake），
  不是找不到目标文件（A 已读 `winNetSet.c`/`winWifiSet.c`）。
- 改动：`aiflow state update --recipe KEY=COMMAND`；`project.state.json` 增加
  `recipes`；`brief/resume --delta` 显示（≤5 条）；developer SKILL 要求 build/run
  成功后记录 host/target 命令。`tests/contract/test_project_state.py` 覆盖持久化/合并/渲染。
- 验证：`claude -p` S3-like 只读 probe 读到 delta recipes 并逐字引用；明确报告
  “recipes 足够，没有 `ls/find/cat Makefile/logs` 找 build 命令”；21 turns/66.6s/
  400k tokens（只读，不能和完整 S3 的 edit/build 直接比）。
- 完整 S3-like（recipes，无角色，允许 Edit）：recipes 被逐字引用，无 build 命令搜索
  （Bash 18 vs S3-A 50）；改 `winNetSet.c`+`winWifiSet.c`（+57/−8）；host/target
  qmake/make **rc=0**，产物 x86-64/aarch64；tokens 1,378,195（0.92× S3-A）、
  90 calls（1.22×）、208.6s（1.76×）、49 Edit。改动两个文件（A 只改一个），
  不是苹果对苹果；剩余成本在 Edit 粒度/范围，不在 build 发现。
- 摩擦修复：`single_change`/`quick_change` 无 requirement stage 时，
  `--reuse-requirement-from` 改为警告并忽略；有 requirement stage 但源缺
  `requirement.md` 仍报错。提交 `0458503`。
- 提交：`3ec927a`；`scripts/test.sh fast` 1891 passed。

### 1.7 v6 D8007 3 会话回归（2026-12-10）

- 场地：`sidecar-pilot-v6-regression-20261210`；A 臂（aiflow+CC），无 B 臂；
  S1 冷启动，S2/S3 lean。
- S1：**7,015,097 tokens / 230 calls / 602s / 19 次权限拒绝**；winClock guards +
  host/target build rc=0（target 需手工清理 Makefile）；recipes 初版依赖 cwd，
  已手工规范化为 `./build-host.sh` / `./build-target.sh`。
- S2：**1,388,762 / 36 calls / 170s**；behavior check 发现并修复保存/取消按钮互换
  + 时区零句柄；build rc=0；0 重问；未启动角色/新任务。
- S3：**555,745 / 43 calls / 90s**；只改 `winNetSet.c` 同类守卫；build rc=0；
  0 重问；用 recipes，无 build 命令搜索。
- 对比：S2+S3 **1.94M/79 calls** vs v3 A 2.52M/133、B 3.86M/117；质量 S2 找到
  v3 A 漏的按钮 bug。S1 7.0M vs v3 A 2.25M / B 1.44M；3 会话累计 8.96M vs
  B 5.31M = **1.69×，累计 ≤1.2× FAIL**，失败在 S1 冷启动/toolchain/权限噪声，
  不在 S2/S3。
- 结论：behavior check + self-contained recipes 在 S2/S3 生效；下一步是冷启动
  build profile/toolchain（或第二项目验证），不是继续加 delta 功能。
- recipes 契约修复：cwd-dependent 命令 warning + SKILL 要求从项目根可执行；
  提交 `5cbd1e2`；`scripts/test.sh fast` 1893 passed。

---

## 2. 未证明 / 当前缺口

1. **文件级 state/delta 已有初版 + 行为清单 + recipes**：`project.state.json` +
   `state update` + `brief/resume --delta` 已实现并在 fresh v2/v3 使用；v3 总成本已达标
   （0.90×/0.98×）；S2 行为漏检已由 delta behavior check 补上（§1.5），
   S3 的 build 命令发现由 recipes 补上（§1.6）。仍缺：S3 任务相关候选。
2. **默认路径仍重**：`vault_seed` 有 12 角色/9 剧本；`conductor start` 容易走完整 flow；
   小改动可能被拖贵。
3. **角色/交接真实价值仍未稳定**：机制能跑（route_choice / role_start/end /
   adherence）；v3 成本已达标，但 S2 B 发现行为 bug、S3 B 覆盖更广且更便宜；
   角色-only 仍漏 S2，行为清单在 delta 层有效（§1.5）；角色价值仍需多项目验证。
4. **文档膨胀/漂移**：活跃 docs 多、analysis 多；代码已有功能文档没写对，
   文档描述的 Target 被当成 Current。
5. **成本统计不可信**：`stage finish --tokens` 可手填；CC 的 `total_cost_usd`
   在 DeepSeek 代理下按 Claude 价算，不是真实账单；看 token/重复读/延迟。
6. **DeepSeek 有效上下文**：V4.1 Flash 标称 1M，但 300–500K 后质量可能下降；
   不能把 1M 当“随便塞”。
7. **冷启动 build profile 仍缺失**：profile 只有 host；target 构建命令/toolchain
   需 S1 探索，v6 S1 7.0M/230 calls/19 次权限拒绝；需在 onboard/profile 或项目文档
   预置 target build，或用 `--recipe` 记录脚本。

---

## 3. 下一步（按 FOCUS）

1. ✅ 文档收敛：默认 5 份入口 + 5 份参考；analysis/archive 不读。
2. 默认 lean：`onboard`/`conductor start`/`brief` 去掉重路径；小改动默认 quick。
3. ✅ 文件级 state/delta：`project.state.json` + `brief --delta` + `state update`
   + behavior check + recipes（2026-12-10）。
4. 2 项目 × 3 会话验证：D8007 v6 已完成；S2/S3 质量/成本改善，但 S1 冷启动使
   累计 1.69× FAIL；下一步修冷启动 build profile 或第二项目。
5. 通过后再考虑 architect/tester/UI；不通过只留配方/零写入。

---

## 4. 参考

- 为什么/判据：`docs/THESIS.md`；当前目标：`docs/FOCUS.md`。
- 决策：`docs/DECISIONS.md`（ADR-101）；想法：`docs/BACKLOG.md`。
- 历史/分析：`docs/archive/**`、`docs/analysis/**`（非基线，默认不读）。

---

_最后更新：2026-12-10｜delta behavior check + recipes + 自包含契约；v6 3 会话回归：S2/S3 改善，S1 冷启动使累计成本 FAIL；下一步修冷启动 build profile / 第二项目。_