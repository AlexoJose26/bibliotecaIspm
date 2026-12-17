
from functools import wraps
import os
import uuid

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.files.storage import default_storage
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_POST

from circulacao.models import Emprestimo
from circulacao.reservas.models import Reserva
from circulacao.solicitacoes.models import SolicitacaoEmprestimo
from circulacao.leituras.models import LeituraPresencial
from circulacao.multas.models import Multa
from catalogo.models import ConsultaCatalogo

from .models import Utilizador
from .forms import (
    LoginForm,
    RegistoForm,
    UtilizadorForm,
    PerfilPessoalForm,
)


# ==========================================================
# CONTROLO DE ACESSO
# ==========================================================

def perfis_permitidos(*perfis):

    def decorator(view_func):

        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):

            if request.user.perfil_id not in perfis:
                messages.error(
                    request,
                    "Não tem autorização para aceder a esta página."
                )
                return redirect("pagina_inicial")

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


# ==========================================================
# AUTENTICAÇÃO
# ==========================================================

class EntrarView(LoginView):

    template_name = "usuarios/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_success_url(self):
        return reverse("pagina_inicial")


def registo(request):

    if request.user.is_authenticated:
        return redirect("pagina_inicial")

    if request.method == "POST":
        form = RegistoForm(request.POST, request.FILES)

        if form.is_valid():
            utilizador = form.save()

            login(request, utilizador)

            messages.success(
                request,
                "A sua conta foi criada com sucesso."
            )

            return redirect("pagina_inicial")

    else:
        form = RegistoForm()

    return render(
        request,
        "usuarios/registo.html",
        {
            "form": form,
        }
    )


@require_POST
@login_required
def terminar_sessao(request):

    logout(request)

    return redirect("pagina_inicial")


# ==========================================================
# PERFIL PESSOAL
# ==========================================================


@login_required
def perfil(request):
    utilizador = get_object_or_404(
        Utilizador.objects.select_related("perfil", "curso"),
        pk=request.user.pk,
    )

    perfil_id = utilizador.perfil_id

    context = {
        "utilizador": utilizador,
        "perfil_id": perfil_id,
        "total_emprestimos_ativos": 0,
        "total_reservas_pendentes": 0,
        "total_multas_pendentes": 0,
        "total_emprestimos": 0,
        "total_reservas": 0,
        "reservas_pendentes": 0,
        "total_solicitacoes": 0,
        "solicitacoes_pendentes": 0,
        "total_multas": 0,
        "total_consultas_catalogo": 0,
        "total_leituras_presenciais": 0,
        "historico_emprestimos": [],
        "historico_reservas": [],
        "historico_solicitacoes": [],
        "historico_multas": [],
        "historico_consultas_catalogo": [],
        "historico_leituras": [],
        "multas_recentes": [],
    }

    if perfil_id in (3, 4):
        emprestimos = Emprestimo.objects.filter(leitor=utilizador)
        reservas = Reserva.objects.filter(leitor=utilizador)
        solicitacoes = SolicitacaoEmprestimo.objects.filter(leitor=utilizador)
        multas = Multa.objects.filter(emprestimo__leitor=utilizador)
        consultas = ConsultaCatalogo.objects.filter(utilizador=utilizador)
        leituras = LeituraPresencial.objects.filter(leitor=utilizador)

        emprestimos_ativos = emprestimos.filter(
            data_devolucao__isnull=True
        )
        reservas_pendentes = reservas.filter(estado="pendente")
        solicitacoes_pendentes = solicitacoes.filter(estado="pendente")
        multas_pendentes = multas.filter(estado="pendente")

        historico_emprestimos = (
            emprestimos.select_related(
                "exemplar", "exemplar__livro", "funcionario"
            ).order_by("-data_emprestimo")[:10]
        )

        historico_reservas = (
            reservas.select_related("livro")
            .order_by("-data_reserva")[:10]
        )

        historico_solicitacoes = (
            solicitacoes.select_related(
                "exemplar", "exemplar__livro", "funcionario"
            ).order_by("-data_solicitacao")[:10]
        )

        historico_multas = (
            multas.select_related(
                "emprestimo",
                "emprestimo__exemplar",
                "emprestimo__exemplar__livro",
            ).order_by("-data_criacao")[:10]
        )

        historico_consultas = (
            consultas.select_related("livro")
            .order_by("-data_consulta")[:10]
        )

        historico_leituras = (
            leituras.select_related(
                "exemplar", "exemplar__livro", "funcionario"
            ).order_by("-hora_inicio")[:10]
        )

        context.update({
            "total_emprestimos_ativos": emprestimos_ativos.count(),
            "total_reservas_pendentes": reservas_pendentes.count(),
            "total_multas_pendentes": multas_pendentes.count(),
            "total_emprestimos": emprestimos.count(),
            "total_reservas": reservas.count(),
            "reservas_pendentes": reservas_pendentes.count(),
            "total_solicitacoes": solicitacoes.count(),
            "solicitacoes_pendentes": solicitacoes_pendentes.count(),
            "total_multas": multas.count(),
            "total_consultas_catalogo": consultas.count(),
            "total_leituras_presenciais": leituras.count(),
            "historico_emprestimos": historico_emprestimos,
            "historico_reservas": historico_reservas,
            "historico_solicitacoes": historico_solicitacoes,
            "historico_multas": historico_multas,
            "historico_consultas_catalogo": historico_consultas,
            "historico_leituras": historico_leituras,
            "multas_recentes": historico_multas,
            "emprestimos_ativos": emprestimos_ativos,
            "reservas_do_utilizador": reservas,
            "solicitacoes_do_utilizador": solicitacoes,
        })

    elif perfil_id == 2:
        emprestimos_processados = Emprestimo.objects.filter(
            funcionario=utilizador
        )
        solicitacoes_atendidas = SolicitacaoEmprestimo.objects.filter(
            funcionario=utilizador,
            estado__in=("aprovada", "concluida"),
        )
        leituras_registadas = LeituraPresencial.objects.filter(
            funcionario=utilizador
        )

        context.update({
            "total_emprestimos_processados": emprestimos_processados.count(),
            "total_solicitacoes_atendidas": solicitacoes_atendidas.count(),
            "total_leituras_registadas": leituras_registadas.count(),
        })

    elif perfil_id == 1:
        utilizadores = Utilizador.objects.all()
        context.update({
            "total_utilizadores": utilizadores.count(),
            "utilizadores_activos": utilizadores.filter(activo=True).count(),
            "utilizadores_inactivos": utilizadores.filter(activo=False).count(),
        })

    return render(request, "usuarios/perfil.html", context)


@login_required
def editar_perfil(request):

    utilizador = get_object_or_404(
        Utilizador.objects.select_related(
            "perfil",
            "curso",
        ),
        pk=request.user.pk,
    )

    if request.method == "POST":

        form = PerfilPessoalForm(
            request.POST,
            request.FILES,
            instance=utilizador,
        )

        remover_foto = request.POST.get("remover_foto") == "1"

        if form.is_valid():

            # Guardar os dados da fotografia anterior.
            fotografia_antiga = utilizador.foto

            fotografia_antiga_nome = getattr(
                fotografia_antiga,
                "name",
                "",
            )

            utilizador = form.save(commit=False)

            ficheiro = form.cleaned_data.get("foto_upload")
            novo_caminho = None

            try:

                # --------------------------------------------------
                # NOVA FOTOGRAFIA
                # --------------------------------------------------

                if ficheiro:

                    extensao = os.path.splitext(
                        ficheiro.name
                    )[1].lower()

                    nome_ficheiro = (
                        f"perfis/{uuid.uuid4().hex}{extensao}"
                    )

                    # Utiliza o storage configurado:
                    # armazenamento local em desenvolvimento
                    # e Cloudinary em produção, se configurado.
                    novo_caminho = default_storage.save(
                        nome_ficheiro,
                        ficheiro,
                    )

                    utilizador.foto = novo_caminho

                # --------------------------------------------------
                # REMOVER FOTOGRAFIA
                # --------------------------------------------------

                elif remover_foto:

                    utilizador.foto = None

                # --------------------------------------------------
                # GUARDAR UTILIZADOR
                # --------------------------------------------------

                utilizador.save()

                # Guardar campos ManyToMany, caso existam
                # no formulário.
                form.save_m2m()

            except Exception:

                # Eliminar a nova fotografia se a atualização
                # dos dados não tiver sido concluída.
                if novo_caminho:

                    try:
                        if default_storage.exists(novo_caminho):
                            default_storage.delete(novo_caminho)

                    except Exception:
                        pass

                # Restaurar a referência anterior.
                utilizador.foto = fotografia_antiga

                messages.error(
                    request,
                    "Não foi possível atualizar o perfil. "
                    "Verifique os dados e tente novamente."
                )

                return render(
                    request,
                    "usuarios/perfil_editar.html",
                    {
                        "form": form,
                        "utilizador": utilizador,
                    }
                )

            # --------------------------------------------------
            # ELIMINAR FOTOGRAFIA ANTIGA
            # --------------------------------------------------

            fotografia_nova_nome = getattr(
                utilizador.foto,
                "name",
                "",
            )

            if (
                fotografia_antiga_nome
                and fotografia_antiga_nome != fotografia_nova_nome
                and not fotografia_antiga_nome.startswith(
                    ("http://", "https://", "/")
                )
            ):

                try:

                    if default_storage.exists(fotografia_antiga_nome):
                        default_storage.delete(fotografia_antiga_nome)

                except Exception:

                    messages.warning(
                        request,
                        "O perfil foi atualizado, mas não foi possível "
                        "eliminar a fotografia anterior."
                    )

            messages.success(
                request,
                "Os seus dados pessoais foram atualizados com sucesso."
            )

            return redirect("perfil")

    else:

        form = PerfilPessoalForm(
            instance=utilizador
        )

    return render(
        request,
        "usuarios/perfil_editar.html",
        {
            "form": form,
            "utilizador": utilizador,
        }
    )


# ==========================================================
# LISTA E PESQUISA DE UTILIZADORES
# EXCLUSIVO DO ADMINISTRADOR
# ==========================================================

@perfis_permitidos(1)
def lista_utilizadores(request):

    pesquisa = request.GET.get("q", "").strip()

    utilizadores = (
        Utilizador.objects
        .select_related(
            "perfil",
            "curso",
        )
        .all()
    )

    if pesquisa:

        utilizadores = utilizadores.filter(
            Q(nome_completo__icontains=pesquisa)
            | Q(nome_utilizador__icontains=pesquisa)
            | Q(email__icontains=pesquisa)
            | Q(numero_estudante__icontains=pesquisa)
            | Q(numero_funcionario__icontains=pesquisa)
        )

    utilizadores = utilizadores.order_by(
        "nome_completo"
    )

    contexto = {
        "utilizadores": utilizadores,
        "pesquisa": pesquisa,
        "total_utilizadores": utilizadores.count(),
    }

    return render(
        request,
        "usuarios/lista.html",
        contexto,
    )


# ==========================================================
# DETALHES DE UTILIZADOR
# EXCLUSIVO DO ADMINISTRADOR
# ==========================================================

@perfis_permitidos(1)
def detalhe_utilizador(request, pk):

    utilizador = get_object_or_404(
        Utilizador.objects.select_related(
            "perfil",
            "curso",
        ),
        pk=pk,
    )

    return render(
        request,
        "usuarios/detalhe.html",
        {
            "utilizador": utilizador,
        }
    )


# ==========================================================
# CRIAR UTILIZADOR
# EXCLUSIVO DO ADMINISTRADOR
# ==========================================================

@perfis_permitidos(1)
def criar_utilizador(request):

    if request.method == "POST":

        form = UtilizadorForm(
            request.POST,
            request.FILES,
        )

        if form.is_valid():

            utilizador = form.save()

            messages.success(
                request,
                f"O utilizador {utilizador.nome_completo} "
                "foi criado com sucesso."
            )

            return redirect(
                "detalhe_utilizador",
                pk=utilizador.pk,
            )

    else:

        form = UtilizadorForm()

    return render(
        request,
        "usuarios/formulario.html",
        {
            "form": form,
            "titulo": "Novo utilizador",
            "descricao": (
                "Registe um novo utilizador na Biblioteca ISPM."
            ),
            "texto_botao": "Criar utilizador",
        }
    )


# ==========================================================
# EDITAR UTILIZADOR
# EXCLUSIVO DO ADMINISTRADOR
# ==========================================================

@perfis_permitidos(1)
def editar_utilizador(request, pk):

    utilizador = get_object_or_404(
        Utilizador.objects.select_related(
            "perfil",
            "curso",
        ),
        pk=pk,
    )

    if request.method == "POST":

        form = UtilizadorForm(
            request.POST,
            request.FILES,
            instance=utilizador,
        )

        if form.is_valid():

            utilizador = form.save()

            messages.success(
                request,
                f"Os dados de {utilizador.nome_completo} "
                "foram atualizados com sucesso."
            )

            return redirect(
                "detalhe_utilizador",
                pk=utilizador.pk,
            )

    else:

        form = UtilizadorForm(
            instance=utilizador,
        )

    return render(
        request,
        "usuarios/formulario.html",
        {
            "form": form,
            "utilizador": utilizador,
            "titulo": "Editar utilizador",
            "descricao": (
                "Atualize os dados e as permissões da conta."
            ),
            "texto_botao": "Guardar alterações",
        }
    )
