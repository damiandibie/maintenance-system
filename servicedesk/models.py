"""
servicedesk app — the maintenance request domain.

Four entities live here:
  * RequestCategory  — the kind of fault (electrical, plumbing, furniture, ...)
  * ServiceRequest   — the core record a student/staff member submits
  * Assignment       — links a request to the maintenance officer handling it
  * StatusUpdate      — an append-only log row; one per status change (audit trail)

Timestamp discipline (a lesson carried over from earlier work): we keep the
true event time and the recorded time honestly. created_at / updated_at are
managed automatically; status history is never edited in place, only appended.
"""

from django.conf import settings
from django.db import models


class RequestCategory(models.Model):
    """A category of maintenance fault. Seeded with the kinds named in the brief."""

    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "request categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class ServiceRequest(models.Model):
    """A single maintenance complaint / service request."""

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        ASSIGNED = "assigned", "Assigned"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        REJECTED = "rejected", "Rejected"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    title = models.CharField(max_length=150)
    description = models.TextField()
    category = models.ForeignKey(
        RequestCategory,
        on_delete=models.PROTECT,
        related_name="requests",
    )
    location = models.CharField(
        max_length=150,
        help_text="Where the fault is, e.g. 'Hostel B, Room 204' or 'LT-3'.",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="submitted_requests",
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.SUBMITTED
    )
    priority = models.CharField(
        max_length=10, choices=Priority.choices, default=Priority.MEDIUM
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def active_assignment(self):
        """The current (active) assignment, or None."""
        return self.assignments.filter(is_active=True).select_related("officer").first()

    @property
    def current_officer(self):
        a = self.active_assignment
        return a.officer if a else None

    def __str__(self):
        return f"#{self.pk} {self.title} [{self.get_status_display()}]"


class Assignment(models.Model):
    """
    Links a ServiceRequest to the maintenance officer responsible for it.

    Kept as its own entity (rather than a bare FK on ServiceRequest) to satisfy
    the brief's "Assignments" entity and to record *who* assigned it and *when* —
    the accountability the manual process lacked.
    """

    service_request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    officer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="officer_assignments",
        help_text="The maintenance officer the request is assigned to.",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_assignments",
        help_text="The administrator who made the assignment.",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(
        default=True,
        help_text="False once reassigned, so history is preserved.",
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-assigned_at"]

    def __str__(self):
        return f"Req #{self.service_request_id} -> {self.officer}"


class StatusUpdate(models.Model):
    """
    Append-only audit row. One is written for every status change on a request,
    capturing who changed it, from what, to what, and when. Together these rows
    form the request's full history — and double as the audit-trail feature.
    """

    service_request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name="status_updates",
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="status_changes",
    )
    old_status = models.CharField(
        max_length=20, choices=ServiceRequest.Status.choices, blank=True
    )
    new_status = models.CharField(
        max_length=20, choices=ServiceRequest.Status.choices
    )
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]   # chronological history

    def __str__(self):
        return (
            f"Req #{self.service_request_id}: "
            f"{self.old_status or '—'} -> {self.new_status}"
        )
