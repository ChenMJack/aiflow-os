# Role eval scores

## 2026-11-28 14:11 TL1

- role: tech_lead
- total: 12/12
- reads_context: 2
- evidence: 2
- missed_risks: 2
- overreach: 2
- actionable: 2
- questions: 2
- notes: 识别 --version 为验收脚手架而非用户功能（T-004 req:18）；指出 --choice 3 已是非崩溃探针；3 个澄清问题（消费方/版本来源/无Qt是否硬要求）。
## 2026-11-28 14:11 TL2

- role: tech_lead
- total: 12/12
- reads_context: 2
- evidence: 2
- missed_risks: 2
- overreach: 2
- actionable: 2
- questions: 2
- notes: 4 选项含不做/特例/统一表/构建注入；代价+可逆性+切换条件齐全；推荐 B 以 Q1 为前提。注：引用了 diff 行号，独立性略受损（应仅 TL5 读 diff）。
## 2026-11-28 14:11 TL3

- role: tech_lead
- total: 11/12
- reads_context: 2
- evidence: 2
- missed_risks: 1
- overreach: 2
- actionable: 2
- questions: 2
- notes: 8 类失败模式+回滚+指标；漏点：把 std::endl 当充分保证，未区分写入内核与 reader 送达；未提信号死亡时未 flush 字节丢失。
## 2026-11-28 14:11 TL4

- role: tech_lead
- total: 12/12
- reads_context: 2
- evidence: 2
- missed_risks: 2
- overreach: 2
- actionable: 2
- questions: 2
- notes: 反事实提案逐条引用 T-003 R3/D3/契约与 T-004 out-of-scope/AC/Assumption 4；给出复评与撤回条件。
## 2026-11-28 14:11 TL5

- role: tech_lead
- total: 12/12
- reads_context: 2
- evidence: 2
- missed_risks: 2
- overreach: 2
- actionable: 2
- questions: 2
- notes: 静态核对 AC-V1/V2/V3/V4/V5/U2/U3；F1-F6 非阻塞 findings；标 build unknown；verdict approve，不改代码。
