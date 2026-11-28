"""Optional export/import encryption（Phase 4 P4-9）。

位置：aiflow/core/crypto.py
依赖：标准库 + cryptography（可选，lazy import）。
被依赖：aiflow/tools/export.py、aiflow/tools/importer.py、cli.py、tests。

格式（AIFLOW-ENC1）：
  magic  "AIFLOW-ENC1\\n"
  salt   16 bytes
  nonce  12 bytes
  ciphertext (AES-GCM, AAD=magic)
KDF：PBKDF2-HMAC-SHA256，200000 iterations，32 bytes。
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

MAGIC = b"AIFLOW-ENC1\n"
SALT_LEN = 16
NONCE_LEN = 12
KDF_ITERATIONS = 200_000


def _require_crypto():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    except ImportError as exc:  # pragma: no cover - depends on env
        raise RuntimeError(
            "encryption requires the optional 'cryptography' package "
            "(install aiflow[crypto] or pip install cryptography)"
        ) from exc
    return AESGCM, hashes, PBKDF2HMAC


def _key(passphrase: str, salt: bytes) -> bytes:
    _AESGCM, hashes, PBKDF2HMAC = _require_crypto()
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=KDF_ITERATIONS,
    )
    return kdf.derive(passphrase.encode("utf-8"))


def encrypt_bytes(data: bytes, passphrase: str) -> bytes:
    if not passphrase:
        raise ValueError("passphrase must be non-empty")
    AESGCM, _hashes, _PBKDF2HMAC = _require_crypto()
    salt = secrets.token_bytes(SALT_LEN)
    nonce = secrets.token_bytes(NONCE_LEN)
    ciphertext = AESGCM(_key(passphrase, salt)).encrypt(nonce, data, MAGIC)
    return MAGIC + salt + nonce + ciphertext


def decrypt_bytes(blob: bytes, passphrase: str) -> bytes:
    if not passphrase:
        raise ValueError("passphrase must be non-empty")
    if not blob.startswith(MAGIC):
        raise ValueError("not an aiflow encrypted bundle (missing AIFLOW-ENC1)")
    offset = len(MAGIC)
    if len(blob) < offset + SALT_LEN + NONCE_LEN + 16:
        raise ValueError("encrypted bundle is truncated")
    salt = blob[offset:offset + SALT_LEN]
    nonce = blob[offset + SALT_LEN:offset + SALT_LEN + NONCE_LEN]
    ciphertext = blob[offset + SALT_LEN + NONCE_LEN:]
    AESGCM, _hashes, _PBKDF2HMAC = _require_crypto()
    try:
        return AESGCM(_key(passphrase, salt)).decrypt(nonce, ciphertext, MAGIC)
    except Exception as exc:  # InvalidTag and friends
        raise ValueError("wrong passphrase or corrupted bundle") from exc


def encrypt_file(src: str | Path, dest: str | Path, passphrase: str) -> Path:
    source = Path(src)
    target = Path(dest)
    blob = encrypt_bytes(source.read_bytes(), passphrase)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".aiflow-tmp")
    temp.write_bytes(blob)
    os.replace(temp, target)
    return target


def decrypt_file(src: str | Path, dest: str | Path, passphrase: str) -> Path:
    source = Path(src)
    target = Path(dest)
    data = decrypt_bytes(source.read_bytes(), passphrase)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".aiflow-tmp")
    temp.write_bytes(data)
    os.replace(temp, target)
    return target


def read_passphrase(path: str | Path) -> str:
    value = Path(path).expanduser().read_text(encoding="utf-8").rstrip("\r\n")
    if not value:
        raise ValueError(f"passphrase file is empty: {path}")
    return value


def resolve_passphrase(passphrase_file: str | Path | None = None) -> str | None:
    if passphrase_file:
        return read_passphrase(passphrase_file)
    env = os.environ.get("AIFLOW_PASSPHRASE")
    return env or None