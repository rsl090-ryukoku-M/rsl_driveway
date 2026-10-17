#!/usr/bin/env python3
"""Estimate screening performance from the returned stratified human audit."""
import csv, json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "validation_sample.csv"
LABELS = Path.home() / "ダウンロード/national_screening_validation_labels.csv"
OUT = ROOT / "results/validation_metrics.json"

def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def main():
    sample = {r["image_id"]: r for r in read(SAMPLE)}
    labels = [r for r in read(LABELS) if r.get("mountain_visible") in {"0", "1"}]
    joined = []
    for r in labels:
        if r["image_id"] not in sample:
            continue
        s = sample[r["image_id"]]
        appeal = r.get("mountain_appeal", "")
        if r["mountain_visible"] == "1" and appeal == "":
            continue
        actual_vis = int(r["mountain_visible"])
        actual_ge3 = int(actual_vis == 1 and int(appeal) >= 3)
        actual_ge4 = int(actual_vis == 1 and int(appeal) >= 4)
        predicted = int(s["audit_stratum"] == "screen_positive")
        joined.append({"route": s["route"], "stratum": s["audit_stratum"],
                       "weight": float(s["expansion_weight"]), "vis": actual_vis,
                       "ge3": actual_ge3, "ge4": actual_ge4, "pred": predicted})

    def metrics(target):
        c = defaultdict(float)
        for r in joined:
            y, p, w = r[target], r["pred"], r["weight"]
            c[{(1,1):"TP",(0,1):"FP",(1,0):"FN",(0,0):"TN"}[(y,p)]] += w
        tp, fp, fn, tn = (c[k] for k in ("TP","FP","FN","TN"))
        return {"weighted_confusion": dict(c), "estimated_population_n": tp+fp+fn+tn,
                "precision": tp/(tp+fp) if tp+fp else None,
                "recall": tp/(tp+fn) if tp+fn else None,
                "accuracy": (tp+tn)/(tp+fp+fn+tn) if tp+fp+fn+tn else None,
                "balanced_accuracy": ((tp/(tp+fn))+(tn/(tn+fp)))/2 if tp+fn and tn+fp else None}

    summary = {"audited_labeled_n": len(joined), "audit_sample_n": len(sample),
               "metrics_for_current_ge3_target": metrics("ge3"),
               "metrics_for_attractive_ge4_target": metrics("ge4"),
               "note": "Stratum weights expand the random audit sample to the previously unlabeled candidate population. This tests these seven held-out scenic routes, not every Japanese road; predictions for appeal are conditional on mountain visibility."}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
