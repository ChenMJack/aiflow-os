# Phase 4 P4-9 报告：导出加密、审计与 purge 二次确认

> 层级：L2 报告｜状态：✅ 实现/测试完成｜日期：2026-11-28
> 上位：`docs/PHASE4_BACKLOG.md` P4-9、`docs/DECISIONS.md` ADR-077、`docs/STATUS.md` §1/§5/§7
> 边界：本地审计；口令由用户提供且不落盘；不默认加密；不云同步。

---

## 1. 结论

- `aiflow export --encrypt --passphrase-file`：AES-GCM（AIFLOW-ENC1），PBKDF2 200k；明文临时 tar 用完即删。
- `aiflow import --decrypt --passphrase-file`：解密后走现有校验/解压。
- 本地审计 `data/audit.jsonl`：export/import/company purge；不记口令/密钥/内容。
- `company purge --yes --company` 必须 `--confirm <company>`；dry-run 不变。
- 新增 6 条契约测试；全量 **1618 passed + 1 skipped**。

## 2. 使用

```bash
# 导出加密
aiflow export --project <p> --out bundle.tar.gz \
  --encrypt --passphrase-file ~/.aiflow/export.key

# 导入解密
aiflow import --bundle bundle.tar.gz --project <new> \
  --decrypt --passphrase-file ~/.aiflow/export.key --yes

# 审计
aiflow audit list --json

# 危险 purge（必须二次确认公司名）
aiflow company purge --data-root /data/company --company acme \
  --yes --confirm acme
```

- 口令也可用 `AIFLOW_PASSPHRASE`；CLI 参数只接受文件，不把口令放在 argv。
- 加密只支持 `.tar.gz/.tgz` 输出；目录导出不支持加密。
- `cryptography` 是可选依赖：`aiflow[crypto]`。

## 3. 格式

```text
AIFLOW-ENC1\n
salt(16)  nonce(12)  AES-GCM ciphertext(tag)
KDF = PBKDF2-HMAC-SHA256, 200000 iterations, 32 bytes
AAD = "AIFLOW-ENC1\n"
```

- 错口令/篡改 → `wrong passphrase or corrupted bundle`。
- 明文临时 tar 在加密后删除。

## 4. 审计

- 默认 `DATA_DIR/audit.jsonl`；`AIFLOW_AUDIT_LOG` 覆盖（测试/隔离）。
- 事件：`export`（project/out/encrypted/files/redacted）、`import`（project/dest/decrypted/files）、`company_purge`（data_root/company/dry_run/workspaces/vault_projects）。
- 敏感键（pass/secret/key/token）丢弃；值截断 500；日志失败不影响主操作。

## 5. 测试与冒烟

`tests/contract/test_audit_crypto.py`（6 条）：

- AES-GCM round-trip；错口令/篡改/非加密文件拒绝。
- export encrypt → import decrypt；明文 tar 不残留；错口令拒绝。
- 加密必须 `.tar.gz` + `--out`；审计记录 export/import 且不含口令。
- company purge 无 `--confirm`/错确认拒绝且不删；正确确认删除。
- CLI export encrypt + audit list。

全量：`pytest -q` → **1618 passed + 1 skipped**（2026-11-28）。

CLI 冒烟：临时项目加密导出 → 解密导入成功；`audit` 记录 `export/import`；data-only purge 正常。

## 6. 残余与后续

- 口令丢失不可恢复；无密钥轮换/恢复。
- 审计本地 JSONL，无轮转/签名/集中收集。
- 无 PKI/签名包；只做对称加密。
- `cryptography` 可选；未安装时加密给出明确错误。
- 加密只覆盖 tar.gz 导出，不覆盖目录导出。

---

_最后更新：2026-11-28｜P4-9 实现/测试完成；公司项目未修改。_