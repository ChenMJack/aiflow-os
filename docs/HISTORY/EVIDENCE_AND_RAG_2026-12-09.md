# 证据、Case File、RAG 与数据：让 CC 基于事实说话

> **Reference，非路线**：RAG 是 opt-in 补充，不是平台目标；记忆/检索以
> `docs/VAULT.md` 与 `THESIS.md` 为准。

> 📋 层级：L1 数据/证据｜状态：✅ 当前有效｜必读：做证据/RAG/数据相关开发时读｜最后更新：2026-11-27
> **v4 说明**：证据/RAG 属于 Substrate；项目记忆/state/handoff 的 schema 以 `docs/VAULT.md` 为准。旧 W/P 引用为历史。
> **用途**：定义工具如何采集、压缩、引用证据；如何沉淀项目知识（case/行业集）；如何用 RAG；如何省 token；如何做公司数据隔离。
> **上位文件**：`docs/BLUEPRINT.md`、`ARCHITECTURE.md`、`docs/VAULT.md`、`docs/PROFILES.md`。

---

## 1. 为什么需要证据层

嵌入式排错最大的浪费不是"模型不聪明"，而是：
- CC 读了一堆代码，但没看到真实寄存器/日志；
- 用户描述与现场不符；
- 工具返回"成功"，但硬件没动；
- 同一个问题反复查、反复问；
- 把所有日志/代码塞进 context，token 爆炸。

**证据层的目标**：让每个结论都有来源，让 CC 少读、少猜、少重复；让项目知识沉淀下来，下次直接复用。

---

## 2. 证据模型（ToolResult 扩展）

每条工具结果至少包含：

| 字段 | 含义 |
|---|---|
| `evidence_id` | 唯一 ID（可引用） |
| `source` | build / serial / gdb / jlink / dmesg / core / vision / measurement / ssh / run |
| `timestamp` | 采集时间（本机或目标板） |
| `confidence` | `verified` / `inferred` / `unknown` |
| `artifact` | 完整证据路径（日志/截图/core/ELF/寄存器 dump） |
| `raw_tail` | 压缩后的关键片段（不是全文） |
| `summary` | 结构化摘要（错误类型/首错/计数/异常行） |
| `next_actions` | 失败时的可恢复建议 |

**规则**：
- CC 的结论必须引用 `evidence_id`；不能凭记忆复述。
- `raw_tail` 有上限（默认 2000 字符）；完整内容在 `artifact`，需要时再读。
- 证据不足 → `confidence=unknown`，不要伪装成 `verified`。
- 用户描述 vs 证据冲突 → 两边都列，标 `conflict`，不站队。

---

## 3. 证据压缩（省 token 的核心）

| 来源 | 压缩方式 | 保留 |
|---|---|---|
| 构建日志 | 首条错误 + 错误类型计数 + 相关行 + 尾部 | 完整 log 落 artifact |
| 串口 | 异常/复位/启动关键字 + 前后文 + 尾部 | 原始文本落 artifact |
| dmesg | 与时间窗/关键字相关的行 | 完整 dmesg 落 artifact |
| gdb 栈 | 符号化栈 + 线程列表 + 寄存器 | 完整输出落 artifact |
| JLink | 连接状态 + PC/LR/SP + 关键寄存器 | 完整输出落 artifact |
| core | 信号 + fault address + 栈 | core 文件路径 |
| 图片 | observation/interpretation/quality/next_steps | 原图路径 |
| 测量 | instrument/target/expected/observed/unit | 记录文件 |

**禁止**：把 10MB 日志/完整仓库直接塞进 context。

---

## 4. Case File（病历）

每个真实问题沉淀成一份 case：

```markdown
# Case: <症状>
- 项目/板子/版本：
- 症状（用户原话）：
- 证据：build log / serial / gdb / jlink / dmesg / photo（evidence_id）
- 假设：
- 实验：
- 结论：
- 修复/patch：
- 验证：
- 复现/回归：
- 未知/后续：
```

**存放（Current）**：`data/workspaces/<name>_<hash>/cases/<case-id>.md`；**Target**：`vault/projects/<p>/cases/`。

**用途**：
- 下次相似症状先检索 case，不从头开始。
- 跨项目沉淀"症状→证据→根因"（脱敏后）。
- 形成行业集（LPC/STM32/RK3568/Qt/SDL）的故障库。

**CLI（W6-4a/b/c）**：

```bash
aiflow case save --profile <p> \
  --title "UART 无输出" --symptom "<用户原话>" \
  [--board HC32L110] [--evidence <evidence_id>]... \
  [--hypothesis ...] [--experiment ...] [--conclusion ...] \
  [--fix ...] [--verification ...] [--regression ...] [--unknown ...] \
  [--tag uart]...

aiflow case list --profile <p> [--limit 50] [--json]
aiflow case show --profile <p> <case_id> [--json]
aiflow case search --profile <p> "<keyword>" [--limit 20] [--json]
```

- 模板外置在 `skills/case_file/template.md`；代码只加载/填充。
- 写入 `<workspace_dir>/cases/case-<UTC>.md`；自由文本先经 `redact()`；原子写。
- `--title` / `--symptom` 必填；`--symptom` 传用户原话，不要提炼。
- `list` 按 `created_at` 倒序；坏文件跳过并进 `warnings`；`show` 拒绝路径穿越。
- `search` 大小写不敏感，匹配标题/症状/正文/标签，按命中次数倒序；只读，不用向量索引。

---

## 5. 数据布局（Current；无痕）

> **Target**：knowledge/cases/references 迁 `vault/projects/<p>/`；profile/db/ledger/artifacts/index 留 `data/workspaces/`。见 `docs/STATUS.md` §0 与 `docs/VAULT.md` §1.2。

```
data/
├── models/                         # 本地模型（bge-m3 等）
├── workspaces/
│   └── <project>_<hash>/
│       ├── profile.yaml            # Profile v2
│       ├── aiflow.db               # 任务/证据/决策
│       ├── brief.md                # 项目简报（含未知项）
│       ├── artifacts/<task>/       # 日志/栈/core/图片/patch
│       ├── cases/                  # case file
│       └── index/                  # 符号索引
└── rag_db/                         # 可选：datasheet/行业集
```

**规则**：
- 全部在工具侧；项目目录零写入。
- **Phase 1 迁移**：`knowledge/cases/references` move 到 `vault/projects/<p>/`；`profile/db/ledger/artifacts/index` 留 `data/workspaces/`。迁移前先备份，`clean --purge` 会删 data。
- 换公司：`aiflow clean --purge` 或 per-company `data_root`（W6-3）；`aiflow company show/purge` 管理公司 root；Target 同时清 vault 项目记忆；不把 A 公司数据带进 B 公司。
- 敏感信息：日志/截图/串口可能含密钥/客户数据；入库前 redact。
- 备份/同步：`data/` 可能含公司代码/日志；不要默认同步到个人云盘。

---

## 6. RAG 策略（重要，但不是默认全量）

### 6.1 优先级

1. **brief + 符号索引 + 定向检索**：大多数代码问题够用；token 最省。
2. **case file 检索**：相似症状/历史修复。
3. **datasheet RAG**：寄存器/引脚/时序；向量召回 + 确定性关键词重排；扫描版 PDF 明确标注 `ocr_required`（OCR 未做，ADR-045）。
4. **行业故障集**：同类项目/芯片/工具链的已知问题。
5. **通用代码语义 RAG**：最后考虑；CC 的定向检索通常更准。

> RAG 可选（ADR-056）：`brief` 与 `doctor` 共用 `aiflow/core/rag_env.py` 的同一条状态提示。缺依赖/缺 `bge-m3` 只记 `info`，不改变 doctor 的 `ok`/退出码，也不影响 build/deploy。

### 6.2 什么时候建索引

- 代码库很大（>10k 文件）且反复问同类问题。
- datasheet/手册需要频繁查寄存器。
- case 数量足够，值得语义检索。
- **不**为了"看起来智能"而全量索引。
- 2026-12-07 起：`brief`/`doctor` 只读检测项目 `docs/`、`references/` 和工作区 `references/` 下的 PDF；
  有手册但无索引时提示 `rag index-datasheet`，不自动建、不加载模型。

### 6.3 已知问题（先修再做）

- ✅ 函数边界分块（P1-6，2026-11-20）：C/C++ 大括号、Python def/class；无边界文件回退 50 行窗口；tree-sitter 未引入。
- ✅ embedder 模块级单例缓存（P1-7，2026-11-20）：进程内只加载一次；失败不缓存、下次重试。
- ✅ `search-datasheet` / `search` 的 `embed_query` 缺失（C6，2026-11-25）：检索入口曾直接 ImportError；已补 `embed_query` 与回归测试。
- ✅ 扫描版 PDF 无 OCR（C6，2026-11-25）：不再静默返回空成功；纯扫描 → `not_implemented` + `ocr_required`，混合 → `partial` + 空页 warnings；OCR 本身仍不做（ADR-045）。
- ✅ 旧 512 维索引迁移（C6，2026-11-25）：`aiflow rag status` 报告每个索引的 `vector_dim`；代码索引 manifest v1/模型签名变化/表维度不一致 → 自动整表重建；datasheet 仍全量重建；检索遇到维度不匹配直接给重建命令。
- LanceDB `drop_table+create_table` 全量重建：代码索引已增量；datasheet 索引仍每次全量重建（手册更新频率低，可接受）。
- 索引目录用 `prof.name` → 改用 workspace hash，避免同名项目串数据（尚未改；C6 未触发）。

### 6.4 数据集/行业集

- **项目集**：D8013 / D500 / HC32 的 profile + case + 常见故障。
- **芯片集**：LPC1765 / HC32L110 / RK3568 的 datasheet 摘要、寄存器、外设坑。
- **工具链集**：IAR 7.3 vs 9.2、Keil ARMCC、Qt kit、JLink device、OpenOCD。
- **症状集**：口语症状 → 证据源 → 根因（脱敏）。
- **症状分类**：内部 LLM 分类已退役（2026-11-25）；当前使用 `skills/symptom_keywords/` 的确定性关键词/证据矩阵。
- **不写死代码**：全部放 `data/`/`skills/`/`profiles/`，核心只加载。

### 6.5 离线 RAG 包

> 历史（2026-12-04）：venv/wheels 路线已删除（ADR-097）。当前使用 release 的 `rag-addon` + `models-bge-m3`，通过安装器第 2 步或 `runtime/aiflow runtime add-rag --from ... --model-from ... --yes` 安装。以下命令仅作历史记录。

- 生成（CPU-only，推荐；aiflow embedder 固定 `device="cpu"`）：

  ```bash
  ./scripts/bundle_wheels.sh --os linux --python-version 3.10 --extras core,dev \
    --with-rag --cpu-torch --out dist
  ```

- 产物：`aiflow-<ver>-wheels-<os>-<arch>-cp<py>-rag-cpu.tar.gz`，含
  `wheels/rag/wheels`（CPU torch + RAG 依赖）与 `wheels/rag/models/bge-m3`。
- 安装：解压到 `aiflow/` 后 `./install.sh --offline --with-rag`；脚本把模型复制到
  `data/models/bge-m3`（已存在则保留）。
- `bge-m3` 许可 MIT；CUDA 版用 `--with-rag`（不加 `--cpu-torch`），体积约多 4-5GB。
- Windows（2026-11-25 实测）：`bundle_wheels.ps1 -WithRag -CpuTorch` 产 1.7G zip；`accept_windows.ps1 -WithRag -TorchVersion 2.14.1` PASS @ `407000a`；`torch 2.14.1+cpu`；`embed_texts` 1024 维；>2GB 归档走 `scripts/zip_util.ps1`（`tar.exe`/Zip64）。

### 6.5.1 recall 与 RAG 融合（2026-12-05）

- `aiflow recall --project <p> --rag --query "<q>"` 先跑词法记忆索引，再合并代码 RAG 命中。
- 同一文件同时命中索引和 RAG 时合并为一条，标 `sources: ["index","rag"]`；只有 RAG 的条目 `kind=rag-code`。
- RAG 未建/失败只写 warning，不破坏词法 recall；`--all-projects` 暂不融合 RAG（无单一 workspace）。

### 6.6 C6 真实 PDF / 离线验收（2026-11-25）

**样本**：HC32L110 中文数据手册 Rev2.6（69 页，文本型）+ SI24R1 英文规格书 Rev1.2（37 页，文本型）。先用 `aiflow reference add --copy` 放入工具侧 `references/`，再索引该目录。

**索引**（离线）：

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  aiflow rag index-datasheet <profile> --path <workspace>/references
```

结果：`status=ready`、`files_indexed=2`、`pages_total=106`、`pages_with_text=106`、`chunks_indexed=164`；`bge-m3` dim 1024；CPU 约 250s。元数据写入 `data/rag_db/<profile>_datasheet/datasheet_meta.json`（每文件 sha256/页数/空页/kind/chunks）。

**Windows 复验（2026-11-25，HEAD `7505ecd`）**：同一组 HC32L110/SI24R1 经 `reference add --copy` 放入 `wirelessLed_c00b24ab/references`；离线索引 `ready`、106 页/164 块、dim 1024、207s；检索命中与 Linux 一致（SPI p54/p53、引脚 p20/p18、NVIC p8、存储区 p25、ADC p48、SI24R1 SPI p17/p18、RF_CH p21、CE/CSN p7）；`output power setting` top-3 落 p27，p26 未进前三；`GPIO 寄存器` 返回概述页，无寄存器地址编造。

**旧索引迁移（512 → 1024）**：

```bash
aiflow rag status <profile>                 # 看每个索引的 vector_dim / stale / next_action
aiflow rag index <profile>                  # 代码索引：manifest v1/模型变化/维度不一致 → 自动整表重建
aiflow rag index-datasheet <profile> --path <pdf-or-dir>   # datasheet：始终全量重建
```

- 模型签名从 `data/models/bge-m3/config.json` 的 `hidden_size` 读取（当前 1024），不加载模型。
- 代码索引 manifest 现在是 v2（`version/model/files`）；旧 v1 或 512 维表会被识别为 stale。
- `rag search` / `search-datasheet` 遇到旧维度不匹配时不再抛裸 LanceDB 错误，而是返回 `index_dim` / `model_dim` / `next_action`。
- Windows 与 Linux 同一逻辑；Windows 旧 `data\rag_db` 同样先跑 `aiflow rag status`，再按提示重建。

**检索**（离线，top-3，hybrid = 向量距离 − 0.20×关键词命中）：

| 查询 | 命中 |
|---|---|
| HC32 `SPI 时序 参数` | p54（SPI 时序图/参数），p53（SPI 特性表） |
| HC32 `引脚定义 P00 P01` | p20（引脚功能说明），p18（引脚配置） |
| HC32 `中断 优先级 NVIC` | p8（NVIC 章节） |
| HC32 `存储区映射 地址` | p25（存储区映射图） |
| HC32 `ADC 时钟频率 寄存器` | p48（ADC_CR0 分频） |
| SI24R1 `SPI command register address` | p17（SPI Interface），p18（命令表） |
| SI24R1 `RF_CH register channel 2402` | p21（寄存器位说明，含 2402） |
| SI24R1 `CE CSN pin function` | p7（Pin Information） |
| SI24R1 `output power setting` | p26（电气特性输出功率表；RF_SETUP 寄存器页 p20 需更精确查询） |

**诚实边界**：`GPIO 寄存器` 在这份 69 页数据手册中没有寄存器级章节（只有复用/引脚/框图），系统返回相关概述页而非编造寄存器地址；需要完整用户手册。这也说明 datasheet RAG 的证据边界由**手册内容**决定，不是“有索引就什么都能答”。

**OCR 边界（C6 决策，ADR-045）**：

- 纯扫描/图片 PDF：`status=not_implemented`、`exit_code=3`、`ocr_required=true`；不创建 LanceDB 表，但写 `datasheet_meta.json`；`search-datasheet` 直接拒绝并给 `next_actions`。
- 混合 PDF：文本页正常索引，`status=partial`，warnings 列出空页；不静默跳过。
- **不做 OCR**：不引入 tesseract/PaddleOCR、不新增依赖；需要时外部 OCR 后导出文本型 PDF 再索引。
- 检索打分：`score` 为 hybrid（越小越相关），同时返回 `vector_distance` / `keyword_score`；关键词重排解决 `RF_CH` / `P00` 这类精确标识符被纯向量排序压后的问题。

---

## 7. Token 策略

1. **先 brief（1-2k）**，再定向读文件；不全仓库 dump。
2. **证据压缩**：摘要 + artifact，不贴全文。
3. **工具面 10 个**（W5-1 已达成）：`brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow`；其余走 CLI。减少 schema 常驻开销（原 33 个约 3.3k-8.9k tokens）。
4. **evidence 模式**：默认不调内部 DS；避免 CC+DS 双推理。
5. **定向测试**：`pytest <file>` 而不是全量；不截断输出。
6. **session ledger**（W5-2 已实现）：记录工具输出字节/重试次数到工具侧 `ledger.jsonl`；`llm_tokens` 为历史字段（内部 LLM 已退役，当前恒 0）。

**D8013 只读取证基线（2026-11-19）**：`brief + doctor + collect + logs` → 4 tool calls、14,478 output bytes、0 内部 LLM tokens、0 retries。
**D8013 autonomous 回放基线（2026-11-20，W-5.4，历史；内部 LLM 已退役）**：`qt_debug_crash` 用已有 journal 回放，到达 `review_diff` gate → 10,113 LLM tokens（analyze 6,719 + propose 3,394）、+1 MCP call、+334 output bytes、0 retries、998-char patch；检索 10 条 / 二次定位 5 条。W1 autonomous 历史基线缺失，不伪造数值对比；run#1 无索引时 failed（7,488 tokens）。
7. **必要时才 RAG**：不要把 RAG 当默认第一步。

---

## 8. 现场证据包（collect）与环境 diff

适用："自己环境没问题，厂家/客户那边有问题，不好复现"。

`aiflow collect --profile <p>` 收集（只读，W5-1 最小实现）：
- 版本：Python / adapter capabilities（`versions.json`）。
- 运行：`journalctl`（`journal.log`）、`dmesg`（`dmesg.log`）。
- 配置：profile 摘要（`profile_summary.json`，不含原始密钥）。
- 打包：工具侧 `data/workspaces/<name>_<hash>/collect/<ts>/` + `summary.json` + `evidence_id`。
- 尚未实现：OS/内核/Qt/库版本、`/proc`、`/sys`、core/apport、服务 unit、tar、redact 全量；留 W5-2/W6。

`aiflow diff <dev-bundle> <field-bundle>`（W6-1 已实现，只读）：
- 比较 `versions.json` / `profile_summary.json` / `summary.json` 的 evidence entries。
- 输出差异（area/path/kind/severity）+ `next_actions`。
- 尚未做日志内容逐行 diff；目前到"文件/条目级别"。

**规则**：现场收集只读；不改对方设备；不上传外部；数据带回工具侧。

---

## 9. 安全与合规

- 不采集/不打印密码、API key、token。
- 日志/截图 redact；case 脱敏。
- 不把公司代码/日志发给外部服务，除非用户明确同意。
- 公司数据隔离：per-company root（`company.data_root`）；`aiflow company purge` 默认 dry-run，只删 workspaces；不跨公司 RAG。
- 不把 `data/` 提交到 git。

---

## 10. 验收清单

- [ ] 每个工具结果有 `evidence_id`/`source`/`confidence`/`artifact`。
- [ ] 构建/日志/栈有压缩摘要 + 完整 artifact。
- [ ] case file 可检索；相似症状能复用。
- [x] datasheet RAG 能回答寄存器/引脚问题（C6 真实验收见 §6.6；HC32L110/SI24R1 离线索引+检索）；扫描版 PDF 明确 `not_implemented` + `ocr_required`。
- [ ] `data/` 布局清晰；换公司可 purge；项目目录零写入。
- [x] session ledger 已记录 D8013 只读基线（4 calls / 14,478B / 0 tokens）；与 W1 的下降对比仍缺历史记账。
- [ ] 不泄露密钥/客户数据。

---

## 11. 项目知识、外部资料与会话摘要

> 合并自 `docs/EVIDENCE_AND_RAG.md`（2026-11-24 归档）。目标：每个对话继承上一次的知识，不重复全量分析；项目目录零写入。

### 11.1 布局（Target）

```
vault/projects/index.yaml          # 代码路径 → 项目目录
vault/projects/<project>/          # 资产（Phase 1 从 data 迁入）
├── PROJECT.md                     # 项目指示（代码/文档/profile 指针）
├── state.yaml                     # workspace/phase/task
├── knowledge/
│   ├── architecture.md / decisions.md / glossary.md / my-understanding.md
│   └── sessions/                  # 对话摘要（opt-in）
├── requirements/
├── standards/
├── handoffs/<task>/
├── cases/<case-id>.md
├── references/                    # 路径引用；--copy 才复制
│   └── index.json
├── docs/                          # 你手动放的文件；aiflow 只读不自动复制
├── events.jsonl
└── MIGRATION.md                   # 迁移来源/时间/回滚

data/workspaces/<project>_<hash>/  # 执行配置/缓存
├── profile.yaml / profile.md
├── aiflow.db / ledger.jsonl
├── project.yaml / index/symbols.jsonl
├── artifacts/<task>/ / collect/<timestamp>/
├── build-host/ build-target/
└── company/                       # 可选公司级共享（data_root 下）
```

> **Current**：knowledge/cases/references 仍在 `data/workspaces/`；Phase 1 迁移后按上图分开。

### 11.2 写入规则

- **代码不复制**：`PROJECT.md`/`state.yaml`/`index.yaml` 只记 `code_root` 指针。
- **文档默认读原路径**：`reference add` 只记路径；你也可以手动把文档放 `vault/projects/<p>/docs/`；aiflow 不自动复制。
- **默认不自动写**会话/日志（可能含公司数据）；用户说“记录这次会话”才写。
- 写入前 `redact()`；原子写；失败明确。
- `case` 走 `aiflow case save`；`knowledge`/`reference` 已由 C4 实现（2026-11-25）。
- `reference add` 默认只记录原路径，不复制公司文件；显式 `--copy` 才复制到工具侧 `references/`。
- `reference index` 只刷新元数据（大小/哈希/是否存在/是否 PDF）；不自动建 RAG。C6 起需要显式运行 `aiflow rag index-datasheet --path <references 目录>`。

### 11.3 命令（C4 已实现）

```bash
# 省略 --profile 时按 cwd 向上解析
aiflow knowledge add --profile <p> --kind architecture|decision|glossary|session \
  --title ... --file <md> [--source ...] [--json]
aiflow knowledge list --profile <p> [--json]
aiflow knowledge search --profile <p> "<keyword>" [--limit N] [--json]

aiflow reference add --profile <p> --path <file> [--title ...] \
  [--type datasheet|doc|log|image|other] [--copy] [--json]
aiflow reference list --profile <p> [--json]
aiflow reference index --profile <p> [--json]   # 只刷新元数据，不建 RAG
```

### 11.4 brief 聚合与检索顺序

`brief` 已输出 `knowledge` 摘要（files/sessions/references/cases）与 `read_first`；项目已 attach 时还会按 `code_root` 找到 `vault/projects/<p>/knowledge`，合并为 `## Vault memory`，`read_first` 先 vault 后 workspace（2026-12-03）。CC 顺序：
1. brief（含 Vault memory）→ 2. knowledge → 3. cases → 4. 代码/符号 → 5. references → 6. 网络（允许且本地不足）。

### 11.5 清理与隔离

- 每项目独立 workspace；公司用 `company.data_root`；**Target**：knowledge/references/cases 在 `vault/projects/<p>/`。
- 换公司：`aiflow company purge --data-root <p>`（默认 dry-run；删除整个 workspaces；Target 同时清 vault 项目）；全局 `aiflow clean` 只清 data，不动 vault。
- 不跨公司 RAG/知识检索；不把公司资料放个人云盘/仓库。

---

_最后更新：2026-11-27｜v4.1：标注 data/workspaces 为 Current、vault/projects 为 Target；company purge Target 覆盖 data+vault。_