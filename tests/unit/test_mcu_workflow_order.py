"""MCU 链节点顺序测试：collect_physical 必须在 verify 之后（P0-8）。

理由：collect_physical 节点内部（physical_nodes.py 第 36-47 行）依赖
state_dict["verify"] 判断是否需要物理证据。如果它在 verify 之前执行，
state_dict.get("verify") 为 None，会跳过所有检查直接弹 gate，导致用户
在 analyze_crash 之后立刻被要求提供图片，而此时还没 patch、没 build、
没 deploy、没 verify。这与 VISION §2 C 类"verify 失败但用户放行才触发
物理证据"的设计意图不符。

对照组：qt_debug_crash.yaml 已是正确顺序（verify 在 collect_physical 之前），
作为 MCU 链的参照。
"""
from pathlib import Path

import yaml


def _load_nodes(workflow_name: str) -> list[str]:
    p = (
        Path(__file__).resolve().parents[2]
        / "aiflow" / "workflows" / f"{workflow_name}.yaml"
    )
    with p.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return list(data["nodes"])


def test_mcu_collect_physical_after_verify():
    """MCU 链：collect_physical 必须在 verify 之后（P0-8）。"""
    nodes = _load_nodes("mcu_debug_crash")
    assert "collect_physical" in nodes, "mcu_debug_crash 必须包含 collect_physical"
    assert "verify" in nodes, "mcu_debug_crash 必须包含 verify"
    ci = nodes.index("collect_physical")
    vi = nodes.index("verify")
    assert ci > vi, (
        f"collect_physical 在 verify 之前（collect_physical 索引={ci}, verify 索引={vi}）。"
        f"它依赖 state_dict['verify'] 判断是否触发 gate，必须先 verify 后 collect_physical。"
        f"当前顺序：{nodes}"
    )


def test_qt_collect_physical_after_verify_as_control():
    """Qt 链对照组：collect_physical 在 verify 之后（正确顺序，作为 MCU 链的参照）。"""
    nodes = _load_nodes("qt_debug_crash")
    assert "collect_physical" in nodes
    assert "verify" in nodes
    assert nodes.index("collect_physical") > nodes.index("verify")
