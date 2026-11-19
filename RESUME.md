# RESUME：中断恢复点

> 层级：L2 状态｜状态：🚧 当前有效｜必读：是｜最后更新：2026-11-19
> 用途：让下一个对话 5 分钟内知道"现在做到哪、下一步、有什么阻塞"。
> **历史归档**：旧轮次、P0/P1 记录、旧分组表 → `docs/archive/HISTORY.md`。接手时不要读历史。

---

## 最后更新
2026-11-19

## 当前任务
**文档体系已按新路线重构完成（2026-11-19）。W0 进行中：文档完成；`profiles/` 残留已删、demo 模板移到 `profiles/templates/`；剩余真实 profile 文件、安全点、Windows 残留。下一步 W1（D8013 Qt/Linux 闭环）。**

本次新增/重构：
- 新增 `docs/OPERATING_MODEL.md`（项目接管 7 步 / tool-first / 问用户 vs 自己查 / profile 闭环 / 证据 / Token / RAG）
- 新增 `docs/ROUTE.md`（当前 W0-W6，唯一路线）
- 新增 `docs/PROFILES.md`（Profile v2 + D8013/D500/HC32 真实例子）
- 新增 `docs/WORKFLOWS.md`（三条真实闭环 + 验收 + 失败处理）
- 新增 `docs/EVIDENCE_AND_RAG.md`（证据模型 / case / 数据 / RAG / Token）
- 重构 `ARCHITECTURE.md`（brief/doctor + Profile v2 + adapter/capability + evidence/autonomous）
- 增补 `CONVERSATION_RULES.md` §八（R37-R43 工具优先/项目接管/问用户/证据/Token/数据）
- 更新 `CLAUDE.md`（入口读法 + 工具优先 8 条）

## 任务状态
✅ 文档 CC 原生化 ｜ ✅ 文档按新路线重构 ｜ ✅ P0 12/12 ｜ 🟡 P1 14/19（质量债） ｜ 🟡 W0（文档/清理部分完成） ｜ ⬜ W1/W2/W3/W4/W5

## 环境状态
- **主机**：Ubuntu 22.04，192.168.31.220；`/opt/App` 真实项目；Qt Creator kit 已确认。
- **RK3568**：192.168.31.172，root 免密；`main_application.service`；gdb/gdbserver 9.2；core=apport/`LimitCORE=infinity`。
- **Windows**：192.168.31.56（DESKTOP-EHH195D，用户 PC）；IAR 7.3/9.2、Keil UV4 5.41、JLink V9.80；项目 `E:\Temp_MJ\D500\main\V218`、`E:\aiflow\test\wirelessLed`。**凭据不落盘**；后续优先 SSH key。
- 详见 `docs/environment.md` 和 `docs/PROFILES.md`。

## 阻塞点
无。

## 未决问题（按优先级）
0. **IAR 版本**：D500 用 IAR 7.3 headless 构建 0 errors；IAR 9.2 因 CMSIS 缺 `core_cmFunc.h` 失败。`build_iar` 必须由 profile 显式指定 `exe`，不要默认最新。
0.1 **core dump**：目标板 `core_pattern=apport`、`coredumpctl` 未安装、SSH shell `ulimit -c=0`、服务 `LimitCORE=infinity`。优先 `/var/crash` + gdbserver；不擅自改公司设备。
0.2 **无痕残留**：`E:\aiflow\test\wirelessLed\.mcp.json`、`CLAUDE.md`（需批准后清理）；仓库 `profiles/.aiflow/`、`profiles/test-upload.txt` 已删除；`measurement.py` 无 db 时写 CWD `.aiflow/measurements` 待修。
0.3 **质量债**：P1-6/7/11/18/19（RAG 分块/embedder 缓存/daemon 吞异常/评估集/user_execute warnings）；不阻塞 W 路线。
0.4 **工具面/内部 DS**：MCP 33 个工具、默认 workflow 调 DS；W5 收敛到 10 个 + evidence 模式。

## 下一轮操作

### 第 1 步：接手（只读，不写）

按 `CONVERSATION_RULES.md` R1 六步。重点读：
1. `docs/WHAT_IT_IS.md`（全文）
2. `RESUME.md` 顶部 + §下一轮操作
3. `ARCHITECTURE.md` §2/§3；`CONVERSATION_RULES.md` §零/§一/§三/§四
4. `docs/OPERATING_MODEL.md` + `docs/ROUTE.md`（全文）
5. `docs/PROFILES.md` / `docs/WORKFLOWS.md` / `docs/EVIDENCE_AND_RAG.md`（按任务）

读完一句话总结"这个项目是什么、当前路线是什么、下一步做什么"。

### 第 2 步：sanity check（只报告，不修改）

- 文档是否存在（`README.md` §7 索引）。
- `docs/ROUTE.md` 的 W0-W6 与 `PROGRESS.md` 是否一致。
- 三份真实 profile（D8013/D500/HC32）是否存在、路径是否可达。
- 当前 `git status` 是否干净（文档改动除外）。

报告完停下。

### 第 3 步：确认本轮做哪个 W（R1.6）

**建议顺序：W0（1-2 天）→ W1（D8013，1 周）→ W2（D500 IAR，1 周）→ W3（HC32 Keil，3-5 天）→ W4（泛化）→ W5（证据/Token）。**

- W0：清理无痕/安全点、建三份真实 profile、删除仓库残留、更新 PROGRESS。
- W1：QtKitAdapter + run + deploy service + gdbserver + core。
- W2：IarBuildAdapter(7.3) + JLinkFlashAdapter + McuGdbAdapter + serial。
- W3：Keil + JLink + serial + policy/旧日志。
- W4/W5 见 `docs/ROUTE.md`。

### 第 4 步：执行（tool-first）

- 先 `brief`/`doctor`；再 build/run/deploy/logs/debug；再测试；最后才自己查。
- 未知项一次问用户；工具没有的能力，自己查后回填 profile。
- 证据引用；不可逆动作确认；不写公司仓库。
- 每个 W 完成时更新 `RESUME.md`/`PROGRESS.md`/`TESTING.md`。

### 约束

- 旧 P0/P1/P2 是质量债，不是主线；不要用旧 P 编号替代 W 路线。
- 不复制公司项目进 aiflow；profile 指向原路径。
- 不把密码/密钥写进 profile/docs；Windows 后续优先 SSH key。
- 不改公司 `.ewp`/`.uvprojx`/`.gitignore`；需要时先问。
- 不 push，除非指挥官明确批准。

## 最近两轮摘要
- **2026-11-19 文档重构**：新增 OPERATING_MODEL/ROUTE/PROFILES/WORKFLOWS/EVIDENCE_AND_RAG；重构 ARCHITECTURE；增补 CONVERSATION_RULES §八；更新 CLAUDE 入口。
- **2026-11-18/19 真实环境验证**：D8013 Qt/Linux 路径/Qt kit/服务/gdbserver/core 已确认；D500 IAR 7.3 headless 0 errors；HC32 Keil UV4 0 errors + JLink Verify OK。

## 历史
→ `docs/archive/HISTORY.md`（旧轮次、P0/P1 记录、分组表；接手不读）

---

_本文件每轮对话结束前必须更新。不更新的后果是：下一个对话失忆。_

_最后更新：2026-11-19｜文档按新路线重构完成；当前任务改为 W0/W1；环境/IAR/Keil/D8013 实测事实入 RESUME；旧 P1 质量债保留。_