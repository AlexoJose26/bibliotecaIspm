
import os
import uuid

from django import forms
from django.core.files.storage import default_storage
from django.contrib.auth.forms import AuthenticationForm
from django.utils import timezone

from .models import Utilizador, Perfil


# ==========================================================
# VALIDAÇÃO DOS DADOS CONFORME O PERFIL
# ==========================================================

def validar_dados_por_perfil(form, cleaned_data):

    perfil = cleaned_data.get("perfil")

    if not perfil:
        return cleaned_data

    perfil_id = perfil.pk

    numero_estudante = cleaned_data.get("numero_estudante")
    numero_funcionario = cleaned_data.get("numero_funcionario")
    curso = cleaned_data.get("curso")

    # ESTUDANTE
    if perfil_id == 4:

        if not numero_estudante:
            form.add_error(
                "numero_estudante",
                "O número de estudante é obrigatório para estudantes."
            )

        if not curso:
            form.add_error(
                "curso",
                "O curso é obrigatório para estudantes."
            )

        cleaned_data["numero_funcionario"] = None

    # DOCENTE, BIBLIOTECÁRIO E ADMINISTRADOR
    elif perfil_id in (1, 2, 3):

        if not numero_funcionario:
            form.add_error(
                "numero_funcionario",
                "O número de funcionário é obrigatório para este perfil."
            )

        cleaned_data["numero_estudante"] = None

        if perfil_id in (1, 2):
            cleaned_data["curso"] = None

    return cleaned_data


# ==========================================================
# FORMULÁRIO DE LOGIN
# ==========================================================

class LoginForm(AuthenticationForm):

    username = forms.CharField(
        label="Nome de utilizador",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Introduza o seu nome de utilizador",
            "autocomplete": "username",
        })
    )

    password = forms.CharField(
        label="Palavra-passe",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Introduza a sua palavra-passe",
            "autocomplete": "current-password",
        })
    )


# ==========================================================
# FORMULÁRIO DE REGISTO PÚBLICO
# ==========================================================

class RegistoForm(forms.ModelForm):

    foto_upload = forms.FileField(
        label="Fotografia de perfil",
        required=True,
        widget=forms.ClearableFileInput(attrs={
            "class": "form-control",
            "accept": "image/jpeg,image/png,image/webp",
        }),
    )


    password1 = forms.CharField(
        label="Palavra-passe",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "autocomplete": "new-password",
        })
    )

    password2 = forms.CharField(
        label="Confirmar palavra-passe",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "autocomplete": "new-password",
        })
    )

    class Meta:

        model = Utilizador

        fields = [
            "nome_completo",
            "nome_utilizador",
            "email",
            "telefone",
            "perfil",
            "numero_estudante",
            "numero_funcionario",
            "curso",
        ]

        labels = {
            "nome_completo": "Nome completo",
            "nome_utilizador": "Nome de utilizador",
            "email": "Correio electrónico",
            "telefone": "Número de telefone",
            "perfil": "Tipo de utilizador",
            "numero_estudante": "Número de estudante",
            "numero_funcionario": "Número de funcionário",
            "curso": "Curso",
        }

        widgets = {
            "nome_completo": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nome completo",
            }),

            "nome_utilizador": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nome de utilizador",
            }),

            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "exemplo@email.com",
            }),

            "telefone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Número de telefone",
            }),

            "perfil": forms.Select(attrs={
                "class": "form-control",
            }),

            "numero_estudante": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Número de estudante",
            }),

            "numero_funcionario": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Número de funcionário",
            }),

            "curso": forms.Select(attrs={
                "class": "form-control",
            }),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.order_fields([
            "nome_completo",
            "nome_utilizador",
            "email",
            "telefone",
            "perfil",
            "numero_estudante",
            "numero_funcionario",
            "curso",
            "foto_upload",
            "password1",
            "password2",
        ])

        # Apenas estudantes e docentes podem efectuar
        # o registo público.
        self.fields["perfil"].queryset = Perfil.objects.filter(
            pk__in=[3, 4]
        )

        self.fields["perfil"].required = True
        self.fields["perfil"].initial = 4

        campos_opcionais = [
            "email",
            "telefone",
            "numero_estudante",
            "numero_funcionario",
            "curso",
        ]

        for campo in campos_opcionais:
            self.fields[campo].required = False

    def clean_foto_upload(self):
        ficheiro = self.cleaned_data.get("foto_upload")

        if not ficheiro:
            raise forms.ValidationError(
                "A fotografia ? obrigat?ria para criar a conta."
            )

        if ficheiro.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "A fotografia n?o pode ultrapassar 5 MB."
            )

        cabecalho = ficheiro.read(12)
        ficheiro.seek(0)

        jpeg = cabecalho.startswith(b"\xff\xd8\xff")
        png = cabecalho.startswith(b"\x89PNG\r\n\x1a\n")
        webp = (
            cabecalho.startswith(b"RIFF")
            and cabecalho[8:12] == b"WEBP"
        )

        extensao = os.path.splitext(ficheiro.name)[1].lower()

        extensao_valida = (
            (jpeg and extensao in (".jpg", ".jpeg"))
            or (png and extensao == ".png")
            or (webp and extensao == ".webp")
        )

        if not extensao_valida:
            raise forms.ValidationError(
                "Seleccione uma imagem JPG, PNG ou WEBP v?lida."
            )

        return ficheiro

    def clean_email(self):
        valor = self.cleaned_data.get("email")
        return valor.strip().lower() if valor else None

    def clean_numero_estudante(self):
        valor = self.cleaned_data.get("numero_estudante")
        return valor.strip() if valor else None

    def clean_numero_funcionario(self):
        valor = self.cleaned_data.get("numero_funcionario")
        return valor.strip() if valor else None

    def clean_telefone(self):
        valor = self.cleaned_data.get("telefone")
        return valor.strip() if valor else None

    def clean(self):

        cleaned_data = super().clean()

        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 and password2 and password1 != password2:
            self.add_error(
                "password2",
                "As palavras-passe não coincidem."
            )

        return validar_dados_por_perfil(self, cleaned_data)

    def save(self, commit=True):

        utilizador = super().save(commit=False)

        utilizador.activo = True
        utilizador.data_registo = timezone.now()

        utilizador.set_password(
            self.cleaned_data["password1"]
        )

        fotografia = self.cleaned_data["foto_upload"]
        extensao = os.path.splitext(fotografia.name)[1].lower()

        nome_ficheiro = (
            f"fotos/perfil/{uuid.uuid4().hex}{extensao}"
        )

        utilizador.foto = default_storage.save(
            nome_ficheiro,
            fotografia
        )

        if commit:
            utilizador.save()
            self.save_m2m()

        return utilizador


# ==========================================================
# FORMULÁRIO ADMINISTRATIVO DE UTILIZADORES
# ==========================================================

class UtilizadorForm(forms.ModelForm):

    password1 = forms.CharField(
        label="Palavra-passe",
        required=False,
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Introduza uma palavra-passe",
            "autocomplete": "new-password",
        })
    )

    password2 = forms.CharField(
        label="Confirmar palavra-passe",
        required=False,
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Confirme a palavra-passe",
            "autocomplete": "new-password",
        })
    )

    foto_upload = forms.FileField(
        label="Fotografia de perfil",
        required=False,
        widget=forms.FileInput(attrs={
            "class": "form-control",
            "accept": "image/jpeg,image/png,image/webp",
            "id": "id_foto_upload",
        })
    )

    class Meta:

        model = Utilizador

        fields = [
            "nome_completo",
            "nome_utilizador",
            "email",
            "telefone",
            "numero_estudante",
            "numero_funcionario",
            "perfil",
            "curso",
            "activo",
        ]

        labels = {
            "nome_completo": "Nome completo",
            "nome_utilizador": "Nome de utilizador",
            "email": "Correio electrónico",
            "telefone": "Telefone",
            "numero_estudante": "Número de estudante",
            "numero_funcionario": "Número de funcionário",
            "perfil": "Perfil de acesso",
            "curso": "Curso",
            "activo": "Conta activa",
        }

        widgets = {
            "nome_completo": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nome completo",
            }),

            "nome_utilizador": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nome de utilizador",
            }),

            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "exemplo@email.com",
            }),

            "telefone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Número de telefone",
            }),

            "numero_estudante": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Número de estudante",
            }),

            "numero_funcionario": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Número de funcionário",
            }),

            "perfil": forms.Select(attrs={
                "class": "form-control",
            }),

            "curso": forms.Select(attrs={
                "class": "form-control",
            }),

            "activo": forms.CheckboxInput(attrs={
                "class": "form-check-input",
            }),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        campos_opcionais = [
            "curso",
            "email",
            "telefone",
            "numero_estudante",
            "numero_funcionario",
        ]

        for campo in campos_opcionais:
            self.fields[campo].required = False

        if not self.instance.pk:
            self.fields["password1"].required = True
            self.fields["password2"].required = True

    def clean_foto_upload(self):

        ficheiro = self.cleaned_data.get("foto_upload")

        if not ficheiro:
            return None

        if ficheiro.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "A fotografia não pode ultrapassar 5 MB."
            )

        cabecalho = ficheiro.read(12)
        ficheiro.seek(0)

        jpeg = cabecalho.startswith(b"\xff\xd8\xff")

        png = cabecalho.startswith(
            b"\x89PNG\r\n\x1a\n"
        )

        webp = (
            cabecalho.startswith(b"RIFF")
            and cabecalho[8:12] == b"WEBP"
        )

        extensao = os.path.splitext(
            ficheiro.name
        )[1].lower()

        extensao_valida = (
            (jpeg and extensao in (".jpg", ".jpeg"))
            or (png and extensao == ".png")
            or (webp and extensao == ".webp")
        )

        if not extensao_valida:
            raise forms.ValidationError(
                "Seleccione uma imagem JPG, PNG ou WEBP válida."
            )

        return ficheiro

    def clean_email(self):

        valor = self.cleaned_data.get("email")

        return valor.strip().lower() if valor else None

    def clean_numero_estudante(self):

        valor = self.cleaned_data.get("numero_estudante")

        return valor.strip() if valor else None

    def clean_numero_funcionario(self):

        valor = self.cleaned_data.get("numero_funcionario")

        return valor.strip() if valor else None

    def clean_telefone(self):

        valor = self.cleaned_data.get("telefone")

        return valor.strip() if valor else None

    def clean(self):

        cleaned_data = super().clean()

        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 or password2:

            if password1 != password2:
                self.add_error(
                    "password2",
                    "As palavras-passe não coincidem."
                )

        elif not self.instance.pk:

            self.add_error(
                "password1",
                "A palavra-passe é obrigatória para criar uma conta."
            )

        return validar_dados_por_perfil(self, cleaned_data)

    def save(self, commit=True):

        utilizador = super().save(commit=False)

        password = self.cleaned_data.get("password1")

        if password:
            utilizador.set_password(password)

        if not utilizador.pk:
            utilizador.data_registo = timezone.now()

        fotografia = self.cleaned_data.get("foto_upload")

        if fotografia:

            extensao = os.path.splitext(
                fotografia.name
            )[1].lower()

            nome_ficheiro = (
                f"fotos/perfil/{uuid.uuid4().hex}{extensao}"
            )

            utilizador.foto = default_storage.save(
                nome_ficheiro,
                fotografia
            )

        if commit:
            utilizador.save()
            self.save_m2m()

        return utilizador

# ==========================================================
# FORMULÁRIO DE EDIÇÃO DO PERFIL PESSOAL
# ==========================================================

class PerfilPessoalForm(forms.ModelForm):

    email = forms.EmailField(
        label="Correio electrónico",
        required=False,
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "exemplo@email.com",
        }),
    )

    foto_upload = forms.FileField(
        label="Fotografia de perfil",
        required=False,
        widget=forms.FileInput(attrs={
            "class": "form-control",
            "accept": "image/jpeg,image/png,image/webp",
        }),
    )

    class Meta:

        model = Utilizador

        fields = [
            "nome_completo",
            "nome_utilizador",
            "email",
            "telefone",
            "numero_estudante",
            "numero_funcionario",
            "curso",
        ]

        labels = {
            "nome_completo": "Nome completo",
            "nome_utilizador": "Nome de utilizador",
            "telefone": "Telefone",
            "numero_estudante": "Número de estudante",
            "numero_funcionario": "Número de funcionário",
            "curso": "Curso",
        }

        widgets = {
            "nome_completo": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Introduza o seu nome completo",
            }),

            "nome_utilizador": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Introduza o seu nome de utilizador",
            }),

            "telefone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Número de telefone",
            }),

            "numero_estudante": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Número de estudante",
            }),

            "numero_funcionario": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Número de funcionário",
            }),

            "curso": forms.Select(attrs={
                "class": "form-select",
            }),
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        campos_opcionais = [
            "email",
            "telefone",
            "numero_estudante",
            "numero_funcionario",
            "curso",
        ]

        for campo in campos_opcionais:
            self.fields[campo].required = False

        if self.instance and self.instance.pk:

            perfil_id = self.instance.perfil_id

            # Estudantes não alteram o número de funcionário.
            if perfil_id == 4:
                self.fields["numero_funcionario"].disabled = True

            # Administradores, bibliotecários e docentes
            # não alteram o número de estudante.
            elif perfil_id in (1, 2, 3):
                self.fields["numero_estudante"].disabled = True

            # Administradores e bibliotecários não alteram o curso.
            if perfil_id in (1, 2):
                self.fields["curso"].disabled = True

    def clean_nome_completo(self):

        valor = self.cleaned_data.get("nome_completo")
        nome = valor.strip() if valor else ""

        if not nome:
            raise forms.ValidationError(
                "O nome completo é obrigatório."
            )

        return nome

    def clean_nome_utilizador(self):

        valor = self.cleaned_data.get("nome_utilizador")
        nome = valor.strip() if valor else ""

        if not nome:
            raise forms.ValidationError(
                "O nome de utilizador é obrigatório."
            )

        return nome

    def clean_email(self):

        valor = self.cleaned_data.get("email")

        if not valor:
            return None

        return valor.strip().lower()

    def clean_telefone(self):

        valor = self.cleaned_data.get("telefone")

        return valor.strip() if valor else None

    def clean_numero_estudante(self):

        valor = self.cleaned_data.get("numero_estudante")

        return valor.strip() if valor else None

    def clean_numero_funcionario(self):

        valor = self.cleaned_data.get("numero_funcionario")

        return valor.strip() if valor else None

    def clean_foto_upload(self):

        ficheiro = self.cleaned_data.get("foto_upload")

        if not ficheiro:
            return None

        # Limite máximo de 5 MB.
        if ficheiro.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "A fotografia não pode ultrapassar 5 MB."
            )

        # Verificar o conteúdo real do ficheiro.
        cabecalho = ficheiro.read(12)
        ficheiro.seek(0)

        jpeg = cabecalho.startswith(b"\xff\xd8\xff")

        png = cabecalho.startswith(
            b"\x89PNG\r\n\x1a\n"
        )

        webp = (
            cabecalho.startswith(b"RIFF")
            and cabecalho[8:12] == b"WEBP"
        )

        extensao = os.path.splitext(
            ficheiro.name
        )[1].lower()

        extensoes_validas = (
            (jpeg and extensao in (".jpg", ".jpeg"))
            or (png and extensao == ".png")
            or (webp and extensao == ".webp")
        )

        if not extensoes_validas:
            raise forms.ValidationError(
                "Seleccione uma imagem JPG, PNG ou WEBP válida."
            )

        return ficheiro
