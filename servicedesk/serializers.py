"""DRF serializers — the JSON shapes the API exposes."""

from rest_framework import serializers

from accounts.models import Role, User
from .models import Assignment, RequestCategory, ServiceRequest, StatusUpdate


class UserMiniSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    role = serializers.CharField(source="role.name", read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "full_name", "role")

    def get_full_name(self, obj) -> str:
        return obj.get_full_name() or obj.username


class RequestCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = RequestCategory
        fields = ("id", "name", "description", "is_active")


class StatusUpdateSerializer(serializers.ModelSerializer):
    changed_by = UserMiniSerializer(read_only=True)

    class Meta:
        model = StatusUpdate
        fields = ("id", "old_status", "new_status", "note", "changed_by", "created_at")


class ServiceRequestSerializer(serializers.ModelSerializer):
    """Read/write serializer for service requests.

    Writable on create: title, category, location, description.
    Everything else is system-managed and read-only.
    """

    submitted_by = UserMiniSerializer(read_only=True)
    current_officer = UserMiniSerializer(read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = ServiceRequest
        fields = (
            "id", "title", "description", "category", "category_name", "location",
            "status", "status_display", "priority",
            "submitted_by", "current_officer", "created_at", "updated_at",
        )
        read_only_fields = ("status", "priority", "submitted_by", "created_at", "updated_at")


class AssignSerializer(serializers.Serializer):
    """Payload for the assign action."""

    officer = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role__name=Role.RoleName.MAINTENANCE_OFFICER)
    )
    priority = serializers.ChoiceField(
        choices=ServiceRequest.Priority.choices, required=False
    )
    note = serializers.CharField(required=False, allow_blank=True)


class TransitionSerializer(serializers.Serializer):
    """Payload for the status-transition action."""

    action = serializers.ChoiceField(choices=["start", "complete", "reject"])
    note = serializers.CharField(required=False, allow_blank=True)
