"""Small service helpers shared by views.

Keeping the status-change logic in one place means every transition — whoever
makes it — is recorded in the audit trail the same way.
"""

from .models import ServiceRequest, StatusUpdate


def record_transition(service_request, user, new_status, note=""):
    """Move a request to new_status and append an audit-trail row.

    Returns the StatusUpdate created. The old status is captured before the
    change so the history reads from -> to correctly.
    """
    old_status = service_request.status
    service_request.status = new_status
    service_request.save(update_fields=["status", "updated_at"])
    return StatusUpdate.objects.create(
        service_request=service_request,
        changed_by=user,
        old_status=old_status,
        new_status=new_status,
        note=note,
    )
