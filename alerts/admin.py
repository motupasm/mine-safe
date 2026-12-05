from django.contrib import admin
from .models import AlertRule , Alert

@admin.register(AlertRule)
class AlertRuleAdmin(admin.ModelAdmin):
    list_display = ("sensor_type" , "zone" , "direction" , "warning_level" , "danger_level" ,"evacuate_level")


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ("severity" , "status" , "reading" , "triggered_at" , "acknowledged_by")
    list_filter = ("severity", "status")