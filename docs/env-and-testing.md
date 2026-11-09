> 📋 层级：L5 手册｜状态：✅ 当前有效｜必读：按需｜最后更新：2026-11-07

# 跨平台开发与测试避坑指南

> 本文记录 Windows 与 Linux 环境的差异，以及在真实硬件上测试 aiflow 时必须遵守的排障原则。防止后继者（或 AI）凭直觉瞎猜、走历史弯路。

## 1. 环境构建差异

| 维度 | Linux (Ubuntu) | Windows |
|---|---|---|
| Python / venv | 3.10，默认预装 `setuptools` | 3.12，**venv 不预装 `setuptools`**。需手动 `pip install setuptools wheel` 后 `pip install -e .` |
| 终端编码 | 默认 UTF-8 | PowerShell 默认 GBK。需 `chcp 65001` 并修改 `$PROFILE` 强制 UTF-8，否则中文全是问号 `???` |
| Git SSH | 默认读 `~/.ssh` | Git for Windows 自带的 ssh 可能把 `HOME` 解析成 `C:UsersPC`。需设置 `git config --global core.sshCommand "C:/Windows/System32/OpenSSH/ssh.exe"` |
| 源码编码 | 通常 UTF-8 | Keil 工程常见 GBK。`retrieve_context` 已使用 `core/textio.py` 严格回退（UTF-8→GBK→Latin-1），请勿硬编码 `encoding="utf-8"` |
| 打补丁 | 默认依赖 `git apply` | 若工程非 Git，`apply_patch` 会自动降级到 `core/text_patch.py`（纯 Python 文本替换）。**不要为了打补丁去强行 `git init`** |

## 2. 硬件与测试原则（严禁瞎猜）

1. **先看代码，再看现象**：串口 0 字节不代表物理线断了，可能是代码里根本没写启动打印，或者没烧录最新固件，或者单纯是终端打开太晚错过了。
2. **验证物理链路的标准**：烧录固件 → 手动复位 → 抓取串口。如果收到启动日志，说明物理链路 100% 正常。
3. **不要用假症状测试**：给 `--symptom` 传 `<SYMPTOM>` 这种占位符会导致 `analyze_crash` 产生幻觉，进而浪费 token。
4. **统一使用 `local_log` 验证**：若目标板静默运行（不主动发日志），优先在 PC 侧录制串口交互过程保存为 `.log`，用 `aiflow start ... --log-file xxx.log` 跑分析闭环。

## 3. 接入 Claude Code (CC) 避坑

- **CC 的破坏欲**：CC 默认会满世界 `grep` 或查网页，产生巨量 token 消耗。
- **强制约束**：必须在项目根目录放置 `CLAUDE.md`，明文禁止 CC 自行查找代码，强制其调用 `aiflow` 的 `start_workflow` 工具。
- **模型配置**：CC Switch 映射中，**必须取消勾选所有「声明支持 1M」**，并在 JSON 中加入 `"CLAUDE_CODE_MAX_CONTEXT_TOKENS": "1000000"`，否则 CC 会狂报 `unrecognized_model` 或截断上下文。

## 4. RAG 模型离线化规范（换电脑必读）

aiflow 的 RAG 功能依赖 `bge-m3` 模型（约 2.2GB）。为避免在客户内网或新电脑上浪费大量时间下载，必须遵循以下离线规范：

1. **离线模型目录**：aiflow 会优先加载 `~/.aiflow/models/bge-m3`。如果该目录存在，将强制离线运行（设置 `HF_HUB_OFFLINE=1`），不再尝试联网。
2. **新电脑部署方案**：
   - 在老电脑上，模型下载后存放于 HuggingFace 的默认缓存目录（`~/.cache/huggingface/hub/models--BAAI--bge-m3`）。
   - 换电脑时，直接将这个缓存目录（或手动使用 `snapshot_download` 下载的实体目录）拷贝到新电脑的 `~/.aiflow/models/bge-m3` 即可秒开。
3. **国内镜像加速**：如果必须首次下载，执行前请务必设置 `export HF_ENDPOINT=https://hf-mirror.com`。
