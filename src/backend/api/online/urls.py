# api/online/urls.py

from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    UsersView,
    DrivewayViewSet,
    SpotCategoryViewSet,
    DrivewayGeoJSONView,
    RecommendDrivewaysView,
    DrivewaySpotsView, 
    SpotPhotoProxyView,  
)

router = DefaultRouter()
router.register(r"driveways", DrivewayViewSet, basename="driveway")
router.register(r"categories", SpotCategoryViewSet, basename="category")

urlpatterns = [
    path("users/", UsersView.as_view(), name="users"),
    path(
        "driveways_geojson/",
        DrivewayGeoJSONView.as_view(),
        name="driveways_geojson",
    ),
    path(
        "recommend/driveways/",
        RecommendDrivewaysView.as_view(),
        name="recommend_driveways",
    ),
    path("driveway_spots/", DrivewaySpotsView.as_view(), name="spots"),
    path("spot_photo/", SpotPhotoProxyView.as_view(), name="spot_photo"),
    path("", include(router.urls)),
]

