"""T-5.26（P2-8）：doctor 的 `info` 状态不计入整体 ok。

结论 AY：`env_*` 只是环境特征，不是错误；用 `warn` 会让正常环境永远
"NEEDS ATTENTION"。新增 `info` 状态后，`ok` 只受 `warn` / `fail` 影响。
"""
from aiflow.doctor.checks import DoctorReport, run_doctor
from aiflow.doctor.report import render


def _item_states(report: DoctorReport) -> dict[str, str]:
    return {i.name: i.status for i in report.items}


def test_env_checks_use_info_status():
    r = run_doctor()
    states = _item_states(r)
    env_names = [n for n in states if n.startswith("env_")]
    assert env_names, "doctor 应记录 env_* 环境特征"
    for name in env_names:
        assert states[name] == "info", f"{name} 应为 info，实际 {states[name]}"


def test_write_guard_status_is_reported():
    r = run_doctor()
    states = _item_states(r)
    assert "write_guard" in states
    assert states["write_guard"] in {"ok", "info", "warn"}


def test_info_does_not_break_ok():
    r = DoctorReport()
    r.add("python", "ok", "Python 3.11")
    r.add("env_timezone", "info", "local timezone: UTC +0000")
    assert r.ok is True


def test_warn_and_fail_still_break_ok():
    warned = DoctorReport()
    warned.add("env_shell", "info", "SHELL=/bin/bash")
    warned.add("target_dir", "warn", "missing")
    assert warned.ok is False

    failed = DoctorReport()
    failed.add("env_shell", "info", "SHELL=/bin/bash")
    failed.add("python", "fail", "too old")
    assert failed.ok is False


def test_render_uses_info_symbol_and_reports_ok():
    r = DoctorReport()
    r.add("python", "ok", "Python 3.11")
    r.add("env_locale", "info", "locale: C.UTF-8")
    text = render(r)
    assert "[i] env_locale" in text
    assert "aiflow doctor: OK" in text


def test_to_dict_preserves_info_status():
    r = DoctorReport()
    r.add("env_encoding", "info", "default=utf-8")
    assert r.to_dict()["items"][0]["status"] == "info"