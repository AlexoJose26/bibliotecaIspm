
from django.urls import path

from . import views


app_name = "relatorios"


urlpatterns = [
    # Central de relatórios
    path(
        "",
        views.relatorio_dashboard,
        name="dashboard",
    ),

    # Relatórios específicos
    path(
        "emprestimos/",
        views.relatorio_emprestimos,
        name="emprestimos",
    ),
    path(
        "catalogo/",
        views.relatorio_catalogo,
        name="catalogo",
    ),
    path(
        "utilizadores/",
        views.relatorio_utilizadores,
        name="utilizadores",
    ),
    path(
        "reservas/",
        views.relatorio_reservas,
        name="reservas",
    ),
    path(
        "multas/",
        views.relatorio_multas,
        name="multas",
    ),
    path(
        "aquisicoes/",
        views.relatorio_aquisicoes,
        name="aquisicoes",
    ),
    path(
        "leituras/",
        views.relatorio_leituras,
        name="leituras",
    ),
    path(
        "solicitacoes/",
        views.relatorio_solicitacoes,
        name="solicitacoes",
    ),

    # Exportações
    path(
        "exportar/<str:tipo>/excel/",
        views.exportar_excel,
        name="exportar_excel",
    ),
    path(
        "exportar/<str:tipo>/pdf/",
        views.exportar_pdf,
        name="exportar_pdf",
    ),
]
