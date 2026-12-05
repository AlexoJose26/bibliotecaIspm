
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [
   
    path("admin/", admin.site.urls),

    path("", include("core.urls")),


    path("usuarios/", include("usuarios.urls")),


    path("catalogo/", include("catalogo.urls")),
    path("circulacao/", include("circulacao.urls")),
    path("reservas/", include("reservas.urls")),
    path("multas/", include("multas.urls")),
    path("aquisicoes/", include("aquisicoes.urls")),
    path("notificacoes/", include("notificacoes.urls")),
    path("relatorios/", include("relatorios.urls")),
]



if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
