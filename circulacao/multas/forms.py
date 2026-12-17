
from pathlib import Path

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from circulacao.models import Emprestimo
from .models import Multa, PagamentoMulta


class MultaForm(forms.ModelForm):

    class Meta:
        model = Multa
        fields = ["emprestimo", "valor"]
        labels = {
            "emprestimo": "Empréstimo",
            "valor": "Valor da multa",
        }
        widgets = {
            "emprestimo": forms.Select(attrs={
                "class": "form-control",
            }),
            "valor": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "Ex.: 500.00",
                "min": "0",
                "step": "0.01",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        hoje = timezone.localdate()

        self.fields["emprestimo"].queryset = (
            Emprestimo.objects
            .filter(
                multa__isnull=True,
                data_devolucao__isnull=True,
                data_prevista__lt=hoje,
            )
            .select_related(
                "leitor",
                "exemplar",
                "funcionario",
            )
            .order_by("data_prevista")
        )

        self.fields["emprestimo"].empty_label = (
            "Seleccione o empréstimo em atraso"
        )

    def clean_valor(self):
        valor = self.cleaned_data.get("valor")

        if valor is not None and valor <= 0:
            raise ValidationError(
                "O valor da multa deve ser superior a zero."
            )

        return valor

    def clean_emprestimo(self):
        emprestimo = self.cleaned_data.get("emprestimo")

        if emprestimo:
            if Multa.objects.filter(emprestimo=emprestimo).exists():
                raise ValidationError(
                    "Este empréstimo já possui uma multa registada."
                )

            hoje = timezone.localdate()

            if emprestimo.data_devolucao is not None:
                raise ValidationError(
                    "Este empréstimo já foi devolvido."
                )

            if emprestimo.data_prevista >= hoje:
                raise ValidationError(
                    "Só é possível aplicar multa a empréstimos em atraso."
                )

        return emprestimo


class PagamentoMultaForm(forms.ModelForm):

    class Meta:
        model = PagamentoMulta
        fields = [
            "referencia_transferencia",
            "comprovativo",
        ]

        labels = {
            "referencia_transferencia": "Referência da transferência",
            "comprovativo": "Comprovativo da transferência",
        }

        widgets = {
            "referencia_transferencia": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Referência indicada pelo banco",
                "maxlength": "100",
            }),
            "comprovativo": forms.ClearableFileInput(attrs={
                "class": "form-control",
                "accept": ".pdf,.jpg,.jpeg,.png",
            }),
        }

    def clean_comprovativo(self):
        ficheiro = self.cleaned_data.get("comprovativo")

        if not ficheiro:
            raise ValidationError(
                "É obrigatório anexar o comprovativo."
            )

        extensao = Path(ficheiro.name).suffix.lower()

        extensoes_validas = {
            ".pdf",
            ".jpg",
            ".jpeg",
            ".png",
        }

        if extensao not in extensoes_validas:
            raise ValidationError(
                "Formato inválido. Envie PDF, JPG ou PNG."
            )

        tamanho_maximo = 5 * 1024 * 1024

        if ficheiro.size > tamanho_maximo:
            raise ValidationError(
                "O comprovativo não pode ultrapassar 5 MB."
            )

        assinatura = ficheiro.read(8)
        ficheiro.seek(0)

        assinaturas_validas = {
            ".pdf": lambda b: b.startswith(b"%PDF-"),
            ".jpg": lambda b: b.startswith(b"\xff\xd8\xff"),
            ".jpeg": lambda b: b.startswith(b"\xff\xd8\xff"),
            ".png": lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"),
        }

        if not assinaturas_validas[extensao](assinatura):
            raise ValidationError(
                "O conteúdo do ficheiro não corresponde ao formato indicado."
            )

        return ficheiro
