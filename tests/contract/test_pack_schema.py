"""V-12（Phase 0 最小部分）：industry pack 的 schema 与结构。

位置：tests/contract/test_pack_schema.py
契约：
  1) docs/schema/pack.schema.yaml 是 packs/<industry>/pack.yaml 的机器契约；
  2) 缺字段/非法 industry/未知字段/空 areas 必须拒绝；
  3) area id 唯一；
  4) packs/linux/pack.yaml 存在且 name == 目录名、industry == linux；
  5) 若 vault/ 存在，pack 引用的 playbook/role 必须存在（引用而非复制）。
Phase 1 再补加载与 requires 版本校验。
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from contract._schema_check import validate

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "docs" / "schema" / "pack.schema.yaml"
PACKS_DIR = ROOT / "packs"
VAULT = ROOT / "vault"


def _load_schema() -> dict:
    assert SCHEMA_PATH.is_file(), f"缺少 schema：{SCHEMA_PATH}"
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))


def _valid_pack() -> dict:
    return {
        "name": "linux",
        "version": 1,
        "description": "Linux 行业包",
        "industry": "linux",
        "requires": {"aiflow": ">=0.1", "packs": []},
        "areas": [
            {
                "id": "driver_bsp",
                "title": "Driver / BSP",
                "docs": [],
                "playbooks": ["feature_development"],
                "roles": ["developer", "reviewer"],
            }
        ],
        "notes": ["只加文件，不改核心"],
    }


def _semantic_errors(pack: dict) -> list[str]:
    errors: list[str] = []
    ids = [a.get("id") for a in pack.get("areas", []) if isinstance(a, dict)]
    if len(ids) != len(set(ids)):
        errors.append(f"duplicate area id: {ids}")
    return errors


def _check(pack: dict) -> list[str]:
    return validate(pack, _load_schema()) + _semantic_errors(pack)


def test_schema_declares_required_fields():
    schema = _load_schema()
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"name", "version", "description", "industry", "areas"}


def test_valid_pack_passes():
    assert _check(_valid_pack()) == []


@pytest.mark.parametrize("field", ["name", "version", "description", "industry", "areas"])
def test_missing_required_rejected(field):
    pack = _valid_pack()
    del pack[field]
    assert _check(pack) != []


def test_bad_industry_rejected():
    pack = _valid_pack()
    pack["industry"] = "web"
    assert _check(pack) != []


def test_empty_areas_rejected():
    pack = _valid_pack()
    pack["areas"] = []
    assert _check(pack) != []


def test_area_requires_id_and_title():
    pack = _valid_pack()
    del pack["areas"][0]["title"]
    assert _check(pack) != []


def test_area_id_pattern():
    pack = _valid_pack()
    pack["areas"][0]["id"] = "Driver BSP"
    assert _check(pack) != []


def test_duplicate_area_id_rejected():
    pack = _valid_pack()
    pack["areas"].append(dict(pack["areas"][0]))
    assert any("duplicate area id" in e for e in _semantic_errors(pack))


def test_unknown_top_level_field_rejected():
    pack = _valid_pack()
    pack["python_module"] = "aiflow.packs.linux"
    assert _check(pack) != []


def test_packs_linux_exists_and_validates():
    path = PACKS_DIR / "linux" / "pack.yaml"
    assert path.is_file(), f"缺少 {path}"
    pack = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert _check(pack) == []
    assert pack["name"] == path.parent.name == "linux"
    assert pack["industry"] == "linux"


def test_pack_docs_exist():
    path = PACKS_DIR / "linux" / "pack.yaml"
    pack = yaml.safe_load(path.read_text(encoding="utf-8"))
    missing = []
    for area in pack["areas"]:
        for doc in area.get("docs", []):
            if not (path.parent / doc).is_file():
                missing.append(f"{area['id']}: {doc}")
    assert missing == [], f"pack 引用的文档不存在: {missing}"


FORBIDDEN_PACK_TERMS = (
    "/opt/App", "192.168.", "E:\\\\", "D500", "D86", "HC32",
    "RK3568", "LPC1765", "TestTool",
)


def test_pack_docs_are_generic():
    hits = []
    for path in (PACKS_DIR / "linux").rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        for term in FORBIDDEN_PACK_TERMS:
            if term in text:
                hits.append(f"{path.name}: {term}")
    assert hits == [], f"pack 知识不应写死公司/芯片/IP: {hits}"


def test_pack_references_exist_if_vault_present():
    if not VAULT.is_dir():
        pytest.skip("vault 尚未创建")
    path = PACKS_DIR / "linux" / "pack.yaml"
    pack = yaml.safe_load(path.read_text(encoding="utf-8"))
    for area in pack["areas"]:
        for playbook in area.get("playbooks", []):
            assert (VAULT / "playbooks" / f"{playbook}.yaml").is_file(), (
                f"pack 引用不存在的 playbook: {playbook}"
            )
        for role in area.get("roles", []):
            assert (VAULT / "roles" / role / "role.yaml").is_file(), (
                f"pack 引用不存在的 role: {role}"
            )