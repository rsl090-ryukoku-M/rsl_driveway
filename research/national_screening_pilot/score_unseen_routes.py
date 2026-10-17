#!/usr/bin/env python3
"""Score geographically diverse, held-out Mapillary road panoramas with CLIP.

Run on Metamon in the driveway environment. Scores are for the existing
mountain-visible appeal>=3 target, not a calibrated estimate of appeal>=4.
"""
import csv, json
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from sklearn.linear_model import LogisticRegression
from transformers import CLIPModel, CLIPProcessor

ROOT = Path.home() / "openness_pilot/full"
PILOT = ROOT / "national_screening_pilot"
MODEL_ID = "openai/clip-vit-base-patch32"

def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def write(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

def features(views):
    return np.concatenate([views.mean(axis=1), views.max(axis=1), views.std(axis=1)], axis=1)

def main():
    candidates = read(PILOT / "candidates.csv")
    labels = {r["image_id"]: r for r in read(ROOT / "labels/scenic_mountain_roads_visibility_appeal_clip_review_v2.csv")}
    z = np.load(ROOT / "clip_appeal_v1/clip_view_embeddings.npz")
    train_ids = z["ids"].tolist()
    train_views = z["embeddings"]
    y = np.asarray([int(labels[i]["mountain_appeal"] in {"3", "4", "5"}) for i in train_ids])
    clf = LogisticRegression(C=1.0, class_weight="balanced", max_iter=3000, solver="liblinear")
    clf.fit(features(train_views), y)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    processor = CLIPProcessor.from_pretrained(MODEL_ID, local_files_only=True)
    model = CLIPModel.from_pretrained(MODEL_ID, local_files_only=True).to(device).eval()
    cache_path = PILOT / "candidate_clip_embeddings_partial.npz"
    if cache_path.exists():
        cached = np.load(cache_path)
    else:
        cached = None
    ids = [r["image_id"] for r in candidates]
    if cached is not None and cached["ids"].tolist() == ids:
        view_embeddings = cached["embeddings"]
        print(f"reusing cached embeddings for {len(ids)} candidates", flush=True)
    else:
        all_views = []
        for n, row in enumerate(candidates, 1):
            images = [Image.open(PILOT / "input/views" / row["image_id"] / f"view_{i}.jpg").convert("RGB") for i in range(8)]
            batch = processor(images=images, return_tensors="pt")
            batch = {k: v.to(device) for k, v in batch.items()}
            with torch.inference_mode():
                emb = model.get_image_features(**batch)
                if hasattr(emb, "pooler_output"):
                    emb = emb.pooler_output
                emb = emb / emb.norm(dim=-1, keepdim=True)
            all_views.append(emb.cpu().numpy().astype(np.float32))
            if n % 25 == 0 or n == len(candidates):
                np.savez_compressed(cache_path, ids=np.asarray(ids[:n]), embeddings=np.stack(all_views))
                print(f"embedded {n}/{len(candidates)}", flush=True)
        view_embeddings = np.stack(all_views)
    probs = clf.predict_proba(features(view_embeddings))[:, 1]
    results = []
    for row, p in zip(candidates, probs):
        q = {k: row[k] for k in ("image_id", "route", "sequence_id", "longitude", "latitude", "captured_at", "source_batch")}
        q["probability_appeal_ge3_if_mountain_visible"] = f"{p:.7f}"
        q["screen_positive_at_0_5"] = int(p >= 0.5)
        q["note"] = "Conditional score; not validated for mountain-invisible images or appeal>=4"
        results.append(q)
    write(PILOT / "predictions.csv", results)
    counts = {}
    for row in results:
        c = counts.setdefault(row["route"], {"n": 0, "screen_positive_at_0_5": 0})
        c["n"] += 1; c["screen_positive_at_0_5"] += row["screen_positive_at_0_5"]
    summary = {
        "model": MODEL_ID,
        "classifier": "LogisticRegression(C=1,class_weight=balanced,solver=liblinear)",
        "training_n": len(y), "training_target": "human appeal rating >=3 among mountain-visible locations",
        "training_positive_n": int(y.sum()), "candidate_n": len(results),
        "candidate_source": "unlabeled Mapillary panoramas from 7 routes outside the main CLIP training set; includes Yamanami route overlap",
        "screening_threshold": 0.5,
        "route_counts": counts,
        "warning": "Predicted-positive counts are screening yield only. Precision requires human labels on a representative sample. Scores are not trained or calibrated for rating >=4, and mountain visibility is not independently checked here."
    }
    (PILOT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)

if __name__ == "__main__":
    main()
