import math
from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from .models import Sensor

MAX_FUTURE_SKEW = timedelta(minutes=5)

class ReadingCreateSerializer(serializers.Serializer):
    sensor_serial = serializers.CharField(max_length = 64)
    value = serializers.FloatField()
    unit = serializers.CharField(max_length = 20)
    recorded_at = serializers.DateTimeField()
    
    def validate_value(self , value):
        if not math.isfinite(value):
            raise serializers.ValidationError("Value must be finite number.")
        return value
    
    def validate_recorded_at(self, value):
        if value > timezone.now() + MAX_FUTURE_SKEW:
            raise serializers.ValidationError("Timestamp is in the future.")
        return value
        
    def validate(self, attrs):
        try:
            sensor = Sensor.objects.select_related("zone").get(serial_number = attrs["sensor_serial"])
        except Sensor.DoesNotExist:
            raise serializers.ValidationError({"sensor_serial": "Unknown sensor."})
        if sensor.status != Sensor.Status.ACTIVE:
            raise serializers.ValidationError({"sensor_serial": "Sensor is not active."})
        attrs["sensor"] = sensor
        return attrs