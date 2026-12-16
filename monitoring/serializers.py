import math
from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from .models import Sensor, SensorReading

MAX_FUTURE_SKEW = timedelta(minutes=5)

# Physically possible values per sensor type: (lowest, highest). None means no upper bound.
PLAUSIBLE_RANGE = {
    Sensor.SensorType.OXYGEN: (0, 100),                # a percentage
    Sensor.SensorType.CARBON_MONOXIDE: (0, None),      # a concentration cannot be negative
    Sensor.SensorType.METHANE: (0, None),
    Sensor.SensorType.NITROGEN_DIOXIDE: (0, None),
    Sensor.SensorType.TEMPERATURE: (-50, 150),         # sanity bounds in degrees Celsius
}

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
        
        low, high = PLAUSIBLE_RANGE.get(sensor.sensor_type, (None, None))
        value = attrs["value"]
        if (low is not None and value < low) or (high is not None and value > high):
            raise serializers.ValidationError(
                {"value": f"{value} is not a possible {sensor.get_sensor_type_display()} reading."}
            )
        
        attrs["sensor"] = sensor
        return attrs
    
class ReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = SensorReading
        fields = ["id", "value", "unit", "recorded_at", "received_at"]
        read_only_fields = fields


class ReadingQuerySerializer(serializers.Serializer):
    start = serializers.DateTimeField(required=False)
    end = serializers.DateTimeField(required=False)

    def validate(self, attrs):
        if "start" in attrs and "end" in attrs and attrs["start"] > attrs["end"]:
            raise serializers.ValidationError("start must not be after end.")
        return attrs
    
class SensorSerializer(serializers.ModelSerializer):
    sensor_type_display = serializers.CharField(
        source="get_sensor_type_display",
        read_only=True
    )
    zone_name = serializers.CharField(
        source="zone.name",
        read_only=True
    )

    class Meta:
        model = Sensor
        fields = [
            "id",
            "serial_number",
            "sensor_type",
            "sensor_type_display",
            "zone",
            "zone_name",
            "status",
            "last_seen_at",
        ]
        read_only_fields = fields
