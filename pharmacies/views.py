from django.shortcuts import render, redirect, get_object_or_404
from accounts.views import is_pharmacist, get_home_url
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import*
from .forms import*
from django.db import transaction


@login_required
def pharmacy_home(request):
    if not is_pharmacist(request.user):
        messages.error(request, "Эта страница доступна только фармацевтам")
        return redirect("choose_role")

    pharmacy = Pharmacy.objects.filter(owner = request.user).first()

    if pharmacy is None:
        return redirect("pharmacies:create_pharmacy")

    return render(request, "pharmacies/pharmacy.html", {"pharmacy": pharmacy})


@login_required
def create_pharmacy(request):

    if not is_pharmacist(request.user):
        messages.error(request, "Эта страница доступна только фармацевтам")
        return redirect(get_home_url(request.user))

    if Pharmacy.objects.filter(owner = request.user).exists():
        return redirect('pharmacies:pharmacy_home')

    if request.method == 'POST':
        form = PharmacyForm(request.POST, request.FILES)

        if form.is_valid():
            pharmacy = form.save(commit = False)
            pharmacy.owner = request.user
            pharmacy.save()

            messages.success(request, "Аптека успешно создана")
            return redirect('pharmacies:pharmacy_home')
    else:
        form = PharmacyForm()

    return render(request, "pharmacies/create_pharmacy.html", {"form": form})


@login_required
def add_stock(request):
    if not is_pharmacist(request.user):
        messages.error(request, "Доступ только для фармацевтов")
        return redirect(get_home_url(request.user))

    pharmacy = Pharmacy.objects.filter(owner = request.user, is_verified = True).first()

    if pharmacy is None:
        messages.error(request, "Аптека должна быть создана и подтверждена администратором")
        return redirect('pharmacies:pharmacy_home')

    if request.method == 'POST':
        form = StockForm(request.POST)

        if form.is_valid():
            stock = form.save(commit= False)
            stock.pharmacy = pharmacy
            if Stock.objects.filter(pharmacy = pharmacy, medicine = stock.medicine).exists():
                form.add_error("medicine", "Это лекарство уже есть в наличии вашей аптеки")
            else:
                messages.success(request, "Лекарство добавлено в наличие")
                return redirect('pharmacies:pharmacy_home')
    else:
        form = StockForm()

    return render(request, 'pharmacies:stock_form.html', {'form': form})



# @login_required
# def add_medicine(request):
#     if not is_pharmacist(request.user):
#         messages.error(request, "Доступ только для фармацевтов")
#         return redirect(get_home_url(request.user))
    
#     pharmacy = Pharmacy.objects.filter(owner = request.user, is_verified = True).first()

#     if pharmacy is None:
#         messages.error(request, "Аптека должна быть создана и подтверждена администратором")
#         return redirect('pharmacies:pharmacy_home')

#     if request.method == 'POST':
#         form = MedicineForm(request.POST, request.FILES)

#         if form.is_valid():
#             medicine




@login_required
def add_stock(request):
    if not is_pharmacist(request.user):
        messages.error(request, "Доступ только для фармацевтов")
        return redirect(get_home_url(request.user))

    pharmacy = Pharmacy.objects.filter(owner = request.user, is_verified = True).first()

    if pharmacy is None:
        messages.error(request, "Аптека должна быть создана и подтверждена администратором")
        return redirect('pharmacies:pharmacy_home')

    if request.method == 'POST':
        form = NewStockForm(request.POST, request.FILES)


        if form.is_valid():
            data = form.cleaned_data

            medicine = Medicine.objects.filter(name__iexact = data['name'], form = data['form'], dosage__iexact = data['dose']).first()

            if medicine is not None and Stock.objects.filter( pharmacy = pharmacy, medicine = medicine).exists():
                form.add_error(None, "Это лекарство уже есть в наличии вашей аптеки")
            else:
                with transaction.atomic():
                    created = medicine is None
                    if created:
                        medicine = Medicine.objects.create(
                            name = data["name"],
                            form = data["form"],
                            dosage = data["dosage"],
                            active_substance = data["active_substance"],
                            manufacturer = data["manufacturer"],
                            needs_prescription = data["needs_prescription"],
                            image = data["image"] or None,
                            is_approved = False,
                        )

                    Stock.objects.create(
                        pharmacy = pharmacy,
                        medicine = medicine,
                        price = data["price"],
                        quantity = data["quantity"],
                    )
                if created:
                    messages.success(request, "Лекарство добавлено и отправлено на проверку администратору.")
                else:
                    if data['image']:
                        messages.info(request, "Фото не сохранено: это лекарство уже есть в справочнике")
                    messages.success(request, "Лекарство добавлено в наличие")

                return redirect('pharmacies:pharmacy_pharmacy_home')
    else:
        form = NewStockForm()

    return render(request, 'pharmacies:stock_form.html', {'form': form})



def medicine_detail(request, medicine_id):
    medicine = get_object_or_404(Medicine.objects.select_related("stocks", "pharmacy", "pharmacy__city"), pk = medicine_id, pharmacy__is_verified=True, is_approved = True)
    return render(request, "pharmacies/medicine_detail.html", {"medicine": medicine})


