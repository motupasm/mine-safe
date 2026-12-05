from django.contrib import admin
from .models import MineZone , Sensor , SensorReading

@admin.register(MineZone)
class MineZoneAdmin(admin.ModelAdmin):
    list_display = ("name" , "is_active")
    
@admin.register(Sensor)
class SensorAdmin(admin.ModelAdmin):
    list_display = ("serial_number", "sensor_type", "zone", "status", "last_seen_at")
    list_filter = ("sensor_type", "status", "zone")
    
@admin.register(SensorReading)
class SensorReading(admin.ModelAdmin):
    list_display = ("sensor" , "value" , "unit" , "recorded_at")
    list_filter = ("sensor__sensor_type",)
