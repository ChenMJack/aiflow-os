# vault_seed：vault 默认种子

- 这里放**可随仓库分发**的默认角色/剧本，供新机器、空 vault、隔离 `--vault-root` 首次使用时复制。
- 个人 vault（仓库根 `vault/`）仍是资产与唯一编辑源；本目录是它的**初始快照**，不会被运行时自动回写。
- 同步方式：把 `vault/roles`、`vault/playbooks` 复制到本目录（布局/用法见 `ARCHITECTURE.md` §1.1 与 `docs/OPERATIONS.md` §3）。
- 自动 seed：`conductor start` 发现目标 vault 缺 roles/playbooks 时会从本目录补齐。
- 手动 seed：`aiflow setup --seed-vault [--vault-root <path>] [--dry-run] [--force]`。