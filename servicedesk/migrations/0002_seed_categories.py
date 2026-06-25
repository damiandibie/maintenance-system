"""Data migration: seed the six standard request categories from the brief.

Idempotent — uses get_or_create, so running migrate more than once won't
create duplicates. Admins can still add or edit categories afterwards.
"""

from django.db import migrations

CATEGORIES = [
    ("Electrical", "Faulty wiring, power sockets, lighting, and electrical faults."),
    ("Plumbing", "Leaking pipes, taps, drainage, and water supply issues."),
    ("Furniture", "Damaged or broken chairs, desks, beds, and fittings."),
    ("Internet / Network", "Connectivity problems, Wi-Fi, and network access."),
    ("Classroom Equipment", "Projectors, AC units, and teaching equipment faults."),
    ("Hostel Maintenance", "General hostel repairs and accommodation issues."),
]


def seed(apps, schema_editor):
    RequestCategory = apps.get_model("servicedesk", "RequestCategory")
    for name, description in CATEGORIES:
        RequestCategory.objects.get_or_create(
            name=name, defaults={"description": description}
        )


def unseed(apps, schema_editor):
    RequestCategory = apps.get_model("servicedesk", "RequestCategory")
    RequestCategory.objects.filter(name__in=[c[0] for c in CATEGORIES]).delete()


class Migration(migrations.Migration):
    dependencies = [("servicedesk", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
