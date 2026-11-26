from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.contact.serializers import (
    ContactUsResponseSerializer,
    CreateContactUsSerializer,
)
from rd_flip_be.models import ContactUs
from rd_flip_be.permissions import IsAdminRole
from rd_flip_be.responses import api_success


class ContactUsCreateView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()

    def post(self, request):
        serializer = CreateContactUsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contact = serializer.save()
        return api_success(
            message="Message sent",
            data={"contact": ContactUsResponseSerializer(contact).data},
            http_status=status.HTTP_201_CREATED,
        )


class AdminContactListView(APIView):
    permission_classes = (IsAuthenticated, IsAdminRole)

    def get(self, request):
        query = str(request.query_params.get("q") or "").strip()
        messages = ContactUs.objects.all()
        if query:
            messages = messages.filter(
                Q(name__icontains=query)
                | Q(email__icontains=query)
                | Q(phone_number__icontains=query)
                | Q(message__icontains=query)
            )
        return api_success(
            message="Contact messages fetched",
            data={"messages": ContactUsResponseSerializer(messages, many=True).data},
        )
