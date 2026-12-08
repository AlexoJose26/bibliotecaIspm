
from django.urls import Resolver404, resolve

from .models import Notificacao


ROTAS_SEM_NOTIFICACOES = {
    "login",
    "registo",
}


def notificacoes_nao_lidas(request):
    """
    Disponibiliza o contador e as sete notificações mais recentes
    do utilizador autenticado.
    """

    if not request.user.is_authenticated:
        return {
            "notificacoes_nao_lidas": 0,
            "notificacoes_recentes": [],
        }

    # Evita consultas em páginas que não precisam do painel.
    try:
        nome_rota = resolve(request.path_info).url_name
    except Resolver404:
        nome_rota = None

    if nome_rota in ROTAS_SEM_NOTIFICACOES:
        return {
            "notificacoes_nao_lidas": 0,
            "notificacoes_recentes": [],
        }

    utilizador_id = request.user.pk

    quantidade = (
        Notificacao.objects
        .filter(
            utilizador_id=utilizador_id,
            lida=False,
        )
        .count()
    )

    recentes = list(
        Notificacao.objects
        .filter(utilizador_id=utilizador_id)
        .select_related("complemento")
        .order_by("-data_envio")[:7]
    )

    return {
        "notificacoes_nao_lidas": quantidade,
        "notificacoes_recentes": recentes,
    }
