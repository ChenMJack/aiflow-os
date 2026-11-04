"""errors.py：11 种错误类型全覆盖，重试策略符合附录 C.2，查询函数两种行为。"""
import pytest

from aiflow.core.errors import (
    ErrorType,
    RetryPolicy,
    all_error_types,
    get_policy,
    get_policy_or_default,
    is_retryable,
)


def test_all_error_types_count():
    # §5.1 枚举共 11 种
    assert len(all_error_types()) == 11


def test_enum_values_match_contract_strings():
    expected = {
        "env", "build", "deploy", "network", "permission", "timeout",
        "cancelled", "llm_schema", "policy_denied", "workspace_denied", "unknown",
    }
    assert {e.value for e in ErrorType} == expected


def test_every_type_has_policy():
    for t in ErrorType:
        assert isinstance(get_policy(t), RetryPolicy)


@pytest.mark.parametrize(
    "type_,retryable,max_retries,backoff,action",
    [
        (ErrorType.ENV,              False, 0, False, "pause"),
        (ErrorType.BUILD,            True,  3, False, "go_fix_code"),
        (ErrorType.DEPLOY,           True,  1, False, "retry_then_pause"),
        (ErrorType.NETWORK,          True,  3, True,  "retry"),
        (ErrorType.PERMISSION,       False, 0, False, "pause"),
        (ErrorType.TIMEOUT,          False, 0, False, "pause"),
        (ErrorType.CANCELLED,        False, 0, False, "stop"),
        (ErrorType.LLM_SCHEMA,       True,  2, False, "retry_then_degrade"),
        (ErrorType.POLICY_DENIED,    False, 0, False, "stop"),
        (ErrorType.WORKSPACE_DENIED, False, 0, False, "gate_or_stop"),
        (ErrorType.UNKNOWN,          False, 0, False, "pause"),
    ],
)
def test_policy_table(type_, retryable, max_retries, backoff, action):
    p = get_policy(type_)
    assert p.retryable is retryable
    assert p.max_retries == max_retries
    assert p.backoff is backoff
    assert p.graph_action == action


def test_get_policy_accepts_string():
    assert get_policy("build").max_retries == 3


def test_get_policy_strict_unknown_raises():
    with pytest.raises(ValueError):
        get_policy("buidl")  # 故意拼错


def test_get_policy_or_default_unknown_returns_unknown_policy():
    p = get_policy_or_default("buidl")
    assert p == get_policy(ErrorType.UNKNOWN)


def test_is_retryable_shortcut():
    assert is_retryable("build") is True
    assert is_retryable("policy_denied") is False
    assert is_retryable("not_a_real_type") is False  # 宽容：按 unknown 处理


def test_retry_policy_is_frozen():
    p = get_policy(ErrorType.BUILD)
    with pytest.raises(Exception):
        p.max_retries = 99  # type: ignore[misc]
