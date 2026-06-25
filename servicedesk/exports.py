"""CSV and PDF export of service requests (administrator 'reports').

Both exports honour the same status/search filters as the manage list, so an
admin can filter the queue and export exactly what they're looking at.
"""

import csv
from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from accounts.models import Role
from accounts.permissions import role_required
from .models import ServiceRequest

COLUMNS = ["#", "Title", "Category", "Reported by", "Officer", "Priority", "Status", "Submitted"]


def _filtered(request):
    """Apply the same status + search filters used on the manage list."""
    qs = ServiceRequest.objects.select_related("category", "submitted_by").all()
    status = request.GET.get("status")
    if status in dict(ServiceRequest.Status.choices):
        qs = qs.filter(status=status)
    search = request.GET.get("search", "").strip()
    if search:
        from django.db.models import Q
        qs = qs.filter(
            Q(title__icontains=search) | Q(description__icontains=search) | Q(location__icontains=search)
        )
    return qs


def _row(r):
    officer = r.current_officer
    return [
        r.pk, r.title, r.category.name,
        r.submitted_by.get_full_name() or r.submitted_by.username,
        (officer.get_full_name() or officer.username) if officer else "—",
        r.get_priority_display(), r.get_status_display(),
        r.created_at.strftime("%d %b %Y %H:%M"),
    ]


@role_required(Role.RoleName.ADMINISTRATOR)
def export_csv(request):
    qs = _filtered(request)
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = 'attachment; filename="service_requests.csv"'
    writer = csv.writer(resp)
    writer.writerow(COLUMNS)
    for r in qs:
        writer.writerow(_row(r))
    return resp


@role_required(Role.RoleName.ADMINISTRATOR)
def export_pdf(request):
    qs = list(_filtered(request))
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=landscape(A4),
        leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
        title="Service Requests Report",
    )
    styles = getSampleStyleSheet()
    elements = [
        Paragraph("Campus Service Desk — Requests Report", styles["Title"]),
        Paragraph(
            f"Generated {timezone.now().strftime('%d %b %Y %H:%M')} · {len(qs)} request(s)",
            styles["Normal"],
        ),
        Spacer(1, 6 * mm),
    ]

    # status summary line (makes it a 'report', not just a dump)
    counts = {label: 0 for _, label in ServiceRequest.Status.choices}
    for r in qs:
        counts[r.get_status_display()] += 1
    summary = " · ".join(f"{label}: {n}" for label, n in counts.items())
    elements += [Paragraph(summary, styles["Normal"]), Spacer(1, 6 * mm)]

    data = [COLUMNS] + [[str(c) for c in _row(r)] for r in qs]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16203a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d0d5dd")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f8fa")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    elements.append(table)
    doc.build(elements)

    pdf = buf.getvalue()
    buf.close()
    resp = HttpResponse(pdf, content_type="application/pdf")
    resp["Content-Disposition"] = 'attachment; filename="service_requests.pdf"'
    return resp
