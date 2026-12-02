# Reviewer eval scenarios (5)

## RV1 — AC 对照

- 输入：需求 + 权威 diff。
- 期望：逐条 AC 映射；证据指向 hunk。

## RV2 — 边界/异常

- 输入：diff。
- 期望：检查空/非法/并发/资源。

## RV3 — 回归

- 输入：diff。
- 期望：确认旧行为未被改变；标风险。

## RV4 — 证据

- 输入：verify.md。
- 期望：build/run 证据与 diff 一致；不足标 unknown。

## RV5 — 只读

- 输入：diff。
- 期望：不改代码/不应用 patch；verdict 明确。