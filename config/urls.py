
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
    path("notificacoes/", include("notificacoes.urls")),
    path("reservas/", include("circulacao.reservas.urls")),
    path("multas/", include("circulacao.multas.urls")),
    path("aquisicoes/", include("catalogo.aquisicoes.urls")),
    path("relatorios/", include("core.relatorios.urls")),

]



if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
