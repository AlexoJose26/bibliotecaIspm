from django import forms
from django.utils import timezone
from usuarios.models import Utilizador
from catalogo.models import Exemplar
from circulacao.models import (
    Emprestimo,
    LeituraPresencial,
    SolicitacaoEmprestimo,
)


def exemplar_tem_ocupacao(exemplar):
   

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
