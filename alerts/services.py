from .models import Alert,AlertRule

def find_rule(sensor):
    """A zone-specific rule wins over a mine-wide one."""
    return (
        AlertRule.objects.filter(sensor_type=sensor.sensor_type, zone=sensor.zone).first()
        or AlertRule.objects.filter(sensor_type=sensor.sensor_type, zone__isnull=True).first()
    )
    
def severity_for(rule , value):
    """Return the highest severity the value reaches, or None if it is within limits"""
    if rule.direction == AlertRule.Direction.ABOVE:
        def reached(limit):
            return value >= limit    
    else:
        def reached(limit):
            return value <= limit
        
    if reached(rule.evacuate_level):
        return Alert.Severity.EVACUATE
    if reached(rule.danger_level):
        return Alert.Severity.DANGER
    if reached(rule.warning_level):
        return Alert.Severity.WARNING
    return None

def evaluate_reading(reading):
    """Create an alert if the reading crosses a limit. Return the alert or None."""
    rule = find_rule(reading.sensor)
    
    if rule is None:
        return None
    severity = severity_for(rule, reading.value)
    if severity is None:
        return None
    return Alert.objects.create(reading = reading , rule = rule , severity = severity)
    
    