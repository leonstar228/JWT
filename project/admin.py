from django.contrib import admin

from .models import Category, Dish, Reservation, Table


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "description")


@admin.register(Dish)
class DishAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "is_available")
    list_filter = ("category", "is_available")
    list_editable = ("price", "is_available")


@admin.register(Table)
class TableAdmin(admin.ModelAdmin):
    list_display = ("number", "seats", "is_available")
    list_editable = ("is_available",)


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("user", "table", "date", "time", "guests", "status")
    list_filter = ("date", "status", "table")
    list_editable = ("status",)
    list_select_related = ("table", "user")
    search_fields = ("user__username",)
