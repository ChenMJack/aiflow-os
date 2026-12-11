# Profile v2：项目配置规范与真实例子

> 📋 层级：L2 契约｜状态：✅ 当前有效｜按需读：使用 build/run/deploy/profile 时｜最后更新：2026-12-10
> **v4 说明**：Profile 是**执行层配置**（build/run/deploy/debug/telemetry）；角色/剧本/项目记忆在 `vault/`，不在 profile。**Current**：profile 在 `data/workspaces`；`vault/projects` 只存记忆。方向/当前状态以 `docs/PURPOSE.md`/`docs/NOW.md` 为准；边界以 `ARCHITECTURE.md` 为准。
> **执行命令归属**：build/run/deploy 只读 `build.host` / `build.target`（必要时 `scripts`）；`project.state.json` 的 `recipes` 字段已删除，旧数据保留但不读取/不展示。
> **用途**：把"一个项目怎么构建、怎么运行、怎么部署、怎么调试、用什么探针、日志在哪"写成声明式配置。换公司/换项目只换 profile，不改核心代码。
> **存放位置**：`data/workspaces/<name>_<hash>/profile.yaml`（工具侧，**唯一来源**）。`vault/projects/<name>/` 只存记忆；`state.yaml` 记录 `execution.profile` 路径，**不复制 profile**。**不写公司仓库**。

---

## 1. 设计原则

1. **声明式优先**：能用 profile 表达，就不写 adapter；能用现有 adapter，就不改核心。
2. **host/target 分离**：同一项目常有"本机 x86 构建"和"目标板交叉构建"两套。
3. **未知项显式**：profile 里不猜；不知道的写 `unknown`，由 `brief` 列出让 CC 问用户。
4. **命令可验证**：每条 build/run/debug 命令都应能被 `doctor`/`brief` 验证（文件存在、版本可读、端口可达）。
5. **无痕**：profile 只存工具侧；不复制项目；不写 `.mcp.json`/`.claude`/`.aiflow` 到项目。
6. **多版本工具链**：同一工具可能有多个版本（如 IAR 7.3 / 9.2）；profile 显式指定 `exe`，不默认取最新。

> **平台说明**：D8013 profile 在 **Linux 主机**使用；D500/HC32 profile 在 **Windows 侧 aiflow** 使用（`exe/project` 是 Windows 路径）。Linux → Windows 的远程执行不在 W0-W3 范围；需要时通过 SSH/共享目录另立 adapter，不要假装本地路径可用。
>
> **仓库里放什么**：`profiles/templates/` 只放**示例模板**；真实 profile 放 `data/workspaces/<name>_<hash>/profile.yaml`（工具侧）。不要把公司项目配置提交进仓库。
>
> **版本兼容**：`load_profile` 同时接受 `version: 1` 与 `version: 2`。v2 会解析 `build.host/target`、`deploy.service/port/settle_seconds` 等字段，并把 target（无则 host）映射到扁平 `build`，旧 adapter 无需改签名。v1 只支持扁平 `build`，使用 `--host/--target` 会报错并提示升级到 v2。D8013 的真实 profile 实际位于 `data/workspaces/D8013_4c091c10/profile.yaml`。
>
> **结构契约**：`aiflow.core.profile.validate_profile(profile)` 只做只读结构校验（v1/v2），返回 `ok / errors / warnings / unknowns`；不联网、不写文件。`Profile.unknowns` / `run_side(side)` / `debug_target` 是 v2 字段的一等入口。**project.type → adapter/workflow 的映射契约**见 `tests/contract/test_project_type_mapping.py`；旧说明在 `docs/HISTORY/extending_2026-12-09.md`。

---

## 2. Schema（v2）

```yaml
version: 2

project:
  name: <str>            # 项目名
  type: <str>            # qt-qmake / c-qmake（CONFIG -= qt 的 C/SDL）/ linux-cmake / linux-make / mcu-iar / mcu-keil / mcu-gcc / mcu-platformio
  root: <path>           # 项目根（绝对路径或相对 profile 的路径）
  board: <str>           # 板子/产品名
  chip: <str>            # 芯片型号

build:
  host:                  # 可选：本机 x86 构建
    adapter: qmake|cmake|make|command
    qmake: <path>        # qmake 绝对路径（qmake adapter）
    pro_file: <path>     # .pro 路径（相对 project.root 或绝对；不靠根目录 glob）
    spec: <str>          # 例：linux-g++
    defines: [<str>]     # 例：[X86]
    qmake_args: [<str>]  # 额外 qmake 参数，例：[CONFIG+=debug, CONFIG+=qml_debug]
    steps: [{argv: [...]}]  # cmake/make adapter 的命令序列
    command: <str>       # 单命令（会被 argv 化，禁止 shell 元字符）
    build_dir: <path>
    target: <str>        # 产物名
    sysroot: <path>
    toolchain: {path: <dir>, prefix: <str>}  # 交叉工具链 bin 目录（注入 PATH）
    toolchain_file: <path>
  target:                # 目标板交叉构建 / MCU 构建
    adapter: qmake|cmake|make|iar|keil|platformio|command
    # qmake
    qmake: <path>
    pro_file: <path>
    spec: <str>
    defines: [<str>]
    qmake_args: [<str>]
    build_dir: <path>
    target: <str>
    sysroot: <path>
    toolchain: {path: <dir>, prefix: <str>}
    # iar
    exe: <path>          # IarBuild.exe 绝对路径（7.3/9.2 按项目选）
    project: <path>      # .ewp
    config: <str>        # Flash / Debuf_Flash
    # keil
    exe: <path>          # UV4.exe
    project: <path>      # .uvprojx
    target_name: <str>   # Gateway / Node
    # platformio
    exe: <path>          # pio 绝对路径
    platformio: {env: <str>}  # platformio.ini [env:<name>]
    # 通用
    artifact: <path>     # 产物（bin/hex/out/axf）

run:
  host:
    command: <str>
    cwd: <path>
    args: [<str>]
    env: {<k>: <v>}
  target:
    service: <str>       # systemd 服务名（优先）
    restart_cmd: <str>
    wait_seconds: <int>
    command: <str>       # 无 service 时的直接命令
    cwd: <path>
    args: [<str>]
    env: {<k>: <v>}

deploy:
  adapter: ssh|jlink|keil|openocd|stlink|platformio|scp
  host: <ip>
  user: <str>
  port: <int>
  target_dir: <path>
  artifact: <path>
  service: <str>
  restart_cmd: <str>
  settle_seconds: <int>
  # jlink
  device: <str>
  interface: SWD|JTAG
  speed: <int>
  # openocd / stlink
  base_address: 0x08000000   # stlink 必填；openocd 的 .bin 必填
  verify_marker: <str>       # 可选：覆盖工具校验成功标记（版本差异时用）

debug:
  target:
    adapter: gdbserver|jlink|gdb|keil
    host: <ip>
    port: <int>
    gdb: <path>          # 交叉 gdb
    gdbserver: <path>    # 目标板 gdbserver
    sysroot: <path>
    sysroot_mode: target|local  # target=从板端读库（默认，符号最准）；local=用本地 sysroot
    device: <str>        # JLink 设备名
    elf: <path>          # 带符号的 .out/.axf

probe:
  adapter: jlink|openocd|stlink|pyocd
  exe: <path>
  gdbserver: <path>
  # openocd：两个 cfg 路径
  interface: interface/stlink.cfg
  target: target/stm32f1x.cfg
  # stlink：CLI 选择（缺省按 exe 名推断）
  cli: st-flash|stlink-cli
  # jlink
  speed: <int>
  device: <str>

# 可选：公司/项目封装脚本与环境（project-analyst 收集；角色按需读取）
scripts:
  build: <path or command>      # 公司封装的 build/wrapper
  package: <path or command>    # 打包/发布
  flash: <path or command>      # 烧写
  release: <path or command>    # 发布
  wrapper: <path or command>    # 其它封装脚本
environment:
  sdk: <path>                   # SDK/驱动/工具根
  vars: {<k>: <v>}              # 需要注入的环境变量
company_docs: [<path>]          # 公司规则/规范/编码/提交/推送/评审文档

telemetry:
  - {type: service_logs, service: <str>}
  - {type: dmesg}
  - {type: serial, port: <str>, baudrate: <int>}

capabilities:            # 可选：显式覆盖/声明
  can: [build, run, deploy, debug, serial, logs]
  missing: [<str>]
  unknown: [<str>]

company:                 # 可选：跨公司数据隔离（W6-3 已实现）
  name: <str>
  data_root: <path>      # 绝对路径或相对 profile 目录；workspace 落 <data_root>/workspaces/
  purge_on_switch: true  # 仅声明，不自动删除；purge 走 aiflow company purge

scan_hints:              # 可选：覆盖 init/brief 的默认扫描启发式（P2-3）
  project_type: <type>   # 强制项目类型（覆盖文件特征检测）
  write_dirs: [<str>]    # 覆盖默认可写目录集合（替代默认，不是追加）
  readonly_dirs: [<str>]
  skip_dirs: [<str>]     # 额外/替换扫描时跳过的目录（含递归构建标记探测）
```

**说明**：
- 不同 adapter 只读自己需要的字段；未用字段可省略。
- `build.*.sysroot` 用于 doctor 校验与 debug 的 `set sysroot`；qmake adapter **不向 qmake 传 `-sysroot`**，交叉 kit 的 mkspec/`QT_SYSROOT` 会把它注入 Makefile（ADR-019）。
- `deploy.artifact` 的相对名按 `project.root` → `build_target/build_host/扁平 build_dir` 顺序解析；`deploy.service` + `settle_seconds` 启用 is-active/journal 语义（ADR-021）。
- `debug.target.sysroot_mode` 默认 `target`（gdb 从板端读库，符号最准）；需要离线/本地库时设 `local`（ADR-022）。
- `unknown`/`missing` 由 `brief`/`doctor` 生成；人工可覆盖。
- **禁止**在 profile 里写密码/API key；用环境变量/SSH key。
- `scan_hints` 只覆盖“扫描建议”，不改 adapter 行为；`init --force` 会复用已有 profile 的 `scan_hints` 并写回新 profile。
- **qmake（`qt-qmake` / `c-qmake`）的 `init` 直接生成 v2 `build.host` 骨架**（`qmake`/`pro_file`/工具侧 `build_dir`），host 可直接 `build --host`；`target`/`deploy`/`serial` 仍留空，由 doctor/用户补。`.pro` 显式 `CONFIG -= qt` 时类型为 `c-qmake`，崩溃排错走 `c_qmake_debug_crash`。其它项目类型仍生成 v1。`init` 会优先从 README/docs 提取绝对 qmake 路径；`doctor` 报 `QT_VERSION`，并在 profile 与 docs 候选不一致时 warn。见 `docs/OPERATIONS.md`。
- **根级 `.pro` 引用 `../` 外部源码时，`init` 会把 `project.root` 提升到共同父目录**（例如在 `FIRMWARE/D8007` 执行 init，root 提升到工程顶层，`pro_file` 仍指向 `FIRMWARE/D8007/D8007.pro`），保证 `analyze/retrieve/RAG` 覆盖 `../SRC`、`../../COMMON`；提升动作写入 `gaps` 供复核。

---

## 3. 真实例子

### 3.1 D8013（Qt/Linux + RK3568）

```yaml
version: 2
project:
  name: D8013
  type: qt-qmake          # init/doctor 识别；C/SDL 项目会是 c-qmake
  root: /opt/App/Temp/V025/FIRMWARE/D8013
  board: TQ3568
  chip: RK3568

build:
  host:
    adapter: qmake
    qmake: /opt/Qt5.14.2/5.14.2/gcc_64/bin/qmake
    pro_file: D8013.pro
    spec: linux-g++
    defines: [X86]
    qmake_args: [CONFIG+=debug, CONFIG+=qml_debug]
    build_dir: <data/workspaces/D8013_<hash>>/build-host   # 工具侧，不写公司仓库
    target: D8013.bin
  target:
    adapter: qmake
    qmake: /opt/EmbedSky/TQ3568/tools/aarch64-linux-gcc-v9.3/qt_env/Qt-5.15.4/bin/qmake
    pro_file: D8013.pro
    spec: linux-arm-gnueabi-g++
    defines: [OLD_ARM]
    qmake_args: [CONFIG+=debug, CONFIG+=qml_debug]
    build_dir: <data/workspaces/D8013_<hash>>/build-target
    sysroot: /opt/EmbedSky/TQ3568/tools/aarch64-linux-gcc-v9.3/aarch64-buildroot-linux-gnu/sysroot
    toolchain:
      path: /opt/EmbedSky/TQ3568/tools/aarch64-linux-gcc-v9.3/bin
      prefix: aarch64-buildroot-linux-gnu-
    target: D8013.bin

run:
  host:
    command: ./D8013.bin
    cwd: build-host
    args: ['-i', 'DEFINES+=X86', '-i', '-v101b', '-GGPIO0_B1', 'GPIO0_B1']
  target:
    service: main_application
    restart_cmd: systemctl restart main_application
    wait_seconds: 2

deploy:
  adapter: ssh
  host: 192.168.31.172
  user: root
  target_dir: /userdata/D8013/Firmware
  artifact: D8013.bin
  service: main_application
  restart_cmd: systemctl restart main_application
  settle_seconds: 2

debug:
  target:
    adapter: gdbserver
    host: 192.168.31.172
    port: 10000
    gdb: /opt/EmbedSky/TQ3568/tools/6arrch64-linux-gcc/bin/aarch64-embedsky-linux-gnu-gdb
    sysroot: /opt/EmbedSky/TQ3568/tools/6arrch64-linux-gcc/aarch64-embedsky-linux-gnu/sysroot
    sysroot_mode: target   # 本地 sysroot 缺 lib/aarch64-linux-gnu，从板端读库
    elf: build-target/D8013.bin

telemetry:
  - {type: service_logs, service: main_application}
  - {type: dmesg}
```

**已知事实**：
- 目标服务 `main_application.service`，`WorkingDirectory=/userdata/D8013/Firmware`。
- 运行需要 `DISPLAY=:0`、`XAUTHORITY`、`LD_LIBRARY_PATH=/usr/local/Qt-5.15.4/lib`、`QT_QPA_PLATFORM=xcb`——**通过 service 运行**，不要裸 ssh 跑。
- core：`core_pattern=apport`，`LimitCORE=infinity`，`coredumpctl` 未安装；优先 `/var/crash` + gdbserver。
- Qt Creator 设备：`TQ3568`，host 192.168.31.172，user root，gdbserver `/usr/bin/gdbserver`。

### 3.2 D500（IAR/LPC1765）

**模板**：`profiles/templates/d500-iar-v2.yaml`（v2，与 D8013/HC32 同一 schema）。

```yaml
version: 2
project:
  name: D500
  type: mcu-iar
  root: E:/Temp_MJ/D500/main/V218
  board: D500
  chip: LPC1765

build:
  target:
    adapter: iar
    exe: E:/soltware/Iar_v7/self/common/bin/IarBuild.exe   # 7.3；9.2 缺 core_cmFunc.h
    project: E:/Temp_MJ/D500/main/V218/PRJ/D500.ewp
    config: Flash
    artifact: Flash/Exe/D500-firmware_V218.bin

deploy:
  adapter: jlink
  artifact: Flash/Exe/D500-firmware_V218.bin
  device: LPC1765
  interface: SWD
  speed: 4000

debug:
  target:
    adapter: jlink
    device: LPC1765
    elf: Flash/Exe/D500.out

probe:
  adapter: jlink
  exe: E:/soltware/j-link/self/JLink_V980/JLink.exe
  gdbserver: E:/soltware/j-link/self/JLink_V980/JLinkGDBServer.exe
  interface: SWD
  speed: 4000
  device: LPC1765

telemetry:
  - {type: serial, port: COMx, baudrate: 115200}

capabilities:
  can: [build, flash, debug, serial]
  unknown: [serial_port]
```

**已知事实**：
- `IarBuild.exe` 7.3 headless：`D500.ewp -build Flash` → 0 errors，产物 `Flash/Exe/D500.out`、`D500-firmware_V218.bin`。
- IAR 9.2 构建同一工程会报 `core_cmFunc.h` 缺失；`core_cmFunc.h` 在 IAR 7.3 的 `CMSIS\Include`。**profile 显式用 7.3，不要默认取最新。**
- 配置 `Flash` 是 Release（V218），`Debuf_Flash` 是 Debug（V100）；默认用 `Flash`，调试可用 `Debuf_Flash`。
- JLink 烧写设备名待验证：`LPC1765` 或 `Cortex-M3`；先用 `LPC1765`，失败再试 `Cortex-M3`。

### 3.3 HC32（Keil）

```yaml
version: 2
project:
  name: wirelessLed
  type: mcu-keil
  root: E:/aiflow/test/wirelessLed
  board: HC32L110
  chip: HC32L110C4UA

build:
  target:
    adapter: keil
    exe: E:/soltware/Keil5/Self/CORE/UV4/UV4.exe
    project: E:/aiflow/test/wirelessLed/wirelessLed.uvprojx
    target_name: Gateway
    artifact: Objects/wirelessLed.axf

deploy:
  adapter: jlink
  artifact: Objects/wirelessLed.axf
  device: Cortex-M0
  interface: SWD
  speed: 4000
  fromelf: E:/soltware/Keil5/Self/CORE/ARM/ARMCC/bin/fromelf.exe
  base_address: 0x0

debug:
  target:
    adapter: jlink
    device: Cortex-M0
    elf: Objects/wirelessLed.axf

probe:
  adapter: jlink
  exe: E:/soltware/j-link/self/JLink_V980/JLink.exe
  gdbserver: E:/soltware/j-link/self/JLink_V980/JLinkGDBServer.exe
  interface: SWD
  speed: 4000
  device: Cortex-M0

telemetry:
  - {type: serial, port: COMx, baudrate: 115200}

capabilities:
  can: [build, flash, debug, serial]
  unknown: [serial_port]
```

**已知事实**：
- targets：`Gateway` / `Node`；Device `HC32L110C4UA`；输出 `Objects/wirelessLed.axf`。
- UV4 5.41.0.0，ARMCC 5.06 update 7；构建 0 errors。
- JLink Commander 烧写：`loadfile` 后接 `VerifyBin <bin>, <base>`；V9.80 成功标记是 `Verify successful.`。
  `.axf/.elf` 需先在 profile 配 `deploy.fromelf`（fromelf.exe）和 `deploy.base_address`（HC32 为 `0x0`），
  adapter 会自动转 bin 再校验。旧日志里的 `Verify OK` 来自 Keil 烧写驱动，Commander 不输出该字符串。
- Commander 探针脚本 `device Cortex-M0; si SWD; speed 4000; connect; halt; regs; exit`。
- 工程目录里有旧的 `.mcp.json`/`CLAUDE.md`（历史测试残留），应清理（需用户批准）。

### 3.4 Check_Rk/TestTool（Qt/Linux + RK3568，Stage B 首切片）

**profile（工具侧）**：`data/workspaces/TestTool_ec8cf674/profile.yaml`
**项目**：`/opt/App/Check_Rk/v1/TestTool/TestTool`，`qt-qmake`，`TestTool.pro`

```yaml
version: 2
project: {name: TestTool, type: qt-qmake, root: /opt/App/Check_Rk/v1/TestTool/TestTool, board: TQ3568, chip: RK3568}
build:
  host:   {adapter: qmake, qmake: /opt/Qt5.14.2/5.14.2/gcc_64/bin/qmake, pro_file: TestTool.pro, spec: linux-g++, build_dir: <ws>/build-host, target: TestTool}
  target: {adapter: qmake, qmake: <TQ3568>/qt_env/Qt-5.15.4/bin/qmake, pro_file: TestTool.pro, spec: linux-arm-gnueabi-g++, build_dir: <ws>/build-target, sysroot: <TQ3568>/sysroot, toolchain: {path: <TQ3568>/bin, prefix: aarch64-buildroot-linux-gnu-}, target: TestTool}
deploy:
  adapter: ssh
  host: 192.168.31.172
  user: root
  target_dir: /userdata/TestTool
  artifact: TestTool
  service: testtool
  restart_cmd: "systemctl stop testtool 2>/dev/null || true; systemd-run --unit=testtool --collect --working-directory=/userdata/TestTool --setenv=DISPLAY=:0 --setenv=XAUTHORITY=/var/run/lightdm/root/:0 --setenv=XDG_RUNTIME_DIR=/run/user/0 --setenv=LD_LIBRARY_PATH=/usr/local/Qt-5.15.4/lib --setenv=QT_QPA_PLATFORM=xcb --setenv=QT_QPA_FONTDIR=/opt/EmbedSky/lib/fonts --setenv=QT_PLUGIN_PATH=/usr/local/Qt-5.15.4/plugins --setenv=QT_QPA_PLATFORM_PLUGIN_PATH=/usr/local/Qt-5.15.4/plugins /userdata/TestTool/TestTool"
  settle_seconds: 2
telemetry:
  - {type: service_logs, service: testtool}
  - {type: dmesg}
```

**已知事实（2026-11-20 真机）**：
- host/target build 均 0 错误；target 产物 `build-target/TestTool`。
- 独立 GUI 不能用 `nohup/setsid &` 直接挂 SSH 下启动：远端 `bash -c` 会等后台子进程，deploy 一直不返回。
- 正确做法：`systemd-run --unit=testtool --collect ...` 启动 transient unit；`deploy.service=testtool`，之后 `is-active`/`journalctl -u testtool` 可用。
- 需显式 `QT_QPA_FONTDIR=/opt/EmbedSky/lib/fonts`，否则日志报 `Cannot find font directory /usr/local/Qt-5.15.4/lib/fonts`。
- 验证：`service_active=true`，`wmctrl -l` 可见窗口 **“产线测试工具”**。
- 未验证：面板按钮、串口、PLC、Wi-Fi 等功能。

### 3.5 upper_pc_sim3（Windows Python/PyQt5，Stage B 第 2 切片）

> 注：§3.5/§3.6 的“工具侧副本”是 v3 历史示例；**v4 起代码永不复制，只存指针（ADR-060）**。不要按这两节复制公司代码。

**profile（工具侧）**：`data/workspaces/upper_pc_sim3_574f4de0/profile.yaml`
**项目（工具侧副本）**：`E:\aiflow\test\wirelessLed_sim3\tools\upper_pc_sim3`；原件 `C:\Users\PC\Desktop\wireless led\test\wirelessLed_sim3\tools\upper_pc_sim3`（只读，未改）
**性质**：HC32 Keil 工程的上位机（PyQt5 GUI），串口 + 网关协议 + 节点配置；入口 `main.py`。

```yaml
version: 1
project: {name: upper_pc_sim3, type: python, root: E:/aiflow/test/wirelessLed_sim3/tools/upper_pc_sim3}
workspace: {vcs: none, write_paths: [], readonly_paths: [], allow_modify_outside_write_paths: false}
build: {adapter: ""}          # 无构建闭环，走 fallback
run:
  host:
    command: "C:/Users/PC/AppData/Local/Python/pythoncore-3.14-64/python.exe"
    cwd: "."
    args: ["main.py"]
```

**已知事实（2026-11-21）**：
- `brief`：三栏 + fallback；`inferred.entry=main.py`；无构建系统/README/git。
- `doctor`：profile 加载成功；唯一 `Missing` 是 `deploy.host`（此工具不做远程部署，属预期）。
- 依赖：aiflow venv 无 PyQt5；系统 Python 3.14 已装（`py -V:3.14`），profile 直接指定该解释器，**未安装任何依赖**。
- `run --host --background`：PID 存活、Responding=True、窗口标题 **“车间无线 LED 寻料配置工具”**；验证后 `taskkill /T` 终止。GUI 无 stdout，证据用进程 + 窗口标题（日志 0 字节）。
- 契约不一致（**已由 G7 修复**，T-5.42）：`build.adapter: ""` 曾被 `profile.py` v1 解析默认成 `cmake`，`doctor` 误报 “Can run build”；现在显式空串保留为“无构建闭环”，`aiflow build` 明确报 adapter 缺失。
- 未验证：串口联调（COM17/9600）、网关协议、节点网格。

### 3.6 D86（IAR / LPC17xx，Stage B 第 3 切片）

**profile（工具侧）**：`data/workspaces/V009_fcf000bc/profile.yaml`
**项目（工具侧副本）**：`E:\aiflow\test\D86\V009`（原件 `E:\Temp_MJ\D86\V009`，未改）
**性质**：IAR C 工程（Keil 同源的上一代项目线），双配置 `Flash` / `Debuf_Flash`；工程根实际是 `D86/`，`V009/` 只是版本子目录。

```yaml
version: 2
project: {name: D86, type: mcu-iar, root: E:/aiflow/test/D86/V009, board: D86}
build:
  target:
    adapter: iar
    exe: E:/soltware/Iar_v7/self/common/bin/IarBuild.exe   # 7.3；不要用 9.2
    project: PRJ/D86.ewp
    config: Flash
    artifact: Flash/Exe/D86-firmware_V009c.bin
```

**已知事实（2026-11-21）**：
- `brief`：识别 `mcu-iar`，`inferred.entry=SOURCE/Src/main.c`，`fallback=false`；`unknown` 含“构建文件不在根目录：在 PRJ 发现入口”。
- **拷贝陷阱**：`.ewp` 的 include 路径是 `..\..\lib\NXP\...`，只拷 `V009/` 会 88 errors（首错 `INC/type.h: cannot open source file "LPC17XX.h"`）；必须把 `D86/lib`、`D86/Font` 一起拷到相同相对层级。
- `build`（IAR 7.3，config=Flash）：**exit 0，Errors: 0，Warnings: 690**，用时 ~26s；产物 `Flash/Exe/D86-firmware_V009c.bin`（139,446 B）。
- `doctor`：`Missing: deploy.adapter (jlink / openocd)`——MCU 工程应声明烧写 adapter；未接板子，故未配置（G8 之前此处会被误报为可 deploy）。
- 未验证：D86 实板烧写/串口/debug（无板子）。
- case：`case-20261121T005452391582Z`（IAR 工程根在上一级：共享 lib/Font 必须一起拷）。

---

## 4. 新项目模板

```yaml
version: 2
project:
  name: <name>
  type: <type>
  root: <abs path>
  board: <board>
  chip: <chip>

build:
  host:    {adapter: <...>, ...}
  target:  {adapter: <...>, ...}

run:
  host:    {command: ..., cwd: ..., args: [...], env: {...}}
  target:  {service: ..., restart_cmd: ..., wait_seconds: ...}

deploy:
  adapter: <ssh|jlink|keil|openocd|stlink|platformio|scp>
  host: <ip>
  user: <user>
  target_dir: <path>
  artifact: <path>
  service: <service>
  restart_cmd: <cmd>
  settle_seconds: <n>
  base_address: <0x...>        # stlink / openocd(.bin)
  verify_marker: <str>         # 可选：覆盖校验成功标记

debug:
  target:
    adapter: <gdbserver|jlink|gdb|keil>
    ...

probe:
  adapter: <jlink|openocd|stlink|pyocd>
  ...

# 可选：公司封装脚本/环境/规范文档（project-analyst 收集，角色按需读取）
scripts:
  build: <path or command>
  package: <path or command>
  flash: <path or command>
  release: <path or command>
  wrapper: <path or command>
environment:
  sdk: <path>
  vars: {<k>: <v>}
company_docs: [<path>]

telemetry:
  - {type: service_logs, service: <service>}
  - {type: dmesg}

capabilities:
  can: []
  missing: []
  unknown: []
```

> `scripts` / `environment` / `company_docs` 是可选的角色输入：`validate_profile` 不强制校验（未知 section 不报错），
> project-analyst 把工具查不到的公司脚本/工具链/规范文档写进 `profile-notes.md`，主 CC 确认后补到 profile；
> developer/reviewer 通过 `read_first`/overlay 读取。

**填写顺序**：
1. `project`：名称/类型/根/芯片。
2. `build`：先照项目现有构建命令填；不确定就留空，让 `brief` 列 unknown。
3. `run`/`deploy`：优先用 service；没有 service 才用 command。
4. `debug`/`probe`：填 gdbserver/JLink 路径和 device。
5. `scripts`/`environment`/`company_docs`：公司封装脚本、SDK/环境变量、规范文档路径；project-analyst 收集，工具暂不强制读取。
6. `telemetry`：日志服务/串口。
7. 跑 `aiflow doctor`，把 `missing` 逐项补齐。

**W6-2 新增模板**（mock 适配器，真机参数按本机改）：
- `profiles/templates/platformio-stm32-v2.yaml`：`pio run` 构建 + `pio run -t upload` 烧写。
- `profiles/templates/openocd-stm32-v2.yaml`：`openocd … program … verify reset exit`。
- `profiles/templates/stlink-stm32-v2.yaml`：`st-flash` 或 `ST-LINK_CLI.exe`。

---

## 5. brief / doctor 如何使用 profile

- `validate_profile`：只读结构契约（必需 section、build 侧 adapter、deploy/debug/probe 形状、telemetry/capabilities 类型）；adapter 特有字段由 adapter 自己的 `validate()` / capability `required_fields` 提供（W4-3）；`errors` 决定 `ok`，`warnings`（如跨平台 root 不存在）不阻塞。
- `doctor`：检查 profile 字段是否可解析、路径是否存在、工具版本是否可读、目标是否可达、串口/探针是否存在；输出 `can_run`/`missing`/`unknown`。
- `brief`：把 profile + 项目扫描合成"项目简报"（`aiflow brief <dir> [--profile <p>] [--json]`）；输出 verified / inferred / unknown 三栏；未知项显式列出，CC 只问这些。无 profile 或无 adapter 时仍返回 ok（fallback=True）。
- `build`/`run`/`deploy`/`debug`：只读自己需要的字段；缺字段返回 `env` 错误 + `next_actions`，不猜。

---

## 6. 无痕与数据

- profile 存 `data/workspaces/<name>_<hash>/profile.yaml`，不写项目；是执行层唯一来源。
- `data/` 包含 profile/db/ledger/artifacts/collect/index；**项目记忆（knowledge/cases/references）在 `vault/projects`（已迁移）**。`data/` 可删可重建，`vault/` 不可丢。
- `clean --purge --global-cache` 只删 `data/`，**不删 `vault/`**；迁移已完成，data 里的旧 knowledge/cases/references 可安全清理（如需保留先备份）。
- **公司数据隔离（W6-3）**：`company.data_root` 存在时，ledger/collect 等写 `<data_root>/workspaces/<name>_<hash>/`；`aiflow company show --profile <p>` 查看解析结果；`aiflow company purge --data-root <p>` 默认 dry-run，只删 `<data-root>/workspaces`（危险路径拒绝），不删 models/其他资产；同时清 `vault/projects/<company>`。
- 不把公司项目复制进 aiflow；`root` 指向原路径。
- 不把密码/密钥写进 profile；用环境变量/SSH key。
- 旧路径兼容：`.aiflow/profile.yaml` 仍可读，但默认写工具侧。

---

## 7. 新增 adapter（build/run/deploy/debug）

> 先判断 profile 字段能否表达；能表达就不要写 adapter（PROFILES §1）。

1. **文件与自动发现**
   - build：`aiflow/tools/build_<name>.py`；deploy：`aiflow/tools/deploy_<name>.py`。
   - `aiflow/tools/adapters.py` 按 `build_`/`deploy_` 前缀自动 import，不需要维护名单；cmake 是 `tools/build.py` 内的特例。
2. **注册**
   - `@registry.register_adapter(category, name, description=..., actions=(...), required_fields={...})`。
   - `actions` 只能是 `ADAPTER_ACTIONS` 的子集（`detect/validate/build/run/deploy/debug/collect`）；声明的 action 必须有同名方法。
   - deploy adapter 必须继承 `aiflow/tools/deploy.py::DeployAdapter`；build adapter 实现 `build()`。
3. **字段**
   - `required_fields` 是 `{side: (field, ...)}` 或 adapter 自定义结构；`validate()` 返回缺失字段列表。
   - 只读自己需要的 profile 字段；缺字段返回 `env` 错误 + `next_actions`，不猜。
4. **project.type 映射**
   - 新类型加入 `aiflow/tools/init.py::KNOWN_PROJECT_TYPES`；默认 adapter 加入 `_BUILD_ADAPTER_BY_TYPE`。
   - 对应 workflow 的 `selection/requires` 同步（`aiflow/workflows/*.yaml`）。
5. **模板与测试**
   - 真机参数放 `profiles/templates/<name>-v2.yaml`，不要提交公司配置。
   - 跑 `test_adapter_contract`、`test_project_type_mapping`、对应 unit 测试、`test_doctor_v2`（capability 清单）。
6. **不变量**
   - 不在核心 dispatcher 里加 `if adapter == ...` 分支；扩展只靠新文件 + registry。
   - adapter 没有 `docs/schema/*.yaml` 契约；必填字段由 registry `actions`/`required_fields` 与 adapter `validate()` 定义。
- build adapter 默认把产物写到 profile `build_dir`（工具侧），不写项目根；**若 profile 省略 `build_dir`，qmake adapter 会落到 `<root>/build`**，所以 profile 必须显式设置。若工具链必须写项目树（如 PlatformIO `.pio`），在文档注明。

---

_历史：v4.2（2026-12-02）profile 留 data、记忆迁 vault；project.type 交叉引用修正；qt-qmake `init` 生成 v2 `build.host` 骨架；W6-3 company/purge。_