# Driver / BSP build notes

## 内核

```bash
make ARCH=<arch> CROSS_COMPILE=<prefix> <defconfig>
make ARCH=<arch> CROSS_COMPILE=<prefix> -j"$(nproc)"
```

- 产物：`arch/<arch>/boot/Image|zImage`、`*.dtb`、`modules`
- 输出目录建议外置（`O=<build-dir>`），避免污染源码树
- 记录：内核 commit、工具链版本、defconfig、DTS

## 外部模块

```bash
make -C <kernel-dir> M=<module-dir> modules
```

## 边界

- 不修改公司工程文件/构建配置，除非用户授权
- 构建失败先看第一条错误，不同时改代码/烧写/重启
- 烧写/部署是不可逆动作，先确认