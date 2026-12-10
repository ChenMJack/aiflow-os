# 真实项目 lab 演练：RK3568 C/SDL/qmake（D8007）

> 层级：L2 记录｜状态：✅ 已完成第一轮接入 + 构建；🚧 部分 findings 待评估｜最后更新：2026-11-30
> 边界：src 在公司原目录只读；lab 副本在 `/home/embedsky/aiflow-lab/d8007`；不提交源码/产物。
> 目的：用真实规模项目验证 aiflow 接入、角色/剧本、检索、构建证据链，并收集真实痛点。

---

## 1. Lab 设置

| 项 | 值 |
|---|---|
| 来源 | `/opt/D8007/D8007/V023b`（只读） |
| lab | `/home/embedsky/aiflow-lab/d8007` |
| 源码 | 33MB；排除 `build-*`、`*.o`、`*.bin`、`*.d`、`.qmake.stash` |
| git | lab 内初始化 `main`；1 个快照 commit |
| 补充文档 | `README.md`、`docs/architecture.md`、`docs/CONTRIBUTING.md`、`docs/decisions/ADR-0001` |
| aiflow data | `/home/embedsky/aiflow-lab/data` |
| aiflow vault | `/home/embedsky/aiflow-lab/vault`（roles/playbooks 软链全局资产） |

原公司目录未写；lab git 保持干净。

---

## 2. 接入结果

- `aiflow init`：识别 `qt-qmake`、git、顶层 `COMMON/FIRMWARE/docs`；生成 profile 草稿。
- 手动补 profile：`pro_file=FIRMWARE/D8007/D8007.pro`、`qmake=/opt/Qt5.14.2/...`、`defines=[X86]`、`write_paths=["."]`。
- `aiflow project attach`：lab vault + data 隔离；`state.phase=code_init`。
- `aiflow brief`：verified/inferred/unknown 正常；发现 README/docs。
- `aiflow doctor`：build/adapters/交叉编译器候选正常；deploy 未配置。
- `aiflow analyze`：1868 文件 / 9904 symbols；COMMON 7220 / FIRMWARE 2684。
- `aiflow retrieve`：命中了 `winMain.c:3846` 等真实符号。
- `aiflow build --host`：第一次因 `DEFINES` 失败；补 `X86` 后 **exit 0**，产物 `D8007.bin` 4.2MB，约 16.6s。
- `aiflow build --target`（OLD_ARM / TQ3568 旧 gcc）：**exit 0**，产物 3.9MB，约 19.5s；`file`/`readelf` = **ELF 64-bit ARM aarch64**，GNU/Linux 4.19.0。
- `aiflow project remember` + `recall`：记录并召回 “qmake requires X86 define”。

主 CC 子对话（模拟用户首次接管）输出了 verified/inferred/unknown、剧本/角色路线和 5 个批量问题；以下是它暴露的真实缺口。

---

## 3. Findings 与处理

| # | Finding | 严重度 | 处理 |
|---|---|---|---|
| F1 | `init` 对 nested `.pro` 只提示、不自动填；`DEFINES+=X86` 未识别，首次 build 失败 | 高 | ✅ 已修：自动找唯一嵌套 `.pro`；检测 `contains(DEFINES, X86)` 时预填 `defines: ["X86"]`；新增测试 |
| F2 | `retrieve` 中文/数字分词差：`布局` 直接无 token；`800x480` 丢 `800/480`；符号命中被 `E8000L` 这类数字名噪声占满 | 高 | ✅ 已修：中文整段+二元组、数字/`800x480` 拆分、符号匹配跳过纯数字、同一文件最多 2 条 line hit；新增测试 |
| F3 | `brief` 不读 README/docs，`Read first: none`，明明有架构文档 | 高 | ✅ 已修：`project_docs` + 合并进 `read_first`；新增测试 |
| F4 | `doctor` Ready 列 `aiflow deploy`，同一输出 Missing 又写 deploy.host/target_dir 未配 | 中 | ✅ 已修：缺项非 0 不再列入 can_run；新增测试 |
| F9 | 配好 `build.target` 后，doctor 仍列 “Unknown: build.target”，且 can_run 只给泛化 build | 中 | ✅ 已修：过滤已满足的 capabilities.unknown；v2 分别给 `--host`/`--target`；新增测试 |
| F5 | `qt-qmake` 分类对 `CONFIG -= qt` 的 C/SDL 项目误导；brief 推 `qt_debug_crash` | 中 | ✅ 已修：新增 `c-qmake` 类型 + `c_qmake_debug_crash` 工作流；brief 不再误报 qt；新增 7 条测试 |
| F6 | `existing_code_onboarding` 到 memory 结束，没有桥接到 requirement/architect/feature_development | 中 | ✅ 已修：playbook `next` 路由（change/architecture/bug）+ 默认留在 code_init；conductor skill 1.1；新增 12 条测试 |
| F7 | `retrieve` 仍是词法检索；中文问“布局”无法语义命中 `LCDConf.h`（文件里是英文 `LCD_SIZE` 注释） | 中 | 记录：先靠 `brief` docs + 定向读文件；RAG 可选，不默认 |
| F8 | 项目默认已是 800×480（`_D8015_` 未定义）；737 只有注释，无源码 | 信息 | 项目事实：适配是逐窗坐标/控件，不是分辨率；737 来源需用户提供 |

---

## 4. 本轮修复的代码/测试

| 文件 | 变更 |
|---|---|
| `aiflow/tools/init.py` | 唯一嵌套 `.pro` 自动识别；X86 host 分支预填 |
| `aiflow/cognition/retrieve.py` | 中文/数字 token、`800x480` 拆分、符号去数字噪声、文件多样性 |
| `aiflow/tools/brief.py` | README/docs → `project_docs` + `read_first` |
| `aiflow/doctor/checks.py` | can_run build/deploy 只在缺项为 0 时列出；v2 host/target 分别给命令；过滤已满足的 unknown；`c-qmake` 按 v2 host/target 侧检查 |
| `aiflow/tools/init.py` | `CONFIG -= qt` → `c-qmake`；qmake v2 骨架按实际类型渲染；c-qmake 走同一套 nested `.pro`/X86 预填 |
| `aiflow/workflows/c_qmake_debug_crash.yaml` | C/SDL qmake 证据链（复用 qt 节点与摘要渲染器，不再误报 qt） |
| `aiflow/core/evidence.py` | `c-qmake` 崩溃走 Linux core_dump/journalctl/gdb 证据链 |
| `vault/playbooks/existing_code_onboarding.yaml` + `docs/schema/playbook.schema.yaml` | 新增可选 `next` 路由：change/architecture/bug → 对应剧本；默认留在 code_init |
| `aiflow/tools/playbooks.py` | `playbook validate` 校验 next 目标剧本存在、phase 属于状态机 |
| `cc_skills/conductor/SKILL.md` | 1.1 节：接管完成后按用户意图提 next 路由，确认后再 `state set` |
| tests | `test_retrieve.py`、`test_brief_docs.py`、`test_init_qmake_v2.py`、`test_doctor_readiness.py` |

当前 Linux：**1696 passed + 1 skipped**；fast **1528 passed / 169 deselected**。Windows 未复跑。

---

## 5. 下一步

1. 用户回答主 CC 的 5 个问题（737 来源、目标宏分支、验收标准、部署/串口、改造边界）。
2. F5/F6 已修；架构评审已实跑（见 §6）；下一步按用户真实需求选择：具体改造 / 排错，或先停在 requirement。
3. 可选：在 lab 上跑一个最小 UI 适配任务（先只读分析，再 patch + host build + 截图证据）。
4. 不提交 lab 源码/产物；不碰 `/opt/D8007`。

---

## 6. F6 路由实跑：D8007 架构评审（2026-11-30）

- **路由**：`existing_code_onboarding` → `architecture` → `architecture_review`；`state.phase=requirement`、`active_task=T-ARCH-D8007-01`。
- **执行**：主 CC conductor + architect（只读子 agent）+ reviewer（只读子 agent）；复审闭环 1 轮（changes_requested → approved）。
- **产物**（lab vault，不在公司目录）：`architecture-scope.md`、`architecture.md`、`interfaces.md`、`risks.md`、`adr.md`、`summary.md`。
- **关键结论**：单进程/单二进制；COMMON↔app 至少两个反向依赖环；PLC 扫描跑在 GUI 线程 idle 分支；`Param`/`Gutta` 是二进制 ABI；构建/仓库存在死代码、近似副本与 **ODR 违规**。
- **复审修正**：Gutta 活实现归属 `SRC/COMMON/Gutta.c`（`pro:980`）、`GUI_X.c` 行号、`VAR_RANGE` 计数口径、线程点 16 处/13 文件；reviewer 复核 ODR 风险升 **high**。
- **本地查证（2026-11-30）**：入口 `main.c:224`；触摸在 lab 走 SDL 鼠标（`GUI_TOUCH_X_MeasureX/Y` 返回 0）；Gutta 三副本，活实现 `SRC/COMMON/Gutta.c`；去掉 `--allow-multiple-definition` 链接 rc=2，`g_wifi_*` 各 142 处重复（根因 `wifi.h:11-13`）；PLC 三上下文 `InPlcTask`/`AppTaskExPlc`/`PrgProcess`。
- **用户确认（2026-11-30）**：目标板 SDL 后端为 **X11**；UI 线程跑 PLC 是**历史遗留设计**（技术债，提升演进 B 优先级）。板子 IP `192.168.31.189`（本轮未使用）。
- **ODR 修复验证（lab，2026-11-30）**：`Font.h` 82 个 `GUI_FONT` 改 `extern` + `InstallFont.c` 单定义；`wifi.h` 3 全局改 `extern` + `wifi.c` 单定义；注释掉 `-Wl,--allow-multiple-definition`。`aiflow build --host` = 4,371,176 B；`--target` = 4,053,064 B ELF aarch64；均 rc=0。lab commit `1b96f26`；公司源码未改。
- **板子部署回归（192.168.31.189，2026-11-30 17:17）**：`aiflow deploy` 原子上传新二进制（md5 `ad021e2c…`）→ `systemctl restart main_application`；service **active**，新 PID 109740（旧 1519 退出）；800×480 界面截图正常；WiFi `wlan0` 连 `东恒_5G`（-63 dBm）；无新 SEGV。回滚点 `/userdata/D8007/Firmware/D8007.bin.bak-20261130-171342`。旧进程不响应 SIGTERM，10s 后被 SIGKILL（既有行为）。截图：`data/workspaces/d8007_c8b7b466/artifacts/board-20261130-1717.png`。
- **证据**：7/7 handoff frontmatter 通过 `handoff.schema.yaml`；lab 源码 `git status --porcelain` 为空；`/opt/D8007` 无 16:00 后写入；链接实验后已恢复原二进制（4,371,176 B）；**未上板运行**。
- **预算**：architect 32/25 次工具调用（超角色预算，harness 未强制中断）；reviewer 14+1+1/15。
- **待确认**：10 个（公司触摸构建、Gutta 副本策略、root 权限、字体路径、公司构建一致性、面板分辨率、HMEM typedef、ARM sqlite、jansson 绝对路径、死代码保留策略）。
- **lab profile 同步**：`type: qt-qmake → c-qmake`；`brief` = `c-qmake` + `c_qmake_debug_crash`；doctor host/target ready。

_最后更新：2026-11-30｜第一轮真实项目接入 + host/target 构建 + 即时修复；F5（c-qmake）与 F6（onboarding next 路由）已修；F6 路由已用 lab 架构评审实跑验证。_