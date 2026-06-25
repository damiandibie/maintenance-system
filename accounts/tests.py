"""Tests for accounts: registration, role-based dashboards, and access control."""

from django.test import TestCase
from django.urls import reverse

from .models import Role, User


def make_role(name):
    return Role.objects.get_or_create(name=name)[0]


class RegistrationTests(TestCase):
    def test_register_creates_student_staff_and_logs_in(self):
        resp = self.client.post(reverse("register"), {
            "first_name": "Tunde", "last_name": "Babs", "username": "tunde",
            "email": "tunde@example.com",
            "password1": "Strongpass!234", "password2": "Strongpass!234",
        })
        self.assertRedirects(resp, reverse("dashboard"))
        user = User.objects.get(username="tunde")
        self.assertTrue(user.is_student_staff)          # auto-assigned role
        self.assertEqual(user.role.name, Role.RoleName.STUDENT_STAFF)


class DashboardRoutingTests(TestCase):
    def setUp(self):
        self.pw = "Strongpass!234"
        self.student = User.objects.create_user("s", password=self.pw, role=make_role(Role.RoleName.STUDENT_STAFF))
        self.officer = User.objects.create_user("o", password=self.pw, role=make_role(Role.RoleName.MAINTENANCE_OFFICER))
        self.admin = User.objects.create_user("a", password=self.pw, role=make_role(Role.RoleName.ADMINISTRATOR))

    def _dash(self, username):
        self.client.login(username=username, password=self.pw)
        return self.client.get(reverse("dashboard")).content.decode()

    def test_student_dashboard(self):
        self.assertIn("My requests", self._dash("s"))

    def test_officer_dashboard(self):
        self.assertIn("Assigned to me", self._dash("o"))

    def test_admin_dashboard(self):
        self.assertIn("Total requests", self._dash("a"))

    def test_anonymous_redirected_to_login(self):
        resp = self.client.get(reverse("dashboard"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("login"), resp.headers["Location"])


class AccessControlTests(TestCase):
    def setUp(self):
        self.pw = "Strongpass!234"
        self.student = User.objects.create_user("s", password=self.pw, role=make_role(Role.RoleName.STUDENT_STAFF))

    def test_student_blocked_from_admin_area(self):
        self.client.login(username="s", password=self.pw)
        self.assertEqual(self.client.get(reverse("manage_requests")).status_code, 403)
