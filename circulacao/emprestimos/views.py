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
from circulacao.multas.models import Multa
from notificacoes.services import (
    notificar_funcionarios_novo_evento,
    notificar_estado_solicitacao_emprestimo,
)
from circulacao.models import (
    Emprestimo,
    LeituraPresencial,
    SolicitacaoEmprestimo,
)
from circulacao.forms import (
    EmprestimoForm,
    LeituraPresencialForm,
    SolicitarEmprestimoForm,
    ConfirmarEntregaForm,
)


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


def obter_multa_do_emprestimo(emprestimo):
    """ObtÃ©m a multa associada ao emprÃ©stimo, se existir."""

    try:
        return emprestimo.multa
    except Multa.DoesNotExist:
        return None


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
