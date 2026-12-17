from django import forms

from usuarios.models import Utilizador
from catalogo.models import Livro

from .models import Reserva


class ReservaForm(forms.ModelForm):

    class Meta:
        model = Reserva
        fields = [
            "leitor",
            "livro",
            "observacoes",
        ]

        widgets = {
            "leitor": forms.Select(attrs={
                "class": "form-select",
            }),

            "livro": forms.Select(attrs={
                "class": "form-select",
            }),

            "observacoes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Observações adicionais (opcional)",
            }),
        }

        labels = {
            "leitor": "Leitor",
            "livro": "Livro",
            "observacoes": "Observações",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["leitor"].queryset = (
            Utilizador.objects.filter(activo=True)
            .order_by("nome_completo")
        )

        self.fields["livro"].queryset = (
            Livro.objects.all().order_by("titulo")
        )

        for nome, field in self.fields.items():
            field.required = nome != "observacoes"

    def clean(self):
        cleaned_data = super().clean()

        leitor = cleaned_data.get("leitor")
        livro = cleaned_data.get("livro")

        if leitor and livro:
            existe = Reserva.objects.filter(
                leitor=leitor,
                livro=livro,
                estado="pendente",
            ).exists()

            if existe:
                raise forms.ValidationError(
                    "Este leitor já possui uma reserva pendente "
                    "para o livro seleccionado."
                )

        return cleaned_data
