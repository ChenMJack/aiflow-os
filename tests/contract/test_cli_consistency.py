"""CLI 输出信封一致性（round-3 新 CC 测试发现）。"""
from __future__ import annotations

import json

import pytest

from aiflow.cli import main
from aiflow.core.profile import load_profile
from aiflow.tools.handoff import init_handoff


def test_doctor_json_uses_tool_result_envelope(capsys):
    rc = main(["doctor", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc in (0, 1)
    assert payload["tool_name"] == "doctor"
    assert "data" in payload
    assert isinstance(payload["data"]["items"], list)
    assert payload["ok"] == payload["data"]["ok"]
    assert isinstance(payload["errors"], list)


def test_invalid_task_id_message_explains_format(tmp_path):
    r = init_handoff("demo", "takeover-recon", vault_root=str(tmp_path))
    assert not r.ok
    message = r.errors[0].message
    assert "T-<alnum/->" in message
    assert "T-takeover-recon" in message


def test_profile_directory_error_is_actionable(tmp_path):
    with pytest.raises(ValueError) as excinfo:
        load_profile(tmp_path)
    message = str(excinfo.value)
    assert "profile path is a directory" in message
    assert "profile.yaml" in message


def test_init_accepts_json_flag(tmp_path, capsys):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "app.pro").write_text("TEMPLATE = app\nCONFIG -= qt\n", encoding="utf-8")
    out = tmp_path / "out"

    rc = main(["init", str(proj), "--output", str(out), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["ok"] is True
    assert (out / "profile.yaml").is_file()


def test_doctor_auto_resolves_profile_from_cwd(tmp_path, monkeypatch, capsys):
    import aiflow.core.profile as profile_mod

    prof = tmp_path / "profile.yaml"
    prof.write_text(
        "version: 1\n"
        "project:\n"
        "  name: demo\n"
        "  type: c-qmake\n"
        f"  root: {tmp_path}\n"
        "workspace:\n"
        "  write_paths: ['.']\n"
        "  readonly_paths: []\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(profile_mod, "resolve_profile_path", lambda cwd=None: prof)

    main(["doctor", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["data"].get("project_recognition") is not None