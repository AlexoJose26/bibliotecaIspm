
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q, Count
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from catalogo.models import Livro
from notificacoes.services import (
    notificar_evento_reserva,
    notificar_funcionarios_novo_evento,
)

from .models import Reserva
from .forms import ReservaForm


# =========================================================
# CONSTANTES DOS PERFIS
# =========================================================

PERFIL_ADMINISTRADOR = 1
PERFIL_BIBLIOTECARIO = 2
PERFIL_DOCENTE = 3
PERFIL_ESTUDANTE = 4

PERFIS_GESTAO = (
    PERFIL_ADMINISTRADOR,
    PERFIL_BIBLIOTECARIO,
)

PERFIS_LEITORES = (
    PERFIL_DOCENTE,
    PERFIL_ESTUDANTE,
)

ESTADOS_VALIDOS = (
    "pendente",
    "atendida",
    "cancelada",
    "expirada",
)


# =========================================================
# FUNÇÕES DE PERMISSÃO
# =========================================================

def funcionario_required(user):
    return (
        user.is_authenticated
        and user.perfil_id in PERFIS_GESTAO
    )


def leitor_required(user):
    return (
        user.is_authenticated
        and user.perfil_id in PERFIS_LEITORES
    )


def verificar_acesso_reservas(user):
    if user.perfil_id not in (
        *PERFIS_GESTAO,
        *PERFIS_LEITORES,
    ):
        raise PermissionDenied


def reservas_do_utilizador(user):
    reservas = Reserva.objects.select_related(
        "leitor",
        "leitor__perfil",
        "leitor__curso",
        "livro",
    )

    if user.perfil_id in PERFIS_GESTAO:
        return reservas

    if user.perfil_id in PERFIS_LEITORES:
        return reservas.filter(leitor=user)

    raise PermissionDenied


def validar_dados_institucionais(user):
    if user.perfil_id == PERFIL_ESTUDANTE:
        if not user.numero_estudante:
            return (
                False,
                "O estudante deve possuir um número de estudante "
                "associado à sua conta."
            )

        if not user.curso_id:
            return (
                False,
                "O estudante deve possuir um curso associado "
                "à sua conta."
            )

    elif user.perfil_id == PERFIL_DOCENTE:
        if not user.numero_funcionario:
            return (
                False,
                "O docente deve possuir um número de funcionário "
                "associado à sua conta."
            )

    return True, ""


# =========================================================
# NOTIFICAÇÕES
# =========================================================

def notificar_equipa_nova_reserva(reserva):
    leitor = reserva.leitor
    livro = reserva.livro

    return notificar_funcionarios_novo_evento(
        titulo="Nova solicitação de reserva",
        descricao=(
            f"{leitor.nome_completo} submeteu uma solicitação "
            f"de reserva para o livro «{livro.titulo}»."
        ),
        mensagem=(
            f"Foi submetida uma nova solicitação de reserva "
            f"para o livro «{livro.titulo}»."
        ),
        evento="nova_reserva",
        referencia_tipo="reserva",
        referencia_id=reserva.pk,
        url_destino=f"/reservas/{reserva.pk}/",
        dados_evento={
            "reserva_id": reserva.pk,
            "livro_id": livro.pk,
            "livro_titulo": livro.titulo,
            "leitor_id": leitor.pk,
            "leitor_nome": leitor.nome_completo,
        },
    )


# =========================================================
# LISTAGEM DE RESERVAS
# =========================================================

@login_required
def reserva_lista(request):
    verificar_acesso_reservas(request.user)

    reservas_base = reservas_do_utilizador(request.user)
    reservas = reservas_base.order_by("-data_reserva")

    pesquisa = request.GET.get("pesquisa", "").strip()
    filtro = request.GET.get("estado", "").strip().lower()

    if pesquisa:
        reservas = reservas.filter(
            Q(leitor__nome_completo__icontains=pesquisa)
            | Q(leitor__nome_utilizador__icontains=pesquisa)
            | Q(livro__titulo__icontains=pesquisa)
            | Q(livro__isbn__icontains=pesquisa)
        )

    if filtro in ESTADOS_VALIDOS:
        reservas = reservas.filter(estado=filtro)
    else:
        filtro = ""

    totais = reservas_base.aggregate(
        total=Count("id_reserva"),
        pendentes=Count(
            "id_reserva",
            filter=Q(estado="pendente"),
        ),
        atendidas=Count(
            "id_reserva",
            filter=Q(estado="atendida"),
        ),
        canceladas=Count(
            "id_reserva",
            filter=Q(estado="cancelada"),
        ),
        expiradas=Count(
            "id_reserva",
            filter=Q(estado="expirada"),
        ),
    )

    perfil_id = request.user.perfil_id

    contexto = {
        "reservas": reservas,
        "pesquisa": pesquisa,
        "filtro": filtro,
        "total_reservas": totais["total"],
        "pendentes": totais["pendentes"],
        "atendidas": totais["atendidas"],
        "canceladas": totais["canceladas"],
        "expiradas": totais["expiradas"],
        "perfil_id": perfil_id,
        "eh_administrador": perfil_id == PERFIL_ADMINISTRADOR,
        "eh_bibliotecario": perfil_id == PERFIL_BIBLIOTECARIO,
        "eh_docente": perfil_id == PERFIL_DOCENTE,
        "eh_estudante": perfil_id == PERFIL_ESTUDANTE,
        "pode_gerir_reservas": perfil_id in PERFIS_GESTAO,
        "pode_criar_reservas": (
            perfil_id in (*PERFIS_GESTAO, *PERFIS_LEITORES)
        ),
    }

    return render(
        request,
        "reservas/reserva_lista.html",
        contexto,
    )


# =========================================================
# CRIAÇÃO DE RESERVAS
# =========================================================

@login_required
def reserva_criar(request):
    utilizador = request.user
    perfil_id = utilizador.perfil_id

    if perfil_id not in (*PERFIS_GESTAO, *PERFIS_LEITORES):
        raise PermissionDenied

    # -----------------------------------------------------
    # RESERVA CRIADA POR ESTUDANTE OU DOCENTE
    # -----------------------------------------------------

    if perfil_id in PERFIS_LEITORES:
        dados_validos, mensagem_erro = (
            validar_dados_institucionais(utilizador)
        )

        if not dados_validos:
            messages.error(request, mensagem_erro)
            return redirect("livro_lista")

        livros = Livro.objects.select_related(
            "categoria",
            "editora",
        ).order_by("titulo")

        if request.method == "POST":
            livro_id = request.POST.get("livro_id", "").strip()
            observacoes = request.POST.get(
                "observacoes",
                "",
            ).strip()

            if not livro_id:
                messages.error(
                    request,
                    "Seleccione o livro que pretende reservar.",
                )

                return render(
                    request,
                    "reservas/reserva_form.html",
                    {
                        "livros": livros,
                        "titulo_pagina": "Solicitar reserva",
                        "eh_estudante": perfil_id == PERFIL_ESTUDANTE,
                        "eh_docente": perfil_id == PERFIL_DOCENTE,
                        "pode_gerir_reservas": False,
                    },
                )

            try:
                livro_id = int(livro_id)
            except (TypeError, ValueError):
                messages.error(
                    request,
                    "O livro seleccionado é inválido.",
                )
                return redirect("reserva_criar")

            livro = get_object_or_404(Livro, pk=livro_id)

            if len(observacoes) > 255:
                messages.error(
                    request,
                    "As observações não podem ultrapassar 255 caracteres.",
                )
                return redirect("reserva_criar")

            if perfil_id == PERFIL_DOCENTE and not observacoes:
                messages.error(
                    request,
                    "O docente deve indicar a bibliografia ou "
                    "a finalidade académica desta solicitação.",
                )
                return redirect("reserva_criar")

            try:
                with transaction.atomic():
                    from usuarios.models import Utilizador

                    Utilizador.objects.select_for_update().get(
                        pk=utilizador.pk
                    )

                    reserva_existente = Reserva.objects.filter(
                        leitor=utilizador,
                        livro=livro,
                        estado="pendente",
                    ).exists()

                    if reserva_existente:
                        messages.warning(
                            request,
                            "Já existe uma reserva pendente "
                            "para este livro na sua conta.",
                        )
                        return redirect("reserva_lista")

                    reserva = Reserva.objects.create(
                        leitor=utilizador,
                        livro=livro,
                        estado="pendente",
                        observacoes=observacoes or None,
                    )

                    # Notificação ao leitor.
                    notificar_evento_reserva(
                        reserva,
                        "criada",
                    )

                    # Notificação ao administrador e bibliotecário.
                    notificar_equipa_nova_reserva(reserva)

                messages.success(
                    request,
                    "A sua reserva foi submetida com sucesso. "
                    "Aguarde a confirmação da Biblioteca.",
                )

                return redirect("reserva_lista")

            except IntegrityError:
                messages.warning(
                    request,
                    "Não foi possível registar a reserva. "
                    "Verifique se já existe uma solicitação "
                    "pendente para este livro.",
                )
                return redirect("reserva_lista")

        return render(
            request,
            "reservas/reserva_form.html",
            {
                "livros": livros,
                "titulo_pagina": "Solicitar reserva",
                "eh_estudante": perfil_id == PERFIL_ESTUDANTE,
                "eh_docente": perfil_id == PERFIL_DOCENTE,
                "pode_gerir_reservas": False,
            },
        )

    # -----------------------------------------------------
    # RESERVA CRIADA POR ADMINISTRADOR OU BIBLIOTECÁRIO
    # -----------------------------------------------------

    if request.method == "POST":
        form = ReservaForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():
                    reserva = form.save(commit=False)
                    reserva.estado = "pendente"
                    reserva.save()

                    # Notificar o leitor associado à reserva.
                    notificar_evento_reserva(
                        reserva,
                        "criada",
                    )

                messages.success(
                    request,
                    "Reserva registada com sucesso.",
                )

                return redirect(
                    "reserva_detalhe",
                    pk=reserva.pk,
                )

            except IntegrityError:
                messages.error(
                    request,
                    "Não foi possível registar a reserva. "
                    "Verifique se já existe uma reserva pendente "
                    "deste leitor para o livro seleccionado.",
                )
    else:
        form = ReservaForm()

    return render(
        request,
        "reservas/reserva_form.html",
        {
            "form": form,
            "titulo_pagina": "Registar reserva",
            "pode_gerir_reservas": True,
        },
    )


# =========================================================
# DETALHES DE UMA RESERVA
# =========================================================

@login_required
def reserva_detalhe(request, pk):
    verificar_acesso_reservas(request.user)

    reserva = get_object_or_404(
        reservas_do_utilizador(request.user),
        pk=pk,
    )

    perfil_id = request.user.perfil_id

    contexto = {
        "reserva": reserva,
        "perfil_id": perfil_id,
        "eh_administrador": perfil_id == PERFIL_ADMINISTRADOR,
        "eh_bibliotecario": perfil_id == PERFIL_BIBLIOTECARIO,
        "eh_docente": perfil_id == PERFIL_DOCENTE,
        "eh_estudante": perfil_id == PERFIL_ESTUDANTE,
        "pode_gerir_reservas": perfil_id in PERFIS_GESTAO,
        "pode_alterar_estado": (
            perfil_id in PERFIS_GESTAO
            and reserva.estado == "pendente"
        ),
        "pode_cancelar_reserva": (
            perfil_id in PERFIS_LEITORES
            and reserva.estado == "pendente"
        ),
    }

    return render(
        request,
        "reservas/reserva_detalhe.html",
        contexto,
    )


# =========================================================
# CANCELAMENTO DE RESERVAS PELOS LEITORES
# =========================================================

@login_required
@require_POST
@transaction.atomic
def reserva_cancelar(request, pk):
    utilizador = request.user

    if utilizador.perfil_id not in PERFIS_LEITORES:
        raise PermissionDenied

    reserva = get_object_or_404(
        Reserva.objects.select_for_update(),
        pk=pk,
        leitor=utilizador,
    )

    if reserva.estado != "pendente":
        messages.error(
            request,
            "Só é possível cancelar reservas que estejam pendentes.",
        )

        return redirect(
            "reserva_detalhe",
            pk=reserva.pk,
        )

    reserva.estado = "cancelada"
    reserva.save(update_fields=["estado"])

    # Notificar o leitor sobre o cancelamento.
    notificar_evento_reserva(
        reserva,
        "cancelada",
    )

    messages.success(
        request,
        "A sua reserva foi cancelada com sucesso.",
    )

    return redirect("reserva_lista")


# =========================================================
# ACTUALIZAÇÃO DO ESTADO DA RESERVA
# =========================================================

@login_required
@require_POST
@transaction.atomic
def reserva_atualizar_estado(request, pk):
    if not funcionario_required(request.user):
        raise PermissionDenied

    reserva = get_object_or_404(
        Reserva.objects.select_for_update(),
        pk=pk,
    )

    novo_estado = request.POST.get(
        "estado",
        "",
    ).strip().lower()

    transicoes = {
        "pendente": (
            "atendida",
            "cancelada",
            "expirada",
        ),
        "atendida": (),
        "cancelada": (),
        "expirada": (),
    }

    estados_permitidos = transicoes.get(
        reserva.estado,
        (),
    )

    if novo_estado not in estados_permitidos:
        messages.error(
            request,
            "Não é possível efectuar essa alteração de estado.",
        )

        return redirect(
            "reserva_detalhe",
            pk=reserva.pk,
        )

    reserva.estado = novo_estado
    reserva.save(update_fields=["estado"])

    # Notificar o leitor sobre a alteração.
    notificar_evento_reserva(
        reserva,
        novo_estado,
    )

    mensagens_estado = {
        "atendida": "Reserva marcada como atendida.",
        "cancelada": "Reserva cancelada com sucesso.",
        "expirada": "Reserva marcada como expirada.",
    }

    messages.success(
        request,
        mensagens_estado.get(
            novo_estado,
            "Estado actualizado com sucesso.",
        ),
    )

    return redirect(
        "reserva_detalhe",
        pk=reserva.pk,
    )
