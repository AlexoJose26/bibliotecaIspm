from django.urls import path

from . import views


app_name = "notificacoes"

urlpatterns = [
    path(
        "",
        views.notificacao_lista,
        name="lista"
    ),

    path(
        "<int:pk>/marcar-lida/",
        views.notificacao_marcar_lida,
        name="marcar_lida"
    ),

    path(
        "marcar-todas-lidas/",
        views.notificacao_marcar_todas_lidas,
        name="marcar_todas_lidas"
    ),
    path(
    "actualizacoes/",
    views.notificacao_actualizacoes,
    name="actualizacoes",
),
]
