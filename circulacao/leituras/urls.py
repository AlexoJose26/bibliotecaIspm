from django.urls import path
from . import views

urlpatterns = [
    path("leituras/", views.leitura_lista, name="leitura_lista"),
    path("leituras/nova/", views.leitura_criar, name="leitura_criar"),
    path("leituras/<int:pk>/", views.leitura_detalhe, name="leitura_detalhe"),
    path("leituras/<int:pk>/terminar/", views.leitura_terminar, name="leitura_terminar"),
]
