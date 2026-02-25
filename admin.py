
from django.contrib import admin
from .models import MoMoTransaction

@admin.register(MoMoTransaction)
class MoMoTransactionAdmin(admin.ModelAdmin):
    list_display = ("request_id", "phone_number", "amount", "currency", "status", "order", "created_at")
    list_filter = ("status", "currency")
    search_fields = ("request_id", "phone_number")