"""Views for the servicedesk app.

Three audiences, three clear surfaces:
  * student/staff : submit + track their own requests
  * administrator : manage every request, assign officers, reject
  * officer       : work their assigned jobs through the status flow
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import Role
from accounts.permissions import role_required
from .forms import AssignForm, ServiceRequestForm
from .models import Assignment, ServiceRequest, StatusUpdate
from .services import record_transition


# --------------------------------------------------------------------------- #
# Student / staff
# --------------------------------------------------------------------------- #
@role_required(Role.RoleName.STUDENT_STAFF)
def submit_request(request):
    if request.method == "POST":
        form = ServiceRequestForm(request.POST)
        if form.is_valid():
            sr = form.save(commit=False)
            sr.submitted_by = request.user
            sr.status = ServiceRequest.Status.SUBMITTED
            sr.save()
            StatusUpdate.objects.create(
                service_request=sr, changed_by=request.user,
                old_status="", new_status=ServiceRequest.Status.SUBMITTED,
                note="Request submitted.",
            )
            messages.success(request, f"Request #{sr.pk} submitted. You can track it below.")
            return redirect("request_detail", pk=sr.pk)
    else:
        form = ServiceRequestForm()
    return render(request, "servicedesk/request_form.html", {"form": form})


@login_required
def my_requests(request):
    requests_qs = ServiceRequest.objects.filter(
        submitted_by=request.user
    ).select_related("category")
    return render(request, "servicedesk/request_list.html", {"requests": requests_qs})


@login_required
def request_detail(request, pk):
    sr = get_object_or_404(
        ServiceRequest.objects.select_related("category", "submitted_by"), pk=pk
    )
    if request.user.is_student_staff and sr.submitted_by_id != request.user.id:
        raise PermissionDenied
    history = sr.status_updates.select_related("changed_by").all()
    return render(request, "servicedesk/request_detail.html", {"sr": sr, "history": history})


# --------------------------------------------------------------------------- #
# Administrator
# --------------------------------------------------------------------------- #
@role_required(Role.RoleName.ADMINISTRATOR)
def manage_requests(request):
    """Every request, with optional ?status= and ?search= filters."""
    qs = ServiceRequest.objects.select_related("category", "submitted_by").all()
    status = request.GET.get("status")
    if status in dict(ServiceRequest.Status.choices):
        qs = qs.filter(status=status)
    search = request.GET.get("search", "").strip()
    if search:
        from django.db.models import Q
        qs = qs.filter(
            Q(title__icontains=search)
            | Q(description__icontains=search)
            | Q(location__icontains=search)
        )
    context = {
        "requests": qs,
        "statuses": ServiceRequest.Status.choices,
        "active_status": status or "",
        "search": search,
    }
    return render(request, "servicedesk/manage_list.html", context)


@role_required(Role.RoleName.ADMINISTRATOR)
def manage_request(request, pk):
    """Admin view of one request: assign to an officer, set priority, or reject."""
    sr = get_object_or_404(
        ServiceRequest.objects.select_related("category", "submitted_by"), pk=pk
    )

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "assign":
            form = AssignForm(request.POST)
            if form.is_valid():
                officer = form.cleaned_data["officer"]
                note = form.cleaned_data["note"]
                priority = form.cleaned_data["priority"]
                # retire any previous active assignment, then create the new one
                Assignment.objects.filter(service_request=sr, is_active=True).update(is_active=False)
                Assignment.objects.create(
                    service_request=sr, officer=officer,
                    assigned_by=request.user, notes=note,
                )
                if priority:
                    sr.priority = priority
                    sr.save(update_fields=["priority"])
                record_transition(
                    sr, request.user, ServiceRequest.Status.ASSIGNED,
                    note=f"Assigned to {officer.get_full_name() or officer.username}."
                    + (f" {note}" if note else ""),
                )
                messages.success(request, f"Request #{sr.pk} assigned.")
                return redirect("manage_request", pk=sr.pk)

        elif action == "reject":
            note = request.POST.get("reject_note", "").strip()
            record_transition(
                sr, request.user, ServiceRequest.Status.REJECTED,
                note=note or "Request rejected.",
            )
            messages.warning(request, f"Request #{sr.pk} marked as rejected.")
            return redirect("manage_request", pk=sr.pk)
    else:
        form = AssignForm()

    history = sr.status_updates.select_related("changed_by").all()
    return render(
        request, "servicedesk/manage_detail.html",
        {"sr": sr, "form": form, "history": history},
    )


# --------------------------------------------------------------------------- #
# Maintenance officer
# --------------------------------------------------------------------------- #
@role_required(Role.RoleName.MAINTENANCE_OFFICER)
def officer_jobs(request):
    """Jobs currently assigned to this officer."""
    jobs = ServiceRequest.objects.filter(
        assignments__officer=request.user, assignments__is_active=True
    ).select_related("category", "submitted_by").distinct()
    return render(request, "servicedesk/officer_jobs.html", {"jobs": jobs})


@role_required(Role.RoleName.MAINTENANCE_OFFICER)
def officer_job(request, pk):
    """One assigned job, with actions to advance it through the flow."""
    sr = get_object_or_404(
        ServiceRequest.objects.select_related("category", "submitted_by"), pk=pk
    )
    # The officer may only act on a job actively assigned to them.
    is_mine = sr.assignments.filter(officer=request.user, is_active=True).exists()
    if not is_mine:
        raise PermissionDenied

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "start" and sr.status == ServiceRequest.Status.ASSIGNED:
            record_transition(sr, request.user, ServiceRequest.Status.IN_PROGRESS, note="Work started.")
            messages.success(request, f"Request #{sr.pk} marked in progress.")
        elif action == "complete" and sr.status in (
            ServiceRequest.Status.ASSIGNED, ServiceRequest.Status.IN_PROGRESS
        ):
            record_transition(sr, request.user, ServiceRequest.Status.COMPLETED, note="Job completed.")
            messages.success(request, f"Request #{sr.pk} marked completed.")
        return redirect("officer_job", pk=sr.pk)

    history = sr.status_updates.select_related("changed_by").all()
    return render(request, "servicedesk/officer_job.html", {"sr": sr, "history": history})
