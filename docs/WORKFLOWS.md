# 真实闭环：工具应该怎样接手、构建、运行、调试

> 📋 层级：L1 操作｜状态：✅ 当前有效｜必读：做 W1-W3 时读｜最后更新：2026-11-25
> **用途**：把三条真实项目路径写成可执行的闭环；新对话照着做，不需要重新摸索。
> **上位文件**：`docs/PLAYBOOK_NEW_COMPANY.md`（先工具后测试再自己查）、`docs/PROFILES.md`（配置）、`docs/ROUTE.md`（W1-W3）。

---

## 0. 两种模式

- **evidence（默认）**：工具只做 brief/doctor/build/run/deploy/serial/debug/logs，返回结构化证据；CC 负责分析/决策。
- **evidence workflow（可选）**：CLI/daemon 可用 `start_workflow` 跑确定性证据链（collect → retrieve → analyze(规则) → locate → summarize）；MCP 侧必须显式 `workflow(action="start", mode="autonomous", ...)`。**不调 LLM、不生成补丁、不自动烧写**；CC 负责分析/修复。

**所有闭环的共同原则**：
1. 先 `brief`/`doctor`，再动手。
2. 每条命令来自 profile，不猜。
3. 不可逆动作（flash/deploy/restart）前确认。
4. 每个结论带证据；证据不足说"未验证"。
5. 工具失败先看 `errors`/`raw_tail`/`next_actions`，再自己查。
6. 不写公司仓库。

> **命令状态**：`aiflow brief / build --host/--target / run / deploy(flash) / debug / serial / collect` 已可用（W1-W5-1）；当前可用命令见 `docs/ROUTE.md` §0.1。

---

## 1. D8013：Qt/Linux + RK3568

### 1.1 接手

```bash
aiflow brief /opt/App/Temp/V025/FIRMWARE
aiflow doctor --profile data/workspaces/D8013_4c091c10/profile.yaml
```

**brief 应输出**：
- 项目类型：`qt-qmake`；`.pro` 路径；`CONFIG -= qt`（C+SDL2+uC-GUI）。
- host kit：Qt 5.14.2，`-spec linux-g++`，`DEFINES+=X86`。
- target kit：TQ3568，Qt 5.15.4，`-spec linux-arm-gnueabi-g++`，`DEFINES+=OLD_ARM`，sysroot。
- 目标：`192.168.31.172`，root，`/userdata/D8013/Firmware`。
- 服务：`main_application`，env（DISPLAY/XAUTHORITY/LD_LIBRARY_PATH/QT_QPA_PLATFORM）。
- 调试：gdbserver `/usr/bin/gdbserver`，主机交叉 gdb 11.2，sysroot。
- core：apport + `LimitCORE=infinity`；`coredumpctl` 缺失。
- 未知：无（或串口/权限）。

### 1.2 构建

```bash
aiflow build --profile <p> --host      # 产出 build-host/D8013.bin
aiflow build --profile <p> --target    # 产出 build-target/D8013.bin
```

**必须与 Qt Creator 一致**：
- host：`<Qt5.14.2>/qmake ../D8013/D8013.pro -spec linux-g++ CONFIG+=debug CONFIG+=qml_debug DEFINES+=X86`
- target：`<TQ3568>/qmake ../D8013/D8013.pro -spec linux-arm-gnueabi-g++ CONFIG+=debug CONFIG+=qml_debug DEFINES+=OLD_ARM`
- `make -j`
- **sysroot**：TQ3568 的 qmake 不支持 `-sysroot`；sysroot 由 kit 的 mkspec/`QT_SYSROOT` 自动注入 Makefile（`CFLAGS/CXXFLAGS/LFLAGS`），profile 的 `build.sysroot` 只用于 doctor/debug。

**证据**：退出码、错误摘要、完整 log artifact、defines/spec/qmake 版本、产物架构（`file D8013.bin`）。

### 1.3 运行 x86

```bash
aiflow run --profile <p> --host
```

参数来自 Qt Creator `RunConfiguration.Arguments`：
`-i "DEFINES+=X86" -i -v101b -GGPIO0_B1 GPIO0_B1`
工作目录：`build-host`。
- GUI 程序会长期驻留：默认前台执行并按 `--timeout` 超时（状态 `timeout` 是诚实结果）；需要常驻时用 `--background`，返回 pid + 工具侧日志路径。
- target 运行等价于 `systemctl restart`，必须过 `restart_service` policy（ask/deny 阻断），随后 settle、`is-active`、`journalctl --since`。
**证据**：exit code、stdout/stderr、pid/log、is-active、journal 尾部。

### 1.4 部署 + 重启服务

```bash
aiflow deploy --profile <p>
```

流程：
1. 校验 artifact（`D8013.bin`）。
2. scp 到 `/userdata/D8013/Firmware/.D8013.bin.aiflow-<uuid>.tmp`。
3. `ssh mv -f` 原子替换。
4. `systemctl restart main_application`（policy 检查）。
5. 等待 `settle_seconds`。
6. `systemctl is-active main_application`。
7. `journalctl -u main_application --since <board_time>` 抓本次日志。
8. 失败返回 `deploy` + next_actions，不假装成功。

**证据**：remote_path、is-active、journal 尾部、board started_at/completed_at。
- artifact 可相对 `project.root` 或 `build_target/build_host.build_dir`；先找存在的那一个。
- `journalctl --since` 用 **restart 前**的板子本地时间，避免漏掉启动日志。
- 实测：D8013 旧进程忽略 SIGTERM，systemd 会在 stop-sigterm 超时后 SIGKILL；新进程仍会正常启动，`is-active` 为判据。

### 1.5 日志 / 内核

```bash
aiflow logs --profile <p> --service main_application
aiflow dmesg --profile <p>
```

**证据**：压缩摘要（错误/警告/首尾）+ 完整 artifact。

### 1.6 远程调试

```bash
aiflow debug --profile <p> --pid <pid>
aiflow debug --profile <p> --process <name>
# 都不传时用 deploy.service 的 MainPID
```

流程：
1. 目标板：`gdbserver --once --attach 0.0.0.0:<port> <pid>`。
2. 主机：`aarch64-embedsky-linux-gnu-gdb build-target/D8013.bin`。
3. `set sysroot target:`（默认 `debug.target.sysroot_mode=target`，从板端读库；可回退 `local` + `set sysroot <local>`）；`target remote 192.168.31.172:<port>`。
4. `info threads` / `thread apply all bt` / `info registers`。
5. `detach`（不杀进程）；gdb 退出后 `--once` 的 gdbserver 自动退出，`kill` 兜底。

**实测**：19 线程；符号化到 `NetE.c:435`、`main.c:236`、`winMain.c:3790`；`set sysroot target:` 解决了本地 sysroot 缺 `lib/aarch64-linux-gnu` 的 `??`。

**证据**：线程列表、全线程栈、寄存器、符号化函数名；artifact。

### 1.7 core / 崩溃

- 优先：识别 `/var/crash/*.crash`（apport）；同时读 `systemctl show <svc> -p LimitCORE`，不要把 SSH shell 的 `ulimit -c=0` 误报成服务禁用。
- `.crash` 是 apport 元数据，不是 ELF core：`core_dump_backtrace` 不伪装栈，返回 `apport-unpack`（写板端 `/tmp`，需批准）或 gdbserver 的下一步。
- 回退：`aiflow debug` gdbserver attach 抓活进程栈。
- 不改公司设备的 `ulimit`/`core_pattern`，除非用户批准。
- **证据**：apport_detected、`.crash` 路径、service LimitCORE、崩溃信号/栈/fault address、版本。

### 1.8 验收

- [x] host/target build 命令与 Qt Creator 一致，产物正确（x86-64 / aarch64）。
- [x] x86 run 参数一致（前台超时/后台 pid+log）。
- [x] deploy 后服务 active，hash 一致；journal 抓取（本次启动行缺失已记录）。
- [x] gdbserver debug 能抓全线程栈（19 线程，符号化）。
- [x] core 能找到 apport crash；`.crash` 诚实返回 unpack/gdbserver 下一步。
- [x] 全程不写公司仓库；profile/日志在工具侧。

---

## 2. D500：IAR/LPC1765

### 2.1 接手

```bash
aiflow brief E:/Temp_MJ/D500/main/V218
aiflow doctor --profile <data>/D500/profile.yaml --deep
```

**brief 应输出**：
- 类型 `mcu-iar`；`.ewp` = `V218/PRJ/D500.ewp`；chip LPC1765。
- 配置 `Flash`（Release，`D500-firmware_V218.bin`）/ `Debuf_Flash`（Debug，V100）。
- IAR 版本：**7.3**（9.2 缺 `core_cmFunc.h`）；`IarBuild.exe` 路径。
- 产物：`Flash/Exe/D500.out`、`D500-firmware_V218.bin`、`D500.map`。
- JLink：`E:/soltware/j-link/self/JLink_V980/JLink.exe`；device `LPC1765`（或 Cortex-M3）。
- 串口：未知（问用户）。

### 2.2 构建

```bash
aiflow build --profile <p> --target
```

实际命令：
```
E:/soltware/Iar_v7/self/common/bin/IarBuild.exe D500.ewp -build Flash
```

**证据**：0 errors / N warnings / artifact / log tail。
**注意**：不要用 IAR 9.2 打开该工程；`doctor` 应检测 `core_cmFunc.h` 并提示用 7.3。`build_iar` 用 returncode + `Errors: N` 双判据。

### 2.3 烧写

```bash
aiflow build --profile <p> --target   # 先构建
aiflow deploy --profile <p>            # deploy.adapter=jlink，烧写
```

`deploy.jlink` 生成工具侧脚本并检查 `Verify successful.` / `Verify OK`；本版不自动 rebuild，避免误烧旧固件。
`.axf/.elf` 先用 `deploy.fromelf` 转 `.bin` 再 `VerifyBin`；拿不到校验镜像时失败关闭，不烧写。

JLink Commander 脚本：
```
device LPC1765      # 若失败改 Cortex-M3
si SWD
speed 4000
connect
halt
loadfile Flash/Exe/D500-firmware_V218.bin
VerifyBin Flash/Exe/D500-firmware_V218.bin, 0x0
r
g
exit
```

**证据**：`Verify successful.`（V9.80）或 `Verify OK`（Keil 日志）/ 复位后串口启动。
**注意**：烧写前确认板子/探针；不可逆动作按 R-Meta-9 先问。

### 2.4 串口

```bash
aiflow serial --list
aiflow serial --profile <p> --timeout 5      # 从 telemetry serial 读 port/baudrate
aiflow serial --port COM3 --baudrate 115200 --timeout 5
```

- 需要串口号/波特率（问用户；profile telemetry 可预填）。
- 当前只做读取；`--reset`（DTR/RTS 复位）留 W3/后续。

### 2.5 调试

```bash
aiflow debug --profile <p>
```

首版：
- JLink Commander `connect; halt; regs` → PC/LR/SP。
- 可选：JLinkGDBServer + `arm-none-eabi-gdb`（或 IAR 自带 gdb）→ `bt`/`info registers`/变量/断点。

**证据**：PC/LR/SP、栈、外设寄存器；artifact。
**注意**：JLinkGDBServer 的 elf 用 `D500.out`（带符号）。

### 2.6 验收

- [ ] `build` 0 errors，artifact 正确。
- [ ] JLink 烧写 `Verify OK`，复位后串口有输出。
- [ ] `debug` 能读 PC/LR/SP；至少能抓一次崩溃现场。
- [ ] 不需要改 `.ewp`；不写公司仓库。

---

## 3. HC32：Keil/HC32L110

### 3.1 接手

```bash
aiflow brief E:/aiflow/test/wirelessLed
aiflow doctor --profile <data>/HC32/profile.yaml --deep
```

**brief 应输出**：
- 类型 `mcu-keil`；`.uvprojx`；targets `Gateway`/`Node`；device HC32L110C4UA。
- UV4 5.41；ARMCC 5.06；输出 `Objects/wirelessLed.axf`。
- JLink V9.80；device `Cortex-M0`；烧写脚本已验证。
- 串口：未知（问用户）。

### 3.2 构建

```bash
aiflow build --profile <p> --target   # profile.build.target_name = Gateway
```

实际命令：
```
UV4.exe -b wirelessLed.uvprojx -t Gateway -j0 -o Objects/build_Gateway.log
```

**证据**：0 Error(s) / N Warning(s) / axf / log。
**注意**：构建前删旧日志（P1-16）；烧写前也删旧 flash log（W3 已修）。

### 3.3 烧写

```bash
aiflow deploy --profile <p>            # deploy.adapter = jlink（或 keil）
```

JLink Commander：
```
device Cortex-M0
si SWD
speed 4000
connect
halt
loadfile Objects/wirelessLed.axf
VerifyBin <fromelf 产出的 .bin>, 0x0
r
g
exit
```

**证据**：`Downloading file ... O.K.` + `Verify successful.`。
（`.axf` 先用 `deploy.fromelf` 转 bin；现有 `UV4 -f` 也可用。）

### 3.4 串口 / 调试

- 真机：COM17（CH340）/ 9600，`aiflow serial --port COM17 --baudrate 9600 --timeout 5`。
- 抓到 `=== SIM1 GATEWAY ===` / `STATUS: NOT PAIRED` / `RF: CH=60 ...`。
- 调试首版：JLink Commander `regs`（PC/LR/SP）；可选 JLinkGDBServer + gdb。

### 3.5 验收

- [x] `build --target Gateway` 0 errors。
- [x] JLink 烧写 `Verify successful.`（VerifyBin）。
- [x] 串口有启动日志（COM17/9600）。
- [x] `deploy` 前有 policy/确认。
- [x] `.mcp.json`/`CLAUDE.md` 残留移入工具侧备份（未删除，可恢复）。

---

## 4. 新增一个项目/闭环

1. **先 brief/doctor**：看现有 adapter 能否表达。
2. **能表达**：只写 profile；用 `docs/PROFILES.md` 模板；跑 doctor 验证。
3. **不能表达**：写薄 adapter（见 `docs/extending.md`）；不改核心。
4. **加测试**：`tests/contract` 用 mock 命令断言；不要依赖真实硬件。
5. **更新文档**：`docs/PROFILES.md` 加例子；`docs/WORKFLOWS.md` 加闭环；`docs/ROUTE.md` 记录状态。
6. **不要**：复制项目、写 `.mcp.json`/`.aiflow`、改工程文件、把密码写进 profile。

### 4.1 workflow 选链与 requires（W4-2）

- 选链来自 `aiflow/workflows/*.yaml` 的 `selection` 段，**不在 Python 里写死前缀**：

  ```yaml
  selection:
    intents: [debug_crash]
    project_types: [mcu-keil, mcu-iar, mcu-gcc, mcu-platformio]
  ```

- `requires.project_type` 必须覆盖 `selection.project_types`（契约测试 `tests/contract/test_project_type_mapping.py`）。
- `summary` 声明摘要渲染器键（如 `debug_crash` / `git_merge` / `qt_debug_crash`）；未声明或未知键回退 generic，核心不按 workflow 名硬编码（P2-2）。
- `requires.profile_fields` 是 AND；`requires.profile_fields_any` 每组 OR，用于同时兼容 v1 `build.keil.*` 与 v2 `build.target.*`。
- `init` 可能返回的每个类型必须映射到 workflow/build adapter，或显式"无闭环"；新增类型时补映射或声明。

---

## 5. 失败处理

| 现象 | 先做什么 | 再做什么 |
|---|---|---|
| build 失败 | 看 `errors`/`raw_tail`，定位第一条错误 | 检查 profile 命令/kit/版本；必要时自己跑最小命令 |
| flash 失败 | 看 JLink 输出（未连接/device 不对/电压） | 问用户板子/探针/供电；改 `device`/`speed` |
| deploy 失败 | 看 scp/mv/restart 哪一步 | 检查目标目录/服务/policy；不要反复重试 |
| 服务不 active | `systemctl status`/`journalctl` | 看应用日志/依赖库/env；必要时回滚 |
| debug 连不上 | gdbserver 端口/进程/权限 | 换端口；确认 gdbserver 已启动；问用户 |
| 栈不符号化 | sysroot/elf/符号路径 | 用带 `-g` 的构建；确认 `D8013.bin`/`D500.out` 是符号文件 |
| core 找不到 | `/var/crash`/apport/LimitCORE | 用 gdbserver attach；不要改生产设备配置 |

---

_最后更新：2026-11-19｜W4-2：新增 §4.1 workflow selection/requires 契约（选链外置、profile_fields_any）；上一版新增 D8013 / D500 IAR / HC32 Keil 三条真实闭环。_