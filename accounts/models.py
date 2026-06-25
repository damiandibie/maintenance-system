"""
accounts app — identity and access.

Two entities live here:
  * Role  — a first-class table (Student/Staff, Maintenance Officer, Administrator)
  * User  — a custom user model carrying a foreign key to Role

A dedicated Role table (rather than a choice field on User) is used so the
three roles are real, queryable rows. This satisfies the brief's "Roles"
entity literally and gives the ER diagram an explicit User -> Role relationship.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.Model):
    """A system role. Drives role-based access control across the app."""

    class RoleName(models.TextChoices):
        STUDENT_STAFF = "student_staff", "Student / Staff"
        MAINTENANCE_OFFICER = "maintenance_officer", "Maintenance Officer"
        ADMINISTRATOR = "administrator", "Administrator"

    name = models.CharField(
        max_length=32,
        unique=True,
        choices=RoleName.choices,
        help_text="Machine name of the role; one row per role.",
    )
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.get_name_display()


class User(AbstractUser):
    """
    Custom user. Extends Django's AbstractUser so we keep username, email,
    password hashing and session machinery, and add a link to Role.

    A custom user model is declared from the very first migration on purpose:
    swapping the user model after migrations exist is painful, so we do it now.
    """

    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,        # never orphan a user by deleting a role
        related_name="users",
        null=True,
        blank=True,
        help_text="The user's single system role.",
    )
    phone = models.CharField(max_length=20, blank=True)

    # --- convenience predicates used later for access control ---
    @property
    def role_name(self):
        return self.role.name if self.role_id else None

    @property
    def is_student_staff(self):
        return self.role_name == Role.RoleName.STUDENT_STAFF

    @property
    def is_maintenance_officer(self):
        return self.role_name == Role.RoleName.MAINTENANCE_OFFICER

    @property
    def is_administrator(self):
        return self.role_name == Role.RoleName.ADMINISTRATOR

    def __str__(self):
        label = self.get_full_name() or self.username
        return f"{label} ({self.role_name or 'no role'})"
