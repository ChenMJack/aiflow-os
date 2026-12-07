# Offline / air-gapped 审计（Phase 3 P3-8）

> 层级：L2 审计｜状态：📜 历史（venv/wheels 路线已删除）｜日期：2026-11-27｜最后更新：2026-12-04
> 历史说明：2026-12-04 起只保留绿色纯净版（ADR-097）；本文的 `install.sh`/`install.ps1`/`bundle_core`/`bundle_wheels`/`make_bundle` 已删除。当前安装见 `PORTABLE_DISTRIBUTION.md` §0/§2B/§12。
> 上位：`docs/PORTABLE_DISTRIBUTION.md`、`docs/VAULT.md`、`docs/archive/phases/PHASE3_PLAN.md`

---

## 1. 现有能力

| 件 | 入口 | 说明 |
|---|---|---|
| core 本体包 | `scripts/bundle_core.sh` / `bundle_core.ps1` | 源码 + docs + **packs/** + scripts；排除 `vault/`、`data/`、`wheels/*.whl` |
| 平台 wheels 包 | `scripts/bundle_wheels.sh` / `.ps1` | 平台/Python 相关；`BUNDLE.json` + SHA256 |
| 一键产包 | `scripts/make_bundle.sh` / `.ps1` | core + wheels + 可选 RAG（CPU/CUDA） |
| 离线安装 | `./install.sh --offline --wheels <dir>` / `install.ps1 -Offline` | `--no-index --find-links`；不写 `~/.cache`/`pip.conf` |
| RAG 独立包 | `--with-rag` / `--rag-from-dir` | 默认不产；模型可分离（`data/models/bge-m3`） |
| vault 资产 | `aiflow export` | vault gitignored；单独导出/备份，不进 core 包 |
| 卸载 | `scripts/uninstall.sh` / `.ps1` | 默认 dry-run |

## 2. 无云边界（审计结论）

- core 运行路径（`aiflow/core/*` + 主要 tools）**不 import requests/httpx**；测试 `test_offline_assets.py` 锁定。
- RAG 为可选独立包；离线时可用 `HF_HUB_OFFLINE=1` + 本地模型（`make_bundle` 已处理）。
- `install.sh --offline` 不访问网络；需要 `wheels/*.whl`（缺则明确失败）。
- `vault/` 不在 core 包内；用 `aiflow export` 单独携带。

## 3. 回归测试

`tests/contract/test_offline_assets.py`：
1. 实际构建 core bundle，断言含 `packs/`、`docs/schema`、`scripts`；不含 `vault/`、`data/`、`wheels/*.whl`。
2. core 运行路径无 `requests/httpx` import。
3. `.gitignore` 含 `vault/`，export 存在。

## 4. 已知边界（后置）

- 内嵌 Python 运行时（python-build-standalone/embeddable）仍为 Phase 4；当前要求系统 Python 3.10+。
- Windows RAG CPU 包 ~1.7G；大包按需挂载，不默认打包。
- `vault/` 需用户单独备份（私有仓库/U 盘）；不随 core 包分发。

---

_最后更新：2026-11-27｜P3-8 审计完成；offline 能力沿用既有 C3 实现。_