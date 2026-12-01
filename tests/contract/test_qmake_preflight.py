"""qmake preflight：init 优先用 README/docs 中的 qmake；doctor 报版本/候选。"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml

from aiflow.doctor.checks import run_doctor
from aiflow.tools.init import init_project


def _fake_qmake(path: Path, version: str = "5.14.2") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        path.write_text(f"@echo {version}\n", encoding="utf-8")
    else:
        path.write_text(
            "#!/bin/sh\n"
            'if [ "$1" = "-query" ] && [ "$2" = "QT_VERSION" ]; then\n'
            f"  echo {version}\n"
            "fi\n",
            encoding="utf-8",
        )
        path.chmod(0o755)
    return path


def _project(tmp_path: Path, readme_qmake: str) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    (root / "app.pro").write_text("TEMPLATE = app\nCONFIG -= qt\n", encoding="utf-8")
    (root / "README.md").write_text(
        f"# demo\n\nexport QMAKE={readme_qmake}\n", encoding="utf-8"
    )
    return root


def test_init_uses_qmake_from_readme(tmp_path):
    qmake = _fake_qmake(tmp_path / "qt" / "bin" / "qmake")
    root = _project(tmp_path, qmake.as_posix())
    out = tmp_path / "ws"

    r = init_project(str(root), output_dir=str(out))

    assert r.ok, r.to_dict()
    data = yaml.safe_load(Path(r.data["profile_yaml"]).read_text(encoding="utf-8"))
    assert data["version"] == 2
    assert data["build"]["host"]["qmake"] == qmake.as_posix()


def test_init_reports_multiple_qmake_candidates(tmp_path):
    q1 = _fake_qmake(tmp_path / "qt1" / "bin" / "qmake")
    q2 = _fake_qmake(tmp_path / "qt2" / "bin" / "qmake", "5.15.2")
    root = tmp_path / "proj"
    root.mkdir()
    (root / "app.pro").write_text("TEMPLATE = app\nCONFIG -= qt\n", encoding="utf-8")
    (root / "README.md").write_text(
        f"QMAKE={q1.as_posix()}\nALT={q2.as_posix()}\n", encoding="utf-8"
    )

    r = init_project(str(root), output_dir=str(tmp_path / "ws"))

    assert r.ok, r.to_dict()
    assert any("multiple qmake candidates" in g for g in r.data.get("gaps", []))


@pytest.mark.skipif(os.name == "nt", reason="POSIX qmake script for -query")
def test_doctor_warns_when_profile_qmake_differs_from_readme(tmp_path):
    profile_qmake = _fake_qmake(tmp_path / "qt-a" / "bin" / "qmake", "5.14.2")
    readme_qmake = _fake_qmake(tmp_path / "qt-b" / "bin" / "qmake", "5.15.4")
    root = tmp_path / "proj"
    root.mkdir()
    (root / "app.pro").write_text("TEMPLATE = app\nCONFIG -= qt\n", encoding="utf-8")
    (root / "README.md").write_text(
        f"export QMAKE={readme_qmake.as_posix()}\n", encoding="utf-8"
    )
    profile = tmp_path / "profile.yaml"
    profile.write_text(
        "version: 2\n"
        "project:\n"
        "  name: demo\n"
        "  type: qt-qmake\n"
        f"  root: {root}\n"
        "build:\n"
        "  host:\n"
        "    adapter: qmake\n"
        f"    qmake: {profile_qmake.as_posix()}\n"
        "    pro_file: app.pro\n"
        "deploy:\n"
        "  adapter: ssh\n",
        encoding="utf-8",
    )

    report = run_doctor(str(profile))
    items = {i["name"]: i for i in report.to_dict()["items"]}
    assert items["qmake_candidates"]["status"] == "warn"
    assert readme_qmake.as_posix() in items["qmake_candidates"]["message"]
    assert items["qmake_version"]["status"] == "info"
    assert "5.14.2" in items["qmake_version"]["message"]