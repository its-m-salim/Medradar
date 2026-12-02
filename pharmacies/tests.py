from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import Group

from accounts.models import User

from .models import City, Pharmacy


class PharmacyAdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-password",
        )
        pharmacist_group = Group.objects.create(name="pharmacist")
        self.owner = User.objects.create_user(
            username="pharmacist",
            email="pharmacist@example.com",
            password="test-password",
        )
        self.owner.groups.add(pharmacist_group)
        self.city = City.objects.create(name="Душанбе")
        self.pharmacy = Pharmacy.objects.create(
            owner=self.owner,
            city=self.city,
            name="Аптека",
            address="Центр",
            phone="+992900000000",
            working_hours="08:00–20:00",
        )
        self.client.force_login(self.admin)

    def test_change_page_shows_verification_toggle(self):
        response = self.client.get(
            reverse("admin:pharmacies_pharmacy_change", args=[self.pharmacy.pk])
        )

        self.assertContains(response, "Подтвердить аптеку")
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_admin_can_toggle_pharmacy_verification(self):
        url = reverse(
            "admin:pharmacies_pharmacy_toggle_verified",
            args=[self.pharmacy.pk],
        )

        response = self.client.post(url)
        self.assertRedirects(response, reverse("admin:pharmacies_pharmacy_changelist"))
        self.pharmacy.refresh_from_db()
        self.assertTrue(self.pharmacy.is_verified)

        self.client.post(url)
        self.pharmacy.refresh_from_db()
        self.assertFalse(self.pharmacy.is_verified)

    def test_verification_toggle_rejects_get(self):
        response = self.client.get(
            reverse(
                "admin:pharmacies_pharmacy_toggle_verified",
                args=[self.pharmacy.pk],
            )
        )

        self.assertEqual(response.status_code, 405)
        self.pharmacy.refresh_from_db()
        self.assertFalse(self.pharmacy.is_verified)

    def test_admin_login_uses_medradar_branding(self):
        self.client.logout()
        response = self.client.get(reverse("admin:login"))

        self.assertContains(response, "medradar")
        self.assertContains(response, "Панель администратора")
