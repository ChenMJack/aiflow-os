> 📋 层级：参考｜状态：✅ 当前有效｜必读：按需｜最后更新：2026-11-06

# 多系统、多项目怎么用 aiflow

> 面向"同一台开发机、多个项目、可能跨 Windows 和 Linux"的日常工作场景。
> 结论先放：**一个项目 = 一个系统 = 一份 profile**。不需要跨系统的 aiflow。

---

## 1. 核心原则

| 原则 | 说明 |
|---|---|
| **aiflow 本地跑** | MCP 是 stdio 协议，aiflow 进程和 CC 在**同一台机器**。不做"Linux 的 aiflow 给 Windows 的 CC 用" |
| **一个项目一个 profile** | `<项目>/.aiflow/profile.yaml`，跟着项目走，不集中管理 |
| **按 `--profile` 切换** | 不切全局变量、不改 PATH、不改 `~/.aiflow/profile.yaml`，纯命令行参数 |
| **CC 识别项目靠 doctor** | `aiflow doctor --profile .aiflow/profile.yaml` 输出 `=== Project Recognition ===` + `=== Ready ===`，CC 一眼知道项目是什么、能跑什么 |

---

## 2. 双系统典型布局

### 2.1 Windows 侧（管 MCU）

```
E:\aiflow\aiflow-git\          ← aiflow 源码（git clone 自 Ubuntu bare）
E:\aiflow\test\wirelessLed\    ← MCU 项目（Keil 工程）
  ├── wirelessLed.uvprojx
  ├── Objects\wirelessLed.axf
  └── .aiflow\profile.yaml     ← project.type: mcu-keil
```

Windows 上 `.mcp.json`（放在 VSCode 打开的项目根目录，或用户级 `~/.claude/mcp.json`）：

```json
{
  "mcpServers": {
    "aiflow": {
      "command": "E:\\aiflow\\aiflow-git\\.venv\\Scripts\\aiflow.exe",
      "args": ["serve"],
      "cwd": "E:\\aiflow\\test\\wirelessLed"
    }
  }
}
```

### 2.2 Ubuntu 侧（管 Linux / RK3568）

```
~/aiflow/                      ← aiflow 源码（主开发环境）
~/work/dashboard/              ← Qt 项目（RK3568）
  ├── CMakeLists.txt
  ├── toolchain.cmake          ← aarch64-linux-gnu-gcc
  └── .aiflow/profile.yaml     ← project.type: linux-arm
```

Ubuntu 上 `.mcp.json`（项目根目录）：

```json
{
  "mcpServers": {
    "aiflow": {
      "command": "/home/embedsky/aiflow/.venv/bin/aiflow",
      "args": ["serve"],
      "cwd": "/home/embedsky/work/dashboard"
    }
  }
}
```

### 2.3 关键点

- **两份 aiflow 互不相干**：Windows 的 aiflow 看不到 Ubuntu 的 board，Ubuntu 的 aiflow 也看不到 Windows 的 JLink
- **两边的工具名都是 `aiflow`**：CC 看到的名字相同，但实际跑的是不同机器上的不同进程
- **不冲突**：同一时刻，Windows 的 CC 和 Ubuntu 的 CC 是两个独立会话，各自读各自的 profile

---

## 3. 多项目怎么组织

### 3.1 项目目录结构

每个项目**独立** `.aiflow/profile.yaml`，不要共享：

```
~/work/
├── dashboard/.aiflow/profile.yaml         # linux-arm + Qt
├── service/.aiflow/profile.yaml           # linux-generic-cmake
├── libcore/.aiflow/profile.yaml           # python
└── old-proj/                              # 项目老，没 profile
```

### 3.2 第一次进新项目

```bash
cd ~/work/new-proj
aiflow init .                    # 扫描识别 → 生成 .aiflow/profile.yaml + profile.md
cat .aiflow/profile.md           # 看识别结果 + 待填 gap
# 按 profile.md 里的 gaps 手填 profile.yaml（uv4_path / toolchain.path / board IP 等）
aiflow doctor --profile .aiflow/profile.yaml
# 输出 === Ready === 里 Missing 为空 = 可以直接干活
```

### 3.3 日常工作流

```
1. VSCode 打开项目目录
2. CC 启动（读 cwd 下的 .mcp.json）
3. CC 调 aiflow doctor --profile .aiflow/profile.yaml
4. 看到 Project Recognition（这是 mcu-keil 项目，targets=Gateway,Node）
5. 看到 Ready（能跑 build/deploy，missing 空）
6. 用户对 CC 说"帮我编译烧写"
7. CC 调 aiflow build → aiflow deploy
8. 完成
```

### 3.4 不要在全局配 profile

**反例**：`~/.aiflow/profile.yaml` 全局文件。这会导致"CC 在项目 A 里打开了全局 profile，操作了项目 B 的板子"。

**正确**：只用 `--profile <path>` 明确指定，或者依赖 `_find_profile` 的向上查找（当前目录 → git 根 → `~/aiflow/profiles/`）。

---

## 4. 什么时候需要跨系统（结论：几乎不需要）

### 4.1 真正的跨系统场景

下面这些**听起来跨**，但其实都是"两个工程"：

| 场景 | 实际做法 |
|---|---|
| Linux 主控 + MCU 从控（一体机） | 拆两个仓库：`main-board/` 和 `mcu/`，各自有 profile |
| Windows 上位机 + MCU 固件 | 上位机是 Python/Qt 应用，MCU 固件是 Keil 工程，两个仓库 |
| Windows 编译 → RK3568 部署 | **一个 aiflow 在 Windows**，`deploy.adapter: ssh` 推到板子，不跨 |
| Linux CI 编 MCU 固件 | CI 用 `arm-none-eabi-gcc` + `make`，跟 aiflow 无关（CI 不走 aiflow） |

### 4.2 为什么不能"一个 aiflow 管两个系统"

- **MCP 是 stdio 子进程**：CC 启动的 aiflow 进程必须能在 CC 所在机器执行
- **编译工具链不通用**：`.uvprojx` 只有 Windows Keil 能编，Qt for Embedded Linux 只有 Linux 能可靠编
- **烧写目标不同**：MCU 靠 JLink USB（Windows），Linux 板靠 scp（网络）—— 一个 deploy adapter 处理不了两个物理目标
- **上下文混乱**：MCU 调试看电压波形，Linux 调试看 dmesg，一个 task 里混两种上下文，人也会乱

### 4.3 真遇到怎么办

**方案 1（推荐）**：两个系统各装一份 aiflow，各配 `.mcp.json`，各自独立使用。

**方案 2**：aiflow 只在一个系统跑，另一个系统通过 SSH 访问 —— 但这样 `build_keil` 需要改成"远程执行"模式，等于重写 adapter，工作量比方案 1 大得多，**不推荐**。

**方案 3**：`aiflow serve --http` 常驻 —— `MCPServer.run(transport="streamable-http")` 技术上支持，但需要常驻进程管理 + 网络配置 + 安全控制。**目前无需求，不做**。

---

## 5. 关键决策记录

- **2026-11-05 决策**：不做跨机器 MCP。理由：工程实践上"一个项目 = 一个系统"，两个系统各配一份 `.mcp.json` 即可；跨机器 MCP 的复杂度（HTTP daemon + 网络 + 安全）与实际收益不成比例。
- **README 附录 H.2 的注记**：那个 json 示例只适用于同一台机器上跑多个 aiflow 实例（如 WSL + Windows 原生），不能跨机器。
- **如果未来真要跨机器**：`MCPServer.run()` 签名已支持 `transport="streamable-http"`，加 30 行代码即可，不用现在提前做。

---

## 6. 常见问题

**Q：VSCode 里同时打开 MCU 项目和 Qt 项目怎么办？**
A：VSCode 多工作区（`.code-workspace`），每个工作区独立启动 CC 会话。或者在 Windows 里干 MCU、VMware 里干 Qt，两个 VSCode 两个 CC。

**Q：能不能在 Windows 的 VSCode + Remote-SSH 到 Ubuntu 上开 CC？**
A：可以，CC 跑在 Ubuntu 上，用的就是 Ubuntu 的 aiflow（管 RK 板）。但 JLink 在 Windows 上，MCU 项目要切回本地 VSCode。

**Q：一个项目在不同人机器上怎么保证一致？**
A：profile.yaml 进 git（跟项目走），`uv4_path` / `toolchain.path` / `board IP` 这种机器相关的要么留空（跑 `aiflow doctor` 提示填），要么用 `.aiflow/profile.local.yaml` 覆盖（未来实现，当前阶段没做）。

**Q：profile 里的路径怎么处理 Windows 和 Linux 差异？**
A：profile 本身不跨系统。Windows 的 profile 写 `E:/...`，Linux 的写 `/home/...`。同一个项目跨系统部署时，是**两个 profile**。
