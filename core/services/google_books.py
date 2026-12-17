import hashlib
import json
import logging

from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse

logger = logging.getLogger(__name__)

GOOGLE_BOOKS_API = "https://www.googleapis.com/books/v1/volumes"
GOOGLE_BOOKS_TIMEOUT = 6
GOOGLE_BOOKS_MAX_RESULTS = 20
GOOGLE_BOOKS_CACHE_SECONDS = 900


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

def pesquisar_livros_google(request):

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
