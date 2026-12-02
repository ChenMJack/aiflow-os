# `aiflow setup --status`：一屏看清 MCP/onboarding 状态

> 层级：L2 操作｜状态：✅ 已实现（3 条契约测试，2026-12-01）｜最后更新：2026-12-01
> 目的：把“MCP 有没有注册、是否 stale、skills 是否缺失/过期、RAG 是否可用”收成一个只读入口，并直接给下一步动作。

---

## 1. 用法

```bash
aiflow setup --status          # 人类可读
aiflow setup --status --json   # 机器可读
aiflow setup --status --strict # 有 issue 时退出码 1（CI/脚本）
```

只读：不写 `~/.claude.json`、不装 skills、不改配置。

## 2. 报告内容

- **python/runtime**：当前解释器、是否绿色 runtime、期望的 MCP 启动器；
- **MCP**：`~/.claude.json` 是否注册、命令是否存在、是否指向当前 runtime、serve 状态（pid/fingerprint/stale）；
- **skills**：已安装数量、缺失、过期（按 manifest 源文件 sha256 对比）；
- **RAG**：`lancedb` / `sentence_transformers` 是否可用；
- **next actions**：需要执行的命令（如 `aiflow setup`、`setup --install-cc-skills`、Reload Window）。

## 3. 典型输出

```text
aiflow setup status (v0.1.0)
python: 3.10.12 /home/embedsky/aiflow/.venv/bin/python
runtime: /home/embedsky/aiflow/.venv/bin/aiflow

MCP: registered=True command_exists=True matches_expected=True stale=True
  config: /home/embedsky/.claude.json
  command: /home/embedsky/aiflow/.venv/bin/aiflow
  expected: /home/embedsky/aiflow/.venv/bin/aiflow

skills: installed=7 missing=[] outdated=[]
  root: /home/embedsky/.claude/skills

RAG: available=True missing=[]

next actions:
- MCP server stale: reload VS Code window / start a new CC session
```

## 4. 边界

- 不自动重启 MCP/CC；stale 只给动作提示。需要脚本判断时用 `aiflow serve --check --json`：运行中 server stale 会退出 1，并给出 CLI 替代/重载建议。
- 不自动安装/覆盖 skills；缺失/过期只给命令。
- 不判断项目是否需要 RAG；只报告依赖是否存在。
- `--strict` 仅用于脚本判定，不改变普通 status 的只读语义。

## 5. 测试

`tests/contract/test_setup_status.py`：

- 空 HOME → MCP 未注册、skills 缺失、给出 `aiflow setup`；
- 安装 skills + 伪造 MCP 条目 → 识别已注册/命令存在/skills 不缺，并提示 MCP 与当前 runtime 不一致；
- CLI `setup --status --json` 可解析。

## 6. 默认工作集（2026-12-02，ADR-085）

持久工作集不必每次传 `--vault-root/--data-root`：

```bash
aiflow setup --default-workspace /home/embedsky/aiflow-real-8007
aiflow setup --show-defaults
```

- `--default-workspace <ws>` 要求 `<ws>/vault` 与 `<ws>/data` 都存在，原子写入 `~/.aiflow/defaults.yaml`；`--dry-run` 只展示。
- 解析优先级：`AIFLOW_VAULT_ROOT`/`AIFLOW_DATA_DIR` > `defaults.yaml` > 工具目录 `vault/`、`data/`。
- 已有 MCP server 需重启/Reload Window 才能读到新 defaults。
- `--show-defaults` 只读，显示 defaults 文件、已配置值与实际生效值。