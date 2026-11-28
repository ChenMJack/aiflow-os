# Phase 4 P4-4 报告：绿色 Python 运行时（Linux / Windows）

> 层级：L2 报告｜状态：✅ Linux 实现/验收；⚠️ Windows 构建 PASS、运行验收 FAIL（pywintypes）｜日期：2026-11-28
> 上位：`docs/PHASE4_BACKLOG.md` P4-4、`docs/DECISIONS.md` ADR-076、`docs/STATUS.md` §1/§5/§7
> 边界：构建机联网下载；目标机可无系统 Python；只含 core，不含 RAG/models。

---

## 1. 结论

- 新增 `scripts/bundle_runtime.sh`（底层 `aiflow/tools/portable_runtime.py`）。
- 产物：`aiflow-<ver>-runtime-linux-x86_64-cp311.tar.gz`（48MB）+ `.sha256`；解压 154MB。
- 目标机解压后直接 `./runtime/aiflow ...`；不依赖系统 Python、不需要 pip。
- Linux 实测：Python 3.11.18；`aiflow 0.1.0`；`aiflow serve --check` → **10 tools**；`TOOL_ROOT` 指向 runtime/app。
- 新增 8 条契约测试；全量 **1649 passed + 1 skipped**（2026-11-28 修复后）。
- Windows 构建 PASS（2026-11-28，HEAD `4233a4b`）；但 11.3 `serve --check` 因 `pywintypes` 缺失 FAIL，详见 `docs/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`。

## 2. 使用

```bash
# 构建（联网）
scripts/bundle_runtime.sh --out dist

# 慢网/离线构建：先下载 install_only_stripped.tar.gz，再
scripts/bundle_runtime.sh --out dist --asset-file /path/to/cpython-...tar.gz

# 目标机
tar -xzf aiflow-0.1.0-runtime-linux-x86_64-cp311.tar.gz
./runtime/aiflow --version
./runtime/aiflow serve --check
```

- `--from-runtime DIR`：复用已有 runtime 目录（测试/二次打包）。
- `--dry-run`：只打印选中的资产，不下载。
- `--skip-smoke`：跳过构建后自检（不推荐）。

## 3. 结构

```text
runtime/
  python/      python-build-standalone 3.11.18
  app/         aiflow 源码（docs/schema、cc_skills、packs、skills）
  pylib/       core 依赖（pyyaml/mcp/pyserial + 传递依赖）
  aiflow       启动器（不 cd；-P；PYTHONPATH=app:pylib）
  RUNTIME.json 版本/资产/sha256/依赖/归档路径
```

- app 复制排除 `data/dist/wheels/vault/__pycache__`。
- core 依赖由构建机 pip 安装到 `pylib/`；目标机无需 pip。
- RAG/models 不在本体；仍走独立配件包。

## 4. 安全

- 下载资产校验 GitHub `sha256` digest；不匹配删除。
- 解压拒绝绝对路径、越界 `..`、越界软链；允许档案内相对 `..`（terminfo 等）。
- 启动器用 `-P` 防止 cwd 的 `aiflow` 包遮蔽，同时不改变调用者 cwd（`brief`/profile 按 cwd 解析项目）；`PYTHONPATH` 覆盖而非追加，避免空段把 cwd 带回 `sys.path`。
- `_get_version` 在非安装源码树上回退读 `VERSION`。

## 5. 验证

`tests/contract/test_portable_runtime.py`（8 条）：

- Linux stripped / Windows 资产选择；缺版本拒绝。
- 解压拒绝 `../`、绝对路径、越界链接；允许档案内相对链接。
- app 复制排除 data/dist/wheels/vault/__pycache__。
- launcher（`-P`、不 `cd`；Windows 含 pywin32 路径）/ manifest。
- dry-run 不下载；from-runtime 全流程产出 tar + sha256。

全量：`pytest -q` → **1649 passed + 1 skipped**（2026-11-28，修复后）。

真实构建（Linux）：

- python-build-standalone 3.11.18 `install_only_stripped`；asset sha256 `d873f435…` 校验通过。
- 457 个源码文件；core 依赖安装成功。
- 归档 `/tmp/aiflow-runtime-dist/aiflow-0.1.0-runtime-linux-x86_64-cp311.tar.gz`；sha256 `95944a0f…`。
- 解压后 `env -i HOME=... ./aiflow --version` → `aiflow 0.1.0`。
- `env -i ... ./aiflow serve --check` → 10 tools；`running_server none`。
- `TOOL_ROOT=/tmp/.../runtime/app`，`DATA_DIR=.../runtime/app/data`。

## 6. 残余与后续

- **Windows 运行验收未通过（2026-11-28）**：构建与 `--version` PASS；`serve --check` 因 pywin32 的 `.pth` 在 `PYTHONPATH` 下不生效而报 `No module named 'pywintypes'`。详见 `docs/PHASE4_P4-4_WINDOWS_ACCEPTANCE.md`。
- **Windows pywin32/cwd 修复（2026-11-28）**：Windows launcher 追加 `pylib\win32`、`pylib\win32\lib` 到 `PYTHONPATH`，`pylib\pywin32_system32` 到 `PATH`；两平台去掉 `cd`、改用 `python -P`。Linux 用现有 runtime 包复验：10 工具、`brief` 根目录为调用者 cwd、cwd 同名包不遮蔽；全量 1649 passed + 1 skipped。待 Windows 重建后重跑 11.3 #1~#7。
- **glibc 兼容性**：python-build-standalone 目标机需兼容构建产物的 glibc；老系统需另选 asset。
- **构建机联网**：默认从 GitHub + PyPI 下载；慢网用 `--asset-file`，依赖仍来自 PyPI。
- **不含 RAG/torch/models**；需要时另做 runtime-RAG 包。
- **GitHub 下载慢**：本次 30MB 资产约 57KB/s，使用断点续传 + `--asset-file` 完成。

---

_最后更新：2026-11-28｜P4-4 Linux 运行时实现/验收完成；Windows 构建 PASS、运行验收 FAIL（pywintypes）；pywin32/cwd 修复已实现（Linux 复验通过），待 Windows 重跑；未修改公司项目。_