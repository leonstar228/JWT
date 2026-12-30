from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Category, Reservation, Table


class RestaurantTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.guest = User.objects.create_user("guest")
        cls.other = User.objects.create_user("other")
        cls.staff = User.objects.create_user("staff", is_staff=True)
        cls.table = Table.objects.create(number=10, seats=4)
        cls.slot = {"date": str(timezone.localdate() + timedelta(days=1)), "time": "18:30"}
        cls.booking = {**cls.slot, "table": cls.table.pk, "guests": 2}
        cls.url = "/api/reservations/"

    def setUp(self):
        self.client.force_authenticate(self.guest)

    def create_booking(self):
        response = self.client.post(self.url, self.booking, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return self.url + str(response.data["id"]) + "/"

    def test_jwt_registration_profile_and_refresh(self):
        self.client.force_authenticate(None)
        data = {"username": "visitor", "password": "Test-Only-Tavola-723"}
        registered = self.client.post("/api/register/", data)
        self.assertEqual(registered.status_code, 201)
        self.assertNotIn("password", registered.data)
        self.assertEqual(self.client.post("/api/register/", data).status_code, 400)
        self.assertEqual(self.client.get("/api/profile/").status_code, 401)
        tokens = self.client.post("/api/token/", data).data
        refresh = self.client.post("/api/token/refresh/", {"refresh": tokens["refresh"]})
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + refresh.data["access"])
        self.assertEqual(self.client.get("/api/profile/").data["username"], "visitor")

    def test_password_validation(self):
        result = self.client.post("/api/register/", {"username": "visitor", "password": "123"})
        self.assertEqual(result.status_code, 400)

    def test_public_menu_and_staff_creation(self):
        category = Category.objects.create(name="Піца")
        dish = {"name": "Маргарита", "price": "245.00", "category": category.pk}
        self.assertEqual(self.client.post("/api/dishes/", dish).status_code, 403)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.post("/api/dishes/", {**dish, "price": "-1"}).status_code, 400)
        result = self.client.post("/api/dishes/", dish)
        self.assertEqual(result.status_code, 201)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/categories/").data[0]["name"], "Піца")
        self.assertEqual(self.client.get("/api/dishes/").data[0]["price"], "245.00")
        detail = self.client.get(f"/api/dishes/{result.data['id']}/")
        self.assertEqual(detail.data["name"], "Маргарита")
        self.assertEqual(self.client.get("/api/tables/").status_code, 200)

    def test_login_required(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.client.post(self.url, self.booking).status_code, 401)

    def test_owner_is_inferred_and_records_are_private(self):
        data = {**self.booking, "user": self.other.pk}
        result = self.client.post(self.url, data)
        self.assertEqual(result.data["user"], self.guest.pk)
        self.assertEqual(len(self.client.get(self.url).data), 1)
        detail = self.url + str(result.data["id"]) + "/"
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(self.url).data, [])
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.patch(detail, {"guests": 1}).status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 404)

    def test_status_changes_and_rescheduling(self):
        url = self.create_booking()
        confirm = {"status": "confirmed"}
        self.assertEqual(self.client.patch(url, confirm).status_code, 400)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.patch(url, confirm).data["status"], "confirmed")
        self.client.force_authenticate(self.guest)
        changed = self.client.put(url, {**self.booking, "time": "19:00"})
        self.assertEqual(changed.data["status"], "pending")
        self.assertEqual(changed.data["time"], "19:00")
        self.assertEqual(self.client.patch(url, {"status": "cancelled"}).status_code, 200)
        self.assertEqual(self.client.patch(url, {"guests": 3}).status_code, 400)

    def test_invalid_booking(self):
        disabled = Table.objects.create(number=2, seats=2, is_available=False)
        for invalid in [
            {"date": str(timezone.localdate() - timedelta(days=1))},
            {"time": "15:01:09"}, {"guests": 5}, {"guests": 0}, {"guests": -1},
            {"table": disabled.pk}, {"table": 9999}, {"status": "confirmed"},
        ]:
            with self.subTest(invalid):
                result = self.client.post(self.url, {**self.booking, **invalid})
                self.assertEqual(result.status_code, 400, result.data)
        self.assertFalse(Reservation.objects.exists())

    def test_conflict_and_cancellation_free_the_slot(self):
        url = self.create_booking()
        self.assertTrue(self.client.get("/api/tables/", self.slot).data[0]["is_booked"])
        self.client.force_authenticate(self.other)
        conflict = self.client.post(self.url, {**self.booking, "time": "18:30:00"})
        self.assertEqual(conflict.status_code, 400)
        self.client.force_authenticate(self.guest)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(url).data["status"], "cancelled")
        self.assertFalse(self.client.get("/api/tables/", self.slot).data[0]["is_booked"])
        self.create_booking()

    def test_partial_update_conflict(self):
        self.create_booking()
        result = self.client.post(self.url, {**self.booking, "time": "19:00"})
        url = self.url + str(result.data["id"]) + "/"
        self.assertEqual(self.client.patch(url, self.slot).status_code, 400)
        self.assertEqual(self.client.get(url).data["time"], "19:00")

    def test_database_blocks_duplicate_slots(self):
        self.create_booking()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Reservation.objects.create(user=self.other, table=self.table, guests=1, **self.slot)

    def test_docs_and_home(self):
        self.client.force_authenticate(None)
        self.assertContains(self.client.get("/"), "Бронювання столика")
        self.assertContains(self.client.get("/api/docs/"), "SwaggerUIBundle")
        self.assertEqual(self.client.get("/api/schema/").status_code, 200)
