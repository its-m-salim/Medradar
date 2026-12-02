from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Создаёт группы MedRadar и назначает permissions"

    def handle(self, *args, **options):
        roles = {
            "customer": (
                "reservations.add_reservation",
                "reservations.view_reservation",
            ),
            "pharmacist": (
                "pharmacies.add_pharmacy",
                "pharmacies.change_pharmacy",
                "pharmacies.view_pharmacy",
                "pharmacies.add_stock",
                "pharmacies.change_stock",
                "pharmacies.delete_stock",
                "pharmacies.view_stock",
                "pharmacies.refresh_stock",
                "reservations.view_reservation",
                "reservations.process_reservation",
            ),
            "manager": (
                "pharmacies.add_medicine",
                "pharmacies.change_medicine",
                "pharmacies.delete_medicine",
                "pharmacies.view_medicine",
                "pharmacies.view_pharmacy",
                "pharmacies.verify_pharmacy",
            ),
        }

        for group_name, permission_names in roles.items():
            permissions = []
            missing = []

            for permission_name in permission_names:
                app_label, codename = permission_name.split(".", 1)
                permission = Permission.objects.filter(
                    content_type__app_label=app_label,
                    codename=codename,
                ).first()
                if permission is None:
                    missing.append(permission_name)
                else:
                    permissions.append(permission)

            if missing:
                raise CommandError(
                    "Не найдены permissions: "
                    + ", ".join(missing)
                    + ". Выполните migrate и проверьте Meta.permissions."
                )

            group, created = Group.objects.get_or_create(name=group_name)
            group.permissions.set(permissions)
            self.stdout.write(f"Права группы {group_name} настроены")
