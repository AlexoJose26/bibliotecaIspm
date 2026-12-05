
from django.urls import path
from . import views

urlpatterns = [
    path(
        "",
        views.pagina_inicial,
        name="pagina_inicial",
    ),

    path(
        "dashboard/",
        views.dashboard,
        name="dashboard",
    ),

    path(
        "livros-digitais/",
        views.livros_digitais,
        name="livros_digitais",
    ),

    path(
        "livros-digitais/pesquisar/",
        views.pesquisar_livros_digitais,
        name="pesquisar_livros_digitais",
    ),
]
