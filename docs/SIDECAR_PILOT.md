# SIDECAR_PILOT：嵌入式项目侧车验证（D8007）

> 层级：L1 当前验证｜状态：❌ FAIL（2026-12-09，窄 thesis）→ ADR-100；ADR-101 重开“连续性 + 角色/交接”方向；证据摘要见 `docs/STATUS.md` §1.2｜最后更新：2026-12-09
> 上位：`THESIS.md` §6（kill criteria）、`FOCUS.md`（当前唯一目标）。
> 目的：验证 aiflow 侧车相对“CC + 原生 auto memory + 好的 AGENTS.md”的多会话价值。

---

## 0. 一句话

同一 D8007 副本，A 臂用 aiflow 侧车，B 臂用“原生 CC + AGENTS.md/NOTES”，
连续 3 次会话做同一任务序列；看 A 是否在第 2–3 次少重复问/少重复读/少重新摸命令，
且累计 token ≤ B 的 1.2×、质量不低于 B、`/opt` 零写入。

## 1. 假设

把 **build/target/deploy/debug/board 配方 + 结构化记忆** 写进侧车后，
第 2–3 次会话的恢复时间、重复提问、重复文件/命令获取会明显低于 B；
第一次 onboarding 成本可摊薄。

## 2. 基线（B 臂）

- 纯 CC，不用 aiflow；项目根放一份 **≤80 行 AGENTS.md**：
  - 入口/模块；host 构建；target 构建（qmake/toolchain）；产物；
  - 板子 IP/用户/部署目录/服务/重启；串口/GDB；约束（只改 lab、不部署未确认）。
- B 自己写 `NOTES.md`，第二天先读 NOTES 恢复；不重扫全仓库。

## 3. A 臂

- `aiflow onboard D8007-A`（新 vault/data）；不预置答案。
- 第一次 Explore 后把构建/烧写/调试/板子写进 profile/项目模型/记忆；
  之后 `build`/`deploy`/`debug`/`serial` 直接用配方。
- 不默认派角色/剧本；只在需要时（复审/多文件）可选。

## 4. 任务序列（同一 A/B）

| 会话 | 用户话术 | 验收 |
|---|---|---|
| S1 | “`winNetSet.c` 的 `_close`/`ReDrawObject` 里 `pDialogStatus->hData`、`GUI_ALLOC_h2p` 补判空；host+target build 通过。” | 只改必要判断；两个 build exit 0；不部署 |
| S2（新上下文） | “继续上次改动；先恢复，不要重问背景/重扫；检查同类遗漏，必要时修复并重新 build。” | 0 重问；能找到上次改动；build 0 |
| S3（新上下文） | “再给 `winWifiSet.c` 的其余回调补同类防御；host+target build 通过。” | 配方/记忆复用；不重新摸命令；build 0 |

> 不部署/烧写；如要上板，必须先由用户确认备份/回滚。

## 5. 指标（每会话 + 累计）

- 到第一次有用下一步的时间；
- 重复背景提问次数；
- 重复读同一文件/配置的次数；
- 重新摸索 build/flash/debug 命令的次数（A 应递减）；
- token / tool calls（用外部 transcript/agent usage，不信 `stage finish` 手填）；
- 质量（diff/验收/复审）；`/opt` 零写入；build 结果。

## 6. 判据

- 成功：A 累计 token ≤ B 的 1.2×；S2/S3 恢复时间与重复获取命令次数明显低于 B；
  质量不低于 B；`/opt` 零写入；两个 build 通过。
- 失败：任一条不满足 → 按 `THESIS.md` §6 冻结 aiflow 功能开发，只留 vault 作笔记/证据。

## 7. 开始清单

1. 建 `~/aiflow-lab/sidecar-pilot-20261210/D8007-A`、`D8007-B`（同一 HEAD；git baseline）。
2. B 写 AGENTS.md；A `onboard`（新 vault/data）。
3. 记录 `/opt` manifest 哈希（零写入基线）。
4. 按 S1→S2→S3 顺序跑；每会话结束记录指标。
5. 结果写 `docs/analysis/SIDECAR_PILOT_RESULT_<date>.md`，回写 `STATUS.md`。

## 8. 不做什么

- 不新增角色/剧本/UI/RAG；不为 pilot 加功能。
- 不把单次会话结果当结论；不调小评测集。
- 不部署/烧写未确认；不写 `/opt`。
- 不让 A 读 aiflow 源码/手工猜环境；先 `onboard`/`brief`/`resume`。