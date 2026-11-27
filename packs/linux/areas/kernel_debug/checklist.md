# Kernel debug checklist

## 现场收集

- 完整 oops/panic 文本与 call trace（不要只截一行）
- 内核版本、config、`vmlinux`/`System.map`
- `dmesg` 全量、触发条件、复现步骤
- 是否开了 lockdep / KASAN / KCSAN

## 符号化

- 用匹配的 `vmlinux` + `addr2line`/`gdb` 解析地址
- 确认工具链与内核构建一致

## 崩溃现场

- pstore/ramoops、kdump、core dump
- 上次启动日志是否保留

## 边界

- 没有证据不改代码；不猜测根因
- 重启/烧写前保存日志；不可逆动作先确认