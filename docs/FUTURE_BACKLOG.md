# 未来待评估 Backlog

> 层级：L2 状态｜状态：🚧 待评估｜最后更新：2026-11-25
> 用途：记录**伪需求、未定义项、未来可能要讨论的方向**；不立即实现，不阻塞当前 Stage C（C1-C4/C6 已完成，C5 按需）。
> 规则：AI 不要在对话里凭感觉开工；到触发条件时，**先读本文件，再结合当时的工具数据/真实项目问用户**。

---

## 1. 重新评估协议（必须遵守）

满足任一条件时，AI 必须主动读本文件并问用户：

1. **C1-C3 完成**（onboarding/usage skill、profile 自动解析、便携 bundle/uninstall）——✅ 2026-11-24；**C4/C6 于 2026-11-25 完成**（知识库、datasheet RAG）；下一次触发看 C5 或真实项目；
2. 完成 **2-3 个真实项目**（Stage B 类似切片）后；
3. 用户提出“角色/知识库/RAG/多 Agent/自动进化”等新需求时；
4. 某条 backlog 被真实项目反复触发（≥2 次）。

**问法**：不要直接实现。先给出：
- 触发它的真实证据（case/ledger/brief/项目反馈）；
- 2-3 个方案与代价；
- 建议做/不做；
- 等用户确认。

---

## 2. 伪需求 / 现在不做

| 项 | 为什么现在不做 | 何时再看 |
|---|---|---|
| 完全不 pip / 内嵌 Python 运行时 | 离线 wheels + 本地 venv 已满足“无网络、不污染系统”；内嵌 Python 的体积/原生库/平台差异风险高 | 公司电脑没有 Python，或 venv 被策略禁止 |
| 多 Agent / 并发角色投票 | 成本 3-10×、可控性差；ADR-001 已放弃 | 单 CC 角色在真实任务中明显不够 |
| 通用 workflow DSL / 路由引擎 | 角色放 CC skill 即可；工作流只做确定性调试/修复 | 出现 3+ 个必须确定分支的工序 |
| 每次对话自动写知识 | 噪音 + 公司数据风险 | 有明确脱敏/审批机制后 |
| 默认全量 RAG / 所有资料进向量库 | brief/符号/case 更快更省 token | 项目大到定向检索不够 |
| 自动测速切镜像 | 不可预测；公司网络策略复杂 | 有稳定测速 API + 用户显式同意 |
| manager/product 角色一开始就做 | 先 architect/developer/qa；管理视角需真实任务 | 用户实际做管理/产品工作 |
| 工具自我进化/自动改自己 | 长期观望；先人工 adapter/skill 迭代 | 100+ 真实闭环且评估稳定 |
| 通用行业知识库 | 容易变成幻觉；行业知识需公司资料 | 有可合法使用的行业资料集 |

---

## 3. 未定义 / 需要补设计

| 项 | 缺什么 | 触发 |
|---|---|---|
| bundle 格式 | 目录结构、版本元数据、SHA256、Windows/Linux 差异、RAG 模型许可 | ✅ C3 已定 schema v1（`aiflow-bundle/v1`，BUNDLE.json + SHA256SUMS + sidecar）；bge-m3 模型许可 MIT（已确认） |
| Windows 离线安装 | `install.ps1 -Offline`、wheels 生成、PowerShell 校验 | ✅ 脚本 + Windows 真机验收（core+wheels PASS @ e6c8657；RAG PASS @ 407000a） |
| 角色触发规则 | 关键词/意图→角色；角色切换阈值；评估集 | C5 开始 |
| 角色工具权限 | “建议工具” vs 硬限制；是否要 hook 才限制 | C5 开始 |
| knowledge schema | 文件格式、frontmatter、索引、保留期、脱敏规则 | ✅ C4：Markdown 章节 + session frontmatter + references/index.json；redact/原子写 |
| session summary | 何时写、写什么、默认关闭、公司合规 | ✅ C4：`knowledge add --kind session` 手动写入；不自动写 |
| 全局 skill 安装 | ✅ C2 已实现：manifest + sha256 记录 + dry-run + force + uninstall；版本字段待需要时加 | ✅ 已完成（C2） |
| 多项目 profile 解析 | ✅ C2：按 cwd 向上取最深；显式 profile 优先；同 root 多副本按索引确定 | ✅ 已完成（C2） |
| 公司数据隔离 | knowledge/references 与 company.data_root/purge 的关系 | ✅ C4：都在 workspace 内；company purge 删除整个 workspaces（dry-run） |
| RAG OCR | 扫描版 PDF 的 OCR 方案/成本 | ✅ C6 已决定暂不做（ADR-045）：纯扫描 → `not_implemented` + `ocr_required`；只有真实扫描版手册成为常态时再评估 tesseract/PaddleOCR |
| RAG 模型许可/体积 | bge-m3 分发许可、包体积 | ✅ 许可 MIT；`--cpu-torch` 省 nvidia/triton；**Linux CPU 1.8G + Windows RAG CPU 1.7G 均已实产并验证**（Windows PASS @ 407000a；torch 2.14.1+cpu；embed 1024） |

---

## 4. 其他可能 / 值得再想

- **Claude Code plugin** 打包 skills/commands/MCP，替代“复制到 ~/.claude/skills”。
- **uv / python-build-standalone** 做真正便携运行时，替代 venv。
- **独立 `aiflow-skills` 仓库**，避免工具本体膨胀。
- **知识用 Markdown + SQLite index**，而不是全量 RAG。
- **项目分析用确定性 dossier + CC 角色解读**；aiflow 内部 LLM 已于 2026-11-25 退役。
- **Ask/Fallback 规则做成 skill**，而不是长文档。
- **多角色顺序编排**（architect→developer→qa）是否需要显式声明。
- **公司内网镜像/私有 PyPI** 的配置方式（不改全局配置）。
- **工具更新分发**：git pull vs bundle 覆盖 vs 版本化增量。
- **C3-C4、C6 完成（2026-11-25）**：Windows core+wheels PASS @ e6c8657、RAG PASS @ 407000a；C4 knowledge/reference；C6 HC32L110/SI24R1 真实 PDF 离线验收 + OCR 边界。下一步 C5 角色（按需）或真实新公司演练。

---

## 5. 记录规则

- 新想法先写这里，标注“待评估”，不要直接改核心。
- 被真实项目验证后，升级为 `docs/ROUTE.md` 的 Stage C/D 条目或 ADR。
- 被证明不成立/不需要，标记“已否决 + 理由”，不要删除历史。