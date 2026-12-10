# Phase 4 P4-2 报告：安全 YAML 资产编辑（后端 + 本地 UI）

> 层级：L2 报告｜状态：✅ 后端 + 本地 UI/测试完成｜日期：2026-11-28
> 上位：`docs/PHASE4_BACKLOG.md` P4-2、`docs/DECISIONS.md` ADR-075/ADR-080、`docs/STATUS.md` §1/§5/§7
> 边界：只写 vault；dry-run 默认；UI 仅 loopback + token；不改公司项目。

---

## 1. 结论

- 后端：`aiflow edit role|playbook|state <name> --from <yaml>`，默认 dry-run + schema + `.history` + rollback。
- UI：`aiflow edit serve`（loopback + token）提供列表、编辑 textarea、preview/apply/rollback。
- state 阶段变更默认必须满足状态机；`--force` 只用于有意 rollback。
- 新增 17 条契约测试（后端 10 + UI 7）；全量 **1637 passed + 1 skipped**。

## 2. 使用

```bash
# CLI 预演（不写）
aiflow edit role reviewer --from /tmp/reviewer.yaml
aiflow edit playbook debug_crash --from /tmp/debug_crash.yaml
aiflow edit state <project> --from /tmp/state.yaml

# CLI 写入
aiflow edit role reviewer --from /tmp/reviewer.yaml --yes

# 历史与回滚（默认 dry-run）
aiflow edit history role reviewer
aiflow edit rollback role reviewer
aiflow edit rollback state <project> --force --yes

# 本地 UI（打印 token；Ctrl-C 停止）
aiflow edit serve --vault-root vault --port 8766
# http://127.0.0.1:8766/
```

UI（第一批）：

- 中文工作台首页：aiflow 三层流程（编排 → 执行 → 查看）、角色/剧本/项目统计、第一次使用步骤。
- 侧边导航：角色 / 剧本 / 项目。
- 角色列表卡片 + 角色表单：按职责/阶段/输入输出/工具禁止/提问预算/交接分组，每个字段带中文说明和示例。
- 流程：改字段 → 预览修改（dry-run+diff）→ 保存并生效 → 历史/回滚。
- 剧本可视化编排：**上方一条流程** + 角色卡片（序号/角色/职责摘要/类别色）；点卡片进入角色编辑；拖动排序、↑/↓、增删；下方滚动区编辑阶段细节与预算；预览/保存/回滚。
- 流程布局：自动（少横排/多蛇形）、左→右、右→左、蛇形换行；行宽自适应；缩放 50–160%、适应、Ctrl+滚轮；全屏流程（Esc 退出）；**所有布局都可拖拽**（蛇形按目标卡片位置重排），↑/↓ 仍可。
- 项目 state 表单：当前阶段/角色/模式/行业/任务；只列状态机允许的阶段；目标/技术栈/约束；预览/保存/历史；只读展示 company/code_root/profile。
- 项目总览：项目卡片显示阶段进度条、角色/模式/任务/更新时间/下一步；state 页顶部也有阶段进度条。
- 使用指南：`/guide` 中文教学页（流程位置、角色怎么改、剧本怎么排、state 怎么走、改完怎么生效、常见错误、安全回滚）。
- 项目暂用 YAML 高级编辑页。
- 所有 POST 必须带启动 token；GET 只读。

## 3. 校验

- role/playbook/state：复用 `docs/schema/*.schema.yaml`。
- playbook：stage role 必须存在；stage id 唯一；name 匹配文件名。
- state：project.name 匹配；阶段变更必须 `can_transition`。
- 只写 `vault/roles|playbooks|projects`；源 YAML 可来自任意可读文件。

## 4. 版本与回滚

- 每次成功写前保存当前文件到 `vault/.history/<kind>/<name>/`。
- `history` 列出 version/path/size/mtime；`rollback` 默认最新，可 `--version`。
- rollback 也校验目标；state 阶段回退默认被状态机拒绝，需 `--force`。
- rollback 写前也会备份当前文件（可再回滚）。

## 5. 安全（UI）

- 只绑 `127.0.0.1/localhost`；拒绝远程绑定。
- POST preview/apply/rollback 必须 token；preview 不写。
- 请求体上限 1MB；HTML 全转义；CSP `default-src 'none'`；无 JS。
- token 默认随机并打印到 stderr；`--token` 仅供测试/自动化。
- 与只读 dashboard 分离：`dashboard --serve` 仍无写接口。

## 6. 验证

`tests/contract/test_asset_edit.py`（10 条）：

- dry-run 不写；role 写入 + 备份 + history + rollback 还原。
- role schema/name 错误；playbook 未知 role；valid dry-run。
- state 合法转移 + rollback 需 force；非法转移拒绝；project.name 不匹配。
- 非法名称/缺资产；CLI dry-run/history。

`tests/contract/test_edit_server.py`（18 条）：

- 工作台/角色列表/角色表单页；中文说明与 token。
- 角色表单 preview 不写；apply 写入；校验失败不写。
- 剧本页流程/布局控件/角色链接；reorder preview 不写；apply 保存顺序；删除阶段；未知角色拒绝。
- 项目列表卡片/阶段进度；state 表单页；preview 不写；apply 写入；非法阶段转移拒绝。
- 使用指南页；首页链接。
- 旧 YAML edit 页；preview 无 token 403 且不写。
- apply 写 + history；rollback 恢复。
- 非法 YAML 不写；body 上限 413；非 loopback/CLI 拒绝。

全量：`pytest -q` → **1648 passed + 1 skipped**（2026-11-28）。

真实 vault 冒烟：`edit serve` 列出 12 角色；工作台/角色表单/预览/保存路径正常；reviewer role 未改时 sha 不变。

## 7. 残余与后续

- UI 仅 loopback + token，不是多用户认证；远程需 SSH 隧道。
- 剧本拖拽依赖浏览器 HTML5 drag；保留 ↑/↓ 与 YAML 高级模式作为回退。
- 不创建新资产（role/playbook/state 必须已存在）。
- 不做通用 YAML path 编辑/表单；避免 workflow DSL。
- 版本历史在 `vault/.history/`，随 vault 备份；不自动清理。

---

_最后更新：2026-11-28｜P4-2 后端 + UI/测试完成；公司项目未修改。_