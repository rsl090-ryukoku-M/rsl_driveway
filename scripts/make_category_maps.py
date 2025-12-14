from __future__ import annotations

import argparse
import json
import os
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd


def norm(x) -> str:
    s = str(x).strip()
    s = re.sub(r"\s+", " ", s)
    return s


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--infile",
        default="立ち寄りスポット記入済みデータ.xlsx のコピー.xlsx",
        help="入力Excelのパス（プロジェクトルートからの相対 or 絶対）",
    )
    parser.add_argument(
        "--outdir",
        default="src/offline/data",
        help="出力先ディレクトリ（デフォルト: src/offline/data）",
    )
    args = parser.parse_args()

    infile = Path(args.infile)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    df = pd.read_excel(infile)

    # 必須列チェック
    for col in ["カテゴリ", "大カテゴリ"]:
        if col not in df.columns:
            raise ValueError(f"必要な列 '{col}' が見つかりません。columns={list(df.columns)}")

    cats = df[["カテゴリ", "大カテゴリ"]].dropna()
    cats["カテゴリ"] = cats["カテゴリ"].map(norm)
    cats["大カテゴリ"] = cats["大カテゴリ"].map(norm)
    cats = cats.dropna()

    # (小,大) の出現回数
    pair_counts = cats.groupby(["カテゴリ", "大カテゴリ"]).size()

    # 小カテゴリごとに「最頻の大カテゴリ」を採用（同率なら文字順）
    category_to_big: dict[str, str] = {}
    conflicts = []
    for small, subseries in pair_counts.groupby(level=0):
        options = [(big, int(cnt)) for (_s, big), cnt in subseries.items()]
        options.sort(key=lambda x: (-x[1], x[0]))
        chosen_big = options[0][0]
        category_to_big[small] = chosen_big

        if len(options) > 1:
            total = sum(c for _, c in options)
            if options[0][1] != total:
                conflicts.append((small, options, total))

    # 大 → 小一覧も作る（任意）
    big_to_smalls: dict[str, list[str]] = defaultdict(list)
    for small, big in category_to_big.items():
        big_to_smalls[big].append(small)
    big_to_smalls = {big: sorted(smalls) for big, smalls in big_to_smalls.items()}

    # 保存
    out1 = outdir / "category_to_big.json"
    out2 = outdir / "big_to_smalls.json"
    out3 = outdir / "category_mapping_report.txt"

    with out1.open("w", encoding="utf-8") as f:
        json.dump(category_to_big, f, ensure_ascii=False, indent=2)

    with out2.open("w", encoding="utf-8") as f:
        json.dump(big_to_smalls, f, ensure_ascii=False, indent=2)

    lines = []
    lines.append("カテゴリ対応表 生成レポート\n")
    lines.append(f"- Excel行数: {len(df)}")
    lines.append(f"- (カテゴリ,大カテゴリ) 有効ペア数: {len(cats)}")
    lines.append(f"- 小カテゴリ数: {len(category_to_big)}")
    lines.append(f"- 大カテゴリ数: {len(big_to_smalls)}")
    lines.append(f"- 競合（複数大カテゴリ）小カテゴリ数: {len(conflicts)}\n")
    lines.append("競合があった小カテゴリ（※最多出現の大カテゴリを採用）:\n")
    for small, options, total in conflicts[:50]:
        opts = ", ".join([f"{b}:{cnt}" for b, cnt in options])
        lines.append(f"- {small} (合計{total}) -> {opts}  => 採用: {options[0][0]}")

    out3.write_text("\n".join(lines), encoding="utf-8")

    print("✅ Generated:")
    print(f" - {out1}")
    print(f" - {out2}")
    print(f" - {out3}")


if __name__ == "__main__":
    main()

