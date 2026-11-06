"""_resolve_token_budget 三级回退测试：params > profile（整数/字典）> 默认。"""
from __future__ import annotations

import yaml

from aiflow.core.runner import _DEFAULT_TOKEN_BUDGET, _resolve_token_budget


def _profile(tmp_path, budget=None):
    root = tmp_path / "proj"
    root.mkdir(exist_ok=True)
    af = root / ".aiflow"
    af.mkdir(exist_ok=True)
    prof = {
        "version": 1,
        "project": {"name": "p", "type": "linux-arm", "root": ".."},
        "workspace": {"write_paths": ["."], "readonly_paths": []},
    }
    if budget is not None:
        prof["token_budget"] = budget
    pp = af / "profile.yaml"
    pp.write_text(yaml.safe_dump(prof), encoding="utf-8")
    return str(pp)


def test_params_wins_over_profile(tmp_path):
    pp = _profile(tmp_path, budget=80000)
    assert _resolve_token_budget({"token_budget": 1234, "profile": pp}, "wf") == 1234


def test_profile_int(tmp_path):
    pp = _profile(tmp_path, budget=60000)
    assert _resolve_token_budget({"profile": pp}, "wf") == 60000


def test_profile_dict_by_workflow(tmp_path):
    pp = _profile(tmp_path, budget={"default": 50000, "qt_debug_crash": 80000})
    assert _resolve_token_budget({"profile": pp}, "qt_debug_crash") == 80000


def test_profile_dict_falls_to_default(tmp_path):
    pp = _profile(tmp_path, budget={"default": 70000, "qt_debug_crash": 80000})
    assert _resolve_token_budget({"profile": pp}, "other_wf") == 70000


def test_profile_absent_uses_default(tmp_path):
    pp = _profile(tmp_path, budget=None)
    assert _resolve_token_budget({"profile": pp}, "wf") == _DEFAULT_TOKEN_BUDGET


def test_bad_profile_path_uses_default(tmp_path):
    assert _resolve_token_budget({"profile": str(tmp_path / "nope.yaml")}, "wf") == _DEFAULT_TOKEN_BUDGET


def test_bad_params_value_falls_through_to_profile(tmp_path):
    pp = _profile(tmp_path, budget=60000)
    # params 坏值 -> 跳过，落到 profile
    assert _resolve_token_budget({"token_budget": "abc", "profile": pp}, "wf") == 60000


def test_empty_params_default():
    assert _resolve_token_budget({}, "wf") == _DEFAULT_TOKEN_BUDGET


def test_negative_params_ignored(tmp_path):
    pp = _profile(tmp_path, budget=60000)
    assert _resolve_token_budget({"token_budget": -5, "profile": pp}, "wf") == 60000
