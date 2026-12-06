from django.shortcuts import render
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db import transaction


from accounts.models import User
from accounts.permissions import has_role
from alerts.services import evaluate_reading

from .models import SensorReading
from .serializers import ReadingCreateSerializer

class ReadingCreateView(APIView):
    permission_classes = [has_role(User.Role.OPERATOR , User.Role.SUPERVISOR, User.Role.ADMIN)]
    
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
            
            