# Userspace / Qt build notes

## qmake

```bash
<cross>-qmake <project>.pro
make -j"$(nproc)"
```

- sysroot 通常由 kit/mkspec 的 `QT_SYSROOT` 注入；不要重复传 `-sysroot`
- 确认 qmake 来自目标 Qt，而不是宿主 Qt

## cmake

```bash
cmake -DCMAKE_TOOLCHAIN_FILE=<toolchain.cmake> -S . -B build
cmake --build build -j
```

## 部署

- 需要带上 Qt libs、plugins（platforms/imageformats/...）、QML 模块
- `qt.conf` 指定 prefix/plugins；必要时设置 `QT_PLUGIN_PATH`
- strip 后可减小体积；保留调试符号副本

## 边界

- 不改公司构建配置/工程文件，除非授权
- 记录 Qt 版本、工具链、commit