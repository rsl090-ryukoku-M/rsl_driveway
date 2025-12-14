# api/online/views.py

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, viewsets
from rest_framework.decorators import action
from django.core.serializers import serialize

import json
import uuid

from .models import User, Driveway, Spot
from .mappers import UserMapper
from .utils import hash
from .serializers import DrivewaySerializer  # 必要なら他の serializer もここに
from django.core.exceptions import ValidationError  # 👈 追加
from .models import DrivewayLink  # 👈 追加
from django.db.models import Q

# =========================
# UsersView（ユーザAPI）
# =========================
class UsersView(APIView):
    """ユーザビュークラス"""

    def get(self, request, format=None):
        """ユーザを取得する。"""
        email = request.GET.get("email")
        if not email:
            return Response(None, status.HTTP_401_UNAUTHORIZED)
        email_hash = hash(email)

        users = User.objects.filter(email_hash=email_hash)

        users_dict = [UserMapper(user).as_dict() for user in users]
        data = {"users": users_dict}
        return Response(data, status.HTTP_200_OK)

    def post(self, request, format=None):
        """ユーザを登録する。"""
        email = request.data["email"]

        id = str(uuid.uuid4())
        user = User(id=id)
        user.set_email(email)
        user.save()

        user_dict = UserMapper(user).as_dict()
        data = {"user": user_dict}
        return Response(data, status.HTTP_201_CREATED)


# =========================
# DrivewayViewSet（一覧API）
# =========================
class DrivewayViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ドライブウェイ一覧 + カテゴリでの絞り込みなどに使う ViewSet
    /api/online/driveways/
    """

    queryset = Driveway.objects.all()
    serializer_class = DrivewaySerializer

    @action(detail=False, methods=["get"], url_path="by-category")
    def by_category(self, request):
        """
        ?category=温泉 のように指定されたカテゴリを含むドライブウェイだけ返す
        /api/online/driveways/by-category/?category=温泉
        """
        category = request.query_params.get("category")
        if not category:
            return Response({"detail": "category クエリパラメータが必要です"}, status=400)

        qs = (
            self.get_queryset()
            .filter(spots__category=category)  # Spot.category に一致
            .distinct()
        )
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


# =========================
# SpotCategoryViewSet（カテゴリ一覧）
# =========================
class SpotCategoryViewSet(viewsets.ViewSet):
    """
    Spot.category からカテゴリ一覧を返すAPI
    /api/online/categories/
    """

    def _get_categories(self) -> list[str]:
        qs = (
            Spot.objects.exclude(category="")  # 空文字は除外
            .values_list("category", flat=True)
            .distinct()
            .order_by("category")
        )
        return list(qs)

    def list(self, request):
        names = self._get_categories()
        data = [
            {"id": idx + 1, "name": name}
            for idx, name in enumerate(names)
        ]
        return Response(data, status=status.HTTP_200_OK)

class DrivewayGeoJSONView(APIView):
    """
    GET /api/online/driveways_geojson/?driveway_ids=...  (従来: 名前リスト)
    GET /api/online/driveways_geojson/?category_ids=113  (追加: フィルタ)
    """

    def _parse_csv(self, s: str) -> list[str]:
        return [x.strip() for x in (s or "").split(",") if x.strip()]

    def _category_ids_to_names(self, cat_ids: list[int]) -> list[str]:
        all_categories = list(
            Spot.objects.exclude(category="")
            .values_list("category", flat=True)
            .distinct()
            .order_by("category")
        )
        selected_names: list[str] = []
        for cid in cat_ids:
            idx = cid - 1
            if 0 <= idx < len(all_categories):
                selected_names.append(all_categories[idx])
        return selected_names

    def get(self, request):
        ids_param = request.query_params.get("driveway_ids", "")
        cat_param = request.query_params.get("category_ids", "")

        # まず driveway_ids を優先
        names = self._parse_csv(ids_param)

        # driveway_ids が無いなら category_ids で names を作る（フィルタ）
        if not names and cat_param:
            try:
                cat_ids = [int(x) for x in self._parse_csv(cat_param)]
            except ValueError:
                return Response(
                    {"detail": "category_ids はカンマ区切りの整数で指定してください"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            selected_names = self._category_ids_to_names(cat_ids)
            if not selected_names:
                return Response({"type": "FeatureCollection", "features": []}, status=200)

            names = list(
                Spot.objects.filter(category__in=selected_names)
                .values_list("driveway__name", flat=True)
                .distinct()
                .order_by("driveway__name")
            )

        if not names:
            return Response({"type": "FeatureCollection", "features": []}, status=200)

        # ★重要：2000で切ると「一部の道が出ない」ので上限を上げる/外す
        max_features = int(request.query_params.get("max_features", "200000"))

        qs = (
            DrivewayLink.objects.filter(driveway_name__in=names)
            .order_by("driveway_name", "link_id")
        )[:max_features]

        geojson_str = serialize(
            "geojson",
            qs,
            geometry_field="line",
            fields=("driveway_id", "driveway_name", "link_id"),
        )
        data = json.loads(geojson_str)
        return Response(data, status=200)


    def get(self, request):
        ids_param = request.query_params.get("driveway_ids", "")
        cat_param = request.query_params.get("category_ids", "")

        # まず driveway_ids（名前指定）を優先
        names = self._parse_csv(ids_param)

        # ★driveway_ids が無い場合は category_ids で names を作る（フィルタ）
        if not names and cat_param:
            try:
                cat_ids = [int(x) for x in self._parse_csv(cat_param)]
            except ValueError:
                return Response(
                    {"detail": "category_ids はカンマ区切りの整数で指定してください"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            selected_names = self._category_ids_to_names(cat_ids)
            if not selected_names:
                return Response({"type": "FeatureCollection", "features": []}, status=200)

            # カテゴリに該当するドライブウェイ名を全件集める（OR条件）
            names = list(
                Spot.objects.filter(category__in=selected_names)
                .values_list("driveway__name", flat=True)
                .distinct()
                .order_by("driveway__name")
            )

        if not names:
            return Response({"type": "FeatureCollection", "features": []}, status=200)

        # ★ここ重要：[:2000] があると「後ろのドライブウェイが消える」のでやめる/増やす
        # まずは安全に上限を引数化（デフォルト 200000 くらいに）
        max_features = int(request.query_params.get("max_features", "200000"))

        qs = (
            DrivewayLink.objects.filter(driveway_name__in=names)
            .order_by("driveway_name", "link_id")
        )[:max_features]

        geojson_str = serialize(
            "geojson",
            qs,
            geometry_field="line",
            fields=("driveway_id", "driveway_name", "link_id"),
        )
        data = json.loads(geojson_str)
        return Response(data, status=200)

class RecommendDrivewaysView(APIView):
    """
    選択されたカテゴリを1つ以上含むドライブウェイ名を返す簡易レコメンドAPI。
    GET /api/online/recommend/driveways/?category_ids=1,3,5
    """

    def get(self, request):
        ids_param = request.query_params.get("category_ids", "")
        if not ids_param:
            return Response([], status=status.HTTP_200_OK)

        try:
            cat_ids = [int(x) for x in ids_param.split(",") if x]
        except ValueError:
            return Response(
                {"detail": "category_ids はカンマ区切りの整数で指定してください"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Spot.category のユニーク一覧を SpotCategoryViewSet と同じ順序で取得
        q = (
            Spot.objects.exclude(category="")
            .values_list("category", flat=True)
            .distinct()
            .order_by("category")
        )
        all_categories = list(q)  # ["夜景", "温泉", ...]

        # 選択されたカテゴリ名に変換
        selected_names: list[str] = []
        for cid in cat_ids:
            idx = cid - 1
            if 0 <= idx < len(all_categories):
                selected_names.append(all_categories[idx])

        if not selected_names:
            return Response([], status=status.HTTP_200_OK)

        # そのカテゴリを1つ以上持つ Spot から、Driveway 名を集める
        spot_qs = Spot.objects.filter(category__in=selected_names)
        driveway_names = (
            spot_qs.values_list("driveway__name", flat=True)
            .distinct()
            .order_by("driveway__name")
        )

        # フロントには「id=ドライブウェイ名」として返す
        data = [
            {
                "id": name,      # 👈 これが MainMap の recommendedIds に入る
                "name": name,
                "score": 1.0,
            }
            for name in driveway_names
        ]
        return Response(data, status=status.HTTP_200_OK)

class DrivewaySpotsView(APIView):
    def get(self, request):
        driveway_id = request.query_params.get("driveway_id")
        driveway_name = request.query_params.get("driveway_name")

        spots = Spot.objects.none()

        # まず id
        if driveway_id:
            try:
                spots = Spot.objects.filter(driveway__id=driveway_id)
            except ValidationError:
                spots = Spot.objects.none()

        # idで取れなかったら name
        if not spots.exists() and driveway_name:
            spots = Spot.objects.filter(driveway__name=driveway_name)

        spots = spots.exclude(location__isnull=True).order_by("name")

        data = []
        for s in spots:
            data.append({
                "id": str(s.id),
                "name": s.name,
                "lat": float(s.location.y),
                "lon": float(s.location.x),
                "category": s.category,
            })
        return Response(data, status=200)
    def get(self, request):
        driveway_id = request.query_params.get("driveway_id")
        driveway_name = request.query_params.get("driveway_name")

        qs = Spot.objects.all()

        if driveway_id:
            qs = qs.filter(driveway__id=driveway_id)
        elif driveway_name:
            qs = qs.filter(driveway__name=driveway_name.strip())
        else:
            return Response({"detail": "driveway_id or driveway_name is required"}, status=400)

        # ★ location がNULLの行があると y/x で500になるので除外
        qs = qs.exclude(location__isnull=True).order_by("name")

        data = []
        for s in qs:
            try:
                data.append({
                    "id": str(s.id),
                    "name": s.name,
                    "lat": float(s.location.y),
                    "lon": float(s.location.x),
                    "category": s.category,
                })
            except Exception:
                # 最悪1件壊れてても全体を落とさない
                continue

        return Response(data, status=200)
    """
    ?driveway_id=123 もしくは ?driveway_name=〇〇 でスポット一覧を返す
    """

    def get(self, request):
        driveway_id = request.query_params.get("driveway_id")
        driveway_name = request.query_params.get("driveway_name")

        if driveway_id:
            spots = Spot.objects.filter(driveway__id=driveway_id).order_by("name")
        elif driveway_name:
            spots = Spot.objects.filter(driveway__name=driveway_name).order_by("name")
        else:
            return Response({"detail": "driveway_id or driveway_name is required"}, status=400)

        data = [
            {
                "id": str(s.id),
                "name": s.name,
                "lat": s.location.y,
                "lon": s.location.x,
                "category": s.category,
            }
            for s in spots
        ]
        return Response(data, status=200)


class SpotPhotoProxyView(APIView):
    """
    スポット名＋緯度経度から Google Places の写真を1枚取得して返すプロキシAPI。

    GET /api/online/spot_photo/?name=〇〇&lat=35.x&lon=135.x&index=0
    """

    def get(self, request, format=None):
        if not GOOGLE_MAPS_API_KEY:
            return Response(
                {"detail": "GOOGLE_MAPS_API_KEY is not configured"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        name = request.query_params.get("name")
        lat = request.query_params.get("lat")
        lon = request.query_params.get("lon")
        index_param = request.query_params.get("index", "0")

        if not name or not lat or not lon:
            return Response(
                {"detail": "name, lat, lon are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            lat_f = float(lat)
            lon_f = float(lon)
        except ValueError:
            return Response(
                {"detail": "lat, lon must be numbers"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            photo_index = int(index_param)
        except ValueError:
            return Response(
                {"detail": "index must be an integer"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if photo_index < 0:
            return Response(
                {"detail": "index must be >= 0"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 1. Find Place で place_id を取る
        find_params = {
            "input": name,
            "inputtype": "textquery",
            "fields": "place_id",
            "locationbias": f"circle:500@{lat_f},{lon_f}",
            "key": GOOGLE_MAPS_API_KEY,
        }
        try:
            fp_res = requests.get(FIND_PLACE_URL, params=find_params, timeout=5)
            fp_res.raise_for_status()
        except requests.RequestException:
            return Response(
                {"detail": "failed to call Find Place API"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        fp_json = fp_res.json()
        candidates = fp_json.get("candidates", [])
        if not candidates:
            return Response(status=status.HTTP_404_NOT_FOUND)

        place_id = candidates[0].get("place_id")
        if not place_id:
            return Response(status=status.HTTP_404_NOT_FOUND)

        # 2. Place Details で photos を取得
        details_params = {
            "place_id": place_id,
            "fields": "photos",
            "key": GOOGLE_MAPS_API_KEY,
        }
        try:
            pd_res = requests.get(PLACE_DETAILS_URL, params=details_params, timeout=5)
            pd_res.raise_for_status()
        except requests.RequestException:
            return Response(
                {"detail": "failed to call Place Details API"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        result = pd_res.json().get("result", {})
        photos = result.get("photos", [])
        if not photos:
            return Response(status=status.HTTP_404_NOT_FOUND)

        # ★ ここで index 番目の写真を選ぶ
        if photo_index >= len(photos):
            # その index の写真は存在しない → 404 にしておく
            return Response(status=status.HTTP_404_NOT_FOUND)

        top_photo = photos[photo_index]
        photo_ref = top_photo.get("photo_reference")
        if not photo_ref:
            return Response(status=status.HTTP_404_NOT_FOUND)

        # 3. Photo API で実際の画像を取得して、そのまま返す
        photo_params = {
            "maxwidth": 400,
            "photo_reference": photo_ref,
            "key": GOOGLE_MAPS_API_KEY,
        }

        try:
            photo_res = requests.get(
                PLACE_PHOTO_URL, params=photo_params, timeout=10
            )
        except requests.RequestException:
            return Response(
                {"detail": "failed to call Place Photo API"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if photo_res.status_code != 200:
            return Response(status=status.HTTP_404_NOT_FOUND)

        content_type = photo_res.headers.get("Content-Type", "image/jpeg")
        return HttpResponse(photo_res.content, content_type=content_type)
