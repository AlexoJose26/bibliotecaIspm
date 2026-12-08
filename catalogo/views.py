from functools import wraps

from django.contrib import messages

from django.contrib.auth.decorators import login_required

from django.db import transaction

from django.db.models import Q, Exists, OuterRef, Prefetch

from django.shortcuts import render, redirect, get_object_or_404

from django.utils import timezone

from django.views.decorators.http import require_POST

from .forms import LivroForm, ExemplarForm

from .models import Livro, LivroAutor, Exemplar

from reservas.models import Reserva

# =========================================================

# CONSTANTES DOS PERFIS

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

# =========================================================

# CONTROLO DE PERMISSÕES

# =========================================================

def apenas_administrador_ou_bibliotecario(view_func):

    """

    Permite o acesso apenas ao administrador e bibliotecário.

    """

    @wraps(view_func)

    @login_required

    def wrapper(request, *args, **kwargs):

        if request.user.perfil_id not in PERFIS_GESTAO:

            messages.error(

                request,

                "Não tem autorização para efectuar esta operação."

            )

            return redirect("livro_lista")

        return view_func(request, *args, **kwargs)

    return wrapper

# =========================================================

# CONSULTA DE LIVROS DISPONÍVEIS

# =========================================================

def livros_com_disponibilidade():

    """

    Devolve livros que possuem pelo menos um exemplar

    com estado 'disponivel'.

    """

    exemplar_disponivel = Exemplar.objects.filter(

        livro_id=OuterRef("pk"),

        estado__iexact=ESTADO_DISPONIVEL

    )

    return (

        Livro.objects

        .annotate(

            tem_exemplar_disponivel=Exists(

                exemplar_disponivel

            )

        )

        .filter(tem_exemplar_disponivel=True)

    )

# =========================================================

# LISTAGEM E PESQUISA DE LIVROS

# =========================================================

def livro_lista(request):

    """

    Administrador e bibliotecário:

        Consultam todos os livros.

    Docente e estudante:

        Consultam apenas livros com exemplares disponíveis.

    """

    pesquisa = request.GET.get("q", "").strip()

    perfil_id = getattr(request.user, 'perfil_id', None)

    livros = (

        Livro.objects

        .select_related(

            "categoria",

            "editora"

        )

        .prefetch_related(

            "autores",

            "cursos"

        )

        .order_by("titulo")

    )

    # Restrição para estudantes e docentes.

    if perfil_id not in PERFIS_GESTAO:

        livros = livros.filter(

            pk__in=livros_com_disponibilidade().values("pk")

        )

    # Pesquisa por título, ISBN, autor, categoria ou curso.

    if pesquisa:

        livros = livros.filter(

            Q(titulo__icontains=pesquisa)

            | Q(isbn__icontains=pesquisa)

            | Q(autores__nome__icontains=pesquisa)

            | Q(categoria__nome__icontains=pesquisa)

            | Q(cursos__nome__icontains=pesquisa)

        ).distinct()

    contexto = {

        "livros": livros,

        "livros_disponiveis": (

            livros if perfil_id not in PERFIS_GESTAO else None

        ),

        "pesquisa": pesquisa,

        "perfil_id": perfil_id,

        "eh_estudante": (

            perfil_id == PERFIL_ESTUDANTE

        ),

        "eh_docente": (

            perfil_id == PERFIL_DOCENTE

        ),

        "pode_gerir_livros": (

            perfil_id in PERFIS_GESTAO

        ),

    }

    return render(

        request,

        "catalogo/livro_lista.html",

        contexto

    )

# =========================================================

# DETALHES DE UM LIVRO

# =========================================================

def livro_detalhe(request, pk):

    """

    Estudantes e docentes só podem consultar livros disponíveis.

    Administrador e bibliotecário podem consultar todos

    os livros e os respectivos exemplares.

    """

    perfil_id = getattr(request.user, 'perfil_id', None)

    # Consulta principal do livro.

    livros = (

        Livro.objects

        .select_related(

            "categoria",

            "editora"

        )

        .prefetch_related(

            "autores",

            "cursos",

            "versoes_digitais",

            Prefetch(

                "exemplares",

                queryset=Exemplar.objects.filter(

                    estado__iexact=ESTADO_DISPONIVEL

                ),

                to_attr="exemplares_disponiveis_lista"

            )

        )

    )

    # Estudantes e docentes só podem abrir livros disponíveis.

    if perfil_id not in PERFIS_GESTAO:

        livros = livros.filter(

            pk__in=livros_com_disponibilidade().values("pk")

        )

    livro = get_object_or_404(

        livros,

        pk=pk

    )

    # Lista de exemplares disponíveis carregada pelo Prefetch.

    exemplares_disponiveis = (

        livro.exemplares_disponiveis_lista

    )

    # Quantidade de exemplares disponíveis.

    total_exemplares_disponiveis = len(

        exemplares_disponiveis

    )

    # Contexto enviado ao template.

    contexto = {

        "livro": livro,

        "perfil_id": perfil_id,

        "exemplares_disponiveis": exemplares_disponiveis,

        "total_exemplares_disponiveis": (

            total_exemplares_disponiveis

        ),

        "eh_estudante": (

            perfil_id == PERFIL_ESTUDANTE

        ),

        "eh_docente": (

            perfil_id == PERFIL_DOCENTE

        ),

        "pode_gerir_livros": (

            perfil_id in PERFIS_GESTAO

        ),

        "pode_solicitar_reserva": (

            perfil_id in PERFIS_LEITORES

        ),

    }

    return render(

        request,

        "catalogo/livro_detalhe.html",

        contexto

    )

# =========================================================

# SOLICITAÇÃO DE RESERVA

# =========================================================

@login_required

@require_POST

@transaction.atomic

def reserva_solicitar(request, pk):

    """

    Permite que estudantes e docentes solicitem a reserva

    de livros que tenham exemplares disponíveis.

    Verifica:

        - Perfil autorizado.

        - Dados institucionais obrigatórios.

        - Disponibilidade do livro.

        - Existência de outra reserva pendente.

        - Limite de caracteres das observações.

    """

    utilizador = request.user

    perfil_id = utilizador.perfil_id

    # -----------------------------------------------------

    # 1. Verificar o perfil

    # -----------------------------------------------------

    if perfil_id not in PERFIS_LEITORES:

        messages.error(

            request,

            "Apenas estudantes e docentes podem solicitar reservas."

        )

        return redirect("livro_lista")

    # -----------------------------------------------------

    # 2. Verificar os dados institucionais

    # -----------------------------------------------------

    if perfil_id == PERFIL_ESTUDANTE:

        if (

            not utilizador.numero_estudante

            or not utilizador.curso_id

        ):

            messages.error(

                request,

                "Para solicitar uma reserva, o estudante deve possuir "

                "número de estudante e curso associados à sua conta."

            )

            return redirect("livro_lista")

    elif perfil_id == PERFIL_DOCENTE:

        if not utilizador.numero_funcionario:

            messages.error(

                request,

                "Para solicitar uma reserva, o docente deve possuir "

                "número de funcionário associado à sua conta."

            )

            return redirect("livro_lista")

    # -----------------------------------------------------

    # 3. Verificar se o livro existe e está disponível

    # -----------------------------------------------------

    livro = get_object_or_404(

        livros_com_disponibilidade().select_for_update(),

        pk=pk

    )

    # -----------------------------------------------------

    # 4. Verificar reserva pendente existente

    # -----------------------------------------------------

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

    # -----------------------------------------------------

    # 5. Validar observações

    # -----------------------------------------------------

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

    # -----------------------------------------------------

    # 6. Criar a solicitação

    # -----------------------------------------------------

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

# REGISTO DE LIVROS

# =========================================================

@apenas_administrador_ou_bibliotecario

@transaction.atomic

def livro_criar(request):

    """

    Regista um novo livro e associa os autores seleccionados.

    Acesso exclusivo ao administrador e bibliotecário.

    """

    if request.method == "POST":

        form = LivroForm(request.POST)

        if form.is_valid():

            livro = form.save(commit=False)

            livro.data_registo = timezone.now()

            if not livro.isbn:

                livro.isbn = None

            livro.save()

            # Associação dos autores.

            autores_seleccionados = (

                form.cleaned_data["autores"]

            )

            LivroAutor.objects.filter(

                livro=livro

            ).delete()

            LivroAutor.objects.bulk_create([

                LivroAutor(

                    livro=livro,

                    autor=autor

                )

                for autor in autores_seleccionados

            ])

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

    Actualiza os dados bibliográficos e os autores associados.

    Acesso exclusivo ao administrador e bibliotecário.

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

            # Actualizar os autores associados.

            autores_seleccionados = (

                form.cleaned_data["autores"]

            )

            LivroAutor.objects.filter(

                livro=livro

            ).delete()

            LivroAutor.objects.bulk_create([

                LivroAutor(

                    livro=livro,

                    autor=autor

                )

                for autor in autores_seleccionados

            ])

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

    """

    Regista um exemplar físico associado a um livro.

    Apenas administrador e bibliotecário podem efectuar

    esta operação.

    """

    livro = get_object_or_404(

        Livro,

        pk=pk

    )

    if request.method == "POST":

        form = ExemplarForm(request.POST)

        if form.is_valid():

            exemplar = form.save(commit=False)

            exemplar.livro = livro

            exemplar.save()

            messages.success(

                request,

                f"O exemplar {exemplar.codigo} foi registado "

                f"com sucesso para o livro {livro.titulo}."

            )

            return redirect(

                "livro_detalhe",

                pk=livro.pk

            )

        messages.error(

            request,

            "Não foi possível registar o exemplar. "

            "Verifique os dados introduzidos."

        )

    else:

        form = ExemplarForm()

    return render(

        request,

        "catalogo/exemplar_form.html",

        {

            "form": form,

            "livro": livro,

        }

    )
