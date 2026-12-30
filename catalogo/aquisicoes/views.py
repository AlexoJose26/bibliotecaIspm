
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render

from notificacoes.models import Notificacao
from notificacoes.services import (
    criar_notificacao,
    notificar_funcionarios_novo_evento,
)

from .forms import PedidoAquisicaoForm
from .models import PedidoAquisicao


# ============================================================
# PERMISSÕES
# ============================================================

def funcionario_required(view_func):
    """Permite a gestão apenas a administradores e bibliotecários."""

    return login_required(
        user_passes_test(
            lambda user: (
                user.is_authenticated
                and user.is_staff
                and user.perfil_id in (1, 2)
            ),
            login_url="login",
        )(view_func)
    )


# ============================================================
# NOTIFICAÇÕES
# ============================================================

def utilizador_pode_gerir_aquisicoes(user):
    """Só administradores e bibliotecários podem gerir pedidos."""

    return (
        user.is_authenticated
        and user.is_staff
        and user.perfil_id in (1, 2)
    )


def utilizador_pode_submeter_aquisicoes(user):
    """Só docentes e estudantes podem submeter pedidos."""

    return (
        user.is_authenticated
        and user.perfil_id in (3, 4)
    )


def utilizador_pode_aceder_a_aquisicoes(user):
    """Acesso reservado à equipa e à comunidade académica."""

    return (
        utilizador_pode_gerir_aquisicoes(user)
        or utilizador_pode_submeter_aquisicoes(user)
    )


def notificar_equipa_novo_pedido_aquisicao(pedido):
    utilizador = pedido.utilizador

    return notificar_funcionarios_novo_evento(
        titulo="Novo pedido de aquisição",
        descricao=(
            f"{utilizador.nome_completo} submeteu um pedido "
            f"de aquisição do livro «{pedido.titulo}»."
        ),
        mensagem=(
            f"Foi submetido um novo pedido de aquisição "
            f"para o livro «{pedido.titulo}»."
        ),
        evento="novo_pedido_aquisicao",
        referencia_tipo="pedido_aquisicao",
        referencia_id=pedido.pk,
        url_destino=f"/aquisicoes/{pedido.pk}/",
        dados_evento={
            "pedido_id": pedido.pk,
            "titulo": pedido.titulo,
            "autor": pedido.autor,
            "utilizador_id": utilizador.pk,
            "utilizador_nome": utilizador.nome_completo,
        },
    )


def notificar_estado_pedido_aquisicao(pedido, evento):
    """
    Notifica o utilizador quando a equipa altera o estado
    de um pedido de aquisição.
    """

    configuracoes = {
        "aprovado": {
            "titulo": "Pedido de aquisição aprovado",
            "mensagem": (
                "O seu pedido de aquisição foi aprovado "
                "pela Biblioteca ISPM."
            ),
            "descricao": (
                "A Biblioteca aprovou o seu pedido. "
                "O processo de aquisição poderá prosseguir."
            ),
        },
        "recusado": {
            "titulo": "Pedido de aquisição recusado",
            "mensagem": (
                "O seu pedido de aquisição não foi aprovado."
            ),
            "descricao": (
                "A Biblioteca analisou o seu pedido e decidiu "
                "não avançar com a aquisição."
            ),
        },
        "adquirido": {
            "titulo": "Livro adquirido pela Biblioteca",
            "mensagem": (
                "O livro solicitado já foi adquirido "
                "pela Biblioteca ISPM."
            ),
            "descricao": (
                "O pedido foi concluído e o livro foi marcado "
                "como adquirido pela Biblioteca."
            ),
        },
    }

    configuracao = configuracoes.get(evento)

    if not configuracao:
        raise ValueError(
            f"Evento de aquisição desconhecido: {evento}"
        )

    return criar_notificacao(
        utilizador=pedido.utilizador,
        tipo=Notificacao.Tipo.GERAL,
        titulo=configuracao["titulo"],
        descricao=configuracao["descricao"],
        mensagem=configuracao["mensagem"],
        evento=f"pedido_aquisicao_{evento}",
        referencia_tipo="pedido_aquisicao",
        referencia_id=pedido.pk,
        url_destino=f"/aquisicoes/{pedido.pk}/",
        chave_evento=f"pedido_aquisicao:{pedido.pk}:{evento}",
        dados_evento={
            "pedido_id": pedido.pk,
            "titulo": pedido.titulo,
            "autor": pedido.autor,
            "estado": evento,
        },
    )


# ============================================================
# CONSULTAS AUXILIARES
# ============================================================

def pedidos_base(request):
    """A equipa consulta todos; os restantes apenas os seus."""

    pedidos = PedidoAquisicao.objects.all()

    if not utilizador_pode_gerir_aquisicoes(request.user):
        pedidos = pedidos.filter(
            utilizador=request.user
        )

    return pedidos


def pedidos_total(request):
    return pedidos_base(request).count()


def pedidos_estado(request, estado):
    return pedidos_base(request).filter(
        estado=estado
    ).count()


# ============================================================
# LISTAGEM DE PEDIDOS
# ============================================================

@login_required
def pedido_lista(request):
    if not utilizador_pode_aceder_a_aquisicoes(request.user):
        messages.error(
            request,
            "Não tem autorização para aceder aos pedidos de aquisição.",
        )
        return redirect("pagina_inicial")

    pode_gerir = utilizador_pode_gerir_aquisicoes(request.user)

    pedidos = PedidoAquisicao.objects.select_related(
        "utilizador",
        "curso",
    )

    if not pode_gerir:
        pedidos = pedidos.filter(
            utilizador=request.user
        )

    pesquisa = request.GET.get("q", "").strip()
    filtro = request.GET.get("estado", "").strip()

    if pesquisa:
        pedidos = pedidos.filter(
            Q(titulo__icontains=pesquisa)
            | Q(autor__icontains=pesquisa)
            | Q(justificacao__icontains=pesquisa)
            | Q(utilizador__nome_completo__icontains=pesquisa)
            | Q(utilizador__nome_utilizador__icontains=pesquisa)
            | Q(curso__nome__icontains=pesquisa)
            | Q(id_pedido__icontains=pesquisa)
        )

    estados_validos = {
        "pendente",
        "aprovado",
        "recusado",
        "adquirido",
    }

    if filtro in estados_validos:
        pedidos = pedidos.filter(
            estado=filtro
        )
    else:
        filtro = ""

    contadores = {
        "total": pedidos_total(request),
        "pendentes": pedidos_estado(request, "pendente"),
        "aprovados": pedidos_estado(request, "aprovado"),
        "adquiridos": pedidos_estado(request, "adquirido"),
        "recusados": pedidos_estado(request, "recusado"),
    }

    paginator = Paginator(
        pedidos.order_by("-data_pedido"),
        10,
    )

    pagina = paginator.get_page(
        request.GET.get("page")
    )

    return render(
        request,
        "aquisicoes/pedido_lista.html",
        {
            "pedidos": pagina,
            "pagina": pagina,
            "pesquisa": pesquisa,
            "filtro": filtro,
            "contadores": contadores,
            "pode_gerir": pode_gerir,
        },
    )


# ============================================================
# CRIAR PEDIDO DE AQUISIÇÃO
# ============================================================

@login_required
def pedido_criar(request):

    if not utilizador_pode_submeter_aquisicoes(request.user):
        messages.error(
            request,
            "Apenas estudantes e docentes podem submeter pedidos de aquisição.",
        )
        return redirect("pedido_lista")

    if request.method == "POST":
        form = PedidoAquisicaoForm(
            request.POST,
            user=request.user,
        )

        if form.is_valid():
            with transaction.atomic():
                pedido = form.save(commit=False)

                pedido.utilizador = request.user
                pedido.estado = PedidoAquisicao.Estado.PENDENTE

                pedido.save()

                notificar_equipa_novo_pedido_aquisicao(pedido)

            messages.success(
                request,
                "O pedido de aquisição foi registado com sucesso.",
            )

            return redirect(
                "pedido_detalhe",
                pk=pedido.pk,
            )

    else:
        form = PedidoAquisicaoForm(
            user=request.user,
        )

    return render(
        request,
        "aquisicoes/pedido_form.html",
        {
            "form": form,
            "titulo_pagina": "Novo pedido de aquisição",
            "botao_texto": "Submeter pedido",
            "is_docente": request.user.perfil_id == 3,
        },
    )


# ============================================================
# DETALHES DO PEDIDO
# ============================================================

@login_required
def pedido_detalhe(request, pk):

    pedido = get_object_or_404(
        PedidoAquisicao.objects.select_related(
            "utilizador",
            "curso",
        ),
        pk=pk,
    )

    pode_gerir = utilizador_pode_gerir_aquisicoes(request.user)

    if not utilizador_pode_aceder_a_aquisicoes(request.user):
        messages.error(
            request,
            "Não tem autorização para consultar pedidos de aquisição.",
        )
        return redirect("pagina_inicial")

    if (
        not pode_gerir
        and pedido.utilizador_id != request.user.pk
    ):
        messages.error(
            request,
            "Não tem autorização para consultar este pedido.",
        )

        return redirect("pedido_lista")

    return render(
        request,
        "aquisicoes/pedido_detalhe.html",
        {
            "pedido": pedido,
            "pode_gerir": pode_gerir,
        },
    )


# ============================================================
# APROVAR PEDIDO
# ============================================================

@funcionario_required
def pedido_aprovar(request, pk):

    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    with transaction.atomic():
        pedido = get_object_or_404(
            PedidoAquisicao.objects.select_for_update(),
            pk=pk,
        )

        if pedido.estado == PedidoAquisicao.Estado.PENDENTE:
            pedido.estado = PedidoAquisicao.Estado.APROVADO

            pedido.save(
                update_fields=["estado"]
            )

            notificar_estado_pedido_aquisicao(
                pedido,
                "aprovado",
            )

            messages.success(
                request,
                "Pedido aprovado com sucesso.",
            )

        else:
            messages.warning(
                request,
                "Apenas pedidos pendentes podem ser aprovados.",
            )

    return redirect(
        "pedido_detalhe",
        pk=pk,
    )


# ============================================================
# RECUSAR PEDIDO
# ============================================================

@funcionario_required
def pedido_recusar(request, pk):

    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    with transaction.atomic():
        pedido = get_object_or_404(
            PedidoAquisicao.objects.select_for_update(),
            pk=pk,
        )

        if pedido.estado == PedidoAquisicao.Estado.PENDENTE:
            pedido.estado = PedidoAquisicao.Estado.RECUSADO

            pedido.save(
                update_fields=["estado"]
            )

            notificar_estado_pedido_aquisicao(
                pedido,
                "recusado",
            )

            messages.success(
                request,
                "Pedido recusado.",
            )

        else:
            messages.warning(
                request,
                "Apenas pedidos pendentes podem ser recusados.",
            )

    return redirect(
        "pedido_detalhe",
        pk=pk,
    )


# ============================================================
# MARCAR PEDIDO COMO ADQUIRIDO
# ============================================================

@funcionario_required
def pedido_marcar_adquirido(request, pk):

    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    with transaction.atomic():
        pedido = get_object_or_404(
            PedidoAquisicao.objects.select_for_update(),
            pk=pk,
        )

        if pedido.estado == PedidoAquisicao.Estado.APROVADO:
            pedido.estado = PedidoAquisicao.Estado.ADQUIRIDO

            pedido.save(
                update_fields=["estado"]
            )

            notificar_estado_pedido_aquisicao(
                pedido,
                "adquirido",
            )

            messages.success(
                request,
                "Pedido actualizado: livro adquirido.",
            )

        else:
            messages.warning(
                request,
                "Apenas pedidos aprovados podem ser marcados como adquiridos.",
            )

    return redirect(
        "pedido_detalhe",
        pk=pk,
    )
