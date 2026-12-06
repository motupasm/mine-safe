from django.db import models
import uuid


class MineZone(models.Model):
    id = models.UUIDField(primary_key=True , default=uuid.uuid4 , editable=False)
    name = models.CharField(max_length=100 , unique=True)
    descriptions = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    
    def __str__(self):
        return self.name

class Sensor(models.Model):
    class SensorType(models.TextChoices):
        CARBON_MONOXIDE = "co", "Carbon monoxide"
        OXYGEN = "o2", "Oxygen"
        METHANE = "ch4", "Methane"
        NITROGEN_DIOXIDE = "no2", "Nitrogen dioxide"
        TEMPERATURE = "temperature", "Temperature"
        
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        FAULTY = "faulty", "Faulty"
        
    id = models.UUIDField(primary_key=True , default=uuid.uuid4 , editable=False)
    zone = models.ForeignKey(MineZone , on_delete=models.PROTECT , related_name="sensors")
    serial_number = models.CharField(max_length=64 , unique=True)
    sensor_type = models.CharField(max_length=100 , choices=SensorType.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    last_seen_at = models.DateTimeField(null=True , blank=True)
    
    def __str__(self):
        return f"{self.serial_number} ({self.get_sensor_type_display()})"
    
    
class SensorReading(models.Model):
    sensor = models.ForeignKey(Sensor , on_delete=models.PROTECT , related_name="readings")
    value = models.FloatField()
    unit = models.CharField(max_length=20)
    recorded_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [models.Index(fields=["sensor" , "-recorded_at"])]
        
    def __str__(self):
        return f"{self.sensor.serial_number}: {self.value} {self.unit}"