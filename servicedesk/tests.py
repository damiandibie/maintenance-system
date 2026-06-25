"""Tests for servicedesk: submission, workflow, audit trail, exports, and API."""

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.models import Role, User
from .models import Assignment, RequestCategory, ServiceRequest, StatusUpdate


def make_role(name):
    return Role.objects.get_or_create(name=name)[0]


class CategorySeedTests(TestCase):
    def test_six_categories_seeded_by_migration(self):
        self.assertEqual(RequestCategory.objects.count(), 6)


class SubmissionTests(TestCase):
    def setUp(self):
        self.pw = "Strongpass!234"
        self.student = User.objects.create_user("s", password=self.pw, role=make_role(Role.RoleName.STUDENT_STAFF))
        self.cat = RequestCategory.objects.get(name="Electrical")
        self.client.login(username="s", password=self.pw)

    def test_submit_creates_request_and_opens_audit_trail(self):
        resp = self.client.post(reverse("submit_request"), {
            "title": "Broken socket", "category": self.cat.id,
            "location": "Room 204", "description": "The wall socket sparks when used.",
        })
        sr = ServiceRequest.objects.get()
        self.assertRedirects(resp, reverse("request_detail", args=[sr.pk]))
        self.assertEqual(sr.status, ServiceRequest.Status.SUBMITTED)
        self.assertEqual(sr.submitted_by, self.student)
        self.assertEqual(StatusUpdate.objects.filter(service_request=sr).count(), 1)

    def test_short_description_is_rejected(self):
        resp = self.client.post(reverse("submit_request"), {
            "title": "x", "category": self.cat.id, "location": "y", "description": "short",
        })
        self.assertEqual(resp.status_code, 200)             # re-rendered with errors
        self.assertEqual(ServiceRequest.objects.count(), 0)

    def test_student_cannot_view_another_students_request(self):
        sr = ServiceRequest.objects.create(
            title="t", description="x" * 20, category=self.cat,
            location="L", submitted_by=self.student,
        )
        other = User.objects.create_user("s2", password=self.pw, role=make_role(Role.RoleName.STUDENT_STAFF))
        self.client.login(username="s2", password=self.pw)
        self.assertEqual(self.client.get(reverse("request_detail", args=[sr.pk])).status_code, 403)


class WorkflowTests(TestCase):
    def setUp(self):
        self.pw = "Strongpass!234"
        self.student = User.objects.create_user("s", password=self.pw, role=make_role(Role.RoleName.STUDENT_STAFF))
        self.officer = User.objects.create_user("o", password=self.pw, role=make_role(Role.RoleName.MAINTENANCE_OFFICER))
        self.admin = User.objects.create_user("a", password=self.pw, role=make_role(Role.RoleName.ADMINISTRATOR))
        self.cat = RequestCategory.objects.get(name="Electrical")
        self.sr = ServiceRequest.objects.create(
            title="Broken socket", description="x" * 20, category=self.cat,
            location="L", submitted_by=self.student,
        )

    def test_admin_assigns_to_officer(self):
        self.client.login(username="a", password=self.pw)
        self.client.post(reverse("manage_request", args=[self.sr.pk]), {
            "action": "assign", "officer": self.officer.id, "priority": "high", "note": "go",
        })
        self.sr.refresh_from_db()
        self.assertEqual(self.sr.status, ServiceRequest.Status.ASSIGNED)
        self.assertEqual(self.sr.priority, "high")
        self.assertTrue(Assignment.objects.filter(service_request=self.sr, officer=self.officer, is_active=True).exists())

    def test_full_lifecycle_builds_audit_trail(self):
        Assignment.objects.create(service_request=self.sr, officer=self.officer, assigned_by=self.admin)
        self.sr.status = ServiceRequest.Status.ASSIGNED
        self.sr.save()
        self.client.login(username="o", password=self.pw)
        self.client.post(reverse("officer_job", args=[self.sr.pk]), {"action": "start"})
        self.client.post(reverse("officer_job", args=[self.sr.pk]), {"action": "complete"})
        self.sr.refresh_from_db()
        self.assertEqual(self.sr.status, ServiceRequest.Status.COMPLETED)
        trail = list(StatusUpdate.objects.filter(service_request=self.sr).values_list("new_status", flat=True))
        self.assertEqual(trail, ["in_progress", "completed"])

    def test_officer_cannot_work_unassigned_job(self):
        self.client.login(username="o", password=self.pw)
        self.assertEqual(self.client.get(reverse("officer_job", args=[self.sr.pk])).status_code, 403)


class ExportTests(TestCase):
    def setUp(self):
        self.pw = "Strongpass!234"
        self.admin = User.objects.create_user("a", password=self.pw, role=make_role(Role.RoleName.ADMINISTRATOR))
        self.student = User.objects.create_user("s", password=self.pw, role=make_role(Role.RoleName.STUDENT_STAFF))
        cat = RequestCategory.objects.get(name="Electrical")
        ServiceRequest.objects.create(title="t", description="x" * 20, category=cat, location="L", submitted_by=self.student)

    def test_csv_export(self):
        self.client.login(username="a", password=self.pw)
        resp = self.client.get(reverse("export_csv"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp["Content-Type"])

    def test_pdf_export(self):
        self.client.login(username="a", password=self.pw)
        resp = self.client.get(reverse("export_pdf"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertEqual(resp.content[:4], b"%PDF")

    def test_export_requires_admin(self):
        self.client.login(username="s", password=self.pw)
        self.assertEqual(self.client.get(reverse("export_csv")).status_code, 403)


class ApiTests(APITestCase):
    def setUp(self):
        self.pw = "Strongpass!234"
        self.student = User.objects.create_user("s", password=self.pw, role=make_role(Role.RoleName.STUDENT_STAFF))
        self.officer = User.objects.create_user("o", password=self.pw, role=make_role(Role.RoleName.MAINTENANCE_OFFICER))
        self.admin = User.objects.create_user("a", password=self.pw, role=make_role(Role.RoleName.ADMINISTRATOR))
        self.cat = RequestCategory.objects.get(name="Electrical")

    def token(self, username):
        resp = self.client.post("/api/token/", {"username": username, "password": self.pw})
        self.assertEqual(resp.status_code, 200)
        return resp.data["access"]

    def as_user(self, username):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.token(username)}")

    def test_unauthenticated_is_rejected(self):
        self.client.credentials()
        self.assertEqual(self.client.get("/api/requests/").status_code, 401)

    def test_student_creates_and_lists_only_own(self):
        self.as_user("s")
        resp = self.client.post("/api/requests/", {
            "title": "Broken socket", "category": self.cat.id,
            "location": "Room 1", "description": "A clear description here.",
        }, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(self.client.get("/api/requests/").data["count"], 1)

    def test_search_and_filter(self):
        self.as_user("s")
        for t in ["Broken socket", "Leaking tap"]:
            self.client.post("/api/requests/", {
                "title": t, "category": self.cat.id, "location": "L",
                "description": "A clear description here.",
            }, format="json")
        self.assertEqual(self.client.get("/api/requests/?search=tap").data["count"], 1)
        self.assertEqual(self.client.get(f"/api/requests/?category={self.cat.id}").data["count"], 2)

    def test_assign_and_transition_actions(self):
        self.as_user("s")
        self.client.post("/api/requests/", {
            "title": "x", "category": self.cat.id, "location": "L",
            "description": "A clear description here.",
        }, format="json")
        sr = ServiceRequest.objects.get()
        self.as_user("a")
        r = self.client.post(f"/api/requests/{sr.id}/assign/", {"officer": self.officer.id}, format="json")
        self.assertEqual(r.data["status"], "assigned")
        self.as_user("o")
        self.client.post(f"/api/requests/{sr.id}/transition/", {"action": "start"}, format="json")
        r = self.client.post(f"/api/requests/{sr.id}/transition/", {"action": "complete"}, format="json")
        self.assertEqual(r.data["status"], "completed")

    def test_officer_cannot_reject(self):
        self.as_user("s")
        self.client.post("/api/requests/", {
            "title": "x", "category": self.cat.id, "location": "L",
            "description": "A clear description here.",
        }, format="json")
        sr = ServiceRequest.objects.get()
        # Assign it to the officer first, so the request is visible to them.
        # This isolates the rule under test: even on their own job, only an
        # admin may reject. (An unassigned request would 404 — also forbidden.)
        self.as_user("a")
        self.client.post(f"/api/requests/{sr.id}/assign/", {"officer": self.officer.id}, format="json")
        self.as_user("o")
        r = self.client.post(f"/api/requests/{sr.id}/transition/", {"action": "reject"}, format="json")
        self.assertEqual(r.status_code, 403)
