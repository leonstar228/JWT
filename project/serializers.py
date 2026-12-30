from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Category, Dish, Reservation, Table

User = get_user_model()


class RegisterUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    class Meta:
        model = User
        fields = ("id", "username", "password")

    def validate(self, attrs):
        validate_password(attrs["password"], User(username=attrs["username"]))
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class ProfileSerializer(serializers.Serializer):
    message = serializers.CharField()
    username = serializers.CharField()
    user_id = serializers.IntegerField()
    is_staff = serializers.BooleanField()


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "description")


class DishSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Dish
        fields = ("id", "name", "description", "price", "category", "category_name", "is_available")


class SlotSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    time = serializers.TimeField(required=False, input_formats=["%H:%M", "%H:%M:00"])

    def validate(self, attrs):
        if bool(attrs.get("date")) != bool(attrs.get("time")):
            raise serializers.ValidationError("Вкажіть дату і час разом.")
        return attrs


class TableSerializer(serializers.ModelSerializer):
    is_booked = serializers.BooleanField(read_only=True)

    class Meta:
        model = Table
        fields = ("id", "number", "seats", "is_available", "is_booked")


class ReservationSerializer(serializers.ModelSerializer):
    table_number = serializers.IntegerField(source="table.number", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    time = serializers.TimeField(format="%H:%M", input_formats=["%H:%M", "%H:%M:00"])

    class Meta:
        model = Reservation
        fields = ("id", "user", "table", "table_number", "date", "time", "guests",
                  "status", "status_display")
        read_only_fields = ("user",)
        # Перевіряємо умовне обмеження з урахуванням поточного статусу нижче.
        validators = []

    def validate(self, attrs):
        old = self.instance
        status = Reservation.Status
        if old and old.status == status.CANCELLED:
            raise serializers.ValidationError("Скасоване бронювання змінити не можна.")
        if not old and attrs.get("status", status.PENDING) != status.PENDING:
            raise serializers.ValidationError({"status": "Нове бронювання має статус pending."})
        if old and not self.context["request"].user.is_staff:
            if attrs.get("status", old.status) not in (old.status, status.CANCELLED):
                raise serializers.ValidationError({"status": "Підтвердити бронювання може лише персонал."})
            if any(attrs.get(k, getattr(old, k)) != getattr(old, k)
                   for k in ("table", "date", "time", "guests")):
                if attrs.get("status") == status.CANCELLED:
                    raise serializers.ValidationError("Скасовуйте бронювання окремо від зміни даних.")
                attrs["status"] = status.PENDING

        candidate = Reservation(**{
            key: attrs.get(key, getattr(old, key, status.PENDING))
            for key in ("table", "date", "time", "guests", "status")
        })
        candidate.clean()
        if candidate.status != status.CANCELLED:
            conflicts = Reservation.active_at(candidate.date, candidate.time).filter(table=candidate.table)
            if old:
                conflicts = conflicts.exclude(pk=old.pk)
            if conflicts.exists():
                raise serializers.ValidationError({"table": "Столик на цей час уже заброньовано."})
        return attrs
