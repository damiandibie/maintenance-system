"""Admin registrations for the accounts app (Role, User)."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Role, User


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "description", "created_at")
    search_fields = ("name",)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Extends Django's built-in user admin to show and edit the Role link."""

    # Show role in the user list
    list_display = ("username", "email", "first_name", "last_name", "role", "is_staff")
    list_filter = DjangoUserAdmin.list_filter + ("role",)

    # Add our custom fields (role, phone) to the user edit form
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Maintenance system", {"fields": ("role", "phone")}),
    )
