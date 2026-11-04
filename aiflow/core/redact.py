"""脱敏（契约 §4.5 / N10 / D21）。

位置：aiflow/core/redact.py —— 发给模型前的脱敏层，本地 artifact 保留原文。
依赖：标准库（re / dataclasses）。
被依赖：阶段 2 起的 analyze / summary 节点。

阶段 0 范围：
  - API key / Bearer / JWT / AWS / GitHub token 等少量明确模式（硬编码，不可关闭）
  - alias 机制接口（供阶段 2 IP 别名 + .aiflow/redact.yaml 使用）
  - 只作用于外发 prompt，本地 artifact 完全不受影响

阶段 0 不做（留给阶段 2）：
  - 内网 IP 自动识别
  - .aiflow/redact.yaml 加载
  - 邮箱 / 公司绝对路径默认规则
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
    # 阶段 2 生效；阶段 0 不自动识别 IP，只作为接口占位
    keep_private_ips: bool = False


@dataclass
class RedactResult:
    text: str
    alias_map: dict[str, str] = field(default_factory=dict)
    hits: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# 内置规则（不可关闭，§4.5）
# 顺序很重要：特定前缀规则先跑，通用 key=value 兜底最后跑。
# 每条：(label, 编译后正则, 替换串)。用捕获组保留字段名/前缀，方便模型理解上下文。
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
        re.compile(
            r"\b(eyJ)[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+"
        ),
        r"\1***",
    ),
    # 通用兜底：specific 规则未命中时才生效
    (
        "api_key_assign",
        re.compile(
            rf"(?i)((?<![A-Za-z0-9]){_SECRET_NAMES}\s*[:=]\s*)"
            r"[A-Za-z0-9._\-]{16,}"
        ),
        r"\1***",
    ),
]


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------

def redact(text: str, config: RedactConfig | None = None) -> RedactResult:
    cfg = config or RedactConfig()
    hits: list[str] = []
    alias_map: dict[str, str] = {}

    # 1) 内置密钥模式（不可关闭）
    for label, rx, replacement in _BUILTIN_RULES:
        new_text, n = rx.subn(replacement, text)
        if n:
            text = new_text
            hits.append(label)

    # 2) 自定义正则（用户配置）
    for rule in cfg.custom_rules:
        try:
            rx = re.compile(rule.pattern)
        except re.error:
            continue
        new_text, n = rx.subn(rule.replace, text)
        if n:
            text = new_text
            hits.append(rule.label)

    # 3) 别名（字面串替换，长 pattern 优先，避免短串先吃掉长串）
    for alias in sorted(cfg.aliases, key=lambda a: -len(a.pattern)):
        if alias.pattern and alias.pattern in text:
            text = text.replace(alias.pattern, alias.alias)
            alias_map[alias.alias] = alias.description
            hits.append(f"alias:{alias.alias}")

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
