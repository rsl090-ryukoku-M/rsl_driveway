from django.core.management.base import BaseCommand, CommandError
from django.contrib.gis.geos import Point

from api.online.models import Driveway, Spot

import pandas as pd


def parse_point(coord_str: str | None):
    """'lat, lon' 形式の文字列を Point に変換"""
    if not isinstance(coord_str, str):
        return None

    if ',' not in coord_str:
        return None

    try:
        lat_str, lon_str = coord_str.split(',', 1)
        lat = float(lat_str.strip())
        lon = float(lon_str.strip())
    except ValueError:
        return None

    # GeoDjango は (lon, lat) の順
    return Point(lon, lat, srid=4326)


class Command(BaseCommand):
    help = "Excel ファイルからドライブウェイの立ち寄りスポットをインポートする"

    def add_arguments(self, parser):
        parser.add_argument(
            "--path",
            required=True,
            help="インポート元の .xlsx ファイルパス",
        )
        parser.add_argument(
            "--sheet",
            default="Sheet1",
            help="読み込むシート名（デフォルト: Sheet1）",
        )
        parser.add_argument(
            "--dry",
            action="store_true",
            help="DB を更新せず件数だけ確認する",
        )

    def handle(self, *args, **options):
        path = options["path"]
        sheet_name = options["sheet"]
        dry_run = options["dry"]

        self.stdout.write(self.style.HTTP_INFO(f"読み込み中: {path} (sheet={sheet_name})"))

        try:
            df = pd.read_excel(path, sheet_name=sheet_name)
        except Exception as e:
            raise CommandError(f"Excel 読み込みに失敗しました: {e}")

        # 必要な列があるかチェック（日本語列名）
        required_cols = {"ドライブウェイ名", "スポット名"}
        if not required_cols.issubset(df.columns):
            raise CommandError(f"Excel に列 {required_cols} が含まれていません。実際の列: {set(df.columns)}")

        # 「ドライブウェイ名」が上にだけ書いてあって途中が空の行は下に引き継ぐ
        df["ドライブウェイ名"] = df["ドライブウェイ名"].ffill()

        created_driveways = 0
        created_spots = 0

        for idx, row in df.iterrows():
            driveway_name = row.get("ドライブウェイ名")
            spot_name = row.get("スポット名")

            # スポット名が空ならスキップ
            if not isinstance(spot_name, str) or not spot_name.strip():
                continue

            # --- 座標の列を決める ---
            coord = row.get("座標")

            # もし「座標」列が空で、Unnamed: 2 に入っているパターンがあればそちらを使う
            if (pd.isna(coord) or not coord) and not pd.isna(row.get("Unnamed: 2")):
                coord = row.get("Unnamed: 2")

            if pd.isna(coord) or not isinstance(coord, str):
                # 座標が取れない行はスキップ
                self.stdout.write(self.style.WARNING(f"[row {idx}] 座標が無いためスキップ"))
                continue

            point = parse_point(coord)
            if point is None:
                self.stdout.write(
                    self.style.WARNING(f"[row {idx}] 座標のパースに失敗しました: {coord!r}")
                )
                continue

            category = row.get("カテゴリ")
            scenery = row.get("見える景色")
            facility = row.get("施設")
            activity = row.get("できること")
            food = row.get("食べ物")

            # ドライランならここでカウントだけ
            if dry_run:
                created_spots += 1
                continue

            # ドライブウェイを取得 or 新規作成
            driveway, drv_created = Driveway.objects.get_or_create(
                name=str(driveway_name).strip()
            )
            if drv_created:
                created_driveways += 1

            spot = Spot(
                driveway=driveway,
                name=str(spot_name).strip(),
                category="" if pd.isna(category) else str(category),
                scenery="" if pd.isna(scenery) else str(scenery),
                facility="" if pd.isna(facility) else str(facility),
                activity="" if pd.isna(activity) else str(activity),
                food="" if pd.isna(food) else str(food),
                coord_raw=str(coord),
                location=point,
            )
            spot.save()
            created_spots += 1

        if dry_run:
            self.stdout.write(self.style.SUCCESS(f"[DRY RUN] インポートされる想定スポット数: {created_spots} 件"))
        else:
            self.stdout.write(self.style.SUCCESS(f"Driveway 新規作成: {created_driveways} 件"))
            self.stdout.write(self.style.SUCCESS(f"Spot インポート: {created_spots} 件"))

