from django.urls import path

from .views import ReadingCreateView, SensorReadingListView

urlpatterns = [
    path("readings/", ReadingCreateView.as_view(), name="reading-create"),
    path("sensors/<str:serial>/readings/", SensorReadingListView.as_view(), name="sensor-readings"),
]