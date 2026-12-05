"""Codex harness：managed block 增删、保留用户配置、拒绝未管理条目。"""
from __future__ import annotations

from aiflow.tools import harness_codex as hc


def _fake_entry():
    return {
        "command": "/opt/aiflow/runtime/python/bin/python3",
        "args": ["-P", "-m", "aiflow.cli", "serve"],
        "env": {"PYTHONPATH": "/opt/aiflow/runtime/app:/opt/aiflow/runtime/pylib"},
    }


def test_register_appends_managed_block(tmp_path, monkeypatch):
    monkeypatch.setattr(hc, "_codex_entry", _fake_entry)
    result = hc.register_codex_mcp(home=tmp_path)
    assert result.ok
    text = (tmp_path / ".codex" / "config.toml").read_text(encoding="utf-8")
    assert "# >>> aiflow managed >>>" in text
    assert "[mcp_servers.aiflow]" in text
    assert "aiflow.cli" in text
    assert "[mcp_servers.aiflow.env]" in text
    assert hc.status(home=tmp_path)["registered"] is True


def test_register_is_idempotent_and_preserves_other_config(tmp_path, monkeypatch):
    monkeypatch.setattr(hc, "_codex_entry", _fake_entry)
    config = tmp_path / ".codex" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text('[mcp_servers.other]\ncommand = "x"\n', encoding="utf-8")

    hc.register_codex_mcp(home=tmp_path)
    hc.register_codex_mcp(home=tmp_path)

    text = config.read_text(encoding="utf-8")
    assert text.count("[mcp_servers.aiflow]") == 1
    assert "[mcp_servers.other]" in text
    assert 'command = "x"' in text


def test_register_refuses_unmanaged_aiflow_table(tmp_path, monkeypatch):
    monkeypatch.setattr(hc, "_codex_entry", _fake_entry)
    config = tmp_path / ".codex" / "config.toml"
    config.parent.mkdir(parents=True)
    original = '[mcp_servers.aiflow]\ncommand = "manual"\n'
    config.write_text(original, encoding="utf-8")

    result = hc.register_codex_mcp(home=tmp_path)

    assert result.ok is False
    assert config.read_text(encoding="utf-8") == original


def test_unregister_removes_only_managed_block(tmp_path, monkeypatch):
    monkeypatch.setattr(hc, "_codex_entry", _fake_entry)
    config = tmp_path / ".codex" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text('[mcp_servers.other]\ncommand = "x"\n', encoding="utf-8")
    hc.register_codex_mcp(home=tmp_path)

    result = hc.unregister_codex_mcp(home=tmp_path)

    assert result.ok
    text = config.read_text(encoding="utf-8")
    assert "[mcp_servers.aiflow]" not in text
    assert "[mcp_servers.other]" in text
    assert hc.status(home=tmp_path)["registered"] is False


def test_unregister_removes_empty_config_file(tmp_path, monkeypatch):
    monkeypatch.setattr(hc, "_codex_entry", _fake_entry)
    hc.register_codex_mcp(home=tmp_path)
    config = tmp_path / ".codex" / "config.toml"
    assert config.is_file()

    hc.unregister_codex_mcp(home=tmp_path)

    assert not config.exists()


def test_dry_run_does_not_write(tmp_path, monkeypatch):
    monkeypatch.setattr(hc, "_codex_entry", _fake_entry)
    result = hc.register_codex_mcp(home=tmp_path, dry_run=True)
    assert result.ok and result.data["dry_run"] is True
    assert not (tmp_path / ".codex" / "config.toml").exists()