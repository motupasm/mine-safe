import uuid
from django.db import models
from django.conf import settings
from django.db.models import F , Q


from monitoring.models import MineZone , Sensor , SensorReading

class AlertRule(models.Model):
    class Direction(models.TextChoices):
        ABOVE = "above" , "Unsafe when above limit"
        BELOW = "below" , "Unsafe when below limit"
        
    id = models.UUIDField(primary_key=True , default=uuid.uuid4 , editable=False)
    zone = models.ForeignKey(
    MineZone,
    null=True,
    blank=True,
    on_delete=models.CASCADE,
    related_name="alerts",
)
    sensor_type = models.CharField(max_length=20 , choices=Sensor.SensorType.choices)
    direction = models.CharField(max_length=5 , choices=Direction.choices , default=Direction.ABOVE)
    warning_level = models.FloatField()
    danger_level = models.FloatField()
    evacuate_level = models.FloatField()
    
    class Meta:
        constraints = [
            models.CheckConstraint(
                name = "alertrule_level_ordered",
                condition=(
                    Q(direction="above",warning_level__lte=F("danger_level") , danger_level__lte=F("evacuate_level"))
                    | Q(direction="below", warning_level__gte=F("danger_level"), danger_level__gte=F("evacuate_level"))
                ),
            ),
        ]
    def __str__(self):
        scope = self.zone.name if self.zone else "all zones"
        return f"{self.get_sensor_type_display()} rule ({scope})"
    
    
class Alert(models.Model):
    class Severity(models.TextChoices):
        WARNING = "warning", "Warning"
        DANGER = "danger", "Danger"
        EVACUATE = "evacuate", "Evacuate"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ACKNOWLEDGED = "acknowledged", "Acknowledged"
        RESOLVED = "resolved", "Resolved"
        
    
    id = models.UUIDField(primary_key=True , default=uuid.uuid4 , editable=False)
    reading = models.ForeignKey(SensorReading , on_delete=models.PROTECT , related_name='alerts')
    rule = models.ForeignKey(AlertRule , on_delete=models.PROTECT, related_name="alert")
    severity = models.CharField(max_length=15 , choices=Severity.choices)
    status = models.CharField(max_length=15 , choices=Status.choices ,default=Status.OPEN)
    triggered_at = models.DateTimeField(auto_now_add=True)
    acknowledged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.PROTECT, related_name="acknowledged_alerts",
    )
    acknowledged_at = models.DateTimeField(null=True , blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL , null=True , blank=True
        , on_delete=models.PROTECT , related_name="resolved_alerts")
    resolved_at = models.DateTimeField(null=True ,blank=True)
    
    class Meta:
        indexes = [models.Index(fields = ["status" , "-triggered_at"])]
        
    def __str__(self):
        return f"{self.get_severity_display()} alert ({self.get_status_display()})"
