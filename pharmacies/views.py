from datetime import timedelta

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import BooleanField, Case, Count, Max, Min, Prefetch, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import permission_required_with_message

from .forms import (
    MedicineSearchForm,
    PharmacyForm,
    StockAddForm,
    StockForm,
    StockSearchForm,
)
from .models import Medicine, Pharmacy, Stock


def _map_url(pharmacy):
    if pharmacy.latitude is None or pharmacy.longitude is None:
        return None

    return (
        "https://www.openstreetmap.org/?mlat={0}&mlon={1}"
        "#map=16/{0}/{1}"
    ).format(pharmacy.latitude, pharmacy.longitude)


@permission_required_with_message("pharmacies.view_pharmacy", role="pharmacist")
def pharmacy_home(request):
    pharmacy = get_object_or_404(Pharmacy, owner=request.user)
    return render(
        request,
        "pharmacies/pharmacy.html",
        {"pharmacy": pharmacy, "map_url": _map_url(pharmacy)},
    )


@permission_required_with_message("pharmacies.add_pharmacy", role="pharmacist")
def create_pharmacy(request):
    if Pharmacy.objects.filter(owner=request.user).exists():
        return redirect("pharmacies:pharmacy_home")

    if request.method == "POST":
        form = PharmacyForm(request.POST, request.FILES)
        if form.is_valid():
            pharmacy = form.save(commit=False)
            pharmacy.owner = request.user
            pharmacy.save()
            messages.success(request, "Аптека отправлена на проверку")
            return redirect("pharmacies:pharmacy_home")
    else:
        form = PharmacyForm()

    return render(request, "pharmacies/create_pharmacy.html", {"form": form})


@permission_required_with_message("pharmacies.change_pharmacy", role="pharmacist")
def edit_pharmacy(request):
    pharmacy = get_object_or_404(Pharmacy, owner=request.user)

    if request.method == "POST":
        form = PharmacyForm(request.POST, request.FILES, instance=pharmacy)
        if form.is_valid():
            form.save()
            messages.success(request, "Данные аптеки сохранены")
            return redirect("pharmacies:pharmacy_home")
    else:
        form = PharmacyForm(instance=pharmacy)

    return render(
        request,
        "pharmacies/create_pharmacy.html",
        {"form": form, "pharmacy": pharmacy},
    )


@permission_required_with_message("pharmacies.view_stock", role="pharmacist")
def stock_list(request):
    pharmacy = get_object_or_404(
        Pharmacy,
        owner=request.user,
        is_verified=True,
    )
    stocks = Stock.objects.filter(pharmacy=pharmacy).select_related("medicine")
    return render(
        request,
        "pharmacies/stock_list.html",
        {"pharmacy": pharmacy, "stocks": stocks},
    )


@permission_required_with_message("pharmacies.add_stock", role="pharmacist")
def add_stock(request):
    pharmacy = get_object_or_404(
        Pharmacy,
        owner=request.user,
        is_verified=True,
    )
    search_form = StockSearchForm(request.GET or None)
    medicines = Medicine.objects.none()
    selected_medicine = None
    existing_stock = None

    if search_form.is_valid():
        query = search_form.cleaned_data["q"].strip()
        if query:
            medicines = Medicine.objects.filter(
                Q(name__icontains=query)
                | Q(active_substance__icontains=query)
            )

    medicine_id = request.GET.get("medicine_id") or request.POST.get("medicine")
    if medicine_id:
        selected_medicine = Medicine.objects.filter(pk=medicine_id).first()
        if selected_medicine is None:
            messages.error(request, "Лекарство не найдено")
            return redirect("pharmacies:add_stock")

        existing_stock = Stock.objects.filter(
            pharmacy=pharmacy,
            medicine=selected_medicine,
        ).first()

    if request.method == "POST":
        form = StockAddForm(request.POST)
        if form.is_valid():
            medicine = form.cleaned_data["medicine"]
            existing_stock = Stock.objects.filter(
                pharmacy=pharmacy,
                medicine=medicine,
            ).first()

            if existing_stock is not None:
                messages.info(
                    request,
                    "Это лекарство уже есть в аптеке. Можно изменить его остаток",
                )
                return redirect(
                    "pharmacies:edit_stock",
                    stock_id=existing_stock.pk,
                )

            stock = form.save(commit=False)
            stock.pharmacy = pharmacy
            try:
                with transaction.atomic():
                    stock.save()
            except IntegrityError:
                # Уникальное ограничение БД также закрывает параллельный дубль.
                form.add_error("medicine", "Это лекарство уже добавлено в аптеку")
            else:
                messages.success(request, "Остаток добавлен")
                return redirect("pharmacies:stock_list")
    elif selected_medicine is not None and existing_stock is None:
        form = StockAddForm(initial={"medicine": selected_medicine.pk})
    else:
        form = StockAddForm()

    return render(
        request,
        "pharmacies/stock_form.html",
        {
            "form": form,
            "search_form": search_form,
            "medicines": medicines,
            "selected_medicine": selected_medicine,
            "existing_stock": existing_stock,
            "pharmacy": pharmacy,
        },
    )


@permission_required_with_message("pharmacies.change_stock", role="pharmacist")
def edit_stock(request, stock_id):
    stock = get_object_or_404(
        Stock,
        pk=stock_id,
        pharmacy__owner=request.user,
        pharmacy__is_verified=True,
    )

    if request.method == "POST":
        form = StockForm(request.POST, instance=stock)
        if form.is_valid():
            form.save()
            messages.success(request, "Остаток обновлён")
            return redirect("pharmacies:stock_list")
    else:
        form = StockForm(instance=stock)

    return render(
        request,
        "pharmacies/stock_form.html",
        {
            "form": form,
            "stock": stock,
            "selected_medicine": stock.medicine,
        },
    )


@permission_required_with_message("pharmacies.delete_stock", role="pharmacist")
@require_POST
def delete_stock(request, stock_id):
    stock = get_object_or_404(
        Stock,
        pk=stock_id,
        pharmacy__owner=request.user,
        pharmacy__is_verified=True,
    )

    if stock.reservations.exists():
        stock.quantity = 0
        stock.save(update_fields=("quantity", "updated_at"))
        messages.info(request, "Позиция с бронями сохранена, остаток обнулён")
        return redirect("pharmacies:stock_list")

    stock.delete()
    messages.success(request, "Остаток удалён")
    return redirect("pharmacies:stock_list")


@permission_required_with_message("pharmacies.refresh_stock", role="pharmacist")
@require_POST
def refresh_stock(request, stock_id):
    stock = get_object_or_404(
        Stock,
        pk=stock_id,
        pharmacy__owner=request.user,
        pharmacy__is_verified=True,
    )
    stock.save(update_fields=("updated_at",))
    messages.success(request, "Актуальность остатка подтверждена")
    return redirect("pharmacies:stock_list")


def medicine_search(request):
    form = MedicineSearchForm(request.GET or None)
    medicines = Medicine.objects.none()

    if form.is_valid():
        stocks = Stock.objects.filter(pharmacy__is_verified=True)
        stock_filter = Q(stocks__pharmacy__is_verified=True)
        city = form.cleaned_data["city"]
        if city is not None:
            stocks = stocks.filter(pharmacy__city=city)
            stock_filter &= Q(stocks__pharmacy__city=city)
        if form.cleaned_data["only_available"]:
            stocks = stocks.filter(quantity__gt=0)
            stock_filter &= Q(stocks__quantity__gt=0)

        medicine_ids = stocks.values("medicine_id")
        medicines = Medicine.objects.filter(pk__in=medicine_ids)

        query = form.cleaned_data["q"].strip()
        if query:
            medicines = medicines.filter(
                Q(name__icontains=query)
                | Q(active_substance__icontains=query)
            )

        medicines = medicines.annotate(
            min_price=Min("stocks__price", filter=stock_filter),
            pharmacy_count=Count(
                "stocks__pharmacy_id",
                filter=stock_filter,
                distinct=True,
            ),
            freshest_update=Max("stocks__updated_at", filter=stock_filter),
        ).distinct()

        if form.cleaned_data["sort"] == "freshness":
            medicines = medicines.order_by("-freshest_update", "name")
        else:
            medicines = medicines.order_by("min_price", "name")

    page_obj = Paginator(medicines, 10).get_page(request.GET.get("page"))
    return render(
        request,
        "search.html",
        {
            "form": form,
            "page_obj": page_obj,
            "medicines": page_obj.object_list,
        },
    )


def medicine_detail(request, medicine_id):
    stale_before = timezone.now() - timedelta(days=3)
    stock_query = Stock.objects.filter(
        pharmacy__is_verified=True,
    ).select_related(
        "pharmacy",
        "pharmacy__city",
    ).annotate(
        is_stale=Case(
            When(updated_at__lt=stale_before, then=Value(True)),
            default=Value(False),
            output_field=BooleanField(),
        )
    ).order_by("price")

    medicine = get_object_or_404(
        Medicine.objects.prefetch_related(
            Prefetch("stocks", queryset=stock_query)
        ),
        pk=medicine_id,
    )
    return render(
        request,
        "pharmacies/medicine_detail.html",
        {"medicine": medicine, "stocks": medicine.stocks.all()},
    )
