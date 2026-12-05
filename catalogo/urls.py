from django.urls import path
from . import views

urlpatterns = [

    # Catálogo
    path(
        "",
        views.livro_lista,
        name="livro_lista"
    ),

    # Registo de livros
    path(
        "livros/novo/",
        views.livro_criar,
        name="livro_criar"
    ),

    # Detalhes de um livro
    path(
        "livros/<int:pk>/",
        views.livro_detalhe,
        name="livro_detalhe"
    ),

    # Edição de livros
    path(
        "livros/<int:pk>/editar/",
        views.livro_editar,
        name="livro_editar"
    ),

    # Solicitação de reserva
    path(
        "livros/<int:pk>/reservar/",
        views.reserva_solicitar,
        name="reserva_solicitar"
    ),
    path(
    "livros/<int:pk>/exemplares/novo/",
    views.exemplar_criar,
    name="exemplar_criar"
),
]
