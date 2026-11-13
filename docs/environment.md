> 📋 层级：L3 记录｜状态：✅ 当前有效｜必读：按需｜最后更新：2026-11-12
> **用途**：多系统、多项目的使用场景参考 + 跨平台开发与测试避坑指南。合并自原 `multi-system.md` 和 `env-and-testing.md`。
> **说明**：本文是**参考记录**，不是契约。契约见 `README.md`，架构约束见 `ARCHITECTURE.md` §2。

# 环境与多系统参考

---

## 第一部分：多系统、多项目怎么用 aiflow

> 面向"同一台开发机、多个项目、可能跨 Windows 和 Linux"的日常工作场景。
> **核心结论**：**一个项目 = 一个数据上下文**。项目目录纯白，数据全部隔离在 aiflow 侧。

### 1. 核心原则

| 原则 | 说明 |
|---|---|
| **aiflow 本地跑** | MCP 是 stdio 协议，aiflow 进程和 CC 在**同一台机器**。 |
| **无痕隔离** | **绝不在项目里生成 `.aiflow/` 或 `.mcp.json`，也不修改项目已有的 `.gitignore`**。所有项目的记忆、profile、索引，全部存在 `<工具根目录>/data/workspaces/<项目名>_<hash>/` 下。 |
| **全局挂载与 CWD 动态关联** | 只需要运行一次 `aiflow setup`。无论你在哪个目录启动 CC，aiflow 都会根据当前工作路径（CWD）自动匹配到 `data/` 里对应的项目记忆。 |
| **按需覆盖** | 如果你必须强制指定 profile，使用 `--profile <绝对路径>` 或环境变量。 |

### 2. 双系统典型布局

**Windows 侧（管 MCU）**：
```text
E:\aiflow\aiflow-git\          ← aiflow 工具目录（主程序）
E:\aiflow\data\workspaces\     ← 包含不同项目的配置和历史记录
  └── wirelessLed_abc123\      ← 自动生成的无线灯项目数据
E:\aiflow\test\wirelessLed\    ← 你的源码目录（绝对纯净，没有任何 aiflow 文件）
```

**Ubuntu 侧（管 Qt / RK3568）**：
```text
~/aiflow/                      ← aiflow 工具目录
~/aiflow/data/workspaces/      ← 项目数据存在这里
~/work/dashboard/              ← 源码目录（绝对纯净）
```

**关键点**：
- **两边的 aiflow 互不相干**：各自管理各自的 `data/` 和硬件。
- **工作流自动识别**：在项目目录下启动 CC，CC 调用 `analyze_project` 或 `start_workflow` 时，aiflow 会自动读取当前路径并绑定对应上下文，无需用户手动输入路径。

### 3. 多项目怎么组织

**第一次进新项目**：
```bash
cd ~/work/new-proj
aiflow init .     # 自动扫描项目特征
# 结果会保存到 ~/aiflow/data/workspaces/new-proj_xyz/ 下
# 你的 new-proj 源码目录不会有任何变化
```

**日常工作流**：
```text
1. VSCode 打开项目目录
2. 直接启动 CC（无需配置任何文件）
3. CC 调 aiflow 工具
4. aiflow 依靠 CWD 自动找到该项目的历史记录，并执行编译、烧写或查询。
```

> **当前实现偏差**：`init` 目前还会往项目 `.gitignore` 追加三行（见 `docs/PROGRESS.md` P0-6）。目标是"零写入"，修复前请留意。

### 4. 跨系统场景 Q&A

**Q：Linux 主控 + MCU 从控（一体机）怎么办？**
A：拆两个项目目录，各自 `aiflow init` 一次。在各自的目录下调试。

**Q：能不能在 Windows 上跑 aiflow，远程给 Linux 板子编译？**
A：**不建议**。aiflow 是本地工具。请在 Linux 环境下安装一份 aiflow 来处理 Linux 相关的构建。

**Q：卸载工具会污染原有项目吗？**
A：**不会**。运行 `aiflow clean --purge --global-cache --yes`，工具会注销 MCP 服务并删除自身的 `data/`。你的代码库依然如初，继续用原生 CC 即可。（注：当前 `clean --purge` 还会删除项目根目录的 `CLAUDE.md`/`.mcp.json`，见 P0-6。）

---

## 第二部分：跨平台开发与测试避坑

> 本文记录 Windows 与 Linux 环境的差异，以及在真实硬件上测试 aiflow 时必须遵守的排障原则。防止后继者（或 AI）凭直觉瞎猜。

### 5. 环境构建与操作差异

| 维度 | Linux (Ubuntu) | Windows |
|---|---|---|
| Python / venv | 3.10，默认预装 `setuptools` | 3.12，**venv 不预装 `setuptools`**。需手动装。 |
| 终端编码 | 默认 UTF-8 | PowerShell 默认 GBK。**必须 `chcp 65001`**，否则中文全是 `???` 或导致 `ModuleNotFoundError` 假象。 |
| **pip 更新冲突** | 无特殊 | **如果在 CC 后台运行 aiflow 时执行 `pip install -e .`，会报 `WinError 32`（文件被占用）。必须先退出 CC 再更新。** |
| 源码编码 | 通常 UTF-8 | Keil 工程常见 GBK。`core/textio.py` 已做严格回退，**禁止在代码里硬编码 `encoding="utf-8"`**。 |
| 打补丁 | 默认依赖 `git apply` | 若工程非 Git，`apply_patch` 自动降级到 `core/text_patch.py`。**不要为了打补丁去强行 `git init`**。 |

### 6. 全新机器一键部署实战

1. **pip 大包下载提速**：
   - 默认的清华源常常无法下载 `torch` / `lancedb` 等大包。`install.ps1` 已默认切换为**华为云镜像**（实测满速 10MB/s+）。
2. **bge-m3 大模型极速下载**：
   - 工具已内置 `modelscope`，优先从阿里云内网拉取模型，**严禁在 Windows 下依赖 HuggingFace 直连**。
   - 如果模型损坏（如缺少 `model_type` 字段），删除 `data/models/bge-m3` 目录重跑即可自动修复。
3. **JLink 弹窗与 Device 强制匹配问题**：
   - Keil 工程里的芯片全名（如 `HC32L110C4UA`）JLink 独立版通常不认，会强制拉起 GUI 弹窗（即使加了 `-NoGui 1` 也会卡住内核等待输入）。
   - **终极解法**：在 `profile.yaml` 中明确配置 `debug.jlink_device: "Cortex-M0"`（或对应内核名）。`init.py` 也会在扫描出 Keil 工程时提示用户补填。
   - **注意**：当前 `debug_jlink.get_default_script` 在 `jlink_device` 缺失时会静默回退到 `.uvprojx` 的 `<Device>`（即那个 JLink 不认的全名），见 `docs/PROGRESS.md` P1-13。

### 7. 硬件与测试原则（严禁瞎猜）

1. **先看代码，再看现象**：串口 0 字节不代表物理线断了，可能是代码没写打印、没烧录、或终端打开太晚。
2. **验证物理链路**：烧录固件 → 手动复位 → 抓取串口。有启动日志说明物理链路 100% 正常。
3. **基于实际触发调试器**：如果遇到"无日志"或"卡死"，依靠 LLM 提取 `mcu_dead` 标签，自动触发 JLink 脚本抓取寄存器。
4. **统一使用 `local_log` 验证**：若目标板静默运行，优先录制串口交互保存为 `.log`，用 `aiflow start ... --log-file xxx.log` 跑分析闭环。

### 8. 接入 Claude Code 避坑

- **CC 的破坏欲**：CC 默认会满世界 `grep` 或查网页。必须通过全局注入的 `CLAUDE.md` 强约束其使用 aiflow 工具。
- **无痕边界**：**绝对不要**在项目根目录手动创建 `.mcp.json` 或 `.aiflow/`，也**绝对不要**往项目 `.gitignore` 追加规则。一切通过 `aiflow setup` 全局挂载完成。
- **模型配置**：CC Switch 映射中，必须取消勾选「声明支持 1M」，并在 JSON 中加入 `"CLAUDE_CODE_MAX_CONTEXT_TOKENS": "1000000"`，防止截断。

### 9. RAG 模型离线化与绿色便携规范

aiflow 采用完全便携的绿色架构，所有重型资产（模型、索引、历史记忆）全在工具目录下的 `data/` 内。

1. **离线模型目录**：优先加载 `<工具根目录>/data/models/bge-m3`。存在则强制离线运行。
2. **正确的模型搬家姿势**：
   - 必须使用 `cp -rL` 命令（解引用），将真实的物理文件拷贝到 `data/models/bge-m3` 下。**禁止使用 `cp -r`，会导致软链接断裂报错**。
3. **容错机制**：`embedder.py` 若发现离线模型损坏，会自动降级为在线下载或 ModelScope 下载。

---

_最后更新：2026-11-12｜合并自 `multi-system.md` 和 `env-and-testing.md`。改动摘要：第一部分接收 multi-system 的全部内容；第二部分接收 env-and-testing 的全部内容；§1 无痕原则补"不修改 .gitignore"；§3 补 init 的当前偏差；§4 卸载 Q&A 补 clean 的当前偏差；§6 JLink 条目补 `get_default_script` 的当前偏差；§8 无痕边界补"不修改 .gitignore"。_
