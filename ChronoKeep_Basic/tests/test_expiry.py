"""
Unit and Integration Tests for ChronoKeep
Uses Python's standard library 'unittest' framework.
"""

import os
import sys
import tempfile
import unittest
from datetime import date, timedelta

# Ensure parent directory is in path so we can import app and db
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import app, expiry_status
import db


class TestExpiryStatusLogic(unittest.TestCase):
    """Unit tests for the document expiry status calculation logic."""

    def test_expired_date(self):
        """Dates in the past should return 'Expired' with a negative remaining count."""
        past_date = date.today() - timedelta(days=5)
        status, remaining = expiry_status(past_date)
        self.assertEqual(status, "Expired")
        self.assertEqual(remaining, -5)

    def test_expires_today(self):
        """Today's date should return 'Expires today' with remaining count of 0."""
        today = date.today()
        status, remaining = expiry_status(today)
        self.assertEqual(status, "Expires today")
        self.assertEqual(remaining, 0)

    def test_critical_status(self):
        """Dates between 1 and 7 days away should return 'Critical'."""
        in_3_days = date.today() + timedelta(days=3)
        status, remaining = expiry_status(in_3_days)
        self.assertEqual(status, "Critical")
        self.assertEqual(remaining, 3)

        in_7_days = date.today() + timedelta(days=7)
        status, remaining = expiry_status(in_7_days)
        self.assertEqual(status, "Critical")
        self.assertEqual(remaining, 7)

    def test_due_soon_status(self):
        """Dates between 8 and 30 days away should return 'Due soon'."""
        in_15_days = date.today() + timedelta(days=15)
        status, remaining = expiry_status(in_15_days)
        self.assertEqual(status, "Due soon")
        self.assertEqual(remaining, 15)

        in_30_days = date.today() + timedelta(days=30)
        status, remaining = expiry_status(in_30_days)
        self.assertEqual(status, "Due soon")
        self.assertEqual(remaining, 30)

    def test_valid_status(self):
        """Dates more than 30 days away should return 'Valid'."""
        in_60_days = date.today() + timedelta(days=60)
        status, remaining = expiry_status(in_60_days)
        self.assertEqual(status, "Valid")
        self.assertEqual(remaining, 60)


class TestAppRoutesAndSecurity(unittest.TestCase):
    """Integration tests for web routes, authentication, document operations, and access control."""

    def setUp(self):
        """Set up an isolated test database and test client."""
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        db.DB_PATH = self.temp_db_path

        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        self.client = app.test_client()

        with app.app_context():
            db.init_db()

    def tearDown(self):
        """Clean up the test database file."""
        os.close(self.temp_db_fd)
        try:
            os.remove(self.temp_db_path)
        except OSError:
            pass

    def test_health_check_endpoint(self):
        """API health check endpoint returns 200 and expected status."""
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data.get("status"), "ok")
        self.assertEqual(data.get("service"), "chronokeep-basic")

    def test_unauthenticated_dashboard_redirects_to_login(self):
        """Accessing protected routes without logging in should redirect to /login."""
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_user_registration_and_login_flow(self):
        """Tests that a user can register, log in, and view their empty dashboard."""
        # 1. Register a new user
        reg_response = self.client.post(
            "/register",
            data={
                "email": "student@college.edu",
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
            follow_redirects=True,
        )
        self.assertEqual(reg_response.status_code, 200)
        self.assertIn(b"Account created successfully", reg_response.data)

        # 2. Log in with the registered credentials
        login_response = self.client.post(
            "/login",
            data={"email": "student@college.edu", "password": "Password123!"},
            follow_redirects=True,
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertIn(b"student@college.edu", login_response.data)

    def test_document_crud_and_renewal_flow(self):
        """Tests adding, editing, renewing, viewing history, and deleting a document."""
        # 1. Register and login
        self.client.post(
            "/register",
            data={"email": "owner@college.edu", "password": "Password123!", "confirm_password": "Password123!"},
        )
        self.client.post("/login", data={"email": "owner@college.edu", "password": "Password123!"})

        # 2. Add a document
        initial_expiry = (date.today() + timedelta(days=20)).isoformat()
        add_response = self.client.post(
            "/documents/new",
            data={
                "title": "AWS Cloud Practitioner",
                "category": "Certificate",
                "expiry_date": initial_expiry,
                "notes": "Original certification",
            },
            follow_redirects=True,
        )
        self.assertEqual(add_response.status_code, 200)
        self.assertIn(b"AWS Cloud Practitioner", add_response.data)
        self.assertIn(b"Due soon", add_response.data)

        # 3. Edit the document
        edit_response = self.client.post(
            "/documents/1/edit",
            data={
                "title": "AWS Certified Cloud Practitioner - Updated",
                "category": "Certificate",
                "expiry_date": initial_expiry,
                "notes": "Updated note",
            },
            follow_redirects=True,
        )
        self.assertEqual(edit_response.status_code, 200)
        self.assertIn(b"AWS Certified Cloud Practitioner - Updated", edit_response.data)

        # 4. Renew the document with a future date
        renewed_expiry = (date.today() + timedelta(days=365)).isoformat()
        renew_response = self.client.post(
            "/documents/1/renew",
            data={
                "new_expiry_date": renewed_expiry,
                "renewal_note": "Renewed via Pearson VUE exam",
            },
            follow_redirects=True,
        )
        self.assertEqual(renew_response.status_code, 200)
        self.assertIn(b"Renewal recorded and expiry date updated", renew_response.data)
        self.assertIn(b"Valid", renew_response.data)

        # 5. Check renewal history
        history_response = self.client.get("/documents/1/history")
        self.assertEqual(history_response.status_code, 200)
        self.assertIn(b"Renewed via Pearson VUE exam", history_response.data)
        self.assertIn(initial_expiry.encode(), history_response.data)
        self.assertIn(renewed_expiry.encode(), history_response.data)

        # 6. Delete the document
        del_response = self.client.post("/documents/1/delete", follow_redirects=True)
        self.assertEqual(del_response.status_code, 200)
        self.assertIn(b"Document deleted successfully", del_response.data)
        self.assertNotIn(b"AWS Certified Cloud Practitioner - Updated", del_response.data)

    def test_per_user_document_isolation(self):
        """Verifies that User A cannot see or modify User B's documents."""
        # Register User A
        self.client.post(
            "/register",
            data={"email": "usera@test.edu", "password": "Password123!", "confirm_password": "Password123!"},
        )
        # Login User A
        self.client.post("/login", data={"email": "usera@test.edu", "password": "Password123!"})

        # User A adds a document
        self.client.post(
            "/documents/new",
            data={
                "title": "Confidential User A Document",
                "category": "Identity",
                "expiry_date": (date.today() + timedelta(days=90)).isoformat(),
                "notes": "User A private note",
            },
            follow_redirects=True,
        )

        # Logout User A
        self.client.post("/logout")

        # Register and Login User B
        self.client.post(
            "/register",
            data={"email": "userb@test.edu", "password": "Password123!", "confirm_password": "Password123!"},
        )
        self.client.post("/login", data={"email": "userb@test.edu", "password": "Password123!"})

        # Verify User B dashboard does NOT contain User A's document
        dashboard_response = self.client.get("/dashboard")
        self.assertNotIn(b"Confidential User A Document", dashboard_response.data)

        # Verify User B cannot access User A's document edit route (document_id = 1)
        edit_response = self.client.get("/documents/1/edit")
        self.assertEqual(edit_response.status_code, 404)

        # Verify User B cannot view User A's renewal history
        history_response = self.client.get("/documents/1/history")
        self.assertEqual(history_response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
