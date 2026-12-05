from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.template.loader import render_to_string

from .forms import NotificacaoFiltroForm
from .models import Notificacao


def _pedido_ajax(request):
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _contar_nao_lidas(utilizador):
    return Notificacao.objects.filter(
        utilizador_id=utilizador.pk,
        lida=False
    ).count()


@login_required
def notificacao_lista(request):
    """
    Apresenta apenas as notificações do utilizador autenticado.
    """

    notificacoes = Notificacao.objects.filter(
        utilizador_id=request.user.pk
    )

    formulario = NotificacaoFiltroForm(request.GET or None)

    if formulario.is_valid():
        tipo = formulario.cleaned_data.get("tipo")
        estado = formulario.cleaned_data.get("estado")
        pesquisa = formulario.cleaned_data.get("pesquisa")

        if tipo:
            notificacoes = notificacoes.filter(tipo=tipo)

        if estado == "nao_lidas":
            notificacoes = notificacoes.filter(lida=False)

        elif estado == "lidas":
            notificacoes = notificacoes.filter(lida=True)

        if pesquisa:
            notificacoes = notificacoes.filter(
                Q(mensagem__icontains=pesquisa)
            )

    total_notificacoes = Notificacao.objects.filter(
        utilizador_id=request.user.pk
    ).count()

    nao_lidas = _contar_nao_lidas(request.user)
    lidas = total_notificacoes - nao_lidas

    paginator = Paginator(notificacoes, 15)
    notificacoes_pagina = paginator.get_page(
        request.GET.get("page")
    )

    contexto = {
        "titulo": "Notificações",
        "notificacoes": notificacoes_pagina,
        "formulario": formulario,
        "total_notificacoes": total_notificacoes,
        "nao_lidas": nao_lidas,
        "lidas": lidas,
    }

    return render(
        request,
        "notificacoes/notificacao_lista.html",
        contexto
    )


@login_required
@require_POST
def notificacao_marcar_lida(request, pk):
    """
    Marca uma notificação individual como lida.
    Suporta pedidos normais e AJAX.
    """

    notificacao = get_object_or_404(
        Notificacao,
        pk=pk,
        utilizador_id=request.user.pk
    )

    if not notificacao.lida:
        notificacao.lida = True
        notificacao.save(update_fields=["lida"])

    quantidade = _contar_nao_lidas(request.user)

    if _pedido_ajax(request):
        return JsonResponse({
            "success": True,
            "nao_lidas": quantidade,
            "notificacao_id": notificacao.pk,
        })

    messages.success(
        request,
        "Notificação marcada como lida."
    )

    return redirect("notificacoes:lista")


@login_required
@require_POST
def notificacao_marcar_todas_lidas(request):
    """
    Marca todas as notificações do utilizador como lidas.
    Suporta pedidos normais e AJAX.
    """

    quantidade = Notificacao.objects.filter(
        utilizador_id=request.user.pk,
        lida=False
    ).update(lida=True)

    if _pedido_ajax(request):
        return JsonResponse({
            "success": True,
            "marcadas": quantidade,
            "nao_lidas": 0,
        })

    if quantidade:
        messages.success(
            request,
            f"{quantidade} notificação(ões) marcada(s) como lida(s)."
        )
    else:
        messages.info(
            request,
            "Não existem notificações por ler."
        )

    return redirect("notificacoes:lista")

# =========================================================
# ACTUALIZACOES AUTOMATICAS DO SINO DE NOTIFICACOES
# =========================================================

@login_required
def notificacao_actualizacoes(request):
    """
    Devolve o conteúdo actualizado do modal de notificações
    e a quantidade de notificações ainda não lidas.
    """

    notificacoes = Notificacao.objects.filter(
        utilizador=request.user
    )

    quantidade = notificacoes.filter(
        lida=False
    ).count()

    html = render_to_string(
        "notificacoes/partials/notificacoes_modal.html",
        {},
        request=request,
    )

    return JsonResponse({
        "success": True,
        "nao_lidas": quantidade,
        "html": html,
    })
