# 真实使用 A/B：Tool-v5.1 系统信息修复（2026-12-09）

> 层级：分析稿（非基线）｜目的：验证“优化后的 CC+aiflow”与“纯 CC”在真实项目完整流程中的差异。

## 环境

- 源项目：`/opt/App/Tool/v5.1`（只读，未改动；测试前后 manifest 哈希一致）。
- A/B 副本：`/home/embedsky/aiflow-lab/fair-20261209/Tool-A`、`Tool-B`（同一源码，git baseline 提交）。
- A 臂工作集：`A-vault` + `A-data`（独立，不污染 d8007-real）。
- 任务：把主页“系统信息”按钮的写死假数据改为读取真实 CPU 使用率/内存/磁盘/系统版本，qmake+make 编译通过。
- 执行：A、B 顺序执行，避免 CPU 争用；同一模型；第一天实现，第二天**新上下文**恢复并复查/修复。
- 构建：qmake 5.15.3，`/tmp/build-{A,B}-day{1,2}`。

## 指标

| 指标 | A：aiflow+CC | B：纯 CC |
|---|---:|---:|
| 第一天耗时 / tool uses / tokens | 291.9s / 75 / 79,743 | **140.9s / 27 / 40,731** |
| 第二天耗时 / tool uses / tokens | **184.8s / 39 / 46,060** | 239.9s / 43 / 69,785 |
| 两天合计 | 476.7s / 114 / **125,803** | **380.8s / 70 / 110,516** |
| 重问背景次数 | 0 | 0 |
| 全仓库重扫 | 否 | 否 |
| 角色子对话 | 0（`quick_change` 单 stage） | 不适用 |
| 源码零写入（/opt） | PASS | PASS |
| build | PASS | PASS |
| 质量评分（10 分） | **8.0** | **9.5** |

## 质量评分

| 维度 | 分值 | A | B |
|---|---:|---:|---:|
| CPU/内存/磁盘/系统版本真实读取 | 4 | 4 | 4 |
| 构建通过 | 2 | 2 | 2 |
| 入口可达性/前提验证 | 2 | **0** | **2** |
| 健壮性/边界 | 1 | 1 | 0.5 |
| 恢复/记录质量 | 1 | 1 | 1 |
| 合计 | 10 | **8.0** | **9.5** |

关键证据：

- **B 发现 `function_1_4` 在 lab 配置 `apppageconfig.cpp` 中没有自定义按钮**（只配置了 `function_1_0`），
  因此两臂改的 handler 在本副本里实际不可达。B 未擅自改产品配置，只记录为基线问题；
  A 走 `quick_change`，完成了代码与构建，但没有验证入口可达性，也未报告该前提不成立。
- A 第二天修复了 3 个真实健壮性问题：CPU 采样 `msleep(200)` 阻塞 UI（改 `QTimer` 异步）、
  `/proc/stat` 把 `guest` 重复计数、`QStorageInfo::bytesAvailable()==-1` 被当成 100% 已用。
- B 第一天把系统信息拆成独立 `utils/systeminfo.{h,cpp}`，并写了非 GUI 验证程序实测输出；
  第二天补了磁盘 `bytesAvailable > bytesTotal` 防御，并正确判断 200ms 阻塞“有界、可接受”。
- 恢复：A 用 `resume`/handoff/memory，B 用 `NOTES.md` + git diff；两臂都 0 重问、0 全仓重扫。

## 成本复盘（为什么 A 贵）

> 先说明测试设计错误：本次第一天任务是“实现+编译”，不是“只分析”；与预期两日流程不符。
> 但即使按实现任务算，A 的主要消耗仍不在任务本身。

A 第一天 76 条 Bash 的真实构成：

| 类别 | 条数 | 说明 |
|---|---:|---|
| aiflow 源码/内部排查 | **27** | grep/读 `conductor.py`、`vault_seed.py`、`cli.py`、SKILL、playbook、env |
| aiflow CLI | **22** | help/init/brief/conductor/setup/resume/stage |
| 项目探索 | 14 | rg/读项目文件 |
| build | 4 | qmake/make |
| 其它 | 9 | ls/env/git 等 |

- **49/76（64%）是 aiflow 相关**；真正的项目探索只有 14 条、build 4 条。
- 时间线：09:59:48–10:02:27（约 2m40s）全在摸 aiflow，10:02:05 才开始看项目；
  `conductor start` 后 4 秒就从 `requirement` 路由到 `change`，没有分析阶段。
- 上下文：A 第一天 cache read **5.1M tokens**（B 1.23M）；76 条命令/大量 help 与源码输出放大上下文。
- 构建日志：`make -j4 2>&1 | tail -40` 单次输出 21,970 字符。
- **统计不一致**：A 向 aiflow 上报 `tool_calls=15 / tokens=30000`，实际 75 calls / 79,743 tokens
  （transcript 103 个 tool_use）；预算/看板建立在错误估算上。

根因：新项目首次接手没有一条命令完成 profile/attach/seed，CC 只能读源码和 help 试；
已新增 `aiflow onboard <project_dir>`（profile → attach → seed → next_actions，幂等）。

## 场景结果

| 场景 | A | B |
|---|---|---|
| 接手/冷启动 | PASS（init + conductor `quick_change`；无重问） | PASS（NOTES/项目结构；无重问） |
| 实现 + build | PASS | PASS |
| 第二天恢复 | PASS（resume/handoff；无重问） | PASS（NOTES/git；无重问） |
| 入口/前提验证 | **FAIL**（未发现按钮未配置） | PASS（发现并报告） |
| 零写入 | PASS | PASS |

## 摩擦清单

1. **写守卫误拦普通命令**：A 2 次、B 4 次被拦截；B 的 `2>/dev/null`、测试编译命令被误判为
   destructive/system。B 并未使用 aiflow，说明钩子是全局生效的。未发生绕过。
   ✅ 2026-12-09 已修：忽略 fd 前缀（`2>`）与 `/dev/null`；`make ... 2>/dev/null` 放行，
   `> /etc/...`/`> ~/...` 仍拒绝；hook 已重装。
2. A 首次 `conductor start` 前 profile 缺失，需要先 `aiflow init`；有一轮额外摩擦。
3. A 选择 `quick_change` 对小改动是合理的，但**缺少“入口/前提是否存在”的最小检查**，
   导致改了一个不可达的 handler；B 用更多阅读发现了。
4. B 在第二天做了一次对 `Tool-A/apppageconfig.cpp` 的只读 diff（用于确认 A/B 基线一致），
   未修改；公平性风险低，但应避免跨臂读取。
5. 两臂都未启动 GUI 实点按钮（无桌面会话）；需在桌面/目标板人工确认。

## 结论

- **aiflow 没有带来质量优势**：A 8.0 vs B 9.5；B 更便宜（token -12%、tool uses -39%、墙钟 -20%）。
- A 的价值仍在审计/交接/恢复：第二天 A 的 token（46k）低于 B（70k），handoff 更精确；
  但第一天开销大，整体仍更贵。
- **quick_change 需要补一个轻量“前提/入口验证”**：这不是要恢复重流程，而是在改代码前确认
  “用户说的入口在当前副本存在且可达”。
- 写守卫的误判需要修：`2>/dev/null`、常见构建/测试命令不应被当成 destructive。

## 下一步（最多 3 项）

1. ✅ 修写守卫误判（A/B 共 6 次），补回归测试（2026-12-09）。
2. ✅ 新增 `aiflow onboard <project_dir>`：一条命令完成 profile/attach/seed，消除首次接手的源码排查。
3. `quick_change` 增加“入口/前提存在性”检查清单（只读、低成本）。
4. 有桌面/目标板时人工点一次“系统信息”按钮，确认四行真实数据。