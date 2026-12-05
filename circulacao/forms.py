from django import forms
from django.utils import timezone

from usuarios.models import Utilizador
from catalogo.models import Exemplar

from .models import (
    Emprestimo,
    LeituraPresencial,
    SolicitacaoEmprestimo,
)


# =========================================================
# FUNÇÕES AUXILIARES
# =========================================================

def exemplar_tem_ocupacao(exemplar):
    """
    Verifica se existe empréstimo ou leitura presencial
    em aberto para o exemplar.
    """

    emprestimo_aberto = Emprestimo.objects.filter(
        exemplar=exemplar,
        data_devolucao__isnull=True,
    ).exists()

    leitura_aberta = LeituraPresencial.objects.filter(
        exemplar=exemplar,
        hora_fim__isnull=True,
    ).exists()

    return emprestimo_aberto or leitura_aberta


def configurar_data_minima(campo):
    """
    Define a data actual como limite mínimo do campo.
    """

    campo.widget.attrs["min"] = (
        timezone.localdate().isoformat()
    )


# =========================================================
# FORMULÁRIO: EMPRÉSTIMO DIRECTO
# =========================================================

class EmprestimoForm(forms.ModelForm):

    """
    Formulário de registo directo de empréstimos
    para funcionários.

    No fluxo normal, os empréstimos são criados através
    da confirmação da entrega de uma solicitação aprovada.
    """

    class Meta:
        model = Emprestimo

        fields = [
            "leitor",
            "exemplar",
            "data_prevista",
            "observacoes",
        ]

        labels = {
            "leitor": "Leitor",
            "exemplar": "Exemplar",
            "data_prevista": "Data prevista de devolução",
            "observacoes": "Observações",
        }

        widgets = {
            "leitor": forms.Select(
                attrs={
                    "class": "form-control",
                }
            ),

            "exemplar": forms.Select(
                attrs={
                    "class": "form-control",
                }
            ),

            "data_prevista": forms.DateInput(
                attrs={
                    "class": "form-control",
                    "type": "date",
                }
            ),

            "observacoes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "Observações adicionais...",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["leitor"].queryset = (
            Utilizador.objects.filter(activo=True)
            .select_related("perfil")
            .order_by("nome_completo")
        )

        self.fields["exemplar"].queryset = (
            Exemplar.objects.filter(
                estado__iexact="disponivel"
            )
            .select_related("livro")
            .order_by("codigo")
        )

        self.fields["leitor"].empty_label = (
            "Seleccione o leitor"
        )

        self.fields["exemplar"].empty_label = (
            "Seleccione o exemplar"
        )

        configurar_data_minima(
            self.fields["data_prevista"]
        )

        self.fields["observacoes"].required = False

    def clean_data_prevista(self):

        data = self.cleaned_data["data_prevista"]

        if data < timezone.localdate():
            raise forms.ValidationError(
                "A data prevista não pode ser anterior à data actual."
            )

        return data

    def clean_exemplar(self):

        exemplar = self.cleaned_data["exemplar"]

        if (exemplar.estado or "").lower() != "disponivel":
            raise forms.ValidationError(
                "O exemplar seleccionado não está disponível."
            )

        if exemplar_tem_ocupacao(exemplar):
            raise forms.ValidationError(
                "Este exemplar já possui um empréstimo "
                "ou uma leitura presencial em aberto."
            )

        return exemplar


# =========================================================
# FORMULÁRIO: LEITURA PRESENCIAL
# =========================================================

class LeituraPresencialForm(forms.ModelForm):

    """
    Formulário de registo de consultas presenciais
    na biblioteca.
    """

    class Meta:
        model = LeituraPresencial

        fields = [
            "leitor",
            "exemplar",
            "assinatura_ok",
            "observacoes",
        ]

        labels = {
            "leitor": "Leitor",
            "exemplar": "Exemplar",
            "assinatura_ok": "Assinatura confirmada",
            "observacoes": "Observações",
        }

        widgets = {
            "leitor": forms.Select(
                attrs={
                    "class": "form-control",
                }
            ),

            "exemplar": forms.Select(
                attrs={
                    "class": "form-control",
                }
            ),

            "assinatura_ok": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),

            "observacoes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "Observações da consulta...",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["leitor"].queryset = (
            Utilizador.objects.filter(activo=True)
            .select_related("perfil")
            .order_by("nome_completo")
        )

        self.fields["exemplar"].queryset = (
            Exemplar.objects.filter(
                estado__iexact="disponivel"
            )
            .select_related("livro")
            .order_by("codigo")
        )

        self.fields["leitor"].empty_label = (
            "Seleccione o leitor"
        )

        self.fields["exemplar"].empty_label = (
            "Seleccione o exemplar"
        )

        self.fields["observacoes"].required = False

    def clean_exemplar(self):

        exemplar = self.cleaned_data["exemplar"]

        if (exemplar.estado or "").lower() != "disponivel":
            raise forms.ValidationError(
                "O exemplar seleccionado não está disponível."
            )

        if exemplar_tem_ocupacao(exemplar):
            raise forms.ValidationError(
                "Este exemplar já possui um empréstimo "
                "ou uma leitura presencial em aberto."
            )

        return exemplar


# =========================================================
# FORMULÁRIO: SOLICITAR EMPRÉSTIMO
# =========================================================

class SolicitarEmprestimoForm(forms.Form):

    """
    Utilizado por estudantes e docentes para solicitar
    um exemplar físico de um livro.
    """

    exemplar = forms.ModelChoiceField(
        queryset=Exemplar.objects.none(),
        label="Exemplar disponível",
        empty_label="Seleccione um exemplar",
        widget=forms.Select(
            attrs={
                "class": "form-control",
            }
        ),
    )

    observacoes = forms.CharField(
        label="Observações",
        required=False,
        max_length=255,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Informações adicionais (opcional)...",
            }
        ),
    )

    def __init__(self, *args, livro=None, **kwargs):
        super().__init__(*args, **kwargs)

        exemplares = Exemplar.objects.filter(
            estado__iexact="disponivel"
        ).select_related("livro")

        if livro is not None:
            exemplares = exemplares.filter(
                livro=livro
            )

        self.fields["exemplar"].queryset = (
            exemplares.order_by("codigo")
        )

    def clean_exemplar(self):

        exemplar = self.cleaned_data["exemplar"]

        if (exemplar.estado or "").lower() != "disponivel":
            raise forms.ValidationError(
                "O exemplar seleccionado já não está disponível."
            )

        if exemplar_tem_ocupacao(exemplar):
            raise forms.ValidationError(
                "O exemplar já está associado a uma operação em curso."
            )

        pedido_aprovado = SolicitacaoEmprestimo.objects.filter(
            exemplar=exemplar,
            estado="aprovada",
        ).exists()

        if pedido_aprovado:
            raise forms.ValidationError(
                "Este exemplar já está reservado para "
                "uma solicitação aprovada."
            )

        return exemplar


# =========================================================
# FORMULÁRIO: CONFIRMAR ENTREGA FÍSICA
# =========================================================

class ConfirmarEntregaForm(forms.Form):

    """
    Utilizado pelo funcionário no momento da entrega física.

    A submissão deste formulário permite criar o empréstimo
    efectivo e actualizar o estado do exemplar.
    """

    data_prevista = forms.DateField(
        label="Data prevista de devolução",
        widget=forms.DateInput(
            attrs={
                "class": "form-control",
                "type": "date",
            }
        ),
    )

    observacoes = forms.CharField(
        label="Observações do empréstimo",
        required=False,
        max_length=255,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Observações adicionais (opcional)...",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        configurar_data_minima(
            self.fields["data_prevista"]
        )

    def clean_data_prevista(self):

        data = self.cleaned_data["data_prevista"]

        if data < timezone.localdate():
            raise forms.ValidationError(
                "A data prevista não pode ser anterior à data actual."
            )

        return data
