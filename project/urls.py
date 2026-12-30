from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("categories/", views.CategoryList.as_view(), name="categories"),
    path("dishes/", views.DishList.as_view(), name="dishes"),
    path("dishes/<int:pk>/", views.DishDetail.as_view(), name="dish-detail"),
    path("tables/", views.TableList.as_view(), name="tables"),
    path("reservations/", views.ReservationList.as_view(), name="reservations"),
    path("reservations/<int:pk>/", views.ReservationDetail.as_view(), name="reservation-detail"),
]
