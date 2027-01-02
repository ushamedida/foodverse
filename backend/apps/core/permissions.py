from rest_framework.permissions import BasePermission


class IsRestaurantStaff(BasePermission):
    """Allow access only to authenticated restaurant staff or admin users."""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_restaurant_staff)


class IsOwnerOrStaff(BasePermission):
    """Object-level permission allowing only record owner or staff."""

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_restaurant_staff:
            return True
        return getattr(obj, 'user_id', None) == request.user.id
