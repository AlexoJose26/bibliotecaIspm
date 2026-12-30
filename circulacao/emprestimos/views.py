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
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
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
    """Permite acesso apenas a administradores e bibliotecÃƒÂ¡rios."""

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
    """Apenas estudantes e docentes activos podem solicitar emprÃƒÂ©stimos."""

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
    FuncionÃƒÂ¡rios autorizados consultam todos os pedidos.
    Estudantes e docentes consultam apenas os seus pedidos.
    """

    if user.perfil_id in (1, 2):
        return SolicitacaoEmprestimo.objects.all(), True

    if user.perfil_id in (3, 4):
        return SolicitacaoEmprestimo.objects.filter(leitor=user), False

    raise PermissionDenied(
        "NÃƒÂ£o tem permissÃƒÂ£o para consultar os pedidos de emprÃƒÂ©stimo."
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
    """Aceita os dois nomes usados no formulÃƒÂ¡rio."""

    return (
        request.POST.get("parecer_funcionario")
        or request.POST.get("parecer")
        or ""
    ).strip()[:255] or None


def obter_emprestimo_da_solicitacao(pedido):
    """Localiza o emprÃƒÂ©stimo criado na confirmaÃƒÂ§ÃƒÂ£o da entrega."""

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
    """ObtÃƒÂ©m a multa associada ao emprÃƒÂ©stimo, se existir."""

    try:
        return emprestimo.multa
    except Multa.DoesNotExist:
        return None


def _pdf_texto(valor, substituto="NÃƒÂ£o registado"):
    """Converte valores em texto seguro para o ReportLab."""

    if valor is None or valor == "":
        valor = substituto

    texto = xml_escape(str(valor))
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")
    texto = texto.replace("\n", "<br/>")

    return texto


def _pdf_data(valor, formato="%d/%m/%Y"):
    """Formata datas sem provocar erros quando o valor ÃƒÂ© None."""

    if not valor:
        return "NÃƒÂ£o registada"

    try:
        if timezone.is_aware(valor):
            valor = timezone.localtime(valor)

        return valor.strftime(formato)

    except (AttributeError, TypeError, ValueError):
        return str(valor)


def _pdf_paragrafo(valor, estilo, substituto="NÃƒÂ£o registado"):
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
    Gera uma ficha de emprÃƒÂ©stimo institucional em PDF A4.

    O conteÃƒÂºdo principal ocupa a ÃƒÂ¡rea superior da pÃƒÂ¡gina.
    As assinaturas e o rodapÃƒÂ© sÃƒÂ£o desenhados numa posiÃƒÂ§ÃƒÂ£o
    fixa na parte inferior da folha.
    """

    buffer = BytesIO()

    # -----------------------------------------------------
    # DIMENSÃƒâ€¢ES E CORES
    # -----------------------------------------------------

    margem_esquerda = 0.75 * cm
    margem_direita = 0.75 * cm
    margem_superior = 0.75 * cm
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
        title=f"Ficha de Empréstimo {emprestimo.id_emprestimo}",
        author="Biblioteca ISPM",
        subject="Ficha de circulação bibliotecária",
    )

    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import reportlab
    import os

    pasta_fontes_pdf = os.path.join(
        os.path.dirname(reportlab.__file__), 'fonts'
    )
    if 'ISPM-Vera' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(
            'ISPM-Vera', os.path.join(pasta_fontes_pdf, 'Vera.ttf')
        ))
    if 'ISPM-Vera-Bold' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(
            'ISPM-Vera-Bold', os.path.join(pasta_fontes_pdf, 'VeraBd.ttf')
        ))
    pdfmetrics.registerFontFamily(
        'ISPM-Vera', normal='ISPM-Vera', bold='ISPM-Vera-Bold',
        italic='ISPM-Vera', boldItalic='ISPM-Vera-Bold'
    )

    estilos = getSampleStyleSheet()

    # -----------------------------------------------------
    # ESTILOS TIPOGRÃƒÂFICOS
    # -----------------------------------------------------

    estilo_titulo = ParagraphStyle(
        "FichaTituloISPM",
        parent=estilos["Title"],
        fontName="ISPM-Vera-Bold",
        fontSize=15,
        leading=18,
        textColor=cor_principal,
        alignment=TA_LEFT,
        spaceAfter=3,
    )

    estilo_subtitulo = ParagraphStyle(
        "FichaSubtituloISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera",
        fontSize=7.5,
        leading=10,
        textColor=cor_secundaria,
    )

    estilo_tipo = ParagraphStyle(
        "FichaTipoISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera-Bold",
        fontSize=7,
        leading=9,
        textColor=cor_principal,
        alignment=TA_CENTER,
    )

    estilo_tipo_destaque = ParagraphStyle(
        "FichaTipoDestaqueISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera-Bold",
        fontSize=10,
        leading=13,
        textColor=cor_escura,
        alignment=TA_CENTER,
    )

    estilo_secao = ParagraphStyle(
        "FichaSecaoISPM",
        parent=estilos["Heading2"],
        fontName="ISPM-Vera-Bold",
        fontSize=8.5,
        leading=11,
        textColor=cor_principal,
        spaceBefore=4,
        spaceAfter=4,
    )

    estilo_rotulo = ParagraphStyle(
        "FichaRotuloISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera",
        fontSize=7,
        leading=9,
        textColor=cor_secundaria,
    )

    estilo_valor = ParagraphStyle(
        "FichaValorISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera-Bold",
        fontSize=7.5,
        leading=10,
        textColor=cor_texto,
    )

    estilo_normal = ParagraphStyle(
        "FichaNormalISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera",
        fontSize=7.5,
        leading=10,
        textColor=cor_texto,
    )

    estilo_pequeno = ParagraphStyle(
        "FichaPequenoISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera",
        fontSize=6.5,
        leading=8,
        textColor=cor_secundaria,
        alignment=TA_CENTER,
    )

    estilo_centro = ParagraphStyle(
        "FichaCentroISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera",
        fontSize=7.5,
        leading=9,
        alignment=TA_CENTER,
        textColor=cor_texto,
    )

    elementos = []

    # -----------------------------------------------------
    # DADOS DO EMPRÃƒâ€°STIMO
    # -----------------------------------------------------

    leitor = emprestimo.leitor
    exemplar = emprestimo.exemplar
    livro = exemplar.livro
    funcionario = emprestimo.funcionario

    nome_leitor = (
        getattr(leitor, "nome_completo", None)
        or getattr(leitor, "nome_utilizador", None)
        or "Leitor não identificado"
    )

    nome_utilizador = (
        getattr(leitor, "nome_utilizador", None)
        or "Não registado"
    )

    nome_funcionario = (
        getattr(funcionario, "nome_completo", None)
        or getattr(funcionario, "nome_utilizador", None)
        or "Funcionário não identificado"
    )

    titulo_livro = getattr(
        livro,
        "titulo",
        "Livro não identificado",
    )

    codigo_exemplar = getattr(
        exemplar,
        "codigo",
        "Não registado",
    )

    if emprestimo.data_devolucao:
        estado_emprestimo = "Devolvido"
    elif emprestimo.data_prevista < timezone.localdate():
        estado_emprestimo = "Em atraso"
    else:
        estado_emprestimo = "Em curso"

    data_emissao = timezone.localtime(timezone.now())

    # -----------------------------------------------------
    # CABEÃƒâ€¡ALHO INSTITUCIONAL
    # -----------------------------------------------------

    # ISPM-PDF-EMPRESTIMO-ESTILO-SOLICITACAO-20261224
    # CABECALHO INSTITUCIONAL E TITULO

    from pathlib import Path
    from django.conf import settings

    estilo_marca_pdf = ParagraphStyle(
        "MarcaEmprestimoPDF",
        parent=estilos["Normal"],
        fontName="ISPM-Vera-Bold",
        fontSize=12,
        leading=15,
        textColor=cor_branco,
    )

    estilo_marca_secundaria_pdf = ParagraphStyle(
        "MarcaSecundariaEmprestimoPDF",
        parent=estilos["Normal"],
        fontName="ISPM-Vera",
        fontSize=7,
        leading=9,
        textColor=cor_branco,
    )

    estilo_documento_pdf = ParagraphStyle(
        "DocumentoEmprestimoPDF",
        parent=estilos["Normal"],
        fontName="ISPM-Vera-Bold",
        fontSize=6.5,
        leading=8,
        alignment=TA_RIGHT,
        textColor=cor_branco,
    )

    estilo_documento_titulo_pdf = ParagraphStyle(
        "DocumentoTituloEmprestimoPDF",
        parent=estilos["Normal"],
        fontName="ISPM-Vera-Bold",
        fontSize=10,
        leading=13,
        alignment=TA_RIGHT,
        textColor=cor_branco,
    )

    estilo_documento_detalhe_pdf = ParagraphStyle(
        "DocumentoDetalheEmprestimoPDF",
        parent=estilos["Normal"],
        fontName="ISPM-Vera",
        fontSize=6.5,
        leading=8,
        alignment=TA_RIGHT,
        textColor=cor_branco,
    )

    caminho_logo = (
        Path(settings.BASE_DIR)
        / "static"
        / "img"
        / "ispm-logo.png"
    )

    if caminho_logo.is_file():
        try:
            logo_pdf = Image(
                str(caminho_logo),
                width=1.65 * cm,
                height=1.15 * cm,
                kind="proportional",
            )
            logo_pdf.hAlign = "CENTER"
            celula_logo = logo_pdf
        except Exception:
            celula_logo = Paragraph(
                "ISPM",
                estilo_marca_pdf,
            )
    else:
        celula_logo = Paragraph(
            "ISPM",
            estilo_marca_pdf,
        )

    bloco_marca_pdf = [
        Paragraph("BIBLIOTECA ISPM", estilo_marca_pdf),
        Spacer(1, 3),
        Paragraph(
            "Instituto Superior Politécnico do Moxico",
            estilo_marca_secundaria_pdf,
        ),
        Paragraph(
            "Serviços de Biblioteca e Documentação",
            estilo_marca_secundaria_pdf,
        ),
    ]

    bloco_documento_pdf = [
        Paragraph(
            "DOCUMENTO DE CIRCULAÇÃO",
            estilo_documento_pdf,
        ),
        Spacer(1, 4),
        Paragraph(
            "FICHA DE EMPRÉSTIMO",
            estilo_documento_titulo_pdf,
        ),
        Spacer(1, 3),
        Paragraph(
            f"Registo n.º {xml_escape(str(emprestimo.id_emprestimo))}",
            estilo_documento_detalhe_pdf,
        ),
    ]

    tabela_cabecalho = Table(
        [[
            celula_logo,
            bloco_marca_pdf,
            bloco_documento_pdf,
        ]],
        colWidths=[
            2.0 * cm,
            largura_util * 0.48,
            largura_util - (2.0 * cm) - (largura_util * 0.48),
        ],
    )

    tabela_cabecalho.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cor_escura),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (0, 0), "CENTER"),
            ("ALIGN", (2, 0), (2, 0), "RIGHT"),
            ("LEFTPADDING", (0, 0), (-1, -1), 9),
            ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ])
    )

    elementos.append(tabela_cabecalho)
    elementos.append(Spacer(1, 7))

    estilo_faixa_titulo_pdf = ParagraphStyle(
        "FaixaTituloEmprestimoPDF",
        parent=estilos["Normal"],
        fontName="ISPM-Vera-Bold",
        fontSize=11,
        leading=14,
        textColor=cor_escura,
    )

    estilo_faixa_descricao_pdf = ParagraphStyle(
        "FaixaDescricaoEmprestimoPDF",
        parent=estilos["Normal"],
        fontName="ISPM-Vera",
        fontSize=7,
        leading=9,
        textColor=cor_secundaria,
    )

    faixa_titulo = Table(
        [[
            Paragraph(
                "FICHA DIGITAL DE EMPRÉSTIMO",
                estilo_faixa_titulo_pdf,
            ),
            Paragraph(
                "Registo de circulacao bibliotecaria",
                estilo_faixa_descricao_pdf,
            ),
        ]],
        colWidths=[
            largura_util * 0.62,
            largura_util * 0.38,
        ],
    )

    faixa_titulo.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), cor_fundo),
            ("BOX", (0, 0), (-1, -1), 0.6, cor_linha),
            ("LINEBEFORE", (0, 0), (0, -1), 3, cor_principal),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ])
    )

    elementos.append(faixa_titulo)
    elementos.append(Spacer(1, 7))

    dados_referencia = [
        [
            _pdf_paragrafo("REFERÊNCIA DO EMPRÉSTIMO", estilo_rotulo),
            _pdf_paragrafo("ESTADO", estilo_rotulo),
            _pdf_paragrafo("DATA DE EMISSÃO", estilo_rotulo),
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
    elementos.append(Spacer(1, 7))

    # -----------------------------------------------------
    # FUNÃƒâ€¡ÃƒÆ’O DE CRIAÃƒâ€¡ÃƒÆ’O DAS SECÃƒâ€¡Ãƒâ€¢ES
    # -----------------------------------------------------

    # FUNCOES DE SECCAO E GRELHA DE CAMPOS

    estilo_secao_cabecalho_pdf = ParagraphStyle(
        "SecaoCabecalhoEmprestimoPDF",
        parent=estilos["Normal"],
        fontName="ISPM-Vera-Bold",
        fontSize=8.5,
        leading=11,
        textColor=cor_branco,
    )

    estilo_secao_descricao_pdf = ParagraphStyle(
        "SecaoDescricaoEmprestimoPDF",
        parent=estilos["Normal"],
        fontName="ISPM-Vera",
        fontSize=6.5,
        leading=8,
        textColor=cor_branco,
    )

    def criar_cabecalho_secao(numero, titulo, descricao=""):
        if numero:
            texto_titulo = (
                f"<b>{xml_escape(str(numero))}</b> &nbsp; "
                f"{xml_escape(str(titulo))}"
            )
        else:
            texto_titulo = xml_escape(str(titulo))

        conteudo_cabecalho = [
            Paragraph(texto_titulo, estilo_secao_cabecalho_pdf)
        ]

        if descricao:
            conteudo_cabecalho.append(
                Paragraph(
                    xml_escape(str(descricao)),
                    estilo_secao_descricao_pdf,
                )
            )

        cabecalho = Table(
            [[conteudo_cabecalho]],
            colWidths=[largura_util],
        )

        cabecalho.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), cor_principal),
                ("BOX", (0, 0), (-1, -1), 0.5, cor_principal),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ])
        )

        return cabecalho

    def criar_tabela_campos(campos, largura_disponivel=None):
        largura_coluna = (largura_disponivel or largura_util) / 2
        cartoes = []

        for rotulo, valor in campos:
            cartao = Table(
                [[Paragraph(_pdf_texto(rotulo), estilo_rotulo)],
                 [Paragraph(_pdf_texto(valor), estilo_valor)]],
                colWidths=[largura_coluna - 6],
            )

            cartao.setStyle(
                TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), cor_branco),
                    ("BOX", (0, 0), (-1, -1), 0.55, cor_linha),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ])
            )

            cartoes.append(cartao)

        linhas_cartoes = []

        for indice in range(0, len(cartoes), 2):
            linha = cartoes[indice:indice + 2]

            if len(linha) == 1:
                linha.append("")

            linhas_cartoes.append(linha)

        if not linhas_cartoes:
            return Table([[""]], colWidths=[largura_util])

        tabela = Table(
            linhas_cartoes,
            colWidths=[largura_coluna, largura_coluna],
        )

        tabela.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ])
        )

        return tabela

    def adicionar_secao(numero, titulo, campos):
        descricoes = {
            "01": "Identificação e dados de registo do leitor.",
            "02": "Informações da obra e do exemplar associado.",
            "03": "Datas e responsável pelo processo de circulação.",
        }

        elementos.append(
            criar_cabecalho_secao(
                numero,
                titulo,
                descricoes.get(str(numero), ""),
            )
        )

        elementos.append(Spacer(1, 3))
        elementos.append(criar_tabela_campos(campos))
        elementos.append(Spacer(1, 5))

    # -----------------------------------------------------
    # 01 - IDENTIFICAÃƒâ€¡ÃƒÆ’O DO LEITOR
    # -----------------------------------------------------

    # -----------------------------------------------------
    # 01 - IDENTIFICACAO DO LEITOR COM FOTOGRAFIA
    # -----------------------------------------------------

    elementos.append(
        criar_cabecalho_secao(
            "01",
            "Identificação do leitor",
            "Identificação e dados de registo do leitor.",
        )
    )

    elementos.append(Spacer(1, 3))

    fotografia_leitor = _obter_imagem_leitor(leitor)

    if fotografia_leitor is None:
        fotografia_leitor = Paragraph(
            "Sem fotografia",
            estilo_pequeno,
        )

    largura_fotografia = 2.35 * cm
    largura_dados_leitor = largura_util - largura_fotografia

    tabela_dados_leitor = criar_tabela_campos(
        [
            ("Nome completo", nome_leitor),
            ("Nome de utilizador", f"@{nome_utilizador}"),
            ("Número de identificação interna", leitor.pk),
        ],
        largura_disponivel=largura_dados_leitor,
    )

    tabela_identificacao_leitor = Table(
        [[fotografia_leitor, tabela_dados_leitor]],
        colWidths=[
            largura_fotografia,
            largura_dados_leitor,
        ],
    )

    tabela_identificacao_leitor.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (0, 0), "CENTER"),
            ("BACKGROUND", (0, 0), (0, 0), cor_branco),
            ("BOX", (0, 0), (0, 0), 0.55, cor_linha),
            ("LEFTPADDING", (0, 0), (0, 0), 3),
            ("RIGHTPADDING", (0, 0), (0, 0), 3),
            ("TOPPADDING", (0, 0), (0, 0), 4),
            ("BOTTOMPADDING", (0, 0), (0, 0), 4),
            ("LEFTPADDING", (1, 0), (1, 0), 3),
            ("RIGHTPADDING", (1, 0), (1, 0), 0),
            ("TOPPADDING", (1, 0), (1, 0), 0),
            ("BOTTOMPADDING", (1, 0), (1, 0), 0),
        ])
    )

    elementos.append(tabela_identificacao_leitor)
    elementos.append(Spacer(1, 5))

    # -----------------------------------------------------
    # 02 - MATERIAL BIBLIOGRÃƒÂFICO
    # -----------------------------------------------------

    adicionar_secao(
        "02",
        "Identificação do material bibliográfico",
        [
            ("Título do livro", titulo_livro),
            ("Código do exemplar", codigo_exemplar),
            ("Identificação do empréstimo", emprestimo.id_emprestimo),
        ],
    )

    # -----------------------------------------------------
    # 03 - REGISTO DE CIRCULAÃƒâ€¡ÃƒÆ’O
    # -----------------------------------------------------

    adicionar_secao(
        "03",
        "Registo de circulacao",
        [
            (
                "Data do empréstimo",
                _pdf_data(
                    emprestimo.data_emprestimo,
                    "%d/%m/%Y %H:%M",
                ),
            ),
            (
                "Data prevista de devolução",
                _pdf_data(emprestimo.data_prevista),
            ),
            (
                "Data efetiva de devolução",
                _pdf_data(
                    emprestimo.data_devolucao,
                    "%d/%m/%Y %H:%M",
                ),
            ),
            ("Funcionário responsável", nome_funcionario),
        ],
    )

    # -----------------------------------------------------
    # OBSERVAÃƒâ€¡Ãƒâ€¢ES
    # -----------------------------------------------------

    if emprestimo.observacoes:
        elementos.append(
            Paragraph("Observações", estilo_secao)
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
    # 04 - SITUAÃƒâ€¡ÃƒÆ’O DA MULTA
    # -----------------------------------------------------

    elementos.append(criar_cabecalho_secao("04", "Situação da multa", "Informação sobre valores, estado e pagamento."))

    if multa:
        estado_multa = (
            multa.get_estado_display()
            if hasattr(multa, "get_estado_display")
            else getattr(multa, "estado", "Não registado")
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
                "Número da multa",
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

        elementos.append(criar_tabela_campos(campos_multa))

    else:
        tabela_sem_multa = Table(
            [[
                Paragraph(
                    "Não existe multa registada para este empréstimo.",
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
    # DECLARAÃƒâ€¡ÃƒÆ’O INSTITUCIONAL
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
    # ASSINATURAS E RODAPÃƒâ€° FIXOS NA PÃƒÂGINA
    # -----------------------------------------------------

    estilo_assinatura_nome = ParagraphStyle(
        "AssinaturaNomeISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera-Bold",
        fontSize=6.5,
        leading=8,
        textColor=cor_texto,
        alignment=TA_CENTER,
    )

    estilo_rodape_titulo = ParagraphStyle(
        "RodapeTituloISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera-Bold",
        fontSize=8,
        leading=10,
        textColor=cor_principal,
        alignment=TA_CENTER,
    )

    estilo_rodape_texto = ParagraphStyle(
        "RodapeTextoISPM",
        parent=estilos["Normal"],
        fontName="ISPM-Vera",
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

        # RÃƒÂ³tulos das assinaturas
        canvas.setFillColor(cor_texto)
        canvas.setFont("ISPM-Vera-Bold", 7)

        canvas.drawCentredString(
            centro_esquerdo,
            y_rotulo,
            "O leitor",
        )

        canvas.drawCentredString(
            centro_direito,
            y_rotulo,
            "O funcionário responsável",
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

        # Separador do rodapÃƒÂ©
        y_separador = 1.78 * cm

        canvas.setStrokeColor(cor_linha)
        canvas.setLineWidth(0.7)

        canvas.line(
            margem_esquerda,
            y_separador,
            largura_pagina - margem_direita,
            y_separador,
        )

        # RodapÃƒÂ© centralizado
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
                "Documento gerado pelo sistema de gestão bibliotecária.",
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
                f"Empréstimo n.º {xml_escape(str(emprestimo.id_emprestimo))}",
                estilo_rodape_texto,
            ),
            margem_esquerda,
            0.68 * cm,
            largura_util,
            0.25 * cm,
        )

        canvas.restoreState()

    # -----------------------------------------------------
    # AJUSTE DO CONTEÃƒÅ¡DO Ãƒâ‚¬ ÃƒÂREA DISPONÃƒÂVEL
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
        titulo="Nova solicitaÃƒÂ§ÃƒÂ£o de emprÃƒÂ©stimo",
        descricao=(
            f"{leitor.nome_completo} solicitou o emprÃƒÂ©stimo "
            f"do livro Ã‚Â«{livro.titulo}Ã‚Â»."
        ),
        mensagem=(
            "Foi submetida uma nova solicitaÃƒÂ§ÃƒÂ£o de emprÃƒÂ©stimo "
            f"para o livro Ã‚Â«{livro.titulo}Ã‚Â»."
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
            "NÃƒÂ£o tem permissÃƒÂ£o para consultar os emprÃƒÂ©stimos."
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
        "utilizador": request.user,
        "historico_pessoal": not pode_gerir,
    }

    return render(
        request,
        "circulacao/emprestimo_lista.html",
        contexto,
    )


def emprestimo_criar(request):
    """
    Impede o registo directo de empréstimos.

    Os empréstimos efectivos são criados exclusivamente
    após a aprovação e confirmação da entrega do pedido.
    """

    messages.info(
        request,
        "Para obter um empréstimo, deve existir um pedido "
        "submetido por um estudante ou docente e aprovado "
        "por um funcionário da biblioteca.",
    )

    return redirect("solicitacao_emprestimo_lista")

@funcionario_required
def emprestimo_devolver(request, pk):
    """Regista a devoluÃ§Ã£o de um emprÃ©stimo e liberta o exemplar."""

    with transaction.atomic():
        emprestimo = get_object_or_404(
            Emprestimo.objects.select_for_update(),
            pk=pk,
        )

        if emprestimo.data_devolucao is not None:
            messages.warning(
                request,
                "Este emprÃ©stimo jÃ¡ foi devolvido.",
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
        "DevoluÃ§Ã£o registada com sucesso.",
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
            "NÃ£o tem permissÃ£o para consultar este emprÃ©stimo."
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

    # Verifica se o livro jÃ¡ foi devolvido.
    devolvido = emprestimo.data_devolucao is not None

    # Verifica a situaÃ§Ã£o real do prazo.
    atraso_real = (
        not devolvido
        and emprestimo.data_prevista < hoje
    )

    multa = obter_multa_do_emprestimo(emprestimo)

    # O pagamento da multa nÃ£o significa que o livro foi devolvido.
    multa_paga = (
        multa is not None
        and multa.estado == "paga"
    )

    # Quando a multa estÃ¡ paga, nÃ£o apresentar o aviso
    # habitual de atraso na pÃ¡gina de detalhes.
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
            "NÃ£o tem permissÃ£o para consultar este emprÃ©stimo."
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
