"""Project URL configuration."""

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),

    # Authentication (Django's built-in login/logout views + our templates)
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    # Accounts app: registration + dashboard
    path("", include("accounts.urls")),

    # Servicedesk app: submit + track requests
    path("", include("servicedesk.urls")),

    # REST API (DRF): /api/...
    path("api/", include("servicedesk.api_urls")),

    # Root sends visitors to the dashboard (which requires login -> redirects to login if needed)
    path("", RedirectView.as_view(pattern_name="dashboard"), name="home"),
]
