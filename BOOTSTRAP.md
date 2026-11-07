> 📋 层级：入口｜状态：✅ 当前有效｜必读：是｜最后更新：2026-11-06

# BOOTSTRAP：新对话接手必做清单

> 本文件是**唯一接手入口**。"必读什么、按什么顺序、当前到哪"一律以本文为准。
> `CONVERSATION_RULES.md` R1、`docs/PROGRESS.md` §4 若写了不同的接手顺序，**以本文为准**。
> 开发对话硬规则见 `CONVERSATION_RULES.md`；规则冲突时以 C_RULES 为准，但**接手顺序以本文为准**。

---

## 0. 全文档地图

| 文档 | 层级 | 职责 | 状态 | 必读 |
|---|---|---|---|---|
| `BOOTSTRAP.md` | 入口 | 接手清单、文档地图、文档维护规范 | ✅ 当前有效 | 是 |
| `docs/VISION.md` | L0 终局 | 终局场景、验收哲学、真实故障四分类 | ✅ 当前有效 | 是 |
| `ARCHITECTURE.md` | L1 架构 | 目标、哲学、五层架构、阶段 9-12（最高权威） | ✅ 当前有效 | 是 |
| `README.md` | L2 契约 | 使用、接口、安全模型 | ✅ 当前有效 | 是 |
| `docs/PROGRESS.md` | L3 状态 | 现在到哪、缺什么、已知缺口（唯一事实源） | ✅ 当前有效 | 是 |
| `CONVERSATION_RULES.md` | L4 规则 | 硬规则 + 元规则 + 教训 + 自查 | ✅ 当前有效 | 是 |
| `docs/adding-a-tool.md` | L5 手册 | 加工具 | ✅ 当前有效 | 按需 |
| `docs/adding-an-adapter.md` | L5 手册 | 加 adapter | ✅ 当前有效 | 按需 |
| `docs/adding-a-workflow.md` | L5 手册 | 加工作流（YAML + `@register_node`） | ✅ 当前有效 | 按需 |
| `docs/multi-system.md` | 参考 | 多系统/多项目边界（"一个项目=一个系统"） | ✅ 当前有效 | 阶段 11 前 |
| `docs/env-and-testing.md` | L5 手册 | Windows/Linux 环境差异、排障原则、CC 避坑 | ✅ 当前有效 | 按需 |
| `docs/DEEPSEEK_API_NOTES.md` | 参考 | DS API 快照（视觉能力等） | ✅ 当前有效 | 物理证据前 |

- 状态：✅ 当前有效｜⚠️ 部分过时（看顶部注记）｜⛔ 已作废（不要照做）
- 必读"是"的六份：新对话必须逐份读完，不跳。
- 必读"按需"的：做对应改动前读。
- 易变数字（测试数、工具数、规则条数）**只在 `docs/PROGRESS.md` §0 写一次**，别处一律"见 §0"。

---

## 1. 第 0 步：读六份必读文档（严格按序）

1. **`docs/VISION.md`** —— 终局场景、真实故障全景、证据节点族、三项技术路线落点（**先知道"搭成什么样算成"**）
2. **`ARCHITECTURE.md`** —— 目标、哲学、五层架构、阶段 9-12 路线（**最高权威**）
3. **`README.md`** —— 使用、契约、安全模型
4. **`docs/PROGRESS.md`** —— 现在到哪、缺什么
5. **`CONVERSATION_RULES.md`** —— 硬规则 + 元规则 + 教训 + 自查清单
6. **本文件 `BOOTSTRAP.md`**

**严禁跳过任何一份**：
- VISION 定义"搭成什么样算成"（终局场景 + 验收哲学，防止走弯路）
- ARCHITECTURE 定义"为什么"（最高权威，路线性内容只看它）
- README 定义"是什么/怎么用"（接口契约）
- PROGRESS 定义"到哪了/缺什么"（当前状态，唯一事实源）
- C_RULES 定义"怎么做"（对话规范）
- BOOTSTRAP 定义"现在做什么"（接手清单）

**老 README v2.1 的 8 阶段路线已作废**，不要按它做事（C_RULES R3）。

---

## 2. 第 1 步：跑 health_check（必须全 PASS）

```bash
cd ~/aiflow && source .venv/bin/activate && ./scripts/health_check.sh
```

末尾必须是 `✅ 全部通过`。有 FAIL 就停下来问用户，不要自己修。

**health_check 已覆盖的验证**（不需要单独跑）：
- PROGRESS 表格里"验证：xxx"的命令
- 全部单元测试
- 关键源码符号存在性
- 文档存在性

**人工补检**（health_check 暂未覆盖）：
- `docs/VISION.md` 存在，且有"真实故障全景"和"三项技术路线落点"
- `ARCHITECTURE.md` 存在，且 §8 有"阶段 9-12"
- `CONVERSATION_RULES.md` 存在
- `README.md` 顶部标注 `v3.0`

---

## 3. 第 2 步：复述并确认待办

> ⚠️ **当前最高优先级任务**：`docs/PROGRESS.md` §3.3 记录的「Windows 环境适配重大缺口」。
> 目前的 aiflow 在 Linux 上运转完美，但在真实的 Windows 开发机（带企业级安全软件）上，安装、联网、源码读取全部瘫痪。请务必先分析该缺口，与用户讨论**根本性**的 Windows 适配方案，杜绝使用临时 Hack。



向用户复述：

- **aiflow 是什么**（一句话）、当前到哪个阶段、最近 commit
- **`docs/VISION.md` 的终局判据**（一句话 + 四类证据缺口 + 三项技术落点）
- **`docs/PROGRESS.md` §2 遗留待办**（逐条列出）
- **`docs/PROGRESS.md` §3 已知缺口**（逐条列出）
- **当前阶段与下一阶段的具体任务**（以 `docs/PROGRESS.md` §0 为准，`ARCHITECTURE.md` §8 为路线）
- 问：从哪项开始？还是按阶段顺序？

**不要自作主张选任务**（C_RULES R10）。

---

## 4. 第 3 步：开发前必知的 3 条核心工作方式

1. **一轮最多 1-3 个文件**：用户手动 `nano` + 粘贴，一次 5 个文件必漏粘（C_RULES R5）。
2. **完整覆盖，不碎片 diff**：给"整个文件内容"，不说"把第 X 行改成 Y"（C_RULES R6）。
3. **每轮结束必须 commit + push**：对话随时可能被截断，commit 是唯一保险（C_RULES R8）。

**更多规范**（锚点断言、四反引号包裹长 md、测试数核对 pytest `collected` 行、不擅自推进、不掩盖不一致、行数不写死）→ 见 `CONVERSATION_RULES.md`。


---

## 5. 第 4 步：沙盒重建（第一次演练前做）

```bash
rm -rf ~/tmp/merge-demo && mkdir -p ~/tmp/merge-demo/.aiflow
cd ~/tmp/merge-demo
git init -q -b master && git config user.email t@e && git config user.name T
cat > .aiflow/profile.yaml <<'EOF'
version: 1
project: {name: merge-demo, root: ..}
workspace: {write_paths: [.], readonly_paths: []}
EOF
echo ".aiflow/artifacts/" > .gitignore
echo "line1" > README.md
git add -A && git commit -qm init
```

---

## 6. 严禁

- ❌ 不跑 health_check 就写代码
- ❌ 凭"我理解了 PROGRESS/VISION"跳过第 0 步
- ❌ 在 `~/aiflow` 上跑 `git reset --hard` / `git merge` 演练
- ❌ 一轮给 5+ 个文件让用户同时粘
- ❌ 跑完不 commit 就结束一轮
- ❌ 用 `python - <<PY` 内嵌 `write_text` 写多文件

**`CONVERSATION_RULES.md` §八"验收自查"是更全面的清单，每轮结束前对照自查。**

---

## 7. 发现不一致怎么办

### 代码与文档冲突
- **代码是真相**（C_RULES R19）：文档说的功能可能没实现，代码行为才是"现在"。
- 发现不一致**立刻指出**，不假装（C_RULES R20）。
- 记录的偏差进 `docs/PROGRESS.md` §3.3 "文档 vs 实现落差"。

### health_check PASS 但代码有问题
修完更新 `docs/PROGRESS.md`，把对应 ✅ 改成 🟡，注明"health_check 覆盖不到，手动发现"。

### 用户没贴回预期输出
**追问**（C_RULES R20）：
- 说"好的"但没 commit hash → 追问 `git log -1` 输出
- `git status` 显示非本轮产生的 modified 文件 → 追问 `git diff` 看是什么
- 命令执行了但没贴回结果 → 追问

---

## 8. 文档维护规范（所有 md 必须遵守）

1. **元信息头**：每份 md 顶部第一行必须是 `> 📋 层级：X｜状态：Y｜必读：Z｜最后更新：YYYY-MM-DD`
2. **状态取值**：`✅ 当前有效` / `⚠️ 部分过时（注明见 X）` / `⛔ 已作废（注明见 Y）`
3. **单一事实源**：测试数、工具数、规则条数等易变数字，只在 `docs/PROGRESS.md` §0 写一次；其他文档引用时写"见 PROGRESS §0"，不重复数字。
4. **新增文档必须登记到本文 §0 全文档地图**，否则视为未完成。
5. **废弃文档不删内容**（git 有历史），但顶部必须标 `⛔` 并指向替代文档。
6. **接手顺序只在本文写一份**；其他文档提到接手顺序时，写"见 BOOTSTRAP.md"，不再重复列表。

---

**文档结束。本文是 aiflow 的唯一接手入口。终局 → `docs/VISION.md`；架构 → `ARCHITECTURE.md`；契约 → `README.md`；状态 → `docs/PROGRESS.md`；规则 → `CONVERSATION_RULES.md`。**
