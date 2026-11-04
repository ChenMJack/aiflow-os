"""redact.py 脱敏测试（§4.5 / D21）：内置密钥、别名、IP 自动替换。"""
from aiflow.core.redact import (
    AliasRule,
    CustomRule,
    RedactConfig,
    redact,
    render_alias_map,
)


# ---------------------------------------------------------------------------
# 内置密钥规则（不可关闭）
# ---------------------------------------------------------------------------

def test_bearer_token_redacted():
    r = redact("Authorization: Bearer abcdefghijklmnopqrstuvwxyz123456")
    assert "Bearer ***" in r.text
    assert "abcdefghijklmnopqrstuvwxyz" not in r.text
    assert "bearer_token" in r.hits


def test_openai_key_redacted():
    r = redact("key=sk-abcdefghijklmnopqrstu123456")
    assert "sk-***" in r.text
    assert "sk-abcdefghijklmnopqrstu123456" not in r.text


def test_aws_access_key_redacted():
    r = redact("AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE")
    assert "AKIA***" in r.text
    assert "AKIAIOSFODNN7EXAMPLE" not in r.text


def test_github_token_redacted():
    token = "ghp_" + "A" * 36
    r = redact(f"token: {token}")
    assert "ghp_***" in r.text
    assert token not in r.text


def test_jwt_redacted():
    jwt = (
        "eyJhbGciOiJIUzI1NiJ9."
        "eyJzdWIiOiIxMjM0NTY3ODkwIn0."
        "dQw4w9WgXcQ"
    )
    r = redact(f"auth={jwt}")
    assert "eyJ***" in r.text
    assert jwt not in r.text


def test_api_key_assign_with_preserved_name():
    r = redact("api_key = abcdefghijklmnop1234")
    assert "api_key = ***" in r.text
    assert "abcdefghijklmnop1234" not in r.text


def test_secret_access_key_assign():
    r = redact("AWS_SECRET_ACCESS_KEY=abcdefghijklmnop1234")
    assert "***" in r.text
    assert "abcdefghijklmnop1234" not in r.text


def test_password_assign_redacted():
    r = redact("password: superlongsecretvalue12345")
    assert "password: ***" in r.text


# ---------------------------------------------------------------------------
# 别名机制
# ---------------------------------------------------------------------------

def test_alias_replaced_and_mapped():
    cfg = RedactConfig(aliases=[
        AliasRule("192.168.1.50", "<TARGET_IP>", "RK3568 目标板"),
    ])
    r = redact("ssh root@192.168.1.50 端口 22", cfg)
    assert r.text == "ssh root@<TARGET_IP> 端口 22"
    assert r.alias_map == {"<TARGET_IP>": "RK3568 目标板"}
    assert "alias:<TARGET_IP>" in r.hits


def test_alias_longer_pattern_first():
    cfg = RedactConfig(aliases=[
        AliasRule("192.168.1.50", "<TARGET_IP>", "目标板"),
        AliasRule("192.168.1.50:8080", "<TARGET_PORT>", "目标板端口"),
    ])
    r = redact("connect 192.168.1.50:8080 and 192.168.1.50", cfg)
    assert r.text == "connect <TARGET_PORT> and <TARGET_IP>"


def test_alias_no_match_no_entry():
    cfg = RedactConfig(aliases=[AliasRule("192.168.99.99", "<X>", "")])
    r = redact("no match here", cfg)
    assert r.text == "no match here"
    assert r.alias_map == {}


# ---------------------------------------------------------------------------
# 自定义正则
# ---------------------------------------------------------------------------

def test_custom_rule_applied():
    cfg = RedactConfig(custom_rules=[
        CustomRule(pattern=r"PROJ-\d{6}", replace="<PROJECT_ID>", label="proj_id"),
    ])
    r = redact("task PROJ-123456 and PROJ-999999 done", cfg)
    assert r.text == "task <PROJECT_ID> and <PROJECT_ID> done"
    assert "proj_id" in r.hits


def test_custom_rule_invalid_regex_skipped():
    cfg = RedactConfig(custom_rules=[
        CustomRule(pattern="[unclosed", replace="x", label="bad"),
    ])
    r = redact("hello", cfg)
    assert r.text == "hello"


def test_custom_rule_with_backreference():
    cfg = RedactConfig(custom_rules=[
        CustomRule(pattern=r"(user=)(\w+)", replace=r"\1<USER>", label="user"),
    ])
    r = redact("login user=embedsky ok", cfg)
    assert r.text == "login user=<USER> ok"


# ---------------------------------------------------------------------------
# 内网 IP 自动替换（阶段 2）
# ---------------------------------------------------------------------------

def test_private_ip_replaced_by_default():
    text = "host 10.0.0.1 and 192.168.1.50"
    r = redact(text)
    assert "10.0.0.1" not in r.text
    assert "192.168.1.50" not in r.text
    assert r.text.count("<INTERNAL_IP>") == 2
    assert "<INTERNAL_IP>" in r.alias_map


def test_private_ip_kept_when_keep_private_ips_true():
    text = "host 10.0.0.1 and 192.168.1.50"
    r = redact(text, RedactConfig(keep_private_ips=True))
    assert r.text == text
    assert r.alias_map == {}


def test_private_ip_alias_takes_precedence():
    cfg = RedactConfig(aliases=[
        AliasRule("192.168.1.50", "<TARGET_IP>", "目标板"),
    ])
    text = "target 192.168.1.50, other 10.0.0.1"
    r = redact(text, cfg)
    assert "<TARGET_IP>" in r.text
    assert "<INTERNAL_IP>" in r.text  # 10.0.0.1 走通用替换
    assert "192.168.1.50" not in r.text
    assert "10.0.0.1" not in r.text
    assert r.alias_map["<TARGET_IP>"] == "目标板"
    assert "<INTERNAL_IP>" in r.alias_map


def test_public_ip_not_replaced():
    # 8.8.8.8 是公网 DNS，不是内网，不动
    text = "dns 8.8.8.8"
    r = redact(text)
    assert r.text == text
    assert r.alias_map == {}


def test_172_16_to_31_range_boundary():
    # 172.16.0.1 ~ 172.31.255.255 是内网，172.15 和 172.32 不是
    text = "a 172.16.0.1 b 172.31.0.1 c 172.15.0.1 d 172.32.0.1"
    r = redact(text)
    assert "172.16.0.1" not in r.text
    assert "172.31.0.1" not in r.text
    assert "172.15.0.1" in r.text
    assert "172.32.0.1" in r.text


# ---------------------------------------------------------------------------
# 组合 & 边界
# ---------------------------------------------------------------------------

def test_combined_secret_and_ip():
    cfg = RedactConfig(aliases=[AliasRule("192.168.1.50", "<TARGET_IP>", "板子")])
    text = "Authorization: Bearer abcdefghijklmnopqrstuvwxyz 连接 192.168.1.50 和 10.0.0.5"
    r = redact(text, cfg)
    assert "Bearer ***" in r.text
    assert "<TARGET_IP>" in r.text
    assert "<INTERNAL_IP>" in r.text
    assert "abcdefghijklmnopqrstuvwxyz" not in r.text
    assert "192.168.1.50" not in r.text
    assert "10.0.0.5" not in r.text
    assert "bearer_token" in r.hits
    assert "alias:<TARGET_IP>" in r.hits
    assert any(h.startswith("private_ip:") for h in r.hits)


def test_normal_text_unchanged():
    text = "hello world, git status, ls -la"
    r = redact(text)
    assert r.text == text
    assert r.hits == []
    assert r.alias_map == {}


def test_empty_text():
    r = redact("")
    assert r.text == ""
    assert r.hits == []


# ---------------------------------------------------------------------------
# render_alias_map
# ---------------------------------------------------------------------------

def test_render_alias_map_empty():
    assert render_alias_map({}) == ""


def test_render_alias_map_format():
    out = render_alias_map({
        "<TARGET_IP>": "目标板",
        "<BUILD_SERVER>": "构建服务器",
    })
    lines = out.splitlines()
    assert lines[0] == "<alias_map>"
    assert lines[-1] == "</alias_map>"
    assert "<TARGET_IP> = 目标板" in lines
    assert "<BUILD_SERVER> = 构建服务器" in lines


def test_render_alias_map_missing_description():
    out = render_alias_map({"<X>": ""})
    assert "<X>" in out.splitlines()
