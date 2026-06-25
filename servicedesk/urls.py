"""URL routes for the servicedesk app."""

from django.urls import path

from . import views
from . import exports

urlpatterns = [
    # student / staff
    path("requests/new/", views.submit_request, name="submit_request"),
    path("requests/", views.my_requests, name="my_requests"),
    path("requests/<int:pk>/", views.request_detail, name="request_detail"),

    # administrator
    path("manage/requests/", views.manage_requests, name="manage_requests"),
    path("manage/requests/<int:pk>/", views.manage_request, name="manage_request"),
    path("manage/requests/export.csv", exports.export_csv, name="export_csv"),
    path("manage/requests/export.pdf", exports.export_pdf, name="export_pdf"),

    # maintenance officer
    path("jobs/", views.officer_jobs, name="officer_jobs"),
    path("jobs/<int:pk>/", views.officer_job, name="officer_job"),
]
