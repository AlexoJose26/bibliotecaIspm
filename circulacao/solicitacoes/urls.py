from django.urls import path
from . import views

urlpatterns = [
    path("solicitar/<int:livro_id>/", views.solicitacao_emprestimo_criar, name="solicitacao_emprestimo_criar"),
    path("solicitacoes/", views.solicitacao_emprestimo_lista, name="solicitacao_emprestimo_lista"),
    path("solicitacoes/referencia/<str:referencia>/ficha/", views.solicitacao_emprestimo_ficha, name="solicitacao_emprestimo_ficha"),
    path("solicitacoes/<int:pk>/", views.solicitacao_emprestimo_detalhe, name="solicitacao_emprestimo_detalhe"),
    path("solicitacoes/<int:pk>/aprovar/", views.solicitacao_emprestimo_aprovar, name="solicitacao_emprestimo_aprovar"),
    path("solicitacoes/<int:pk>/rejeitar/", views.solicitacao_emprestimo_rejeitar, name="solicitacao_emprestimo_rejeitar"),
    path("solicitacoes/<int:pk>/cancelar/", views.solicitacao_emprestimo_cancelar, name="solicitacao_emprestimo_cancelar"),
    path("solicitacoes/<int:pk>/confirmar-entrega/", views.solicitacao_emprestimo_confirmar_entrega, name="solicitacao_emprestimo_confirmar_entrega"),
]
