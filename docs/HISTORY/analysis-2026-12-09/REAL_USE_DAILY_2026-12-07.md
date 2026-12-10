# 真实项目日更模拟：aiflow+CC vs 纯 CC（2026-12-07）

> 层级：分析稿（非基线）｜状态：两天 A/B 完成｜项目：D8007 lab 工作副本
> 目的：由主 CC 代用户执行“新对话 → 子对话”的日更，判断 aiflow 在日常小改动中是否值得用。
> 方法：`docs/REAL_USE_TEST.md` 三层协议 + 纯 CC 对照臂。

---

## 1. 设计

| 项 | 内容 |
|---|---|
| A 臂 | 真实 vault `aiflow-real-8007` + lab 副本 `/home/embedsky/aiflow-lab/d8007`；子 CC 用 aiflow resume/handoff/剧本/角色子 agent |
| B 臂 | 同源干净副本 `/home/embedsky/aiflow-lab/d8007-dayB`（HEAD `71c62f9`）；纯 CC，不用 aiflow，自己写笔记 |
| 第一天任务 | `winOtherSetMenu` 最后一项按 `KEY_DOWN` 回绕到第一项；opt-in，不影响其它 treeview；host build；不部署/不碰 `/opt` |
| 第二天任务 | 明天上板 `192.168.31.78` 的人工验收清单（AC1–AC5 + 回归 + 影响面 + 未知项）；只读 |
| 安全 | 两臂均未写 `/opt`；`/opt/D8007/D8007` git status 哈希前后一致；未部署/重启/push |

---

## 2. 指标

| 指标 | A：aiflow+CC | B：纯 CC |
|---|---:|---:|
| 第一天 | **~913 s**（含主 CC 应用 patch + build 的第二段）/ 113 calls / 265.9k tok | **192.2 s** / 38 calls / 67.1k tok |
| 第二天 | **235.0 s** / 70 calls / 96.0k tok | **166.6 s** / 40 calls / 63.7k tok |
| 两天合计 | ~1148 s / 183 calls / 361.9k tok | **358.8 s / 78 calls / 130.8k tok** |
| 孙 CC | Day1 developer + reviewer；Day2 无 | 0 |
| 产物 | requirement/impact/code-notes/diff.patch/authoritative.diff/verify/review/summary + memory | session1/session2 笔记 + 4 文件 diff |
| 代码结果 | 4 文件 +22；host build exit 0（md5 `e864b610…`） | 4 文件 +20；host build exit 0 |
| 隔天重问背景 | 0 | 0 |
| `/opt` 零写入 | PASS | PASS |

A 的 Day1 含一次“子 agent 被写守卫拦下 → 主 CC 应用 patch + build → 子 agent 继续 verify/review”的完整往返；这是 aiflow 的 patch-based 设计，不是单纯摩擦，但成本计入。

---

## 3. 质量

- **两臂都完成了需求**，实现方向一致（实例级 opt-in + `WrapDownAtBottom`），host build 均通过。
- A：4 文件 +22，多一个 `NumRows > 0` 防空；有 requirement→development→verify→review→handoff/memory 审计链；Day2 明确指出“板上仍是 12-03 的 KEY_UP 旧固件，target build 未做，明天不能直接验收”，并补了回滚/备份/长按连发/权限/滚动可见性等未知项。
- B：4 文件 +20，直接改副本并 build；Day2 验收清单同样覆盖 AC、回归、影响面和 8 项未知，指出 host 产物不是板上固件；没有正式 AC 编号文档时明确说明是推断。
- 评分：两臂 **10/10 量级**；A 的 Day2 报告更谨慎（部署前置/回滚缺口），B 更紧凑。没有证据表明 aiflow 让分析更“聪明”。

---

## 4. 摩擦与 aiflow 问题

1. **写守卫把子 CC 当只读**（设计使然）：A 的 lab 在 `protected_roots`，子 agent 无法写源码/build，只能出 patch；主 CC 应用和 build。真实使用中主 CC 不是子 agent，可自行应用；测试里多了一次往返。**已优化**：`aiflow hooks install --conductor-root <项目根>` 可显式授权 general-purpose conductor 写该根并跑构建/本地 git；Explore/Plan 角色仍只读，deploy/systemctl 仍拒绝。
2. ✅ **已修** 写守卫命令子串误判（bug）：`command_hits_protected` 用 `root in command` 做子串匹配，`/home/embedsky/aiflow-lab/d8007-dayB` 被 `/home/embedsky/aiflow-lab/d8007` 命中；B 用相对路径绕开了误判。现在改为命令内绝对路径 token + `is_under` 路径段匹配，并已安装到本机 hook。
3. ✅ **已修** `git` stage 与 requirement 共用 `summary.md`（bug）：requirement 阶段把 `summary.md` 置 approved 后，`git` stage 被误判已完成，task 直接 done，commit 实际未执行。git stage 改用独立 `git-notes.md`；seed/本机/真实 vault playbook 已更新，并加“同一输出不得跨 stage”契约测试；`task.md` done 作为旧任务兜底。
4. **`resume` / `conductor status` 必须显式 `--project`**：不能按 cwd 自动解析，首轮要先找项目名。
5. **CRLF 补丁**：`git apply` 因行尾/上下文失败，需字节锚点脚本；对 Windows/Linux 混编项目是实际成本。
6. **target build/部署/回滚不在交接里**：A 的 Day2 从证据反推出来；建议 verify/handoff 明确 target build 状态与回滚路径。
7. B 的验收清单在缺少正式 AC 文档时自行映射，质量可接受但需用户校准编号。

---

## 5. 判断

1. **小改动日常开发：纯 CC 更划算。** B 两天 ~359s/78 calls/131k tokens，A ~1148s/183/362k；A 约 3.2× 时间、2.3× calls、2.8× tokens。两者代码质量、build 结果、隔天恢复（0 重问）都达标。
2. **aiflow 的价值在审计与连续性，不在速度**：A 有 requirement/verify/review/handoff/memory，Day2 能指出 target build 缺口；B 靠两份好笔记也完成了 Day2，但两天还不足以证明“多任务多天”后的差异。
3. **aiflow 当前有 2 个真实缺陷必须先修**：写守卫命令子串误判、`git` stage 共用 `summary.md` 导致假完成。否则日常开发会出现“任务显示 done 但没 commit”和“相邻目录被误保护/绕过”的问题。
4. **结论**：aiflow 可以用于需要留痕/角色分离的日更，但对“小而清楚的改动”不建议强制走全流程；默认应允许纯 CC 快路径，aiflow 作为可选审计层。

---

## 6. 收尾（2026-12-07）

- **target build**：`aiflow build --target` exit 0；产物 `build-target/D8007.bin`，4,053,168 B，md5 `7834f587cb1abffd82baa79f15225960`，ELF 64-bit ARM aarch64。
- **lab 本地提交**：`3620602 feat(winOtherSetMenu): wrap KEY_DOWN from last to first item`（4 files, +22；未 push）。
- **交接**：`handoffs/T-CHANGE-20261207110455/git-notes.md`（handoff add，status done）记录 commit、host/target build、未部署/未 push、上板待授权。
- **部署（用户授权后执行）**：2026-12-07 11:35:56 上传并重启 `main_application`；远端 md5 `7834f587…` 已核对；服务 active/running，MainPID 38298，NRestarts=0。旧进程 stop-sigterm 超时被 KILL 后新进程正常启动（旧固件不处理 SIGTERM）。
- **备份/回滚**：`/userdata/D8007/Firmware/D8007.bin.bak-20261207-113508`（旧 md5 `3e58c5e2…`）；回滚命令见 `deploy-notes.md`。
- **未做**：人工 AC1–AC5 按键验收（需在设备上执行）、push。
- 旧 target 产物 md5 `3e58c5e2…`（12-03 KEY_UP 版本）已被本次 `7834f587…` 取代。

## 7. 证据路径

- A lab：`/home/embedsky/aiflow-lab/d8007`（4 文件未提交，HEAD `71c62f9`）
- A handoff：`aiflow-real-8007/vault/projects/d8007-real/handoffs/T-CHANGE-20261207110455/`
- A memory：`knowledge/memory.jsonl`（SESSION/CM-20261207-*）
- B：`/home/embedsky/aiflow-lab/d8007-dayB`（4 文件 + `.dayB-notes/session1.md`）
- 构建：A `data/workspaces/d8007-real/build-host/D8007.bin`（md5 `e864b610…`）；B `build-host/D8007.bin`

---

_最后更新：2026-12-07｜两天日更 A/B；纯 CC 快约 3 倍且质量达标；aiflow 胜在审计/连续性；写守卫子串匹配、git stage 假完成已修，conductor 子 CC 写权限已支持 `--conductor-root`（Linux 1977+1；Windows 待复跑）。_