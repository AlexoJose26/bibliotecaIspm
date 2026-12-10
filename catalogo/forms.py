
from django import forms

from usuarios.models import Curso
from .models import Livro, Autor, Categoria, Editora, Exemplar, LivroCurso


class LivroForm(forms.ModelForm):

    autores = forms.ModelMultipleChoiceField(
        queryset=Autor.objects.none(),
        required=False,
        label="Autores",
        widget=forms.SelectMultiple(attrs={
            "class": "form-control",
            "size": "6",
        }),
        help_text=(
            "Pode seleccionar vários autores. "
            "Mantenha Ctrl pressionado para seleccionar mais de um."
        ),
    )

    cursos_basicos = forms.ModelMultipleChoiceField(
        queryset=Curso.objects.none(),
        required=False,
        label="Bibliografia básica",
        widget=forms.SelectMultiple(attrs={
            "class": "form-control",
            "size": "6",
        }),
        help_text="Seleccione os cursos para os quais o livro é bibliografia básica.",
    )

    cursos_complementares = forms.ModelMultipleChoiceField(
        queryset=Curso.objects.none(),
        required=False,
        label="Bibliografia complementar",
        widget=forms.SelectMultiple(attrs={
            "class": "form-control",
            "size": "6",
        }),
        help_text="Seleccione os cursos para os quais o livro é bibliografia complementar.",
    )

    class Meta:
        model = Livro
        fields = [
            "titulo",
            "isbn",
            "autores",
            "categoria",
            "editora",
            "ano_publicacao",
            "edicao",
            "descricao",
            "cursos_basicos",
            "cursos_complementares",
        ]

        labels = {
            "titulo": "Título do livro",
            "isbn": "ISBN",
            "categoria": "Categoria académica",
            "editora": "Editora",
            "ano_publicacao": "Ano de publicação",
            "edicao": "Edição",
            "descricao": "Descrição",
        }

        widgets = {
            "titulo": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Introduza o título do livro",
                "autocomplete": "off",
            }),
            "isbn": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Introduza o ISBN",
            }),
            "categoria": forms.Select(attrs={
                "class": "form-control",
            }),
            "editora": forms.Select(attrs={
                "class": "form-control",
            }),
            "ano_publicacao": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "Ex.: 2024",
                "min": "1000",
                "max": "2100",
            }),
            "edicao": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Ex.: 2.ª edição",
            }),
            "descricao": forms.Textarea(attrs={
                "class": "form-control",
                "placeholder": "Introduza uma descrição do livro...",
                "rows": 5,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["autores"].queryset = Autor.objects.order_by("nome")
        self.fields["categoria"].queryset = Categoria.objects.order_by("nome")
        self.fields["editora"].queryset = Editora.objects.order_by("nome")

        cursos = Curso.objects.order_by("nome")

        self.fields["cursos_basicos"].queryset = cursos
        self.fields["cursos_complementares"].queryset = cursos

        self.fields["categoria"].empty_label = "Seleccione uma categoria"
        self.fields["editora"].empty_label = "Seleccione uma editora"

        if self.instance and self.instance.pk:
            associacoes = LivroCurso.objects.filter(
                livro=self.instance
            )

            self.fields["cursos_basicos"].initial = associacoes.filter(
                tipo="basica"
            ).values_list("curso_id", flat=True)

            self.fields["cursos_complementares"].initial = associacoes.filter(
                tipo="complementar"
            ).values_list("curso_id", flat=True)

        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")

            if field.required:
                field.widget.attrs["required"] = "required"

    def clean(self):
        cleaned_data = super().clean()

        cursos_basicos = cleaned_data.get("cursos_basicos")
        cursos_complementares = cleaned_data.get("cursos_complementares")

        if cursos_basicos is not None and cursos_complementares is not None:
            ids_basicos = set(
                cursos_basicos.values_list("pk", flat=True)
            )
            ids_complementares = set(
                cursos_complementares.values_list("pk", flat=True)
            )

            repetidos = ids_basicos.intersection(ids_complementares)

            if repetidos:
                raise forms.ValidationError(
                    "Um curso não pode ter o mesmo livro classificado "
                    "simultaneamente como bibliografia básica e complementar."
                )

        return cleaned_data

    def clean_isbn(self):
        isbn = self.cleaned_data.get("isbn")

        if isbn:
            isbn = isbn.strip()

        return isbn or None

    def clean_titulo(self):
        titulo = self.cleaned_data.get("titulo", "").strip()

        if not titulo:
            raise forms.ValidationError(
                "O título do livro é obrigatório."
            )

        return titulo


class ExemplarForm(forms.ModelForm):

    ESTADOS = [
        ("disponivel", "Disponível"),
        ("emprestado", "Emprestado"),
        ("reservado", "Reservado"),
        ("danificado", "Danificado"),
        ("extraviado", "Extraviado"),
    ]

    estado = forms.ChoiceField(
        choices=ESTADOS,
        initial="disponivel",
        label="Estado do exemplar",
        widget=forms.Select(attrs={
            "class": "form-control",
        }),
    )

    class Meta:
        model = Exemplar
        fields = [
            "codigo",
            "localizacao",
            "estado",
            "observacoes",
        ]

        labels = {
            "codigo": "Código do exemplar",
            "localizacao": "Localização física",
            "observacoes": "Observações",
        }

        widgets = {
            "codigo": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Ex.: ISPM-LIV-0001",
            }),
            "localizacao": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Ex.: Estante A, Prateleira 2",
            }),
            "observacoes": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Observações adicionais (opcional)",
            }),
        }

    def clean_codigo(self):
        codigo = self.cleaned_data.get("codigo", "").strip()

        if not codigo:
            raise forms.ValidationError(
                "O código do exemplar é obrigatório."
            )

        return codigo

    def clean_estado(self):
        return self.cleaned_data["estado"]
