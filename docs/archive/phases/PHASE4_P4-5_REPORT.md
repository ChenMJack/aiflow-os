# Phase 4 P4-5 报告：只读 fan-out 规划器

> 层级：L2 报告｜状态：✅ 规划器/协议/测试完成｜日期：2026-11-28
> 上位：`docs/PHASE4_BACKLOG.md` P4-5、`docs/DECISIONS.md` ADR-078、`docs/STATUS.md` §1/§5/§7
> 边界：只规划，不启动 agent、不写项目；子 agent 只读；单一 conductor 合并。

---

## 1. 结论

- 新增 `aiflow fanout plan`：把有界输入分组成只读 agent 任务，带 `max_agents`/`max_files` 预算。
- 输入必须在 project `code_root` 下；越界跳过并警告；默认跳过 `.git/build/dist/__pycache__`、二进制、>2MB 文件。
- 不自动起 agent；由主 CC 按 `agents[]` 派只读子 agent，单一 conductor 合并。
- 新增 8 条契约测试；全量 **1626 passed + 1 skipped**。
- conductor 协议写入 `docs/CONDUCTOR.md` §7.5 与 conductor SKILL。

## 2. 使用

```bash
aiflow fanout plan --project <p> --vault-root <v> \
  --input src --input docs --max-agents 3 --max-files 8
```

输出：

```json
{
  "project": "p",
  "read_only": true,
  "agents": [
    {"id": "A1", "role": "project-analyst", "read_only": true,
     "inputs": ["src/a.c"], "file_count": 1, "bytes": 123}
  ],
  "budget": {"max_agents": 3, "max_files_per_agent": 8,
             "total_files": 4, "total_bytes": 456},
  "merge": "single conductor merges agent reports; no agent writes; cancel all on budget breach",
  "warnings": []
}
```

## 3. 规则

- 只读分析；不用于写/构建/部署/提交。
- 每 agent 只给 `inputs`，不给全仓库。
- 超 `max_agents*max_files` 截断并警告，不静默丢文件。
- 二进制/大文件默认跳过；需要时先缩小输入或单独处理。
- 子 agent 不嵌套派工；问题/报告回主 CC。
- 超预算/丢证据 → 取消该组；不并发写。
- write guard 已安装时，子 agent 写公司项目会被 PreToolUse 拒绝。

## 4. 测试与冒烟

`tests/contract/test_fanout.py`（8 条）：

- 分组/预算；超限截断警告。
- 默认排除 build/.git/.o/无后缀 ELF。
- glob/目录输入；越界跳过/全越界拒绝。
- 非法 project/role/cap/空输入。
- 只读：项目文件前后一致。
- CLI plan。

全量：`pytest -q` → **1626 passed + 1 skipped**（2026-11-28）。

真实冒烟：`/tmp/aiflow-real-vault` 项目 `realcrash`，输入 `.`，`max-agents=2/max-files=5` → 4 个文本文件分 2 组；二进制被跳过。

## 5. 残余与后续

- 只规划，不执行/不计 token；预算由 conductor 执行。
- 取消/合并质量靠 conductor 协议，不是程序强制。
- 输入分类是启发式（后缀 + NUL 采样 + 大小）；特殊格式需手动指定。
- 子 agent 行为依赖只读工具集 + 可选 write guard。

---

_最后更新：2026-11-28｜P4-5 规划器/协议/测试完成；未修改公司项目。_