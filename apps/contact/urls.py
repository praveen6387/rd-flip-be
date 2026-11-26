from django.urls import path

from apps.contact.views import AdminContactListView, ContactUsCreateView

# /api/contact/
urlpatterns = [
    path("", AdminContactListView.as_view(), name="contact-list"),
    path("create/", ContactUsCreateView.as_view(), name="contact-create"),
]
