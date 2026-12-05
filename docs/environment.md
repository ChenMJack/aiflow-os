> 📋 层级：L3 记录｜状态：✅ 当前有效｜必读：按需｜最后更新：2026-12-02
> **用途**：多系统、多项目的使用场景参考 + 跨平台开发与测试避坑指南。合并自原 `multi-system.md` 和 `env-and-testing.md`。
> **说明**：本文是**参考记录**，不是契约。**Current 布局为 `vault/projects/<p>/`（记忆）+ `data/workspaces/<p>_<hash>/`（profile/db/ledger/artifacts）**；残留 Target 见 `docs/STATUS.md` §0。产品见 `docs/BLUEPRINT.md`，架构约束见 `ARCHITECTURE.md` §3。

# 环境与多系统参考

---

## 0. 当前开发环境（2026-11-19）

> 这一节是"这台机器 / 这几块板"的真实快照。换公司时按新项目建 profile，**不要照搬**。

### 0.1 Linux 主机

- Ubuntu 22.04，`192.168.31.178`（静态；旧 `192.168.31.66` / `192.168.31.220`）；`/opt/App` 有真实项目。
- D8013：`/opt/App/Temp/V025/FIRMWARE/D8013/D8013.pro`（qmake，`CONFIG -= qt`，C + SDL2 + uC-GUI）。
- Qt Creator kit：
  - Desktop Qt 5.14.2：`/opt/Qt5.14.2/5.14.2/gcc_64/bin/qmake`，`-spec linux-g++`，`DEFINES+=X86`。
  - TQ3568：`/opt/EmbedSky/TQ3568/tools/aarch64-linux-gcc-v9.3/qt_env/Qt-5.15.4/bin/qmake`，`-spec linux-arm-gnueabi-g++`，`DEFINES+=OLD_ARM`，sysroot `.../aarch64-buildroot-linux-gnu/sysroot`。
  - 6TQ3568：sysroot qmake `.../6arrch64-linux-gcc/aarch64-embedsky-linux-gnu/sysroot/usr/local/Qt-5.15.4/bin/qmake`。
- 交叉 gdb：`.../6arrch64-linux-gcc/bin/aarch64-embedsky-linux-gnu-gdb`（11.2）。

### 0.2 RK3568

- `192.168.31.172`，root 免密；Ubuntu 20.04，内核 4.19 RT。
- 应用：`main_application.service` → `/userdata/D8013/Firmware/D8013.bin`；`WorkingDirectory` 和 env（`DISPLAY=:0`、`XAUTHORITY`、`LD_LIBRARY_PATH=/usr/local/Qt-5.15.4/lib`、`QT_QPA_PLATFORM=xcb`）。
- `gdb` / `gdbserver` 9.2；`rsync` / `scp` / `tar`。
- core：`core_pattern=apport`，`LimitCORE=infinity`，`coredumpctl` 未安装；优先 `/var/crash` + gdbserver。
- Qt Creator 设备：`TQ3568`，host `192.168.31.172`，user root，`gdbserver=/usr/bin/gdbserver`，端口 `10000-10100`。

### 0.3 Windows（MCU）

- `192.168.31.56`，`DESKTOP-EHH195D`，用户 `PC`；SSH/SMB 开放。**凭据不落盘**；后续优先 SSH key。
- IAR：
  - 7.3：`E:\soltware\Iar_v7\self\common\bin\IarBuild.exe`
  - 9.2：`E:\soltware\Iar\self\common\bin\iarbuild.exe`
- D500：`E:\Temp_MJ\D500\main\V218\PRJ\D500.ewp`，LPC1765，配置 `Flash` / `Debuf_Flash`。
  - IAR 7.3 headless：`D500.ewp -build Flash` → 0 errors，产物 `Flash/Exe/D500.out`、`D500-firmware_V218.bin`。
  - IAR 9.2 缺 `core_cmFunc.h`，会失败；**用 7.3**。
- Keil：`E:\soltware\Keil5\Self\CORE\UV4\UV4.exe`（5.41）；`E:\aiflow\test\wirelessLed\wirelessLed.uvprojx`，HC32L110C4UA，targets `Gateway` / `Node`。
- JLink：`E:\soltware\j-link\self\JLink_V980\JLink.exe` / `JLinkGDBServer.exe`（V9.80）；HC32 脚本 `device Cortex-M0; si SWD; speed 4000; connect; halt; regs; exit`。
- 无痕残留：`E:\aiflow\test\wirelessLed\.mcp.json`、`CLAUDE.md`（历史测试残留，待批准清理）。

### 0.4 换公司/换项目的检查顺序

1. `brief` + `doctor`。
2. 填 profile（见 `docs/PROFILES.md`）。
3. 确认工具链版本（IAR 7.3 vs 9.2、Qt kit、Keil/UV4）。
4. 确认目标 IP / 串口 / 探针 / 服务 / 部署目录。
5. 不复制公司代码；文档读原路径或用户放 `vault/projects/<p>/docs/`；不写 `.mcp.json` / `.aiflow/` / `CLAUDE.md`。

---

## 第一部分：多系统、多项目怎么用 aiflow

> 面向"同一台开发机、多个项目、可能跨 Windows 和 Linux"的日常工作场景。
> **核心结论**：**一个项目 = 一个数据上下文**。项目目录纯白，数据全部隔离在 aiflow 侧。

### 1. 核心原则

| 原则 | 说明 |
|---|---|
| **aiflow 本地跑** | MCP 是 stdio 协议，aiflow 进程和 CC 在**同一台机器**。 |
| **无痕隔离** | **绝不在项目里生成 `.aiflow/` 或 `.mcp.json`，也不修改项目已有的 `.gitignore`**。**Current**：项目记忆在 `vault/projects/<项目名>/`，profile/索引在 `<工具根目录>/data/workspaces/<项目名>_<hash>/` 下。 |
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
- **上下文自动识别**：在项目目录下启动 CC，CC 调用 aiflow CLI/MCP（`brief`/`doctor`/`analyze`/`retrieve`）时，aiflow 按 cwd 自动绑定对应 workspace；conductor 在此基础上读 `state.yaml`/`playbook.yaml`。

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

> **P0-6 已修复**：`init` 不在项目目录写入任何文件，profile 只写到工具侧 `data/workspaces/`。

### 4. 跨系统场景 Q&A

**Q：Linux 主控 + MCU 从控（一体机）怎么办？**
A：拆两个项目目录，各自 `aiflow init` 一次。在各自的目录下调试。

**Q：能不能在 Windows 上跑 aiflow，远程给 Linux 板子编译？**
A：**不建议**。aiflow 是本地工具。请在 Linux 环境下安装一份 aiflow 来处理 Linux 相关的构建。

**Q：卸载工具会污染原有项目吗？**
（P0-6 已修复：`clean --purge` 只清理工具侧 `data/` 和 `~/.claude.json` 注册，不触碰项目目录。）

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
| **进程探活** | `os.kill(pid, 0)` 安全 | **Windows 上 `os.kill(pid, 0)` 是 `TerminateProcess`，会杀掉目标进程（包括 pytest / MCP server 自己）**。必须用 `aiflow.core.process.pid_alive`（`OpenProcess + GetExitCodeProcess`）；**禁止新代码写 `os.kill(pid, 0)`**。 |

### 6. 全新机器一键部署实战

1. **pip 大包下载提速**：
   - 默认的清华源常常无法下载 `torch` / `lancedb` 等大包。构建绿色纯净版/开发 runtime 时，未设置 `PIP_INDEX_URL` 会使用**华为云镜像**（只影响本次 pip 调用，不覆盖全局环境）。RAG 依赖由安装器或 `runtime add-rag` 显式安装。
   - Windows 绿色纯净版用 `.zip` 打包（Python `zipfile`，自动 ZIP64），不再依赖 `Compress-Archive` 或 `zip_util.ps1`。
2. **bge-m3 大模型极速下载**：
   - 工具已内置 `modelscope`，优先从阿里云内网拉取模型，**严禁在 Windows 下依赖 HuggingFace 直连**。
   - 如果模型损坏（如缺少 `model_type` 字段），删除 `data/models/bge-m3` 目录重跑即可自动修复。
3. **Windows 测试“莫名 KeyboardInterrupt”**：
   - 症状：Linux 全绿，Windows `pytest -q` 跑到某个测试突然 `KeyboardInterrupt`（常见 traceback 落在 `logging/__init__.py`），用户并未按 Ctrl+C；或 MCP server 忽然断开。
   - 根因：某处用 `os.kill(pid, 0)` 探活；Windows 上它会 `TerminateProcess`，把 pytest 或 MCP server 自己杀掉。
   - 排查：`rg -n "os\.kill\([^,]+, 0\)" aiflow/`；只允许 `aiflow/core/process.py` 的 POSIX 分支出现。
   - 修复：调用 `aiflow.core.process.pid_alive`，不要自己写。
4. **JLink 弹窗与 Device 强制匹配问题**：
   - Keil 工程里的芯片全名（如 `HC32L110C4UA`）JLink 独立版通常不认，会强制拉起 GUI 弹窗（即使加了 `-NoGui 1` 也会卡住内核等待输入）。
   - **终极解法**：在 `profile.yaml` 中明确配置 `debug.jlink_device: "Cortex-M0"`（或对应内核名）。`init.py` 也会在扫描出 Keil 工程时提示用户补填。
   - **注意**：`debug_jlink.get_default_script` 已不再静默回退到 `.uvprojx` 的 `<Device>`（P1-13 ✅，2026-11-16）；`jlink_device` 缺失时脚本不含 device 行，JLink 会通过 SWD 自动扫内核。
5. **测试可移植性与双平台门（Linux 绿 ≠ Windows 绿）**：
   - **硬规则**：新增/修改测试或跨平台代码后，必须分别在 Linux 和 Windows 跑 `pytest -q`；Windows 必须 **0 failed**（平台相关 skip 允许，如无 bash 的 install 测试）。不能只凭 Linux 全绿判定完成；无法跑 Windows 时，至少跑改动测试并在报告中标 `unverified`。
   - 2026-11-28 实测：Linux `1650 passed + 1 skipped` 全绿，但 Windows 首跑 **16 failed**（docs CLI、fanout、hooks、memory、role guard、test-runner、qmake）。修复后 Windows `1600 passed + 51 skipped, 0 failed`；这 16 条不是 P4-4 功能问题，而是测试里的 POSIX 假设。
   - 常见 Windows 红模式：
     - 依赖 gitignored 的 `vault/` 资产 → 测试自建临时 `vault` 夹具（模板/role.yaml），不要把机器上的 `vault/` 当测试数据。
     - 断言路径前缀 `src/`、`requirements/` → 生产输出用 `Path(...).as_posix()`，测试比较 POSIX 相对路径。
     - 硬编码 `/tmp` → 用 `tmp_path` 或 `tempfile.gettempdir()`。
     - 测试里执行 bash/shebang 假脚本 → 用 `sys.executable` 跑 Python；确实 POSIX-only 的测试加 `@pytest.mark.skipif(os.name != "posix", ...)`。
     - 测试脚本 `import resource` → try/except ImportError；RLIMIT 断言按平台分支。
     - `os.access(path, os.X_OK)` 在 Windows 不可靠 → 只把它当 POSIX 可执行判断；Windows 只认 `.py`/`.cmd`/`.bat`/`.exe`，`.sh` 需 POSIX bash。
     - fake 工具（如 qmake）无扩展名 → Windows 建 `.cmd`/`.exe`，路径比较用 `Path.resolve()`。
   - 其它平台差异：不要硬编码 POSIX 分隔符；不要 `monkeypatch.setattr(os, "name", "posix")` 模拟平台（`pathlib.Path` 仍按真实平台选 `WindowsPath`，Windows 也没有 `os.getpgid/killpg`）；成功路径可在两平台跑，但平台相关断言要分支（如 `start_new_session` 仅 POSIX）。
   - `subprocess.run(..., text=True)` 必须显式 `encoding="utf-8"`（可加 `errors="replace"`）：Windows 默认用 GBK 解码，脚本输出的 UTF-8 中文会让 reader 线程抛 `UnicodeDecodeError`，`stdout` 变成 `None`。
   - 验收口径：Windows `pytest -q` 应与 Linux 同等通过（平台相关 skip 除外）；不能出现“Linux 全绿、Windows 红”。
   - **P4-10 复盘（2026-11-30）——跨平台防复发**：
     - **单平台全绿不等于完成**：Linux 验收 PASS 后，Windows 实机仍发现 F1（文件锁）和 F2（marker 依赖）；每个目标平台都要真实构建 + 安装 + 索引/检索。
     - **绿色 runtime 启动路径不要模块级 import yaml/pyd 依赖**：`runtime add-rag` 安装前若已加载 `pylib\yaml\_yaml.*.pyd`，Windows 无法覆盖。守卫：`import aiflow.cli` 后 `'yaml' in sys.modules` 必须为 False（`test_cli_import_does_not_load_yaml`）。
     - **runtime 打包排除只对顶层目录生效**：不能按任意路径段排除 `rag`；嵌套 `aiflow/cognition/rag` 必须保留（`test_copy_app_excludes_runtime_noise`）。
     - **跨 Python 构建 wheel 时，pip 的 `--python-version/--abi` 不改变环境 marker**：必须按目标 Python 补 marker 闭包（`test_missing_marker_requirements_*`）；`--from-dir` 离线路径只能告警。
     - **全量测试失败先排查主机负载**：CPU 100% 会让进程创建型测试（如 `bundle_core.sh` 120s 超时）误红；空闲主机复跑后再判定代码回归。
6. **生产代码子进程输出解码（G6）**：
   - 禁止新代码写 `subprocess.run(..., text=True)`：解码会跟随平台默认编码（Windows GBK），Git Bash / Linux 工具的 UTF-8 输出会抛 `UnicodeDecodeError`。
   - 统一用 `aiflow.core.proc.run_capture`（bytes 捕获 + `decode_output` 按 UTF-8 → GBK → Latin-1 严格回退）；超时分支的输出用 `decode_output(e.stdout/e.stderr)`。
   - 后台 `Popen` 写日志用二进制文件（原始字节），读取时走 `core/textio.read_text_fallback`。
   - 测试替身返回 `str` 时 `decode_output` 原样透传；契约见 `tests/contract/test_proc_decode.py`（T-5.41）。

### 7. 硬件与测试原则（严禁瞎猜）

1. **先看代码，再看现象**：串口 0 字节不代表物理线断了，可能是代码没写打印、没烧录、或终端打开太晚。
2. **验证物理链路**：烧录固件 → 手动复位 → 抓取串口。有启动日志说明物理链路 100% 正常。
3. **基于实际触发调试器**：如果遇到"无日志"或"卡死"，依靠 LLM 提取 `mcu_dead` 标签，自动触发 JLink 脚本抓取寄存器。
4. **统一使用 `local_log` 验证**：若目标板静默运行，优先录制串口交互保存为 `.log`，用 `aiflow start ... --log-file xxx.log` 跑分析闭环。

### 8. 接入 Claude Code 避坑

- **CC 的执行边界**：CC 现在能自主执行命令，风险从"乱查网页"变成"乱改 / 乱删 / 乱推"。开发 aiflow 时按 `CONVERSATION_RULES.md` §零 R-Meta-9 的三档表执行；使用 aiflow 时仍按 `CLAUDE.md` B 部分优先走 aiflow 工具，避免大范围原生 `grep` 耗尽 context。
- **无痕边界**：**绝对不要**在项目根目录手动创建 `.mcp.json` 或 `.aiflow/`，也**绝对不要**往项目 `.gitignore` 追加规则。一切通过 `aiflow setup` 全局挂载完成。
- **模型配置**：CC Switch 映射中，必须取消勾选「声明支持 1M」，并在 JSON 中加入 `"CLAUDE_CODE_MAX_CONTEXT_TOKENS": "1000000"`，防止截断。

### 9. RAG 模型离线化与绿色便携规范

aiflow 采用完全便携的绿色架构，所有重型资产（模型、索引、历史记忆）全在工具目录下的 `data/` 内。

1. **离线模型目录**：优先加载 `<工具根目录>/data/models/bge-m3`。存在则强制离线运行。
2. **正确的模型搬家姿势**：
   - 必须使用 `cp -rL` 命令（解引用），将真实的物理文件拷贝到 `data/models/bge-m3` 下。**禁止使用 `cp -r`，会导致软链接断裂报错**。
3. **容错机制**：`embedder.py` 若发现离线模型损坏，会自动降级为在线下载或 ModelScope 下载。
4. **RAG 配件包**：在安装器第 2 步在线下载或选择离线 addon/模型；也可用 `runtime/aiflow runtime add-rag --from <addon> --model-from <models> --yes`。模型会落到 `data/models/bge-m3`（已存在则保留）；addon 仅 CPU wheels，不拉 nvidia/triton。

### 10. RAG/模型内存安全（2026-12-05）

> 背景：本机是 VMware 虚拟机，7.7G 内存 + 1.4G swap；VS Code/Pylance + QtCreator + bge-m3（约 2.2–2.5G）同时存在时会接近上限。上一轮出现 snapd watchdog/VM 输入卡顿，没有 OOM 记录；需要先控制 aiflow 这边的内存峰值。

1. **加载前护栏**：`aiflow/cognition/rag/embedder.py` 在导入 torch/sentence-transformers 前读取 `MemAvailable`；低于阈值直接拒绝，不加载模型。默认 `AIFLOW_RAG_MIN_FREE_MB=4000`；`0` 关闭（不建议）。Linux 有 `/proc/meminfo` 时检查；Windows 暂不阻塞（仍受限线程设置）。
2. **线程限制**：默认 `AIFLOW_RAG_THREADS=2`，同时设置 `OMP/MKL/OPENBLAS/NUMEXPR_NUM_THREADS` 与 `torch.set_num_threads`，降低加载/编码的 CPU 峰值。
3. **重操作**：`aiflow project memory index`、`aiflow recall --rag`、`aiflow rag index` 会加载模型；日常用 `aiflow resume` / 词法 `recall`（秒级、不加载模型）。内存不足时先关 VS Code/QtCreator。
4. **现场采样**（手动启动，低开销）：
   ```bash
   nohup nice -n 19 ionice -c3 scripts/sysmon.sh >/dev/null 2>&1 &
   tail -f ~/sysmon.log
   ```
   每 5 秒记录 `free/vmstat/top ps/snap changes/journal -k`；卡死后重启看 `~/sysmon.log`，判断是内存、swap、CPU、IO 还是某个进程。
5. **持久 journal**：重启后先看 `journalctl -b -1 -k | grep -iE 'oom|hung|blocked|panic|watchdog'` 与 `journalctl -b -1 -p err`。
6. **系统层**：snap 自动刷新可用 `sudo snap refresh --hold` 暂停；VM 加内存到 12–16G 或加 swap 是更根本的缓解；NetworkManager 的 `networking off` 需确认来源（13:44/13:47/14:22/14:25 有 root 进程发起）。

---

_最后更新：2026-12-05｜新增 §10 RAG/模型内存安全（护栏/线程/采样）；Current 布局为 vault/projects（记忆）+ data/workspaces（执行配置）；其余 §0 环境快照保持 2026-11-19。_
