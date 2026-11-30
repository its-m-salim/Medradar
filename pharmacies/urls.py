from django.urls import path
from .views import*


app_name = "pharmacies"


urlpatterns = [
    path("create/", create_pharmacy, name = "create_pharmacy"),
    path("", pharmacy_home, name = "pharmacy_home"),
]