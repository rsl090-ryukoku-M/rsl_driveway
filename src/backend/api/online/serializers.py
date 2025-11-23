from rest_framework import serializers
from .models import Driveway  # 👈 Category / Spot は import しない


class DrivewaySerializer(serializers.ModelSerializer):
    class Meta:
        model = Driveway
        fields = ("id", "name")

