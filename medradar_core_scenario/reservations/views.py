from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.views import is_customer, is_pharmacist, get_home_url
from pharmacies.models import Pharmacy, Stock
from .models import Reservation


@login_required
@require_POST
def create_reservation(request, stock_id):
    if not is_customer(request.user):
        messages.error(request, "Бронировать могут только покупатели")
        return redirect(get_home_url(request.user))
    stock = get_object_or_404(Stock, pk=stock_id, pharmacy__is_verified=True)
    try:
        quantity = int(request.POST.get("quantity", "1"))
    except (TypeError, ValueError):
        quantity = 0
    active_count = Reservation.objects.filter(customer=request.user, status__in=["pending", "confirmed"]).count()
    if not 1 <= quantity <= 10:
        messages.error(request, "Количество должно быть от 1 до 10")
    elif active_count >= 3:
        messages.error(request, "У вас уже есть 3 активные брони")
    elif stock.quantity < quantity:
        messages.error(request, "Недостаточно товара в наличии")
    else:
        Reservation.objects.create(customer=request.user, stock=stock, quantity=quantity)
        messages.success(request, "Бронь отправлена аптеке")
    return redirect("pharmacies:medicine_detail", stock_id=stock.id)


@login_required
def my_reservations(request):
    if not is_customer(request.user):
        messages.error(request, "Страница доступна только покупателям")
        return redirect(get_home_url(request.user))
    reservations = Reservation.objects.filter(customer=request.user).select_related("stock__medicine", "stock__pharmacy")
    return render(request, "reservations/my_reservations.html", {"reservations": reservations})


@login_required
@require_POST
def cancel_reservation(request, reservation_id):
    if not is_customer(request.user):
        messages.error(request, "Отменять свои брони могут только покупатели")
        return redirect(get_home_url(request.user))
    reservation = get_object_or_404(Reservation, pk=reservation_id, customer=request.user)
    if reservation.status != "pending":
        messages.error(request, "Отменить можно только бронь, ожидающую подтверждения")
    else:
        reservation.status = "cancelled"
        reservation.save(update_fields=["status", "updated_at"])
        messages.success(request, "Бронь отменена")
    return redirect("reservations:my_reservations")


@login_required
def incoming_reservations(request):
    if not is_pharmacist(request.user):
        messages.error(request, "Страница доступна только фармацевтам")
        return redirect(get_home_url(request.user))
    pharmacy = get_object_or_404(Pharmacy, owner=request.user)
    reservations = Reservation.objects.filter(stock__pharmacy=pharmacy).select_related("customer", "stock__medicine")
    return render(request, "reservations/incoming.html", {"reservations": reservations})


@login_required
@require_POST
def change_reservation_status(request, reservation_id, action):
    if not is_pharmacist(request.user):
        messages.error(request, "Действие доступно только фармацевтам")
        return redirect(get_home_url(request.user))
    pharmacy = get_object_or_404(Pharmacy, owner=request.user)
    reservation = get_object_or_404(Reservation, pk=reservation_id, stock__pharmacy=pharmacy)
    if reservation.status != "pending" or action not in ["confirm", "reject"]:
        messages.error(request, "Это действие недоступно для данной брони")
        return redirect("reservations:incoming")
    if action == "reject":
        reservation.status = "rejected"
        reservation.save(update_fields=["status", "updated_at"])
        messages.success(request, "Бронь отклонена")
    else:
        with transaction.atomic():
            updated = Stock.objects.filter(pk=reservation.stock_id, quantity__gte=reservation.quantity).update(quantity=F("quantity") - reservation.quantity)
            if updated:
                reservation.status = "confirmed"
                reservation.save(update_fields=["status", "updated_at"])
                messages.success(request, "Бронь подтверждена")
            else:
                messages.error(request, "Недостаточно товара для подтверждения")
    return redirect("reservations:incoming")
