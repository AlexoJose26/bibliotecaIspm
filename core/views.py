
import hashlib
import json
import logging

from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_GET

from usuarios.models import Utilizador, Curso
from catalogo.models import Livro, Exemplar

from circulacao.models import (
    Emprestimo,
    LeituraPresencial,
    SolicitacaoEmprestimo,
)

from circulacao.reservas.models import Reserva
from circulacao.multas.models import Multa
from catalogo.aquisicoes.models import PedidoAquisicao
from notificacoes.models import Notificacao
from core.services.google_books import pesquisar_livros_google


logger = logging.getLogger(__name__)




# ======================================================
# PÁGINA INICIAL
# ======================================================

def pagina_inicial(request):
    return render(
        request,
        "core/home.html",
    )


# ======================================================
# DASHBOARD ADMINISTRATIVO
# ======================================================

@login_required
def dashboard(request):

    utilizador = request.user

    if utilizador.perfil_id not in (1, 2):
        messages.error(
            request,
            "Não tem autorização para aceder ao painel administrativo."
        )
        return redirect("pagina_inicial")

    hoje = timezone.localdate()

    total_livros = Livro.objects.count()
    total_exemplares = Exemplar.objects.count()
    total_leitores = Utilizador.objects.count()

    emprestimos_ativos = Emprestimo.objects.filter(
        data_devolucao__isnull=True
    ).count()

    emprestimos_atrasados = (
        Emprestimo.objects
        .filter(
            data_devolucao__isnull=True,
            data_prevista__lt=hoje,
        )
        .select_related(
            "leitor",
            "exemplar",
            "exemplar__livro",
            "funcionario",
            "multa",
        )
        .order_by("data_prevista")
    )

    total_emprestimos_atrasados = emprestimos_atrasados.count()

    ultimos_emprestimos = (
        Emprestimo.objects
        .select_related(
            "leitor",
            "exemplar",
            "exemplar__livro",
            "funcionario",
            "multa",
        )
        .order_by("-data_emprestimo")[:6]
    )

    total_reservas = Reserva.objects.count()

    reservas_pendentes = Reserva.objects.filter(
        estado="pendente"
    ).count()

    ultimas_reservas = (
        Reserva.objects
        .select_related("leitor", "livro")
        .order_by("-data_reserva")[:6]
    )

    total_solicitacoes = SolicitacaoEmprestimo.objects.count()

    solicitacoes_pendentes = SolicitacaoEmprestimo.objects.filter(
        estado="pendente"
    ).count()

    solicitacoes_aprovadas = SolicitacaoEmprestimo.objects.filter(
        estado="aprovada"
    ).count()

    ultimas_solicitacoes = (
        SolicitacaoEmprestimo.objects
        .select_related(
            "leitor",
            "exemplar",
            "exemplar__livro",
            "funcionario",
        )
        .order_by("-data_solicitacao")[:6]
    )

    total_multas = Multa.objects.count()

    multas_pendentes = Multa.objects.filter(
        estado="pendente"
    ).count()

    total_pedidos = PedidoAquisicao.objects.count()
    total_leituras = LeituraPresencial.objects.count()

    notificacoes_nao_lidas = Notificacao.objects.filter(
        utilizador=utilizador,
        lida=False,
    ).count()

    contexto = {
        "total_livros": total_livros,
        "total_exemplares": total_exemplares,
        "total_leitores": total_leitores,

        "emprestimos_ativos": emprestimos_ativos,
        "emprestimos_atrasados": emprestimos_atrasados[:10],
        "total_emprestimos_atrasados": total_emprestimos_atrasados,
        "ultimos_emprestimos": ultimos_emprestimos,

        "total_reservas": total_reservas,
        "reservas_pendentes": reservas_pendentes,
        "ultimas_reservas": ultimas_reservas,

        "total_solicitacoes": total_solicitacoes,
        "solicitacoes_pendentes": solicitacoes_pendentes,
        "solicitacoes_aprovadas": solicitacoes_aprovadas,
        "ultimas_solicitacoes": ultimas_solicitacoes,

        "total_multas": total_multas,
        "multas_pendentes": multas_pendentes,

        "total_pedidos": total_pedidos,
        "total_leituras": total_leituras,
        "notificacoes_nao_lidas": notificacoes_nao_lidas,
    }

    return render(
        request,
        "core/dashboard.html",
        contexto,
    )


# ======================================================
# BIBLIOTECA DIGITAL
# ======================================================

def livros_digitais(request):

    cursos = (
        Curso.objects
        .all()
        .order_by("nome")
    )

    return render(
        request,
        "catalogo/livros_digitais.html",
        {
            "cursos": cursos,
        },
    )


# ======================================================


# ======================================================
# PESQUISA NA BIBLIOTECA DIGITAL
# ======================================================

@require_GET
def pesquisar_livros_digitais(request):
    """Encaminha a pesquisa para o servi?o Google Books."""

    curso_id = request.GET.get("curso", "").strip()

    if curso_id:
        curso = Curso.objects.filter(pk=curso_id).first()

        if curso is None:
            return JsonResponse(
                {
                    "success": False,
                    "error": "O curso selecionado n?o foi encontrado.",
                    "items": [],
                    "totalItems": 0,
                },
                status=400,
            )

        parametros = request.GET.copy()
        pesquisa = parametros.get("q", "").strip()

        if curso.nome.casefold() not in pesquisa.casefold():
            pesquisa = f'"{curso.nome}" {pesquisa}'.strip()

        parametros["q"] = pesquisa[:150]
        request.GET = parametros

    return pesquisar_livros_google(request)
