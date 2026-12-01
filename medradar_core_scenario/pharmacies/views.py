from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Count, Min
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from accounts.views import is_pharmacist, is_customer, get_home_url
from .models import Pharmacy, Medicine, Stock
from .forms import PharmacyForm, MedicineForm, StockForm


@login_required
def pharmacy_home(request):
    if not is_pharmacist(request.user):
        messages.error(request, "Эта страница доступна только фармацевтам")
        return redirect(get_home_url(request.user))
    pharmacy = Pharmacy.objects.filter(owner=request.user).first()
    if pharmacy is None:
        return redirect("pharmacies:create_pharmacy")
    stocks = pharmacy.stocks.select_related("medicine")
    return render(request, "pharmacies/pharmacy.html", {"pharmacy": pharmacy, "stocks": stocks})


@login_required
def create_pharmacy(request):
    if not is_pharmacist(request.user):
        messages.error(request, "Эта страница доступна только фармацевтам")
        return redirect(get_home_url(request.user))
    if Pharmacy.objects.filter(owner=request.user).exists():
        return redirect("pharmacies:pharmacy_home")
    if request.method == "POST":
        form = PharmacyForm(request.POST, request.FILES)
        if form.is_valid():
            pharmacy = form.save(commit=False)
            pharmacy.owner = request.user
            pharmacy.save()
            messages.success(request, "Аптека успешно создана")
            return redirect("pharmacies:pharmacy_home")
    else:
        form = PharmacyForm()
    return render(request, "pharmacies/create_pharmacy.html", {"form": form})


@login_required
def add_stock(request):
    if not is_pharmacist(request.user):
        messages.error(request, "Доступ только для фармацевтов")
        return redirect(get_home_url(request.user))
    pharmacy = Pharmacy.objects.filter(owner=request.user, is_verified=True).first()
    if pharmacy is None:
        messages.error(request, "Аптека должна быть создана и подтверждена администратором")
        return redirect("pharmacies:pharmacy_home")
    if request.method == "POST":
        form = StockForm(request.POST)
        if form.is_valid():
            stock = form.save(commit=False)
            stock.pharmacy = pharmacy
            try:
                stock.save()
            except Exception:
                form.add_error("medicine", "Это лекарство уже есть в наличии вашей аптеки")
            else:
                messages.success(request, "Лекарство добавлено в наличие")
                return redirect("pharmacies:pharmacy_home")
    else:
        form = StockForm()
    return render(request, "pharmacies/stock_form.html", {"form": form})


@login_required
def add_medicine(request):
    if not is_pharmacist(request.user):
        messages.error(request, "Доступ только для фармацевтов")
        return redirect(get_home_url(request.user))
    if not Pharmacy.objects.filter(owner=request.user, is_verified=True).exists():
        messages.error(request, "Аптека должна быть создана и подтверждена администратором")
        return redirect("pharmacies:pharmacy_home")
    if request.method == "POST":
        form = MedicineForm(request.POST)
        if form.is_valid():
            medicine, created = Medicine.objects.get_or_create(
                name=form.cleaned_data["name"],
                form=form.cleaned_data["form"],
                dosage=form.cleaned_data["dosage"],
                defaults={
                    "active_substance": form.cleaned_data["active_substance"],
                    "manufacturer": form.cleaned_data["manufacturer"],
                    "needs_prescription": form.cleaned_data["needs_prescription"],
                },
            )
            messages.success(request, "Лекарство добавлено в каталог" if created else "Такое лекарство уже есть в каталоге")
            return redirect("pharmacies:add_stock")
    else:
        form = MedicineForm()
    return render(request, "pharmacies/medicine_form.html", {"form": form})


def search(request):
    query = request.GET.get("q", "").strip()
    city_id = request.GET.get("city", "")
    stocks = Stock.objects.filter(quantity__gt=0, pharmacy__is_verified=True).select_related("medicine", "pharmacy", "pharmacy__city")
    if query:
        stocks = stocks.filter(Q(medicine__name__icontains=query) | Q(medicine__active_substance__icontains=query))
    if city_id:
        stocks = stocks.filter(pharmacy__city_id=city_id)
    stocks = stocks.order_by("price", "-updated_at")
    return render(request, "pharmacies/search.html", {"stocks": stocks, "q": query, "city_id": city_id})


def medicine_detail(request, stock_id):
    stock = get_object_or_404(Stock.objects.select_related("medicine", "pharmacy", "pharmacy__city"), pk=stock_id, pharmacy__is_verified=True)
    return render(request, "pharmacies/medicine_detail.html", {"stock": stock})

