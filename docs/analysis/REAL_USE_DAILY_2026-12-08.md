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
| handoff 复用次数 | 1（git-notes 被 resume 展示；change-notes 在提交前未被 resume 展示） |
| 真实公司零写入 | `/opt` hash 不变，PASS |

---

## 4. 摩擦

1. **`resume` 对 `quick_change` 不展示 `change-notes.md`**：active task 有 `change-notes.md`，但 resume 的 summary 回退到 onboarding summary；handoff notes 只列 verify/git/deploy。用户/下一个 CC 需要自己打开 change-notes。建议：resume 对 quick_change 优先展示 `change-notes.md`，或把它加入 handoff notes。
2. **`git diff --check` 把 CRLF 当 trailing whitespace**：项目是 CRLF；每次新增行都会报。不要为这个改行尾；记录为项目特性。
3. **quick task 状态语义**：`task.md=done`，但 `change-notes.md=ready_for_review`；没有 reviewer。建议 quick_change 的 change-notes 用 `done` 或明确“无复审”。
4. **known_code 仍偏长**：12 行，部分 anchor 列表很长；可后续加 anchor 上限/过滤。

---

## 5. Day 2 计划

- 新对话只给：`项目路径 + 目标`；先 `aiflow resume --project d8007-real`。
- 目标：不看聊天上下文，能说出 active task/commit/git-notes/下一步；0 次重复背景。
- 下一个真实小任务：可选 `winOtherSetMenu` 也切到宏，或用户指定。
- 记录四指标，特别关注 resume 是否展示 quick_change 的 change-notes。

---

## 6. 证据

- A lab commit：`4db0514`
- handoff：`aiflow-real-8007/vault/projects/d8007-real/handoffs/T-menu-treeview-wrap-helper/`
- memory：`knowledge/memory.jsonl`（`MEM-20261208-093947-fol` 等）
- `/opt` hash：`3e342eb2accfc26e02a198890fedc52282e8dca292bff0904b3fc24f90154d1a`

---

_最后更新：2026-12-08｜Day 1：quick_change 宏重构，commit 4db0514；0 重复解释；零写入 PASS；摩擦：resume 不展示 quick_change 的 change-notes。_