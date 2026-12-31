"""Evaluate the semantic checker against the labeled dataset.

    python evals/run_eval.py

Reports precision/recall/F1 for smell detection. Run this before adding or
changing a rule in semantic.py; a rule that lowers F1 does not ship.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agentic_sdlc.semantic import requirement_smells
from agentic_sdlc.spec import Requirement

rows = [json.loads(line) for line in
        (Path(__file__).parent / "spec_quality.jsonl").read_text().splitlines() if line]
tp = fp = fn = tn = 0
for row in rows:
    flagged = bool(requirement_smells(Requirement(id="REQ-000", text=row["text"])))
    if flagged and row["smell"]:
        tp += 1
    elif flagged:
        fp += 1
        print(f"FP: {row['text']}")
    elif row["smell"]:
        fn += 1
        print(f"FN: {row['text']}")
    else:
        tn += 1
precision = tp / (tp + fp) if tp + fp else 1.0
recall = tp / (tp + fn) if tp + fn else 1.0
f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
print(f"n={len(rows)} TP={tp} FP={fp} FN={fn} TN={tn}")
print(f"precision={precision:.3f} recall={recall:.3f} F1={f1:.3f}")
