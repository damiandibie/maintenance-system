"""Views for the accounts app: registration and the role-routed dashboard."""

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import redirect, render

from servicedesk.models import ServiceRequest
from .forms import RegistrationForm
from .models import Role


def register(request):
    """Public sign-up. Creates a Student/Staff user and logs them straight in."""
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Account created. Welcome to Campus Service Desk.")
            return redirect("dashboard")
    else:
        form = RegistrationForm()
    return render(request, "accounts/register.html", {"form": form})


@login_required
def dashboard(request):
    """
    Single entry point after login. Reads the user's role and renders the
    matching dashboard with live counts. Access control is the role check itself.
    """
    user = request.user
    role = user.role_name

    if role == Role.RoleName.ADMINISTRATOR:
        qs = ServiceRequest.objects.all()
        context = {
            "total": qs.count(),
            "unassigned": qs.filter(status=ServiceRequest.Status.SUBMITTED).count(),
            "in_progress": qs.filter(status=ServiceRequest.Status.IN_PROGRESS).count(),
            "completed": qs.filter(status=ServiceRequest.Status.COMPLETED).count(),
        }
        return render(request, "dashboards/admin.html", context)

    if role == Role.RoleName.MAINTENANCE_OFFICER:
        mine = ServiceRequest.objects.filter(
            assignments__officer=user, assignments__is_active=True
        ).distinct()
        context = {
            "assigned": mine.exclude(status=ServiceRequest.Status.COMPLETED).count(),
            "in_progress": mine.filter(status=ServiceRequest.Status.IN_PROGRESS).count(),
            "completed": mine.filter(status=ServiceRequest.Status.COMPLETED).count(),
        }
        return render(request, "dashboards/officer.html", context)

    # default: student / staff
    mine = ServiceRequest.objects.filter(submitted_by=user)
    context = {
        "total": mine.count(),
        "open_count": mine.exclude(status=ServiceRequest.Status.COMPLETED).count(),
        "completed": mine.filter(status=ServiceRequest.Status.COMPLETED).count(),
        "recent": mine.select_related("category")[:5],
    }
    return render(request, "dashboards/student.html", context)
