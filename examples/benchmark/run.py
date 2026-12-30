"""Evaluate original challenge cases with the pinned real local model, not a mock."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from reelqc.core import Cue
from reelqc.semantic import DEFAULT_THRESHOLD, LocalMiniLM, review_tracks

CASES = Path(__file__).with_name("cases.json")
THRESHOLDS = (DEFAULT_THRESHOLD, .65, .80)


def load_cases():
    return json.loads(CASES.read_text(encoding="utf-8"))


def metrics(rows):
    tp = sum(r["needs_review"] and r["state"] == "REVIEW" for r in rows)
    fp = sum(not r["needs_review"] and r["state"] == "REVIEW" for r in rows)
    tn = sum(not r["needs_review"] and r["state"] == "NO_SIGNAL" for r in rows)
    fn = sum(r["needs_review"] and r["state"] == "NO_SIGNAL" for r in rows)
    ratio = lambda a, b: round(a / b, 4) if b else None
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "unscored": sum(r["similarity"] is None for r in rows),
            "precision": ratio(tp, tp+fp), "recall": ratio(tp, tp+fn),
            "specificity": ratio(tn, tn+fp)}


def evaluate(engine, cases, threshold):
    rows = []
    for case in cases:
        language = case["language"]
        contract = {"schema": "reelqc-contract-1", "series_id": "synthetic-challenge",
                    "episodes": ["E01"], "source_language": "en-US",
                    "languages": {"en-US": {}, language: {}}}
        text = case["target"]
        parts = text if isinstance(text, list) else [text]
        targets = [Cue(i+1, i*4000//len(parts), (i+1)*4000//len(parts), part)
                   for i, part in enumerate(parts)]
        report = review_tracks({("E01", "en-US"): [Cue(1, 0, 4000, case["source"])],
                                ("E01", language): targets}, contract, engine, threshold)
        if len(report["windows"]) != 1:
            raise ValueError(f"Expected one challenge window: {case['id']}")
        window = report["windows"][0]
        rows.append({**{k: case[k] for k in ("id", "language", "category", "needs_review")},
                     **{k: window[k] for k in ("state", "similarity", "reasons")}})
    groups = defaultdict(list)
    for row in rows:
        groups[row["language"]].append(row)
    categories = defaultdict(list)
    for row in rows:
        categories[row["category"]].append(row)
    return {"threshold": threshold, "overall": metrics(rows),
            "by_language": {k: metrics(v) for k, v in sorted(groups.items())},
            "by_category": {k: metrics(v) for k, v in sorted(categories.items())},
            "misses": [r["id"] for r in rows if r["needs_review"] and r["state"] == "NO_SIGNAL"],
            "false_alarms": [r["id"] for r in rows if not r["needs_review"] and r["state"] == "REVIEW"],
            "cases": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model-dir", type=Path, default=Path(".models/minilm"))
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("output already exists")
    engine = LocalMiniLM(args.model_dir)
    cases = load_cases()
    result = {"schema": "reelqc-synthetic-challenge-1", "case_count": len(cases),
              "scope": "Author-written, bilingual paired challenge cases; small intentionally nonrepresentative data, no independent human validation or real studio performance. Thresholds exploratory, no automatic calibration.",
              "case_sha256": hashlib.sha256(CASES.read_bytes()).hexdigest(),
              "model": engine.name, "model_sha256": engine.model_sha256,
              "tokenizer_sha256": engine.tokenizer_sha256,
              "threshold_results": [evaluate(engine, cases, t) for t in THRESHOLDS]}
    with args.out.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    for r in result["threshold_results"]:
        print(r["threshold"], r["overall"], "misses:", ", ".join(r["misses"]))


if __name__ == "__main__":
    main()
