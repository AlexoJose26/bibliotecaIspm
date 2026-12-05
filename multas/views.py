
from functools import wraps
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import MultaForm, PagamentoMultaForm
from .models import Multa, PagamentoMulta

# Serviços de notificações
from notificacoes.services import (
    notificar_multa_criada,
    notificar_multa_paga_funcionarios,
)


# ============================================================
# CONFIGURAÇÕES GERAIS
# ============================================================

PERFIS_FUNCIONARIOS = (1, 2)
PERFIS_LEITORES = (3, 4)

ESTADOS_MULTA = ("pendente", "paga", "anulada")

ESTADOS_PAGAMENTO = (
    "em_analise",
    "confirmado",
    "rejeitado",
)

FORMATOS_COMPROVATIVO = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}


# ============================================================
# DECORADORES DE AUTORIZAÇÃO
# ============================================================

def funcionario_required(view_func):
    """Permite acesso apenas a Administradores e Bibliotecários."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")

        perfil_id = getattr(request.user, "perfil_id", None)

        if perfil_id not in PERFIS_FUNCIONARIOS:
            raise PermissionDenied(
                "Não tem permissão para efectuar esta operação."
            )

        return view_func(request, *args, **kwargs)

    return wrapper


def leitor_required(view_func):
    """Permite acesso apenas a Docentes e Estudantes."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")

        perfil_id = getattr(request.user, "perfil_id", None)

        if perfil_id not in PERFIS_LEITORES:
            raise PermissionDenied(
                "Esta operação está disponível apenas na área do leitor."
            )

        return view_func(request, *args, **kwargs)

    return wrapper


# ============================================================
# DADOS BANCÁRIOS INSTITUCIONAIS
# ============================================================

def obter_dados_bancarios():
    """
    Obtém os dados bancários definidos no settings.py,
    que por sua vez lê os valores do ficheiro .env.
    """

    dados = {
        "banco": getattr(
            settings,
            "BIBLIOTECA_PAGAMENTOS_BANCO",
            "",
        ),
        "titular": getattr(
            settings,
            "BIBLIOTECA_PAGAMENTOS_TITULAR",
            "",
        ),
        "iban": getattr(
            settings,
            "BIBLIOTECA_PAGAMENTOS_IBAN",
            "",
        ),
        "instrucoes": getattr(
            settings,
            "BIBLIOTECA_PAGAMENTOS_INSTRUCOES",
            "",
        ),
    }

    return {
        chave: str(valor or "").strip()
        for chave, valor in dados.items()
    }


def dados_bancarios_configurados():
    """
    Considera a configuração disponível quando existe
    pelo menos o titular e o IBAN.
    """

    dados = obter_dados_bancarios()

    return bool(
        dados["titular"]
        and dados["iban"]
    )


# ============================================================
# CONSULTAS AUXILIARES
# ============================================================

def obter_queryset_multas():
    return (
        Multa.objects
        .select_related(
            "emprestimo",
            "emprestimo__leitor",
            "emprestimo__exemplar",
            "emprestimo__exemplar__livro",
            "emprestimo__funcionario",
        )
    )


def obter_queryset_pagamentos():
    return (
        PagamentoMulta.objects
        .select_related(
            "multa",
            "multa__emprestimo",
            "multa__emprestimo__leitor",
            "funcionario_validacao",
        )
    )


# ============================================================
# LISTAGEM DE MULTAS
# ============================================================

@login_required
def multa_lista(request):

    perfil_id = getattr(request.user, "perfil_id", None)

    if perfil_id in PERFIS_FUNCIONARIOS:
        multas = obter_queryset_multas()
        pode_gerir = True

    elif perfil_id in PERFIS_LEITORES:
        multas = obter_queryset_multas().filter(
            emprestimo__leitor=request.user
        )
        pode_gerir = False

    else:
        raise PermissionDenied(
            "Não tem permissão para consultar multas."
        )

    pesquisa = request.GET.get("q", "").strip()
    filtro = request.GET.get("estado", "").strip()

    if pesquisa:
        condicoes = (
            Q(emprestimo__leitor__nome_completo__icontains=pesquisa)
            | Q(emprestimo__exemplar__codigo__icontains=pesquisa)
            | Q(emprestimo__exemplar__livro__titulo__icontains=pesquisa)
        )

        if pesquisa.isdigit():
            condicoes |= Q(id_multa=int(pesquisa))

        multas = multas.filter(condicoes)

    if filtro in ESTADOS_MULTA:
        multas = multas.filter(estado=filtro)
    else:
        filtro = ""

    contadores = {
        "total": multas.count(),
        "pendentes": multas.filter(estado="pendente").count(),
        "pagas": multas.filter(estado="paga").count(),
        "anuladas": multas.filter(estado="anulada").count(),
    }

    pagina = Paginator(
        multas.order_by("-data_criacao"),
        10,
    ).get_page(request.GET.get("page"))

    return render(
        request,
        "multas/multa_lista.html",
        {
            "multas": pagina,
            "pagina": pagina,
            "pesquisa": pesquisa,
            "filtro": filtro,
            "contadores": contadores,
            "pode_gerir": pode_gerir,
        },
    )


# ============================================================
# REGISTAR NOVA MULTA
# ============================================================

@login_required
@funcionario_required
def multa_criar(request):

    emprestimo_id = (
        request.GET.get("emprestimo")
        or request.POST.get("emprestimo")
    )

    if request.method == "POST":

        form = MultaForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():

                    multa = form.save(commit=False)

                    multa.estado = "pendente"
                    multa.data_pagamento = None

                    multa.save()

                    # Notifica o leitor de que foi registada
                    # uma nova multa associada ao seu empréstimo.
                    notificar_multa_criada(multa)

                messages.success(
                    request,
                    "Multa registada com sucesso.",
                )

                return redirect(
                    "multa_detalhe",
                    pk=multa.pk,
                )

            except IntegrityError:
                messages.error(
                    request,
                    "Este empréstimo já possui uma multa registada.",
                )

    else:
        form = MultaForm(
            initial={
                "emprestimo": emprestimo_id,
            }
        )

    return render(
        request,
        "multas/multa_form.html",
        {
            "form": form,
            "titulo_pagina": "Registar multa",
            "botao_texto": "Registar multa",
        },
    )


# ============================================================
# DETALHES DA MULTA
# ============================================================

@login_required
def multa_detalhe(request, pk):

    perfil_id = getattr(request.user, "perfil_id", None)

    if perfil_id in PERFIS_FUNCIONARIOS:
        multas = obter_queryset_multas()
        pode_gerir = True

    elif perfil_id in PERFIS_LEITORES:
        multas = obter_queryset_multas().filter(
            emprestimo__leitor=request.user
        )
        pode_gerir = False

    else:
        raise PermissionDenied(
            "Não tem permissão para consultar multas."
        )

    multa = get_object_or_404(
        multas,
        pk=pk,
    )

    pagamentos = (
        multa.pagamentos
        .select_related("funcionario_validacao")
        .order_by("-data_submissao")
    )

    pagamento_pendente = pagamentos.filter(
        estado="em_analise"
    ).first()

    dados_bancarios = obter_dados_bancarios()

    contexto = {
        "multa": multa,
        "pode_gerir": pode_gerir,
        "pagamentos": pagamentos,
        "pagamento_pendente": pagamento_pendente,
        "dados_bancarios": dados_bancarios,
        "dados_bancarios_configurados": bool(
            dados_bancarios["titular"]
            and dados_bancarios["iban"]
        ),
    }

    return render(
        request,
        "multas/multa_detalhe.html",
        contexto,
    )


# ============================================================
# SUBMETER COMPROVATIVO DE PAGAMENTO
# ============================================================

@login_required
@leitor_required
def multa_submeter_pagamento(request, pk):

    multa = get_object_or_404(
        Multa.objects.select_related("emprestimo"),
        pk=pk,
        emprestimo__leitor=request.user,
    )

    if multa.estado != "pendente":
        messages.error(
            request,
            "Esta multa já não se encontra disponível para pagamento.",
        )

        return redirect("multa_detalhe", pk=pk)

    existe_pagamento = PagamentoMulta.objects.filter(
        multa=multa,
        estado="em_analise",
    ).exists()

    if existe_pagamento:
        messages.warning(
            request,
            "Já existe um comprovativo em análise para esta multa.",
        )

        return redirect("multa_detalhe", pk=pk)

    if request.method == "POST":

        with transaction.atomic():

            # Bloqueia a multa durante a submissão.
            multa = get_object_or_404(
                Multa.objects.select_for_update(),
                pk=pk,
                emprestimo__leitor=request.user,
            )

            existe_pagamento = PagamentoMulta.objects.filter(
                multa=multa,
                estado="em_analise",
            ).exists()

            if multa.estado != "pendente":
                messages.error(
                    request,
                    "Esta multa já não está disponível para pagamento.",
                )

                return redirect("multa_detalhe", pk=pk)

            if existe_pagamento:
                messages.warning(
                    request,
                    "Já existe um comprovativo em análise para esta multa.",
                )

                return redirect("multa_detalhe", pk=pk)

            form = PagamentoMultaForm(
                request.POST,
                request.FILES,
            )

            if form.is_valid():

                pagamento = form.save(commit=False)

                pagamento.multa = multa
                pagamento.valor = multa.valor
                pagamento.metodo = "iban"
                pagamento.estado = "em_analise"
                pagamento.data_validacao = None
                pagamento.funcionario_validacao = None

                pagamento.save()

                # O comprovativo fica em análise.
                # Não se envia aqui a notificação de multa paga,
                # nem se altera o estado da multa para paga.

                messages.success(
                    request,
                    "Comprovativo enviado com sucesso. "
                    "Aguarde a validação pela biblioteca.",
                )

                return redirect("multa_detalhe", pk=pk)

    else:
        form = PagamentoMultaForm()

    dados_bancarios = obter_dados_bancarios()

    return render(
        request,
        "multas/pagamento_submeter.html",
        {
            "multa": multa,
            "form": form,
            "dados_bancarios": dados_bancarios,
            "dados_bancarios_configurados": bool(
                dados_bancarios["titular"]
                and dados_bancarios["iban"]
            ),
        },
    )


# ============================================================
# LISTAGEM DE COMPROVATIVOS
# ============================================================

@login_required
@funcionario_required
def pagamentos_lista(request):

    pagamentos = obter_queryset_pagamentos()

    estado = request.GET.get(
        "estado",
        "em_analise",
    ).strip()

    if estado in ESTADOS_PAGAMENTO:
        pagamentos = pagamentos.filter(estado=estado)
    else:
        estado = ""

    pagina = Paginator(
        pagamentos.order_by("-data_submissao"),
        15,
    ).get_page(request.GET.get("page"))

    return render(
        request,
        "multas/pagamentos_lista.html",
        {
            "pagamentos": pagina,
            "pagina": pagina,
            "estado": estado,
        },
    )


# ============================================================
# DETALHES DO COMPROVATIVO
# ============================================================

@login_required
@funcionario_required
def pagamento_detalhe(request, pk):

    pagamento = get_object_or_404(
        obter_queryset_pagamentos(),
        pk=pk,
    )

    return render(
        request,
        "multas/pagamento_detalhe.html",
        {
            "pagamento": pagamento,
        },
    )


# ============================================================
# CONSULTAR / ABRIR COMPROVATIVO
# ============================================================

@login_required
@funcionario_required
def pagamento_comprovativo(request, pk):

    pagamento = get_object_or_404(
        PagamentoMulta.objects.select_related(
            "multa",
            "multa__emprestimo",
        ),
        pk=pk,
    )

    if not pagamento.comprovativo:
        raise Http404("Comprovativo não encontrado.")

    extensao = Path(
        pagamento.comprovativo.name
    ).suffix.lower()

    content_type = FORMATOS_COMPROVATIVO.get(extensao)

    if not content_type:
        raise Http404("Formato de comprovativo não permitido.")

    try:
        ficheiro = pagamento.comprovativo.open("rb")
    except (FileNotFoundError, OSError, ValueError):
        raise Http404(
            "O ficheiro do comprovativo não está disponível."
        )

    return FileResponse(
        ficheiro,
        content_type=content_type,
        as_attachment=False,
        filename=f"comprovativo-pagamento{extensao}",
    )


# ============================================================
# CONFIRMAR PAGAMENTO
# ============================================================

@login_required
@funcionario_required
@require_POST
def pagamento_confirmar(request, pk):

    with transaction.atomic():

        pagamento = get_object_or_404(
            PagamentoMulta.objects.select_for_update(),
            pk=pk,
        )

        multa = get_object_or_404(
            Multa.objects.select_for_update(),
            pk=pagamento.multa_id,
        )

        if pagamento.estado != "em_analise":

            messages.warning(
                request,
                "Este comprovativo já foi analisado.",
            )

        elif multa.estado != "pendente":

            messages.error(
                request,
                "A multa já não se encontra pendente.",
            )

        elif not pagamento.comprovativo:

            messages.error(
                request,
                "Não existe um comprovativo associado a este pagamento.",
            )

        elif pagamento.valor != multa.valor:

            messages.error(
                request,
                "O valor do comprovativo não corresponde ao valor da multa.",
            )

        else:
            # Esta operação só deve ser efectuada depois de o funcionário
            # verificar efectivamente a entrada do dinheiro na conta
            # institucional.

            agora = timezone.now()

            pagamento.estado = "confirmado"
            pagamento.data_validacao = agora
            pagamento.funcionario_validacao = request.user

            pagamento.save(
                update_fields=[
                    "estado",
                    "data_validacao",
                    "funcionario_validacao",
                ]
            )

            multa.estado = "paga"
            multa.data_pagamento = agora

            multa.save(
                update_fields=[
                    "estado",
                    "data_pagamento",
                ]
            )

            # Notifica os administradores e bibliotecários
            # somente depois da confirmação efectiva do pagamento.
            notificar_multa_paga_funcionarios(
                multa=multa,
                pagamento=pagamento,
            )

            messages.success(
                request,
                "Pagamento confirmado. A multa foi actualizada para paga.",
            )

    return redirect("pagamento_detalhe", pk=pk)


# ============================================================
# REJEITAR COMPROVATIVO
# ============================================================

@login_required
@funcionario_required
@require_POST
def pagamento_rejeitar(request, pk):

    observacoes = request.POST.get(
        "observacoes",
        "",
    ).strip()

    if not observacoes:
        messages.error(
            request,
            "Indique o motivo da rejeição do comprovativo.",
        )

        return redirect("pagamento_detalhe", pk=pk)

    if len(observacoes) > 2000:
        messages.error(
            request,
            "O motivo da rejeição não pode ultrapassar 2000 caracteres.",
        )

        return redirect("pagamento_detalhe", pk=pk)

    with transaction.atomic():

        pagamento = get_object_or_404(
            PagamentoMulta.objects.select_for_update(),
            pk=pk,
        )

        if pagamento.estado != "em_analise":

            messages.warning(
                request,
                "Este comprovativo já foi analisado.",
            )

        else:
            pagamento.estado = "rejeitado"
            pagamento.observacoes = observacoes
            pagamento.data_validacao = timezone.now()
            pagamento.funcionario_validacao = request.user

            pagamento.save(
                update_fields=[
                    "estado",
                    "observacoes",
                    "data_validacao",
                    "funcionario_validacao",
                ]
            )

            messages.success(
                request,
                "Comprovativo rejeitado. "
                "O leitor poderá submeter um novo comprovativo.",
            )

    return redirect("pagamento_detalhe", pk=pk)


# ============================================================
# PAGAMENTO DIRECTO DESACTIVADO
# ============================================================

@login_required
@funcionario_required
@require_POST
def multa_pagar(request, pk):

    messages.warning(
        request,
        "A confirmação directa foi desactivada. "
        "Consulte e valide primeiro o comprovativo bancário.",
    )

    return redirect("multa_detalhe", pk=pk)


# ============================================================
# ANULAR MULTA
# ============================================================

@login_required
@funcionario_required
@require_POST
def multa_anular(request, pk):

    with transaction.atomic():

        multa = get_object_or_404(
            Multa.objects.select_for_update(),
            pk=pk,
        )

        if multa.estado == "pendente":

            existe_em_analise = PagamentoMulta.objects.filter(
                multa=multa,
                estado="em_analise",
            ).exists()

            if existe_em_analise:

                messages.error(
                    request,
                    "Não pode anular esta multa enquanto existir "
                    "um comprovativo em análise.",
                )

            else:
                multa.estado = "anulada"
                multa.data_pagamento = None

                multa.save(
                    update_fields=[
                        "estado",
                        "data_pagamento",
                    ]
                )

                messages.success(
                    request,
                    "Multa anulada com sucesso.",
                )

        elif multa.estado == "anulada":

            messages.info(
                request,
                "Esta multa já se encontra anulada.",
            )

        else:

            messages.warning(
                request,
                "Não é possível anular uma multa que já foi paga.",
            )

    return redirect("multa_detalhe", pk=pk)
