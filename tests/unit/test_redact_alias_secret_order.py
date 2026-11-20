"""P2-12：脱敏的内置密钥规则不能被 alias 替换绕过。

位置：tests/unit/test_redact_alias_secret_order.py。
依赖：aiflow.core.redact。
契约（审计结论 Q）：
  1) alias 拆分密钥后，原始文本中的密钥仍必须被内置规则脱敏；
  2) alias / 自定义规则“拼出”的密钥形状，必须被二次扫描脱敏；
  3) 非密钥文本的 alias 行为保持不变。
"""
from __future__ import annotations

from aiflow.core.redact import AliasRule, CustomRule, RedactConfig, redact


def test_alias_must_not_split_openai_key():
    cfg = RedactConfig(aliases=[AliasRule("sk-abcdefghijklmnop", "<PROJ_KEY>", "")])
    text = "key=sk-abcdefghijklmnopqrstu123456"

    r = redact(text, cfg)

    assert "sk-abcdefghijklmnopqrstu123456" not in r.text
    assert "qrstu123456" not in r.text, f"密钥尾部泄漏：{r.text}"
    assert "openai_key" in r.hits


def test_alias_must_not_split_password_value():
    cfg = RedactConfig(aliases=[AliasRule("superlong", "<X>", "")])
    text = "password: superlongsecretvalue12345"

    r = redact(text, cfg)

    assert "superlongsecretvalue12345" not in r.text
    assert "secretvalue12345" not in r.text, f"密码尾部泄漏：{r.text}"
    assert "api_key_assign" in r.hits


def test_alias_output_secret_is_rescanned():
    cfg = RedactConfig(aliases=[
        AliasRule("MYKEY", "sk-abcdefghijklmnopqrstu123456", ""),
    ])

    r = redact("MYKEY", cfg)

    assert "abcdefghijklmnopqrstu123456" not in r.text
    assert "openai_key" in r.hits


def test_custom_rule_output_secret_is_rescanned():
    cfg = RedactConfig(custom_rules=[
        CustomRule(pattern="TOKENHERE", replace="sk-abcdefghijklmnopqrstu123456", label="t"),
    ])

    r = redact("TOKENHERE", cfg)

    assert "abcdefghijklmnopqrstu123456" not in r.text
    assert "openai_key" in r.hits


def test_non_secret_alias_still_applies():
    cfg = RedactConfig(aliases=[AliasRule("embedsky", "<USER>", "工程师")])

    r = redact("login user=embedsky ok", cfg)

    assert r.text == "login user=<USER> ok"
    assert "alias:<USER>" in r.hits