"""Admin registrations for the servicedesk app."""

from django.contrib import admin

from .models import RequestCategory, ServiceRequest, Assignment, StatusUpdate


@admin.register(RequestCategory)
class RequestCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "description", "is_active")
    search_fields = ("name",)


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "category", "status", "priority", "submitted_by", "created_at")
    list_filter = ("status", "priority", "category")
    search_fields = ("title", "description", "location")


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("id", "service_request", "officer", "assigned_by", "assigned_at", "is_active")
    list_filter = ("is_active",)


@admin.register(StatusUpdate)
class StatusUpdateAdmin(admin.ModelAdmin):
    list_display = ("id", "service_request", "old_status", "new_status", "changed_by", "created_at")
    list_filter = ("new_status",)
