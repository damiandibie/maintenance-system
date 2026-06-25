"""REST API viewsets for the servicedesk app (DRF).

Auth: JWT or session. Permissions: authenticated, then role-scoped per action.
Features exposed here cover the brief's API, CRUD, RBAC, assignment,
search/filter/pagination, and (via drf-spectacular) Swagger docs.
"""

from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import Role
from .models import Assignment, RequestCategory, ServiceRequest
from .serializers import (
    AssignSerializer, RequestCategorySerializer, ServiceRequestSerializer,
    StatusUpdateSerializer, TransitionSerializer,
)
from .services import record_transition


class RequestCategoryViewSet(viewsets.ModelViewSet):
    """Read for any authenticated user; write restricted to administrators."""

    queryset = RequestCategory.objects.all()
    serializer_class = RequestCategorySerializer
    search_fields = ("name",)

    def get_permissions(self):
        return [IsAuthenticated()]

    def _require_admin(self):
        if self.request.user.role_name != Role.RoleName.ADMINISTRATOR:
            raise PermissionDenied("Only administrators can modify categories.")

    def create(self, request, *args, **kwargs):
        self._require_admin(); return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        self._require_admin(); return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        self._require_admin(); return super().destroy(request, *args, **kwargs)


class ServiceRequestViewSet(viewsets.ModelViewSet):
    """Service requests, scoped by the caller's role.

    list/retrieve : students see their own; officers see jobs assigned to them;
                    admins see everything.
    create        : students/staff only (the submitter is the caller).
    assign        : admins only.
    transition    : the assigned officer or an admin.
    """

    serializer_class = ServiceRequestSerializer
    filterset_fields = ("status", "priority", "category")
    search_fields = ("title", "description", "location")
    ordering_fields = ("created_at", "priority", "status")
    ordering = ("-created_at",)

    def get_queryset(self):
        # drf-spectacular introspects with an anonymous user; short-circuit it.
        if getattr(self, "swagger_fake_view", False):
            return ServiceRequest.objects.none()
        user = self.request.user
        base = ServiceRequest.objects.select_related("category", "submitted_by")
        if user.role_name == Role.RoleName.ADMINISTRATOR:
            return base
        if user.role_name == Role.RoleName.MAINTENANCE_OFFICER:
            return base.filter(assignments__officer=user, assignments__is_active=True).distinct()
        return base.filter(submitted_by=user)

    def perform_create(self, serializer):
        if self.request.user.role_name != Role.RoleName.STUDENT_STAFF:
            raise PermissionDenied("Only students/staff can submit requests.")
        sr = serializer.save(
            submitted_by=self.request.user, status=ServiceRequest.Status.SUBMITTED
        )
        record_transition(sr, self.request.user, ServiceRequest.Status.SUBMITTED,
                           note="Request submitted via API.")

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        """Full status history (audit trail) for one request."""
        sr = self.get_object()
        data = StatusUpdateSerializer(
            sr.status_updates.select_related("changed_by"), many=True
        ).data
        return Response(data)

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        """Assign this request to a maintenance officer (admin only)."""
        if request.user.role_name != Role.RoleName.ADMINISTRATOR:
            raise PermissionDenied("Only administrators can assign requests.")
        sr = self.get_object()
        ser = AssignSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        officer = ser.validated_data["officer"]
        note = ser.validated_data.get("note", "")
        Assignment.objects.filter(service_request=sr, is_active=True).update(is_active=False)
        Assignment.objects.create(
            service_request=sr, officer=officer, assigned_by=request.user, notes=note
        )
        if ser.validated_data.get("priority"):
            sr.priority = ser.validated_data["priority"]
            sr.save(update_fields=["priority"])
        record_transition(sr, request.user, ServiceRequest.Status.ASSIGNED,
                          note=f"Assigned to {officer.get_full_name() or officer.username}.")
        return Response(ServiceRequestSerializer(sr).data)

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        """Advance status: start / complete (officer or admin) or reject (admin)."""
        sr = self.get_object()
        ser = TransitionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        act = ser.validated_data["action"]
        note = ser.validated_data.get("note", "")

        is_admin = request.user.role_name == Role.RoleName.ADMINISTRATOR
        is_my_job = sr.assignments.filter(officer=request.user, is_active=True).exists()

        if act == "start":
            if not (is_admin or is_my_job):
                raise PermissionDenied("Not your job.")
            if sr.status != ServiceRequest.Status.ASSIGNED:
                raise ValidationError("Only an assigned request can be started.")
            record_transition(sr, request.user, ServiceRequest.Status.IN_PROGRESS, note or "Work started.")
        elif act == "complete":
            if not (is_admin or is_my_job):
                raise PermissionDenied("Not your job.")
            if sr.status not in (ServiceRequest.Status.ASSIGNED, ServiceRequest.Status.IN_PROGRESS):
                raise ValidationError("Only an active request can be completed.")
            record_transition(sr, request.user, ServiceRequest.Status.COMPLETED, note or "Job completed.")
        elif act == "reject":
            if not is_admin:
                raise PermissionDenied("Only administrators can reject requests.")
            record_transition(sr, request.user, ServiceRequest.Status.REJECTED, note or "Request rejected.")

        return Response(ServiceRequestSerializer(sr).data, status=status.HTTP_200_OK)
