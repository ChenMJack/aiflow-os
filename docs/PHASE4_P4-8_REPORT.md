# Phase 4 P4-8 报告：多项目只读看板

> 层级：L2 报告｜状态：✅ 实现/测试完成｜日期：2026-11-28
> 上位：`docs/PHASE4_BACKLOG.md` P4-8、`docs/DECISIONS.md` ADR-072、`docs/STATUS.md` §1/§5/§7
> 边界：只读；不暴露公司路径/正文；不控制 CC；仅 loopback。

---

## 1. 结论

- `aiflow dashboard --serve` 不传 `--project` 时进入**多项目只读模式**。
- 路由：`/`（项目索引 + Career 计数）、`/projects.json`、`/p/<name>`、`/p/<name>.json`、`/healthz`。
- 单项目模式保持 P4-1 行为（`/`、`/data.json`、`/healthz`）。
- 新增 9 条契约测试；全量 **1577 passed + 1 skipped**。

## 2. 使用

```bash
# 多项目索引
aiflow dashboard --serve
# http://127.0.0.1:8765/

# 单项目（P4-1 行为）
aiflow dashboard --project <name> --serve
```

多项目索引列：Project（链接 `/p/<name>`）、Company、Phase、Role、Active task、Handoffs、Updated；
下方 Career 只显示计数与下次复评日期。

## 3. 数据与隐私

- 项目列表读 `vault/projects/index.yaml`；缺失时扫描含 `state.yaml` 的项目目录。
- 多项目输出**不包含** `code_root`/vault 路径；不读公司代码。
- Career 只读 `vault/personal/career/career.yaml` 的计数，不返回问题/反思正文。
- 仍只绑 loopback、固定路由、无写接口；路径穿越 404。

## 4. 测试

`tests/contract/test_dashboard_multi.py`（9 条）：

- 项目列表/排序/无路径字段；Career 计数无正文。
- 多项目 `/`、`/projects.json`、`/p/<name>`、`/p/<name>.json`。
- 未知项目/穿越/多项目 `/data.json` → 404。
- `/healthz` 多项目模式。
- 请求前后 vault 项目文件字节一致（只读）。
- 缺 vault、CLI 无 `--project` 且非 serve → 拒绝。

全量：`pytest -q` → **1577 passed + 1 skipped**（2026-11-28）。
CLI 冒烟：真实启动多项目 8768 端口，`/healthz`、`/projects.json`、`/p/proj-a.json` 正常。

## 5. 残余与后续

- 不显示公司路径/代码（隐私优先）；需要定位代码时用 `brief`/原项目。
- 无分组/过滤/搜索；项目多时再评估。
- Career 只有计数，不是能力地图覆盖/完成率；后续可扩展。
- 远程仍不开放；走 SSH 隧道。

---

_最后更新：2026-11-28｜P4-8 实现/测试完成；未改动公司项目。_