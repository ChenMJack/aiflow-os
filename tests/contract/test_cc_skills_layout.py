"""C1：CC skills 布局与内容契约。

位置：tests/contract/test_cc_skills_layout.py
依赖：pytest、pyyaml、pathlib；不依赖 aiflow 运行时。
被依赖：无（契约测试）。

目的：`cc_skills/` 是给 Claude Code 的技能知识层，不是 aiflow 内部 LLM prompt。
本测试锁定三件事：
  1. 布局/manifest 与 PRODUCT_MODEL §8 一致，安装名唯一且带 aiflow- 前缀；
  2. 每个 SKILL.md 有可被 CC 识别的 name/description frontmatter；
  3. 技能内容不写死公司/芯片/IP（知识外置），且必含无痕/证据/确认等硬规则。
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

CC_SKILLS = Path(__file__).resolve().parents[2] / "cc_skills"
MANIFEST = CC_SKILLS / "manifest.yaml"

REQUIRED_KINDS = {"onboarding", "usage", "router", "role"}
REQUIRED_ROLES = {"architect", "developer", "qa"}

# 公司/项目/芯片/IP 特征：这些只能出现在 profile 或工具侧数据里，不能进 CC 技能知识。
FORBIDDEN_TERMS = (
    "192.168.",
    "DESKTOP-",
    "E:\\",
    "E:/",
    "/opt/App",
    "D8013",
    "D500",
    "D86",
    "HC32",
    "TestTool",
    "upper_pc_sim3",
    "RK3568",
    "LPC1765",
    "HC32L110",
)


def _load_manifest() -> dict:
    assert MANIFEST.exists(), "cc_skills/manifest.yaml 不存在"
    data = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    assert isinstance(data, dict), "manifest 必须是 YAML 映射"
    return data


def _skills_by_source(manifest: dict) -> dict[str, dict]:
    entries = manifest.get("skills")
    assert isinstance(entries, list) and entries, "manifest.skills 必须是非空列表"
    out: dict[str, dict] = {}
    for entry in entries:
        assert isinstance(entry, dict), f"manifest 条目必须是映射: {entry!r}"
        source = entry.get("source")
        assert isinstance(source, str) and source, f"manifest 条目缺 source: {entry!r}"
        out[source] = entry
    return out


def _frontmatter(text: str) -> dict:
    assert text.startswith("---\n"), "SKILL.md 必须以 YAML frontmatter 开头"
    end = text.find("\n---\n", 4)
    assert end != -1, "SKILL.md frontmatter 未闭合"
    data = yaml.safe_load(text[4:end])
    assert isinstance(data, dict), "frontmatter 必须是 YAML 映射"
    return data


def test_manifest_required_kinds_and_roles():
    manifest = _load_manifest()
    entries = _skills_by_source(manifest)
    kinds = {entry.get("kind") for entry in entries.values()}
    assert REQUIRED_KINDS <= kinds, f"缺少技能类型: {REQUIRED_KINDS - kinds}"
    roles = {
        entry.get("role")
        for entry in entries.values()
        if entry.get("kind") == "role"
    }
    assert REQUIRED_ROLES <= roles, f"缺少基础角色: {REQUIRED_ROLES - roles}"
    # C5 之前不提前引入 manager/product（FUTURE_BACKLOG 的触发条件未到）。
    assert roles == REQUIRED_ROLES, f"本轮角色应只含 {sorted(REQUIRED_ROLES)}，实际 {sorted(roles)}"


def test_manifest_install_names_are_unique_and_prefixed():
    manifest = _load_manifest()
    names = [entry.get("install_name") for entry in manifest["skills"]]
    assert all(isinstance(name, str) and name for name in names), names
    assert len(names) == len(set(names)), f"install_name 重复: {names}"
    for name in names:
        assert name.startswith("aiflow-"), f"全局安装名必须带 aiflow- 前缀: {name}"
        assert re.fullmatch(r"[a-z0-9-]+", name), f"安装名只允许小写字母/数字/连字符: {name}"


def test_every_manifest_source_has_skill_md():
    manifest = _load_manifest()
    missing = [
        entry["source"]
        for entry in manifest["skills"]
        if not (CC_SKILLS / entry["source"] / "SKILL.md").is_file()
    ]
    assert not missing, f"manifest 声明但缺少 SKILL.md: {missing}"


def test_no_orphan_skill_dirs():
    manifest = _load_manifest()
    declared = {entry["source"] for entry in manifest["skills"]}
    actual = {
        path.parent.relative_to(CC_SKILLS).as_posix()
        for path in CC_SKILLS.rglob("SKILL.md")
    }
    assert actual == declared, f"SKILL.md 目录与 manifest 不一致: 多余={actual - declared} 缺少={declared - actual}"


def test_skill_frontmatter_matches_manifest():
    manifest = _load_manifest()
    errors: list[str] = []
    for entry in manifest["skills"]:
        path = CC_SKILLS / entry["source"] / "SKILL.md"
        text = path.read_text(encoding="utf-8")
        fm = _frontmatter(text)
        if fm.get("name") != entry["install_name"]:
            errors.append(f"{entry['source']}: name={fm.get('name')!r} != {entry['install_name']!r}")
        description = fm.get("description")
        if not isinstance(description, str) or not description.strip():
            errors.append(f"{entry['source']}: 缺少 description")
        elif len(description) > 200:
            errors.append(f"{entry['source']}: description 过长 ({len(description)} > 200)")
    assert not errors, errors


def test_skill_bodies_do_not_hardcode_company_knowledge():
    hits: list[str] = []
    for path in CC_SKILLS.rglob("SKILL.md"):
        text = path.read_text(encoding="utf-8")
        for term in FORBIDDEN_TERMS:
            if term in text:
                hits.append(f"{path.relative_to(CC_SKILLS)}: {term}")
    assert not hits, f"CC skills 不应写死公司/芯片/IP: {hits}"


def test_onboarding_covers_install_register_api_restart():
    text = (CC_SKILLS / "onboarding" / "SKILL.md").read_text(encoding="utf-8")
    for phrase in (
        "install.sh",
        "aiflow setup",
        "--install-cc-skills",
        "DEEPSEEK_API_KEY",
        "serve --check",
        "重启 CC",
        "不写",
    ):
        assert phrase in text, f"onboarding 缺少关键内容: {phrase}"
    # 安装器尚未实现时必须诚实降级，而不是让 CC 硬跑不存在的命令。
    assert "不存在" in text or "跳过" in text, "onboarding 必须说明 --install-cc-skills 不可用时的降级"


def test_usage_covers_tool_first_no_trace_and_evidence():
    text = (CC_SKILLS / "usage" / "SKILL.md").read_text(encoding="utf-8")
    for phrase in (
        "brief",
        "doctor",
        "tool-first",
        "无痕",
        "用户原话",
        "evidence_id",
        "不可逆",
        "不写",
    ):
        assert phrase in text, f"usage 缺少关键内容: {phrase}"


def test_router_covers_roles_and_fallback():
    text = (CC_SKILLS / "router" / "SKILL.md").read_text(encoding="utf-8")
    for phrase in ("architect", "developer", "qa", "回退", "1-2"):
        assert phrase in text, f"router 缺少关键内容: {phrase}"


def test_each_role_states_evidence_and_confirmation():
    manifest = _load_manifest()
    for entry in manifest["skills"]:
        if entry.get("kind") != "role":
            continue
        text = (CC_SKILLS / entry["source"] / "SKILL.md").read_text(encoding="utf-8")
        assert "证据" in text, f"{entry['source']} 角色缺少证据要求"
        assert "确认" in text, f"{entry['source']} 角色缺少不可逆动作确认要求"
        assert "aiflow-usage" in text, f"{entry['source']} 必须引用 aiflow-usage 的硬规则"


def test_cc_skills_is_not_a_python_package():
    assert not (CC_SKILLS / "__init__.py").exists(), "cc_skills 是知识目录，不应打成 Python 包"