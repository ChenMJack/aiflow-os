"""用户级默认路径（~/.aiflow/defaults.yaml）契约测试。"""
from pathlib import Path

import yaml

from aiflow.core import defaults


def _make_workspace(tmp_path: Path) -> tuple[Path, Path, Path]:
    ws = tmp_path / "ws"
    vault = ws / "vault"
    data = ws / "data"
    vault.mkdir(parents=True)
    data.mkdir(parents=True)
    return ws, vault, data


def test_resolution_precedence(tmp_path, monkeypatch):
    # 隔离真实 ~/.aiflow，并清掉外部 env。
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("AIFLOW_VAULT_ROOT", raising=False)
    monkeypatch.delenv("AIFLOW_DATA_DIR", raising=False)

    _, vault, data = _make_workspace(tmp_path)
    result = defaults.write_defaults(vault, data)
    assert result["written"] is True

    assert defaults.resolve_vault_root() == vault.resolve()
    assert defaults.resolve_data_root() == data.resolve()

    # 环境变量优先于 defaults。
    monkeypatch.setenv("AIFLOW_VAULT_ROOT", str(tmp_path / "env-vault"))
    monkeypatch.setenv("AIFLOW_DATA_DIR", str(tmp_path / "env-data"))
    assert defaults.resolve_vault_root() == (tmp_path / "env-vault").resolve()
    assert defaults.resolve_data_root() == (tmp_path / "env-data").resolve()


def test_write_defaults_dry_run_does_not_create_file(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    _, vault, data = _make_workspace(tmp_path)

    result = defaults.write_defaults(vault, data, dry_run=True)

    assert result["dry_run"] is True
    assert result["written"] is False
    assert not defaults.defaults_path().exists()


def test_setup_default_workspace_writes_and_is_effective(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("AIFLOW_VAULT_ROOT", raising=False)
    monkeypatch.delenv("AIFLOW_DATA_DIR", raising=False)
    ws, vault, data = _make_workspace(tmp_path)

    from aiflow.cli import _cmd_setup
    from aiflow.core.paths import default_vault_root

    rc = _cmd_setup(default_workspace=str(ws))
    captured = capsys.readouterr()

    assert rc == 0
    assert "written" in captured.out
    payload = yaml.safe_load(defaults.defaults_path().read_text(encoding="utf-8"))
    assert payload["vault_root"] == str(vault.resolve())
    assert payload["data_root"] == str(data.resolve())
    # default_vault_root 在调用时解析，能立即看到新 defaults。
    assert default_vault_root() == vault.resolve()


def test_setup_default_workspace_requires_both_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    (tmp_path / "only-vault" / "vault").mkdir(parents=True)

    from aiflow.cli import _cmd_setup

    rc = _cmd_setup(default_workspace=str(tmp_path / "only-vault"))
    assert rc == 2
    assert not defaults.defaults_path().exists()


def test_show_defaults_is_read_only(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("AIFLOW_VAULT_ROOT", raising=False)
    monkeypatch.delenv("AIFLOW_DATA_DIR", raising=False)

    from aiflow.cli import _cmd_setup

    rc = _cmd_setup(show_defaults=True)
    out = capsys.readouterr().out

    assert rc == 0
    assert "defaults file:" in out
    assert not defaults.defaults_path().exists()


def test_setup_ui_autostart_writes_defaults(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    from aiflow.cli import _cmd_setup

    rc = _cmd_setup(ui_autostart=True, ui_port=9001)
    capsys.readouterr()
    assert rc == 0
    payload = yaml.safe_load(defaults.defaults_path().read_text(encoding="utf-8"))
    assert payload["ui"]["autostart"] is True
    assert payload["ui"]["port"] == 9001

    rc = _cmd_setup(no_ui_autostart=True)
    payload = yaml.safe_load(defaults.defaults_path().read_text(encoding="utf-8"))
    assert payload["ui"]["autostart"] is False


def test_rag_url_settings_reads_nested_rag(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    home = tmp_path / "home"
    home.mkdir()
    (home / "defaults.yaml").write_text(
        yaml.safe_dump({
            "vault_root": "/tmp/vault",
            "rag": {
                "addon_url": " https://example.test/addon.tar.gz ",
                "model_url": "https://example.test/model.tar.gz",
            },
        }),
        encoding="utf-8",
    )

    assert defaults.rag_url_settings() == {
        "addon_url": "https://example.test/addon.tar.gz",
        "model_url": "https://example.test/model.tar.gz",
    }


def test_rag_fallback_urls_accepts_string_and_list(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    home = tmp_path / "home"
    home.mkdir()
    (home / "defaults.yaml").write_text(
        yaml.safe_dump({
            "rag": {
                "addon_fallback_urls": "https://a/x.tar.gz, https://b/y.tar.gz",
                "model_fallback_urls": ["https://a/model.tar.gz"],
            },
        }),
        encoding="utf-8",
    )

    assert defaults.rag_fallback_urls() == {
        "addon_fallback_urls": ["https://a/x.tar.gz", "https://b/y.tar.gz"],
        "model_fallback_urls": ["https://a/model.tar.gz"],
    }


def test_rag_url_settings_ignores_bad_shape(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    home = tmp_path / "home"
    home.mkdir()
    (home / "defaults.yaml").write_text("rag: not-a-mapping\n", encoding="utf-8")

    assert defaults.rag_url_settings() == {}


def test_ui_settings_reads_autostart_and_port(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFLOW_HOME", str(tmp_path / "home"))
    defaults.set_ui_autostart(True, port=8777)
    assert defaults.ui_settings() == {"autostart": True, "port": 8777}
    defaults.set_ui_autostart(False)
    assert defaults.ui_settings() == {"autostart": False, "port": 8777}
