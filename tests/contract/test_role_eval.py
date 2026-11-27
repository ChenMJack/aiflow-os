"""P2-10 契约：角色评估 harness。

位置：tests/contract/test_role_eval.py
契约：
  1) 解析 evals/scenarios.md 的 id/title；
  2) record 六维 0-2，写 scores.md + scores.jsonl；
  3) summary 计算维度平均与总分平均；
  4) 非法角色/场景/分数拒绝；
  5) 真实 vault 7 角色各有 5 场景；
  6) CLI list/record/summary。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aiflow.tools.role_eval import (
    DIMENSIONS, list_scenarios, parse_scenarios, record_score, summarize,
)

ROOT = Path(__file__).resolve().parents[2]
REAL_VAULT = ROOT / "vault"


def _setup(tmp_path: Path):
    vault = tmp_path / "vault"
    evals = vault / "roles" / "demo" / "evals"
    evals.mkdir(parents=True)
    (evals / "scenarios.md").write_text(
        "# Demo\n\n## D1 — First\n\n- x\n\n## D2 — Second\n\n- y\n",
        encoding="utf-8",
    )
    return vault


def _scores(value: int = 2) -> dict:
    return {key: value for key in DIMENSIONS}


def test_parse_scenarios(tmp_path):
    vault = _setup(tmp_path)
    scenarios, err = parse_scenarios("demo", vault_root=vault)
    assert err is None
    assert [s["id"] for s in scenarios] == ["D1", "D2"]
    assert scenarios[0]["title"] == "First"


def test_list_scenarios(tmp_path):
    vault = _setup(tmp_path)
    r = list_scenarios("demo", vault_root=vault)
    assert r.ok
    assert len(r.data["scenarios"]) == 2
    assert set(r.data["dimensions"]) == set(DIMENSIONS)


def test_record_and_summary(tmp_path):
    vault = _setup(tmp_path)
    r = record_score("demo", "D1", _scores(2), notes="good", vault_root=vault)
    assert r.ok, r.to_dict()
    assert r.data["total"] == 12
    assert (vault / "roles" / "demo" / "evals" / "scores.md").is_file()
    jsonl = vault / "roles" / "demo" / "evals" / "scores.jsonl"
    assert jsonl.is_file()
    assert json.loads(jsonl.read_text(encoding="utf-8").splitlines()[0])["scenario"] == "D1"

    assert record_score("demo", "D2", _scores(1), vault_root=vault).ok
    s = summarize("demo", vault_root=vault)
    assert s.ok
    assert s.data["count"] == 2
    assert s.data["averages"]["evidence"] == 1.5
    assert s.data["total_avg"] == 9.0


def test_invalid_scenario_role_and_scores(tmp_path):
    vault = _setup(tmp_path)
    assert not record_score("demo", "D9", _scores(2), vault_root=vault).ok
    assert not record_score("ghost", "D1", _scores(2), vault_root=vault).ok
    assert not record_score("demo", "D1", _scores(3), vault_root=vault).ok
    partial = _scores(2)
    del partial["evidence"]
    assert not record_score("demo", "D1", partial, vault_root=vault).ok


def test_real_vault_roles_have_five_scenarios():
    if not REAL_VAULT.is_dir():
        pytest.skip("vault 尚未创建")
    roles = sorted(p.name for p in (REAL_VAULT / "roles").iterdir() if p.is_dir())
    assert len(roles) >= 7
    for role in roles:
        scenarios, err = parse_scenarios(role, vault_root=REAL_VAULT)
        assert err is None
        assert scenarios and len(scenarios) == 5, f"{role}: {scenarios}"


def test_cli_eval_list_record_summary(tmp_path, capsys):
    from aiflow.cli import main
    vault = _setup(tmp_path)

    rc = main(["role", "eval", "list", "demo", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and len(payload["data"]["scenarios"]) == 2

    rc = main([
        "role", "eval", "record", "--role", "demo", "--scenario", "D1",
        "--reads-context", "2", "--evidence", "2", "--missed-risks", "2",
        "--overreach", "2", "--actionable", "2", "--questions", "2",
        "--vault-root", str(vault),
    ])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["total"] == 12

    rc = main(["role", "eval", "summary", "--role", "demo", "--vault-root", str(vault)])
    payload = json.loads(capsys.readouterr().out.strip())
    assert rc == 0 and payload["data"]["count"] == 1