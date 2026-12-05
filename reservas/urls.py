from django.urls import path
from . import views

urlpatterns = [
    path("", views.reserva_lista, name="reserva_lista"),

    path("criar/", views.reserva_criar, name="reserva_criar"),

    path(
        "<int:pk>/",
        views.reserva_detalhe,
        name="reserva_detalhe",
    ),

    path(
        "<int:pk>/cancelar/",
        views.reserva_cancelar,
        name="reserva_cancelar",
    ),

    path(
        "<int:pk>/estado/",
        views.reserva_atualizar_estado,
        name="reserva_atualizar_estado",
    ),
]
