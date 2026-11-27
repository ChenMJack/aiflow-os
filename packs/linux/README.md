# packs/linux

Phase 0 纸面契约（ADR-066）。本包只做两件事：

1. 声明 Linux 行业的知识区域（driver/BSP、kernel-debug、userspace/Qt）；
2. 按名字引用 `vault/playbooks/` 与 `vault/roles/`，不复制角色/剧本内容。

约束：

- `packs/` 是 git 跟踪的核心知识，**不放公司数据**；公司数据只进 `vault/projects/`（gitignored）。
- 新增领域知识优先加文件，不改 Python 核心（红线 4）。
- Yocto/Buildroot 后置；MCU 包 Phase 2。

## 知识区域（Phase 1 第一批）

- `areas/driver_bsp/`：checklist、glossary、build-notes、debug-notes
- `areas/kernel_debug/`：checklist、debug-notes
- `areas/userspace_qt/`：checklist、build-notes、debug-notes

Schema：`docs/schema/pack.schema.yaml`；结构测试：`tests/contract/test_pack_schema.py`。