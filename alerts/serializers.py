from rest_framework import serializers

from .models import Alert


class AlertSerializer(serializers.ModelSerializer):
    sensor = serializers.CharField(source="reading.sensor.serial_number", read_only=True)
    zone = serializers.CharField(source="reading.sensor.zone.name", read_only=True)
    value = serializers.FloatField(source="reading.value", read_only=True)
    unit = serializers.CharField(source="reading.unit", read_only=True)
    acknowledged_by = serializers.CharField(
        source="acknowledged_by.username", read_only=True, default=None
    )
    resolved_by = serializers.CharField(
        source="resolved_by.username", read_only=True, default=None
    )

    class Meta:
        model = Alert
        fields = [
            "id", "severity", "status", "sensor", "zone", "value", "unit",
            "triggered_at", "acknowledged_by", "acknowledged_at",
            "resolved_by", "resolved_at",
        ]
        read_only_fields = fields