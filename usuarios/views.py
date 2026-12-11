
from functools import wraps
import os
import uuid

from django.core.files.storage import default_storage
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_POST

from circulacao.models import Emprestimo
from multas.models import Multa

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
        {"form": form}
    )



@require_POST
@login_required
def terminar_sessao(request):

    logout(request)

    messages.success(
        request,
        "Sessão terminada com sucesso."
    )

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

    # ------------------------------------------------------
    # TOTAL DE EMPRÉSTIMOS
    # ------------------------------------------------------

    total_emprestimos = Emprestimo.objects.filter(
        leitor=utilizador
    ).count()

    # ------------------------------------------------------
    # MULTAS ASSOCIADAS AO UTILIZADOR
    # ------------------------------------------------------

    multas_query = Multa.objects.filter(
        emprestimo__leitor=utilizador
    )

    total_multas = multas_query.count()

    # ------------------------------------------------------
    # CINCO MULTAS MAIS RECENTES
    # ------------------------------------------------------

    multas_recentes = (
        multas_query
        .select_related(
            "emprestimo",
            "emprestimo__exemplar",
            "emprestimo__exemplar__livro",
        )
        .order_by("-pk")[:5]
    )

    # ------------------------------------------------------
    # ESTATÍSTICAS DO PERFIL
    # ------------------------------------------------------

    context = {
        "utilizador": utilizador,

        "total_emprestimos": total_emprestimos,

        "total_multas": total_multas,

        "multas_recentes": multas_recentes,

        # As consultas individuais ao catálogo ainda não
        # estão confirmadas como sendo registadas na base de dados.
        "total_consultas": None,
    }

    return render(
        request,
        "usuarios/perfil.html",
        context,
    )


# ==========================================================
# EDITAR PERFIL PESSOAL
# ==========================================================

@login_required
def editar_perfil(request):

    utilizador = get_object_or_404(
        Utilizador.objects.select_related("perfil", "curso"),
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

            # Guardar a fotografia antiga antes das alterações.
            fotografia_antiga = utilizador.foto

            utilizador = form.save(commit=False)

            ficheiro = form.cleaned_data.get("foto_upload")
            novo_caminho = None

            try:

                # Se existir uma nova fotografia, guardar primeiro.
                if ficheiro:

                    extensao = os.path.splitext(
                        ficheiro.name
                    )[1].lower()

                    nome_ficheiro = (
                        f"perfis/{uuid.uuid4().hex}{extensao}"
                    )

                    novo_caminho = default_storage.save(
                        nome_ficheiro,
                        ficheiro,
                    )

                    utilizador.foto = novo_caminho

                # Remover fotografia apenas quando não existe
                # um novo ficheiro enviado.
                elif remover_foto:
                    utilizador.foto = None

                # Guardar os dados do utilizador.
                utilizador.save()

            except Exception:

                # Se a actualização falhar, eliminar a nova
                # fotografia para evitar ficheiros abandonados.
                if novo_caminho:
                    try:
                        if default_storage.exists(novo_caminho):
                            default_storage.delete(novo_caminho)
                    except Exception:
                        pass

                # Restaurar a referência da fotografia anterior.
                utilizador.foto = fotografia_antiga

                messages.error(
                    request,
                    "Não foi possível actualizar o perfil. "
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

            # Só eliminar a fotografia antiga depois de
            # confirmar que os dados foram guardados.
            if (
                fotografia_antiga
                and fotografia_antiga != utilizador.foto
                and not fotografia_antiga.startswith(
                    ("http://", "https://", "/")
                )
            ):

                try:
                    if default_storage.exists(fotografia_antiga):
                        default_storage.delete(fotografia_antiga)

                except Exception:
                    messages.warning(
                        request,
                        "O perfil foi actualizado, mas não foi "
                        "possível eliminar a fotografia anterior."
                    )

            messages.success(
                request,
                "Os seus dados pessoais foram actualizados com sucesso."
            )

            return redirect("perfil")

    else:
        form = PerfilPessoalForm(instance=utilizador)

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
        .select_related("perfil", "curso")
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

    utilizadores = utilizadores.order_by("nome_completo")

    contexto = {
        "utilizadores": utilizadores,
        "pesquisa": pesquisa,
        "total_utilizadores": utilizadores.count(),
    }

    return render(
        request,
        "usuarios/lista.html",
        contexto
    )


# ==========================================================
# DETALHES DE UTILIZADOR
# EXCLUSIVO DO ADMINISTRADOR
# ==========================================================

@perfis_permitidos(1)
def detalhe_utilizador(request, pk):

    utilizador = get_object_or_404(
        Utilizador.objects.select_related("perfil", "curso"),
        pk=pk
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
            request.FILES
        )

        if form.is_valid():

            utilizador = form.save()

            messages.success(
                request,
                f"O utilizador {utilizador.nome_completo} foi criado com sucesso."
            )

            return redirect(
                "detalhe_utilizador",
                pk=utilizador.pk
            )

    else:
        form = UtilizadorForm()

    return render(
        request,
        "usuarios/formulario.html",
        {
            "form": form,
            "titulo": "Novo utilizador",
            "descricao": "Registe um novo utilizador na Biblioteca ISPM.",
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
        Utilizador,
        pk=pk
    )

    if request.method == "POST":

        form = UtilizadorForm(
            request.POST,
            request.FILES,
            instance=utilizador
        )

        if form.is_valid():

            utilizador = form.save()

            messages.success(
                request,
                f"Os dados de {utilizador.nome_completo} foram actualizados."
            )

            return redirect(
                "detalhe_utilizador",
                pk=utilizador.pk
            )

    else:
        form = UtilizadorForm(
            instance=utilizador
        )

    return render(
        request,
        "usuarios/formulario.html",
        {
            "form": form,
            "utilizador": utilizador,
            "titulo": "Editar utilizador",
            "descricao": "Actualize os dados e as permissões da conta.",
            "texto_botao": "Guardar alterações",
        }
    )
