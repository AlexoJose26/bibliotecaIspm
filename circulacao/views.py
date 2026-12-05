import base64
from io import BytesIO
from xml.sax.saxutils import escape as xml_escape
from django.http import HttpResponse, JsonResponse
import qrcode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import PermissionDenied
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    KeepInFrame,
)

from catalogo.models import Exemplar, Livro
from multas.models import Multa

from notificacoes.services import (
    notificar_funcionarios_novo_evento,
    notificar_estado_solicitacao_emprestimo,
)

from .models import (
    Emprestimo,
    LeituraPresencial,
    SolicitacaoEmprestimo,
)

from .forms import (
    EmprestimoForm,
    LeituraPresencialForm,
    SolicitarEmprestimoForm,
    ConfirmarEntregaForm,
)


# =========================================================
# PERMISSÃ•ES E FUNÃ‡Ã•ES AUXILIARES
# =========================================================

def funcionario_required(view_func):
    """Permite acesso apenas a administradores e bibliotecÃ¡rios."""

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


def leitor_pode_solicitar(user):
    """Apenas estudantes e docentes activos podem solicitar emprÃ©stimos."""

    return (
        user.is_authenticated
        and user.activo
        and user.perfil_id in (3, 4)
    )


def utilizador_pode_consultar_emprestimo(user, emprestimo):
    if not user.is_authenticated:
        return False

    if user.perfil_id in (1, 2):
        return True

    if user.perfil_id in (3, 4):
        return emprestimo.leitor_id == user.pk

    return False


def verificar_exemplar_disponivel(exemplar):
    """Confirma a disponibilidade real do exemplar."""

    if (exemplar.estado or "").lower() != "disponivel":
        return False

    emprestimo_aberto = Emprestimo.objects.filter(
        exemplar=exemplar,
        data_devolucao__isnull=True,
    ).exists()

    leitura_aberta = LeituraPresencial.objects.filter(
        exemplar=exemplar,
        hora_fim__isnull=True,
    ).exists()

    return not emprestimo_aberto and not leitura_aberta


def obter_pedidos_do_utilizador(user):
    """
    FuncionÃ¡rios autorizados consultam todos os pedidos.
    Estudantes e docentes consultam apenas os seus pedidos.
    """

    if user.perfil_id in (1, 2):
        return SolicitacaoEmprestimo.objects.all(), True

    if user.perfil_id in (3, 4):
        return SolicitacaoEmprestimo.objects.filter(leitor=user), False

    raise PermissionDenied(
        "NÃ£o tem permissÃ£o para consultar os pedidos de emprÃ©stimo."
    )


def contexto_detalhe_solicitacao(
    pedido,
    user,
    form_entrega=None,
    request=None,
):
    contexto = {
        "pedido": pedido,
        "pode_gerir": user.perfil_id in (1, 2),
        "form_entrega": form_entrega or ConfirmarEntregaForm(),
    }

    if request is not None:
        contexto["ficha_url"] = request.build_absolute_uri(
            reverse(
                "solicitacao_emprestimo_ficha",
                kwargs={"referencia": pedido.referencia},
            )
        )

    return contexto


def obter_parecer_do_post(request):
    """Aceita os dois nomes usados no formulÃ¡rio."""

    return (
        request.POST.get("parecer_funcionario")
        or request.POST.get("parecer")
        or ""
    ).strip()[:255] or None


def obter_emprestimo_da_solicitacao(pedido):
    """Localiza o emprÃ©stimo criado na confirmaÃ§Ã£o da entrega."""

    if pedido.estado != "concluida" or not pedido.data_conclusao:
        return None

    return (
        Emprestimo.objects.filter(
            leitor_id=pedido.leitor_id,
            exemplar_id=pedido.exemplar_id,
            data_emprestimo__gte=pedido.data_solicitacao,
            data_emprestimo__lte=pedido.data_conclusao,
        )
        .order_by("-data_emprestimo")
        .first()
    )


# =========================================================
# MULTAS
# =========================================================

def obter_multa_do_emprestimo(emprestimo):
    """ObtÃ©m a multa associada ao emprÃ©stimo, se existir."""

    try:
        return emprestimo.multa
    except Multa.DoesNotExist:
        return None


# =========================================================
# PDF â€” FUNÃ‡Ã•ES AUXILIARES
# =========================================================

def _pdf_texto(valor, substituto="NÃ£o registado"):
    """Converte valores em texto seguro para o ReportLab."""

    if valor is None or valor == "":
        valor = substituto

    texto = xml_escape(str(valor))
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")
    texto = texto.replace("\n", "<br/>")

    return texto


def _pdf_data(valor, formato="%d/%m/%Y"):
    """Formata datas sem provocar erros quando o valor Ã© None."""

    if not valor:
        return "NÃ£o registada"

    try:
        if timezone.is_aware(valor):
            valor = timezone.localtime(valor)

        return valor.strftime(formato)

    except (AttributeError, TypeError, ValueError):
        return str(valor)


def _pdf_paragrafo(valor, estilo, substituto="NÃ£o registado"):
    return Paragraph(_pdf_texto(valor, substituto), estilo)


def _obter_imagem_leitor(leitor):
    """
    Obtem a fotografia do leitor para inserir na ficha PDF.

    Suporta:
    - Caminhos relativos guardados no campo foto.
    - Caminhos que incluem MEDIA_URL.
    - Caminhos iniciados por barra, conforme foto_url.
    - Campos FileField ou ImageField.
    - Fotografias externas: nao tenta descarrega-las.
    """

    from django.conf import settings

    ficheiro = getattr(leitor, "foto", None)

    if not ficheiro:
        return None

    conteudo = None

    try:
        # Suporte para FileField ou ImageField.
        if hasattr(ficheiro, "open") and hasattr(ficheiro, "read"):
            ficheiro.open("rb")
            try:
                conteudo = ficheiro.read()
            finally:
                try:
                    ficheiro.close()
                except Exception:
                    pass

        else:
            caminho = str(ficheiro).strip()

            if not caminho:
                return None

            # URLs externas nao podem ser usadas como ficheiros locais.
            if caminho.startswith(("http://", "https://")):
                return None

            media_url = str(
                getattr(settings, "MEDIA_URL", "") or ""
            )

            # Remover MEDIA_URL quando estiver presente.
            if media_url and caminho.startswith(media_url):
                caminho = caminho[len(media_url):]

            # Normalizar caminhos iniciados por barra.
            caminho = caminho.lstrip("/")

            if not caminho:
                return None

            # Ler a fotografia atraves do armazenamento do Django.
            if not default_storage.exists(caminho):
                return None

            with default_storage.open(caminho, "rb") as imagem_aberta:
                conteudo = imagem_aberta.read()

        if not conteudo:
            return None

        # Validar os bytes da imagem.
        imagem_buffer = BytesIO(conteudo)

        ImageReader(imagem_buffer)
        imagem_buffer.seek(0)

        # Criar imagem proporcional para a ficha PDF.
        imagem = Image(
            imagem_buffer,
            width=1.75 * cm,
            height=1.75 * cm,
            kind="proportional",
        )

        imagem.hAlign = "CENTER"

        return imagem

    except Exception:
        # A ausencia de fotografia nao deve impedir a geracao do PDF.
        return None

def gerar_pdf_ficha_emprestimo(emprestimo, multa=None):
    """
    Gera uma ficha de emprÃ©stimo institucional em PDF A4.

    O conteÃºdo principal ocupa a Ã¡rea superior da pÃ¡gina.
    As assinaturas e o rodapÃ© sÃ£o desenhados numa posiÃ§Ã£o
    fixa na parte inferior da folha.
    """

    buffer = BytesIO()

    # -----------------------------------------------------
    # DIMENSÃ•ES E CORES
    # -----------------------------------------------------

    margem_esquerda = 1.0 * cm
    margem_direita = 1.0 * cm
    margem_superior = 0.9 * cm
    margem_inferior = 4.8 * cm

    largura_util = A4[0] - margem_esquerda - margem_direita
    altura_util = A4[1] - margem_superior - margem_inferior

    cor_principal = colors.HexColor("#642d48")
    cor_escura = colors.HexColor("#452034")
    cor_texto = colors.HexColor("#302832")
    cor_secundaria = colors.HexColor("#77717a")
    cor_fundo = colors.HexColor("#f7f0f4")
    cor_linha = colors.HexColor("#ece4e9")
    cor_branco = colors.white

    documento = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=margem_direita,
        leftMargin=margem_esquerda,
        topMargin=margem_superior,
        bottomMargin=margem_inferior,
        title=f"Ficha de Emprestimo {emprestimo.id_emprestimo}",
        author="Biblioteca ISPM",
        subject="Ficha de circulacao bibliotecaria",
    )

    estilos = getSampleStyleSheet()

    # -----------------------------------------------------
    # ESTILOS TIPOGRÃFICOS
    # -----------------------------------------------------

    estilo_titulo = ParagraphStyle(
        "FichaTituloISPM",
        parent=estilos["Title"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=18,
        textColor=cor_principal,
        alignment=TA_LEFT,
        spaceAfter=3,
    )

    estilo_subtitulo = ParagraphStyle(
        "FichaSubtituloISPM",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=10,
        textColor=cor_secundaria,
    )

    estilo_tipo = ParagraphStyle(
        "FichaTipoISPM",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=9,
        textColor=cor_principal,
        alignment=TA_CENTER,
    )

    estilo_tipo_destaque = ParagraphStyle(
        "FichaTipoDestaqueISPM",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13,
        textColor=cor_escura,
        alignment=TA_CENTER,
    )

    estilo_secao = ParagraphStyle(
        "FichaSecaoISPM",
        parent=estilos["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=cor_principal,
        spaceBefore=4,
        spaceAfter=4,
    )

    estilo_rotulo = ParagraphStyle(
        "FichaRotuloISPM",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        textColor=cor_secundaria,
    )

    estilo_valor = ParagraphStyle(
        "FichaValorISPM",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=10,
        textColor=cor_texto,
    )

    estilo_normal = ParagraphStyle(
        "FichaNormalISPM",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=10,
        textColor=cor_texto,
    )

    estilo_pequeno = ParagraphStyle(
        "FichaPequenoISPM",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=6.5,
        leading=8,
        textColor=cor_secundaria,
        alignment=TA_CENTER,
    )

    estilo_centro = ParagraphStyle(
        "FichaCentroISPM",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=9,
        alignment=TA_CENTER,
        textColor=cor_texto,
    )

    elementos = []

    # -----------------------------------------------------
    # DADOS DO EMPRÃ‰STIMO
    # -----------------------------------------------------

    leitor = emprestimo.leitor
    exemplar = emprestimo.exemplar
    livro = exemplar.livro
    funcionario = emprestimo.funcionario

    nome_leitor = (
        getattr(leitor, "nome_completo", None)
        or getattr(leitor, "nome_utilizador", None)
        or "Leitor nao identificado"
    )

    nome_utilizador = (
        getattr(leitor, "nome_utilizador", None)
        or "Nao registado"
    )

    nome_funcionario = (
        getattr(funcionario, "nome_completo", None)
        or getattr(funcionario, "nome_utilizador", None)
        or "Funcionario nao identificado"
    )

    titulo_livro = getattr(
        livro,
        "titulo",
        "Livro nao identificado",
    )

    codigo_exemplar = getattr(
        exemplar,
        "codigo",
        "Nao registado",
    )

    if emprestimo.data_devolucao:
        estado_emprestimo = "Devolvido"
    elif emprestimo.data_prevista < timezone.localdate():
        estado_emprestimo = "Em atraso"
    else:
        estado_emprestimo = "Em curso"

    data_emissao = timezone.localtime(timezone.now())

    # -----------------------------------------------------
    # CABEÃ‡ALHO INSTITUCIONAL
    # -----------------------------------------------------

    fotografia = _obter_imagem_leitor(leitor)

    if fotografia:
        celula_fotografia = fotografia
    else:
        inicial = str(nome_leitor).strip()[:1].upper() or "L"

        avatar_estilo = ParagraphStyle(
            "AvatarFichaISPM",
            parent=estilo_tipo_destaque,
            fontSize=19,
            leading=23,
            textColor=cor_branco,
            alignment=TA_CENTER,
        )

        celula_fotografia = Table(
            [[Paragraph(
                f"<b>{xml_escape(inicial)}</b>",
                avatar_estilo,
            )]],
            colWidths=[1.8 * cm],
            rowHeights=[1.8 * cm],
        )

        celula_fotografia.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), cor_principal),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ])
        )

    bloco_marca = [
        Paragraph("BIBLIOTECA ISPM", estilo_titulo),
        Paragraph(
            "Instituto Superior Politecnico do Moxico",
            estilo_subtitulo,
        ),
        Paragraph(
            "Servicos de Biblioteca e Documentacao",
            estilo_subtitulo,
        ),
    ]

    bloco_documento = [
        Paragraph("DOCUMENTO DE CIRCULACAO", estilo_tipo),
        Spacer(1, 3),
        Paragraph("FICHA DE EMPRESTIMO", estilo_tipo_destaque),
        Spacer(1, 3),
        Paragraph(
            f"Registo n.Âº {_pdf_texto(emprestimo.id_emprestimo)}",
            estilo_tipo,
        ),
    ]

    tabela_cabecalho = Table(
        [[
            celula_fotografia,
            bloco_marca,
            bloco_documento,
        ]],
        colWidths=[
            2.1 * cm,
            largura_util * 0.46,
            largura_util - (2.1 * cm) - (largura_util * 0.46),
        ],
    )

    tabela_cabecalho.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (0, 0), "CENTER"),
            ("ALIGN", (2, 0), (2, 0), "RIGHT"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])
    )

    elementos.append(tabela_cabecalho)

    linha_cabecalho = Table(
        [[""]],
        colWidths=[largura_util],
        rowHeights=[2],
    )

    linha_cabecalho.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cor_principal),
        ])
    )

    elementos.append(linha_cabecalho)
    elementos.append(Spacer(1, 7))

    # -----------------------------------------------------
    # REFERÃŠNCIA E ESTADO
    # -----------------------------------------------------

    dados_referencia = [
        [
            _pdf_paragrafo("REFERENCIA DO EMPRESTIMO", estilo_rotulo),
            _pdf_paragrafo("ESTADO", estilo_rotulo),
            _pdf_paragrafo("DATA DE EMISSAO", estilo_rotulo),
        ],
        [
            _pdf_paragrafo(
                f"EMP-{emprestimo.id_emprestimo}",
                estilo_valor,
            ),
            _pdf_paragrafo(estado_emprestimo, estilo_valor),
            _pdf_paragrafo(
                _pdf_data(data_emissao),
                estilo_valor,
            ),
        ],
    ]

    tabela_referencia = Table(
        dados_referencia,
        colWidths=[
            largura_util * 0.38,
            largura_util * 0.27,
            largura_util * 0.35,
        ],
    )

    tabela_referencia.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cor_fundo),
            ("BOX", (0, 0), (-1, -1), 0.6, cor_linha),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 5),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
            ("TOPPADDING", (0, 1), (-1, 1), 2),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 6),
        ])
    )

    elementos.append(tabela_referencia)
    elementos.append(Spacer(1, 5))

    # -----------------------------------------------------
    # FUNÃ‡ÃƒO DE CRIAÃ‡ÃƒO DAS SECÃ‡Ã•ES
    # -----------------------------------------------------

    def adicionar_secao(numero, titulo, campos):
        elementos.append(
            Paragraph(
                f"<b>{xml_escape(str(numero))}</b> &nbsp; "
                f"{xml_escape(str(titulo))}",
                estilo_secao,
            )
        )

        linhas = []

        for rotulo, valor in campos:
            linhas.append([
                Paragraph(_pdf_texto(rotulo), estilo_rotulo),
                Paragraph(_pdf_texto(valor), estilo_valor),
            ])

        tabela = Table(
            linhas,
            colWidths=[
                largura_util * 0.32,
                largura_util * 0.68,
            ],
        )

        tabela.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, -2), 0.35, cor_linha),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                (
                    "BACKGROUND",
                    (0, 0),
                    (0, -1),
                    colors.HexColor("#faf8fa"),
                ),
            ])
        )

        elementos.append(tabela)
        elementos.append(Spacer(1, 3))

    # -----------------------------------------------------
    # 01 - IDENTIFICAÃ‡ÃƒO DO LEITOR
    # -----------------------------------------------------

    adicionar_secao(
        "01",
        "Identificacao do leitor",
        [
            ("Nome completo", nome_leitor),
            ("Nome de utilizador", f"@{nome_utilizador}"),
            ("Numero de identificacao interna", leitor.pk),
        ],
    )

    # -----------------------------------------------------
    # 02 - MATERIAL BIBLIOGRÃFICO
    # -----------------------------------------------------

    adicionar_secao(
        "02",
        "Identificacao do material bibliografico",
        [
            ("Titulo do livro", titulo_livro),
            ("Codigo do exemplar", codigo_exemplar),
            ("Identificacao do emprestimo", emprestimo.id_emprestimo),
        ],
    )

    # -----------------------------------------------------
    # 03 - REGISTO DE CIRCULAÃ‡ÃƒO
    # -----------------------------------------------------

    adicionar_secao(
        "03",
        "Registo de circulacao",
        [
            (
                "Data do emprestimo",
                _pdf_data(
                    emprestimo.data_emprestimo,
                    "%d/%m/%Y %H:%M",
                ),
            ),
            (
                "Data prevista de devolucao",
                _pdf_data(emprestimo.data_prevista),
            ),
            (
                "Data efectiva de devolucao",
                _pdf_data(
                    emprestimo.data_devolucao,
                    "%d/%m/%Y %H:%M",
                ),
            ),
            ("Funcionario responsavel", nome_funcionario),
        ],
    )

    # -----------------------------------------------------
    # OBSERVAÃ‡Ã•ES
    # -----------------------------------------------------

    if emprestimo.observacoes:
        elementos.append(
            Paragraph("Observacoes", estilo_secao)
        )

        tabela_observacoes = Table(
            [[
                Paragraph(
                    _pdf_texto(emprestimo.observacoes),
                    estilo_normal,
                )
            ]],
            colWidths=[largura_util],
        )

        tabela_observacoes.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), cor_fundo),
                ("BOX", (0, 0), (-1, -1), 0.5, cor_linha),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ])
        )

        elementos.append(tabela_observacoes)
        elementos.append(Spacer(1, 3))

    # -----------------------------------------------------
    # 04 - SITUAÃ‡ÃƒO DA MULTA
    # -----------------------------------------------------

    elementos.append(
        Paragraph(
            "<b>04</b> &nbsp; Situacao da multa",
            estilo_secao,
        )
    )

    if multa:
        estado_multa = (
            multa.get_estado_display()
            if hasattr(multa, "get_estado_display")
            else getattr(multa, "estado", "Nao registado")
        )

        valor_multa = getattr(multa, "valor", 0)

        try:
            valor_formatado = (
                f"{float(valor_multa):,.2f} Kz".replace(",", " ")
            )
        except (TypeError, ValueError):
            valor_formatado = str(valor_multa)

        campos_multa = [
            (
                "Numero da multa",
                getattr(multa, "id_multa", multa.pk),
            ),
            ("Valor", valor_formatado),
            ("Estado", estado_multa),
            (
                "Data de registo",
                _pdf_data(
                    getattr(multa, "data_criacao", None),
                    "%d/%m/%Y %H:%M",
                ),
            ),
            (
                "Data de pagamento",
                _pdf_data(
                    getattr(multa, "data_pagamento", None),
                    "%d/%m/%Y %H:%M",
                ),
            ),
        ]

        linhas_multa = [
            [
                Paragraph(_pdf_texto(rotulo), estilo_rotulo),
                Paragraph(_pdf_texto(valor), estilo_valor),
            ]
            for rotulo, valor in campos_multa
        ]

        tabela_multa = Table(
            linhas_multa,
            colWidths=[
                largura_util * 0.32,
                largura_util * 0.68,
            ],
        )

        tabela_multa.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, -2), 0.35, cor_linha),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                (
                    "BACKGROUND",
                    (0, 0),
                    (0, -1),
                    colors.HexColor("#faf8fa"),
                ),
            ])
        )

        elementos.append(tabela_multa)

    else:
        tabela_sem_multa = Table(
            [[
                Paragraph(
                    "Nao existe multa registada para este emprestimo.",
                    estilo_normal,
                )
            ]],
            colWidths=[largura_util],
        )

        tabela_sem_multa.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), cor_fundo),
                ("BOX", (0, 0), (-1, -1), 0.5, cor_linha),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ])
        )

        elementos.append(tabela_sem_multa)

    elementos.append(Spacer(1, 5))

    # -----------------------------------------------------
    # DECLARAÃ‡ÃƒO INSTITUCIONAL
    # -----------------------------------------------------

    declaracao = (
        "O presente documento comprova o registo de circulacao "
        "do material bibliografico identificado, de acordo com "
        "as informacoes disponiveis no sistema da Biblioteca ISPM."
    )

    tabela_declaracao = Table(
        [[Paragraph(_pdf_texto(declaracao), estilo_normal)]],
        colWidths=[largura_util],
    )

    tabela_declaracao.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cor_fundo),
            ("BOX", (0, 0), (-1, -1), 0.5, cor_linha),
            ("LINEBEFORE", (0, 0), (0, -1), 2, cor_principal),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])
    )

    elementos.append(tabela_declaracao)

    # -----------------------------------------------------
    # ASSINATURAS E RODAPÃ‰ FIXOS NA PÃGINA
    # -----------------------------------------------------

    estilo_assinatura_nome = ParagraphStyle(
        "AssinaturaNomeISPM",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=6.5,
        leading=8,
        textColor=cor_texto,
        alignment=TA_CENTER,
    )

    estilo_rodape_titulo = ParagraphStyle(
        "RodapeTituloISPM",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=cor_principal,
        alignment=TA_CENTER,
    )

    estilo_rodape_texto = ParagraphStyle(
        "RodapeTextoISPM",
        parent=estilos["Normal"],
        fontName="Helvetica",
        fontSize=6,
        leading=8,
        textColor=cor_secundaria,
        alignment=TA_CENTER,
    )

    def desenhar_elemento(canvas, paragrafo, x, y, largura, altura):
        paragrafo.wrapOn(canvas, largura, altura)
        paragrafo.drawOn(canvas, x, y)

    def desenhar_assinaturas_rodape(canvas, doc):
        canvas.saveState()

        largura_pagina, altura_pagina = A4

        centro_esquerdo = largura_pagina * 0.28
        centro_direito = largura_pagina * 0.72

        largura_assinatura = 7.4 * cm

        y_rotulo = 3.75 * cm
        y_linha = 2.95 * cm
        y_nome = 2.30 * cm

        # RÃ³tulos das assinaturas
        canvas.setFillColor(cor_texto)
        canvas.setFont("Helvetica-Bold", 7)

        canvas.drawCentredString(
            centro_esquerdo,
            y_rotulo,
            "O leitor",
        )

        canvas.drawCentredString(
            centro_direito,
            y_rotulo,
            "O funcionario responsavel",
        )

        # Linhas para assinatura
        canvas.setStrokeColor(cor_principal)
        canvas.setLineWidth(0.7)

        canvas.line(
            centro_esquerdo - largura_assinatura / 2,
            y_linha,
            centro_esquerdo + largura_assinatura / 2,
            y_linha,
        )

        canvas.line(
            centro_direito - largura_assinatura / 2,
            y_linha,
            centro_direito + largura_assinatura / 2,
            y_linha,
        )

        # Nomes completos
        largura_nome = 8.0 * cm

        desenhar_elemento(
            canvas,
            Paragraph(
                _pdf_texto(nome_leitor),
                estilo_assinatura_nome,
            ),
            centro_esquerdo - largura_nome / 2,
            y_nome,
            largura_nome,
            0.55 * cm,
        )

        desenhar_elemento(
            canvas,
            Paragraph(
                _pdf_texto(nome_funcionario),
                estilo_assinatura_nome,
            ),
            centro_direito - largura_nome / 2,
            y_nome,
            largura_nome,
            0.55 * cm,
        )

        # Separador do rodapÃ©
        y_separador = 1.78 * cm

        canvas.setStrokeColor(cor_linha)
        canvas.setLineWidth(0.7)

        canvas.line(
            margem_esquerda,
            y_separador,
            largura_pagina - margem_direita,
            y_separador,
        )

        # RodapÃ© centralizado
        desenhar_elemento(
            canvas,
            Paragraph(
                "BIBLIOTECA ISPM",
                estilo_rodape_titulo,
            ),
            margem_esquerda,
            1.35 * cm,
            largura_util,
            0.35 * cm,
        )

        desenhar_elemento(
            canvas,
            Paragraph(
                "Documento gerado pelo sistema de gestao bibliotecaria.",
                estilo_rodape_texto,
            ),
            margem_esquerda,
            1.02 * cm,
            largura_util,
            0.25 * cm,
        )

        desenhar_elemento(
            canvas,
            Paragraph(
                f"Emprestimo n.Âº {xml_escape(str(emprestimo.id_emprestimo))}",
                estilo_rodape_texto,
            ),
            margem_esquerda,
            0.68 * cm,
            largura_util,
            0.25 * cm,
        )

        canvas.restoreState()

    # -----------------------------------------------------
    # AJUSTE DO CONTEÃšDO Ã€ ÃREA DISPONÃVEL
    # -----------------------------------------------------

    conteudo_ajustado = KeepInFrame(
        largura_util,
        altura_util,
        elementos,
        mode="shrink",
        hAlign="LEFT",
        vAlign="TOP",
    )

    documento.build(
        [conteudo_ajustado],
        onFirstPage=desenhar_assinaturas_rodape,
        onLaterPages=desenhar_assinaturas_rodape,
    )

    pdf = buffer.getvalue()
    buffer.close()

    resposta = HttpResponse(
        pdf,
        content_type="application/pdf",
    )

    resposta["Content-Disposition"] = (
        f'attachment; filename="Ficha_Emprestimo_{emprestimo.id_emprestimo}.pdf"'
    )

    resposta["Content-Length"] = len(pdf)

    return resposta

# =========================================================
# NOTIFICAÃ‡Ã•ES
# =========================================================

def notificar_equipa_novo_pedido_emprestimo(pedido):
    leitor = pedido.leitor
    exemplar = pedido.exemplar
    livro = exemplar.livro

    return notificar_funcionarios_novo_evento(
        titulo="Nova solicitaÃ§Ã£o de emprÃ©stimo",
        descricao=(
            f"{leitor.nome_completo} solicitou o emprÃ©stimo "
            f"do livro Â«{livro.titulo}Â»."
        ),
        mensagem=(
            "Foi submetida uma nova solicitaÃ§Ã£o de emprÃ©stimo "
            f"para o livro Â«{livro.titulo}Â»."
        ),
        evento="novo_pedido_emprestimo",
        referencia_tipo="solicitacao_emprestimo",
        referencia_id=pedido.pk,
        url_destino=f"/circulacao/solicitacoes/{pedido.pk}/",
        dados_evento={
            "pedido_id": pedido.pk,
            "referencia": pedido.referencia,
            "livro_id": livro.pk,
            "livro_titulo": livro.titulo,
            "exemplar_id": exemplar.pk,
            "leitor_id": leitor.pk,
            "leitor_nome": leitor.nome_completo,
        },
    )


# =========================================================
# EMPRÃ‰STIMOS â€” LISTAGEM
# =========================================================

@login_required
def emprestimo_lista(request):
    hoje = timezone.localdate()
    pesquisa = request.GET.get("q", "").strip()
    filtro = request.GET.get("estado", "").strip()

    perfil_id = request.user.perfil_id

    if perfil_id in (1, 2):
        emprestimos_base = Emprestimo.objects.all()
        pode_gerir = True

    elif perfil_id in (3, 4):
        emprestimos_base = Emprestimo.objects.filter(
            leitor=request.user
        )
        pode_gerir = False

    else:
        raise PermissionDenied(
            "NÃ£o tem permissÃ£o para consultar os emprÃ©stimos."
        )

    emprestimos = (
        emprestimos_base
        .select_related(
            "leitor",
            "exemplar",
            "exemplar__livro",
            "funcionario",
            "multa",
        )
        .order_by("-data_emprestimo")
    )

    if pesquisa:
        emprestimos = emprestimos.filter(
            Q(leitor__nome_completo__icontains=pesquisa)
            | Q(leitor__nome_utilizador__icontains=pesquisa)
            | Q(exemplar__codigo__icontains=pesquisa)
            | Q(exemplar__livro__titulo__icontains=pesquisa)
            | Q(id_emprestimo__icontains=pesquisa)
        )

    if filtro in ("activo", "ativo"):
        emprestimos = emprestimos.filter(
            data_devolucao__isnull=True,
            data_prevista__gte=hoje,
        )

    elif filtro == "devolvido":
        emprestimos = emprestimos.filter(
            data_devolucao__isnull=False,
        )

    elif filtro == "atrasado":
        emprestimos = emprestimos.filter(
            data_devolucao__isnull=True,
            data_prevista__lt=hoje,
        )

    else:
        filtro = ""

    lista = list(emprestimos)

    for emprestimo in lista:
        emprestimo.atrasado = (
            emprestimo.data_devolucao is None
            and emprestimo.data_prevista < hoje
        )

        multa = obter_multa_do_emprestimo(emprestimo)

        emprestimo.multa_obj = multa
        emprestimo.tem_multa = multa is not None

        emprestimo.multa_estado = (
            multa.get_estado_display() if multa else None
        )

        emprestimo.multa_valor = (
            multa.valor if multa else None
        )

    emprestimos_abertos = emprestimos_base.filter(
        data_devolucao__isnull=True
    )

    contexto = {
        "emprestimos": lista,
        "pesquisa": pesquisa,
        "filtro": filtro,
        "total_emprestimos": emprestimos_base.count(),
        "total_ativos": emprestimos_abertos.filter(
            data_prevista__gte=hoje
        ).count(),
        "total_devolvidos": emprestimos_base.filter(
            data_devolucao__isnull=False
        ).count(),
        "total_atrasados": emprestimos_abertos.filter(
            data_prevista__lt=hoje
        ).count(),
        "total_com_multas": Multa.objects.filter(
            emprestimo__in=emprestimos_base
        ).count(),
        "pode_gerir": pode_gerir,
    }

    return render(
        request,
        "circulacao/emprestimo_lista.html",
        contexto,
    )


# =========================================================
# EMPRÃ‰STIMOS â€” CRIAR
# =========================================================

@funcionario_required
def emprestimo_criar(request):
    if request.method == "POST":
        form = EmprestimoForm(request.POST)

        if form.is_valid():
            exemplar_selecionado = form.cleaned_data["exemplar"]

            with transaction.atomic():
                exemplar = get_object_or_404(
                    Exemplar.objects.select_for_update(),
                    pk=exemplar_selecionado.pk,
                )

                if not verificar_exemplar_disponivel(exemplar):
                    form.add_error(
                        "exemplar",
                        "Este exemplar jÃ¡ nÃ£o estÃ¡ disponÃ­vel para emprÃ©stimo.",
                    )

                else:
                    emprestimo = form.save(commit=False)
                    emprestimo.funcionario = request.user
                    emprestimo.data_emprestimo = timezone.now()
                    emprestimo.estado = "activo"
                    emprestimo.save()

                    exemplar.estado = "emprestado"
                    exemplar.save(update_fields=["estado"])

                    messages.success(
                        request,
                        "EmprÃ©stimo registado com sucesso.",
                    )

                    return redirect(
                        "emprestimo_detalhe",
                        pk=emprestimo.pk,
                    )

    else:
        form = EmprestimoForm()

    return render(
        request,
        "circulacao/emprestimo_form.html",
        {"form": form},
    )


# =========================================================
# EMPRÃ‰STIMOS â€” DETALHES
# =========================================================

@funcionario_required
@require_POST
def emprestimo_devolver(request, pk):
    """Regista a devolução de um empréstimo e liberta o exemplar."""

    with transaction.atomic():
        emprestimo = get_object_or_404(
            Emprestimo.objects.select_for_update(),
            pk=pk,
        )

        if emprestimo.data_devolucao is not None:
            messages.warning(
                request,
                "Este empréstimo já foi devolvido.",
            )
            return redirect(
                "emprestimo_detalhe",
                pk=pk,
            )

        exemplar = get_object_or_404(
            Exemplar.objects.select_for_update(),
            pk=emprestimo.exemplar_id,
        )

        emprestimo.data_devolucao = timezone.now()
        emprestimo.estado = "devolvido"
        emprestimo.save(
            update_fields=[
                "data_devolucao",
                "estado",
            ]
        )

        if (exemplar.estado or "").lower() == "emprestado":
            exemplar.estado = "disponivel"
            exemplar.save(update_fields=["estado"])

    messages.success(
        request,
        "Devolução registada com sucesso.",
    )

    return redirect(
        "emprestimo_detalhe",
        pk=pk,
    )
@login_required
def emprestimo_detalhe(request, pk):
    perfil_id = request.user.perfil_id

    if perfil_id in (1, 2):
        emprestimos = Emprestimo.objects.all()
        pode_gerir = True

    elif perfil_id in (3, 4):
        emprestimos = Emprestimo.objects.filter(
            leitor=request.user
        )
        pode_gerir = False

    else:
        raise PermissionDenied(
            "Não tem permissão para consultar este empréstimo."
        )

    emprestimo = get_object_or_404(
        emprestimos.select_related(
            "leitor",
            "exemplar",
            "exemplar__livro",
            "funcionario",
            "multa",
        ),
        pk=pk,
    )

    hoje = timezone.localdate()

    # Verifica se o livro já foi devolvido.
    devolvido = emprestimo.data_devolucao is not None

    # Verifica a situação real do prazo.
    atraso_real = (
        not devolvido
        and emprestimo.data_prevista < hoje
    )

    multa = obter_multa_do_emprestimo(emprestimo)

    # O pagamento da multa não significa que o livro foi devolvido.
    multa_paga = (
        multa is not None
        and multa.estado == "paga"
    )

    # Quando a multa está paga, não apresentar o aviso
    # habitual de atraso na página de detalhes.
    atrasado = atraso_real and not multa_paga

    contexto = {
        "emprestimo": emprestimo,
        "atrasado": atrasado,
        "atraso_real": atraso_real,
        "multa_paga": multa_paga,
        "devolvido": devolvido,
        "devolucao_pendente": not devolvido,
        "pode_gerir": pode_gerir,
        "multa": multa,
        "tem_multa": multa is not None,
        "data_actual": hoje,
    }

    return render(
        request,
        "circulacao/emprestimo_detalhe.html",
        contexto,
    )

@login_required
def emprestimo_estado_atual(request, pk):
    perfil_id = request.user.perfil_id

    if perfil_id in (1, 2):
        emprestimos = Emprestimo.objects.all()

    elif perfil_id in (3, 4):
        emprestimos = Emprestimo.objects.filter(
            leitor=request.user
        )

    else:
        raise PermissionDenied(
            "Não tem permissão para consultar este empréstimo."
        )

    emprestimo = get_object_or_404(
        emprestimos.select_related("multa"),
        pk=pk,
    )

    multa = obter_multa_do_emprestimo(emprestimo)

    hoje = timezone.localdate()

    devolvido = emprestimo.data_devolucao is not None

    multa_paga = (
        multa is not None
        and multa.estado == "paga"
    )

    atraso_real = (
        not devolvido
        and emprestimo.data_prevista < hoje
    )

    return JsonResponse({
        "emprestimo_id": emprestimo.pk,
        "estado_emprestimo": emprestimo.estado,
        "data_devolucao": (
            emprestimo.data_devolucao.isoformat()
            if emprestimo.data_devolucao
            else None
        ),
        "estado_multa": (
            multa.estado if multa else None
        ),
        "multa_paga": multa_paga,
        "atrasado": atraso_real and not multa_paga,
        "atraso_real": atraso_real,
        "devolucao_pendente": not devolvido,
    })

# =========================================================
# EMPRÃ‰STIMOS â€” FICHA PARA CONSULTA E PDF
# =========================================================

@login_required
def emprestimo_ficha(request, pk):
    """
    Apresenta a ficha individual de um empr?stimo conclu?do.
    Funcion?rios podem consultar qualquer ficha; leitores,
    apenas as suas pr?prias fichas.
    """

    perfil_id = request.user.perfil_id

    if perfil_id in (1, 2):
        emprestimos = Emprestimo.objects.all()
        pode_gerir = True
    elif perfil_id in (3, 4):
        emprestimos = Emprestimo.objects.filter(
            leitor=request.user
        )
        pode_gerir = False
    else:
        raise PermissionDenied(
            "N?o tem permiss?o para consultar esta ficha."
        )

    emprestimo = get_object_or_404(
        emprestimos.select_related(
            "leitor",
            "leitor__perfil",
            "exemplar",
            "exemplar__livro",
            "funcionario",
            "multa",
        ),
        pk=pk,
    )

    if emprestimo.data_devolucao is None:
        messages.warning(
            request,
            "A ficha de conclus?o estar? dispon?vel depois "
            "da devolu??o do livro.",
        )
        return redirect(
            "emprestimo_detalhe",
            pk=emprestimo.pk,
        )

    multa = obter_multa_do_emprestimo(emprestimo)

    if request.GET.get("formato") == "pdf":
        return gerar_pdf_ficha_emprestimo(
            emprestimo,
            multa,
        )

    contexto = {
        "emprestimo": emprestimo,
        "multa": multa,
        "pode_gerir": pode_gerir,
        "data_emissao": timezone.localtime(),
    }

    return render(
        request,
        "circulacao/emprestimo_ficha.html",
        contexto,
    )


@login_required
def solicitacao_emprestimo_ficha(request, referencia):
    """
    Apresenta a ficha digital de uma solicita??o de empr?stimo.
    O PDF conserva o desenho institucional j? existente.
    """

    pedidos, pode_gerir = obter_pedidos_do_utilizador(
        request.user
    )

    pedido = get_object_or_404(
        pedidos.select_related(
            "leitor",
            "leitor__perfil",
            "leitor__curso",
            "exemplar",
            "exemplar__livro",
            "funcionario",
        ),
        referencia=referencia,
    )

    leitor = pedido.leitor
    exemplar = pedido.exemplar
    livro = exemplar.livro

    emprestimo = obter_emprestimo_da_solicitacao(
        pedido
    )

    numero_estudante = getattr(
        leitor,
        "numero_estudante",
        None,
    )

    numero_funcionario = getattr(
        leitor,
        "numero_funcionario",
        None,
    )

    if numero_estudante:
        numero_identificacao = numero_estudante
    elif numero_funcionario:
        numero_identificacao = numero_funcionario
    else:
        numero_identificacao = getattr(
            leitor,
            "id_utilizador",
            None,
        )

    # Criar o endere?o p?blico da ficha para o QR Code.
    url_ficha = request.build_absolute_uri(
        reverse(
            "solicitacao_emprestimo_ficha",
            kwargs={"referencia": pedido.referencia},
        )
    )

    qr_imagem = qrcode.make(url_ficha)
    qr_buffer = BytesIO()
    qr_imagem.save(qr_buffer, format="PNG")

    qr_base64 = base64.b64encode(
        qr_buffer.getvalue()
    ).decode("ascii")

    contexto = contexto_detalhe_solicitacao(
        pedido,
        request.user,
        request=request,
    )

    contexto.update({
        "pedido": pedido,
        "leitor": leitor,
        "exemplar": exemplar,
        "livro": livro,
        "emprestimo": emprestimo,
        "numero_identificacao": numero_identificacao,
        "pode_gerir": pode_gerir,
        "ficha_url": url_ficha,
        "qr_base64": qr_base64,
    })

    if request.GET.get("formato") == "pdf":

        pdf_buffer = BytesIO()

        cor_primaria = colors.HexColor("#642d48")
        cor_escura = colors.HexColor("#452034")
        cor_clara = colors.HexColor("#f7f0f4")
        cor_borda = colors.HexColor("#ece4e9")
        cor_texto = colors.HexColor("#302832")
        cor_secundaria = colors.HexColor("#77717a")
        cor_branca = colors.white

        documento = SimpleDocTemplate(
            pdf_buffer,
            pagesize=A4,
            rightMargin=1.05 * cm,
            leftMargin=1.05 * cm,
            topMargin=0.75 * cm,
            bottomMargin=0.75 * cm,
            title=f"Ficha Digital de Solicitacao {pedido.referencia}",
            author="Biblioteca ISPM",
            subject="Ficha institucional de solicitacao de emprestimo",
        )

        largura_util = documento.width
        largura_coluna = largura_util / 2

        # -------------------------------------------------
        # ESTILOS TIPOGRAFICOS
        # -------------------------------------------------

        estilo_marca = ParagraphStyle(
            "ISPMMarca",
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=20,
            textColor=cor_branca,
            alignment=TA_LEFT,
        )

        estilo_instituicao = ParagraphStyle(
            "ISPMInstituicao",
            fontName="Helvetica",
            fontSize=7,
            leading=10,
            textColor=cor_branca,
            alignment=TA_LEFT,
        )

        estilo_documento = ParagraphStyle(
            "ISPMDocumento",
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=cor_primaria,
            alignment=TA_LEFT,
        )

        estilo_referencia = ParagraphStyle(
            "ISPMReferencia",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=cor_branca,
            alignment=TA_CENTER,
        )

        estilo_rotulo = ParagraphStyle(
            "ISPMRotulo",
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=9,
            textColor=cor_secundaria,
        )

        estilo_valor = ParagraphStyle(
            "ISPMValor",
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=cor_texto,
            wordWrap="CJK",
        )

        estilo_normal = ParagraphStyle(
            "ISPMNormal",
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=cor_texto,
            wordWrap="CJK",
        )

        estilo_pequeno = ParagraphStyle(
            "ISPMPequeno",
            fontName="Helvetica",
            fontSize=7,
            leading=9,
            textColor=cor_secundaria,
            wordWrap="CJK",
        )

        estilo_secao = ParagraphStyle(
            "ISPMTituloSecao",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=cor_branca,
        )

        estilo_secao_sub = ParagraphStyle(
            "ISPMSubSecao",
            fontName="Helvetica",
            fontSize=6.8,
            leading=9,
            textColor=colors.HexColor("#f3e9ef"),
        )

        estilo_nome_leitor = ParagraphStyle(
            "ISPMNomeLeitor",
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=cor_primaria,
            wordWrap="CJK",
        )

        estilo_estado = ParagraphStyle(
            "ISPMEstado",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=cor_primaria,
        )

        def texto_seguro(valor, vazio="Nao registado"):
            if valor is None or str(valor).strip() == "":
                return vazio
            return _pdf_texto(str(valor))

        def paragrafo_pdf(valor, estilo=estilo_normal, vazio="Nao registado"):
            return Paragraph(
                texto_seguro(valor, vazio),
                estilo,
            )

        def data_pdf(valor, incluir_hora=False):
            if not valor:
                return "Nao registada"

            try:
                formato = "%d/%m/%Y %H:%M" if incluir_hora else "%d/%m/%Y"
                return valor.strftime(formato)
            except (AttributeError, ValueError, TypeError):
                return str(valor)

        def obter_estado(objeto):
            if not objeto:
                return "Nao registado"

            metodo = getattr(objeto, "get_estado_display", None)

            if callable(metodo):
                try:
                    resultado = metodo()
                    if resultado:
                        return resultado
                except Exception:
                    pass

            return getattr(objeto, "estado", None) or "Nao registado"

        def criar_campo(rotulo, valor, destaque=False):
            estilo_valor = estilo_estado if destaque else globals().get(
                "_estilo_valor_pdf",
                None,
            )

            if estilo_valor is None:
                estilo_valor = ParagraphStyle(
                    "ISPMValorCampo",
                    parent=estilo_valor_base,
                )

            return Table(
                [[Paragraph(_pdf_texto(rotulo), estilo_rotulo)],
                 [paragrafo_pdf(valor, estilo_valor)]],
                colWidths=[largura_coluna - 0.25 * cm],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), cor_branca),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, 0), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
                    ("TOPPADDING", (0, 1), (-1, 1), 1),
                    ("BOTTOMPADDING", (0, 1), (-1, 1), 7),
                ]),
            )

        estilo_valor_base = estilo_valor

        def criar_secao(numero, titulo, descricao, campos):
            cabecalho = Table(
                [[
                    Paragraph(
                        f"{numero}  |  {_pdf_texto(titulo)}",
                        estilo_secao,
                    ),
                    Paragraph(
                        _pdf_texto(descricao),
                        estilo_secao_sub,
                    ),
                ]],
                colWidths=[largura_util * 0.48, largura_util * 0.52],
            )

            cabecalho.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), cor_primaria),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]))

            linhas = []

            for indice in range(0, len(campos), 2):
                campo_esquerdo = criar_campo(
                    campos[indice][0],
                    campos[indice][1],
                    campos[indice][2] if len(campos[indice]) > 2 else False,
                )

                if indice + 1 < len(campos):
                    campo_direito = criar_campo(
                        campos[indice + 1][0],
                        campos[indice + 1][1],
                        campos[indice + 1][2] if len(campos[indice + 1]) > 2 else False,
                    )
                else:
                    campo_direito = Spacer(1, 0.1 * cm)

                linhas.append([campo_esquerdo, campo_direito])

            tabela = Table(
                linhas,
                colWidths=[largura_coluna, largura_coluna],
            )

            tabela.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.45, cor_borda),
                ("BACKGROUND", (0, 0), (-1, -1), cor_branca),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))

            return [cabecalho, tabela, Spacer(1, 0.22 * cm)]

        # -------------------------------------------------
        # DADOS PRINCIPAIS
        # -------------------------------------------------

        perfil = getattr(leitor, "perfil", None)
        curso = getattr(leitor, "curso", None)

        nome_perfil = str(perfil) if perfil else "Leitor da biblioteca"
        nome_curso = str(curso) if curso else "Nao registado"

        numero_estudante = getattr(leitor, "numero_estudante", None)
        numero_funcionario = getattr(leitor, "numero_funcionario", None)

        funcionario = getattr(pedido, "funcionario", None)

        estado_pedido = obter_estado(pedido)
        estado_exemplar = obter_estado(exemplar)

        # -------------------------------------------------
        # CONTEUDO DO DOCUMENTO
        # -------------------------------------------------

        elementos = []

        # Cabeçalho institucional.
        marca = Table(
            [[
                [
                    Paragraph("BIBLIOTECA ISPM", estilo_marca),
                    Paragraph(
                        "INSTITUTO SUPERIOR POLITÉCNICO DO MOXICO",
                        estilo_instituicao,
                    ),
                    Paragraph(
                        "SISTEMA DIGITAL DE GESTÃO BIBLIOTECÁRIA",
                        estilo_instituicao,
                    ),
                ],
                [
                    Paragraph("FICHA DIGITAL", estilo_referencia),
                    Spacer(1, 3),
                    Paragraph(
                        _pdf_texto(pedido.referencia),
                        estilo_referencia,
                    ),
                ],
            ]],
            colWidths=[largura_util * 0.68, largura_util * 0.32],
        )

        marca.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), cor_escura),
            ("BACKGROUND", (1, 0), (1, 0), cor_primaria),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ]))

        elementos.append(marca)
        elementos.append(Spacer(1, 0.28 * cm))

        elementos.append(
            Paragraph(
                "FICHA DIGITAL DE SOLICITAÇÃO DE EMPRÉSTIMO",
                estilo_documento,
            )
        )

        elementos.append(
            Paragraph(
                "Comprovativo de registo, identificação e acompanhamento "
                "de pedido de empréstimo bibliográfico.",
                estilo_pequeno,
            )
        )

        elementos.append(Spacer(1, 0.28 * cm))

        # -------------------------------------------------
        # 01 - IDENTIFICACAO DO LEITOR
        # -------------------------------------------------

        elementos.extend(
            criar_secao(
                "01",
                "IDENTIFICAÇÃO DO LEITOR",
                "Dados pessoais e identificação institucional",
                [
                    ("Nome de utilizador",
                     getattr(leitor, "nome_utilizador", None)),
                    ("Perfil institucional", nome_perfil),
                    ("Número de identificação", numero_identificacao),
                    ("Curso", nome_curso),
                    ("Número de estudante", numero_estudante),
                    ("Número de funcionário", numero_funcionario),
                ],
            )
        )

        imagem_leitor_pdf = _obter_imagem_leitor(leitor)

        if imagem_leitor_pdf:
            painel_leitor = Table(
                [[
                    imagem_leitor_pdf,
                    [
                        Paragraph(
                            "LEITOR IDENTIFICADO",
                            estilo_rotulo,
                        ),
                        Spacer(1, 3),
                        Paragraph(
                            texto_seguro(
                                getattr(leitor, "nome_completo", None)
                            ),
                            estilo_nome_leitor,
                        ),
                        Spacer(1, 3),
                        Paragraph(
                            texto_seguro(nome_perfil),
                            estilo_pequeno,
                        ),
                    ],
                ]],
                colWidths=[3.0 * cm, largura_util - 3.0 * cm],
            )

            painel_leitor.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), cor_clara),
                ("BOX", (0, 0), (-1, -1), 0.6, cor_borda),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]))

            elementos.append(painel_leitor)
            elementos.append(Spacer(1, 0.22 * cm))

        # -------------------------------------------------
        # 02 - LIVRO E EXEMPLAR
        # -------------------------------------------------

        elementos.extend(
            criar_secao(
                "02",
                "DADOS DO LIVRO E EXEMPLAR",
                "Identificação do material bibliográfico solicitado",
                [
                    ("Título do livro", getattr(livro, "titulo", None)),
                    ("Código do exemplar", getattr(exemplar, "codigo", None)),
                    ("Localização", getattr(exemplar, "localizacao", None)),
                    ("Estado do exemplar", estado_exemplar),
                    ("Número do pedido", pedido.pk),
                ],
            )
        )

        # -------------------------------------------------
        # 03 - SOLICITACAO
        # -------------------------------------------------

        elementos.extend(
            criar_secao(
                "03",
                "DADOS DA SOLICITAÇÃO",
                "Registo, decisão e acompanhamento do pedido",
                [
                    ("Referência", pedido.referencia),
                    ("Data da solicitação",
                     data_pdf(getattr(pedido, "data_solicitacao", None), True)),
                    ("Estado actual", estado_pedido, True),
                    ("Funcionário responsável",
                     funcionario if funcionario else "Não atribuído"),
                    ("Data da decisão",
                     data_pdf(getattr(pedido, "data_decisao", None), True)),
                    ("Data da conclusão",
                     data_pdf(getattr(pedido, "data_conclusao", None), True)),
                ],
            )
        )

        # -------------------------------------------------
        # 04 - EMPRESTIMO, QUANDO EXISTIR
        # -------------------------------------------------

        if emprestimo:
            data_prevista = (
                getattr(emprestimo, "data_prevista", None)
                or getattr(emprestimo, "data_devolucao_prevista", None)
            )

            elementos.extend(
                criar_secao(
                    "04",
                    "DADOS DO EMPRÉSTIMO",
                    "Informações relativas à cedência do exemplar",
                    [
                        ("Número do empréstimo", emprestimo.pk),
                        ("Data do empréstimo",
                         data_pdf(getattr(emprestimo, "data_emprestimo", None))),
                        ("Data prevista de devolução",
                         data_pdf(data_prevista)),
                        ("Estado do empréstimo",
                         obter_estado(emprestimo), True),
                    ],
                )
            )

        # -------------------------------------------------
        # VERIFICACAO DIGITAL E QR CODE
        # -------------------------------------------------

        imagem_qr_pdf = Image(
            BytesIO(base64.b64decode(qr_base64)),
            width=2.8 * cm,
            height=2.8 * cm,
        )

        texto_verificacao = [
            Paragraph(
                "VERIFICAÇÃO DIGITAL",
                ParagraphStyle(
                    "ISPMVerificacao",
                    parent=estilo_secao,
                    textColor=cor_primaria,
                ),
            ),
            Spacer(1, 5),
            paragrafo_pdf(
                "Leia o QR Code para consultar a ficha digital e confirmar "
                "a referência desta solicitação no sistema da Biblioteca ISPM."
            ),
            Spacer(1, 5),
            Paragraph(
                f"<b>Referência:</b> {_pdf_texto(pedido.referencia)}",
                estilo_normal,
            ),
            Spacer(1, 3),
            Paragraph(
                "Documento institucional de consulta e acompanhamento.",
                estilo_pequeno,
            ),
        ]

        tabela_verificacao = Table(
            [[texto_verificacao, imagem_qr_pdf]],
            colWidths=[largura_util - 3.6 * cm, 3.6 * cm],
        )

        tabela_verificacao.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cor_clara),
            ("BOX", (0, 0), (-1, -1), 0.7, cor_borda),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (1, 0), (1, 0), "CENTER"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))

        elementos.append(tabela_verificacao)
        elementos.append(Spacer(1, 0.25 * cm))

        # -------------------------------------------------
        # NOTA INSTITUCIONAL
        # -------------------------------------------------

        aviso = (
            "<b>NOTA IMPORTANTE</b><br/>"
            "Esta ficha identifica uma solicitação de empréstimo e não "
            "substitui a confirmação presencial da entrega do exemplar. "
            "A entrega apenas é considerada concluída após validação por "
            "um funcionário autorizado da Biblioteca. A identificação "
            "do leitor poderá ser confirmada através da fotografia e/ou "
            "do cartão institucional."
        )

        tabela_aviso = Table(
            [[
                Paragraph("!", ParagraphStyle(
                    "ISPMAviso",
                    fontName="Helvetica-Bold",
                    fontSize=17,
                    leading=20,
                    textColor=cor_primaria,
                    alignment=TA_CENTER,
                )),
                Paragraph(aviso, estilo_pequeno),
            ]],
            colWidths=[0.9 * cm, largura_util - 0.9 * cm],
        )

        tabela_aviso.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cor_clara),
            ("BOX", (0, 0), (-1, -1), 0.5, cor_borda),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))

        elementos.append(tabela_aviso)
        elementos.append(Spacer(1, 0.35 * cm))

        # -------------------------------------------------
        # RODAPE INSTITUCIONAL
        # -------------------------------------------------

        rodape = Table(
            [[
                [
                    Paragraph(
                        "BIBLIOTECA DO INSTITUTO SUPERIOR POLITÉCNICO DO MOXICO",
                        ParagraphStyle(
                            "ISPMRodapeTitulo",
                            fontName="Helvetica-Bold",
                            fontSize=7,
                            leading=9,
                            textColor=cor_branca,
                        ),
                    ),
                    Paragraph(
                        "Sistema Digital de Gestão da Biblioteca ISPM",
                        ParagraphStyle(
                            "ISPMRodapeTexto",
                            fontName="Helvetica",
                            fontSize=6.5,
                            leading=8,
                            textColor=colors.HexColor("#eadde5"),
                        ),
                    ),
                ],
                Paragraph(
                    _pdf_texto(pedido.referencia),
                    ParagraphStyle(
                        "ISPMRodapeRef",
                        fontName="Helvetica-Bold",
                        fontSize=7,
                        leading=9,
                        textColor=cor_branca,
                        alignment=TA_CENTER,
                    ),
                ),
            ]],
            colWidths=[largura_util * 0.76, largura_util * 0.24],
        )

        rodape.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cor_escura),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))

        elementos.append(rodape)

        # -------------------------------------------------
        # AJUSTE FINAL PARA UMA FOLHA A4
        # -------------------------------------------------

        conteudo_ajustado = KeepInFrame(
            documento.width,
            documento.height,
            elementos,
            mode="shrink",
            hAlign="CENTER",
            vAlign="TOP",
        )

        documento.build([conteudo_ajustado])

        pdf_buffer.seek(0)

        resposta = HttpResponse(
            pdf_buffer.getvalue(),
            content_type="application/pdf",
        )

        resposta["Content-Disposition"] = (
            f'attachment; filename="ficha_solicitacao_'
            f'{pedido.referencia}.pdf"'
        )

        return resposta


    return render(
        request,
        "circulacao/solicitacao_emprestimo_ficha.html",
        contexto,
    )
# =========================================================
# SOLICITAÃ‡Ã•ES â€” APROVAR
# =========================================================



# =========================================================
# SOLICITACOES DE EMPRESTIMO ? CRIAR
# =========================================================

@login_required
@require_POST
@transaction.atomic
def solicitacao_emprestimo_criar(request, livro_id):
    if not leitor_pode_solicitar(request.user):
        raise PermissionDenied(
            "Apenas estudantes e docentes activos podem solicitar emprestimos."
        )

    livro = get_object_or_404(Livro, pk=livro_id)
    form = SolicitarEmprestimoForm(request.POST, livro=livro)

    if not form.is_valid():
        messages.error(
            request,
            "Nao foi possivel registar o pedido. Verifique os dados.",
        )
        return redirect("solicitacao_emprestimo_lista")

    exemplar_id = form.cleaned_data["exemplar"].pk

    exemplar = get_object_or_404(
        Exemplar.objects.select_for_update(),
        pk=exemplar_id,
        livro=livro,
    )

    if not verificar_exemplar_disponivel(exemplar):
        messages.error(
            request,
            "Este exemplar ja nao esta disponivel.",
        )
        return redirect("solicitacao_emprestimo_lista")

    pedido_existente = SolicitacaoEmprestimo.objects.filter(
        leitor=request.user,
        exemplar=exemplar,
        estado__in=("pendente", "aprovada"),
    ).exists()

    if pedido_existente:
        messages.warning(
            request,
            "Ja existe um pedido pendente ou aprovado para este exemplar.",
        )
        return redirect("solicitacao_emprestimo_lista")

    pedido = SolicitacaoEmprestimo.objects.create(
        leitor=request.user,
        exemplar=exemplar,
        observacoes=form.cleaned_data.get("observacoes") or None,
        estado="pendente",
    )

    notificar_equipa_novo_pedido_emprestimo(pedido)

    messages.success(
        request,
        f"Pedido {pedido.referencia} registado com sucesso.",
    )

    return redirect(
        "solicitacao_emprestimo_detalhe",
        pk=pedido.pk,
    )


# =========================================================
# SOLICITACOES DE EMPRESTIMO ? LISTA
# =========================================================

@login_required
def solicitacao_emprestimo_lista(request):
    pedidos, pode_gerir = obter_pedidos_do_utilizador(request.user)

    pedidos = pedidos.select_related(
        "leitor",
        "exemplar",
        "exemplar__livro",
        "funcionario",
    ).order_by("-data_solicitacao")

    total_pedidos = pedidos.count()
    total_pendentes = pedidos.filter(estado="pendente").count()
    total_aprovados = pedidos.filter(estado="aprovada").count()
    total_concluidos = pedidos.filter(estado="concluida").count()

    pesquisa = request.GET.get("pesquisa", "").strip()
    estado_seleccionado = request.GET.get("estado", "").strip()

    if pesquisa:
        pedidos = pedidos.filter(
            Q(leitor__nome_completo__icontains=pesquisa)
            | Q(leitor__nome_utilizador__icontains=pesquisa)
            | Q(leitor__username__icontains=pesquisa)
            | Q(exemplar__codigo__icontains=pesquisa)
            | Q(exemplar__livro__titulo__icontains=pesquisa)
            | Q(referencia__icontains=pesquisa)
        )

    estados_validos = (
        "pendente",
        "aprovada",
        "rejeitada",
        "cancelada",
        "concluida",
    )

    if estado_seleccionado in estados_validos:
        pedidos = pedidos.filter(estado=estado_seleccionado)
    else:
        estado_seleccionado = ""

    contexto = {
        "pedidos": pedidos,
        "pode_gerir": pode_gerir,
        "total_pedidos": total_pedidos,
        "total_pendentes": total_pendentes,
        "total_aprovados": total_aprovados,
        "total_concluidos": total_concluidos,
        "pesquisa": pesquisa,
        "estado_seleccionado": estado_seleccionado,
    }

    return render(
        request,
        "circulacao/solicitacao_emprestimo_lista.html",
        contexto,
    )


# =========================================================
# SOLICITACOES DE EMPRESTIMO ? DETALHE
# =========================================================

@login_required
def solicitacao_emprestimo_detalhe(request, pk):
    pedidos, pode_gerir = obter_pedidos_do_utilizador(request.user)

    pedido = get_object_or_404(
        pedidos.select_related(
            "leitor",
            "exemplar",
            "exemplar__livro",
            "funcionario",
        ),
        pk=pk,
    )

    contexto = contexto_detalhe_solicitacao(
        pedido,
        request.user,
        request=request,
    )

    contexto["pode_gerir"] = pode_gerir
    contexto["emprestimo"] = obter_emprestimo_da_solicitacao(pedido)

    return render(
        request,
        "circulacao/solicitacao_emprestimo_detalhe.html",
        contexto,
    )


# =========================================================
# LEITURAS PRESENCIAIS ? LISTA
# =========================================================

@funcionario_required
def leitura_lista(request):
    leituras = LeituraPresencial.objects.select_related(
        "leitor",
        "exemplar",
        "exemplar__livro",
        "funcionario",
    ).order_by("-hora_inicio")

    pesquisa = request.GET.get("pesquisa", "").strip()

    if pesquisa:
        leituras = leituras.filter(
            Q(leitor__nome_completo__icontains=pesquisa)
            | Q(leitor__nome_utilizador__icontains=pesquisa)
            | Q(leitor__username__icontains=pesquisa)
            | Q(exemplar__codigo__icontains=pesquisa)
            | Q(exemplar__livro__titulo__icontains=pesquisa)
        )

    contexto = {
        "leituras": leituras,
        "pesquisa": pesquisa,
        "total_leituras": leituras.count(),
        "leituras_activas": leituras.filter(
            hora_fim__isnull=True
        ).count(),
        "leituras_terminadas": leituras.filter(
            hora_fim__isnull=False
        ).count(),
    }

    return render(
        request,
        "circulacao/leitura_lista.html",
        contexto,
    )


# =========================================================
# LEITURAS PRESENCIAIS ? CRIAR
# =========================================================

@funcionario_required
def leitura_criar(request):
    if request.method == "POST":
        form = LeituraPresencialForm(request.POST)

        if form.is_valid():
            exemplar_id = form.cleaned_data["exemplar"].pk

            with transaction.atomic():
                exemplar = get_object_or_404(
                    Exemplar.objects.select_for_update(),
                    pk=exemplar_id,
                )

                if not verificar_exemplar_disponivel(exemplar):
                    form.add_error(
                        "exemplar",
                        "Este exemplar ja nao esta disponivel.",
                    )
                else:
                    leitura = form.save(commit=False)
                    leitura.funcionario = request.user
                    leitura.exemplar = exemplar
                    leitura.hora_inicio = timezone.now()
                    leitura.hora_fim = None
                    leitura.save()

                    messages.success(
                        request,
                        "Leitura presencial registada com sucesso.",
                    )

                    return redirect(
                        "leitura_detalhe",
                        pk=leitura.pk,
                    )
    else:
        form = LeituraPresencialForm()

    return render(
        request,
        "circulacao/leitura_form.html",
        {"form": form},
    )


# =========================================================
# LEITURAS PRESENCIAIS ? DETALHE
# =========================================================

@funcionario_required
def leitura_detalhe(request, pk):
    leitura = get_object_or_404(
        LeituraPresencial.objects.select_related(
            "leitor",
            "exemplar",
            "exemplar__livro",
            "funcionario",
        ),
        pk=pk,
    )

    return render(
        request,
        "circulacao/leitura_detalhe.html",
        {"leitura": leitura},
    )


# =========================================================
# LEITURAS PRESENCIAIS ? TERMINAR
# =========================================================

@funcionario_required
@require_POST
@transaction.atomic
def leitura_terminar(request, pk):
    leitura = get_object_or_404(
        LeituraPresencial.objects.select_for_update(),
        pk=pk,
    )

    if leitura.hora_fim is not None:
        messages.warning(
            request,
            "Esta leitura presencial ja foi terminada.",
        )
        return redirect("leitura_detalhe", pk=pk)

    leitura.hora_fim = timezone.now()
    leitura.save(update_fields=["hora_fim"])

    messages.success(
        request,
        "Leitura presencial terminada com sucesso.",
    )

    return redirect("leitura_detalhe", pk=pk)



@funcionario_required
@require_POST
@transaction.atomic
def solicitacao_emprestimo_aprovar(request, pk):
    pedido_inicial = get_object_or_404(
        SolicitacaoEmprestimo,
        pk=pk,
    )

    exemplar = get_object_or_404(
        Exemplar.objects.select_for_update(),
        pk=pedido_inicial.exemplar_id,
    )

    pedido = get_object_or_404(
        SolicitacaoEmprestimo.objects.select_for_update(),
        pk=pk,
    )

    if pedido.estado != "pendente":
        messages.warning(
            request,
            "Este pedido jÃ¡ foi analisado e nÃ£o pode ser aprovado novamente.",
        )

        return redirect(
            "solicitacao_emprestimo_detalhe",
            pk=pedido.pk,
        )

    outra_aprovacao = SolicitacaoEmprestimo.objects.filter(
        exemplar=exemplar,
        estado="aprovada",
    ).exclude(pk=pedido.pk).exists()

    if not verificar_exemplar_disponivel(exemplar) or outra_aprovacao:
        messages.error(
            request,
            "NÃ£o Ã© possÃ­vel aprovar: o exemplar jÃ¡ nÃ£o estÃ¡ disponÃ­vel.",
        )

        return redirect(
            "solicitacao_emprestimo_detalhe",
            pk=pedido.pk,
        )

    pedido.estado = "aprovada"
    pedido.funcionario = request.user
    pedido.data_decisao = timezone.now()
    pedido.parecer_funcionario = obter_parecer_do_post(request)

    pedido.save(
        update_fields=[
            "estado",
            "funcionario",
            "data_decisao",
            "parecer_funcionario",
        ]
    )

    notificar_estado_solicitacao_emprestimo(
        pedido,
        "aprovada",
    )

    messages.success(
        request,
        (
            "Pedido aprovado. Apresente a ficha digital "
            "na biblioteca para a entrega fÃ­sica do exemplar."
        ),
    )

    return redirect(
        "solicitacao_emprestimo_detalhe",
        pk=pedido.pk,
    )


# =========================================================
# SOLICITAÃ‡Ã•ES â€” REJEITAR
# =========================================================

@funcionario_required
@require_POST
@transaction.atomic
def solicitacao_emprestimo_rejeitar(request, pk):
    pedido = get_object_or_404(
        SolicitacaoEmprestimo.objects.select_for_update(),
        pk=pk,
    )

    if pedido.estado != "pendente":
        messages.warning(
            request,
            "SÃ³ Ã© possÃ­vel rejeitar pedidos que estejam pendentes.",
        )

        return redirect(
            "solicitacao_emprestimo_detalhe",
            pk=pedido.pk,
        )

    pedido.estado = "rejeitada"
    pedido.funcionario = request.user
    pedido.data_decisao = timezone.now()
    pedido.parecer_funcionario = obter_parecer_do_post(request)

    pedido.save(
        update_fields=[
            "estado",
            "funcionario",
            "data_decisao",
            "parecer_funcionario",
        ]
    )

    notificar_estado_solicitacao_emprestimo(
        pedido,
        "rejeitada",
    )

    messages.success(request, "Pedido rejeitado.")

    return redirect(
        "solicitacao_emprestimo_detalhe",
        pk=pedido.pk,
    )


# =========================================================
# SOLICITAÃ‡Ã•ES â€” CANCELAR
# =========================================================

@login_required
@require_POST
@transaction.atomic
def solicitacao_emprestimo_cancelar(request, pk):
    pedido = get_object_or_404(
        SolicitacaoEmprestimo.objects.select_for_update(),
        pk=pk,
    )

    if (
        request.user.perfil_id not in (3, 4)
        or pedido.leitor_id != request.user.pk
    ):
        raise PermissionDenied(
            "SÃ³ pode cancelar os seus prÃ³prios pedidos."
        )

    if pedido.estado != "pendente":
        messages.warning(
            request,
            "SÃ³ pode cancelar pedidos que ainda estejam pendentes.",
        )

        return redirect(
            "solicitacao_emprestimo_detalhe",
            pk=pedido.pk,
        )

    pedido.estado = "cancelada"
    pedido.data_decisao = timezone.now()

    pedido.save(
        update_fields=["estado", "data_decisao"]
    )

    messages.success(
        request,
        "Pedido cancelado com sucesso.",
    )

    return redirect("solicitacao_emprestimo_lista")


# =========================================================
# SOLICITAÃ‡Ã•ES â€” CONFIRMAR ENTREGA FÃSICA
# =========================================================

@funcionario_required
@require_POST
@transaction.atomic
def solicitacao_emprestimo_confirmar_entrega(request, pk):
    pedido_inicial = get_object_or_404(
        SolicitacaoEmprestimo,
        pk=pk,
    )

    exemplar = get_object_or_404(
        Exemplar.objects.select_for_update(),
        pk=pedido_inicial.exemplar_id,
    )

    pedido = get_object_or_404(
        SolicitacaoEmprestimo.objects.select_for_update(),
        pk=pk,
    )

    form = ConfirmarEntregaForm(request.POST)

    if pedido.estado != "aprovada":
        messages.error(
            request,
            "A entrega sÃ³ pode ser confirmada para pedidos aprovados.",
        )

        return redirect(
            "solicitacao_emprestimo_detalhe",
            pk=pedido.pk,
        )

    if not form.is_valid():
        contexto = contexto_detalhe_solicitacao(
            pedido,
            request.user,
            form,
            request=request,
        )

        contexto["emprestimo"] = None

        return render(
            request,
            "circulacao/solicitacao_emprestimo_detalhe.html",
            contexto,
            status=400,
        )

    if not verificar_exemplar_disponivel(exemplar):
        messages.error(
            request,
            (
                "NÃ£o Ã© possÃ­vel confirmar a entrega: "
                "o exemplar jÃ¡ nÃ£o estÃ¡ disponÃ­vel."
            ),
        )

        return redirect(
            "solicitacao_emprestimo_detalhe",
            pk=pedido.pk,
        )

    # Registar o emprÃ©stimo apenas depois da entrega fÃ­sica.
    data_entrega = timezone.now()

    emprestimo = Emprestimo.objects.create(
        leitor=pedido.leitor,
        exemplar=exemplar,
        funcionario=request.user,
        data_emprestimo=data_entrega,
        data_prevista=form.cleaned_data["data_prevista"],
        observacoes=(
            form.cleaned_data.get("observacoes")
            or pedido.observacoes
        ),
        estado="activo",
    )

    exemplar.estado = "emprestado"
    exemplar.save(update_fields=["estado"])

    pedido.estado = "concluida"
    pedido.funcionario = request.user
    pedido.data_conclusao = timezone.now()

    pedido.save(
        update_fields=[
            "estado",
            "funcionario",
            "data_conclusao",
        ]
    )

    messages.success(
        request,
        (
            "Entrega confirmada e emprÃ©stimo registado "
            "com sucesso."
        ),
    )

    return redirect(
        "emprestimo_detalhe",
        pk=emprestimo.pk,
    )


