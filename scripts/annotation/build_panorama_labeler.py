#!/usr/bin/env python3
"""Build an offline HTML labeler for location-level 8-view panorama data.

The input CSV must contain image_id and view_0 ... view_7. View paths are
resolved relative to the CSV file. No images or labels are copied into this
repository; the generated HTML stores work in the browser until CSV export.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
from pathlib import Path


VIEW_COLUMNS = [f"view_{index}" for index in range(8)]
OPTIONAL_COLUMNS = ["route", "sequence_id", "latitude", "longitude", "captured_at"]


def read_manifest(path: Path, output_path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None:
            raise ValueError("Manifest CSV has no header")
        required = {"image_id", *VIEW_COLUMNS}
        missing = required.difference(reader.fieldnames)
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")
        rows = list(reader)

    if not rows:
        raise ValueError("Manifest CSV contains no locations")

    output_root = output_path.parent.resolve()
    items = []
    for row_number, row in enumerate(rows, start=2):
        item = {column: (row.get(column) or "") for column in ["image_id", *OPTIONAL_COLUMNS]}
        for column in VIEW_COLUMNS:
            value = (row.get(column) or "").strip()
            if not value:
                raise ValueError(f"Empty {column} at CSV row {row_number}")
            image_path = (path.parent / value).resolve()
            if not image_path.is_file():
                raise FileNotFoundError(f"Image for CSV row {row_number}: {image_path}")
            item[column] = Path(__import__("os").path.relpath(image_path, output_root)).as_posix()
        items.append(item)

    fields = list(reader.fieldnames) + [
        column for column in ["visibility_label", "appeal_score", "annotation_note"]
        if column not in reader.fieldnames
    ]
    return items, fields


def build_page(items: list[dict[str, str]], title: str, task: str, store_key: str) -> str:
    payload = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    return r'''<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f5f7;color:#202124;font-family:system-ui,"Noto Sans JP",sans-serif}
header{position:sticky;top:0;background:#fff;padding:12px 18px;border-bottom:1px solid #ccd1d8;z-index:2}
h1{font-size:20px;margin:0 0 5px}p{font-size:14px;margin:5px 0 10px}.bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
button,select,textarea{font:inherit}button,select{padding:8px 12px;border:1px solid #adb3bb;border-radius:7px;background:#fff;cursor:pointer}
button:disabled{opacity:.45;cursor:default}.primary{background:#175ea8;color:#fff;border-color:#175ea8}.stats{font-weight:650}
main{max-width:1600px;margin:auto;padding:16px}.meta,.decision{background:#fff;border:1px solid #d8dbe0;border-radius:8px;padding:12px;margin-bottom:12px}
.views{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}.view{background:#fff;border:1px solid #d8dbe0;border-radius:8px;overflow:hidden;min-width:0}
.view img{display:block;width:100%;aspect-ratio:1;object-fit:contain;background:#e8eaed}.cap{text-align:center;padding:5px;font-size:13px}
.decision{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.selected{outline:3px solid #175ea8;background:#e6f0fb}.group{display:flex;gap:5px;align-items:center;flex-wrap:wrap}
textarea{width:min(420px,100%);min-height:42px;border:1px solid #adb3bb;border-radius:6px;padding:8px}.spacer{flex:1}
@media(max-width:900px){.views{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:520px){.views{gap:5px}main{padding:8px}}
</style></head><body>
<header><h1>__TITLE__</h1>
<p>同じ地点の8方向画像を確認してラベルを付けてください。入力はこのブラウザに自動保存されます。作業後に「CSVを書き出す」を押して保存してください。元のマニフェストや画像は変更しません。</p>
<div class="bar"><button id="prev">← 前の地点</button><button id="next" class="primary">次の地点 →</button><button id="pending">未判定へ</button><button id="export">CSVを書き出す</button><span id="position" class="stats"></span><span id="progress" class="stats"></span></div></header>
<main><section id="meta" class="meta"></section><section id="views" class="views"></section><section class="decision" id="decision"></section></main>
<script>
const DATA=__DATA__, KEY="__STORE_KEY__", TASK="__TASK__";let labels={};let index=0;
try{labels=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){labels={}}
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;", "'":"&#39;"}[c]));
function save(){localStorage.setItem(KEY,JSON.stringify(labels))}
function render(){const x=DATA[index],a=labels[x.image_id]||{};document.getElementById("position").textContent=`地点 ${index+1} / ${DATA.length}`;
document.getElementById("progress").textContent=`入力済み ${Object.keys(labels).filter(id=>DATA.some(row=>row.image_id===id && Object.values(labels[id]||{}).some(Boolean))).length} / ${DATA.length}`;
document.getElementById("meta").innerHTML=`<b>画像ID:</b> ${esc(x.image_id)}　<b>路線:</b> ${esc(x.route||"未記載")}　<b>系列:</b> ${esc(x.sequence_id||"未記載")}<br><b>座標:</b> ${esc(x.latitude||"")}, ${esc(x.longitude||"")}　<b>撮影日時:</b> ${esc(x.captured_at||"")}`;
document.getElementById("views").innerHTML=Array.from({length:8},(_,i)=>`<article class="view"><img src="${esc(x[`view_${i}`])}" alt="${i*45}度方向"><div class="cap">方向 ${i*45}°</div></article>`).join("");
let controls="";
if(TASK!=="appeal") controls+=`<div class="group"><b>山・海などの可視性:</b>${[["1","見える"],["0","見えない"],["uncertain","保留"]].map(([v,t])=>`<button data-field="visibility_label" data-value="${v}" class="${String(a.visibility_label)===v?"selected":""}">${t}</button>`).join("")}</div>`;
if(TASK!=="visibility") controls+=`<div class="group"><b>魅力度:</b>${[0,1,2,3,4,5].map(v=>`<button data-field="appeal_score" data-value="${v}" class="${String(a.appeal_score)===String(v)?"selected":""}">${v}</button>`).join("")}</div>`;
controls+=`<span class="spacer"></span><textarea id="note" placeholder="判定理由・気づいた点（任意）">${esc(a.annotation_note||"")}</textarea>`;
document.getElementById("decision").innerHTML=controls;
document.querySelectorAll("button[data-field]").forEach(b=>b.onclick=()=>{const field=b.dataset.field;labels[x.image_id] ||= {};labels[x.image_id][field]=b.dataset.value;save();render()});
document.getElementById("note").oninput=e=>{labels[x.image_id] ||= {};labels[x.image_id].annotation_note=e.target.value;save()};
document.getElementById("prev").disabled=index===0;document.getElementById("next").disabled=index===DATA.length-1}
document.getElementById("prev").onclick=()=>{if(index>0){index--;render();scrollTo(0,0)}};
document.getElementById("next").onclick=()=>{if(index<DATA.length-1){index++;render();scrollTo(0,0)}};
document.getElementById("pending").onclick=()=>{const i=DATA.findIndex((x,j)=>j>index&&!labels[x.image_id]);const j=i>=0?i:DATA.findIndex(x=>!labels[x.image_id]);if(j>=0){index=j;render();scrollTo(0,0)}};
const cell=v=>'"'+String(v??"").replace(/"/g,'""')+'"';document.getElementById("export").onclick=()=>{const columns=[...new Set([...Object.keys(DATA[0]),"visibility_label","appeal_score","annotation_note"])];const lines=[columns.map(cell).join(",")];for(const x of DATA){const row={...x,...(labels[x.image_id]||{})};lines.push(columns.map(c=>cell(row[c])).join(","))}const blob=new Blob(["\ufeff"+lines.join("\r\n")],{type:"text/csv;charset=utf-8"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="panorama_annotations.csv";a.click();URL.revokeObjectURL(a.href)};
render();
</script></main></body></html>'''.replace("__TITLE__", html.escape(title)).replace("__DATA__", payload).replace("__TASK__", task).replace("__STORE_KEY__", store_key)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="CSV with image_id and view_0 ... view_7")
    parser.add_argument("output", type=Path, help="Output HTML path")
    parser.add_argument("--task", choices=["visibility", "appeal", "both"], default="both")
    parser.add_argument("--title", default="道路景観画像のラベル付け")
    args = parser.parse_args()

    manifest = args.manifest.resolve()
    output = args.output.resolve()
    items, _ = read_manifest(manifest, output)
    output.parent.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(manifest.read_bytes()).hexdigest()[:16]
    output.write_text(build_page(items, args.title, args.task, f"panorama-labeler-{key}"), encoding="utf-8")
    print(f"locations={len(items)}; html={output}")


if __name__ == "__main__":
    main()
