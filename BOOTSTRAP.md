> 📋 层级：入口｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-07

# BOOTSTRAP：新对话接手必做清单

> 本文件是**唯一接手入口**。“必读什么、按什么顺序、当前到哪”一律以本文为准。
> 开发对话硬规则见 `CONVERSATION_RULES.md`；规则冲突时以 C_RULES 为准，但**接手顺序以本文为准**。

---

## 0. 全文档地图

| 文档 | 层级 | 职责 | 状态 | 必读 |
|---|---|---|---|---|
| `BOOTSTRAP.md` | 入口 | 接手清单、文档地图、文档维护规范 | ✅ 当前有效 | 是 |
| `docs/VISION.md` | L0 终局 | 终局场景、Agent 理念、真实故障四分类 | ✅ 当前有效 | 是 |
| `ARCHITECTURE.md` | L1 架构 | 五层架构、深链设计、阶段 11.5-14 路线 | ✅ 当前有效 | 是 |
| `README.md` | L2 契约 | 使用、接口、安全模型 | ✅ 当前有效 | 是 |
| `docs/PROGRESS.md` | L3 状态 | 现在到哪、缺什么、当前战役（唯一事实源） | ✅ 当前有效 | 是 |
| `CONVERSATION_RULES.md` | L4 规则 | 硬规则 + 元规则 + 教训 + 自查 | ✅ 当前有效 | 是 |
| `CLAUDE.md` | L4 规则 | **强约束 CC 行为的系统提示词模板** | ✅ 当前有效 | 按需 |
| `docs/adding-a-tool.md` | L5 手册 | 加工具 | ✅ 当前有效 | 按需 |
| `docs/adding-an-adapter.md` | L5 手册 | 加 adapter | ✅ 当前有效 | 按需 |
| `docs/adding-a-workflow.md` | L5 手册 | 加工作流（YAML + `@register_node`） | ✅ 当前有效 | 按需 |
| `docs/multi-system.md` | 参考 | 多系统/多项目边界（“一个项目=一个系统”） | ✅ 当前有效 | 按需 |
| `docs/env-and-testing.md` | L5 手册 | Windows/Linux 环境差异、排障原则、CC 避坑 | ✅ 当前有效 | 按需 |
| `docs/DEEPSEEK_API_NOTES.md` | 参考 | DS API 快照（视觉、缓存等） | ✅ 当前有效 | 按需 |

- 状态：✅ 当前有效｜⚠️ 部分过时（看顶部注记）｜⛔ 已作废（不要照做）
- 易变数字（测试数、工具数、规则条数）**只在 `docs/PROGRESS.md` §0 写一次**，别处一律“见 §0”。

---

## 1. 第 0 步：读六份必读文档（严格按序）

1. **`docs/VISION.md`** —— 终局场景、Agent 理念、真实故障（**先知道“搭成什么样算成”**）
2. **`ARCHITECTURE.md`** —— 五层架构、阶段 11.5-14 路线（**最高权威**）
3. **`README.md`** —— 使用、契约、安全模型
4. **`docs/PROGRESS.md`** —— 现在到哪、缺什么
5. **`CONVERSATION_RULES.md`** —— 硬规则 + 元规则 + 教训 + 自查清单
6. **本文件 `BOOTSTRAP.md`**

**严禁跳过任何一份**。

---

## 2. 第 1 步：跑 health_check（必须全 PASS）

```bash
cd ~/aiflow && source .venv/bin/activate && ./scripts/health_check.sh
```

末尾必须是 `✅ 全部通过`。有 FAIL 就停下来问用户，不要自己修。

---

## 3. 第 2 步：复述并确认待办

> ⚠️ **当前状态**：阶段 15（动态调试器与多模态接入）**代码部分已完成**（2026-11-11，`ff21669`，714 passed）。证据矩阵 `core/evidence.py`、`analyze_crash` 接入、`debug_jlink`/`debug_gdb` 增强、`vision` 多模态均已落地。**尚未真机验证**——714 个测试全部是 mock 的。

向用户复述（精简版）：
- **aiflow 是什么**（垂直 Agent）、当前阶段（15 代码完成，待真机验证）、最近 commit（`ff21669`）。
- **`VISION.md` 终局判据**（四类故障、以最少 token 解决最硬的排错）。
- **阶段 15 已完成什么**：按症状自动选证据源（jlink/gdb/core_dump/journalctl/serial_tail/vision）、结构化 `evidence_package`、JLink 支持 profile 自定义脚本与 PC/LR/SP 解析、gdb 兼容 PID、视觉支持 `image_kind` 分类与置信约束。
- **下一步建议**：真机验证（Windows 侧 `git pull` → 用 CC 发起一次真实排错 → 检查 `analysis.json` 里的 `evidence_package`）。验证后大概率需修 1-2 处，再宣布阶段完成。

问用户：从真机验证开始，还是先补 `runtime_gap` gate（PROGRESS §2.5.5 遗留），还是进阶段 14（IAR/OpenOCD adapter）？

**不要自作主张选任务**（C_RULES R10）。

---

## 4. 第 3 步：开发前必知的 3 条核心工作方式

1. **一轮最多 1-3 个文件**：用户手动粘贴，一次 5 个文件必漏粘（C_RULES R5）。
2. **完整覆盖，不碎片 diff**：给“整个文件内容”，不说“把第 X 行改成 Y”（C_RULES R6）。
3. **每轮结束必须 commit + push**：对话随时可能被截断，commit 是唯一保险（C_RULES R8）。

---

## 5. 严禁事项

- ❌ 不跑 health_check 就写代码
- ❌ 凭“我理解了”跳过第 0 步
- ❌ 在 `~/aiflow` 上跑 `git reset --hard` / `git merge` 演练
- ❌ 一轮给 5+ 个文件让用户同时粘
- ❌ 跑完不 commit 就结束一轮
- ❌ 用 `python - <<PY` 内嵌 `write_text` 写多文件

---

## 6. 文档维护规范（所有 md 必须遵守）

1. **元信息头**：每份 md 顶部第一行必须是 `> 📋 层级：X｜状态：Y｜必读：Z｜最后更新：YYYY-MM-DD`
2. **状态取值**：`✅ 当前有效` / `⚠️ 部分过时` / `⛔ 已作废`
3. **单一事实源**：易变数字只在 `docs/PROGRESS.md` §0 写一次。
4. **新增文档必须登记到本文 §0 全文档地图**。
5. **废弃文档不删内容**，但顶部必须标 `⛔` 并指向替代文档。
6. **接手顺序只在本文写一份**。
