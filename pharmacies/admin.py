from django.contrib import admin, messages
from django.http import HttpResponseNotAllowed, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import path, reverse

from .models import City, Medicine, Pharmacy, Stock


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Pharmacy)
class PharmacyAdmin(admin.ModelAdmin):
    change_form_template = "admin/pharmacies/pharmacy/change_form.html"
    list_display = ("name", "city", "owner", "is_verified", "created_at")
    list_filter = ("is_verified", "city")
    search_fields = ("name", "address", "owner__username")

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "<path:object_id>/toggle-verified/",
                self.admin_site.admin_view(self.toggle_verified),
                name="pharmacies_pharmacy_toggle_verified",
            ),
        ]
        return custom_urls + urls

    def toggle_verified(self, request, object_id):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])

        pharmacy = get_object_or_404(Pharmacy, pk=object_id)
        pharmacy.is_verified = not pharmacy.is_verified
        pharmacy.save(update_fields=("is_verified",))
        messages.success(
            request,
            "Статус аптеки обновлён",
        )
        return HttpResponseRedirect(
            reverse("admin:pharmacies_pharmacy_changelist")
        )


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "form",
        "dosage",
        "active_substance",
        "needs_prescription",
    )
    list_filter = ("form", "needs_prescription")
    search_fields = ("name", "active_substance")


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ("medicine", "pharmacy", "price", "quantity", "updated_at")
    list_filter = ("pharmacy",)
    search_fields = ("medicine__name", "pharmacy__name")