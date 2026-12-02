# Phase 4 P4-4 Windows 绿色运行时验收记录

> 层级：L2 记录｜状态：✅ 修复后重跑 PASS（11.3 #1~#7）；35e41de 最终重建快速验证通过｜日期：2026-11-28
> 上位：`docs/WINDOWS_ACCEPTANCE.md` §11、`docs/PHASE4_P4-4_REPORT.md`、`docs/DECISIONS.md` ADR-076
> 结论：初跑（HEAD `4233a4b`）11.3 #2 FAIL（`pywintypes`）；修复后（HEAD `3f432f7`）重跑 **PASS**，详见 §9；`35e41de` 最终重建快速验证见 §9.1。
> §1~§7 保留初跑现场；修复与重跑见 §8/§9。未写公司项目。

---

## 1. 结论

- 初跑 HEAD：`4233a4bf413eae129f522074448f4e5b49573cc9`（`docs: P4-4 Windows 绿色运行时验收清单`）；修复后重跑 HEAD `3f432f7`，见 §9。
- 11.2 构建：PASS。产出 `aiflow-0.1.0-runtime-windows-x86_64-cp311.tar.gz`（70,073,743 B）+ `.sha256`；构建 smoke `aiflow 0.1.0`。
- 11.3 验收：#1、#3、#4、#5、#6 通过；**#2 FAIL**；#7 的 #1 通过、#2 同 #2 失败。
- 根因：`pip install --target pylib` 安装了 `pywin32`，但 `pywin32.pth` 在 `PYTHONPATH` 下不会被处理，`pylib\win32\lib\pywintypes.py` 不在 `sys.path`；Windows 上 `mcp` 导入链触发 `ModuleNotFoundError: No module named 'pywintypes'`。
- 诊断性验证（非验收）：把 `pylib\win32;pylib\win32\lib` 加入 `PYTHONPATH` 后，`serve --check` 能输出 **10 tools**，说明包内其余部分正常，问题集中在 pywin32 的路径装配。

## 2. 环境与构建

### 2.1 环境

- Windows 10 Pro 10.0.19045。
- 构建机 Python 3.12.10（仅用于跑 bundler）；目标运行时为包内 Python 3.11.18。
- 目标机验收时 `PATH=C:\Windows\System32;C:\Windows`，`where python` 返回找不到（`where_exit=1`），证明未使用系统 Python 运行 aiflow。

### 2.2 网络与资产

- `github.com:443` 直连失败：两次默认构建分别报 `Remote end closed connection without response` 与 `WinError 10060`。
- 按 `WINDOWS_ACCEPTANCE.md` §11.2 的慢网兜底，改为手动下载资产 + `--asset-file`。
- 资产：`cpython-3.11.18+20261124-x86_64-pc-windows-msvc-install_only.tar.gz`，49,096,635 B。
- 来源：`https://mirror.nju.edu.cn/github-release/astral-sh/python-build-standalone/LatestRelease/`。
- SHA256：`3e4a35e3c238e5090d36bf95c041d9052bc82d6e298cb912ba7f70f6c66cf81a`，与 GitHub API `digest` 及镜像 `SHA256SUMS` **双重一致**。

### 2.3 构建命令与产物

```powershell
python scripts\bundle_runtime.py --out dist --os windows `
  --asset-file "E:\aiflow\tmp\p44\cpython-3.11.18+20261124-x86_64-pc-windows-msvc-install_only.tar.gz"
```

```text
dist\aiflow-0.1.0-runtime-windows-x86_64-cp311.tar.gz       70,073,743 B
dist\aiflow-0.1.0-runtime-windows-x86_64-cp311.tar.gz.sha256
sha256 = 1d17426debc7427c72026fb28d07a60865448fcf2d40948f6906eef50cbf29ff
```

构建输出末尾（节选）：

```json
{"ok": true, "aiflow_version": "0.1.0", "python_version": "3.11",
 "os": "windows", "arch": "x86_64", "dry_run": false,
 "manifest": {
   "copied_files": 469,
   "requirements": ["pyyaml>=6.0", "mcp>=2.3,<3", "pyserial>=3.5"],
   "launcher": "aiflow.cmd",
   "archive_sha256": "1d17426debc7427c72026fb28d07a60865448fcf2d40948f6906eef50cbf29ff",
   "smoke": "aiflow 0.1.0"}}
```

`RUNTIME.json` 字段：`os=windows`、`python_version=3.11`、`launcher=aiflow.cmd`、`requirements` 3 项，均符合预期。

## 3. 11.3 验收证据

解压目录（短路径）：

```text
C:\Users\PC\AppData\Local\Temp\aiflow-p44-20261128-1501\runtime
```

| # | 结果 | 证据 |
|---|---|---|
| 1 | PASS | `aiflow.cmd --version` → `aiflow 0.1.0`，exit 0 |
| 2 | **FAIL** | `ModuleNotFoundError: No module named 'pywintypes'`，exit 1 |
| 3 | PASS（字面） | 空目录 `brief` 正常返回 verified/inferred/unknown，exit 0；但 `Root` 为 `...\runtime`，不是空目录（见 §5） |
| 4 | PASS | `RUNTIME.json` 的 `os`/`launcher`/`requirements` 正确 |
| 5 | PASS | `python\python.exe` 存在；`pylib\yaml`、`pylib\mcp`、`pylib\serial` 均存在 |
| 6 | PASS | `git status --porcelain` 为空；`dist/` 被忽略 |
| 7 | **FAIL** | 含空格/中文路径下 #1 通过、#2 同样报 `pywintypes` |

### 3.1 #2 完整报错（节选）

```text
Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  ...
  File "...\runtime\app\aiflow\cli.py", line 783, in _cmd_serve
    from aiflow import mcp_server
  File "...\runtime\app\aiflow\mcp_server.py", line 17, in <module>
    from mcp.server.mcpserver import MCPServer
  ...
  File "...\runtime\pylib\mcp\server\stdio.py", line 27, in <module>
    from mcp.os.win32.utilities import rebind_std_handle_to_fd
  File "...\runtime\pylib\mcp\os\win32\utilities.py", line 22, in <module>
    import pywintypes
ModuleNotFoundError: No module named 'pywintypes'
```

### 3.2 #7 中文/空格路径

解压目录：

```text
C:\Users\PC\AppData\Local\Temp\aiflow-p44 绿色 空格-20261128-1501\runtime
```

- `aiflow.cmd --version` → `aiflow 0.1.0`（说明 `%ROOT%` 引号处理正确）。
- `aiflow.cmd serve --check` → 与 #2 相同的 `pywintypes` 报错。

## 4. 根因

1. `aiflow/tools/portable_runtime.py:203-216` 的 `install_deps` 使用：

   ```text
   python -m pip install --target <runtime>\pylib pyyaml mcp pyserial
   ```

2. Windows 上 `mcp` 依赖 `pywin32`；本次确实装入了 `pywin32-312`，文件包括
   `pylib\pywin32.pth`、`pylib\win32\`、`pylib\win32\lib\pywintypes.py`、`pylib\pywin32_system32\pywintypes311.dll`。
3. `pywin32.pth` 的内容依赖 Python 的 site 机制处理（追加 `win32`、`win32\lib`，并 `import pywin32_bootstrap`）。
   `aiflow.cmd` 只是把 `pylib` 放进 `PYTHONPATH`，**`.pth` 不会被处理**，所以 `pywintypes` 不在 `sys.path`。
4. `aiflow serve --check` → `aiflow.mcp_server` → `mcp.server.mcpserver` → `mcp.server.stdio` →
   `mcp.os.win32.utilities` → `import pywintypes`，在 Windows 上必然失败。
5. 构建 smoke 只执行 `aiflow.cmd --version`，不导入 `mcp`，因此没有暴露该问题。

**诊断性验证（不是验收通过）**：在启动前额外设置

```text
PYTHONPATH=<runtime>\pylib\win32;<runtime>\pylib\win32\lib
```

`serve --check` 输出：

```text
aiflow serve --check OK: 10 tool(s) exposed: ['brief', 'doctor', 'build', 'run', 'deploy', 'serial', 'debug', 'logs', 'collect', 'workflow']; running_server none; current_fingerprint=4f257420e1720a35
```

这证明 10 工具本身可加载；当前缺的是 pywin32 路径装配，而不是 mcp/core 依赖损坏。

## 5. 其它观察

- **`stale=False` 未出现**：HEAD 的 `_cmd_serve` 只在存在 `running_server` 状态时输出 `stale=...`；当前 `running_server none`，输出只有 `current_fingerprint=...`。`WINDOWS_ACCEPTANCE.md` 11.3 #2 期望的 `stale=False` 与当前实现不一致。
- **`brief` 的 Root 被 launcher 改为 runtime**：`aiflow/tools/portable_runtime.py:226` 的启动器先 `cd /d "%ROOT%"`；从空目录调用 `brief` 时实际检查的是 runtime 目录。11.3 #3 只要求“正常返回不崩溃”，故按字面 PASS，但“在空目录”的意图未真正满足。
- **本机 `NoDefaultCurrentDirectoryInExePath=1`**：cmd 不隐式搜索当前目录，裸 `aiflow.cmd` 报“不是内部或外部命令”，`.\aiflow.cmd` 正常。验收会话中清除该变量后裸命令正常；这是环境变量行为，不是包缺陷。
- **真实配置未变**：`C:\Users\PC\.claude.json` 验收前后 SHA256 均为 `21628de2e7652c122c7e997b72b3d31a6b28caa982d59330d0b8bdc8c1ced2c1`。
- **仓库未改**：本轮只新增本文档并回填状态；未修改任何脚本；`git status --porcelain` 在构建/运行后为空。

## 6. 现场保留

```text
C:\Users\PC\AppData\Local\Temp\aiflow-p44-20261128-1501
C:\Users\PC\AppData\Local\Temp\aiflow-p44 绿色 空格-20261128-1501
E:\aiflow\tmp\p44\cpython-3.11.18+20261124-x86_64-pc-windows-msvc-install_only.tar.gz
E:\aiflow\p44_build3.log
```

## 7. 待决定（交给 Linux CC / 指挥官）

按验收文档“不要改脚本/项目来让它过”的要求，本轮**未实施修复**。可选方向：

1. 在 `install_deps` 安装后处理 pywin32 的 `.pth` 语义（如用 `site.addsitedir` 暴露 `pylib`，或在打包时执行 pywin32 postinstall）。
2. 在 `write_launcher` 的 Windows 分支把 `%ROOT%pylib\win32;%ROOT%pylib\win32\lib` 追加到 `PYTHONPATH`。
3. 评估启动器是否还需要 `cd /d "%ROOT%"`；它会让 `brief` 等默认 cwd 的命令指向 runtime 而非用户项目。

修复后必须重新跑完整 11.3 #1~#7，尤其是 #2 的 10 tools 与 #7 的中文/空格路径。

---

## 8. 后续修复（2026-11-28，Linux 侧）

已按 §7 方向 2 + 方向 3 实施，**已于 2026-11-28 在 Windows 重跑通过**（见 §9）：

- Windows launcher：`PYTHONPATH` 追加 `pylib\win32`、`pylib\win32\lib`；`PATH` 前置 `pylib\pywin32_system32`。
- 两平台 launcher：去掉 `cd` / `cd /d`，改用 `python -P -m aiflow.cli`，保留 cwd（`brief`/profile 按 cwd 解析项目）并防同名包遮蔽。
- 契约测试：新增 Windows launcher 路径断言；Linux 断言 `-P` 且无 `cd`；全量 **1649 passed + 1 skipped**。
- Linux 复验（现有 runtime 包）：`--version`、`serve --check` 10 工具、`brief` 根目录为调用者 cwd、cwd 同名包不遮蔽。
- Windows 重建与 #1~#7 重跑结果见 §9。

---

## 9. 修复后 Windows 重跑（2026-11-28，PASS）

- HEAD：`3f432f7959d66ec3d539b317b4c1acc811af4843`。
- 重建：`dist\aiflow-0.1.0-runtime-windows-x86_64-cp311.tar.gz`，70,078,723 B，sha256 `d9e8a80dab5069bc63a01c825d697fed3417bd10bf04e2a34927f0885d4ef51c`；smoke `aiflow 0.1.0`。
- 11.3 #1~#7 全过：
  - `aiflow.cmd --version` → `aiflow 0.1.0`。
  - `aiflow.cmd serve --check` → 10 tools（`running_server none; current_fingerprint=4e60a7955fa3224c`）。
  - 空目录 `brief` → Root 为调用者 cwd；中文/空格路径下 #1/#2 同样通过。
  - `where python` 在 `PATH=C:\Windows\System32;C:\Windows` 下找不到；真实 `~/.claude.json` sha256 未变；`git status` 干净。
- 定向契约测试：`tests/contract/test_portable_runtime.py` → **7 passed + 1 skipped**（from-runtime 全流程测试依赖 POSIX shebang 假 python，在 Windows skip；Windows launcher 由 `test_windows_launcher_has_pywin32_paths` 覆盖）。
- 完整 Windows `pytest -q`：**1599 passed + 51 skipped，0 failed**（2026-11-28，HEAD `3f432f7` + Windows 可移植性修复）；基线以 `docs/STATUS.md` §3 为准。
- 一并修复的 Windows 可移植性项：docs CLI 用临时模板、role guard 用临时 vault、fanout/memory 输出 POSIX 相对路径、hooks allowed_glob 用临时路径、test-runner 兼容无 `resource` / `.txt` 不再当可执行、qmake fake 用 `.cmd`。
- **教训**：Linux 全量绿不代表 Windows 可运行；本次 Windows 首跑 16 failed。后续新增/修改测试必须双平台跑，见 `docs/environment.md` §5.5。

### 9.1 最终重建（HEAD 35e41de，2026-11-28）

- 为把 test_runner Windows 修复（`35e41de`）打进绿色包，重新下载资产（南大镜像，49,096,635 B，sha256 `3e4a35e3…`，与官方一致）并重建。
- 新包：70,084,271 B，sha256 `881533156feada27e0c1c00c79f35b9cf856f34378d682a4570a1f65007f348b`；smoke `aiflow 0.1.0`。
- 快速验证：`aiflow.cmd --version` → `aiflow 0.1.0`；`aiflow.cmd serve --check` → 10 tools（`current_fingerprint=65681336d1acb5a6`）；收窄 PATH 下 `where python` 找不到。
- 包内 `test_runner` 已含 Windows 分支：`.cmd/.bat` → `cmd /c`，`.exe` 直接执行，`.sh` 明确拒绝。
- 全量 `pytest -q`：**1600 passed + 51 skipped, 0 failed**；7 条 warning 为 Python 3.14 `tarfile` DeprecationWarning，不影响结果。
- 真实 `~/.claude.json` sha256 未变；未改代码/脚本；未 push。
- 注：完整 11.3 #1~#7 于 `3f432f7` 执行；本次 `35e41de` 为快速验证（launcher 未变）。

---

_最后更新：2026-11-28｜初跑 FAIL（pywintypes）；3f432f7 重建重跑 11.3 PASS；35e41de 最终重建快速验证通过；Windows 全量 1600 passed + 51 skipped。_