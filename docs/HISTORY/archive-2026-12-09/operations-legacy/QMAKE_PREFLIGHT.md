# qmake preflight：避免用错 qmake

> 层级：L2 操作｜状态：✅ 已实现（3 条契约测试，2026-12-01）｜最后更新：2026-12-01
> 背景：D8007 的 README 指定 `/opt/Qt5.14.2/.../qmake`，但 `init` 曾预填 PATH 上的 `/usr/bin/qmake`，可能让 host build 用错 Qt。

---

## 1. init 的行为

对 `qt-qmake` / `c-qmake` 项目，`aiflow init` 会：

1. 从 `README*` 与 `docs/*.md` 提取绝对 qmake 路径（如 `export QMAKE=/opt/Qt5.14.2/.../qmake`）；
2. 若**恰好一个**候选在当前主机存在 → 预填 `build.host.qmake`，并加 gap `auto-detected from docs (verify)`；
3. 若**多个**候选存在 → 不猜，加 gap `multiple qmake candidates ... choose one`，回退 PATH；
4. 若 docs 提到但主机上不存在 → 加 gap 提示路径不存在；
5. 若 docs 没有候选 → 沿用 PATH 上的 qmake（原行为）。

## 2. doctor 的行为

- 运行 `qmake -query QT_VERSION`，在 `doctor` 输出 `qmake_version`（info）；失败则 warn。
- 若 profile 的 `build.host.qmake` **不等于** README/docs 中存在的候选，输出 `qmake_candidates` warn，提示构建前核对。

## 3. 真实例子

D8007 lab：

```text
README: export QMAKE=/opt/Qt5.14.2/5.14.2/gcc_64/bin/qmake
init  → build.host.qmake 自动填该路径
doctor → qmake_version: /opt/Qt5.14.2/.../qmake: Qt 5.14.2
```

## 4. 测试

`tests/contract/test_qmake_preflight.py`：

- README 单一 qmake → init 预填；
- README 多候选 → gap；
- profile qmake 与 README 不一致 → doctor warn。

## 5. 边界

- 只解析绝对路径 `/.../qmake`（含 Windows `C:/.../qmake`）；不做版本排序/自动选择。
- 不修改项目源码/构建；只影响 profile 草稿与 doctor 提示。
- 需要用户/团队确认 kit 时，仍以 `doctor` 的 warning 为准。