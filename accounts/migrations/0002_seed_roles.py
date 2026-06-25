"""Data migration: seed the three system roles.

Idempotent (get_or_create), so it's safe on an existing database and runs
automatically on a fresh one — e.g. the first deploy to Railway.
"""

from django.db import migrations

ROLES = [
    ("student_staff", "Submits and tracks maintenance requests."),
    ("maintenance_officer", "Works assigned jobs and updates their status."),
    ("administrator", "Manages users, assigns work, and monitors requests."),
]


def seed(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    for name, description in ROLES:
        Role.objects.get_or_create(name=name, defaults={"description": description})


def unseed(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    Role.objects.filter(name__in=[r[0] for r in ROLES]).delete()


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
