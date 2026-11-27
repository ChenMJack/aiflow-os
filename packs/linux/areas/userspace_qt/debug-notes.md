# Userspace / Qt debug notes

## 启动失败

- `QT_DEBUG_PLUGINS=1` 看平台插件加载
- `ldd <bin>` 找缺失库
- `qt.conf` / `QT_PLUGIN_PATH` 是否正确
- 平台插件与 GPU/DRM 是否匹配（eglfs/linuxfb/xcb/wayland）

## 运行时

- `QT_LOGGING_RULES` 控制日志类别
- `strace -f` 看文件/设备/权限
- `gdbserver` + 交叉 gdb；core dump
- `journalctl -u <service>` 看 systemd 日志

## 显示/输入

- framebuffer/DRM 状态、权限（video/render 组）
- 输入设备节点与 udev 规则

## 边界

- 先证据后假设；一次只改一个变量
- 部署/重启服务前确认