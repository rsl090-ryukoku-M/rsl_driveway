#!/usr/bin/env python3
"""Build a blinded, route-stratified audit sample for the CLIP screen."""
import csv, json, math, random, re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRED = ROOT / "results/predictions.csv"
TEMPLATE = Path("/home/fuma/research/audit/high_mountain_600/scenic_mountain_roads/labeler_visibility_appeal_v2.html")
OLD_LABELS = [Path("/home/fuma/ダウンロード/new_scenic_routes_visibility_appeal.csv"),
              Path("/home/fuma/ダウンロード/high_score_expansion_visibility_appeal.csv")]
SEED = 20261017
N_POS, N_NEG = 100, 50

def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def allocate(groups, target):
    total = sum(map(len, groups.values()))
    raw = {k: target * len(v) / total for k, v in groups.items()}
    out = {k: min(len(groups[k]), math.floor(x)) for k, x in raw.items()}
    while sum(out.values()) < min(target, total):
        options = [k for k in groups if out[k] < len(groups[k])]
        k = max(options, key=lambda z: raw[z] - out[z])
        out[k] += 1
    return out

def main():
    predictions = read(PRED)
    reviewed = {}
    for p in OLD_LABELS:
        for r in read(p):
            if r.get("mountain_visible") in {"0", "1"} and r.get("mountain_appeal", "") != "":
                reviewed[r["image_id"]] = r
    strata = {"screen_positive": defaultdict(list), "screen_negative": defaultdict(list)}
    for r in predictions:
        if r["image_id"] in reviewed:
            continue
        key = "screen_positive" if int(r["screen_positive_at_0_5"]) else "screen_negative"
        strata[key][r["route"]].append(r)
    rng = random.Random(SEED)
    selected = []
    allocation = {}
    for key, target in (("screen_positive", N_POS), ("screen_negative", N_NEG)):
        counts = allocate(strata[key], target)
        allocation[key] = {}
        for route, rows in strata[key].items():
            rng.shuffle(rows)
            chosen = rows[:counts[route]]
            allocation[key][route] = {"population_n": len(rows), "sample_n": len(chosen),
                                      "expansion_weight": len(rows) / len(chosen) if chosen else 0}
            selected.extend({**r, "audit_stratum": key, "stratum_population_n": len(rows),
                             "sample_n_in_stratum": len(chosen),
                             "expansion_weight": len(rows) / len(chosen) if chosen else 0}
                            for r in chosen)
    rng.shuffle(selected)
    csv_path = ROOT / "validation_sample.csv"
    fields = ["image_id", "route", "sequence_id", "longitude", "latitude", "captured_at", "source_batch", "audit_stratum", "stratum_population_n", "sample_n_in_stratum", "expansion_weight", "probability_appeal_ge3_if_mountain_visible"]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore"); w.writeheader(); w.writerows(selected)

    data = []
    for r in selected:
        item = {k: r.get(k, "") for k in ("image_id", "route", "longitude", "latitude", "captured_at", "sequence_id")}
        item["nearest_route_m"] = ""
        item["camera_type"] = "spherical"
        item["osm_way_name"] = ""
        item["source_image_path"] = ""
        item["views"] = [f"input/views/{r['image_id']}/view_{i}.jpg" for i in range(8)]
        data.append(item)
    template = TEMPLATE.read_text(encoding="utf-8")
    encoded = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    template, n = re.subn(r'const D=\[.*?\],KEY="scenic_mountain_roads_visibility_appeal_v2"',
                          'const D=' + encoded + ',KEY="national_screening_validation_v1"', template, count=1, flags=re.S)
    if n != 1:
        raise RuntimeError("Could not inject blinded sample into labeler")
    template = template.replace("<title>山の見え方・景観価値評価</title>", "<title>全国道路スクリーニングの確認</title>")
    template = template.replace("<h1>山の可視性と景観価値を評価</h1>", "<h1>全国道路スクリーニング候補の確認</h1>")
    template = template.replace("scenic_mountain_roads_visibility_appeal.csv", "national_screening_validation_labels.csv")
    template = template.replace("道路からの景観評価に使えない画像だけ「対象外」にしてください。", "モデルの予測は表示していません。8方向を確認し、同じ基準で評価してください。道路からの景観評価に使えない画像だけ「対象外」にしてください。")
    (ROOT / "validation_labeler.html").write_text(template, encoding="utf-8")
    summary = {"seed": SEED, "previously_reviewed_excluded": len(reviewed), "audit_n": len(selected), "screen_positive_n": sum(r["audit_stratum"] == "screen_positive" for r in selected), "screen_negative_n": sum(r["audit_stratum"] == "screen_negative" for r in selected), "allocation": allocation, "labeler": "validation_labeler.html", "note": "Random stratified audit excluding previously rated images; model scores and sampling strata are hidden in labeler. Join exported labels to validation_sample.csv by image_id to estimate PPV/recall with stratum weights."}
    (ROOT / "validation_sample_design.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
