"""脱敏（契约 §4.5 / N10 / D21）。

位置：aiflow/core/redact.py —— 发给模型前的脱敏层，本地 artifact 保留原文。
依赖：标准库（re / dataclasses）。
被依赖：analyze / summary 节点。

优先级（安全优先）：
  1. 内置密钥规则（Bearer / API key / JWT / AWS / GitHub token，不可关闭）
     —— P2-12：先对**原始文本**扫一遍，避免 alias 拆分后漏扫；
  2. 用户配置的 aliases（精确字符串 → 语义别名）
  3. 自定义正则
  4. 内置密钥规则二次扫描（防御 alias/custom 拼出密钥形状）
  5. 通用内网 IP 替换（<INTERNAL_IP>），受 keep_private_ips 控制
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------

@dataclass
class AliasRule:
    """把一个具体字符串替换为别名，并在 prompt 中附带描述。"""
    pattern: str
    alias: str
    description: str = ""


@dataclass
class CustomRule:
    """正则替换规则。replace 直接透传给 re.sub（支持 \\1 反引）。"""
    pattern: str
    replace: str
    label: str = "custom"


@dataclass
class RedactConfig:
    aliases: list[AliasRule] = field(default_factory=list)
    custom_rules: list[CustomRule] = field(default_factory=list)
    # True: 保留内网 IP 原文（不自动替换）
    # False: 未命中 aliases 的内网 IP 统一替换为 <INTERNAL_IP>
    keep_private_ips: bool = False


@dataclass
class RedactResult:
    text: str
    alias_map: dict[str, str] = field(default_factory=dict)
    hits: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 内置规则（§4.5，不可关闭）
# 顺序：特定前缀 → 通用兜底
# ---------------------------------------------------------------------------

_SECRET_NAMES = (
    r"(?:api[_-]?key|apikey|access[_-]?token|auth[_-]?token"
    r"|secret[_-]?key|secret[_-]?access[_-]?key|access[_-]?key(?:[_-]?id)?"
    r"|private[_-]?key|password|passwd)"
)

_BUILTIN_RULES: list[tuple[str, re.Pattern[str], str]] = [
    (
        "bearer_token",
        re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-+/=]{20,}"),
        "Bearer ***",
    ),
    ("openai_key", re.compile(r"\b(sk-)[A-Za-z0-9]{20,}"), r"\1***"),
    ("aws_access_key", re.compile(r"\b(AKIA)[0-9A-Z]{16}\b"), r"\1***"),
    ("github_token", re.compile(r"\b(ghp_)[A-Za-z0-9]{36}\b"), r"\1***"),
    (
        "jwt",
        re.compile(r"\b(eyJ)[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+"),
        r"\1***",
    ),
    (
        "api_key_assign",
        re.compile(
            rf"(?i)((?<![A-Za-z0-9]){_SECRET_NAMES}\s*[:=]\s*)"
            r"[A-Za-z0-9._\-]{16,}"
        ),
        r"\1***",
    ),
]

# 内网 IP：10.x / 172.16-31.x / 192.168.x（不匹配公网 IP）
_PRIVATE_IP_PATTERN = re.compile(
    r"\b(?:"
    r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r")\b"
)

_INTERNAL_IP_ALIAS = "<INTERNAL_IP>"
_INTERNAL_IP_DESC = "内网 IP（已脱敏）"


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------

def _apply_builtin_rules(text: str, hits: list[str]) -> str:
    """跑内置密钥规则；同一 label 只记一次，避免二次扫描重复记账。"""
    for label, rx, replacement in _BUILTIN_RULES:
        new_text, n = rx.subn(replacement, text)
        if n:
            text = new_text
            if label not in hits:
                hits.append(label)
    return text


def redact(text: str, config: RedactConfig | None = None) -> RedactResult:
    cfg = config or RedactConfig()
    hits: list[str] = []
    alias_map: dict[str, str] = {}

    # 1) 内置密钥规则：先扫原始文本（P2-12，安全优先）
    text = _apply_builtin_rules(text, hits)

    # 2) 别名替换（长 pattern 优先，避免短串吃掉长串）
    for alias in sorted(cfg.aliases, key=lambda a: -len(a.pattern)):
        if alias.pattern and alias.pattern in text:
            text = text.replace(alias.pattern, alias.alias)
            alias_map[alias.alias] = alias.description
            hits.append(f"alias:{alias.alias}")

    # 3) 自定义正则
    for rule in cfg.custom_rules:
        try:
            rx = re.compile(rule.pattern)
        except re.error:
            continue
        new_text, n = rx.subn(rule.replace, text)
        if n:
            text = new_text
            hits.append(rule.label)

    # 4) 内置密钥规则二次扫描：alias/custom 可能拼出密钥形状（P2-12）
    text = _apply_builtin_rules(text, hits)

    # 5) 通用内网 IP 替换（aliases 未覆盖的剩余 IP）
    if not cfg.keep_private_ips:
        def _ip_repl(m: re.Match[str]) -> str:
            hits.append(f"private_ip:{m.group(0)}")
            return _INTERNAL_IP_ALIAS

        new_text, n = _PRIVATE_IP_PATTERN.subn(_ip_repl, text)
        if n:
            text = new_text
            alias_map.setdefault(_INTERNAL_IP_ALIAS, _INTERNAL_IP_DESC)

    return RedactResult(text=text, alias_map=alias_map, hits=hits)


def render_alias_map(alias_map: dict[str, str]) -> str:
    """把 alias_map 渲染成 §4.5 的 <alias_map> 片段，供 prompt 拼接。"""
    if not alias_map:
        return ""
    lines = ["<alias_map>"]
    for alias, desc in alias_map.items():
        lines.append(f"{alias} = {desc}" if desc else alias)
    lines.append("</alias_map>")
    return "\n".join(lines)
