from django.urls import path
from .views import pharmacy_home, create_pharmacy, add_stock, add_medicine, search, medicine_detail

app_name = "pharmacies"

urlpatterns = [
    path("", pharmacy_home, name="pharmacy_home"),
    path("create/", create_pharmacy, name="create_pharmacy"),
    path("stock/add/", add_stock, name="add_stock"),
    path("medicine/add/", add_medicine, name="add_medicine"),
    path("search/", search, name="search"),
    path("medicine/<int:stock_id>/", medicine_detail, name="medicine_detail"),
]
