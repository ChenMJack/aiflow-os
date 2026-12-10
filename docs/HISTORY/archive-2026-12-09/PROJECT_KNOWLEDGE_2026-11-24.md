# 项目知识与外部资料（归档）

> **ARCHIVED 2026-11-24**：内容已并入 `docs/EVIDENCE_AND_RAG.md` §11；本文保留设计细节，不作为当前规范。
>
> 层级：L2 数据｜状态：🗄️ 归档｜最后更新：2026-11-21
> 上位：`docs/PRODUCT_MODEL.md`、`docs/EVIDENCE_AND_RAG.md`、`docs/PROFILES.md`。
> 目标：让每个对话都能**接着上一次的知识**继续，而不是每次从零分析；公司项目目录零写入。

---

## 1. 现状与缺口

已有：
- `data/workspaces/<name>_<hash>/profile.yaml`
- `aiflow.db`、`artifacts/<task>/`、`ledger.jsonl`
- `cases/`（W6-4）
- `index/symbols.jsonl`、`project.yaml`（`aiflow analyze`）
- `collect/`（W5-1）

缺：
- 架构/决策/术语/会话摘要的统一 knowledge 层；
- 外部资料（datasheet、公司文档、日志、图片）的存放与索引；
- `brief` 对这些内容的聚合与“先读这里”的提示；
- 按公司/项目的保留与 purge 策略。

---

## 2. 目标布局

```
data/workspaces/<project>_<hash>/
├── profile.yaml
├── aiflow.db
├── ledger.jsonl
├── project.yaml
├── index/symbols.jsonl
├── artifacts/<task>/
├── collect/<timestamp>/
├── cases/<case-id>.md
├── knowledge/
│   ├── architecture.md      # 模块/依赖/入口/数据流
│   ├── decisions.md         # 项目级决策（为什么这样）
│   ├── glossary.md          # 行业/项目术语
│   ├── sessions/            # 每次对话摘要（opt-in）
│   └── references.md        # 外部资料索引（人可读）
├── references/              # 实际文件：PDF/日志/图片/公司文档
│   └── index.json           # 元数据：标题/类型/来源/日期/哈希/是否已索引
└── company/                 # 可选：公司级共享知识（data_root 下）
```

> 所有内容在工具侧；项目目录零写入。公司 root 可用 `company.data_root` 隔离。

---

## 3. 知识类型与写入方式

| 类型 | 内容 | 谁写 | 是否自动 |
|---|---|---|---|
| architecture | 模块、依赖、入口、数据流、关键配置 | CC（角色分析后） | 否，用户确认 |
| decisions | 为什么选这个方案、放弃什么 | CC + 用户 | 否 |
| glossary | 行业/公司/产品术语 | 用户/CC | 否 |
| session | 本次对话目标、证据、结论、未决 | CC 在会话结束 | opt-in |
| case | 症状→证据→根因→修复 | CC（case save） | 否 |
| reference | datasheet/公司文档/日志/图片 | 用户放入；CC 索引 | 否 |
| index | 符号/代码结构 | `aiflow analyze` | 是（确定性） |
| brief | 项目简报 | `aiflow brief` | 是（只读扫描 + 知识摘要） |

**原则**：默认不自动写入可能含公司数据的会话/日志；需要用户显式确认。

---

## 4. 建议命令（待实现）

```bash
aiflow knowledge add --profile <p> --kind architecture|decision|glossary|session \
  --title "..." --file <md>            # 或 --stdin
aiflow knowledge list --profile <p> [--kind ...] [--json]
aiflow knowledge search --profile <p> "query"

aiflow reference add --profile <p> <file-or-dir> --kind datasheet|company-doc|log|image
aiflow reference list --profile <p> [--json]
aiflow reference index --profile <p> [--rag]   # 可选：datasheet RAG
```

- 写入前 `redact()`；文件不可读/权限不足 → 明确失败。
- `reference add` 默认复制到 `references/`（工具侧）；也可 `--link` 记录原路径（公司权限允许时）。
- 所有写入原子；更新 `index.json`。

---

## 5. brief 的聚合

`aiflow brief` 除现有三栏外，应输出：

```
=== Knowledge ===
architecture: yes (updated 2026-11-21)
decisions: 3
glossary: 12 terms
cases: 2
references: 5 (datasheets 2, company docs 2, logs 1)
sessions: last 2026-11-20
read_first:
  - data/workspaces/.../knowledge/architecture.md
  - data/workspaces/.../knowledge/decisions.md
  - data/workspaces/.../cases/
```

CC 的 usage skill 规定：**先 brief/knowledge，再看代码；不要每次全量分析。**

---

## 6. 检索顺序（CC 必须遵守）

1. `aiflow brief`（项目 + 知识摘要 + 未知项）
2. `knowledge/`（架构/决策/术语）
3. `cases/`（相似症状/历史修复）
4. 代码/符号索引（`index/symbols.jsonl`、定向 rg）
5. `references/`（datasheet/公司文档/日志）
6. 网络（仅在允许且本地不足时）

---

## 7. 外部资料（references）

- 适用：芯片手册、datasheet、公司开发文档、协议/接口文档、日志、波形/照片、行业术语表。
- 存储：`references/`；元数据 `index.json`（标题、类型、来源、日期、哈希、页数、是否已索引）。
- PDF：`aiflow rag index-datasheet` 可索引；扫描版 OCR 未做前标注“文本不可检索”。
- 公司合规：只存允许留存的文件；结束公司时 `company purge` 清理。
- 不要把公司资料放进个人云盘/个人仓库。

---

## 8. 会话摘要（opt-in）

会话结束时，CC 可生成一份**脱敏摘要**：

```markdown
# Session 2026-11-21
- 目标：
- 证据（evidence_id/artifact）：
- 假设：
- 实验/命令：
- 结论：
- 未决：
- 相关文件：
```

- 默认不自动保存；用户说“记录这次会话”才写。
- 保存前 `redact()`；不含密钥/客户数据。
- 下一次对话先 `brief`，再读最近 session。

---

## 9. 保留、隔离、清理

- 每项目独立 workspace；公司可用 `company.data_root`。
- 换公司：`aiflow company purge --data-root <p>`（默认 dry-run）。
- 全局数据：`aiflow clean`（默认 dry-run；`--global-cache` 清模型缓存）。
- case/knowledge 可选导出为脱敏模板；不导出原始项目数据。
- 不跨公司 RAG/知识检索。

---

## 10. 验收

- [ ] `brief` 能列出 knowledge/references/cases 摘要与 read_first。
- [ ] `knowledge add/list/search` 只写工具侧；项目目录不变。
- [ ] `reference add` 支持 PDF/日志/图片；索引可选。
- [ ] 会话摘要默认关闭；开启时脱敏。
- [ ] `company purge` 后公司知识/资料被清；全局数据不受影响。