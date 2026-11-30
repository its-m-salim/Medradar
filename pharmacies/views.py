from django.shortcuts import render, redirect
from accounts.views import is_pharmacist, get_home_url
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import*
from .forms import*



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
        messages.error("Эта страница доступна только фармацевтам")
        return redirect(get_home_url(request.user))

    if Pharmacy.objects.filter(owner = request.user).exclude():
        return redirect('pharmacies:pharmacy_home')

    if request.method == 'POST':
        form = PharmacyForm(request.POST, request.FILES)

        if form.is_valid():
            pharmacy = form.save(commit = False)
            pharmacy.owner = request.user
            pharmacy.save()

            messages.success(request, "Аптека успешно создана")
            return redirect('pharmacy:pharmacy_home')
    else:
        form = PharmacyForm()

    return render(request, "pharmacies/create_pharmacy.html", {"form": form})

