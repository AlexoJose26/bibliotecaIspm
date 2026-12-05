from django import forms

from .models import Notificacao


class NotificacaoFiltroForm(forms.Form):

    ESTADO_CHOICES = [
        ("", "Todos os estados"),
        ("nao_lidas", "Não lidas"),
        ("lidas", "Lidas"),
    ]

    tipo = forms.ChoiceField(
        label="Categoria",
        choices=[
            ("", "Todas as categorias"),
            *Notificacao.Tipo.choices,
        ],
        required=False,
        widget=forms.Select(attrs={
            "class": "form-select",
        })
    )

    estado = forms.ChoiceField(
        label="Estado",
        choices=ESTADO_CHOICES,
        required=False,
        widget=forms.Select(attrs={
            "class": "form-select",
        })
    )

    pesquisa = forms.CharField(
        label="Pesquisar",
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Pesquisar nas notificações...",
            "autocomplete": "off",
        })
    )
