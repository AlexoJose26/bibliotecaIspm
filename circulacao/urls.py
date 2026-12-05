from django.urls import path

from . import views


urlpatterns = [
    # ========================================================
    # EMPRÉSTIMOS
    # ========================================================
    path(
    "emprestimos/<int:pk>/estado/",
    views.emprestimo_estado_atual,
    name="emprestimo_estado_atual",
    ),
    path(
        "emprestimos/",
        views.emprestimo_lista,
        name="emprestimo_lista",
    ),
    path(
        "emprestimos/novo/",
        views.emprestimo_criar,
        name="emprestimo_criar",
    ),
    path(
        "emprestimos/<int:pk>/",
        views.emprestimo_detalhe,
        name="emprestimo_detalhe",
    ),
    path(
        "emprestimos/<int:pk>/devolver/",
        views.emprestimo_devolver,
        name="emprestimo_devolver",
    ),

    # ========================================================
    # SOLICITAÇÕES DE EMPRÉSTIMO
    # ========================================================

    path(
        "solicitar/<int:livro_id>/",
        views.solicitacao_emprestimo_criar,
        name="solicitacao_emprestimo_criar",
    ),
    path(
        "solicitacoes/",
        views.solicitacao_emprestimo_lista,
        name="solicitacao_emprestimo_lista",
    ),
    path(
        "solicitacoes/<int:pk>/",
        views.solicitacao_emprestimo_detalhe,
        name="solicitacao_emprestimo_detalhe",
    ),
    path(
        "solicitacoes/<int:pk>/aprovar/",
        views.solicitacao_emprestimo_aprovar,
        name="solicitacao_emprestimo_aprovar",
    ),
    path(
        "solicitacoes/<int:pk>/rejeitar/",
        views.solicitacao_emprestimo_rejeitar,
        name="solicitacao_emprestimo_rejeitar",
    ),
    path(
        "solicitacoes/<int:pk>/cancelar/",
        views.solicitacao_emprestimo_cancelar,
        name="solicitacao_emprestimo_cancelar",
    ),
    path(
        "solicitacoes/<int:pk>/confirmar-entrega/",
        views.solicitacao_emprestimo_confirmar_entrega,
        name="solicitacao_emprestimo_confirmar_entrega",
    ),

    # ========================================================
    # LEITURAS PRESENCIAIS
    # ========================================================

    path(
        "leituras/",
        views.leitura_lista,
        name="leitura_lista",
    ),
    path(
        "leituras/nova/",
        views.leitura_criar,
        name="leitura_criar",
    ),
    path(
        "leituras/<int:pk>/",
        views.leitura_detalhe,
        name="leitura_detalhe",
    ),
    path(
        "leituras/<int:pk>/terminar/",
        views.leitura_terminar,
        name="leitura_terminar",
    ),
    path(
    "solicitacoes/referencia/<str:referencia>/ficha/",
    views.solicitacao_emprestimo_ficha,
    name="solicitacao_emprestimo_ficha",
),
path(
    "emprestimos/<int:pk>/ficha/",
    views.emprestimo_ficha,
    name="emprestimo_ficha",
),
]
