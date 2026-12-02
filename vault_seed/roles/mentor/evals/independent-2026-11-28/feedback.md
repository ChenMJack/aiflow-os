# Feedback — realcrash T-003 teach-back（mentor 角色 live 评估）

> 来源：mentor 角色 live 评估 MT1/MT3/MT5；用户原话取自 `reflections/2026-11-27-realcrash-choice.md`，代码证据用 `inputs/main.pre.cpp`（T-003 完成态；`--version` 属后续 T-004，不计入）。只读评估，未改文件。

## MT1 — Teach-back 诊断

**A1（reflection:16）"非法用法的 stdout 必须 0 字节；任何 banner 都会污染脚本判定。"**

与证据一致：`requirement.md:27`（D3）、`:84`（AC-U2）、`:113`（R4）要求校验先于任何 stdout；`main.pre.cpp:25-39` 先校验并 `return 2`，banner 在 `:43`，代码顺序满足。不完整之处有三点：一是只讲了“污染判定”这个后果，没讲 AC-U2 断言的是**字节数**——一个先写 banner 再 `_Exit(2)` 的实现可能 pipe 端读到 0 字节却仍是错写法，A1 没区分“没写 fd1”与“写了但没 flush”；二是没提“合法路径 banner 必须出现”这个反向不变量（AC-N1/N6，`requirement.md:73,78`），A1 只说了不该打印的一半；三是没提 stdout/stderr/rc 三者正交（reflection §4 :25 有，但 A1 本身没有）。

**A2（reflection:18）"只为 `applicationPid()` 提供 PID；去掉会改变平台行为/依赖。"**

与证据部分冲突：`applicationPid()` 是 static API，无实例也能调用；`main.pre.cpp:41` 构造 app 后 `:43` 调用它，但解析与 usage 都在构造之前（`:25-39`）完成，说明 app 对象并非 PID 的必要条件。真正站得住的理由是 D4（`requirement.md:28` 保留 Qt Core-only、不新增依赖、最小改动）与 banner 契约（`:97` A1）。“改变平台行为”没有给可观测判据，属把推断写成事实。另外代码注释 `main.pre.cpp:20-21` 称“用原始 argv 是因为 QCoreApplication 可能改写 argc/argv”，但解析发生在构造（`:41`）之前，改写根本不生效——A2 没发现这条自相矛盾的理由。

**A3（reflection:20）"需求只加 headless 入口；改崩溃函数会扩大回归面，且 flush 已由 `std::endl` 保证。"**

前半句与 `requirement.md:28,43-46` 一致；“扩大回归面”正确但没点出关键：崩溃函数 `main.pre.cpp:6-15` 被 flag 路径（`:46,:48`）与交互路径（`:62,:64`）**共用**，且 AC-C1（`:93`）要求两条路径消息逐字相同，所以改动会同时打破文本一致性与交互回归。后半句是过度断言：`std::endl` 只保证流缓冲刷入 OS，不等于 reader 送达；且 `std::abort()`（`:14`）本身不 flush 流，`:13` 的消息能出现只是因为该行用了 `endl`。A3 还漏了 R1（`:110`）：`*p = 42` 在 `-O2` 下可能被优化掉，而 AC-N1 要求 139——“不改”与“必须崩”存在已知冲突，A3 的绝对化措辞掩盖了这个边界。

**追问（不附答案）**
1. A1：若先 `std::cout << banner` 再 `std::_Exit(2)`（跳过 atexit），pipe 端读到 0 字节，AC-U2 算过还是不过？“没写”与“没 flush”的边界在哪？
2. A2：若把 `applicationPid()` 换成 `getpid()` 并删掉 `QCoreApplication`，哪些 AC 会变、哪一条需求条款禁止？“改变平台行为”请给一个可观测判据；顺带解释 `main.pre.cpp:20-21` 的注释为何与 `:41` 的顺序矛盾。
3. A3：当 R1 触发、`--choice 1` 不再 139 时，“不改 crash 函数”和“AC-N1 必须 139”你按哪条走？如果日后有人把 `:7`/`:13` 的 `endl` 改成 `'\n'`，A3 的“flush 已保证”还成立吗？

## MT3 — 反馈

**A1**
- 原话：“非法用法的 stdout 必须 0 字节；任何 banner 都会污染脚本判定。”（reflection:16）
- 证据：D3 `requirement.md:27`、AC-U2 `:84`、R4 `:113`；代码 `main.pre.cpp:34-37` 先 usage 后 `return 2`，banner 在 `:43`。
- 差异：结论对，但停在“会污染”这一层；没有把不变量写成“非法路径对 fd1 的写次数为 0，且不依赖缓冲/退出路径”，因此无法解释为什么“写了但没 flush”仍是错的；也没覆盖合法路径 banner 必须出现的反向要求。
- 改进：用不变量句式重述，显式区分 fd1 写次数、flush 时机、退出方式；再分别映射到 AC-U2（非法）与 AC-N1/N6（合法）。

**A2**
- 原话：“只为 `applicationPid()` 提供 PID；去掉会改变平台行为/依赖。”（reflection:18）
- 证据：`main.pre.cpp:41` 构造、`:43` 静态调用；`:25-39` 的解析早于构造；D4 `requirement.md:28`；A1 `:97` banner 要求 PID；注释 `:20-21`。
- 差异：因果链未验证——PID 用的是 static API，实例不是 PID 必要条件；“改变平台行为”无判据；能站住的是“保留 Qt Core-only 基线 + banner 契约 + 最小 diff”。另外注释声称“可能改写 argc/argv 所以用原始 argv”，但解析在构造之前，改写不会发生，理由自相矛盾。
- 改进：把理由拆成“需求级（D4）”与“运行时级（PID 来源可用 `getpid()`）”，逐条标注事实/推断；修正或删除 `:20-21` 的注释理由。

**A3**
- 原话：“需求只加 headless 入口；改崩溃函数会扩大回归面，且 flush 已由 `std::endl` 保证。”（reflection:20）
- 证据：Out of scope `requirement.md:43-46`、D4 `:28`、AC-C1 `:93`、R2 `:111`、A10 `:106`、R1 `:110`；代码 `main.pre.cpp:6-15` 的共享崩溃函数，调用点 `:46,:48` 与 `:62,:64`；`:13-14` 的 `endl`+`abort()`。
- 差异：两个独立判断被压成一句——“不改”的理由应是共享文本（AC-C1）+ 共享调用点 + D4；“flush 够用”的理由应是“每条崩溃前消息都以 `endl` 结束”（AC-N5 可验证），而 `std::endl` 只保证刷到 OS，不保证 reader 送达；同时漏了 R1 的优化风险与 `abort()` 不 flush 流的事实。
- 改进：分开写“为什么不改”与“为什么 flush 够”；措辞改为“刷入内核缓冲”；补 R1 触发时的最小加固路径。

## MT5 — 诚实边界

**结论：不能把“banner 已 flush”归因于 Qt，也不存在可依赖的 Qt API 保证。**

- **已知**：`applicationPid()` 是取进程 ID 的 static API，本身不参与 stdio 缓冲；banner flush 来自 `main.completed.cpp:55` 的 `std::endl`，不是来自 Qt。`std::endl` 调用 `flush()`，把 C++ 流缓冲经 `write(2)` 交给内核；对 pipe 而言，写入在内核缓冲即可被 reader 读到，但**没有** `fsync`/持久化语义。SIGSEGV 不执行正常清理，未 flush 的字节会丢——所以“崩溃前可见”依赖的是“每条前置消息都以 `endl` 结束”（`:7`、`:13`、`:55`），而非 Qt。
- **unknown（不编造）**：(a) Qt 5.15.3 中 `applicationPid()` 的具体实现（是否直接 `getpid()`、是否缓存）；(b) Qt Core 控制台程序是否对 stdout 缓冲模式做任何干预；(c) 非 TTY 时 `std::cout` 的实际缓冲模式（libstdc++/glibc 细节）；(d) pipe 短写/EINTR 下 iostream 的失败语义；(e) 交互路径 `:68` 的 prompt 在 stdin 为 EOF 时 tie-flush 是否仍发生。
- **非 Qt 环境**：`applicationPid()` 不存在，等价物是 POSIX `getpid()`；flush 论证完全在 iostream/POSIX 层，与 Qt 无关，因此**不会更强**。

**查证路径**（按序，均只读/实测）：
1. `strace -f -e trace=write ./test-crash-app --choice 1 | cat`：确认 SIGSEGV 前确实有 banner 与分支消息的 `write`。
2. 用 `python3` 的 `subprocess` 捕获：核对 `returncode == -11` 且 stdout 含两行。
3. 对比 `stdbuf -o0` 与默认、pipe vs 文件 vs TTY（`isatty`），确认缓冲模式影响。
4. 查本地 Qt 5.15.3 源码 `qcoreapplication.cpp` 的 `applicationPid()` 实现与头文件声明（静态性）。
5. `man 7 pipe`、`man 3 write`：确认 pipe 原子写边界与无持久化语义。

因此对“A1-A3 中‘flush 已由 `std::endl` 保证’能否上升为契约”的回答是：只能在“流缓冲已刷入内核、且消息以 `endl` 结尾”这个弱意义上成立；不能引用 Qt 做保证。

（本次为只读评估，未写任何文件、未改代码。）