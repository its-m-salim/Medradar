from django.db import models
from django.conf import settings

from pharmacies.models import Stock


class Reservation(models.Model):
    STATUSES = [
        ("pending", "Ожидает подтверждения"),
        ("confirmed", "Подтверждена"),
        ("picked_up", "Получена"),
        ("cancelled", "Отменена"),
        ("rejected", "Отклонена"),
    ]

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reservations"
    )
    stock = models.ForeignKey(
        Stock,
        on_delete=models.PROTECT,
        related_name="reservations"
    )

    quantity = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=20,
        choices=STATUSES,
        default="pending"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"Бронь #{self.id}: "
            f"{self.customer.username} — {self.stock.medicine}"
        )