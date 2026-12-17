
from datetime import timedelta
from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_GET

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)

from catalogo.models import Livro, Exemplar, Categoria
from circulacao.models import (
    Emprestimo,
    LeituraPresencial,
    SolicitacaoEmprestimo,
)
from circulacao.reservas.models import Reserva
from circulacao.multas.models import Multa
from catalogo.aquisicoes.models import PedidoAquisicao
from usuarios.models import Utilizador, Perfil, Curso


# ============================================================
# PERMISSÕES
# ============================================================

def _acesso_relatorios(view):
    """
    Permite o acesso apenas ao administrador e bibliotecário.
    """

    @login_required
    def wrapper(request, *args, **kwargs):
        if getattr(request.user, "perfil_id", None) not in (1, 2):
            messages.error(
                request,
                "Não tem autorização para consultar os relatórios."
            )
            return redirect("pagina_inicial")

        return view(request, *args, **kwargs)

    return wrapper


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def _obter_periodo(request):
    inicio_texto = request.GET.get("inicio", "").strip()
    fim_texto = request.GET.get("fim", "").strip()

    inicio = parse_date(inicio_texto) if inicio_texto else None
    fim = parse_date(fim_texto) if fim_texto else None

    if inicio_texto and inicio is None:
        inicio_texto = ""

    if fim_texto and fim is None:
        fim_texto = ""

    if inicio and fim and inicio > fim:
        inicio = None
        fim = None
        inicio_texto = ""
        fim_texto = ""

    return inicio, fim, inicio_texto, fim_texto


def _filtrar_periodo(queryset, campo, inicio, fim):
    if inicio:
        queryset = queryset.filter(**{f"{campo}__date__gte": inicio})

    if fim:
        queryset = queryset.filter(**{f"{campo}__date__lte": fim})

    return queryset


def _obter_pagina(request, queryset, quantidade=20):
    return Paginator(queryset, quantidade).get_page(
        request.GET.get("page")
    )


def _pesquisa_utilizadores(queryset, pesquisa):
    if pesquisa:
        queryset = queryset.filter(
            Q(nome_completo__icontains=pesquisa)
            | Q(nome_utilizador__icontains=pesquisa)
            | Q(email__icontains=pesquisa)
            | Q(numero_estudante__icontains=pesquisa)
            | Q(numero_funcionario__icontains=pesquisa)
        )

    return queryset


def _formatar_data(valor):
    if not valor:
        return "—"

    if hasattr(valor, "strftime"):
        return valor.strftime("%d/%m/%Y %H:%M")

    return str(valor)


def _nome_utilizador(obj):
    return getattr(obj, "nome_completo", str(obj))


def _nome_livro(obj):
    return getattr(obj, "titulo", str(obj))


def _nome_exemplar(obj):
    if not obj:
        return "—"

    livro = getattr(obj, "livro", None)
    titulo = _nome_livro(livro) if livro else "Livro não identificado"
    codigo = getattr(obj, "codigo", "")

    return f"{titulo} ({codigo})" if codigo else titulo


def _estado_legivel(obj):
    if hasattr(obj, "get_estado_display"):
        return obj.get_estado_display()

    return getattr(obj, "estado", "—")


def _contexto_base(request, titulo, inicio_texto, fim_texto):
    return {
        "titulo": titulo,
        "inicio": inicio_texto,
        "fim": fim_texto,
        "hoje": timezone.localdate(),
    }


# ============================================================
# CENTRAL DE RELATÓRIOS
# ============================================================

@_acesso_relatorios
def relatorio_dashboard(request):
    hoje = timezone.localdate()
    inicio, fim, inicio_texto, fim_texto = _obter_periodo(request)

    emprestimos = _filtrar_periodo(
        Emprestimo.objects.all(),
        "data_emprestimo",
        inicio,
        fim,
    )

    reservas = _filtrar_periodo(
        Reserva.objects.all(),
        "data_reserva",
        inicio,
        fim,
    )

    multas = _filtrar_periodo(
        Multa.objects.all(),
        "data_criacao",
        inicio,
        fim,
    )

    utilizadores = _filtrar_periodo(
        Utilizador.objects.all(),
        "data_registo",
        inicio,
        fim,
    )

    leituras = _filtrar_periodo(
        LeituraPresencial.objects.all(),
        "hora_inicio",
        inicio,
        fim,
    )

    solicitacoes = _filtrar_periodo(
        SolicitacaoEmprestimo.objects.all(),
        "data_solicitacao",
        inicio,
        fim,
    )

    aquisicoes = _filtrar_periodo(
        PedidoAquisicao.objects.all(),
        "data_pedido",
        inicio,
        fim,
    )

    total_livros = Livro.objects.count()
    total_exemplares = Exemplar.objects.count()

    emprestimos_activos = emprestimos.filter(
        data_devolucao__isnull=True
    ).count()

    emprestimos_devolvidos = emprestimos.filter(
        data_devolucao__isnull=False
    ).count()

    emprestimos_atrasados = emprestimos.filter(
        data_prevista__lt=hoje,
        data_devolucao__isnull=True,
    ).count()

    multas_pendentes = multas.filter(
        estado="pendente"
    ).aggregate(total=Sum("valor"))["total"] or 0

    contexto = _contexto_base(
        request,
        "Central de Relatórios",
        inicio_texto,
        fim_texto,
    )

    contexto.update({
        "livros_total": total_livros,
        "exemplares_total": total_exemplares,

        "emprestimos_total": emprestimos.count(),
        "emprestimos_activos": emprestimos_activos,
        "emprestimos_devolvidos": emprestimos_devolvidos,
        "emprestimos_atrasados": emprestimos_atrasados,

        "reservas_total": reservas.count(),
        "reservas_pendentes": reservas.filter(
            estado="pendente"
        ).count(),

        "multas_total": multas.count(),
        "multas_pendentes": multas_pendentes,

        "utilizadores_total": utilizadores.count(),
        "utilizadores_activos": utilizadores.filter(
            activo=True
        ).count(),

        "leituras_presenciais": leituras.count(),

        "solicitacoes_total": solicitacoes.count(),
        "solicitacoes_pendentes": solicitacoes.filter(
            estado="pendente"
        ).count(),

        "aquisicoes_total": aquisicoes.count(),
        "aquisicoes_pendentes": aquisicoes.filter(
            estado="pendente"
        ).count(),

        "ultimos_emprestimos": (
            emprestimos
            .select_related("leitor", "exemplar__livro", "funcionario")
            .order_by("-data_emprestimo")[:8]
        ),

        "ultimas_reservas": (
            reservas
            .select_related("leitor", "livro")
            .order_by("-data_reserva")[:8]
        ),

        "grafico_emprestimos": list(
            Emprestimo.objects
            .filter(
                data_emprestimo__date__gte=hoje - timedelta(days=180)
            )
            .annotate(mes=TruncMonth("data_emprestimo"))
            .values("mes")
            .annotate(total=Count("id_emprestimo"))
            .order_by("mes")
        ),
    })

    return render(request, "relatorios/dashboard.html", contexto)


# ============================================================
# RELATÓRIO DE EMPRÉSTIMOS
# ============================================================

@_acesso_relatorios
def relatorio_emprestimos(request):
    hoje = timezone.localdate()
    inicio, fim, inicio_texto, fim_texto = _obter_periodo(request)

    queryset = Emprestimo.objects.select_related(
        "leitor",
        "funcionario",
        "exemplar__livro",
    )

    estado = request.GET.get("estado", "").strip()
    pesquisa = request.GET.get("pesquisa", "").strip()

    if estado == "atrasado":
        queryset = queryset.filter(
            data_prevista__lt=hoje,
            data_devolucao__isnull=True,
        )
    elif estado == "activo":
        queryset = queryset.filter(data_devolucao__isnull=True)
    elif estado == "devolvido":
        queryset = queryset.filter(data_devolucao__isnull=False)

    queryset = _filtrar_periodo(
        queryset, "data_emprestimo", inicio, fim
    )

    if pesquisa:
        queryset = queryset.filter(
            Q(leitor__nome_completo__icontains=pesquisa)
            | Q(exemplar__livro__titulo__icontains=pesquisa)
            | Q(exemplar__codigo__icontains=pesquisa)
            | Q(funcionario__nome_completo__icontains=pesquisa)
        )

    total = queryset.count()
    activos = queryset.filter(data_devolucao__isnull=True).count()
    devolvidos = queryset.filter(data_devolucao__isnull=False).count()
    atrasados = queryset.filter(
        data_prevista__lt=hoje,
        data_devolucao__isnull=True,
    ).count()

    queryset = queryset.order_by("-data_emprestimo")
    pagina = _obter_pagina(request, queryset)

    contexto = _contexto_base(
        request, "Relatório de Empréstimos", inicio_texto, fim_texto
    )
    contexto.update({
        "emprestimos": pagina,
        "pagina": pagina,
        "total": total,
        "activos": activos,
        "devolvidos": devolvidos,
        "atrasados": atrasados,
        "estado": estado,
        "pesquisa": pesquisa,
    })

    return render(request, "relatorios/emprestimos.html", contexto)


# ============================================================
# RELATÓRIO DO CATÁLOGO
# ============================================================

@_acesso_relatorios
def relatorio_catalogo(request):
    pesquisa = request.GET.get("pesquisa", "").strip()
    categoria = request.GET.get("categoria", "").strip()
    disponibilidade = request.GET.get("disponibilidade", "").strip()

    queryset = (
        Livro.objects
        .select_related("categoria", "editora")
        .annotate(
            total_exemplares=Count("exemplares", distinct=True),
            disponiveis=Count(
                "exemplares",
                filter=Q(exemplares__estado="disponivel"),
                distinct=True,
            ),
        )
    )

    if pesquisa:
        queryset = queryset.filter(
            Q(titulo__icontains=pesquisa)
            | Q(isbn__icontains=pesquisa)
            | Q(editora__nome__icontains=pesquisa)
            | Q(categoria__nome__icontains=pesquisa)
        )

    if categoria.isdigit():
        queryset = queryset.filter(categoria_id=int(categoria))

    if disponibilidade == "disponivel":
        queryset = queryset.filter(disponiveis__gt=0)
    elif disponibilidade == "indisponivel":
        queryset = queryset.filter(disponiveis=0)

    pagina = _obter_pagina(request, queryset.order_by("titulo"))

    contexto = {
        "titulo": "Relatório do Catálogo",
        "livros": pagina,
        "pagina": pagina,
        "total_livros": Livro.objects.count(),
        "total_exemplares": Exemplar.objects.count(),
        "exemplares_disponiveis": Exemplar.objects.filter(
            estado="disponivel"
        ).count(),
        "exemplares_emprestados": Exemplar.objects.filter(
            estado="emprestado"
        ).count(),
        "exemplares_danificados": Exemplar.objects.filter(
            estado="danificado"
        ).count(),
        "livros_digitais": Livro.objects.filter(
            versoes_digitais__activo=True
        ).distinct().count(),
        "categorias": Categoria.objects.all(),
        "pesquisa": pesquisa,
        "categoria_seleccionada": categoria,
        "disponibilidade": disponibilidade,
    }

    return render(request, "relatorios/catalogo.html", contexto)


# ============================================================
# RELATÓRIO DE UTILIZADORES
# ============================================================

@_acesso_relatorios
def relatorio_utilizadores(request):
    queryset = Utilizador.objects.select_related("perfil", "curso")

    pesquisa = request.GET.get("pesquisa", "").strip()
    perfil = request.GET.get("perfil", "").strip()
    curso = request.GET.get("curso", "").strip()
    estado = request.GET.get("estado", "").strip()

    queryset = _pesquisa_utilizadores(queryset, pesquisa)

    if perfil.isdigit():
        queryset = queryset.filter(perfil_id=int(perfil))

    if curso.isdigit():
        queryset = queryset.filter(curso_id=int(curso))

    if estado == "activo":
        queryset = queryset.filter(activo=True)
    elif estado == "inactivo":
        queryset = queryset.filter(activo=False)

    total = queryset.count()
    activos = queryset.filter(activo=True).count()
    inactivos = queryset.filter(activo=False).count()

    estudantes = queryset.exclude(
        numero_estudante__isnull=True
    ).exclude(numero_estudante="").count()

    funcionarios = queryset.exclude(
        numero_funcionario__isnull=True
    ).exclude(numero_funcionario="").count()

    pagina = _obter_pagina(request, queryset.order_by("nome_completo"))

    contexto = {
        "titulo": "Relatório de Utilizadores",
        "utilizadores": pagina,
        "pagina": pagina,
        "total": total,
        "activos": activos,
        "inactivos": inactivos,
        "estudantes": estudantes,
        "funcionarios": funcionarios,
        "perfis": Perfil.objects.all(),
        "cursos": Curso.objects.all(),
        "pesquisa": pesquisa,
        "perfil_seleccionado": perfil,
        "curso_seleccionado": curso,
        "estado": estado,
    }

    return render(request, "relatorios/utilizadores.html", contexto)


# ============================================================
# RELATÓRIO DE RESERVAS
# ============================================================

@_acesso_relatorios
def relatorio_reservas(request):
    inicio, fim, inicio_texto, fim_texto = _obter_periodo(request)

    queryset = Reserva.objects.select_related("leitor", "livro")
    estado = request.GET.get("estado", "").strip()
    pesquisa = request.GET.get("pesquisa", "").strip()

    queryset = _filtrar_periodo(
        queryset, "data_reserva", inicio, fim
    )

    if estado:
        queryset = queryset.filter(estado=estado)

    if pesquisa:
        queryset = queryset.filter(
            Q(leitor__nome_completo__icontains=pesquisa)
            | Q(livro__titulo__icontains=pesquisa)
        )

    total = queryset.count()
    pendentes = queryset.filter(estado="pendente").count()
    atendidas = queryset.filter(estado="atendida").count()
    canceladas = queryset.filter(estado="cancelada").count()
    expiradas = queryset.filter(estado="expirada").count()

    pagina = _obter_pagina(
        request, queryset.order_by("-data_reserva")
    )

    contexto = _contexto_base(
        request, "Relatório de Reservas", inicio_texto, fim_texto
    )
    contexto.update({
        "reservas": pagina,
        "pagina": pagina,
        "total": total,
        "pendentes": pendentes,
        "atendidas": atendidas,
        "canceladas": canceladas,
        "expiradas": expiradas,
        "estado": estado,
        "pesquisa": pesquisa,
    })

    return render(request, "relatorios/reservas.html", contexto)


# ============================================================
# RELATÓRIO DE MULTAS
# ============================================================

@_acesso_relatorios
def relatorio_multas(request):
    inicio, fim, inicio_texto, fim_texto = _obter_periodo(request)

    queryset = Multa.objects.select_related(
        "emprestimo__leitor",
        "emprestimo__exemplar__livro",
    )

    estado = request.GET.get("estado", "").strip()
    pesquisa = request.GET.get("pesquisa", "").strip()

    queryset = _filtrar_periodo(
        queryset, "data_criacao", inicio, fim
    )

    if estado:
        queryset = queryset.filter(estado=estado)

    if pesquisa:
        queryset = queryset.filter(
            Q(emprestimo__leitor__nome_completo__icontains=pesquisa)
            | Q(emprestimo__exemplar__livro__titulo__icontains=pesquisa)
            | Q(emprestimo__exemplar__codigo__icontains=pesquisa)
        )

    total = queryset.count()
    valor_total = queryset.aggregate(total=Sum("valor"))["total"] or 0
    pendentes = queryset.filter(estado="pendente")
    pagas = queryset.filter(estado="paga")
    anuladas = queryset.filter(estado="anulada")

    valor_pendente = pendentes.aggregate(
        total=Sum("valor")
    )["total"] or 0

    valor_pago = pagas.aggregate(
        total=Sum("valor")
    )["total"] or 0

    pagina = _obter_pagina(
        request, queryset.order_by("-data_criacao")
    )

    contexto = _contexto_base(
        request, "Relatório de Multas", inicio_texto, fim_texto
    )
    contexto.update({
        "multas": pagina,
        "pagina": pagina,
        "total": total,
        "valor_total": valor_total,
        "pendentes": pendentes.count(),
        "pagas": pagas.count(),
        "anuladas": anuladas.count(),
        "valor_pendente": valor_pendente,
        "valor_pago": valor_pago,
        "estado": estado,
        "pesquisa": pesquisa,
    })

    return render(request, "relatorios/multas.html", contexto)


# ============================================================
# RELATÓRIO DE AQUISIÇÕES
# ============================================================

@_acesso_relatorios
def relatorio_aquisicoes(request):
    inicio, fim, inicio_texto, fim_texto = _obter_periodo(request)

    queryset = PedidoAquisicao.objects.select_related(
        "utilizador", "curso"
    )

    estado = request.GET.get("estado", "").strip()
    pesquisa = request.GET.get("pesquisa", "").strip()

    queryset = _filtrar_periodo(
        queryset, "data_pedido", inicio, fim
    )

    if estado:
        queryset = queryset.filter(estado=estado)

    if pesquisa:
        queryset = queryset.filter(
            Q(titulo__icontains=pesquisa)
            | Q(autor__icontains=pesquisa)
            | Q(utilizador__nome_completo__icontains=pesquisa)
            | Q(curso__nome__icontains=pesquisa)
        )

    total = queryset.count()
    pendentes = queryset.filter(estado="pendente").count()
    aprovados = queryset.filter(estado="aprovado").count()
    recusados = queryset.filter(estado="recusado").count()
    adquiridos = queryset.filter(estado="adquirido").count()

    pagina = _obter_pagina(
        request, queryset.order_by("-data_pedido")
    )

    contexto = _contexto_base(
        request, "Relatório de Aquisições", inicio_texto, fim_texto
    )
    contexto.update({
        "pedidos": pagina,
        "pagina": pagina,
        "total": total,
        "pendentes": pendentes,
        "aprovados": aprovados,
        "recusados": recusados,
        "adquiridos": adquiridos,
        "estado": estado,
        "pesquisa": pesquisa,
    })

    return render(request, "relatorios/aquisicoes.html", contexto)


# ============================================================
# RELATÓRIO DE LEITURAS PRESENCIAIS
# ============================================================

@_acesso_relatorios
def relatorio_leituras(request):
    inicio, fim, inicio_texto, fim_texto = _obter_periodo(request)

    queryset = LeituraPresencial.objects.select_related(
        "leitor",
        "funcionario",
        "exemplar__livro",
    )

    estado = request.GET.get("estado", "").strip()
    pesquisa = request.GET.get("pesquisa", "").strip()

    queryset = _filtrar_periodo(
        queryset, "hora_inicio", inicio, fim
    )

    if estado == "activa":
        queryset = queryset.filter(hora_fim__isnull=True)
    elif estado == "terminada":
        queryset = queryset.filter(hora_fim__isnull=False)

    if pesquisa:
        queryset = queryset.filter(
            Q(leitor__nome_completo__icontains=pesquisa)
            | Q(funcionario__nome_completo__icontains=pesquisa)
            | Q(exemplar__livro__titulo__icontains=pesquisa)
            | Q(exemplar__codigo__icontains=pesquisa)
        )

    total = queryset.count()
    activas = queryset.filter(hora_fim__isnull=True).count()
    terminadas = queryset.filter(hora_fim__isnull=False).count()
    assinaturas = queryset.filter(assinatura_ok=True).count()

    pagina = _obter_pagina(
        request, queryset.order_by("-hora_inicio")
    )

    contexto = _contexto_base(
        request, "Relatório de Leituras Presenciais",
        inicio_texto, fim_texto
    )
    contexto.update({
        "leituras": pagina,
        "pagina": pagina,
        "total": total,
        "activas": activas,
        "terminadas": terminadas,
        "assinaturas": assinaturas,
        "estado": estado,
        "pesquisa": pesquisa,
    })

    return render(request, "relatorios/leituras.html", contexto)


# ============================================================
# RELATÓRIO DE SOLICITAÇÕES DE EMPRÉSTIMO
# ============================================================

@_acesso_relatorios
def relatorio_solicitacoes(request):
    inicio, fim, inicio_texto, fim_texto = _obter_periodo(request)

    queryset = SolicitacaoEmprestimo.objects.select_related(
        "leitor",
        "funcionario",
        "exemplar__livro",
    )

    estado = request.GET.get("estado", "").strip()
    pesquisa = request.GET.get("pesquisa", "").strip()

    queryset = _filtrar_periodo(
        queryset, "data_solicitacao", inicio, fim
    )

    if estado:
        queryset = queryset.filter(estado=estado)

    if pesquisa:
        queryset = queryset.filter(
            Q(leitor__nome_completo__icontains=pesquisa)
            | Q(funcionario__nome_completo__icontains=pesquisa)
            | Q(exemplar__livro__titulo__icontains=pesquisa)
            | Q(exemplar__codigo__icontains=pesquisa)
        )

    total = queryset.count()
    pendentes = queryset.filter(estado="pendente").count()
    aprovadas = queryset.filter(estado="aprovada").count()
    rejeitadas = queryset.filter(estado="rejeitada").count()
    canceladas = queryset.filter(estado="cancelada").count()
    concluidas = queryset.filter(estado="concluida").count()

    pagina = _obter_pagina(
        request, queryset.order_by("-data_solicitacao")
    )

    contexto = _contexto_base(
        request, "Relatório de Solicitações",
        inicio_texto, fim_texto
    )
    contexto.update({
        "solicitacoes": pagina,
        "pagina": pagina,
        "total": total,
        "pendentes": pendentes,
        "aprovadas": aprovadas,
        "rejeitadas": rejeitadas,
        "canceladas": canceladas,
        "concluidas": concluidas,
        "estado": estado,
        "pesquisa": pesquisa,
    })

    return render(request, "relatorios/solicitacoes.html", contexto)


# ============================================================
# DADOS PARA EXPORTAÇÃO
# ============================================================

def _obter_dados_exportacao(request, tipo):
    inicio, fim, _, _ = _obter_periodo(request)
    estado = request.GET.get("estado", "").strip()
    pesquisa = request.GET.get("pesquisa", "").strip()

    if tipo == "emprestimos":
        qs = Emprestimo.objects.select_related(
            "leitor", "funcionario", "exemplar__livro"
        )

        if estado == "atrasado":
            qs = qs.filter(
                data_prevista__lt=timezone.localdate(),
                data_devolucao__isnull=True,
            )
        elif estado == "activo":
            qs = qs.filter(data_devolucao__isnull=True)
        elif estado == "devolvido":
            qs = qs.filter(data_devolucao__isnull=False)

        qs = _filtrar_periodo(qs, "data_emprestimo", inicio, fim)

        if pesquisa:
            qs = qs.filter(
                Q(leitor__nome_completo__icontains=pesquisa)
                | Q(exemplar__livro__titulo__icontains=pesquisa)
                | Q(exemplar__codigo__icontains=pesquisa)
                | Q(funcionario__nome_completo__icontains=pesquisa)
            )

        return (
            "Relatório de Empréstimos",
            ["N.º", "Leitor", "Livro", "Exemplar", "Funcionário",
             "Data do empréstimo", "Data prevista", "Data de devolução", "Estado"],
            [
                [
                    x.id_emprestimo,
                    _nome_utilizador(x.leitor),
                    _nome_livro(x.exemplar.livro),
                    x.exemplar.codigo,
                    _nome_utilizador(x.funcionario),
                    _formatar_data(x.data_emprestimo),
                    _formatar_data(x.data_prevista),
                    _formatar_data(x.data_devolucao),
                    x.estado,
                ]
                for x in qs.order_by("-data_emprestimo")
            ],
        )

    if tipo == "catalogo":
        qs = Livro.objects.select_related("categoria", "editora").annotate(
            total_exemplares=Count("exemplares", distinct=True),
            disponiveis=Count(
                "exemplares",
                filter=Q(exemplares__estado="disponivel"),
                distinct=True,
            ),
        )

        categoria = request.GET.get("categoria", "").strip()
        disponibilidade = request.GET.get("disponibilidade", "").strip()

        if pesquisa:
            qs = qs.filter(
                Q(titulo__icontains=pesquisa)
                | Q(isbn__icontains=pesquisa)
                | Q(editora__nome__icontains=pesquisa)
                | Q(categoria__nome__icontains=pesquisa)
            )

        if categoria.isdigit():
            qs = qs.filter(categoria_id=int(categoria))

        if disponibilidade == "disponivel":
            qs = qs.filter(disponiveis__gt=0)
        elif disponibilidade == "indisponivel":
            qs = qs.filter(disponiveis=0)

        return (
            "Relatório do Catálogo",
            ["ID", "Título", "ISBN", "Categoria", "Editora",
             "Ano de publicação", "Exemplares", "Disponíveis"],
            [
                [
                    x.id_livro,
                    x.titulo,
                    x.isbn or "",
                    x.categoria.nome if x.categoria else "",
                    x.editora.nome if x.editora else "",
                    x.ano_publicacao or "",
                    x.total_exemplares,
                    x.disponiveis,
                ]
                for x in qs.order_by("titulo")
            ],
        )

    if tipo == "utilizadores":
        qs = Utilizador.objects.select_related("perfil", "curso")
        perfil = request.GET.get("perfil", "").strip()
        curso = request.GET.get("curso", "").strip()

        qs = _pesquisa_utilizadores(qs, pesquisa)

        if perfil.isdigit():
            qs = qs.filter(perfil_id=int(perfil))
        if curso.isdigit():
            qs = qs.filter(curso_id=int(curso))
        if estado == "activo":
            qs = qs.filter(activo=True)
        elif estado == "inactivo":
            qs = qs.filter(activo=False)

        return (
            "Relatório de Utilizadores",
            ["ID", "Nome", "Nome de utilizador", "E-mail",
             "Telefone", "Perfil", "Curso", "Estado", "Data de registo"],
            [
                [
                    x.id_utilizador,
                    x.nome_completo,
                    x.nome_utilizador,
                    x.email or "",
                    x.telefone or "",
                    x.perfil.nome if x.perfil else "",
                    x.curso.nome if x.curso else "",
                    "Activo" if x.activo else "Inactivo",
                    _formatar_data(x.data_registo),
                ]
                for x in qs.order_by("nome_completo")
            ],
        )

    if tipo == "reservas":
        qs = Reserva.objects.select_related("leitor", "livro")
        qs = _filtrar_periodo(qs, "data_reserva", inicio, fim)

        if estado:
            qs = qs.filter(estado=estado)
        if pesquisa:
            qs = qs.filter(
                Q(leitor__nome_completo__icontains=pesquisa)
                | Q(livro__titulo__icontains=pesquisa)
            )

        return (
            "Relatório de Reservas",
            ["N.º", "Leitor", "Livro", "Data da reserva", "Estado", "Observações"],
            [
                [
                    x.id_reserva,
                    _nome_utilizador(x.leitor),
                    _nome_livro(x.livro),
                    _formatar_data(x.data_reserva),
                    x.get_estado_display(),
                    x.observacoes or "",
                ]
                for x in qs.order_by("-data_reserva")
            ],
        )

    if tipo == "multas":
        qs = Multa.objects.select_related(
            "emprestimo__leitor",
            "emprestimo__exemplar__livro",
        )
        qs = _filtrar_periodo(qs, "data_criacao", inicio, fim)

        if estado:
            qs = qs.filter(estado=estado)
        if pesquisa:
            qs = qs.filter(
                Q(emprestimo__leitor__nome_completo__icontains=pesquisa)
                | Q(emprestimo__exemplar__livro__titulo__icontains=pesquisa)
                | Q(emprestimo__exemplar__codigo__icontains=pesquisa)
            )

        return (
            "Relatório de Multas",
            ["N.º", "Leitor", "Livro", "Valor", "Estado",
             "Data de criação", "Data de pagamento"],
            [
                [
                    x.id_multa,
                    _nome_utilizador(x.emprestimo.leitor),
                    _nome_livro(x.emprestimo.exemplar.livro),
                    float(x.valor),
                    x.get_estado_display(),
                    _formatar_data(x.data_criacao),
                    _formatar_data(x.data_pagamento),
                ]
                for x in qs.order_by("-data_criacao")
            ],
        )

    if tipo == "aquisicoes":
        qs = PedidoAquisicao.objects.select_related("utilizador", "curso")
        qs = _filtrar_periodo(qs, "data_pedido", inicio, fim)

        if estado:
            qs = qs.filter(estado=estado)
        if pesquisa:
            qs = qs.filter(
                Q(titulo__icontains=pesquisa)
                | Q(autor__icontains=pesquisa)
                | Q(utilizador__nome_completo__icontains=pesquisa)
                | Q(curso__nome__icontains=pesquisa)
            )

        return (
            "Relatório de Aquisições",
            ["N.º", "Título", "Autor", "Solicitante", "Curso",
             "Data do pedido", "Estado", "Justificação"],
            [
                [
                    x.id_pedido,
                    x.titulo,
                    x.autor or "",
                    _nome_utilizador(x.utilizador),
                    x.curso.nome if x.curso else "",
                    _formatar_data(x.data_pedido),
                    x.get_estado_display(),
                    x.justificacao or "",
                ]
                for x in qs.order_by("-data_pedido")
            ],
        )

    if tipo == "leituras":
        qs = LeituraPresencial.objects.select_related(
            "leitor", "funcionario", "exemplar__livro"
        )
        qs = _filtrar_periodo(qs, "hora_inicio", inicio, fim)

        if estado == "activa":
            qs = qs.filter(hora_fim__isnull=True)
        elif estado == "terminada":
            qs = qs.filter(hora_fim__isnull=False)

        if pesquisa:
            qs = qs.filter(
                Q(leitor__nome_completo__icontains=pesquisa)
                | Q(funcionario__nome_completo__icontains=pesquisa)
                | Q(exemplar__livro__titulo__icontains=pesquisa)
                | Q(exemplar__codigo__icontains=pesquisa)
            )

        return (
            "Relatório de Leituras Presenciais",
            ["N.º", "Leitor", "Livro", "Exemplar", "Funcionário",
             "Início", "Fim", "Assinatura confirmada", "Observações"],
            [
                [
                    x.id_leitura,
                    _nome_utilizador(x.leitor),
                    _nome_livro(x.exemplar.livro),
                    x.exemplar.codigo,
                    _nome_utilizador(x.funcionario),
                    _formatar_data(x.hora_inicio),
                    _formatar_data(x.hora_fim),
                    "Sim" if x.assinatura_ok else "Não",
                    x.observacoes or "",
                ]
                for x in qs.order_by("-hora_inicio")
            ],
        )

    if tipo == "solicitacoes":
        qs = SolicitacaoEmprestimo.objects.select_related(
            "leitor", "funcionario", "exemplar__livro"
        )
        qs = _filtrar_periodo(qs, "data_solicitacao", inicio, fim)

        if estado:
            qs = qs.filter(estado=estado)
        if pesquisa:
            qs = qs.filter(
                Q(leitor__nome_completo__icontains=pesquisa)
                | Q(funcionario__nome_completo__icontains=pesquisa)
                | Q(exemplar__livro__titulo__icontains=pesquisa)
                | Q(exemplar__codigo__icontains=pesquisa)
            )

        return (
            "Relatório de Solicitações de Empréstimo",
            ["N.º", "Leitor", "Livro", "Exemplar", "Funcionário",
             "Data da solicitação", "Data da decisão", "Data da conclusão",
             "Estado", "Parecer"],
            [
                [
                    x.id_solicitacao,
                    _nome_utilizador(x.leitor),
                    _nome_livro(x.exemplar.livro),
                    x.exemplar.codigo,
                    _nome_utilizador(x.funcionario) if x.funcionario else "—",
                    _formatar_data(x.data_solicitacao),
                    _formatar_data(x.data_decisao),
                    _formatar_data(x.data_conclusao),
                    x.get_estado_display(),
                    x.parecer_funcionario or "",
                ]
                for x in qs.order_by("-data_solicitacao")
            ],
        )

    return None


# ============================================================
# EXPORTAÇÃO EXCEL
# ============================================================

@_acesso_relatorios
@require_GET
def exportar_excel(request, tipo):
    dados = _obter_dados_exportacao(request, tipo)

    if dados is None:
        messages.error(request, "Relatório não encontrado.")
        return redirect("relatorios:dashboard")

    titulo, cabecalhos, linhas = dados

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Relatório"

    sheet.merge_cells(
        start_row=1, start_column=1,
        end_row=1, end_column=len(cabecalhos)
    )
    celula_titulo = sheet.cell(row=1, column=1, value=titulo)
    celula_titulo.font = Font(
        name="Arial", size=16, bold=True, color="FFFFFF"
    )
    celula_titulo.fill = PatternFill(
        "solid", fgColor="54264F"
    )
    celula_titulo.alignment = Alignment(
        horizontal="center", vertical="center"
    )
    sheet.row_dimensions[1].height = 30

    sheet.append([])
    sheet.append(cabecalhos)

    for cell in sheet[3]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="765276")
        cell.alignment = Alignment(
            horizontal="center", vertical="center"
        )

    for linha in linhas:
        sheet.append(linha)

    sheet.freeze_panes = "A4"
    sheet.auto_filter.ref = (
        f"A3:{get_column_letter(len(cabecalhos))}{sheet.max_row}"
    )

    for coluna in sheet.columns:
        largura = max(
            len(str(celula.value or ""))
            for celula in coluna
        )
        sheet.column_dimensions[
            get_column_letter(coluna[0].column)
        ].width = min(max(largura + 3, 13), 42)

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)

    nome_ficheiro = f"{tipo}_{timezone.localdate().isoformat()}.xlsx"

    response = HttpResponse(
        buffer.getvalue(),
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )
    response["Content-Disposition"] = (
        f'attachment; filename="{nome_ficheiro}"'
    )
    return response


# ============================================================
# EXPORTAÇÃO PDF
# ============================================================

@_acesso_relatorios
@require_GET
def exportar_pdf(request, tipo):
    dados = _obter_dados_exportacao(request, tipo)

    if dados is None:
        messages.error(request, "Relatório não encontrado.")
        return redirect("relatorios:dashboard")

    titulo, cabecalhos, linhas = dados

    buffer = BytesIO()

    documento = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=titulo,
        author="Biblioteca ISPM",
    )

    estilos = getSampleStyleSheet()

    estilo_titulo = ParagraphStyle(
        "TituloRelatorio",
        parent=estilos["Title"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=21,
        textColor=colors.HexColor("#54264F"),
        alignment=TA_CENTER,
        spaceAfter=5 * mm,
    )

    estilo_info = ParagraphStyle(
        "InfoRelatorio",
        parent=estilos["Normal"],
        fontSize=8,
        textColor=colors.HexColor("#6F6872"),
        alignment=TA_CENTER,
        spaceAfter=5 * mm,
    )

    elementos = [
        Paragraph("BIBLIOTECA ISPM", estilo_titulo),
        Paragraph(titulo, estilos["Heading2"]),
        Paragraph(
            f"Gerado em {_formatar_data(timezone.localtime())}",
            estilo_info,
        ),
        Spacer(1, 4 * mm),
    ]

    dados_tabela = [cabecalhos]

    for linha in linhas:
        dados_tabela.append([
            Paragraph(
                str(valor if valor is not None else "—").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"),
                estilos["Normal"],
            )
            for valor in linha
        ])

    largura_disponivel = landscape(A4)[0] - 24 * mm
    largura_coluna = largura_disponivel / len(cabecalhos)

    tabela = Table(
        dados_tabela,
        repeatRows=1,
        colWidths=[largura_coluna] * len(cabecalhos),
    )

    tabela.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#54264F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("LEADING", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#DDD5DF")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            colors.HexColor("#F7F4F8"),
        ]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))

    elementos.append(tabela)

    def rodape(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#777078"))
        canvas.drawString(
            12 * mm,
            9 * mm,
            "Biblioteca ISPM | Relatório administrativo",
        )
        canvas.drawRightString(
            landscape(A4)[0] - 12 * mm,
            9 * mm,
            f"Página {doc.page}",
        )
        canvas.restoreState()

    documento.build(
        elementos,
        onFirstPage=rodape,
        onLaterPages=rodape,
    )

    buffer.seek(0)

    nome_ficheiro = f"{tipo}_{timezone.localdate().isoformat()}.pdf"

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/pdf",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="{nome_ficheiro}"'
    )
    return response
