# IDEAS：想法缓冲区（v4）

> 层级：L2 状态｜状态：🚧 待评估｜最后更新：2026-11-27
> 规则：看到不相关 bug/异味/改进点，只记录 + 报告，不擅自开工（`CONVERSATION_RULES.md` R-Meta-7）。
> 到触发条件时先读 `docs/FUTURE_BACKLOG.md`，再结合真实项目证据问用户。

---

## 待评估

### 1. Phase -1 观察

- 子 agent 能否保持存活并接收答案？若不能，重开成本多大？
- 子 agent 能否直接调 aiflow MCP？不能则 CLI/主 CC 代执行。
- 主 CC 的 token/时间是否可接受？
- state/handoff 恢复是否真的够用？
- 事件/看板是否值得第一版做？

### 2. 角色评估集

- 每个角色 5 个场景；评分维度见 `docs/ROLES.md` §9。
- 需要真实项目片段作为 fixture（脱敏）。

### 3. 记忆检索

- 锚点（tags/symbols/files/requirements）是否足够？
- 关键词 vs 向量：先关键词+结构；RAG 可选。
- 摘要/详情双层是否好用？

### 4. Git 模板

- `git_profile.yaml` 字段：平台/分支/commit/保护分支/push/PR/merge。
- 冲突策略：ours/theirs/manual；不自动合并。
- 有 `gh`/`glab` 才做 PR/MR。

### 5. 测试角色（Phase 3）

- 先做 test-plan + test-script 骨架 + test-run 模板。
- 模式：UI（远程桌面/pyautogui）、数据模拟、通信（CAN/TCP/RS485/USART）。
- 脚本放 vault；执行需确认。

### 6. UI

- 第一版本地只读看板（events/state）。
- 后期编辑器：剧本图/角色库/版本/dry-run。

### 7. 遗留清理

- 旧 autonomous 节点归档；gate 存根/skill prompt loader 删除。
- RAG 1.8G 默认包改可选。
- `cc_skills/` 旧角色迁移到 `vault/roles/`；conductor skill 加入 manifest。
- Phase 1：把 `data/workspaces/*/knowledge|cases|references` move 到 `vault/projects/`。

### 8. 文档 lint

- 禁止旧 W/P/C 术语回流活跃文档。
- 测试数/平台状态只写 `docs/STATUS.md`。
- 活跃文档链接不得指向 `docs/archive/` 作为主线。
- v4 文档必须标 Current/Target；未实现命令不得写成当前可用。
- 根文档链接必须带 `docs/` 前缀（`docs/PROFILES.md` 等）。
- 状态词统一：`draft/ready/ready_for_review/approved/changes_requested/blocked`。

---

_最后更新：2026-11-27｜v4；旧 IDEAS #1-#4 已处理/归档。_
### 9. 真实项目 lab 发现（D8007，2026-11-30）

- **qmake `CONFIG -= qt` 的类型/工作流**：当前 `qt-qmake` 会推 `qt_debug_crash`；C/SDL 项目可能应走通用 qmake/gdb 路由。待评估子类型或 brief 提示。
- **onboarding → 改造路由**：`existing_code_onboarding` 到 memory 结束，缺少“接管后转 requirement/architect/feature_development”的明确桥接；由 conductor 决定。
- **中文语义检索**：retrieve 已支持中文/数字 token，但仍是词法；中文“布局”无法命中英文注释的 `LCD_SIZE`。先靠 brief docs + 定向读；RAG 可选，不默认。
- **项目事实**：默认 800×480（`_D8015_` 未定义）；737 只有注释，需用户提供源码/截图；适配主要是逐窗坐标/控件，不是分辨率。

_最后更新：2026-11-30｜增补真实项目 lab 发现。_
