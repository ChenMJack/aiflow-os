# Windows 支持与验收（当前）

> 层级：L2 操作｜状态：✅ 已验收（2026-11-30），后续改动待复跑｜最后更新：2026-12-02
> 本文合并旧 `docs/archive/windows-legacy/WINDOWS_ACCEPTANCE.md`、`docs/archive/windows-legacy/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`、`docs/archive/windows-legacy/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md` 的当前结论；完整历史日志在 `docs/archive/windows-legacy/`。
> 基线数字以 `docs/STATUS.md` §3 为准；本文不重复维护测试计数。

---

## 1. 当前结论

- **绿色纯净版**：P4-4 Windows 重建包通过（10 工具、中文/空格路径）；P4-10 Windows 实机验收 PASS。
- **RAG 外挂包**：Windows 实机安装 → 索引 → 检索 → 卸载 PASS（106 页/164 块/1024 维，6/6 检索命中）。
- **已修缺陷**：
  - F1：绿色启动器因模块级 yaml 导入锁住 `pylib\yaml\_yaml.cp311-win_amd64.pyd` → 相关入口改惰性 yaml。
  - F2：Windows 本机构建 addon 漏 `overrides` marker 依赖 → 构建器按目标 Python 3.11 做 marker 闭包补齐（73 wheels）。
  - F3：既有测试 120s 超时 → 空闲主机复跑消除（不是代码回归）。
- **待补**：自 P5-1 / P0 / defaults / 文档改动后，Windows 全量测试尚未复跑；完成声明前必须补测或明确标注未测。

---

## 2. 前提

- Windows 10/11 x64；PowerShell 5+；解压后的 runtime 目录可写。
- 不要求系统 Python；绿色纯净版自带 Python 3.11。
- 路径允许中文/空格（已验收）。

---

## 3. 快速验收

```powershell
# 解压后，在 runtime 根目录
.\aiflow.cmd --version
.\aiflow.cmd serve --check          # 10 tools + stale
.\aiflow.cmd setup --dry-run        # MCP 注册预演
.\aiflow.cmd setup                  # 写 ~/.claude.json
```

RAG（可选）：

```powershell
.\aiflow.cmd runtime add-rag --from .\aiflow-rag-addon-windows-x86_64-cp311-cpu.tar.gz
.\aiflow.cmd doctor
```

测试：

```powershell
.\scripts\test.ps1 full              # 全量；日常 fast
```

---

## 3.1 一条命令验收（脚本）

`scripts/accept_windows.ps1` 使用隔离的 `USERPROFILE`/`HOME`，覆盖安装→`serve --check`（10 tools）→卸载：

```powershell
git status --porcelain          # 必须为空
git pull --ff-only
git log --oneline -3            # 记下 HEAD
# 绿色纯净版开发运行时：解压发布包/构建到 .\runtime（含 python\python.exe）
.\scripts\test.ps1 full
.\scripts\accept_windows.ps1    # 成功输出 RESULT: PASS
```

无网/只验安装/RAG：

```powershell
.\scripts\accept_windows.ps1 -WheelsDir C:\path\to\wheels
.\scripts\accept_windows.ps1 -SkipTests
.\scripts\accept_windows.ps1 -WithRag -TorchVersion 2.14.1
```

## 3.2 给 Windows CC 的直接提示词

```text
在 Windows 仓库打开 CC。先读 docs/READING_MAP.md、docs/STATUS.md §0/§3、docs/WINDOWS.md。
执行：
1. chcp 65001; $env:PYTHONIOENCODING="utf-8"
2. git status --porcelain（必须为空）→ git pull --ff-only → 记下 HEAD
3. 准备 .\runtime 绿色纯净版开发运行时（解压发布包或构建）
4. .\scripts\test.ps1 full（无 FAIL 即可；bash 测试会 skip）
5. .\scripts\accept_windows.ps1（RAG：先放 data\models\bge-m3，再加 -WithRag -TorchVersion <ver>）
6. 把 HEAD、pytest 汇总行、RESULT/失败步骤和完整报错贴回来。
约束：不要改脚本、不改公司项目、不写真实 %USERPROFILE%\.claude.json；不 push；失败先报告。
```

---

## 4. Windows 特有注意

- 启动器使用 `-P`（不把当前目录加入 `sys.path`），并设置 pywin32 路径；不要手工 `cd` 到 `app/` 再启动。
- 绿色纯净版/`pylib` 下的 `.pyd` 文件在运行中可能被锁；安装/升级 addon 前先停止正在运行的 aiflow/MCP。
- 后台进程用 pid 文件；`aiflow ui`（未来）需要 `ui status/stop`，不要依赖 Windows 服务。
- 测试脚本支持 `.cmd`/`.bat`/`.exe`；`.sh` 在 Windows 上拒绝执行（跨平台门）。
- 跨平台代码要求见 `CLAUDE.md` §0：`pathlib`、`subprocess` 列表、`shell=False`、避免 POSIX-only、注意 CRLF/编码/权限/后台进程。

---

## 5. 故障排查

| 症状 | 常见原因 | 处理 |
|---|---|---|
| `PermissionError` 锁 `_yaml.*.pyd` | 运行中的进程仍加载 yaml | 停 MCP/CC，重开；确认入口惰性导入 |
| addon 安装后 `doctor` 缺依赖 | 构建机 marker 漏目标 Python | 用目标 3.11 重新构建 addon；检查 wheels 数 |
| 路径含中文/空格失败 | 启动器 `cd`/引号问题 | 使用 `aiflow.cmd`；不要手工拼路径 |
| 测试超时 | 主机满载/进程创建慢 | 空闲主机复跑，先排除环境 |

---

## 6. 历史

- 完整验收记录：`docs/archive/windows-legacy/WINDOWS_ACCEPTANCE.md`、`docs/archive/windows-legacy/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`、`docs/archive/windows-legacy/PHASE4_P4-10_WINDOWS_ACCEPTANCE.md`。
- 当前测试基线：`docs/STATUS.md` §3。

---

_最后更新：2026-12-02｜合并当前结论；历史日志在 archive。_