
from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.urls import reverse


class AutenticacaoPortalMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

        login_url = settings.LOGIN_URL

        if login_url.startswith("/"):
            self.login_path = login_url
        else:
            self.login_path = reverse(login_url)

        self.registration_path = reverse("registo")

    def __call__(self, request):

        caminho = request.path_info

        caminhos_publicos = [
            settings.STATIC_URL,
            settings.MEDIA_URL,
        ]

        recurso_publico = any(
            caminho.startswith(prefixo)
            for prefixo in caminhos_publicos
            if prefixo
        )

        pagina_login = caminho == self.login_path

        pagina_registo = caminho == self.registration_path

        login_admin = caminho == "/admin/login/"

        if (
            not request.user.is_authenticated
            and not recurso_publico
            and not pagina_login
            and not pagina_registo
            and not login_admin
        ):
            return redirect_to_login(
                request.get_full_path(),
                login_url=self.login_path
            )

        return self.get_response(request)
