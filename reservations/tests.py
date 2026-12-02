from decimal import Decimal

from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from pharmacies.models import City, Medicine, Pharmacy, Stock

from .models import Reservation, ReservationStatusHistory
from .views import _change_reservation_status


class ReservationFlowTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username="customer",
            email="customer@example.com",
            password="test-password",
        )
        self.pharmacist = User.objects.create_user(
            username="pharmacist",
            email="pharmacist@example.com",
            password="test-password",
        )
        customer_group = Group.objects.create(name="customer")
        pharmacist_group = Group.objects.create(name="pharmacist")
        customer_group.permissions.add(
            Permission.objects.get(
                content_type__app_label="reservations",
                codename="add_reservation",
            ),
            Permission.objects.get(
                content_type__app_label="reservations",
                codename="view_reservation",
            ),
        )
        pharmacist_group.permissions.add(
            Permission.objects.get(
                content_type__app_label="reservations",
                codename="process_reservation",
            ),
        )
        self.customer.groups.add(customer_group)
        self.pharmacist.groups.add(pharmacist_group)

        city = City.objects.create(name="Душанбе")
        pharmacy = Pharmacy.objects.create(
            owner=self.pharmacist,
            city=city,
            name="Аптека",
            address="Центр",
            phone="+992900000000",
            working_hours="08:00–20:00",
            is_verified=True,
        )
        medicine = Medicine.objects.create(
            name="Парацетамол",
            active_substance="Парацетамол",
            form="tablet",
            dosage="500 мг",
        )
        self.stock = Stock.objects.create(
            pharmacy=pharmacy,
            medicine=medicine,
            price=Decimal("12.50"),
            quantity=3,
        )

    def test_customer_can_reserve_and_price_is_snapshotted(self):
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("reservations:reserve", args=[self.stock.pk]),
            {"quantity": "2"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"],
            reverse("medicine_detail", args=[self.stock.medicine_id]),
        )
        reservation = Reservation.objects.get(customer=self.customer)
        self.assertEqual(reservation.status, "pending")
        self.assertEqual(reservation.quantity, 2)
        self.assertEqual(reservation.price_snapshot, Decimal("12.50"))
        self.assertEqual(
            ReservationStatusHistory.objects.filter(
                reservation=reservation,
            ).count(),
            1,
        )

    def test_reservation_cannot_exceed_stock(self):
        self.client.force_login(self.customer)

        self.client.post(
            reverse("reservations:reserve", args=[self.stock.pk]),
            {"quantity": "4"},
        )

        self.assertFalse(Reservation.objects.exists())
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 3)

    def test_confirmation_decrements_and_customer_cancellation_restores_stock(self):
        reservation = Reservation.objects.create(
            customer=self.customer,
            stock=self.stock,
            quantity=2,
            price_snapshot=self.stock.price,
        )

        self.assertTrue(
            _change_reservation_status(
                reservation,
                "confirmed",
                self.pharmacist,
            )
        )
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 1)

        self.client.force_login(self.customer)
        response = self.client.post(
            reverse(
                "reservations:cancel_my_reservation",
                args=[reservation.pk],
            )
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"],
            reverse("reservations:my_reservations"),
        )
        reservation.refresh_from_db()
        self.stock.refresh_from_db()
        self.assertEqual(reservation.status, "cancelled")
        self.assertEqual(self.stock.quantity, 3)
        self.assertEqual(
            ReservationStatusHistory.objects.filter(
                reservation=reservation,
            ).count(),
            2,
        )

    def test_only_one_reservation_can_claim_the_last_unit(self):
        self.stock.quantity = 1
        self.stock.save(update_fields=("quantity",))
        first = Reservation.objects.create(
            customer=self.customer,
            stock=self.stock,
            quantity=1,
            price_snapshot=self.stock.price,
        )
        another_customer = User.objects.create_user(
            username="customer2",
            email="customer2@example.com",
            password="test-password",
        )
        second = Reservation.objects.create(
            customer=another_customer,
            stock=self.stock,
            quantity=1,
            price_snapshot=self.stock.price,
        )

        self.assertTrue(
            _change_reservation_status(first, "confirmed", self.pharmacist)
        )
        self.assertFalse(
            _change_reservation_status(second, "confirmed", self.pharmacist)
        )
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 0)
        second.refresh_from_db()
        self.assertEqual(second.status, "pending")
