# Phase 4 P4-1 报告：本地只读看板

> 层级：L2 报告｜状态：✅ 实现/测试完成｜日期：2026-11-28
> 上位：`docs/PHASE4_BACKLOG.md` P4-1、`docs/DECISIONS.md` ADR-071、`docs/STATUS.md` §1/§5/§7
> 边界：只读；不写项目、不控制 CC、不读公司代码；只绑 loopback。

---

## 1. 结论

- 新增 `aiflow dashboard --serve`：stdlib HTTP 本地只读看板，零新依赖。
- 固定路由：`/`（HTML）、`/data.json`、`/healthz`；只有 GET，写方法 405，未知路径 404。
- 只绑 `127.0.0.1`/`localhost`；非 loopback 拒绝。
- 新增 10 条契约测试；全量 **1568 passed + 1 skipped**。

## 2. 使用

```bash
aiflow dashboard --project <name> --serve
# 默认 http://127.0.0.1:8765/ ，Ctrl-C 停止
aiflow dashboard --project <name> --serve --port 9000 --refresh 5
aiflow dashboard --project <name> --serve --refresh 0   # 关闭自动刷新
```

- `/`：HTML 页面（自动刷新，内容转义）。
- `/data.json`：与 `--json` 相同的数据。
- `/healthz`：`{"ok": true, "project": "<name>"}`。
- 远程访问：不开放；需要时用 SSH 隧道到 127.0.0.1。

## 3. 安全与只读

- 只读 `state.yaml`/`events.jsonl`/`handoffs`；每次请求重读，不缓存、不写项目。
- 固定路由，无路径参数；路径穿越请求返回 404。
- 非 GET 返回 405；`Cache-Control: no-store`；CSP `default-src 'none'; style-src 'unsafe-inline'`。
- 无认证，因此只允许 loopback；不暴露公司路径到网络。
- 不控制 Claude Code，不提供任何写/执行接口。

## 4. 测试

`tests/contract/test_dashboard_serve.py`（10 条）：

- HTML/JSON/healthz 路由；内容转义。
- 未知路径 404、写方法 405、路径穿越 404。
- 请求前后项目目录字节一致（只读）。
- 非 loopback / 坏端口 / 缺项目拒绝。
- `--refresh` meta 可配置。
- CLI `--serve --host 0.0.0.0` 拒绝且不阻塞。

全量：`pytest -q` → **1568 passed + 1 skipped**（2026-11-28）。

## 5. 残余与后续

- **单项目**：项目切换/多项目阶段总览归 P4-8。
- **无认证**：只绑 loopback；远程走 SSH 隧道。
- **`/data.json` 含 vault 路径**：本机可见；不对外暴露。
- **无桌面壳/前端框架**：有意保持最小；若真实使用不足再评估。

---

_最后更新：2026-11-28｜P4-1 实现/测试完成；未改动公司项目。_