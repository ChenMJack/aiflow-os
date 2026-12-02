# Quiz — test-crash-app 参数解析（mentor 出题）

> 来源：mentor 角色 live 评估 MT2；基于已完成模块 `inputs/main.completed.cpp`。只读评估，未改代码。

**Q1（浅）读 `main.completed.cpp:26-45`：列出所有落到 usage/rc 2 的 argv 形态，并说明 `argc == 3` 为什么既是必要条件也是充分条件。**

期望答案要点：`--choice` 单独（argc=2）、`--choice 1 extra`（argc=4）、`--choice --choice 1`（值不在集合）、`--choice ""`、`--choice=1`、`--bogus`、`-h`；`--version`（`:28`）在校验前被特判，绕过了 D3，属需求外；大小写、前导零 `01`、`+1` 均因 `strcmp` 精确匹配被拒；`argc==3` 排除“无值”和“多余参数”，但**不能**排除重复 flag（靠值集合兜住）。

**Q2（中）给每条路径列出 stdout/stderr/rc 契约，并指出崩溃前哪些字节可能丢、为什么。**

期望答案要点：非法路径 fd1 写 0 次、fd2 usage、rc 2；合法 1/2 是 banner（`:55`，`endl`）→ 分支消息（`:7`/`:13`，`endl`）→ 信号死亡；3 是 return 0；交互路径 banner/菜单（`:67`）→ prompt（`:68`，**无 endl**）→ `cin >>`（`:71`）。边界：`cin` 默认 tie 到 `cout`，读取前会 flush——但 EOF（`</dev/null`）时是否仍 flush 需实测；`std::abort()`（`:14`）本身不 flush 流，第 13 行的消息能出来只是因为该行用了 `endl`；信号死亡不做正常清理，任何未 flush 的缓冲都会丢。

**Q3（深）若 CI 只采信“退出码 139 + 捕获到的 stdout”，在 `-O2` 把 `*p = 42` 优化掉后，最小改动与验证方案是什么？**

期望答案要点：R1 允许最小加固（`volatile` 写 / `raise(SIGSEGV)` / 空指针读），但**不得改文案**（AC-C1）；区分 shell 的 139 与 Python `returncode == -11`；确认 stdout 在信号前已被捕获（管道读取、非 TTY 缓冲）；不得新增依赖（D4）；改动须记 code-notes；验证要覆盖 AC-N1/N5/N6 与 AC-I1 回归。