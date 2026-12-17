
from django import forms

from catalogo.models import Livro
from usuarios.models import Curso

from .models import PedidoAquisicao


class PedidoAquisicaoForm(forms.ModelForm):

    livro = forms.ModelChoiceField(
        queryset=Livro.objects.none(),
        label="Livro",
        empty_label="Seleccione um livro do catálogo",
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
        help_text="Seleccione a obra que pretende recomendar para aquisição.",
    )

    class Meta:
        model = PedidoAquisicao

        fields = [
            "curso",
            "justificacao",
        ]

        widgets = {
            "curso": forms.Select(attrs={
                "class": "form-select",
            }),

            "justificacao": forms.Textarea(attrs={
                "class": "form-control",
                "placeholder": (
                    "Explique por que razão este livro deve ser adquirido "
                    "(opcional)"
                ),
                "rows": 4,
                "maxlength": 255,
            }),
        }

        labels = {
            "curso": "Curso relacionado",
            "justificacao": "Justificação do pedido",
        }

        help_texts = {
            "curso": "Seleccione o curso relacionado com o livro.",
            "justificacao": "Apresente os motivos para a aquisição.",
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.user = user

        self.fields["livro"].queryset = (
            Livro.objects.prefetch_related("autores").all()
        )

        self.fields["curso"].queryset = Curso.objects.all()
        self.fields["curso"].required = False
        self.fields["justificacao"].required = False

        self.fields["curso"].empty_label = (
            "Seleccione um curso (opcional)"
        )

        self.is_docente = (
            user is not None and user.perfil_id == 3
        )

        if self.is_docente:
            self.fields["curso"].disabled = True
            self.fields["curso"].required = False
            self.fields["curso"].initial = None

            self.fields["curso"].help_text = (
                "O curso não é necessário para pedidos submetidos por docentes."
            )

    def clean_curso(self):
        if self.is_docente:
            return None

        return self.cleaned_data.get("curso")

    def clean_justificacao(self):
        justificacao = self.cleaned_data.get("justificacao")

        return justificacao.strip() if justificacao else None

    def save(self, commit=True):
        pedido = super().save(commit=False)

        livro = self.cleaned_data["livro"]

        pedido.titulo = livro.titulo

        autores = [
            autor.nome
            for autor in livro.autores.all()
        ]

        pedido.autor = ", ".join(autores) if autores else None

        if self.is_docente:
            pedido.curso = None

        if commit:
            pedido.save()
            self.save_m2m()

        return pedido
