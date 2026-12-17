
from django.urls import path

from . import views


urlpatterns = [
    path(
        "",
        views.pedido_lista,
        name="pedido_lista",
    ),
    path(
        "novo/",
        views.pedido_criar,
        name="pedido_criar",
    ),
    path(
        "<int:pk>/",
        views.pedido_detalhe,
        name="pedido_detalhe",
    ),
    path(
        "<int:pk>/aprovar/",
        views.pedido_aprovar,
        name="pedido_aprovar",
    ),
    path(
        "<int:pk>/recusar/",
        views.pedido_recusar,
        name="pedido_recusar",
    ),
    path(
        "<int:pk>/adquirido/",
        views.pedido_marcar_adquirido,
        name="pedido_marcar_adquirido",
    ),
]
