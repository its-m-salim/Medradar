from django.contrib import admin

from .models import Reservation


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer', 'stock', 'quantity', 'status', 'created_at')
    list_filter = ('status',)

    # брони только для просмотра: статусы меняет фармацевт через сайт
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
