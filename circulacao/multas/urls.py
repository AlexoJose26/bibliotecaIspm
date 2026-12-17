
from django.urls import path
from . import views

urlpatterns = [
    # Gestão de multas
    path("", views.multa_lista, name="multa_lista"),
    path("nova/", views.multa_criar, name="multa_criar"),
    path("<int:pk>/", views.multa_detalhe, name="multa_detalhe"),
    path(
        "<int:pk>/pagar/",
        views.multa_pagar,
        name="multa_pagar",
    ),
    path(
        "<int:pk>/anular/",
        views.multa_anular,
        name="multa_anular",
    ),

  
    path(
        "<int:pk>/submeter-pagamento/",
        views.multa_submeter_pagamento,
        name="multa_submeter_pagamento",
    ),

    # Área de validação dos funcionários
    path(
        "pagamentos/",
        views.pagamentos_lista,
        name="pagamentos_lista",
    ),
    path(
        "pagamentos/<int:pk>/",
        views.pagamento_detalhe,
        name="pagamento_detalhe",
    ),
    path(
        "pagamentos/<int:pk>/comprovativo/",
        views.pagamento_comprovativo,
        name="pagamento_comprovativo",
    ),
    path(
        "pagamentos/<int:pk>/confirmar/",
        views.pagamento_confirmar,
        name="pagamento_confirmar",
    ),
    path(
        "pagamentos/<int:pk>/rejeitar/",
        views.pagamento_rejeitar,
        name="pagamento_rejeitar",
    ),
]
