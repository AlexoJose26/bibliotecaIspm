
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

from reservas.models import Reserva
from multas.models import Multa
from aquisicoes.models import PedidoAquisicao
from notificacoes.models import Notificacao


logger = logging.getLogger(__name__)


# ======================================================
# GOOGLE BOOKS API
# ======================================================

GOOGLE_BOOKS_API = "https://www.googleapis.com/books/v1/volumes"

GOOGLE_BOOKS_TIMEOUT = 6
GOOGLE_BOOKS_MAX_RESULTS = 20
GOOGLE_BOOKS_CACHE_SECONDS = 900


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
        "core/livros_digitais.html",
        {
            "cursos": cursos,
        },
    )


# ======================================================
# PREPARAR URL SEGURA
# ======================================================

def _obter_url_segura(url):

    if not isinstance(url, str):
        return ""

    url = url.strip()

    if not url:
        return ""

    if url.startswith("http://"):
        url = "https://" + url[len("http://"):]

    if not url.startswith("https://"):
        return ""

    return url


# ======================================================
# PREPARAR LIVRO PARA LEITURA
# ======================================================

def _preparar_livro_para_leitura(livro):

    if not isinstance(livro, dict):
        return None

    volume_info = livro.get("volumeInfo") or {}
    access_info = livro.get("accessInfo") or {}

    if not isinstance(volume_info, dict):
        volume_info = {}

    if not isinstance(access_info, dict):
        access_info = {}

    viewability = str(
        access_info.get("viewability", "")
    ).upper()

    pdf_info = access_info.get("pdf") or {}

    if not isinstance(pdf_info, dict):
        pdf_info = {}

    pdf_disponivel = (
        pdf_info.get("isAvailable") is True
    )

    pdf_url = ""

    if pdf_disponivel:
        pdf_url = _obter_url_segura(
            pdf_info.get("downloadLink", "")
        )

    permite_leitura = viewability in (
        "ALL_PAGES",
        "PARTIAL",
    )

    web_reader_url = _obter_url_segura(
        access_info.get("webReaderLink", "")
    )

    preview_url = _obter_url_segura(
        volume_info.get("previewLink", "")
    )

    reader_url = (
        web_reader_url
        or preview_url
        or pdf_url
    )

    if not pdf_url and not (
        permite_leitura and reader_url
    ):
        return None

    if pdf_url:
        reading_type = "PDF disponível"

    elif viewability == "ALL_PAGES":
        reading_type = "Leitura integral"

    else:
        reading_type = "Pré-visualização"

    livro["pdfUrl"] = pdf_url
    livro["readerUrl"] = reader_url
    livro["readingType"] = reading_type
    livro["viewability"] = viewability

    return livro


# ======================================================
# FILTRAR LIVROS LEGÍVEIS
# ======================================================

def _filtrar_livros_legiveis(livros):

    resultados = []

    for livro in livros:

        preparado = _preparar_livro_para_leitura(livro)

        if preparado:
            resultados.append(preparado)

    return resultados


# ======================================================
# RESPOSTAS DE ERRO
# ======================================================

def _resposta_erro(mensagem, status=400):

    return JsonResponse(
        {
            "success": False,
            "error": mensagem,
            "items": [],
            "totalItems": 0,
        },
        status=status,
    )


# ======================================================
# PESQUISA PÚBLICA NA GOOGLE BOOKS API
# ======================================================

@require_GET
def pesquisar_livros_digitais(request):

    # --------------------------------------------------
    # VALIDAR E NORMALIZAR PESQUISA
    # --------------------------------------------------

    query = " ".join(
        request.GET.get("q", "").split()
    )

    if not query:
        return _resposta_erro(
            "Introduz um título, autor ou assunto para pesquisar."
        )

    if len(query) < 2:
        return _resposta_erro(
            "A pesquisa deve conter pelo menos dois caracteres."
        )

    if len(query) > 150:
        return _resposta_erro(
            "A pesquisa não pode ultrapassar 150 caracteres."
        )

    # --------------------------------------------------
    # CACHE
    # --------------------------------------------------

    hash_query = hashlib.sha256(
        query.casefold().encode("utf-8")
    ).hexdigest()

    cache_key = f"biblioteca_ispm_leitura_v4_{hash_query}"

    cached_result = cache.get(cache_key)

    if cached_result is not None:

        resultado = dict(cached_result)
        resultado["cached"] = True

        return JsonResponse(resultado)

    # --------------------------------------------------
    # CHAVE DA API OPCIONAL
    # --------------------------------------------------

    api_key = getattr(
        settings,
        "GOOGLE_BOOKS_API_KEY",
        "",
    )

    api_key = (
        api_key.strip()
        if isinstance(api_key, str)
        else ""
    )

    # --------------------------------------------------
    # PARÂMETROS DA API
    # --------------------------------------------------

    parametros = {
        "q": query,
        "maxResults": GOOGLE_BOOKS_MAX_RESULTS,
        "printType": "books",
        "orderBy": "relevance",
        "projection": "full",
        "fields": (
            "totalItems,"
            "items("
            "id,"
            "volumeInfo("
            "title,"
            "authors,"
            "publishedDate,"
            "publisher,"
            "description,"
            "imageLinks,"
            "previewLink,"
            "infoLink"
            "),"
            "accessInfo("
            "viewability,"
            "accessViewStatus,"
            "webReaderLink,"
            "publicDomain,"
            "pdf(isAvailable,downloadLink)"
            ")"
            ")"
        ),
    }

    if api_key:
        parametros["key"] = api_key

    url = (
        f"{GOOGLE_BOOKS_API}?{urlencode(parametros)}"
    )

    pedido = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "BibliotecaISPM/4.0",
        },
        method="GET",
    )

    # --------------------------------------------------
    # EXECUTAR PEDIDO
    # --------------------------------------------------

    try:

        with urlopen(
            pedido,
            timeout=GOOGLE_BOOKS_TIMEOUT,
        ) as resposta:

            dados = json.loads(
                resposta.read().decode("utf-8")
            )

    except HTTPError as erro:

        logger.warning(
            "Google Books HTTP %s na pesquisa '%s'.",
            erro.code,
            query,
        )

        if erro.code == 429:

            mensagem = (
                "O serviço de pesquisa está temporariamente "
                "sobrecarregado. Tenta novamente mais tarde."
            )

        elif erro.code in (401, 403):

            mensagem = (
                "O serviço Google Books recusou o pedido. "
                "Verifica as permissões e a quota da API."
            )

        elif erro.code >= 500:

            mensagem = (
                "O Google Books está temporariamente indisponível."
            )

        else:

            mensagem = (
                "Não foi possível concluir a pesquisa."
            )

        return _resposta_erro(
            mensagem,
            status=502,
        )

    except (URLError, TimeoutError, OSError):

        logger.warning(
            "Falha de ligação ao Google Books na pesquisa '%s'.",
            query,
            exc_info=True,
        )

        return _resposta_erro(
            "O serviço de pesquisa demorou demasiado tempo "
            "a responder. Tenta novamente.",
            status=504,
        )

    except (json.JSONDecodeError, UnicodeDecodeError):

        logger.exception(
            "Resposta inválida recebida do Google Books."
        )

        return _resposta_erro(
            "O serviço de pesquisa devolveu uma resposta inválida.",
            status=502,
        )

    # --------------------------------------------------
    # VALIDAR RESPOSTA
    # --------------------------------------------------

    if not isinstance(dados, dict):

        return _resposta_erro(
            "Não foi possível interpretar os resultados.",
            status=502,
        )

    if dados.get("error"):

        logger.error(
            "Erro Google Books: %s",
            dados.get("error"),
        )

        return _resposta_erro(
            "O Google Books não conseguiu processar esta pesquisa.",
            status=502,
        )

    livros = dados.get("items", [])

    if not isinstance(livros, list):
        livros = []

    try:
        total_google = int(
            dados.get("totalItems", 0)
        )
    except (TypeError, ValueError):
        total_google = 0

    # --------------------------------------------------
    # FILTRAR LIVROS COM POSSIBILIDADE DE LEITURA
    # --------------------------------------------------

    livros_legiveis = _filtrar_livros_legiveis(
        livros
    )

    # --------------------------------------------------
    # PREPARAR RESULTADO
    # --------------------------------------------------

    resultado = {
        "success": True,
        "totalItems": len(livros_legiveis),
        "totalGoogleBooks": total_google,
        "items": livros_legiveis,
        "cached": False,
    }


    cache.set(
        cache_key,
        resultado,
        GOOGLE_BOOKS_CACHE_SECONDS,
    )

    return JsonResponse(resultado)
