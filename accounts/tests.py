from unittest.mock import patch

from django.db import DatabaseError
from django.test import TestCase
from django.urls import reverse

from .models import User


class RoleLoginTests(TestCase):
    def setUp(self):
        self.password = "test-password-123"
        self.candidate = User.objects.create_user(
            username="private-id-x91", password=self.password, role=User.Role.CANDIDATE
        )
        self.examiner = User.objects.create_user(
            username="exam", password=self.password, role=User.Role.EXAMINER
        )
        self.admin = User.objects.create_user(
            username="boss", password=self.password, role=User.Role.ADMINISTRATOR,
            is_staff=True, is_superuser=True,
        )

    def login(self, username, role):
        return self.client.post(
            reverse("login"), {"username": username, "password": self.password, "role": role}
        )

    def test_login_page_offers_all_three_roles(self):
        response = self.client.get(reverse("login"))
        for value in ("CANDIDATE", "EXAMINER", "ADMIN"):
            self.assertContains(response, f'value="{value}"')

    def test_public_landing_offers_role_authentication_without_private_data(self):
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/landing.html")
        self.assertContains(response, "SUSPICIOUSLY SMOOTH")
        self.assertContains(response, 'css/landing.css')
        self.assertContains(response, 'js/landing.js')
        for value in ("CANDIDATE", "EXAMINER", "ADMIN"):
            self.assertContains(response, f'value="{value}"')
        self.assertNotContains(response, self.candidate.username)

    def test_each_role_signs_in_and_lands_on_its_area(self):
        cases = (
            ("private-id-x91", "CANDIDATE", reverse("examinations:candidate-dashboard")),
            ("exam", "EXAMINER", reverse("examinations:exam-list")),
            ("boss", "ADMIN", reverse("admin:index")),
        )
        for username, role, landing in cases:
            with self.subTest(role=role):
                self.client.logout()
                response = self.login(username, role)
                self.assertRedirects(response, reverse("accounts:dashboard"), fetch_redirect_response=False)
                self.assertRedirects(self.client.get(reverse("accounts:dashboard")), landing,
                                     fetch_redirect_response=False)

    def test_wrong_role_is_rejected_without_revealing_valid_credentials(self):
        response = self.login(self.candidate.username, User.Role.EXAMINER)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "correct username and password for the selected role")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_wrong_password_is_rejected(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.candidate.username,
                "password": "nope",
                "role": User.Role.CANDIDATE,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "correct username and password for the selected role")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_missing_or_invalid_role_is_rejected_with_visible_feedback(self):
        for role in ("", "OWNER"):
            with self.subTest(role=role):
                response = self.client.post(
                    reverse("login"),
                    {
                        "username": self.candidate.username,
                        "password": self.password,
                        "role": role,
                    },
                )
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'id="role-errors"')
                self.assertNotIn("_auth_user_id", self.client.session)

    def test_inactive_user_is_rejected_without_revealing_account_status(self):
        self.candidate.is_active = False
        self.candidate.save(update_fields=("is_active",))

        response = self.login(self.candidate.username, User.Role.CANDIDATE)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "correct username and password for the selected role")
        self.assertNotContains(response, "inactive")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_oversized_password_is_rejected_before_authentication(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.candidate.username,
                "password": "x" * 1025,
                "role": User.Role.CANDIDATE,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "at most 1024 characters")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_administrator_role_without_staff_access_is_rejected(self):
        user = User.objects.create_user(
            username="non-staff-admin",
            password=self.password,
            role=User.Role.ADMINISTRATOR,
            is_staff=False,
        )

        response = self.login(user.username, User.Role.ADMINISTRATOR)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "correct username and password for the selected role")
        self.assertNotIn("_auth_user_id", self.client.session)

    @patch(
        "django.contrib.auth.forms.authenticate",
        side_effect=DatabaseError("private database detail"),
    )
    def test_authentication_storage_error_returns_safe_service_response(self, _authenticate):
        response = self.login(self.candidate.username, User.Role.CANDIDATE)

        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "Sign-in is temporarily unavailable", status_code=503)
        self.assertNotContains(response, "private database detail", status_code=503)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_unknown_saved_role_cannot_enter_candidate_workspace(self):
        self.client.force_login(self.candidate)
        User.objects.filter(pk=self.candidate.pk).update(role="UNKNOWN")

        response = self.client.get(reverse("accounts:dashboard"))

        self.assertEqual(response.status_code, 403)
        self.assertNotContains(response, "candidate-dashboard", status_code=403)


class ProfilePhotoTests(TestCase):
    def setUp(self):
        self.candidate = User.objects.create_user(username="candidate", password="password", role=User.Role.CANDIDATE)
        self.examiner = User.objects.create_user(username="examiner", password="password", role=User.Role.EXAMINER)

    def test_only_candidate_can_reach_private_reference_photo_form(self):
        url = reverse("accounts:profile-photo")
        self.client.force_login(self.examiner)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.candidate)
        self.assertEqual(self.client.get(url).status_code, 200)
