from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Category(models.Model):
    name = models.CharField("Назва", max_length=100, unique=True)
    description = models.TextField("Опис", blank=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "категорія"
        verbose_name_plural = "категорії"

    def __str__(self):
        return self.name


class Dish(models.Model):
    name = models.CharField("Назва", max_length=150)
    description = models.TextField("Опис", blank=True)
    price = models.DecimalField("Ціна, грн", max_digits=9, decimal_places=2,
                                validators=[MinValueValidator(Decimal("0.01"))])
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="dishes",
                                 verbose_name="Категорія")
    is_available = models.BooleanField("У наявності", default=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "страва"
        verbose_name_plural = "страви"

    def __str__(self):
        return self.name


class Table(models.Model):
    number = models.PositiveIntegerField("Номер", unique=True, validators=[MinValueValidator(1)])
    seats = models.PositiveSmallIntegerField("Місць", validators=[MinValueValidator(1)])
    is_available = models.BooleanField("Доступний", default=True)

    class Meta:
        ordering = ["number"]
        verbose_name = "столик"
        verbose_name_plural = "столики"

    def __str__(self):
        return f"Столик №{self.number} ({self.seats} місць)"


class Reservation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Очікує підтвердження"
        CONFIRMED = "confirmed", "Підтверджено"
        CANCELLED = "cancelled", "Скасовано"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="reservations", verbose_name="Гість")
    table = models.ForeignKey(Table, on_delete=models.PROTECT, related_name="reservations",
                              verbose_name="Столик")
    date = models.DateField("Дата")
    time = models.TimeField("Час")
    guests = models.PositiveSmallIntegerField("Кількість гостей", validators=[MinValueValidator(1)])
    status = models.CharField("Статус", max_length=12, choices=Status, default=Status.PENDING)

    class Meta:
        ordering = ["-date", "-time", "-id"]
        verbose_name = "бронювання"
        verbose_name_plural = "бронювання"
        constraints = [
            models.UniqueConstraint(
                fields=["table", "date", "time"],
                condition=~models.Q(status="cancelled"),
                name="unique_active_table_slot",
                violation_error_message="Столик на цей час уже заброньовано.",
            ),
        ]

    @classmethod
    def active_at(cls, date, time):
        return cls.objects.filter(date=date, time=time).exclude(status=cls.Status.CANCELLED)

    def clean(self):
        if self.status == self.Status.CANCELLED:
            return
        if self.time and (self.time.second or self.time.microsecond):
            raise ValidationError({"time": "Вкажіть час із точністю до хвилини."})
        if self.date and self.time and datetime.combine(self.date, self.time) <= timezone.localtime().replace(tzinfo=None):
            raise ValidationError({"date": "Виберіть майбутню дату й час."})
        if self.table_id:
            if not self.table.is_available:
                raise ValidationError({"table": "Цей столик недоступний."})
            if self.guests and self.guests > self.table.seats:
                raise ValidationError({"guests": f"За столиком лише {self.table.seats} місць."})

    def __str__(self):
        return f"{self.user} • №{self.table.number} • {self.date} {self.time:%H:%M}"
