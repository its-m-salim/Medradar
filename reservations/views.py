from datetime import timedelta

from django.contrib import messages
from django.db import transaction
from django.db.models import F
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import permission_required_with_message
from accounts.models import User
from pharmacies.models import Pharmacy, Stock

from .models import Reservation, ReservationStatusHistory


ACTIVE_STATUSES = ("pending", "confirmed")
ALLOWED_TRANSITIONS = {
    "pending": ("confirmed", "rejected", "cancelled"),
    "confirmed": ("picked_up", "cancelled"),
    "picked_up": (),
    "cancelled": (),
    "rejected": (),
}


@permission_required_with_message(
    "reservations.add_reservation",
    role="customer",
)
@require_POST
def reserve(request, stock_id):
    quantity_text = request.POST.get("quantity", "").strip()
    if not quantity_text.isdecimal():
        messages.error(request, "Введите целое количество")
        return redirect("search")

    quantity = int(quantity_text)
    if quantity < 1 or quantity > 10:
        messages.error(request, "Можно забронировать от 1 до 10 единиц")
        return redirect("search")

    with transaction.atomic():
        # Сериализуем бронирования одного пользователя на базах с row locking.
        customer = User.objects.select_for_update().filter(pk=request.user.pk).first()
        stock = Stock.objects.filter(
            pk=stock_id,
            pharmacy__is_verified=True,
        ).select_related("medicine")

        if customer is None:
            messages.error(request, "Пользователь не найден")
            return redirect("search")

        stock_item = stock.first()
        if stock_item is None:
            messages.error(request, "Эта позиция сейчас недоступна")
            return redirect("search")

        active_count = Reservation.objects.filter(
            customer=customer,
            status__in=ACTIVE_STATUSES,
        ).count()
        if active_count >= 3:
            messages.error(request, "У вас уже есть 3 активные брони")
            return redirect("medicine_detail", medicine_id=stock_item.medicine_id)

        hour_ago = timezone.now() - timedelta(hours=1)
        recent_count = Reservation.objects.filter(
            customer=customer,
            created_at__gte=hour_ago,
        ).count()
        if recent_count >= 10:
            messages.error(request, "Можно создать не более 10 броней в час")
            return redirect("medicine_detail", medicine_id=stock_item.medicine_id)

        if quantity > stock_item.quantity:
            messages.error(
                request,
                f"В наличии только {stock_item.quantity}. Остаток мог измениться",
            )
            return redirect("medicine_detail", medicine_id=stock_item.medicine_id)

        reservation = Reservation.objects.create(
            customer=customer,
            stock=stock_item,
            quantity=quantity,
            price_snapshot=stock_item.price,
            status="pending",
        )
        ReservationStatusHistory.objects.create(
            reservation=reservation,
            old_status="",
            new_status="pending",
            changed_by=customer,
            comment="Бронь создана",
        )

    messages.success(request, "Бронь отправлена в аптеку")
    return redirect("medicine_detail", medicine_id=reservation.stock.medicine_id)


@permission_required_with_message(
    "reservations.view_reservation",
    role="customer",
)
def my_reservations(request):
    reservations = Reservation.objects.filter(
        customer=request.user,
    ).select_related(
        "stock__medicine",
        "stock__pharmacy",
    )

    status = request.GET.get("status", "")
    valid_statuses = {value for value, label in Reservation.STATUSES}
    if status in valid_statuses:
        reservations = reservations.filter(status=status)

    return render(
        request,
        "reservations/my_reservations.html",
        {"reservations": reservations, "selected_status": status},
    )


def _change_reservation_status(reservation, new_status, actor, comment=""):
    old_status = reservation.status
    if new_status not in ALLOWED_TRANSITIONS.get(old_status, ()):
        return False

    with transaction.atomic():
        changed = Reservation.objects.filter(
            pk=reservation.pk,
            status=old_status,
        ).update(status=new_status, updated_at=timezone.now())
        if changed != 1:
            return False

        if new_status == "confirmed":
            changed_stock = Stock.objects.filter(
                pk=reservation.stock_id,
                quantity__gte=reservation.quantity,
            ).update(quantity=F("quantity") - reservation.quantity)
            if changed_stock != 1:
                transaction.set_rollback(True)
                return False

        if old_status == "confirmed" and new_status == "cancelled":
            changed_stock = Stock.objects.filter(
                pk=reservation.stock_id,
                quantity__lte=100000 - reservation.quantity,
            ).update(quantity=F("quantity") + reservation.quantity)
            if changed_stock != 1:
                transaction.set_rollback(True)
                return False

        ReservationStatusHistory.objects.create(
            reservation=reservation,
            old_status=old_status,
            new_status=new_status,
            changed_by=actor,
            comment=comment,
        )

    return True


@permission_required_with_message(
    "reservations.view_reservation",
    role="customer",
)
@require_POST
def cancel_my_reservation(request, reservation_id):
    reservation = get_object_or_404(
        Reservation,
        pk=reservation_id,
        customer=request.user,
    )

    if _change_reservation_status(
        reservation,
        "cancelled",
        request.user,
        "Покупатель отменил бронь",
    ):
        messages.success(request, "Бронь отменена")
    else:
        messages.error(request, "Эту бронь уже нельзя отменить")

    return redirect("reservations:my_reservations")


@permission_required_with_message(
    "reservations.view_reservation",
    role="pharmacist",
)
def incoming_reservations(request):
    pharmacy = get_object_or_404(Pharmacy, owner=request.user)
    reservations = Reservation.objects.filter(
        stock__pharmacy=pharmacy,
    ).values(
        "id",
        "customer__username",
        "stock__medicine__name",
        "stock__medicine__form",
        "stock__medicine__dosage",
        "quantity",
        "price_snapshot",
        "status",
        "created_at",
    ).order_by("created_at")

    status = request.GET.get("status", "")
    valid_statuses = {value for value, label in Reservation.STATUSES}
    if status in valid_statuses:
        reservations = reservations.filter(status=status)

    return render(
        request,
        "reservations/incoming_reservations.html",
        {"reservations": reservations, "selected_status": status},
    )


@permission_required_with_message(
    "reservations.process_reservation",
    role="pharmacist",
)
@require_POST
def reservation_action(request, reservation_id, action):
    actions = {
        "confirm": "confirmed",
        "picked_up": "picked_up",
        "reject": "rejected",
        "cancel": "cancelled",
    }
    new_status = actions.get(action)
    if new_status is None:
        raise Http404

    reservation = get_object_or_404(
        Reservation.objects.select_related("stock__pharmacy"),
        pk=reservation_id,
        stock__pharmacy__owner=request.user,
    )

    if _change_reservation_status(
        reservation,
        new_status,
        request.user,
        "Фармацевт изменил статус",
    ):
        messages.success(request, "Статус брони обновлён")
    elif new_status == "confirmed" and reservation.stock.quantity < reservation.quantity:
        messages.error(request, "Недостаточно остатка для подтверждения")
    else:
        messages.error(request, "Этот переход статуса запрещён")

    return redirect("reservations:incoming_reservations")
