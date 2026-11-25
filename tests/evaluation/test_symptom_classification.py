"""P1-18：classify_symptom 评估集与标签准确率。

位置：tests/evaluation/test_symptom_classification.py（评估型，非单元）。
依赖：tests/evaluation/data/symptom_cases.yaml、
      aiflow.core.evidence._hit（离线关键词基线）、aiflow.core.llm.classify_symptom。
契约：
  1) 数据集 ≥100 条口语变体 + 负面样本；标签合法、覆盖每个标签；
  2) 指标函数（exact-match / micro-F1 / 负面准确率）可独立验证；
  3) 离线关键词基线在 CI 中确定性执行并守住回归下限；
  4) 真实 LLM 评估为 opt-in（AIFLOW_RUN_LLM_EVAL=1），要求
     exact-match ≥ 0.85、负面样本准确率 ≥ 0.90。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
import yaml

_DATA = Path(__file__).with_name("cases") / "symptom_cases.yaml"

VALID_TAGS = {
    "mcu_dead", "linux_crash", "linux_hang", "comm_failure",
    "fast_track", "physical", "unknown",
}
KINDS = {"positive", "multi", "negative"}

# P1-18 验收阈值（指挥官确认）
LLM_EXACT_MIN = 0.85
LLM_NEGATIVE_MIN = 0.90
# 离线关键词基线是回归下限，不是 LLM 目标；数值由实测校准后留余量。
KEYWORD_MICRO_F1_MIN = 0.55
KEYWORD_NEGATIVE_MIN = 0.85


# ---------------------------------------------------------------------------
# 数据与指标
# ---------------------------------------------------------------------------

def load_cases() -> list[dict]:
    if not _DATA.exists():
        pytest.fail(f"评估集不存在：{_DATA}（P1-18 待新增）")
    data = yaml.safe_load(_DATA.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        cases = data.get("cases")
    else:
        cases = data
    if not isinstance(cases, list) or not cases:
        pytest.fail("评估集必须是非空 cases 列表")
    return cases


def exact_match(predicted: list[str], expected: list[str]) -> bool:
    return set(predicted) == set(expected)


def compute_metrics(predictions: list[list[str]], cases: list[dict]) -> dict:
    if len(predictions) != len(cases):
        raise ValueError("predictions 与 cases 数量不一致")
    total = len(cases)
    exact = 0
    neg_total = neg_ok = 0
    tp = fp = fn = 0
    per_tag = {t: {"tp": 0, "fp": 0, "fn": 0, "support": 0} for t in VALID_TAGS}
    misclassified: list[str] = []

    for pred, case in zip(predictions, cases):
        pred_set = {t for t in pred if t in VALID_TAGS}
        exp_set = set(case["expected"])
        ok = pred_set == exp_set
        if ok:
            exact += 1
        else:
            misclassified.append(case["id"])
        if case["kind"] == "negative":
            neg_total += 1
            if ok:
                neg_ok += 1

        tp += len(pred_set & exp_set)
        fp += len(pred_set - exp_set)
        fn += len(exp_set - pred_set)
        for tag in VALID_TAGS:
            if tag in exp_set:
                per_tag[tag]["support"] += 1
            if tag in pred_set and tag in exp_set:
                per_tag[tag]["tp"] += 1
            elif tag in pred_set:
                per_tag[tag]["fp"] += 1
            elif tag in exp_set:
                per_tag[tag]["fn"] += 1

    def _prf(tp_: int, fp_: int, fn_: int) -> tuple[float, float, float]:
        precision = tp_ / (tp_ + fp_) if (tp_ + fp_) else 0.0
        recall = tp_ / (tp_ + fn_) if (tp_ + fn_) else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        return precision, recall, f1

    precision, recall, f1 = _prf(tp, fp, fn)
    for tag, row in per_tag.items():
        p, r, f = _prf(row["tp"], row["fp"], row["fn"])
        row.update({"precision": p, "recall": r, "f1": f})

    return {
        "total": total,
        "exact_correct": exact,
        "exact_accuracy": exact / total if total else 0.0,
        "negative_total": neg_total,
        "negative_accuracy": neg_ok / neg_total if neg_total else 0.0,
        "micro_precision": precision,
        "micro_recall": recall,
        "micro_f1": f1,
        "per_tag": per_tag,
        "misclassified": misclassified,
    }


def keyword_predict(project_type: str, symptom: str) -> list[str]:
    """离线确定性基线：复用 skills/symptom_keywords 词表 + 项目类型消歧。"""
    from aiflow.core.evidence import _hit

    tags = {
        tag for tag in (
            "mcu_dead", "linux_crash", "linux_hang",
            "comm_failure", "fast_track", "physical",
        )
        if _hit(symptom, tag)
    }
    if project_type.startswith("mcu-"):
        tags -= {"linux_crash", "linux_hang"}
    elif project_type.startswith(("linux-", "qt-")):
        tags -= {"mcu_dead"}
    return sorted(tags) if tags else ["unknown"]


# ---------------------------------------------------------------------------
# 1. 数据集契约
# ---------------------------------------------------------------------------

def test_dataset_contract() -> None:
    cases = load_cases()
    assert len(cases) >= 100, f"评估集需 ≥100 条，当前 {len(cases)}"

    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), "case id 必须唯一"
    symptoms = [c["symptom"] for c in cases]
    assert len(symptoms) == len(set(symptoms)), "symptom 文本必须唯一"

    tag_counts = {t: 0 for t in VALID_TAGS if t != "unknown"}
    neg = multi = 0
    for c in cases:
        assert c.get("kind") in KINDS, f"{c.get('id')}: 非法 kind {c.get('kind')!r}"
        assert str(c.get("symptom") or "").strip(), f"{c.get('id')}: symptom 为空"
        assert str(c.get("project_type") or "").strip(), f"{c.get('id')}: project_type 为空"
        assert str(c.get("why") or "").strip(), f"{c.get('id')}: why 为空"
        expected = c.get("expected")
        assert isinstance(expected, list) and expected, f"{c.get('id')}: expected 非空列表"
        assert set(expected) <= VALID_TAGS, f"{c.get('id')}: 非法标签 {set(expected) - VALID_TAGS}"

        if c["kind"] == "negative":
            neg += 1
            assert expected == ["unknown"], f"{c['id']}: 负面样本期望必须是 [unknown]"
        elif c["kind"] == "multi":
            multi += 1
            assert len(expected) >= 2, f"{c['id']}: 多标签样本需 ≥2 个标签"
            assert "unknown" not in expected, f"{c['id']}: 多标签样本不应含 unknown"
        else:
            assert len(expected) == 1, f"{c['id']}: 单标签样本只能有 1 个标签"
            assert expected[0] != "unknown", f"{c['id']}: unknown 只能用于负面样本"

        for tag in expected:
            if tag != "unknown":
                tag_counts[tag] += 1

    assert neg >= 20, f"负面样本需 ≥20，当前 {neg}"
    assert multi >= 15, f"多标签样本需 ≥15，当前 {multi}"
    thin = {t: n for t, n in tag_counts.items() if n < 10}
    assert not thin, f"这些标签覆盖不足 10 条：{thin}"


# ---------------------------------------------------------------------------
# 2. 指标函数自测
# ---------------------------------------------------------------------------

def test_metric_functions() -> None:
    cases = [
        {"id": "1", "kind": "positive", "expected": ["mcu_dead"]},
        {"id": "2", "kind": "positive", "expected": ["mcu_dead"]},
        {"id": "3", "kind": "multi", "expected": ["mcu_dead", "comm_failure"]},
        {"id": "4", "kind": "negative", "expected": ["unknown"]},
    ]
    preds = [["mcu_dead"], ["linux_crash"], ["mcu_dead"], ["unknown"]]
    m = compute_metrics(preds, cases)

    assert m["exact_correct"] == 2
    assert m["exact_accuracy"] == pytest.approx(0.5)
    assert m["negative_total"] == 1
    assert m["negative_accuracy"] == pytest.approx(1.0)
    # tp=3 (case1 mcu_dead, case3 mcu_dead, case4 unknown), fp=1 (case2 linux_crash),
    # fn=2 (case2 mcu_dead, case3 comm_failure)
    assert m["micro_precision"] == pytest.approx(0.75)
    assert m["micro_recall"] == pytest.approx(0.6)
    assert m["micro_f1"] == pytest.approx(2 * 0.75 * 0.6 / 1.35)
    # mcu_dead: support 3 (case1/2/3), tp 2, fn 1 → f1=0.8
    assert m["per_tag"]["mcu_dead"]["f1"] == pytest.approx(0.8)
    assert m["misclassified"] == ["2", "3"]


# ---------------------------------------------------------------------------
# 3. 离线关键词基线（CI 默认执行）
# ---------------------------------------------------------------------------

def test_keyword_baseline_floor() -> None:
    cases = load_cases()
    preds = [keyword_predict(c["project_type"], c["symptom"]) for c in cases]
    m = compute_metrics(preds, cases)
    print("\n[keyword baseline]\n" + json.dumps(m, ensure_ascii=False, indent=2))
    assert m["micro_f1"] >= KEYWORD_MICRO_F1_MIN, m
    assert m["negative_accuracy"] >= KEYWORD_NEGATIVE_MIN, m


# ---------------------------------------------------------------------------
# 4. 真实 LLM 评估（opt-in）
# ---------------------------------------------------------------------------

@pytest.mark.llm
@pytest.mark.skipif(
    os.environ.get("AIFLOW_RUN_LLM_EVAL") != "1" or os.environ.get("AIFLOW_ENABLE_LLM") != "1",
    reason="opt-in: set AIFLOW_ENABLE_LLM=1 and AIFLOW_RUN_LLM_EVAL=1 to call the real LLM",
)
def test_real_llm_accuracy_meets_threshold() -> None:
    from aiflow.core import llm

    cases = load_cases()
    preds: list[list[str]] = []
    failures: list[tuple[str, str]] = []

    for case in cases:
        result = None
        for _ in range(3):
            result = llm.classify_symptom(case["project_type"], case["symptom"])
            if result.get("ok"):
                break
            time.sleep(1.0)
        if not result or not result.get("ok"):
            failures.append((case["id"], str((result or {}).get("error"))))
            preds.append([])
        else:
            preds.append(list(result.get("tags") or []))
        time.sleep(0.05)

    if failures:
        pytest.fail(f"LLM 调用失败 {len(failures)} 条（示例）：{failures[:5]}")

    m = compute_metrics(preds, cases)
    print("\n[llm evaluation]\n" + json.dumps(m, ensure_ascii=False, indent=2))
    assert m["exact_accuracy"] >= LLM_EXACT_MIN, m
    assert m["negative_accuracy"] >= LLM_NEGATIVE_MIN, m