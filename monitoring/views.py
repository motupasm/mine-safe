from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import has_role
from alerts.services import evaluate_reading

from .models import Sensor, SensorReading
from .serializers import (
    ReadingCreateSerializer,
    ReadingQuerySerializer,
    ReadingSerializer,
    SensorSerializer,
)
from drf_spectacular.utils import extend_schema

class ReadingCreateView(APIView):
    permission_classes = [has_role(User.Role.OPERATOR , User.Role.SUPERVISOR, User.Role.ADMIN)]
    
    
    @extend_schema(
    request=ReadingCreateSerializer,
    responses={201: {
        "type": "object",
        "properties": {
            "reading_id": {"type": "integer"},
            "alert": {
                "type": "object",
                "nullable": True,
                "properties": {
                    "id": {"type": "string"},
                    "severity": {"type": "string"},
                },
            },
        },
    }},
    description="Submit a sensor reading and evaluate whether an alert should be triggered.",
)
    def post(self, request):
        serializer = ReadingCreateSerializer(data = request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        sensor = data["sensor"]
        
        with transaction.atomic():
            reading = SensorReading.objects.create(sensor=sensor , value =data["value"] , unit=data["unit"] , recorded_at=data["recorded_at"],)
            sensor.last_seen_at = timezone.now()
            sensor.save(update_fields=["last_seen_at"])
            alert = evaluate_reading(reading)
            
            body = {
            "reading_id": reading.id,
            "alert": {"id": str(alert.id), "severity": alert.severity} if alert else None,
        }
        return Response(body , status=status.HTTP_201_CREATED)
            
            
class SensorReadingListView(ListAPIView):
    serializer_class = ReadingSerializer
    permission_classes = [has_role(*User.Role.values)]

    def get_queryset(self):
        sensor = get_object_or_404(Sensor, serial_number=self.kwargs["serial"])

        query = ReadingQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        end = query.validated_data.get("end", timezone.now())
        start = query.validated_data.get("start", end - timedelta(hours=24))

        return SensorReading.objects.filter(
            sensor=sensor, recorded_at__gte=start, recorded_at__lte=end
        ).order_by("-recorded_at")
        


class SensorListView(ListAPIView):
    serializer_class = SensorSerializer
    permission_classes = [has_role(*User.Role.values)]

    def get_queryset(self):
        return Sensor.objects.select_related("zone").all().order_by("serial_number")
