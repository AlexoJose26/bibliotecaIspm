from django.urls import include, path

urlpatterns = [
    path("", include("circulacao.emprestimos.urls")),
    path("", include("circulacao.solicitacoes.urls")),
    path("", include("circulacao.leituras.urls")),
]
