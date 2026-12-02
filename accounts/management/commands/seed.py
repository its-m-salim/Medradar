from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group
from django.core.management import BaseCommand, call_command
from django.utils import timezone

from accounts.models import User
from pharmacies.models import City, Medicine, Pharmacy, Stock
from reservations.models import Reservation, ReservationStatusHistory


class Command(BaseCommand):
    help = "Создаёт демонстрационные данные MedRadar"

    def handle(self, *args, **options):
        call_command("setup_groups")

        cities = {
            name: City.objects.get_or_create(name=name)[0]
            for name in ("Душанбе", "Худжанд", "Куляб")
        }
        medicines = self._create_medicines()
        users = self._create_users()
        pharmacies = self._create_pharmacies(users, cities)

        for pharmacy_index, pharmacy in enumerate(pharmacies[:2]):
            for medicine_index, medicine in enumerate(medicines[:7]):
                Stock.objects.update_or_create(
                    pharmacy=pharmacy,
                    medicine=medicine,
                    defaults={
                        "price": Decimal(
                            "12.50"
                        ) + Decimal(pharmacy_index * 3 + medicine_index),
                        "quantity": 8 + medicine_index,
                    },
                )

        stale_stock = Stock.objects.get(
            pharmacy=pharmacies[0],
            medicine=medicines[0],
        )
        Stock.objects.filter(pk=stale_stock.pk).update(
            updated_at=timezone.now() - timedelta(days=4)
        )

        reservation, created = Reservation.objects.get_or_create(
            customer=users["customer1"],
            stock=stale_stock,
            status="pending",
            defaults={
                "quantity": 1,
                "price_snapshot": stale_stock.price,
            },
        )
        if created:
            ReservationStatusHistory.objects.get_or_create(
                reservation=reservation,
                old_status="",
                new_status="pending",
                defaults={
                    "changed_by": users["customer1"],
                    "comment": "Бронь создана",
                },
            )

        self.stdout.write(self.style.SUCCESS("Демо-данные MedRadar готовы"))
        self.stdout.write("Пароль для новых demo-пользователей: DemoPassword123!")

    def _create_medicines(self):
        records = (
            ("Парацетамол", "Парацетамол", "tablet", "500 мг", False),
            ("Ибупрофен", "Ибупрофен", "tablet", "200 мг", False),
            ("Амоксициллин", "Амоксициллин", "capsule", "500 мг", True),
            ("Лоратадин", "Лоратадин", "tablet", "10 мг", False),
            ("Аскорбиновая кислота", "Аскорбиновая кислота", "tablet", "100 мг", False),
            ("Омепразол", "Омепразол", "capsule", "20 мг", False),
            ("Амброксол", "Амброксол", "syrup", "15 мг/5 мл", False),
            ("Цетиризин", "Цетиризин", "drops", "10 мг/мл", False),
            ("Азитромицин", "Азитромицин", "tablet", "500 мг", True),
            ("Диклофенак", "Диклофенак", "ointment", "1%", False),
            ("Пантенол", "Декспантенол", "ointment", "5%", False),
            ("Натрия хлорид", "Натрия хлорид", "injection", "0.9%", False),
        )
        medicines = []
        for name, substance, form, dosage, needs_prescription in records:
            medicine, _ = Medicine.objects.get_or_create(
                name=name,
                form=form,
                dosage=dosage,
                defaults={
                    "active_substance": substance,
                    "needs_prescription": needs_prescription,
                },
            )
            medicines.append(medicine)
        return medicines

    def _create_users(self):
        roles = {
            "customer1": "customer",
            "pharmacist1": "pharmacist",
            "pharmacist2": "pharmacist",
            "pharmacist3": "pharmacist",
            "manager1": "manager",
        }
        users = {}
        for username, role_name in roles.items():
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": f"{username}@example.com",
                    "is_active": True,
                },
            )
            if created:
                user.set_password("DemoPassword123!")
            user.is_active = True
            user.save(update_fields=("password", "is_active"))
            user.groups.set([Group.objects.get(name=role_name)])
            users[username] = user
        return users

    def _create_pharmacies(self, users, cities):
        records = (
            (
                "pharmacist1",
                "Аптека Душанбе",
                cities["Душанбе"],
                "+992900000001",
                True,
                Decimal("38.5598"),
                Decimal("68.7870"),
            ),
            (
                "pharmacist2",
                "Аптека Худжанд",
                cities["Худжанд"],
                "+992900000002",
                True,
                Decimal("40.2826"),
                Decimal("69.6222"),
            ),
            (
                "pharmacist3",
                "Аптека Куляб",
                cities["Куляб"],
                "+992900000003",
                False,
                None,
                None,
            ),
        )
        pharmacies = []
        for owner_name, name, city, phone, verified, latitude, longitude in records:
            pharmacy, _ = Pharmacy.objects.update_or_create(
                owner=users[owner_name],
                defaults={
                    "name": name,
                    "city": city,
                    "address": "Центральная улица, 1",
                    "phone": phone,
                    "working_hours": "08:00–22:00",
                    "is_verified": verified,
                    "latitude": latitude,
                    "longitude": longitude,
                },
            )
            pharmacies.append(pharmacy)
        return pharmacies
