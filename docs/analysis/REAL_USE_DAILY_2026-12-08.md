# 真实日更记录：D8007 lab Day 1（2026-12-08）

> 层级：分析稿（非基线）｜状态：Day 1 完成
> 目的：按 `PERSONAL_USE_SPEC` 的真实日更，记录四指标与摩擦；不是功能验收清单。

---

## 1. 环境/任务

| 项 | 内容 |
|---|---|
| 项目 | `/home/embedsky/aiflow-lab/d8007`（D8007 V023b lab 副本） |
| vault/data | `aiflow-real-8007` |
| 任务 | 把 `winComputerMenu`/`winPlcToosMenu` 重复的两行回绕 setter 提取成 `TREEVIEW_SetWrapBoth` 宏，行为不变，host build |
| 流程 | `quick_change`（单 stage，无角色） |
| 安全 | 只改 lab；不写 `/opt`；不 push；不部署 |

---

## 2. Day 1 执行

1. `aiflow resume --project d8007-real`：恢复 active task `T-menu-treeview-wrap-helper`、last stage `change`、known_code；**0 次重复背景提问**。
2. 复核 diff：3 文件 `+8/−4`；宏展开与原两行逐字等价。
3. `aiflow build --host`：exit 0；产物 md5 `dec3d1cb66b0e54109ee5d908e658777`（与基线一致）。
4. commit：`4db0514` `refactor(xTreeView): add TREEVIEW_SetWrapBoth helper`（3 文件，未 push）。
5. `handoff add git-notes.md`：记录 commit/build；memory `MEM-20261208-093947-fol`。
6. `resume` 复查：handoff notes 已显示 git-notes（commit）。
7. `/opt/D8007/D8007` 文件 hash：`3e342eb2…`（与基线一致，**零写入 PASS**）。

---

## 3. 四指标（Day 1 基线）

| 指标 | Day 1 |
|---|---|
| 隔天恢复时间 | 本日无前一天；resume <1s，0 次重问背景 |
| 重复解释次数 | **0** |
| handoff 复用次数 | 2（修复后 change-notes 作为 summary + git-notes 均被 resume 展示） |
| 真实公司零写入 | `/opt` hash 不变，PASS |

---

## 4. 摩擦

1. ✅ **`resume` 对 `quick_change` 不展示 `change-notes.md`（已修 2026-12-08）**：`resume` 现在优先用 active task 的 `change-notes.md` 作为 summary，并从 handoff notes 去重；git-notes 仍展示。真实 resume 已验证显示宏重构内容。
2. **`git diff --check` 把 CRLF 当 trailing whitespace**：项目是 CRLF；每次新增行都会报。不要为这个改行尾；记录为项目特性。
3. **quick task 状态语义**：`task.md=done`，但 `change-notes.md=ready_for_review`；没有 reviewer。建议 quick_change 的 change-notes 用 `done` 或明确“无复审”。
4. ✅ **known_code 仍偏长（已修 2026-12-08）**：`known_code` 的 `anchors` 截到前 3 个，保留 `anchor_count` 供 resume/brief 显示 "(+N more)"；摘要上限 240→160 字、默认条数 12→8（resume 从 61 行降到 45 行）；新增 2 条测试。

---

## 5. Day 2 恢复结果（2026-12-08）

- 新上下文子 CC（只给项目路径 + 恢复目标）：34.5k tokens / 20 calls / 65.8s。
- **0 次重问背景**；正确说出：
  - active task `T-menu-treeview-wrap-helper`，playbook `quick_change`，active stage 空；
  - commit `4db0514`、3 个文件、宏展开等价、host md5 `dec3d1cb…`、未部署/未 push；
  - 下一步：收口任务/可选 target build/部署需用户确认。
- handoff 复用：change-notes、git-notes、task.md（3 处）。
- 发现的摩擦：
  1. ✅ **packet profile 错误（已修）**：`packet.md` 指向 `aiflow_b41f12e0/profile.yaml`（aiflow 仓库），而 `state.execution.profile` 是 `d8007-real/profile.yaml`。根因：`conductor_start` 无 `--profile` 时只看 cwd；子 CC 从 aiflow 仓库 cwd 启动就用了仓库 profile。已改为**项目 state.execution.profile 优先**；`conductor start --project d8007-real --quick --dry-run` 已显示正确 profile；新增 1 条测试。
  2. ✅ **quick task 状态语义（已修 2026-12-08）**：`resume` 对 `task.md=done` 显示 `last task: ... (done)`，next 建议 new task；conductor skill/PLAYBOOKS 明确 `quick_change` 完成用 `stage finish --status done`（无复审）；现有 `change-notes.md` 已置 done。新增 1 条测试（2007+1）。
  3. `git diff --check` CRLF 假阳性；known_code 仍偏长。
- Day 2 指标：重复解释 **0**；handoff 复用 **3**；零写入 PASS（只读恢复）。

---

## 6. Day 3（2026-12-08）

| 项 | 内容 |
|---|---|
| 任务 | `winOtherSetMenu` 的 `TREEVIEW_SetWrapUpAtTop/DownAtBottom` 两行换成 Day 1 的 `TREEVIEW_SetWrapBoth` 宏；行为不变，host build |
| 流程 | `quick_change`（单 stage，无角色）；task `T-menu-winotherset-wrap-both` |
| 安全 | 只改 lab；不写 `/opt`；不 push；不部署 |

执行：
1. `aiflow resume --project d8007-real`：恢复 `last task (done)`、host md5 `dec3d1cb…`、未部署/未 push；**0 次重复背景提问**。
2. diff：1 文件 `+1/−2`；宏展开与原来两行逐字等价。
3. `aiflow build --host`：exit 0；产物 md5 `dec3d1cb66b0e54109ee5d908e658777`（与基线一致）。
4. commit：`d7b80f5` `refactor(winOtherSetMenu): use TREEVIEW_SetWrapBoth helper`（未 push）。
5. `stage finish --status done`；`handoff add git-notes.md` → memory `MEM-20261208-100340-fol`。
6. `/opt/D8007` 下今天被修改文件：**0 个**（零写入 PASS）。

四指标（Day 3）：隔天恢复 resume <1s；重复解释 **0**；handoff 复用 **2**（change-notes + git-notes）；真实公司零写入 **PASS**。

观察：`known_code` 仍偏长（13 行、anchor 列表很长），复现 Day 1 观察项；其余无新摩擦。

---

## 7. Day 4（2026-12-08）

| 项 | 内容 |
|---|---|
| 任务 | 对 Day 1/Day 3 的 wrap 宏重构跑 target（aarch64）build 验证；无代码改动 |
| 流程 | resume → `aiflow build --target` → `handoff add target-build.md`（挂在 `T-menu-winotherset-wrap-both` 下） |
| 安全 | 不写 `/opt`；不 push；不部署/不烧写 |

执行：
1. `aiflow resume --project d8007-real`：恢复 `last task (done)`、`d7b80f5`、host md5、未部署；**0 次重复背景提问**。
2. `aiflow build --target`：`ok=true`、exit 0；adapter qmake、Qt 5.15.4 aarch64、`OLD_ARM`。
3. 产物 `build-target/D8007.bin`，4,053,168 bytes，md5 `58353abd421580ccbc70fe31b3f65bc7`（与 Round 3 target 基线一致）。
4. 重链接时间 10:09 晚于源码 10:02，确认本次重新构建；告警均为既有告警。
5. `handoff add target-build.md` → memory `MEM-20261208-100916-fol`。
6. `/opt/D8007` 下今天被修改文件：**0 个**（零写入 PASS）。

四指标（Day 4）：新对话恢复 resume <1s；重复解释 **0**；handoff 复用 **1**（git-notes）+ 新写 1 条 target-build；真实公司零写入 **PASS**。

观察：target build 增量为 2.3s（仅重链接），但仍需确认 md5；无新摩擦。

---

## 8. 换形态真实任务：防御性加固 round 1（2026-12-08）

| 项 | 内容 |
|---|---|
| 用户原话 | “很多窗口文件的代码，很不规范，比如很多指针的防御性没有做……每次对话大概几个文件就完善一下……不是让你重构，也不是让你过度设计……修改完后记得编译运行” |
| 剧本 | `small_change`（requirement → development → verify），走角色 |
| 角色 | requirement（Explore 子 agent，只读）+ developer（general-purpose 子 agent，只读返回 patch/清单；主 CC 应用） |
| 范围 | `winFilePath.c`、`winNetSet.c`、`winWifiSet.c`（3 文件） |
| 结果 | 17 条守卫，`+64/−7`；commit `2e7e74c`（lab，未 push） |

执行：
1. requirement 子 agent 产出 `requirement.md` / `summary.md`（原话保留 + 范围/非目标/AC1–AC6）。
2. developer 子 agent 按风险选 3 个文件，返回 `impact.md` / 逐条守卫清单 / 精确编辑清单；主 CC 逐条核对真实代码后应用，CRLF 保持。
3. host build：`ok=true`、exit 0；移除已无用的 `struct dirent d;` 后无新增告警。
4. 运行：`SDL_VIDEODRIVER=dummy SDL_RENDER_DRIVER=software timeout -k 2 6 ./D8007.bin` → 运行满 6s 被 timeout 杀掉（exit 137），无崩溃；默认 dummy 渲染器失败时优雅退出。
5. `verify.md` + `authoritative.diff`；`/opt/D8007` 今日修改文件 **0**。

四指标（本轮）：resume 0 重问；重复解释 **0**；handoff 复用（requirement/impact/code-notes/verify）；真实公司零写入 **PASS**。

发现的摩擦/观察：
1. ✅ **developer 预算 30 tool_calls 对 3 文件偏紧（已修）**：seed 与真实 vault 的 `max_tool_calls` 30→60；ROLES §10.3 记录实测 56 calls。
2. ✅ **diff.patch 产物覆盖后丢 frontmatter（已修）**：`conductor stage start` 对 `.diff/.patch` 建空文件；`stage finish` 不再要求/写入 frontmatter；新增 1 条测试。
3. ✅ **requirement 角色被映射为 general-purpose（已修）**：11 个分析/评审/协调角色 `role.yaml` 加 `read_only: true`（developer 除外）；requirement/architect 的 `agent_type` 测试改为 `Explore`。
4. host 无 Xvfb；`dummy` + `software` 渲染可让程序启动运行，但未做界面交互 smoke。
5. `git diff --check` 对 CRLF 项目仍假阳性（已知）。

下一轮候选已写进 handoff `next-round.md`：`winSecAdj.c:397/469/487`、`winCurveSet.c:965-967`，以及本轮 3 文件尚未覆盖的回调。

---

## 9. 换形态任务 round 2（2026-12-08）

| 项 | 内容 |
|---|---|
| 剧本 | `small_change`（requirement → development → verify） |
| 文件 | `winSecAdj.c`、`winCurveSet.c`（2 文件） |
| 守卫 | 5 条（3 处 malloc 判空 + 2 处创建入口句柄/分配判空） |
| diff | `+19/−0`，CRLF 保持 |
| commit | lab `e752967`（未 push） |

执行：
1. requirement 子 agent（现在 `agent_type=Explore`）产出精简的 round-2 requirement/summary。
2. developer 子 agent 读 2 文件，返回 5 条守卫 + 精确编辑清单；主 CC 逐条核对（`break` 均在 `switch` 内）后应用。
3. host build：`ok=true`、exit 0、无新增告警。
4. 运行：`SDL_VIDEODRIVER=dummy SDL_RENDER_DRIVER=software timeout -k 2 6 ./D8007.bin` → 6s 后被 timeout 杀掉（exit 137），无崩溃。
5. `verify.md` + `authoritative.diff`；`/opt/D8007` 今日修改文件 **0**。

四指标（本轮）：resume 0 重问；重复解释 **0**；handoff 复用；零写入 **PASS**。

摩擦修复验证：
- requirement `agent_type=Explore`、`read_only=true`（修复生效）。
- developer 28 tool_calls / 65k tokens，在预算 60 内（修复生效）。
- `.diff` 产物不再要求 frontmatter（修复生效，本轮无需 `--repair-frontmatter`）。

下轮候选已写入 `T-defensive-windows-2/next-round.md`：`winCurveSet.c:974`、两文件 `_close`/`ReDraw`/其它回调，以及 round 1 遗留。

---

## 10. 换形态任务 round 3（2026-12-08）

| 项 | 内容 |
|---|---|
| 剧本 | `small_change`（requirement → development → verify） |
| 文件 | `winSecAdj.c`、`winCurveSet.c`（2 文件，继续处理 round 2 残余） |
| 守卫 | 11 条：回调/入口 `pDialogStatus`/`hData`/`pEdit` 判空、`_close` 防二次释放、`hName` 分配、`pArray` 判空、`GetCrossType` NULL |
| diff | `+31/−2`，CRLF 保持 |
| commit | lab `2273ae8`（未 push） |

执行：
1. requirement 子 agent（Explore）产出 round-3 requirement；developer 子 agent 做“XDIALOG 信任边界统一判空 + 调用图可达性核对”，返回 11 条守卫。
2. 主 CC 逐条核对真实代码后应用；host build `ok=true`、exit 0、无新增告警。
3. 运行：dummy+software 6s 后被 timeout 杀掉，无崩溃；`/opt` 零写入 PASS。
4. `verify.md` + `authoritative.diff`；`next-round.md` 记录 round 4 候选。

摩擦/观察：
- **有效预算 = min(role 60, mode `standard` 30)**：本轮全文件可达性分析用了 111 tool_calls，超门禁，`--allow-budget` 记录接受。只提高 role 预算不够，mode 预算仍是 30。
- ✅ **已调整（2026-12-08）**：`vault/personal/budgets.yaml` 覆盖 `modes.standard` 为 120 calls / 400k tokens；developer role 60→120；实测 `effective_budget(...)=120/400000`。本轮 111 calls 现在在预算内。
- 全文件调用图分析比“表面对齐”贵很多（152k tokens / 111 calls / 约 11 分钟）；但覆盖面更完整。

四指标（本轮）：resume 0 重问；重复解释 **0**；handoff 复用；零写入 **PASS**。

---

## 11. 换形态任务 round 4（2026-12-08）

| 项 | 内容 |
|---|---|
| 剧本 | `small_change`（requirement → development → verify） |
| 文件 | `winFilePath.c`（1 文件，有界读取） |
| 守卫 | 13 个判断点：`_close`/`ReDrawObject`/`_Initialize` 的 `pDialogStatus`/`hData==0`/h2p、`_Ok_kt` 的 `hData==0`/`hpText==0`、`LoadList*` 的 `hpText==0` |
| diff | `+13/−0`，CRLF 保持 |
| commit | lab `05650cc`（未 push） |

关键依据：`GUI_DEBUG_LEVEL=0` 下 `GUI_ALLOC_h2p(0)` 返回伪指针而非 NULL，所以必须“先判句柄 0，再 h2p”；此前只判 NULL 拦不住 0 句柄。

执行：requirement Explore → developer 有界读取（58 calls / 60k tokens）→ 主 CC 核对并应用 → host build exit 0、无新增告警 → dummy+software 运行 6s 无崩溃 → `/opt` 零写入 PASS → `verify.md` + `authoritative.diff` + `next-round.md`。

四指标（本轮）：resume 0 重问；重复解释 **0**；handoff 复用；零写入 **PASS**。

观察：预算调整后 58 calls 在 120 内，有界读取生效；`_close` Free 后未置 `hData=0` 等留待后续。

---

## 12. 暂停加固 + aiflow 优化（2026-12-08）

- 用户决定暂停防御性加固（round 4 完成，后续候选已写入 `T-defensive-windows-4/next-round.md`），转 aiflow 优化。
- 证据：round 1–4 每轮都重复派 requirement 子 agent（约 12–13k tokens / 10s），而需求没有变化。
- 优化：`aiflow conductor start --reuse-requirement-from <上一轮task>`：
  - 复制源 task **已批准**的 `requirement.md`（及 `summary.md`）到新 task；
  - frontmatter 改为新 `task_id`、`status: approved`，追加 `reused-from:<source>` 证据；
  - `next_stage` 直接到 development，跳过 requirement stage；
  - 源未批准/不存在 → 失败；目标已存在 → 跳过；`--dry-run` 只预览。
- 新增 2 条契约测试；文档同步 `CONDUCTOR.md`、`PLAYBOOKS.md`、conductor skill（repo + 本机）。
- 随后 `known_code` 再收口：摘要上限 240→160 字、默认条数 12→8；真实 resume 61→45 行；新增 1 条测试。
- 新增 `aiflow budget show`：打印 role/mode/industry 的生效 `min` 与来源（built-in / personal override），不再需要读 `budgets.py`；新增 3 条测试。
- Windows 复跑（2026-12-08）：Windows CC 在 `9fa838f` 复跑发现 CRLF frontmatter 与 Windows 路径写守卫问题，修复提交 `507c285`（`normalize_newlines`、生成物统一 LF、write guard 支持 `C:\`/UNC、3 条回归测试）；Windows **1950 + 52, 0 failed**（168.82s）；Linux 复跑 **2017 + 2, 0 failed**（56.06s），跨平台门双绿。
- 发布包重建（2026-12-08）：Linux 本体包 `55,258,962 B`、sha256 `137380dc…`，已生成 `.sha256`，**未上传**。GitHub 下载 python-build-standalone 挂起（10+ 分钟 0 字节）；改用现有 `runtime/python` + 空 pylib + 华为云 PyPI 镜像构建，避坑步骤已写入 `docs/PORTABLE_DISTRIBUTION.md`。RAG addon/models 已在 release，本轮**只更新本体包**。

---

## 13. 下次接手（避免重复解释）

- 先读：`CLAUDE.md` → `docs/STATUS.md` §1.0/§3/§7 → 本文件 → `docs/analysis/ROLE_WORKFLOW_DESIGN_2026-12-07.md` §4/附录 → `docs/ROLES.md`。
- 当前：A lab `/home/embedsky/aiflow-lab/d8007` HEAD `05650cc`，工作树干净；板上 Round 2 固件 `58353abd…`，服务 active；人工 AC2–AC5 待上板。
- MCP：改了 `conductor.py`/conductor skill 后需要 Reload Window/新会话；CLI 是当前代码。
- 下一步：防御性加固**已暂停**（round 5 候选在 `T-defensive-windows-4/next-round.md`）；新对话先 `resume`，再按用户指定的 aiflow 优化/任务走；多轮延续任务用 `--reuse-requirement-from`。
- 已修：resume quick change-notes、conductor start profile 优先级、done task 显示/quick change done、handoff add 摘要、旧长记忆清理。
- 未修/观察：`git diff --check` 对 CRLF 假阳性；板上人工 AC2–AC5；developer 3 文件预算偏紧；requirement agent_type 映射。

---

## 14. 证据

- A lab commits：`4db0514`（Day 1）、`d7b80f5`（Day 3）、`2e7e74c`（防御性加固 round 1）、`e752967`（round 2）、`2273ae8`（round 3）、`05650cc`（round 4）
- handoff：`aiflow-real-8007/vault/projects/d8007-real/handoffs/T-menu-treeview-wrap-helper/`
- memory：`knowledge/memory.jsonl`（`MEM-20261208-093947-fol` 等）
- `/opt` hash：`3e342eb2accfc26e02a198890fedc52282e8dca292bff0904b3fc24f90154d1a`

---

_最后更新：2026-12-08｜Day 1：quick_change 宏重构，commit 4db0514；0 重复解释；零写入 PASS；resume quick_change change-notes 已修（2005+1）。Day 2：新上下文 0 重问、handoff 复用 3；packet profile 错误已修（2006+1）；quick task 状态语义已收口（last task done + change-notes done，2007+1）。Day 3：winOtherSetMenu 统一用 wrap 宏，commit d7b80f5，host md5 不变；resume 0 重问、handoff 复用 2、零写入 PASS；无新摩擦。Day 4：target build 验证 md5 58353abd 与 Round 3 基线一致；resume 0 重问、零写入 PASS。换形态任务：`small_change` 角色流程完成窗口文件防御性加固 round 1（3 文件、17 条守卫、commit 2e7e74c）；host build+启动通过；发现并修复 developer 预算偏紧、diff frontmatter、requirement agent_type 三个摩擦。round 2 完成（2 文件、5 条守卫、commit e752967），三个修复均在流程中验证生效。round 3 完成（2 文件、11 条守卫、commit 2273ae8）；发现有效预算受 mode `standard` 30 限制（111 calls 用 allow-budget 接受），随后把 standard 覆盖为 120/400k、developer 120。round 4 完成（winFilePath.c、13 个判断点、commit 05650cc），58 calls 在预算内。随后暂停加固，转向 aiflow 优化：新增 `conductor start --reuse-requirement-from`（多轮任务复用已批准需求，跳过 requirement stage），新增 2 条测试；`known_code` 摘要 240→160 字、条数 12→8，真实 resume 61→45 行，新增 1 条测试。Windows 复跑 `9fa838f`+CRLF 修复：Windows 1950+52、Linux 2017+2，均 0 failed。_