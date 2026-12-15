from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import has_role

from .models import Alert
from .serializers import AlertSerializer
from .services import InvalidTransition, acknowledge_alert, resolve_alert
from drf_spectacular.utils import extend_schema

ANY_ROLE = has_role(*User.Role.values)
HANDLER_ROLES = has_role(User.Role.SUPERVISOR, User.Role.SAFETY_OFFICER, User.Role.ADMIN)


class AlertListView(ListAPIView):
    serializer_class = AlertSerializer
    permission_classes = [ANY_ROLE]

    def get_queryset(self):
        queryset = Alert.objects.select_related(
            "reading__sensor__zone", "acknowledged_by", "resolved_by"
        ).order_by("-triggered_at")

        status_filter = self.request.query_params.get("status")
        if status_filter:
            if status_filter not in Alert.Status.values:
                raise ValidationError({"status": f"Choose one of: {', '.join(Alert.Status.values)}."})
            queryset = queryset.filter(status=status_filter)

        severity_filter = self.request.query_params.get("severity")
        if severity_filter:
            if severity_filter not in Alert.Severity.values:
                raise ValidationError({"severity": f"Choose one of: {', '.join(Alert.Severity.values)}."})
            queryset = queryset.filter(severity=severity_filter)

        return queryset


def move_alert(request, pk, transition):
    """Lock the alert row, apply the transition, and return the updated alert."""
    with transaction.atomic():
        alert = get_object_or_404(Alert.objects.select_for_update(), pk=pk)
        try:
            transition(alert, request.user)
        except InvalidTransition as error:
            return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
    return Response(AlertSerializer(alert).data)


class AlertAcknowledgeView(APIView):
    permission_classes = [HANDLER_ROLES]

    @extend_schema(
        request=None,
        responses=AlertSerializer,
        description="Acknowledge an active alert."
    )
    def post(self, request, pk):
        return move_alert(request, pk, acknowledge_alert)


class AlertResolveView(APIView):
    permission_classes = [HANDLER_ROLES]
    
    @extend_schema(
        request=None,
        responses=AlertSerializer,
        description="Resolve an acknowledged alert."
    )
    def post(self, request, pk):
        return move_alert(request, pk, resolve_alert)