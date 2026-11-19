"""measurement.py 单测：仪器枚举、两种记录态、DB/文件分流、序列号递增。"""
from __future__ import annotations

from pathlib import Path

import pytest

from aiflow.core import state
from aiflow.tools.measurement import (
    INSTRUMENTS,
    record_physical_measurement,
)


@pytest.fixture
def db(tmp_path):
    p = tmp_path / "aiflow.db"
    state.init_db(p)
    return str(p)


@pytest.fixture
def task_id(db):
    return state.create_task(db, "debug_crash", "proj").data["task_id"]


# ---------- 参数校验 ----------

def test_invalid_instrument(db):
    r = record_physical_measurement("laser", "PA1", task_id=None, db=None)
    assert not r.ok
    assert "unknown instrument" in r.errors[0].message
    assert "oscilloscope" in r.errors[0].message  # 错误提示里列出合法值


def test_missing_target(db):
    r = record_physical_measurement("oscilloscope", "", db=db)
    assert not r.ok
    assert "target is required" in r.errors[0].message


def test_all_instruments_accepted(tmp_path):
    for inst in INSTRUMENTS:
        r = record_physical_measurement(
            inst, "X", db=str(tmp_path / "x.db"),
        )
        assert r.ok, f"{inst} rejected: {r.errors}"


def test_task_id_requires_db():
    r = record_physical_measurement(
        "multimeter", "VDD", "3.3", task_id="T1", db=None,
    )
    assert not r.ok
    assert "db is required" in r.errors[0].message


# ---------- 无 task_id：落文件，不入 DB ----------

def test_no_task_id_writes_file(tmp_path):
    db = str(tmp_path / "a.db")
    r = record_physical_measurement(
        "multimeter", "VDD", "3.28", unit="V", db=db,
    )
    assert r.ok
    assert r.data["task_id"] is None
    assert r.data["kind"] == "result"
    assert "warning" in r.data
    p = Path(r.data["path"])
    assert p.exists()
    assert "VDD" not in p.name  # 中文/特殊字符被 slug 化
    text = p.read_text(encoding="utf-8")
    assert "multimeter" in text
    assert "3.28 V" in text


def test_no_task_id_request_kind(tmp_path):
    db = str(tmp_path / "a.db")
    r = record_physical_measurement(
        "oscilloscope", "PA1", db=db,
        expected="1MHz 3.3Vpp",
    )
    assert r.ok
    assert r.data["kind"] == "request"
    text = Path(r.data["path"]).read_text(encoding="utf-8")
    assert "待用户测量" in text


def test_no_db_still_works(tmp_path, monkeypatch):
    from aiflow.core import paths

    monkeypatch.chdir(tmp_path)
    r = record_physical_measurement(
        "logic_analyzer", "SPI SCK", "1.002MHz",
    )
    assert r.ok
    assert r.data["path"].endswith(".md")
    # W0：无 db 也必须落工具侧 workspace，不写 CWD/.aiflow
    path = Path(r.data["path"]).resolve()
    assert path.is_relative_to(Path(paths.WORKSPACES_DIR).resolve())
    assert not (tmp_path / ".aiflow").exists()
    assert path.exists()


# ---------- 有 task_id：落 artifacts + DB ----------

def test_with_task_id_writes_artifact(db, task_id):
    r = record_physical_measurement(
        "oscilloscope", "PA1", "1.002MHz, 3.30Vpp",
        unit="MHz", expected="1MHz", task_id=task_id, db=db,
        notes="波形正常，上升沿陡峭",
    )
    assert r.ok
    assert r.data["task_id"] == task_id
    assert r.data["sequence"] == 1
    p = Path(r.data["path"])
    assert p.exists()
    assert p.name.startswith("measurement-001-result")

    # DB 里能查到
    arts = state.list_artifacts(db, task_id)
    assert arts.ok
    items = arts.data["artifacts"]
    assert len(items) == 1
    assert items[0]["type"] == "measurement"
    assert items[0]["node"] == "measurement"


def test_sequence_increments(db, task_id):
    r1 = record_physical_measurement(
        "multimeter", "VDD", "3.30", unit="V", task_id=task_id, db=db,
    )
    r2 = record_physical_measurement(
        "oscilloscope", "PA1", "1MHz", task_id=task_id, db=db,
    )
    r3 = record_physical_measurement(
        "multimeter", "VDD", "3.28", unit="V", task_id=task_id, db=db,
    )
    assert r1.data["sequence"] == 1
    assert r2.data["sequence"] == 2
    assert r3.data["sequence"] == 3
    # 三个文件都在
    art_dir = Path(r1.data["path"]).parent
    files = sorted(art_dir.glob("measurement-*.md"))
    assert len(files) == 3
    assert "001" in files[0].name
    assert "003" in files[2].name


def test_request_then_result_two_files(db, task_id):
    req = record_physical_measurement(
        "oscilloscope", "PA1",
        expected="1MHz 3.3Vpp", task_id=task_id, db=db,
    )
    res = record_physical_measurement(
        "oscilloscope", "PA1", "1.002MHz, 3.30Vpp",
        task_id=task_id, db=db,
    )
    assert req.data["kind"] == "request"
    assert res.data["kind"] == "result"
    assert Path(req.data["path"]).name.endswith("-request.md")
    assert Path(res.data["path"]).name.endswith("-result.md")


# ---------- label / attachment / 中文 ----------

def test_label_defaults_to_target(db, task_id):
    r = record_physical_measurement(
        "multimeter", "VBAT", "3.7", unit="V", task_id=task_id, db=db,
    )
    text = Path(r.data["path"]).read_text(encoding="utf-8")
    assert "Physical Measurement: VBAT" in text


def test_custom_label(db, task_id):
    r = record_physical_measurement(
        "multimeter", "VBAT", "3.7", unit="V",
        label="电池电压巡检", task_id=task_id, db=db,
    )
    text = Path(r.data["path"]).read_text(encoding="utf-8")
    assert "电池电压巡检" in text


def test_attachment_path_recorded(db, task_id):
    r = record_physical_measurement(
        "oscilloscope", "PA1", "1MHz",
        attachment_path="E:/shots/pa1_waveform.png",
        task_id=task_id, db=db,
    )
    text = Path(r.data["path"]).read_text(encoding="utf-8")
    assert "E:/shots/pa1_waveform.png" in text


def test_unicode_slug_no_task(tmp_path):
    db = str(tmp_path / "a.db")
    r = record_physical_measurement(
        "multimeter", "VDD 电压", "3.3", unit="V", db=db,
    )
    assert r.ok
    # 文件名含中文 slug
    assert "vdd-电压" in Path(r.data["path"]).name
