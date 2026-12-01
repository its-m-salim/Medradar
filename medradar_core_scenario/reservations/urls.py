from django.urls import path
from .views import create_reservation, my_reservations, cancel_reservation, incoming_reservations, change_reservation_status

app_name = "reservations"

urlpatterns = [
    path("reserve/<int:stock_id>/", create_reservation, name="create"),
    path("my/", my_reservations, name="my_reservations"),
    path("my/<int:reservation_id>/cancel/", cancel_reservation, name="cancel"),
    path("pharmacy/", incoming_reservations, name="incoming"),
    path("pharmacy/<int:reservation_id>/<str:action>/", change_reservation_status, name="change_status"),
]
