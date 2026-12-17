from django.urls import path
from . import views

urlpatterns = [
    path("emprestimos/<int:pk>/estado/", views.emprestimo_estado_atual, name="emprestimo_estado_atual"),
    path("emprestimos/", views.emprestimo_lista, name="emprestimo_lista"),
    path("emprestimos/novo/", views.emprestimo_criar, name="emprestimo_criar"),
    path("emprestimos/<int:pk>/", views.emprestimo_detalhe, name="emprestimo_detalhe"),
    path("emprestimos/<int:pk>/devolver/", views.emprestimo_devolver, name="emprestimo_devolver"),
    path("emprestimos/<int:pk>/ficha/", views.emprestimo_ficha, name="emprestimo_ficha"),
]
