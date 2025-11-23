# backend/api/online/models.py
from django.db import models
from django.contrib.gis.db import models as gis_models
from .utils import encrypt, hash, decrypt
import uuid


class User(models.Model):
    """ユーザモデル"""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email_encrypted = models.TextField(blank=False, null=False, unique=True)
    email_hash = models.CharField(max_length=64, blank=False, null=False, unique=True)

    class Meta:
        managed = True
        db_table = 'users'

    def set_email(self, email):
        self.email_encrypted = encrypt(email)
        self.email_hash = hash(email)

    def get_email(self):
        return decrypt(self.email_encrypted)

    def __str__(self):
        return f'{self.id}:{self.email_encrypted}:{self.email_hash}'


class SpotCategory(models.Model):
    """スポットのカテゴリ（マスタ）"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField('カテゴリ名', max_length=255, unique=True)

    class Meta:
        db_table = 'spot_categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Driveway(models.Model):
    """ドライブウェイ（路線）"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField('ドライブウェイ名', max_length=255, unique=True)

    class Meta:
        db_table = 'driveways'
        ordering = ['name']

    def __str__(self) -> str:
        return self.name


class Spot(models.Model):
    """ドライブウェイ上の立ち寄りスポット"""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    driveway = models.ForeignKey(
        Driveway,
        related_name='spots',
        on_delete=models.CASCADE,
        verbose_name='ドライブウェイ',
    )

    name = models.CharField('スポット名', max_length=255)

    category = models.CharField('カテゴリ', max_length=255, blank=True)
    scenery = models.CharField('見える景色', max_length=255, blank=True)
    facility = models.CharField('施設', max_length=255, blank=True)
    activity = models.CharField('できること', max_length=255, blank=True)
    food = models.CharField('食べ物', max_length=255, blank=True)

    # Excelの「座標」や「Unnamed: 2」の文字列そのもの
    coord_raw = models.CharField('元の座標文字列', max_length=255, blank=True)

    # 実際の位置（PostGIS）
    location = gis_models.PointField('位置', srid=4326, null=True, blank=True)

    class Meta:
        db_table = 'spots'
        indexes = [
            models.Index(fields=['category']),
        ]

    def __str__(self) -> str:
        return f'{self.driveway.name} / {self.name}'

class DrivewayLink(gis_models.Model):
    """
    PostGISの qg_driveways_links テーブルに対応するモデル
    ドライブウェイの線分（LineString）を保持
    """

    driveway_id = gis_models.IntegerField()
    driveway_name = gis_models.TextField(null=True, blank=True)
    # 複合PK (driveway_id, link_id) だけど、Django的には link_id を主キー扱いにしておく
    link_id = gis_models.IntegerField(primary_key=True)

    # geography(LineString,4326) に対応
    line = gis_models.LineStringField(
        geography=True,
        srid=4326,
        db_column="line",
    )

    class Meta:
        db_table = "qg_driveways_links"
        managed = False  # 既存テーブルを壊さないためにマイグレーション対象外

