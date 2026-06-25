"""URL routes for the accounts app."""

from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("dashboard/", views.dashboard, name="dashboard"),
]
