# 便携分发与离线包

> 层级：L2 操作｜状态：🚧 设计基线｜最后更新：2026-11-24
> 上位：`docs/PRODUCT_MODEL.md`、`docs/PLAYBOOK_NEW_COMPANY.md`。
> 目标：**用户在任意公司电脑上，用本体包 + 对应平台配件包，不联网也能装好；不污染系统；可一键卸载。**

---

## 1. 现实约束（先说实话）

- Python venv **不能直接跨机器/跨路径复制**：里面有绝对路径；Windows/Linux 原生库也不同。
- RAG（torch/sentence-transformers/lancedb）体积约 2-4GB；模型 bge-m3 另算。
- Windows 和 Linux 的 wheels 平台相关，必须各打一份。
- 真正“完全不 pip”需要内嵌 Python 运行时（python-build-standalone / Windows embeddable）；这是第二阶段，不是第一步。
- **现状**：仓库已有 `scripts/pack_offline.sh`（RAG wheels + bge-m3，输出 `aiflow_offline_*/`）和 `scripts/pack_wheels.sh`（core/retrieval/graph，输出 `wheels/`）。两者布局不一致，C3 必须统一为一个 bundle 脚本；在那之前不要同时宣传两套离线流程。

---

## 2. 两层方案

### A. 离线 wheels + 本地 venv（先做，推荐）
- 组件：本体源码 + `wheels/`（平台相关）+ 安装脚本。
- 安装：`install.sh --offline` / `install.ps1 -Offline`（待实现）。
- 特点：仍会 pip，但**只装进工具目录的 `.venv`**，无网络、不碰系统 pip/配置。
- 适合：公司电脑有 Python 3.10+、无外网；体积可控。

### B. 内嵌 Python（后做，极致）
- 组件：python-build-standalone（Linux）/ Windows embeddable + site-packages + 启动脚本。
- 特点：不依赖系统 Python、完全不 pip；体积更大；原生库/torch 需逐项验证。
- 适合：公司电脑没有 Python/不允许装 Python；作为“绿色版”变体。

---

## 3. 三包模型（用户实际操作）

| 包 | 内容 | 大小 | 放置 |
|---|---|---|---|
| **本体包** | 源码（含 docs/templates/scripts）、版本文件、安装/卸载脚本 | 小 | GitHub/Gitee/U 盘/云盘 |
| **Windows 配件包** | Windows wheels；可选内嵌 Python；可选 RAG wheels + bge-m3 | 中/大 | U 盘/云盘/在线 |
| **Linux 配件包** | Linux wheels；可选内嵌 Python；可选 RAG wheels + bge-m3 | 中/大 | U 盘/云盘/在线 |

RAG 可作为**第三层可选包**：`aiflow-rag-win-x64` / `aiflow-rag-linux-x64`，与 core 配件分开。

---

## 4. 构建脚本（待新增）

### 4.1 `scripts/bundle_core.sh` / `bundle_core.ps1`
- 前置：干净工作区、`pytest -q` 通过。
- 收集：源码（可含 `.git` 或版本文件）、docs、profiles/templates、skills、install/uninstall 脚本。
- 输出：`dist/aiflow-<version>-<os>-<arch>.tar.gz|zip` + SHA256。
- 不包含：`data/`、`.venv`、公司 profile、日志、密钥。

### 4.2 `scripts/bundle_wheels.sh` / `bundle_wheels.ps1`
- 在**对应平台**创建干净 venv，安装目标 extras；
- `pip download` 全部依赖（含 pip/setuptools/wheel）到 `dist/wheels-<os>-<pyver>/`；
- 校验：在临时目录用 `--no-index --find-links` 安装，跑 `aiflow --version` / `serve --check` / 子集测试；
- 输出配件包 + SHA256。
- RAG 包单独：`--with-rag`；模型 `bge-m3` 一并打包或首次联网下载（二选一，文档写明）。

### 4.3 `scripts/pack_wheels.sh`（现有）改造
- 目前只覆盖 core/retrieval/graph；加 `--with-rag` 与平台/版本元数据；
- Windows 对应脚本 `pack_wheels.ps1` 待补。

### 4.4 `scripts/uninstall.sh` / `uninstall.ps1`（待新增）
- 默认 dry-run；
- 移除 `~/.claude.json` 中 aiflow MCP 条目；
- 可选删除工具目录（需 `--yes`）；
- 不碰公司项目；
- 提醒 `aiflow clean` / `company purge` 清数据。

---

## 5. 安装流程（新公司）

1. 解压本体包到工具目录（不放进公司项目）。
2. 解压对应平台配件包到 `aiflow/wheels/`（或脚本指定路径）。
3. 运行 `install.sh --offline` / `install.ps1 -Offline`。
4. `aiflow setup`（+ 可选 `--install-cc-skills`）。
5. `aiflow serve --check`；重启 CC。
6. 打开公司项目 → 第二个对话懒初始化。

---

## 6. 不污染系统的约束

- 所有依赖装进 `<aiflow>/.venv`；
- `PIP_CACHE_DIR` 指向工具目录，`PIP_NO_CACHE_DIR=1` 可选；
- 不写 `pip.conf`、`~/.bashrc`、公司项目 `.gitignore`；
- 唯一全局写入：`~/.claude.json` 的 MCP 条目（可 uninstall 移除）；
- `data/` 工具侧；`company purge` 可清公司数据；
- 构建/运行产物在 profile 指定的工具侧 `build_dir`。

---

## 7. 镜像与下载

- 不在脚本里偷偷测速/切换；用显式优先级：
  - `PIP_INDEX_URL` 环境变量优先；
  - 否则默认镜像（当前华为云）；
  - 失败时打印备用镜像列表，让用户/CC 选。
- RAG 模型：`HF_ENDPOINT` / ModelScope 可配置；默认 hf-mirror。
- 公司网络策略可能禁止外网；离线包是第一选择。

---

## 8. 验收

- [ ] 断网机器：本体 + 配件包 → 安装成功 → `aiflow serve --check` → 10 tools。
- [ ] `git status` 在公司项目为空。
- [ ] `~/.config/pip/pip.conf` mtime 未变。
- [ ] uninstall 后 `~/.claude.json` 无 aiflow 条目；工具目录可选删除。
- [ ] Windows 与 Linux 各跑一次；RAG 包可选。
- [ ] 包内含 SHA256、版本号、平台/Python 版本。