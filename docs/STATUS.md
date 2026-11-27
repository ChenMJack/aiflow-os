# 当前状态（唯一状态源）

> 层级：L2 状态｜状态：✅ 当前有效｜最后更新：2026-11-27
> 本文只写**当前真实状态**；历史快照在 `docs/archive/`。其他文档不重复测试数/平台状态。

---

## 1. 当前断点

- **蓝图 v4 已定**：`docs/BLUEPRINT.md`。
- **文档地基重构（第一轮）已完成**：活跃文档已新建/改写；旧文档归档/合并；见 §4。
- **代码未改**：本轮只做文档；aiflow 现有代码保持可用。
- **下一步：Phase -1 可行性验证**（3-5 天），不是正式开发。

---

## 2. Phase -1 状态

| 项 | 状态 | 说明 |
|---|---|---|
| 环境确定 | 🚧 | VS Code 扩展优先；记录 CLI 差异 |
| 场地 | 🚧 | `test_camera_qt` 副本 + 临时小项目 + 可选真实小任务 |
| conductor skill 可行性 | ⬜ | 主 CC 能否加载并按流程执行 |
| 子 agent 独立上下文 | ⬜ | 只靠传入文件+prompt 工作 |
| 子 agent 工具访问 | ⬜ | CLI/MCP；不能则主 CC 代执行 |
| 提问中转 | ⬜ | 批量问、发回；不能则重开成本 |
| patch + 权威 diff | ⬜ | 主 CC 应用、生成 diff、复审读 |
| state/handoff 恢复 | ⬜ | 重启主会话后继续 |
| events/看板 | ⬜ | 阶段/角色/时间/产物 |
| 零写入 | ⬜ | 项目 `git status` 干净（除授权 patch） |

**Go/No-Go**：至少 6/8 通过；“零写入”“state 恢复”“patch+diff”必须通过。详见 `CONDUCTOR.md`。

---

## 3. 当前代码/测试基线

- Linux：`pytest -q` → **1232 passed + 1 skipped**（2026-11-25 基线；本轮未改代码）。
- Windows：**1211 passed + 18 skipped**（2026-11-25 HEAD 7505ecd；本轮未复跑）。
- MCP：**10 个执行工具**（brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow）。
- 适配器：build 6（cmake/iar/keil/ninja/platformio/qmake）；deploy 6（jlink/keil/openocd/platformio/ssh/stlink）。
- RAG：可选；datasheet 已用 HC32L110/SI24R1 真实 PDF 验证（106 页/164 块/1024 维）。
- `git status`：文档改动未提交；代码未改。

---

## 4. 活跃文档 / 归档

### 活跃（下一对话按顺序读）

0. `CLAUDE.md` / `README.md`（入口）
1. `docs/BLUEPRINT.md`（L0）
2. `docs/STATUS.md`（本文）
3. `ARCHITECTURE.md`（L1）
4. `docs/CONDUCTOR.md`
5. `docs/ROLES.md`
6. `docs/PLAYBOOKS.md`
7. `docs/VAULT.md`
8. `CONVERSATION_RULES.md`
9. `PROFILES.md` / `EVIDENCE_AND_RAG.md` / `TESTING.md`（按任务）
10. `docs/PLAYBOOK_NEW_COMPANY.md`（实际使用）
11. `docs/DECISIONS.md`（改架构时）
12. `docs/FUTURE_BACKLOG.md` / `docs/extending.md` / `docs/PORTABLE_DISTRIBUTION.md` / `docs/WINDOWS_ACCEPTANCE.md` / `docs/environment.md`（按任务）

### 已归档（历史，不读全文）

- `docs/archive/PERSONAL_VISION_AND_GAP_v4.md`（v4 详细蓝图，已拆解）
- `docs/archive/DECISIONS_PRE_V4.md`（旧 ADR）
- `docs/archive/ROUTE.md`（W0-W6）
- `docs/archive/PROGRESS.md` / `docs/archive/RESUME_PRE_V4.md`（旧状态）
- `docs/archive/PRODUCT_MODEL.md`（旧产品模型）
- `docs/archive/WORKFLOWS.md`（旧工作流）
- `docs/archive/DEEPSEEK_API_NOTES.md`（LLM 历史）
- 其他 `docs/archive/*` 保持原样。

---

## 5. 已知缺口 / 遗留

| 项 | 状态 | 处理 |
|---|---|---|
| `cc_skills/` 旧角色（architect/developer/qa） | 遗留 | Phase 1 迁到 `vault/roles/` |
| YAML workflow engine | 保留为确定性证据链库 | 不再用于角色编排；停止扩展 |
| `gate.create_gate/submit_gate` 存根 | 死代码 | Phase 1 清理 |
| `core/skill.py` prompt 加载器 | 死代码 | Phase 1 清理 |
| 旧 autonomous 节点（build_x86/build_cross/deploy/review_diff/verify） | 不在新主路径 | 归档；底层 build/deploy 保留 |
| RAG 1.8G 默认包 | 过重 | 改为可选独立包 |
| 文档重复状态 | 已收敛到本文 | 其他文档引用本文 |

---

## 6. 环境（简表）

- Linux：Ubuntu 22.04；`/opt/App` 真实项目；RK3568 `192.168.31.172`。
- Windows：`192.168.31.56`；IAR 7.3/9.2、Keil UV4、JLink V9.80；项目 `E:\Temp_MJ\D500\main\V218`、`E:\aiflow\test\wirelessLed`。
- 真实 profile/项目记忆：工具侧 `data/workspaces/`（后续迁 `vault/projects/`）。
- 磁盘：约 34G 可用（2026-11-24 清理后）。

---

## 7. 下一轮操作

1. 读 `BLUEPRINT.md` + 本文 + `ARCHITECTURE.md`。
2. 确认 Phase -1 环境/场地。
3. 按 `CONDUCTOR.md` 的 Phase -1 清单执行；记录到本文 §2 + `FEASIBILITY.md`。
4. Go/No-Go 通过后，进入 Phase 0 纸面协议；不通过则调整架构。
5. 不先改 aiflow 核心；不先做 UI 编辑器/测试自动化/RAG 打包。

---

_最后更新：2026-11-27｜v4 文档地基重构；Phase -1 待启动。_