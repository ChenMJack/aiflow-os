# 绿色运行时自举：让普通 CC 帮你装 aiflow

> 层级：L2 操作｜状态：✅ 绿色 core 可用（Linux/Windows）；✅ 绿色 RAG 外挂 Linux PASS；✅ Windows PASS（F1/F2 已修复并复验）｜最后更新：2026-11-30
> 适用：新电脑只有普通 Claude Code，没有 aiflow；优先用**绿色运行时**（自带 Python，不碰系统）。
> 上位：`docs/PORTABLE_DISTRIBUTION.md` §2B、`docs/PHASE4_P4-4_REPORT.md`、`docs/PHASE4_P4-10_REPORT.md`
> 安全：只写工具目录 + `~/.claude.json`（opt-in MCP）；不写公司项目、不改系统 pip。

---

## 0. 先确认你要带什么

| 包 | 必需 | 说明 |
|---|---|---|
| 绿色 runtime | ✅ | `aiflow-<ver>-runtime-<os>-<arch>-cp311.tar.gz`（Linux 约 48MB / Windows 约 67MB） |
| RAG 外挂包 | 可选 | `aiflow-<ver>-rag-addon-<os>-<arch>-cp311-cpu.tar.gz`（Linux 实测 524MB / 74 wheels） |
| bge-m3 模型包 | 可选 | `aiflow-<ver>-models-bge-m3.tar.gz`（Linux 实测 1.3GB，解压 2.2GB，MIT） |
| `vault/` 资产 | 可选 | 角色/剧本/项目记忆；单独携带，不放进公司代码仓库 |

**当前重要限制**：
- 现有 `dist/` 里的 runtime 包是**旧代码**（P4-10 之前构建）。要用 `runtime add-rag`，或要让 `setup` 正确注册 MCP，必须用当前 HEAD **重建 runtime**。
- 绿色 RAG 外挂包 **Linux 已真实构建/验收 PASS（2026-11-30）**：addon 524MB/74 wheels、模型 1.3GB；106 页/164 块/1024 维。**Windows 也已实机 PASS（2026-11-30）**：修复 F1（惰性 yaml，避免锁住 `pylib\yaml\*.pyd`）与 F2（addon 自动补齐 marker 依赖 `overrides`）后，文档原命令 `.\aiflow.cmd runtime add-rag` 安装成功。**必须使用含 F1/F2 修复的 runtime/addon**；旧包仍会复现文件锁或 `No module named 'overrides'`。见 `docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`。

---

## 1. 在构建机准备包（联网）

```bash
cd <aiflow 仓库>
source .venv/bin/activate

# 1) 当前 HEAD 重建 runtime（必须；旧包不含 P4-10 CLI / setup 修复）
./scripts/bundle_runtime.sh --out dist

# 2) 可选：构建绿色 RAG 外挂包 + 模型包（实测约 524MB + 1.3GB）
./scripts/bundle_rag_addon.sh --torch-version <X.Y.Z> --out dist

# 输出示例
# dist/aiflow-0.1.0-runtime-linux-x86_64-cp311.tar.gz
# dist/aiflow-0.1.0-rag-addon-linux-x86_64-cp311-cpu.tar.gz
# dist/aiflow-0.1.0-models-bge-m3.tar.gz
```

把 runtime 包（以及可选的 RAG/模型包）拷到目标机器；不需要带源码仓库、`.venv` 或 `wheels/`。

---

## 2. 目标机器：解压

```bash
# Linux
mkdir -p ~/aiflow-green
tar -xzf aiflow-0.1.0-runtime-linux-x86_64-cp311.tar.gz -C ~/aiflow-green
ls ~/aiflow-green/runtime
# 应看到 aiflow  python/  app/  pylib/  RUNTIME.json
```

Windows：

```powershell
mkdir D:\aiflow-green
tar -xzf aiflow-0.1.0-runtime-windows-x86_64-cp311.tar.gz -C D:\aiflow-green
dir D:\aiflow-green\runtime
# 应看到 aiflow.cmd  python\  app\  pylib\  RUNTIME.json
```

**运行时根目录 = 含 `aiflow`（或 `aiflow.cmd`）+ `RUNTIME.json` 的目录**，通常是 `.../runtime/`。

---

## 3. 用 VS Code + CC 打开“运行时根目录”

- ✅ 打开 `~/aiflow-green/runtime`（Windows：`D:\aiflow-green\runtime`）
- ❌ 不要打开 `runtime/app/`：那里有开发用的 `CLAUDE.md`，CC 会以为自己在开发 aiflow。
- ❌ 不要打开 aiflow 源码仓库根目录：同理，会进入开发流程。

打开后新开一个 CC 对话。**第一个对话没有 MCP**，CC 只能用终端跑 CLI。

---

## 4. 给普通 CC 的自举提示词（原样复制）

```text
你现在是我的 aiflow 安装助手，不是开发者。
不要修改任何源码，不要执行 git 操作，不要写公司项目目录。

当前目录就是 aiflow 绿色运行时根目录：
- Linux 启动器：./aiflow
- Windows 启动器：.\aiflow.cmd

请按顺序执行，并逐步报告结果：
1. ./aiflow --version
2. ./aiflow serve --check
3. ./aiflow setup
4. ./aiflow setup --status
5. ./aiflow serve --check

注意：
- 第一个对话还没有 MCP，你只能用终端跑 CLI。
- 不要启动长驻进程。
- 第 3 步会写 ~/.claude.json 的 aiflow 条目；完成后提醒我重启 VS Code / CC。
- 如果 serve --check 显示 stale=True，也提醒我重启。

RAG 先不要动，等我确认。
```

Windows 把 `./aiflow` 换成 `.\aiflow.cmd`。

`setup --status` 是只读诊断：MCP 注册/命令匹配/stale、skills 缺失/过期、RAG 依赖，并给下一步动作（stale → 重载窗口）。

`aiflow serve --check` 在运行中 server 代码指纹过期时退出 1（`--json` 可解析），并提示可先用 `aiflow` CLI 跑新代码；它**不替你重启** MCP。

绿色 runtime 的 `vault/` 不打包在 `runtime/app` 内；设置 `AIFLOW_VAULT_ROOT=/path/to/vault` 可让 playbook/state/handoff 默认使用它，避免每条命令都传 `--vault-root`。

**空 vault / 新机器**：runtime 内含 `vault_seed/`（12 角色 + 7 剧本）。运行 `./aiflow setup --seed-vault` 会把缺失的 roles/playbooks 复制到 `AIFLOW_VAULT_ROOT` 或工具侧 `vault/`；`conductor start/stage` 在缺失时也会自动补齐并写 warning。已有文件默认不覆盖，`--force` 才覆盖。

### 期望结果

- `--version` 输出版本号。
- `serve --check` 输出 `10 tool(s) exposed: brief/doctor/build/run/deploy/serial/debug/logs/collect/workflow`。
- `setup` 输出写入的 `~/.claude.json` 路径和 `aiflow` 条目；绿色运行时下命令应指向 `runtime/aiflow`（不是 `runtime/python/bin/aiflow`）。
- 再次 `serve --check` 仍为 10 tools。

然后**重启 CC / 重载窗口**；重启后 `/mcp` 应出现 `aiflow`。

---

## 5. 第一次接公司项目（重启后的第二个对话）

在**公司项目原目录**打开 VS Code + CC，对 CC 说：

> 用 aiflow 初始化这个项目，先做项目侦察。

底层会走：

```bash
aiflow brief
aiflow doctor
aiflow init .
aiflow project attach . --name <项目名> --company <公司名> \
  --industry linux --mode standard --docs-path <文档目录>
aiflow hooks refresh-policy --yes
```

**默认入口（P0）**：首次接入后直接跑

```bash
aiflow conductor start --intent onboard
```

它会一次完成 profile → brief/doctor/analyze → playbook → task/handoff/state/events，并输出
`vault/projects/<p>/handoffs/<task>/packet.md`。后续按 packet 走，不需要手工重复 brief/doctor/analyze。
其它意图：`--intent architecture|change|bug`；先看计划用 `--dry-run`。

- 绿色运行时下，如果 `aiflow` 不在 PATH，用绝对路径 `~/aiflow-green/runtime/aiflow`，或让 CC 用该路径。
- 项目目录保持 `git status` 干净；profile/记忆在工具侧。
- 新 attach 项目后建议重跑 `hooks refresh-policy --yes`。

---

## 6. 可选：绿色 RAG

前提：runtime 用当前 HEAD 重建过（含 `runtime add-rag`），并已把 RAG 外挂包 + 模型包拷到目标机。

```bash
cd ~/aiflow-green/runtime

./aiflow runtime add-rag \
  --from /path/to/aiflow-0.1.0-rag-addon-linux-x86_64-cp311-cpu.tar.gz \
  --model-from /path/to/aiflow-0.1.0-models-bge-m3.tar.gz \
  --yes

./aiflow runtime add-rag --status
./aiflow doctor          # rag_deps=ok / rag_model=ok
```

建索引 / 检索：

```bash
./aiflow rag status <profile>
./aiflow rag index <profile>
./aiflow rag index-datasheet <profile> --path <pdf或目录>
./aiflow rag search <profile> "uart 初始化"
./aiflow rag search-datasheet <profile> "SPI 时序 参数"
```

卸载：

```bash
./aiflow runtime add-rag --remove --yes            # 保留模型
./aiflow runtime add-rag --remove --yes --remove-model
```

**Windows（2026-11-30 PASS）**：使用含 F1/F2 修复的 runtime/addon 后，直接按上面的 `.\aiflow.cmd runtime add-rag` 执行即可（已验证 `doctor` OK、检索命中）。若使用旧包，可能看到 `Permission denied ... _yaml.cp311-win_amd64.pyd`（F1）或 `No module named 'overrides'`（F2）；临时兜底是用外部 `.venv` Python 指向该 runtime 执行同一安装器：

```powershell
$env:AIFLOW_DATA_DIR="<绝对路径>\aiflow-data"
.venv\Scripts\python.exe -m aiflow.cli runtime add-rag `
  --runtime <解压后的 runtime 目录> `
  --from <addon.tar.gz> --model-from <models.tar.gz> --yes
```

并确认 addon 的 `rag/wheels/` 含 `overrides-*.whl`。卸载同样可用外部 Python `--remove --yes`。详见 `docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md` §4.4/§4.5/§5。

注意：
- RAG 不在 10 个 MCP 工具里，是 **CLI-only**；CC 需要通过终端代跑，或你手动跑。
- datasheet RAG **不会自动查询**；每次需要显式 `search-datasheet`。
- `aiflow retrieve` 在代码检索无结果时会自动兜底用已建好的**代码 RAG** 索引。
- 模型路径：`runtime/app/data/models/bge-m3`，或 `AIFLOW_DATA_DIR/models/bge-m3`。
- 离线索引：`HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1`。

---

## 7. 卸载 / 换机器

```bash
# 移除 MCP 注册
./aiflow setup --uninstall-mcp

# 可选：移除全局 CC skills（如果装过）
./aiflow setup --uninstall-cc-skills

# 绿色运行时：直接删整个 runtime 目录即可（先确认没有在跑的服务）
# 公司数据清理见 docs/PLAYBOOK_NEW_COMPANY.md §4
```

绿色运行时不影响系统 Python/pip；删除运行时目录不会留下系统级残留。真正需要单独清理的是：
- `~/.claude.json` 的 aiflow 条目（`setup --uninstall-mcp`）；
- 可选安装的 `~/.claude/skills/aiflow-*`；
- 可选 `~/.aiflow/policy.global.yaml`；
- 工具侧数据（默认在 `runtime/app/data/`，或 `AIFLOW_DATA_DIR`）。

---

## 8. 故障排查

| 现象 | 处理 |
|---|---|
| `./aiflow: No such file` | 确认 cwd 是 **运行时根目录**，不是 `runtime/app` |
| `setup` 注册成 `python/bin/aiflow` | runtime 是旧包；用当前 HEAD 重建 runtime |
| `runtime add-rag` 不存在 | 同上，旧包不含 P4-10 CLI |
| MCP 没出现 | 重启 CC/重载窗口；再 `./aiflow serve --check` |
| `stale=True` | 代码/包变了；重启 CC/MCP |
| 公司电脑禁止运行未知二进制 | 先和 IT 确认；绿色运行时是自带 Python 的独立目录，不装系统服务 |
| RAG `rag_deps` 缺失 | 还没装外挂包；`runtime add-rag --status` 看状态 |
| RAG `rag_model` 缺失 | 装模型包，或设置 `AIFLOW_DATA_DIR` 指向已有 `models/bge-m3` |
| Windows `Permission denied ... _yaml.cp311-win_amd64.pyd` | 使用了无 F1 修复的旧 runtime；换新 runtime，或临时用外部 Python + `--runtime` 安装（见 §6 Windows 注意） |
| Windows `No module named 'overrides'` / `rag_deps` 缺 | 使用了无 F2 修复的旧 addon（72 wheels）；用修复后的构建器重建（应得 73 wheels），或临时补 `overrides` |
| Windows 乱码 | `chcp 65001`，`PYTHONIOENCODING=utf-8` |

---

## 9. 绿色 vs 非绿色（系统影响）

| | 绿色运行时 | `.venv` 路线 |
|---|---|---|
| 系统 Python | 不需要 | 需要 3.10+ |
| 依赖位置 | `runtime/pylib` | 工具目录 `.venv` |
| 系统 pip / pip.conf | 不碰 | 不碰 |
| 公司项目目录 | 零写入 | 零写入 |
| 全局写入 | `~/.claude.json`（setup）；可选 skills/policy | 同样 |
| 移动/拷贝 | 整个 runtime 目录拷走 | venv 有绝对路径，跨机器重装 |
| RAG 现状 | Linux + Windows PASS（F1/F2 已修） | 1.8GB 包已验证 |
| 卸载 | 删目录 + `setup --uninstall-mcp` | 删 `.venv`/工具目录 + 同样 |

**结论**：两者都不影响原系统；绿色更彻底、更适合无 Python/禁 venv 的公司机器。若现在就必须用 RAG，`.venv` 路线更成熟。

---

## 10. 相关文档

- `docs/PORTABLE_DISTRIBUTION.md` §2B（绿色运行时）
- `docs/PHASE4_P4-4_REPORT.md` / `docs/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`
- `docs/PHASE4_P4-10_REPORT.md`（RAG 外挂包）
- `docs/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`（Windows 实测：F1/F2 与修正步骤）
- `docs/PLAYBOOK_NEW_COMPANY.md` §1/§4
- `cc_skills/onboarding/SKILL.md`（CC 可直接读的安装检查表）

---

_最后更新：2026-11-30｜绿色自举；RAG 外挂 Linux + Windows PASS（F1/F2 已修复并复验）。_