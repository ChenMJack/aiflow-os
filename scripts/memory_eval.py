#!/usr/bin/env python3
"""记忆检索评测：固定问题集 → recall@k / 证据命中 / memory 命中。

用法：
  python3 scripts/memory_eval.py --project d8007-real \
      --questions docs/analysis/memory_eval_questions_d8007.yaml
  # 绿色 runtime：
  AIFLOW_DEV_REPO=$PWD PYTHONPATH=runtime/pylib \
      runtime/python/bin/python3 scripts/memory_eval.py ...
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from aiflow.tools.recall import recall


def _blob(result: dict) -> str:
    parts = [
        result.get("title"), result.get("snippet"), result.get("summary"),
        result.get("path"), result.get("kind"), result.get("type"),
        result.get("memory_id"),
        " ".join(result.get("anchors") or []),
        " ".join(result.get("evidence_refs") or []),
    ]
    return " ".join(str(p) for p in parts if p).lower()


def _matches(result: dict, expect_any: list[str], expect_all: list[str]) -> bool:
    blob = _blob(result)
    any_ok = not expect_any or any(str(x).lower() in blob for x in expect_any)
    all_ok = all(str(x).lower() in blob for x in expect_all)
    return any_ok and all_ok


def evaluate(
    project: str,
    questions: list[dict],
    *,
    vault_root: str | None = None,
    top_k: int = 5,
    with_rag: bool = False,
    strategy: str | None = None,
    expand: bool = False,
) -> dict:
    rows = []
    for item in questions:
        qid = str(item.get("id") or f"q{len(rows) + 1}")
        question = str(item.get("question") or "").strip()
        expect_any = [str(x) for x in (item.get("expect_any") or [])]
        expect_all = [str(x) for x in (item.get("expect_all") or [])]
        expect_kind = str(item.get("expect_kind") or "")
        result = recall(
            project, question, vault_root=vault_root, limit=top_k, with_rag=with_rag,
            strategy=strategy or ("hybrid" if with_rag else "lexical"),
            expand=expand,
        )
        results = (result.data.get("results") or []) if result.ok else []
        hit_rank = next(
            (i + 1 for i, r in enumerate(results) if _matches(r, expect_any, expect_all)),
            None,
        )
        hit = hit_rank is not None
        memory_hit = any(r.get("kind") == "memory" for r in results)
        if expect_kind == "memory":
            hit = hit and memory_hit
        top = results[0] if results else {}
        rows.append({
            "id": qid,
            "question": question,
            "hit": bool(hit),
            "hit_rank": hit_rank,
            "memory_hit": bool(memory_hit),
            "expect_kind": expect_kind or "any",
            "top_kind": top.get("kind"),
            "top_title": str(top.get("title") or "")[:80],
            "count": len(results),
        })
    total = len(rows) or 1
    return {
        "project": project,
        "top_k": top_k,
        "with_rag": with_rag,
        "count": len(rows),
        "hits": sum(1 for r in rows if r["hit"]),
        "memory_hits": sum(1 for r in rows if r["memory_hit"]),
        "recall_at_k": round(sum(1 for r in rows if r["hit"]) / total, 3),
        "memory_hit_rate": round(sum(1 for r in rows if r["memory_hit"]) / total, 3),
        "mrr": round(sum(1.0 / r["hit_rank"] for r in rows if r["hit_rank"]) / total, 3),
        "precision_at_1": round(sum(1 for r in rows if r["hit_rank"] == 1) / total, 3),
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="memory retrieval evaluation")
    parser.add_argument("--project", required=True)
    parser.add_argument("--questions", required=True, help="YAML/JSON question list")
    parser.add_argument("--vault-root", default=None)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--rag", action="store_true", help="also merge code RAG hits")
    parser.add_argument(
        "--strategy", choices=["lexical", "hybrid", "rerank"], default=None,
        help="explicit recall strategy (default: lexical, or hybrid with --rag)",
    )
    parser.add_argument("--expand", action="store_true", help="enable synonym/ordinal expansion")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    path = Path(args.questions)
    try:
        questions = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    except (OSError, yaml.YAMLError) as exc:
        print(f"error: cannot read {path}: {exc}", file=sys.stderr)
        return 2
    if not isinstance(questions, list):
        print("error: questions must be a list", file=sys.stderr)
        return 2

    report = evaluate(
        args.project, questions,
        vault_root=args.vault_root, top_k=args.top_k, with_rag=args.rag,
        strategy=args.strategy, expand=args.expand,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print(f"project: {report['project']} | top_k: {report['top_k']} | rag: {report['with_rag']}")
    print(f"{'id':<4} {'hit':<4} {'mem':<4} {'top kind':<14} question")
    for row in report["rows"]:
        print(
            f"{row['id']:<4} {'Y' if row['hit'] else 'n':<4} "
            f"{'Y' if row['memory_hit'] else 'n':<4} "
            f"{str(row['top_kind'] or '-'):<14} {row['question'][:70]}"
        )
    print(
        f"recall@{report['top_k']}: {report['hits']}/{report['count']} "
        f"({report['recall_at_k']}); memory hit: {report['memory_hits']}/{report['count']} "
        f"({report['memory_hit_rate']}); MRR: {report['mrr']}; "
        f"precision@1: {report['precision_at_1']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())