import logging

from django.db.models import OuterRef, Prefetch, Subquery
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.flipbooks.engagement import (
    active_flipbook,
    attach_visitor_cookie,
    flipbook_is_expired,
    record_view,
    toggle_like,
    visitor_id_from_request,
)
from apps.flipbooks.s3 import delete_flipbook_images
from apps.flipbooks.serializers import (
    CreateFlipbookSerializer,
    FlipbookListSerializer,
    FlipbookResponseSerializer,
    PublicFlipbookSerializer,
)
from rd_flip_be.models import Flipbook, FlipbookPage
from rd_flip_be.responses import api_fail, api_success

logger = logging.getLogger(__name__)


class FlipbookListView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        thumbnail = (
            FlipbookPage.objects.filter(flipbook_id=OuterRef("pk")).order_by("page_number").values("image_url")[:1]
        )
        flipbooks = (
            Flipbook.objects.filter(user=request.user, is_active=True)
            .annotate(thumbnail=Subquery(thumbnail))
            .order_by("-id")
        )

        return api_success(
            message="Flipbooks fetched",
            data={"flipbooks": FlipbookListSerializer(flipbooks, many=True).data},
        )


class FlipbookCreateView(APIView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        serializer = CreateFlipbookSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        flipbook = serializer.save()
        flipbook = Flipbook.objects.prefetch_related("pages").get(pk=flipbook.pk)
        return api_success(
            message="Flipbook created",
            data={"flipbook": FlipbookResponseSerializer(flipbook).data},
            http_status=status.HTTP_201_CREATED,
        )


class PublicFlipbookView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()

    def get(self, request, flip_id: str):
        flip_id = (flip_id or "").strip()
        # if len(flip_id) != 10:
        #     return api_fail(
        #         message="Flipbook not found.",
        #         details="Flipbook not found.",
        #         http_status=status.HTTP_404_NOT_FOUND,
        #     )

        pages_qs = FlipbookPage.objects.order_by("page_number").only(
            "id",
            "flipbook_id",
            "page_number",
            "image_url",
            "cover_type",
        )
        flipbook = (
            Flipbook.objects.filter(flip_id=flip_id, is_active=True)
            .select_related("song")
            .only(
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
                "active_until",
                "song_id",
                "song_start",
                "song_end",
                "song__id",
                "song__audio_url",
                "song__is_active",
            )
            .prefetch_related(Prefetch("pages", queryset=pages_qs))
            .first()
        )

        if flipbook is None:
            return api_fail(
                message="Flipbook not found.",
                details="Flipbook not found.",
                http_status=status.HTTP_404_NOT_FOUND,
            )

        if flipbook.active_until and timezone.now() > flipbook.active_until:
            flipbook_data = PublicFlipbookSerializer(flipbook, context={"omit_pages": True}).data
            flipbook_data.pop("pages", None)
            return api_fail(
                message="This flipbook has expired.",
                details="This flipbook is no longer available.",
                data={"flipbook": flipbook_data},
                http_status=status.HTTP_200_OK,
            )

        return api_success(
            message="Flipbook fetched",
            data={"flipbook": PublicFlipbookSerializer(flipbook).data},
        )


class FlipbookEngagementView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()

    def _flipbook_or_error(self, flip_id: str):
        flipbook = active_flipbook(flip_id)
        if flipbook is None:
            return None, api_fail(
                message="Flipbook not found.",
                details="Flipbook not found.",
                http_status=status.HTTP_404_NOT_FOUND,
            )
        if flipbook_is_expired(flipbook):
            return None, api_fail(
                message="This flipbook has expired.",
                details="This flipbook is no longer available.",
            )
        return flipbook, None


class FlipbookRecordView(FlipbookEngagementView):
    def post(self, request, flip_id: str):
        flipbook, error = self._flipbook_or_error(flip_id)
        if error is not None:
            return error

        visitor_id = visitor_id_from_request(request)
        payload = record_view(flipbook, visitor_id)
        response = api_success(message="View recorded", data=payload)
        return attach_visitor_cookie(response, visitor_id, secure=request.is_secure())


class FlipbookLikeView(FlipbookEngagementView):
    def post(self, request, flip_id: str):
        flipbook, error = self._flipbook_or_error(flip_id)
        if error is not None:
            return error

        visitor_id = visitor_id_from_request(request)
        payload = toggle_like(flipbook, visitor_id)
        message = "Flipbook liked" if payload["liked"] else "Like removed"
        response = api_success(message=message, data=payload)
        return attach_visitor_cookie(
            response, visitor_id, secure=request.is_secure()
        )


class FlipbookDetailView(APIView):
    permission_classes = (IsAuthenticated,)

    def delete(self, request, id):
        flipbook = Flipbook.objects.filter(
            id=id,
            user=request.user,
            is_active=True,
        ).first()

        if flipbook is None:
            return api_fail(
                message="Flipbook not found.",
                details="Flipbook not found.",
                http_status=status.HTTP_404_NOT_FOUND,
            )

        image_urls = list(flipbook.pages.values_list("image_url", flat=True))
        try:
            delete_flipbook_images(image_urls)
        except Exception:
            logger.exception("Could not delete flipbook images for %s", flipbook.id)
            return api_fail(
                message="Could not delete the stored photos. The flipbook was kept.",
                details="Could not delete the stored photos. The flipbook was kept.",
            )

        flipbook.is_active = False
        flipbook.updated_by = request.user.user_id
        flipbook.save(update_fields=["is_active", "updated_by", "updated_at"])
        flipbook.pages.exclude(image_url="").update(image_url="")

        return api_success(message="Flipbook deleted")
