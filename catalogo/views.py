
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Exists, OuterRef, Prefetch, Count
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import LivroForm, ExemplarForm
from usuarios.models import Curso
from .models import (
    Livro,
    LivroAutor,
    LivroCurso,
    LivroDigital,
    Exemplar,
    ConsultaCatalogo,
    Categoria,
)

from circulacao.reservas.models import Reserva


# =========================================================
# CONSTANTES
# =========================================================

PERFIL_ADMINISTRADOR = 1
PERFIL_BIBLIOTECARIO = 2
PERFIL_DOCENTE = 3
PERFIL_ESTUDANTE = 4

PERFIS_GESTAO = (
    PERFIL_ADMINISTRADOR,
    PERFIL_BIBLIOTECARIO,
)

PERFIS_LEITORES = (
    PERFIL_DOCENTE,
    PERFIL_ESTUDANTE,
)

ESTADO_DISPONIVEL = "disponivel"
ESTADO_RESERVA_PENDENTE = "pendente"

LIVROS_POR_PAGINA = 12


# =========================================================
# CONTROLO DE PERMISSÕES
# =========================================================

def apenas_administrador_ou_bibliotecario(view_func):
    """
    Restringe as operações de gestão ao administrador
    e ao bibliotecário.
    """

    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):

        perfil_id = getattr(request.user, "perfil_id", None)

        if perfil_id not in PERFIS_GESTAO:
            messages.error(
                request,
                "Não tem autorização para efectuar esta operação."
            )
            return redirect("livro_lista")

        return view_func(request, *args, **kwargs)

    return wrapper


# =========================================================
# CONSULTA DE DISPONIBILIDADE
# =========================================================

def livros_com_disponibilidade():
    """
    Devolve obras que possuem pelo menos um exemplar físico
    com estado disponível.

    Não limita a apresentação das obras no catálogo geral.
    """

    exemplar_disponivel = Exemplar.objects.filter(
        livro_id=OuterRef("pk"),
        estado__iexact=ESTADO_DISPONIVEL
    )

    return (
        Livro.objects
        .annotate(
            tem_exemplar_disponivel=Exists(exemplar_disponivel)
        )
        .filter(tem_exemplar_disponivel=True)
    )


# =========================================================
# FUNÇÕES AUXILIARES DO CATÁLOGO
# =========================================================

def obter_filtros_catalogo(request):
    """
    Obtém e normaliza os filtros enviados pelo formulário
    de pesquisa do catálogo.
    """

    filtros = {
        "titulo": request.GET.get("titulo", "").strip(),
        "autor": request.GET.get("autor", "").strip(),
        "isbn": request.GET.get("isbn", "").strip(),
        "categoria": request.GET.get("categoria", "").strip(),
        "curso": request.GET.get("curso", "").strip(),
        "q": request.GET.get("q", "").strip(),
    }

    return filtros


def construir_termo_pesquisa(filtros):
    """
    Constrói um texto único para registar a pesquisa
    no histórico de consultas do utilizador.
    """

    partes = []

    for campo in ("q", "titulo", "autor", "isbn"):
        if filtros.get(campo):
            partes.append(filtros[campo])

    if filtros.get("categoria"):
        partes.append(f"Categoria: {filtros['categoria']}")

    if filtros.get("curso"):
        partes.append(f"Curso: {filtros['curso']}")

    return " | ".join(partes)[:255]


# =========================================================
# LISTAGEM E PESQUISA DO CATÁLOGO PÚBLICO (OPAC)
# =========================================================

def livro_lista(request):
    """
    Catálogo público da Biblioteca ISPM.

    Permite:
    - Pesquisa por título;
    - Pesquisa por autor;
    - Pesquisa por ISBN;
    - Filtro por categoria;
    - Filtro por curso;
    - Combinação dos filtros;
    - Paginação no servidor;
    - Consulta da quantidade de exemplares disponíveis.

    Não exige autenticação.
    """

    perfil_id = getattr(request.user, "perfil_id", None)

    filtros = obter_filtros_catalogo(request)

    livros = (
        Livro.objects
        .select_related(
            "categoria",
            "editora",
        )
        .prefetch_related(
            "autores",
            "cursos",
            Prefetch(
                "relacoes_cursos",
                queryset=LivroCurso.objects.select_related("curso"),
                to_attr="associacoes_cursos_lista",
            ),
            Prefetch(
                "versoes_digitais",
                queryset=LivroDigital.objects.filter(activo=True),
                to_attr="recursos_digitais_activos",
            ),
        )
        .annotate(
            total_exemplares=Count(
                "exemplares",
                distinct=True
            ),
            total_exemplares_disponiveis=Count(
                "exemplares",
                filter=Q(
                    exemplares__estado__iexact=ESTADO_DISPONIVEL
                ),
                distinct=True
            ),
        )
        .order_by("titulo", "id_livro")
    )

    # -----------------------------------------------------
    # Pesquisa geral: compatibilidade com o antigo parâmetro q
    # -----------------------------------------------------

    if filtros["q"]:
        termo = filtros["q"]

        livros = livros.filter(
            Q(titulo__icontains=termo)
            | Q(isbn__icontains=termo)
            | Q(autores__nome__icontains=termo)
            | Q(categoria__nome__icontains=termo)
            | Q(relacoes_cursos__curso__nome__icontains=termo)
        )

    # -----------------------------------------------------
    # Pesquisa por título
    # -----------------------------------------------------

    if filtros["titulo"]:
        livros = livros.filter(
            titulo__icontains=filtros["titulo"]
        )

    # -----------------------------------------------------
    # Pesquisa por autor
    # -----------------------------------------------------

    if filtros["autor"]:
        livros = livros.filter(
            autores__nome__icontains=filtros["autor"]
        )

    # -----------------------------------------------------
    # Pesquisa por ISBN
    # -----------------------------------------------------

    if filtros["isbn"]:
        livros = livros.filter(
            isbn__icontains=filtros["isbn"]
        )

    # -----------------------------------------------------
    # Filtro por categoria
    # -----------------------------------------------------

    if filtros["categoria"]:
        if filtros["categoria"].isdigit():
            livros = livros.filter(
                categoria_id=int(filtros["categoria"])
            )
        else:
            livros = livros.filter(
                categoria__nome__icontains=filtros["categoria"]
            )

    # -----------------------------------------------------
    # Filtro por curso
    # -----------------------------------------------------

    if filtros["curso"]:
        if filtros["curso"].isdigit():
            livros = livros.filter(
                relacoes_cursos__curso_id=int(filtros["curso"])
            )
        else:
            livros = livros.filter(
                relacoes_cursos__curso__nome__icontains=filtros["curso"]
            )

    # Evitar resultados repetidos quando existem vários autores
    # ou associações aos cursos.
    livros = livros.distinct()

    # -----------------------------------------------------
    # Registar o histórico de pesquisa dos leitores autenticados
    # -----------------------------------------------------

    termo_pesquisa = construir_termo_pesquisa(filtros)

    if (
        request.user.is_authenticated
        and perfil_id in PERFIS_LEITORES
        and termo_pesquisa
    ):
        ConsultaCatalogo.objects.create(
            utilizador=request.user,
            termo_pesquisa=termo_pesquisa,
        )

    # -----------------------------------------------------
    # Paginação no servidor
    # -----------------------------------------------------

    paginador = Paginator(
        livros,
        LIVROS_POR_PAGINA
    )

    pagina_obj = paginador.get_page(
        request.GET.get("page")
    )

    # -----------------------------------------------------
    # Dados dos filtros
    # -----------------------------------------------------

    categorias = Categoria.objects.order_by("nome")

    cursos = Curso.objects.order_by("nome")

    # Preservar os filtros ao navegar entre páginas.
    parametros = request.GET.copy()
    parametros.pop("page", None)

    query_string = parametros.urlencode()

    contexto = {
        # Resultados da página actual.
        "livros": pagina_obj.object_list,
        "lista_livros": pagina_obj.object_list,

        # Compatibilidade com templates anteriores.
        "livros_disponiveis": pagina_obj.object_list,

        # Paginação.
        "page_obj": pagina_obj,
        "paginator": paginador,
        "is_paginated": pagina_obj.has_other_pages(),
        "total_resultados": paginador.count,
        "query_string": query_string,

        # Filtros.
        "filtros": filtros,
        "pesquisa": filtros["q"],
        "categorias": categorias,
        "cursos": cursos,

        # Perfil e permissões.
        "perfil_id": perfil_id,
        "eh_estudante": perfil_id == PERFIL_ESTUDANTE,
        "eh_docente": perfil_id == PERFIL_DOCENTE,
        "pode_gerir_livros": perfil_id in PERFIS_GESTAO,
        "eh_visitante": not request.user.is_authenticated,
    }

    return render(
        request,
        "catalogo/livro_lista.html",
        contexto
    )


# =========================================================
# DETALHES DA OBRA BIBLIOGRÁFICA
# =========================================================

def livro_detalhe(request, pk):
    """
    Apresenta a ficha bibliográfica de uma obra.

    A consulta dos dados bibliográficos é pública.

    A informação operacional dos exemplares é limitada
    aos utilizadores autenticados com permissões adequadas.
    """

    perfil_id = getattr(request.user, "perfil_id", None)

    eh_autenticado = request.user.is_authenticated
    pode_gerir = perfil_id in PERFIS_GESTAO
    pode_solicitar = perfil_id in PERFIS_LEITORES

    livros = (
        Livro.objects
        .select_related(
            "categoria",
            "editora",
        )
        .prefetch_related(
            "autores",

            Prefetch(
                "relacoes_cursos",
                queryset=LivroCurso.objects.select_related("curso"),
                to_attr="associacoes_cursos_lista",
            ),

            Prefetch(
                "versoes_digitais",
                queryset=LivroDigital.objects.filter(activo=True),
                to_attr="recursos_digitais_activos",
            ),

            Prefetch(
                "exemplares",
                queryset=Exemplar.objects.all(),
                to_attr="exemplares_lista",
            ),

            Prefetch(
                "exemplares",
                queryset=Exemplar.objects.filter(
                    estado__iexact=ESTADO_DISPONIVEL
                ),
                to_attr="exemplares_disponiveis_lista",
            ),
        )
    )

    livro = get_object_or_404(
        livros,
        pk=pk
    )

    # -----------------------------------------------------
    # Registar consulta apenas para estudantes e docentes
    # autenticados.
    # -----------------------------------------------------

    if eh_autenticado and pode_solicitar:
        ConsultaCatalogo.objects.create(
            utilizador=request.user,
            livro=livro,
        )

    exemplares = livro.exemplares_lista
    exemplares_disponiveis = livro.exemplares_disponiveis_lista

    recursos_digitais = livro.recursos_digitais_activos
    associacoes_cursos = livro.associacoes_cursos_lista

    # -----------------------------------------------------
    # Restringir os dados operacionais.
    # -----------------------------------------------------

    if pode_gerir:
        exemplares_visiveis = exemplares
    elif pode_solicitar:
        exemplares_visiveis = exemplares_disponiveis
    else:
        exemplares_visiveis = []

    # Os recursos digitais não são apresentados a visitantes
    # não autenticados.
    if not eh_autenticado:
        recursos_digitais = []

    contexto = {
        "livro": livro,

        "perfil_id": perfil_id,

        "eh_estudante": perfil_id == PERFIL_ESTUDANTE,
        "eh_docente": perfil_id == PERFIL_DOCENTE,
        "eh_visitante": not eh_autenticado,

        "pode_gerir_livros": pode_gerir,
        "pode_solicitar_reserva": pode_solicitar,
        "pode_solicitar_emprestimo": pode_solicitar,

        "exemplares": exemplares_visiveis,
        "exemplares_disponiveis": (
            exemplares_disponiveis if pode_solicitar or pode_gerir else []
        ),
        "exemplares_disponiveis_lista": (
            exemplares_disponiveis if pode_solicitar else []
        ),

        "total_exemplares": len(exemplares),
        "total_exemplares_disponiveis": len(exemplares_disponiveis),

        "recursos_digitais": recursos_digitais,
        "associacoes_cursos": associacoes_cursos,

        "tem_recursos_digitais": bool(recursos_digitais),
        "tem_associacoes_cursos": bool(associacoes_cursos),
    }

    return render(
        request,
        "catalogo/livro_detalhe.html",
        contexto
    )


# =========================================================
# SOLICITAÇÃO DE RESERVAS
# =========================================================

@login_required
@require_POST
@transaction.atomic
def reserva_solicitar(request, pk):
    """
    Permite que estudantes e docentes solicitem reservas,
    mesmo quando não existem exemplares disponíveis.

    A reserva não representa a realização de um empréstimo.
    """

    utilizador = request.user
    perfil_id = getattr(utilizador, "perfil_id", None)

    # 1. Verificar autorização.

    if perfil_id not in PERFIS_LEITORES:
        messages.error(
            request,
            "Apenas estudantes e docentes podem solicitar reservas."
        )
        return redirect("livro_lista")

    # 2. Verificar os dados institucionais.

    if perfil_id == PERFIL_ESTUDANTE:

        if (
            not utilizador.numero_estudante
            or not utilizador.curso_id
        ):
            messages.error(
                request,
                "O estudante deve possuir número de estudante "
                "e curso associados à sua conta."
            )
            return redirect("livro_lista")

    elif perfil_id == PERFIL_DOCENTE:

        if not utilizador.numero_funcionario:
            messages.error(
                request,
                "O docente deve possuir número de funcionário "
                "associado à sua conta."
            )
            return redirect("livro_lista")

    # 3. Verificar a existência da obra.

    livro = get_object_or_404(
        Livro.objects.select_for_update(),
        pk=pk
    )

    # 4. Impedir reservas pendentes duplicadas.

    reserva_existente = Reserva.objects.filter(
        leitor=utilizador,
        livro=livro,
        estado=ESTADO_RESERVA_PENDENTE
    ).exists()

    if reserva_existente:
        messages.warning(
            request,
            "Já existe uma solicitação pendente para este livro."
        )

        return redirect(
            "livro_detalhe",
            pk=livro.pk
        )

    # 5. Validar as observações.

    observacoes = request.POST.get(
        "observacoes",
        ""
    ).strip()

    if len(observacoes) > 255:
        messages.error(
            request,
            "As observações não podem ultrapassar 255 caracteres."
        )

        return redirect(
            "livro_detalhe",
            pk=livro.pk
        )

    # 6. Criar a reserva.

    Reserva.objects.create(
        leitor=utilizador,
        livro=livro,
        estado=ESTADO_RESERVA_PENDENTE,
        observacoes=observacoes or None
    )

    messages.success(
        request,
        "A solicitação de reserva foi enviada com sucesso. "
        "Aguarde a análise da Biblioteca."
    )

    return redirect(
        "livro_detalhe",
        pk=livro.pk
    )


# =========================================================
# SINCRONIZAÇÃO DOS AUTORES
# =========================================================

def actualizar_autores_livro(livro, autores):
    """
    Actualiza as associações entre uma obra e os seus autores.
    """

    LivroAutor.objects.filter(
        livro=livro
    ).delete()

    associacoes = [
        LivroAutor(
            livro=livro,
            autor=autor
        )
        for autor in autores
    ]

    if associacoes:
        LivroAutor.objects.bulk_create(associacoes)


# =========================================================
# SINCRONIZAÇÃO DOS CURSOS
# =========================================================

def actualizar_cursos_livro(
    livro,
    cursos_basicos,
    cursos_complementares
):
    """
    Actualiza as associações entre uma obra e os cursos.

    Cada curso fica classificado como bibliografia básica
    ou bibliografia complementar.
    """

    ids_basicos = {
        curso.pk for curso in cursos_basicos
    }

    ids_complementares = {
        curso.pk for curso in cursos_complementares
    }

    if ids_basicos.intersection(ids_complementares):
        raise ValueError(
            "Um curso não pode possuir duas classificações "
            "bibliográficas para o mesmo livro."
        )

    associacoes = []

    for curso in cursos_basicos:
        associacoes.append(
            LivroCurso(
                livro=livro,
                curso=curso,
                tipo="basica"
            )
        )

    for curso in cursos_complementares:
        associacoes.append(
            LivroCurso(
                livro=livro,
                curso=curso,
                tipo="complementar"
            )
        )

    LivroCurso.objects.filter(
        livro=livro
    ).delete()

    if associacoes:
        LivroCurso.objects.bulk_create(associacoes)


# =========================================================
# REGISTO DE LIVROS
# =========================================================

@apenas_administrador_ou_bibliotecario
@transaction.atomic
def livro_criar(request):
    """
    Regista uma nova obra bibliográfica, os seus autores
    e as respectivas associações aos cursos.
    """

    if request.method == "POST":

        form = LivroForm(request.POST)

        if form.is_valid():

            livro = form.save(commit=False)
            livro.data_registo = timezone.now()

            if not livro.isbn:
                livro.isbn = None

            livro.save()

            actualizar_autores_livro(
                livro,
                form.cleaned_data["autores"]
            )

            actualizar_cursos_livro(
                livro,
                form.cleaned_data["cursos_basicos"],
                form.cleaned_data["cursos_complementares"]
            )

            messages.success(
                request,
                "O livro foi registado com sucesso."
            )

            return redirect(
                "livro_detalhe",
                pk=livro.pk
            )

        messages.error(
            request,
            "Não foi possível registar o livro. "
            "Verifique os campos e tente novamente."
        )

    else:
        form = LivroForm()

    return render(
        request,
        "catalogo/livro_form.html",
        {
            "form": form,
        }
    )


# =========================================================
# EDIÇÃO DE LIVROS
# =========================================================

@apenas_administrador_ou_bibliotecario
@transaction.atomic
def livro_editar(request, pk):
    """
    Actualiza os dados bibliográficos, autores
    e associações aos cursos.
    """

    livro = get_object_or_404(
        Livro,
        pk=pk
    )

    if request.method == "POST":

        form = LivroForm(
            request.POST,
            instance=livro
        )

        if form.is_valid():

            livro = form.save(commit=False)

            if not livro.isbn:
                livro.isbn = None

            livro.save()

            actualizar_autores_livro(
                livro,
                form.cleaned_data["autores"]
            )

            actualizar_cursos_livro(
                livro,
                form.cleaned_data["cursos_basicos"],
                form.cleaned_data["cursos_complementares"]
            )

            messages.success(
                request,
                "Os dados do livro foram actualizados com sucesso."
            )

            return redirect(
                "livro_detalhe",
                pk=livro.pk
            )

        messages.error(
            request,
            "Não foi possível actualizar o livro. "
            "Verifique os campos e tente novamente."
        )

    else:
        form = LivroForm(
            instance=livro
        )

    return render(
        request,
        "catalogo/livro_form.html",
        {
            "form": form,
            "livro": livro,
        }
    )


# =========================================================
# REGISTO DE EXEMPLARES FÍSICOS
# =========================================================

@apenas_administrador_ou_bibliotecario
@transaction.atomic
def exemplar_criar(request, pk):


    livro = get_object_or_404(
        Livro,
        pk=pk
    )

    if request.method == "POST":

        form = ExemplarForm(request.POST)

    else:

        form = ExemplarForm()

    # -----------------------------------------------------
    # Forçar o estado inicial do exemplar
    # -----------------------------------------------------

    if "estado" in form.fields:
        form.fields["estado"].initial = ESTADO_DISPONIVEL
        form.fields["estado"].disabled = True

    # -----------------------------------------------------
    # Processar formulário
    # -----------------------------------------------------

    if request.method == "POST" and form.is_valid():

        exemplar = form.save(commit=False)

        # Garantir a associação à obra seleccionada.
        exemplar.livro = livro

        # Regra obrigatória: todos os novos exemplares
        # começam com estado disponível.
        exemplar.estado = ESTADO_DISPONIVEL

        exemplar.save()

        messages.success(
            request,
            (
                f"O exemplar {exemplar.codigo} foi registado "
                f"com sucesso para o livro {livro.titulo}."
            )
        )

        return redirect(
            "livro_detalhe",
            pk=livro.pk
        )

    # -----------------------------------------------------
    # Mensagem de validação
    # -----------------------------------------------------

    if request.method == "POST" and not form.is_valid():
        messages.error(
            request,
            "Não foi possível registar o exemplar. "
            "Verifique os dados introduzidos."
        )

    return render(
        request,
        "catalogo/exemplar_form.html",
        {
            "form": form,
            "livro": livro,
        }
    )
