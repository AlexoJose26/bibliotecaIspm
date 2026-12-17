
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, Exists, OuterRef, Prefetch
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import LivroForm, ExemplarForm
from .models import (
    Livro,
    LivroAutor,
    LivroCurso,
    LivroDigital,
    Exemplar,
    ConsultaCatalogo,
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
    disponível para empréstimo.

    Esta consulta não determina quais as obras apresentadas
    no catálogo geral.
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
# LISTAGEM E PESQUISA DO CATÁLOGO
# =========================================================

@login_required
def livro_lista(request):
    """
    Apresenta todas as obras bibliográficas registadas.

    A disponibilidade dos exemplares físicos não condiciona
    a apresentação de uma obra no catálogo.
    """

    pesquisa = request.GET.get("q", "").strip()
    perfil_id = getattr(request.user, "perfil_id", None)

    livros = (
        Livro.objects
        .select_related(
            "categoria",
            "editora",
        )
        .prefetch_related(
            "autores",
            "cursos",
            "exemplares",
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
        .order_by("titulo")
    )

    if pesquisa:
        livros = livros.filter(
            Q(titulo__icontains=pesquisa)
            | Q(isbn__icontains=pesquisa)
            | Q(autores__nome__icontains=pesquisa)
            | Q(categoria__nome__icontains=pesquisa)
            | Q(cursos__nome__icontains=pesquisa)
        ).distinct()

    if pesquisa and perfil_id in PERFIS_LEITORES:
        ConsultaCatalogo.objects.create(
            utilizador=request.user,
            termo_pesquisa=pesquisa,
        )

    contexto = {
        "livros": livros,

        # Mantido para compatibilidade com o template existente.
        # Esta variável representa todas as obras registadas.
        "livros_disponiveis": livros,

        "pesquisa": pesquisa,
        "perfil_id": perfil_id,

        "eh_estudante": perfil_id == PERFIL_ESTUDANTE,
        "eh_docente": perfil_id == PERFIL_DOCENTE,

        "pode_gerir_livros": perfil_id in PERFIS_GESTAO,
    }

    return render(
        request,
        "catalogo/livro_lista.html",
        contexto
    )


# =========================================================
# DETALHES DA OBRA BIBLIOGRÁFICA
# =========================================================

@login_required
def livro_detalhe(request, pk):
    """
    Apresenta a ficha bibliográfica de uma obra.

    Separa:
    - Dados bibliográficos;
    - Autores;
    - Associações aos cursos;
    - Classificação da bibliografia;
    - Exemplares físicos;
    - Recursos digitais activos.
    """

    perfil_id = getattr(request.user, "perfil_id", None)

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

    # Registar a consulta da ficha bibliogr?fica.
    if perfil_id in PERFIS_LEITORES:
        ConsultaCatalogo.objects.create(
            utilizador=request.user,
            livro=livro,
        )

    exemplares = livro.exemplares_lista
    exemplares_disponiveis = livro.exemplares_disponiveis_lista

    recursos_digitais = livro.recursos_digitais_activos
    associacoes_cursos = livro.associacoes_cursos_lista

    contexto = {
        "livro": livro,

        "perfil_id": perfil_id,

        "eh_estudante": perfil_id == PERFIL_ESTUDANTE,
        "eh_docente": perfil_id == PERFIL_DOCENTE,

        "pode_gerir_livros": perfil_id in PERFIS_GESTAO,
        "pode_solicitar_reserva": perfil_id in PERFIS_LEITORES,

        "exemplares": exemplares,
        "exemplares_disponiveis": exemplares_disponiveis,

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
    Permite que estudantes e docentes solicitem reservas
    mesmo quando não existem exemplares físicos disponíveis.

    Uma reserva não representa a realização de um empréstimo.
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

    # 2. Validar os dados institucionais.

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

    A restrição única livro-curso é respeitada.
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

    # Substituir as associações anteriores.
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

            # Guardar autores.
            actualizar_autores_livro(
                livro,
                form.cleaned_data["autores"]
            )

            # Guardar associações aos cursos.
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
    e associações aos cursos de uma obra.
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

            # Actualizar autores.
            actualizar_autores_livro(
                livro,
                form.cleaned_data["autores"]
            )

            # Actualizar associações aos cursos.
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
    """
    Regista uma unidade física de uma obra bibliográfica.

    Cada exemplar possui o seu próprio código,
    localização e estado de circulação.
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
