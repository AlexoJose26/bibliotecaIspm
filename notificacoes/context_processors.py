from .models import Notificacao


def notificacoes_nao_lidas(request):
    """
    Disponibiliza o contador e as notificações recentes
    do utilizador autenticado em todas as templates.
    """

    if not request.user.is_authenticated:
        return {
            "notificacoes_nao_lidas": 0,
            "notificacoes_recentes": [],
        }

    utilizador_id = request.user.pk

    notificacoes = (
        Notificacao.objects
        .filter(utilizador_id=utilizador_id)
        .select_related("complemento")
        .order_by("-data_envio")
    )

    quantidade = notificacoes.filter(lida=False).count()

    return {
        "notificacoes_nao_lidas": quantidade,
        "notificacoes_recentes": notificacoes[:7],
    }
