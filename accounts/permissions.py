from rest_framework.permissions import BasePermission


def has_role(*roles):
    """Build a permission class that only lets the given roles through."""

    class HasRole(BasePermission):
        message = "Your role is not allowed to do this."

        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.role in roles)

    return HasRole