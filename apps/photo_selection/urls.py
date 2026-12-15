from django.urls import path
from .views import AlbumDownloadView, AlbumsView, AlbumView, PhotoView, PublicAlbumView, PublicConfirmView, PublicPhotoView, PublicReopenRequestView, PublicSyncView, SelectionCodeView, SelectionStorageCheckView
urlpatterns = [
    path("", AlbumsView.as_view()),
    path("storage-check/", SelectionStorageCheckView.as_view()),
    path("access/", SelectionCodeView.as_view()),
    path("public/<uuid:token>/photos/<uuid:photo_id>/", PublicPhotoView.as_view()),
    path("public/<uuid:token>/confirm/", PublicConfirmView.as_view()),
    path("public/<uuid:token>/sync/", PublicSyncView.as_view()),
    path("public/<uuid:token>/reopen-request/", PublicReopenRequestView.as_view()),
    path("public/<uuid:token>/", PublicAlbumView.as_view()),
    path("<uuid:album_id>/download/", AlbumDownloadView.as_view()),
    path("<uuid:album_id>/", AlbumView.as_view()),
    path("<uuid:album_id>/photos/<uuid:photo_id>/", PhotoView.as_view()),
]
