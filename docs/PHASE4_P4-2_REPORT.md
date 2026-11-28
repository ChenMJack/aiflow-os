# Phase 4 P4-2 报告：安全 YAML 资产编辑（后端）

> 层级：L2 报告｜状态：✅ 后端/测试完成；UI 未做｜日期：2026-11-28
> 上位：`docs/PHASE4_BACKLOG.md` P4-2、`docs/DECISIONS.md` ADR-075、`docs/STATUS.md` §1/§5/§7
> 边界：只写 vault；dry-run 默认；不改公司项目；不做通用 workflow DSL。

---

## 1. 结论

- 新增 `aiflow edit role|playbook|state <name> --from <yaml>`。
- 默认 dry-run + unified diff + schema 校验；`--yes` 才写。
- 写前备份到 `vault/.history/<kind>/<name>/<stamp>.yaml`；`edit history` / `edit rollback`。
- state 阶段变更默认必须满足状态机；`--force` 只用于有意 rollback。
- 新增 10 条契约测试；全量 **1605 passed + 1 skipped**。

## 2. 使用

```bash
# 预演（不写）
aiflow edit role reviewer --from /tmp/reviewer.yaml
aiflow edit playbook debug_crash --from /tmp/debug_crash.yaml
aiflow edit state <project> --from /tmp/state.yaml

# 确认后写
aiflow edit role reviewer --from /tmp/reviewer.yaml --yes

# 历史与回滚（默认 dry-run）
aiflow edit history role reviewer
aiflow edit rollback role reviewer
aiflow edit rollback state <project> --force --yes   # 有意回退阶段
```

## 3. 校验

- role/playbook/state：复用 `docs/schema/*.schema.yaml`。
- playbook：stage role 必须存在于 `vault/roles/`；stage id 唯一；name 匹配文件名。
- state：project.name 匹配；阶段变更必须 `can_transition`；schema 字段/枚举。
- 只写 `vault/roles|playbooks|projects`；源 YAML 可来自任意可读文件。

## 4. 版本与回滚

- 每次成功写前保存当前文件到 `vault/.history/<kind>/<name>/`。
- `history` 列出 version/path/size/mtime；`rollback` 默认最新，可 `--version`。
- rollback 也校验目标；state 阶段回退默认被状态机拒绝，需 `--force`。
- rollback 写前也会备份当前文件（可再回滚）。

## 5. 验证

`tests/contract/test_asset_edit.py`（10 条）：

- dry-run 不写；role 写入 + 备份 + history + rollback 还原。
- role schema/name 错误；playbook 未知 role；valid dry-run。
- state 合法转移 + rollback 需 force；非法转移拒绝；project.name 不匹配。
- 非法名称/缺资产；CLI dry-run/history。

全量：`pytest -q` → **1605 passed + 1 skipped**（2026-11-28）。

真实 vault dry-run：

- `edit role reviewer` / `edit playbook debug_crash` / `/tmp` realcrash state → `ok=True, errors=[]`。

## 6. 残余与后续

- **未做 Web/桌面 UI**；当前是 CLI + `--from` 文件流程。
- 不创建新资产（role/playbook/state 必须已存在）。
- 不做通用 YAML path 编辑/表单；避免 workflow DSL。
- 版本历史在 `vault/.history/`，随 vault 备份；不自动清理。

---

_最后更新：2026-11-28｜P4-2 后端/测试完成；公司项目未修改；UI 待评估。_