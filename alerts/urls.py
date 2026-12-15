from django.urls import path

from .views import AlertAcknowledgeView, AlertListView, AlertResolveView

urlpatterns = [
    path("alerts/", AlertListView.as_view(), name="alert-list"),
    path("alerts/<uuid:pk>/acknowledge/", AlertAcknowledgeView.as_view(), name="alert-acknowledge"),
    path("alerts/<uuid:pk>/resolve/", AlertResolveView.as_view(), name="alert-resolve"),
]