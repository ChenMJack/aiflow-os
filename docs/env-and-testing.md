> 📋 层级：L5 手册｜状态：✅ 当前有效｜必读：按需｜最后更新：2026-11-11

# 跨平台开发与测试避坑指南

> 本文记录 Windows 与 Linux 环境的差异，以及在真实硬件上测试 aiflow 时必须遵守的排障原则。防止后继者（或 AI）凭直觉瞎猜。

## 1. 环境构建与操作差异

| 维度 | Linux (Ubuntu) | Windows |
|---|---|---|
| Python / venv | 3.10，默认预装 `setuptools` | 3.12，**venv 不预装 `setuptools`**。需手动装。 |
| 终端编码 | 默认 UTF-8 | PowerShell 默认 GBK。**必须 `chcp 65001`**，否则中文全是 `???` 或导致 `ModuleNotFoundError` 假象。 |
| **pip 更新冲突** | 无特殊 | **如果在 CC 后台运行 aiflow 时执行 `pip install -e .`，会报 `WinError 32`（文件被占用）。必须先退出 CC 再更新。** |
| 源码编码 | 通常 UTF-8 | Keil 工程常见 GBK。`core/textio.py` 已做严格回退，**禁止在代码里硬编码 `encoding="utf-8"`**。 |
| 打补丁 | 默认依赖 `git apply` | 若工程非 Git，`apply_patch` 自动降级到 `core/text_patch.py`。**不要为了打补丁去强行 `git init`**。 |

## 2. 全新机器一键部署实战（阶段 15/16 新坑）

1. **pip 大包下载提速**：
   - 默认的清华源常常无法下载 `torch` / `lancedb` 等大包。`install.ps1` 已默认切换为**华为云镜像**（实测满速 10MB/s+）。
2. **bge-m3 大模型极速下载**：
   - 工具已内置 `modelscope`，优先从阿里云内网拉取模型，**严禁在 Windows 下依赖 HuggingFace 直连**。
   - 如果模型损坏（如缺少 `model_type` 字段），删除 `data/models/bge-m3` 目录重跑即可自动修复。
3. **JLink 弹窗与 Device 强制匹配问题**：
   - Keil 工程里的芯片全名（如 `HC32L110C4UA`）JLink 独立版通常不认，会强制拉起 GUI 弹窗（即使加了 `-NoGui 1` 也会卡住内核等待输入）。
   - **终极解法**：在 `profile.yaml` 中明确配置 `debug.jlink_device: "Cortex-M0"`（或对应内核名）。`init.py` 也会在扫描出 Keil 工程时提示用户补填。

## 3. 硬件与测试原则（严禁瞎猜）

1. **先看代码，再看现象**：串口 0 字节不代表物理线断了，可能是代码没写打印、没烧录、或终端打开太晚。
2. **验证物理链路**：烧录固件 → 手动复位 → 抓取串口。有启动日志说明物理链路 100% 正常。
3. **基于实际触发调试器**：如果遇到“无日志”或“卡死”，依靠 LLM 提取 `mcu_dead` 标签，自动触发 JLink 脚本抓取寄存器。
4. **统一使用 `local_log` 验证**：若目标板静默运行，优先录制串口交互保存为 `.log`，用 `aiflow start ... --log-file xxx.log` 跑分析闭环。

## 4. 接入 Claude Code (CC) 避坑

- **CC 的破坏欲**：CC 默认会满世界 `grep` 或查网页。必须通过全局注入的 `CLAUDE.md` 强约束其使用 aiflow 工具。
- **无痕边界**：**绝对不要**在项目根目录手动创建 `.mcp.json` 或 `.aiflow/`。一切通过 `aiflow setup` 全局挂载完成。
- **模型配置**：CC Switch 映射中，必须取消勾选「声明支持 1M」，并在 JSON 中加入 `"CLAUDE_CODE_MAX_CONTEXT_TOKENS": "1000000"`，防止截断。

## 5. RAG 模型离线化与绿色便携规范

aiflow 采用完全便携的绿色架构，所有重型资产（模型、索引、历史记忆）全在工具目录下的 `data/` 内。

1. **离线模型目录**：优先加载 `<工具根目录>/data/models/bge-m3`。存在则强制离线运行。
2. **正确的模型搬家姿势**：
   - 必须使用 `cp -rL` 命令（解引用），将真实的物理文件拷贝到 `data/models/bge-m3` 下。**禁止使用 `cp -r`，会导致软链接断裂报错**。
3. **容错机制**：`embedder.py` 若发现离线模型损坏，会自动降级为在线下载或 ModelScope 下载。
