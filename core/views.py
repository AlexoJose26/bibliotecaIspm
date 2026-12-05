
import hashlib
import json
import logging
from django.utils import timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import render, redirect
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

GOOGLE_BOOKS_TIMEOUT = 12
GOOGLE_BOOKS_MAX_RESULTS = 40
GOOGLE_BOOKS_CACHE_SECONDS = 900


# ======================================================
# PÁGINA INICIAL
# ======================================================

@login_required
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

    # Empréstimos em atraso e ainda não devolvidos.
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

@login_required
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
# PREPARAR LIVROS PARA LEITURA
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


def _preparar_livro_para_leitura(livro):
    """
    Aceita livros com:
    - PDF disponível;
    - Leitura integral no Google Books;
    - Pré-visualização de páginas no Google Books.

    Exclui livros sem qualquer possibilidade de leitura.
    """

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

    # O Google Books pode permitir leitura integral ou parcial.
    permite_leitura = viewability in (
        "ALL_PAGES",
        "PARTIAL",
    )

    # Ligações fornecidas pelo próprio Google Books.
    web_reader_url = _obter_url_segura(
        access_info.get("webReaderLink", "")
    )

    preview_url = _obter_url_segura(
        volume_info.get("previewLink", "")
    )

    # Preferir o leitor online do Google Books.
    reader_url = (
        web_reader_url
        or preview_url
        or pdf_url
    )

    # Não apresentar livros sem acesso efectivo à leitura.
    if not pdf_url and not (permite_leitura and reader_url):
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
# PESQUISA NA GOOGLE BOOKS API
# ======================================================

@login_required
@require_GET
def pesquisar_livros_digitais(request):

    query = request.GET.get("q", "").strip()

    # --------------------------------------------------
    # VALIDAR PESQUISA
    # --------------------------------------------------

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
    # VERIFICAR CHAVE DA API
    # --------------------------------------------------

    api_key = getattr(
        settings,
        "GOOGLE_BOOKS_API_KEY",
        "",
    )

    api_key = api_key.strip() if isinstance(api_key, str) else ""

    if not api_key:
        logger.error(
            "GOOGLE_BOOKS_API_KEY não está configurada."
        )

        return _resposta_erro(
            "O serviço de pesquisa não está configurado.",
            status=503,
        )

    # --------------------------------------------------
    # CACHE
    # --------------------------------------------------

    hash_query = hashlib.sha256(
        query.casefold().encode("utf-8")
    ).hexdigest()

    cache_key = f"biblioteca_ispm_leitura_v3_{hash_query}"

    cached_result = cache.get(cache_key)

    if cached_result is not None:
        resultado = dict(cached_result)
        resultado["cached"] = True

        return JsonResponse(resultado)

    # --------------------------------------------------
    # PARÂMETROS DA GOOGLE BOOKS API
    # --------------------------------------------------

    parametros = {
        "q": query,
        "key": api_key,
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

    url = (
        f"{GOOGLE_BOOKS_API}?{urlencode(parametros)}"
    )

    pedido = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "BibliotecaISPM/3.0",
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

            conteudo = resposta.read().decode("utf-8")
            dados = json.loads(conteudo)

    # --------------------------------------------------
    # ERROS HTTP
    # --------------------------------------------------

    except HTTPError as erro:

        logger.warning(
            "Google Books respondeu com erro HTTP %s "
            "na pesquisa '%s'.",
            erro.code,
            query,
        )

        if erro.code == 429:
            mensagem = (
                "O serviço de pesquisa atingiu temporariamente "
                "o limite de consultas. Tenta novamente mais tarde."
            )

        elif erro.code in (401, 403):
            mensagem = (
                "O Google Books recusou o pedido. "
                "Verifica a chave, as permissões e a quota da API."
            )

        elif erro.code >= 500:
            mensagem = (
                "O serviço Google Books está temporariamente indisponível."
            )

        else:
            mensagem = (
                "Não foi possível concluir a pesquisa no Google Books."
            )

        return _resposta_erro(
            mensagem,
            status=502,
        )

    # --------------------------------------------------
    # ERROS DE LIGAÇÃO
    # --------------------------------------------------

    except (URLError, TimeoutError, OSError):

        logger.exception(
            "Falha de ligação ao Google Books "
            "na pesquisa '%s'.",
            query,
        )

        return _resposta_erro(
            (
                "Não foi possível estabelecer ligação ao Google Books. "
                "Verifica a tua ligação e tenta novamente."
            ),
            status=502,
        )

    # --------------------------------------------------
    # RESPOSTA INVÁLIDA
    # --------------------------------------------------

    except (json.JSONDecodeError, UnicodeDecodeError):

        logger.exception(
            "Resposta inválida recebida do Google Books."
        )

        return _resposta_erro(
            "O serviço de pesquisa devolveu uma resposta inválida.",
            status=502,
        )

    # --------------------------------------------------
    # VALIDAR DADOS
    # --------------------------------------------------

    if not isinstance(dados, dict):

        return _resposta_erro(
            "Não foi possível interpretar os resultados da pesquisa.",
            status=502,
        )

    if dados.get("error"):

        logger.error(
            "Erro devolvido pelo Google Books: %s",
            dados.get("error"),
        )

        return _resposta_erro(
            "O Google Books não conseguiu processar esta pesquisa.",
            status=502,
        )

    livros = dados.get("items", [])

    if not isinstance(livros, list):
        livros = []

    total_google = dados.get("totalItems", 0)

    try:
        total_google = int(total_google)
    except (TypeError, ValueError):
        total_google = 0

    # --------------------------------------------------
    # FILTRAR LIVROS QUE PERMITEM LEITURA
    # --------------------------------------------------

    livros_legiveis = _filtrar_livros_legiveis(livros)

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
