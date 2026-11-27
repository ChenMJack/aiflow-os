# Conductor hooks（Phase 3 P3-10 模板；未自动安装）

> CC 原生 `Write`/`Edit` 不受 aiflow policy 约束；要硬保证“子 agent 只读/零写入”，
> 需要 Claude Code hooks 或权限配置。本目录只提供**模板**，不自动修改用户
> `~/.claude/settings.json` 或项目配置。

## 目标

- 子 agent 默认只读；写仅 `vault/`/`handoffs/`（若授权）。
- 公司项目写只能由主 CC 过 policy 后应用 patch。
- hooks 只作用于 aiflow 子 agent/项目，不影响其他项目；可卸载。

## 模板

`settings.example.json` 是 hooks 配置草案（PreToolUse 拦截 `Write`/`Edit`），
需要你确认后手动合并到 `.claude/settings.json`；不要复制到公司项目。

## 现状（2026-11-27）

- `aiflow role guard` 对**显式调用**生效（forbidden_actions / tools 白名单）。
- CC 原生工具仍需 hooks 硬化；未安装前零写入依赖“子 agent 只读工具集 + 事后 checksum”。
- 安装 hook 前先在 `/tmp` 项目验证，不写公司项目。