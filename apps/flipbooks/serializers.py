from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from apps.auth.helpers import normalize_indian_phone
from apps.flipbooks.helpers import (
    deduct_user_credit,
    first_non_empty,
    flipbook_plan_type,
    resolve_active_until,
    unique_flip_id,
    validate_user_credits,
)
from apps.flipbooks.s3 import canonical_image_url, presign_image_url, presign_image_urls
from rd_flip_be.models import Flipbook, FlipbookPage, Song

User = get_user_model()


class FlipbookImageSerializer(serializers.Serializer):
    page_number = serializers.IntegerField(min_value=1)
    image_url = serializers.URLField(max_length=2048)
    cover_type = serializers.ChoiceField(choices=FlipbookPage.COVER_TYPE_CHOICES)

    def validate_image_url(self, value):
        return canonical_image_url(value)


class FlipbookPageResponseSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = FlipbookPage
        fields = (
            "id",
            "page_number",
            "image_url",
            "cover_type",
            "created_at",
        )

    def get_image_url(self, obj):
        return presign_image_url(obj.image_url)


class FlipbookResponseSerializer(serializers.ModelSerializer):
    pages = FlipbookPageResponseSerializer(many=True, read_only=True)

    class Meta:
        model = Flipbook
        fields = (
            "id",
            "flip_id",
            "title",
            "description",
            "date",
            "studio_name",
            "whatsapp_number",
            "instagram_url",
            "facebook_url",
            "total_pages",
            "song_id",
            "pages",
            "created_at",
            "updated_at",
        )


class FlipbookListSerializer(serializers.ModelSerializer):
    thumbnail = serializers.SerializerMethodField()

    class Meta:
        model = Flipbook
        fields = (
            "id",
            "flip_id",
            "title",
            "description",
            "date",
            "studio_name",
            "whatsapp_number",
            "instagram_url",
            "facebook_url",
            "total_pages",
            "thumbnail",
            "view_count",
            "like_count",
            "active_until",
            "created_at",
            "updated_at",
        )

    def get_thumbnail(self, obj):
        return presign_image_url(getattr(obj, "thumbnail", None) or "") or ""


class PublicFlipbookSerializer(serializers.ModelSerializer):
    pages = serializers.SerializerMethodField()
    audio_url = serializers.SerializerMethodField()

    class Meta:
        model = Flipbook
        fields = (
            "flip_id",
            "title",
            "description",
            "date",
            "studio_name",
            "whatsapp_number",
            "instagram_url",
            "facebook_url",
            "total_pages",
            "active_until",
            "audio_url",
            "song_start",
            "song_end",
            "pages",
        )

    def get_audio_url(self, obj):
        song = getattr(obj, "song", None)
        if song and song.is_active:
            return presign_image_url(song.audio_url) or ""
        return ""

    def to_representation(self, instance):
        data = super().to_representation(instance)
        song = getattr(instance, "song", None)
        if not song or not song.is_active:
            data["song_start"] = None
            data["song_end"] = None
        return data

    def get_pages(self, obj):
        if self.context.get("omit_pages"):
            return []
        pages = list(obj.pages.all())
        urls = presign_image_urls([page.image_url for page in pages])
        return [
            {
                "page_number": page.page_number,
                "image_url": urls[index],
                "cover_type": page.cover_type,
            }
            for index, page in enumerate(pages)
        ]


class CreateFlipbookSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    date = serializers.DateField()
    images = FlipbookImageSerializer(many=True)
    studio_name = serializers.CharField(
        required=False, allow_blank=True, max_length=255
    )
    whatsapp_number = serializers.CharField(
        required=False, allow_blank=True, max_length=20
    )
    instagram_url = serializers.URLField(required=False, allow_blank=True)
    facebook_url = serializers.URLField(required=False, allow_blank=True)
    song_id = serializers.IntegerField(
        required=False, allow_null=True, default=None
    )
    song_start = serializers.FloatField(required=False, allow_null=True, default=None)
    song_end = serializers.FloatField(required=False, allow_null=True, default=None)

    def validate_images(self, images):
        if not images:
            raise serializers.ValidationError("Provide at least one image.")
        page_numbers = [item["page_number"] for item in images]
        if len(page_numbers) != len(set(page_numbers)):
            raise serializers.ValidationError("Duplicate page_number in images.")
        return images

    def validate_whatsapp_number(self, value):
        number = (value or "").strip()
        if not number:
            return ""
        return normalize_indian_phone(number)

    def validate_song_id(self, value):
        if value in (None, ""):
            return None
        song = Song.objects.filter(pk=value, is_active=True).first()
        if song is None:
            raise serializers.ValidationError("Song not found.")
        return song.pk

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if not attrs.get("song_id"):
            attrs["song_start"] = None
            attrs["song_end"] = None
            return attrs

        start = attrs.get("song_start")
        end = attrs.get("song_end")
        if start is None and end is None:
            return attrs
        if start is None or end is None:
            raise serializers.ValidationError(
                "Choose both the start and the end of the song clip."
            )
        start = round(float(start), 2)
        end = round(float(end), 2)
        if start < 0 or end < 0:
            raise serializers.ValidationError("Song clip times cannot be negative.")
        if end - start < 1:
            raise serializers.ValidationError("Keep at least 1 second of the song.")
        attrs["song_start"] = start
        attrs["song_end"] = end
        return attrs

    def _branding_from_user(self, user) -> dict:
        return {
            "studio_name": (user.studio_name or "").strip(),
            "whatsapp_number": (user.whatsapp_number or "").strip(),
            "instagram_url": (user.instagram_url or "").strip(),
            "facebook_url": (user.facebook_url or "").strip(),
        }

    def _resolve_branding(self, user, payload: dict) -> dict:
        profile = self._branding_from_user(user)

        if flipbook_plan_type(user) == "lab":
            branding = {
                "studio_name": first_non_empty(
                    payload.get("studio_name"), profile["studio_name"]
                ),
                "whatsapp_number": first_non_empty(
                    payload.get("whatsapp_number"), profile["whatsapp_number"]
                ),
                "instagram_url": first_non_empty(
                    payload.get("instagram_url"), profile["instagram_url"]
                ),
                "facebook_url": first_non_empty(
                    payload.get("facebook_url"), profile["facebook_url"]
                ),
            }
        else:
            branding = profile

        return branding

    def create(self, validated_data):
        request = self.context["request"]
        images = sorted(validated_data["images"], key=lambda item: item["page_number"])

        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=request.user.pk)
            validate_user_credits(user)
            branding = self._resolve_branding(user, validated_data)

            flipbook = Flipbook.objects.create(
                user=user,
                title=validated_data["title"].strip(),
                description=(validated_data.get("description") or "").strip(),
                date=validated_data["date"],
                studio_name=branding["studio_name"],
                whatsapp_number=branding["whatsapp_number"],
                instagram_url=branding["instagram_url"],
                facebook_url=branding["facebook_url"],
                total_pages=len(images),
                flip_id=unique_flip_id(),
                song_id=validated_data.get("song_id") or None,
                song_start=validated_data.get("song_start"),
                song_end=validated_data.get("song_end"),
                active_until=resolve_active_until(user),
                created_by=user.user_id,
                updated_by=user.user_id,
            )
            FlipbookPage.objects.bulk_create(
                [
                    FlipbookPage(
                        flipbook=flipbook,
                        page_number=item["page_number"],
                        image_url=item["image_url"],
                        cover_type=item["cover_type"],
                        created_by=user.user_id,
                        updated_by=user.user_id,
                    )
                    for item in images
                ]
            )
            deduct_user_credit(user, flipbook=flipbook)

        return flipbook
