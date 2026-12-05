from django.urls import path

from . import views


urlpatterns = [

    # AUTENTICAÇÃO
    path(
        "login/",
        views.EntrarView.as_view(),
        name="login",
    ),

    path(
        "registo/",
        views.registo,
        name="registo",
    ),

    path(
        "logout/",
        views.terminar_sessao,
        name="logout",
    ),

    # PERFIL PESSOAL
    path(
        "perfil/",
        views.perfil,
        name="perfil",
    ),

    path(
        "perfil/editar/",
        views.editar_perfil,
        name="editar_perfil",
    ),

    # GESTÃO DE UTILIZADORES
    path(
        "lista/",
        views.lista_utilizadores,
        name="lista_utilizadores",
    ),

    path(
        "novo/",
        views.criar_utilizador,
        name="criar_utilizador",
    ),

    path(
        "<int:pk>/",
        views.detalhe_utilizador,
        name="detalhe_utilizador",
    ),

    path(
        "<int:pk>/editar/",
        views.editar_utilizador,
        name="editar_utilizador",
    ),
]
