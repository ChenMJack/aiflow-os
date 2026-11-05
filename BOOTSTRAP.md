# BOOTSTRAP：新对话接手必做清单

> 这是强制清单，不是参考。跳过任一项 → 后续工作不可信。
>
> **开发对话硬规则见 `CONVERSATION_RULES.md`。** 本文件只保留"接手必做"和"沙盒重建"，通用的对话规则、代码修改规范、输出格式都在 C_RULES 里，**冲突时以 C_RULES 为准**。

---

## 第 0 步：读六份文档（严格按序）

1. **`docs/VISION.md`** —— 终局场景、真实故障全景、证据节点族、三项技术路线落点（**先知道"搭成什么样算成"**）
2. **`ARCHITECTURE.md`** —— 目标、哲学、五层架构、阶段 9-12 路线（**最高权威**）
3. **`README.md`** —— 使用、契约、安全模型
4. **`docs/PROGRESS.md`** —— 现在到哪、缺什么
5. **`CONVERSATION_RULES.md`** —— 20 条硬规则 + 10 个教训 + 自查清单
6. **本文件 `BOOTSTRAP.md`**

**严禁跳过任何一份**：
- VISION 定义"搭成什么样算成"（终局场景 + 验收哲学，防止走弯路）
- ARCHITECTURE 定义"为什么"（最高权威，路线性内容只看它）
- README 定义"是什么/怎么用"（接口契约）
- PROGRESS 定义"到哪了/缺什么"（当前状态）
- C_RULES 定义"怎么做"（对话规范）
- BOOTSTRAP 定义"现在做什么"（接手清单）

**老 README v2.1 的 8 阶段路线已作废**，不要按它做事（C_RULES R3）。

---

## 第 1 步：跑 health_check（必须全 PASS）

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

（前两条 future 应加进 `scripts/health_check.sh`。）

---

## 第 2 步：复述并确认待办

向用户复述：

- **aiflow 是什么**（一句话）、当前到哪个阶段、最近 commit
- **`docs/VISION.md` 的终局判据**（一句话 + 四类证据缺口 + 三项技术落点）
- **`docs/PROGRESS.md` §2 遗留待办**（逐条列出）
- **`docs/PROGRESS.md` §3 已知缺口**（逐条列出）
- **`ARCHITECTURE.md` §8 阶段 9 的具体任务**（逐条列出）
- 问：从哪项开始？还是按阶段顺序？

**不要自作主张选任务**（C_RULES R10）。

---

## 第 3 步：开发前必知的 3 条核心工作方式

本对话（前序）积累的最关键三条，**其余全部见 `CONVERSATION_RULES.md`**：

1. **一轮最多 1-3 个文件**：用户手动 `nano` + 粘贴，一次 5 个文件必漏粘（C_RULES R5）。
2. **完整覆盖，不碎片 diff**：给"整个文件内容"，不说"把第 X 行改成 Y"（C_RULES R6）。
3. **每轮结束必须 commit + push**：对话随时可能被截断，commit 是唯一保险（C_RULES R8）。

**更多规范**（锚点断言、四反引号包裹长 md、测试数核对 pytest `collected` 行、不擅自推进、不掩盖不一致、行数不写死）→ 见 `CONVERSATION_RULES.md`。

---

## 第 4 步：沙盒重建（第一次演练前做）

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

## 严禁

- ❌ 不跑 health_check 就写代码
- ❌ 凭"我理解了 PROGRESS/VISION"跳过第 0 步
- ❌ 在 `~/aiflow` 上跑 `git reset --hard` / `git merge` 演练
- ❌ 一轮给 5+ 个文件让用户同时粘
- ❌ 跑完不 commit 就结束一轮
- ❌ 用 `python - <<PY` 内嵌 `write_text` 写多文件

**`CONVERSATION_RULES.md` §八"验收自查"是更全面的清单，每轮结束前对照自查。**

---

## 发现不一致怎么办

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
