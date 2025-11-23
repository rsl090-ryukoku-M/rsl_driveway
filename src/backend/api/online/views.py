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
    選択されたドライブウェイ名に対応する線分(DrivewayLink)を GeoJSON で返すAPI。
    GET /api/online/driveways_geojson/?driveway_ids=あじさいレインボーライン,○○
    という呼び出しを想定（driveway_ids は実質「名前」のリスト）。
    """

    def get(self, request):
        ids_param = request.query_params.get("driveway_ids", "")

        # 何も指定されていない場合は空コレクション
        if not ids_param:
            return Response(
                {"type": "FeatureCollection", "features": []},
                status=status.HTTP_200_OK,
            )

        # driveway_ids は「ドライブウェイ名」のカンマ区切りとして扱う
        names = [s.strip() for s in ids_param.split(",") if s.strip()]

        if not names:
            return Response(
                {"type": "FeatureCollection", "features": []},
                status=status.HTTP_200_OK,
            )

        # qg_driveways_links から該当する線分を取得
        qs = (
            DrivewayLink.objects.filter(driveway_name__in=names)
            .order_by("driveway_id", "link_id")[:2000]
        )

        # geometry_field="line" がポイント
        geojson_str = serialize(
            "geojson",
            qs,
            geometry_field="line",  # 👈 ここは DrivewayLink.line に合わせる
            fields=("driveway_id", "driveway_name", "link_id"),
        )
        data = json.loads(geojson_str)
        return Response(data, status=status.HTTP_200_OK)

# =========================
# RecommendDrivewaysView（カテゴリ → ドライブウェイ推薦）
# =========================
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
