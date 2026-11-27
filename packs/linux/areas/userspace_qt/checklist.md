# Userspace / Qt checklist

## 先确认

- Qt 5 还是 Qt 6（API 差异大：multimedia/QCamera 等）
- qmake 还是 cmake；kit / sysroot / 交叉工具链
- 平台插件：eglfs / linuxfb / xcb / wayland
- GPU/DRM 驱动与权限

## 部署

- 目标 rootfs 的 libs、Qt plugins、QML 模块
- `qt.conf`、`QT_PLUGIN_PATH`、RPATH
- systemd service / 启动脚本
- 输入设备、字体、locale、时区

## 证据

- 启动日志、`QT_DEBUG_PLUGINS=1`、`ldd`
- 版本与构建命令
- 结论引用日志/文件；不足标 `unknown`

## 边界

- 不改公司工程文件/部署脚本，除非授权
- 部署/重启服务是不可逆动作，先确认