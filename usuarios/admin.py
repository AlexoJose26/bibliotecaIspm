
from django.contrib import admin

from .models import Utilizador, Perfil, Curso


@admin.register(Utilizador)
class UtilizadorAdmin(admin.ModelAdmin):

    list_display = (
        "id_utilizador",
        "nome_completo",
        "nome_utilizador",
        "perfil",
        "curso",
        "email",
        "activo",
        "data_registo",
    )

    list_display_links = (
        "nome_completo",
        "nome_utilizador",
    )

    list_filter = (
        "perfil",
        "curso",
        "activo",
    )

    search_fields = (
        "nome_completo",
        "nome_utilizador",
        "email",
        "telefone",
        "numero_estudante",
        "numero_funcionario",
    )

    ordering = ("nome_completo",)

    list_per_page = 20

    readonly_fields = (
        "id_utilizador",
        "password",
        "data_registo",
    )

    fieldsets = (
        ("Identificação", {
            "fields": (
                "id_utilizador",
                "nome_completo",
                "foto",
            )
        }),

        ("Dados de acesso", {
            "fields": (
                "nome_utilizador",
                "password",
                "email",
                "telefone",
            )
        }),

        ("Vínculo institucional", {
            "fields": (
                "perfil",
                "curso",
                "numero_estudante",
                "numero_funcionario",
            )
        }),

        ("Estado da conta", {
            "fields": (
                "activo",
                "data_registo",
            )
        }),
    )

    def has_add_permission(self, request):
        # A criação será activada com formulário próprio
        # para garantir a codificação correcta das palavras-passe.
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):

    list_display = (
        "id_perfil",
        "nome",
        "descricao",
    )

    search_fields = ("nome",)


@admin.register(Curso)
class CursoAdmin(admin.ModelAdmin):

    list_display = (
        "id_curso",
        "nome",
        "sigla",
    )

    search_fields = (
        "nome",
        "sigla",
    )
