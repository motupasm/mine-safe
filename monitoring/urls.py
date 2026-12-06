from django.urls import path

from .views import ReadingCreateView

urlpatterns = [
    path("readings/", ReadingCreateView.as_view(), name="reading-create"),
]