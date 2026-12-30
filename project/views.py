from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Value
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Category, Dish, Reservation, Table
from .serializers import (
    CategorySerializer, DishSerializer, ProfileSerializer, RegisterUserSerializer,
    ReservationSerializer, SlotSerializer, TableSerializer,
)


class RegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = RegisterUserSerializer


class ProfileView(APIView):
    @extend_schema(responses=ProfileSerializer)
    def get(self, request):
        return Response({
            "message": "Ви успішно увійшли.",
            "username": request.user.username,
            "user_id": request.user.pk,
            "is_staff": request.user.is_staff,
        })


class CategoryList(generics.ListAPIView):
    permission_classes = [AllowAny]
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


@extend_schema_view(post=extend_schema(summary="Додати страву (персонал)"))
class DishList(generics.ListCreateAPIView):
    queryset = Dish.objects.select_related("category")
    serializer_class = DishSerializer

    def get_permissions(self):
        return [IsAdminUser()] if self.request.method == "POST" else [AllowAny()]


class DishDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    queryset = Dish.objects.select_related("category")
    serializer_class = DishSerializer


@extend_schema_view(get=extend_schema(
    parameters=[SlotSerializer],
    description="Передайте date і time разом для перевірки зайнятості. Без них is_booked=false.",
))
class TableList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = TableSerializer

    def get_queryset(self):
        slot = SlotSerializer(data=self.request.query_params)
        slot.is_valid(raise_exception=True)
        booked = Value(False)
        if slot.validated_data:
            booked = Exists(Reservation.active_at(**slot.validated_data).filter(table=OuterRef("pk")))
        return Table.objects.annotate(is_booked=booked)


class ReservationMixin:
    serializer_class = ReservationSerializer
    queryset = Reservation.objects.select_related("table")

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        return self.queryset.filter(user=self.request.user)

    def save_reservation(self, serializer, **kwargs):
        # Унікальний індекс захищає також від одночасних запитів на один час.
        try:
            with transaction.atomic():
                serializer.save(**kwargs)
        except IntegrityError as exc:
            raise serializers.ValidationError({"table": "Столик на цей час уже заброньовано."}) from exc


@extend_schema_view(
    get=extend_schema(summary="Мої бронювання"),
    post=extend_schema(summary="Забронювати столик", description="Час за Києвом, наприклад 18:30."),
)
class ReservationList(ReservationMixin, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        self.save_reservation(serializer, user=self.request.user)


@extend_schema_view(
    put=extend_schema(summary="Оновити бронювання"),
    patch=extend_schema(summary="Змінити бронювання або статус",
                        description="Гість може скасувати (cancelled), персонал — підтвердити (confirmed)."),
    delete=extend_schema(summary="Скасувати бронювання зі збереженням в історії"),
)
class ReservationDetail(ReservationMixin, generics.RetrieveUpdateDestroyAPIView):
    def get_queryset(self):
        if self.request.user.is_staff:
            return self.queryset.all()
        return super().get_queryset()

    def perform_update(self, serializer):
        self.save_reservation(serializer)

    def perform_destroy(self, instance):
        instance.status = Reservation.Status.CANCELLED
        instance.save(update_fields=["status"])
