# Deploy preflight：上传前检查（避免半部署）

> 层级：L2 操作｜状态：✅ 已实现（2026-12-03）｜相关：`docs/PROFILES.md`、`docs/EVIDENCE_AND_RAG.md`
> 目的：在 `scp`/`mv` 之前发现 SSH、目录、服务、policy、二进制一致性和备份问题，避免“文件已换、进程未重启”的半部署。

---

## 1. 用法

```bash
aiflow deploy --profile <profile.yaml> --no-rebuild \
  --artifact <build-target/D8007.bin> --preflight
```

- `--preflight` 只读：不 mkdir、不上传、不重启。
- 也可以先用 `aiflow deploy --help` 查看；`--artifact` 可省略（用 profile `deploy.local_artifact`）。

## 2. 检查项

| 项 | 说明 |
|---|---|
| SSH / target_dir | `ssh <host> test -d <target_dir>`；不可达/目录不存在直接失败 |
| 服务 | `systemctl is-active <service>`（配置了 service 时） |
| 二进制一致性 | 本地 sha256 vs 远端 `sha256sum`；相同则 warning：部署只会重启 |
| 备份 | 远端 `*.bak-*` 是否存在；没有则 warning 并给出 `cp -p` 命令 |
| restart policy | 先 `policy.check(ssh_run, restart_cmd)`；`ask/deny` 时 warning，建议先 approve |
| 产物 | 本地 artifact 是否存在 |

## 3. 输出示例（D8007，2026-12-03）

```json
{
  "same_binary": true,
  "backup": "/userdata/D8007/Firmware/D8007.bin.bak-20261203-085155",
  "policy_blocked": true,
  "service_active": true,
  "warnings": [
    "remote binary already matches the local artifact; deploy would only restart the service",
    "restart would be blocked by policy: ssh_run requires first-time confirmation"
  ]
}
```

## 4. 正常 deploy 的变化

- restart policy 检查已移到 **mkdir/scp 之前**：`ask/deny` 时直接失败，**不再上传**。
- 错误信息会写 `Nothing was uploaded (preflight policy check)`。
- **自动备份**：替换前在同一次 ssh 内 `cp -p` 旧二进制到 `.bak-<timestamp>`；备份失败则中止，不替换。返回 `backup_created` / `backup_path`。
- **服务详情**：重启后返回 `new_pid` / `n_restarts` / `service_result` / `service_started_at`；旧进程 stop-sigterm 超时被 KILL 不再被误读为部署失败（以 `service_active` 和新进程为准）。
- `--preflight` 只读；真正的 deploy 仍需要用户确认重启/部署。

## 5. 边界

- 仅 SSH deploy adapter 支持 `--preflight`；其它 adapter 会明确失败。
- 自动备份已实现；preflight 仍只报告已有备份，不写远端。
- 业务层验收（界面/串口/网络）仍需用户提供判据。