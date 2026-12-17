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
