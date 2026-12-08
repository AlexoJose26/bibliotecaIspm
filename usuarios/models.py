
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.core.files.storage import default_storage


# =========================================================
# MODELO: PERFIL
# =========================================================

class Perfil(models.Model):

    id_perfil = models.AutoField(primary_key=True)

    nome = models.CharField(
        max_length=30,
        unique=True
    )

    descricao = models.CharField(
        max_length=150,
        blank=True,
        null=True
    )

    class Meta:
        managed = False
        db_table = "perfil"
        ordering = ["id_perfil"]
        verbose_name = "Perfil"
        verbose_name_plural = "Perfis"

    def __str__(self):
        return self.nome


# =========================================================
# MODELO: CURSO
# =========================================================

class Curso(models.Model):

    id_curso = models.AutoField(primary_key=True)

    nome = models.CharField(
        max_length=120,
        unique=True
    )

    sigla = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    class Meta:
        managed = False
        db_table = "curso"
        ordering = ["nome"]
        verbose_name = "Curso"
        verbose_name_plural = "Cursos"

    def __str__(self):
        return self.nome


# =========================================================
# GESTOR DE UTILIZADORES
# =========================================================

class UtilizadorManager(BaseUserManager):

    def create_user(
        self,
        nome_utilizador,
        password=None,
        **extra_fields
    ):

        if not nome_utilizador:
            raise ValueError(
                "O nome de utilizador é obrigatório."
            )

        if not password:
            raise ValueError(
                "A palavra-passe é obrigatória."
            )

        utilizador = self.model(
            nome_utilizador=nome_utilizador,
            **extra_fields
        )

        utilizador.set_password(password)
        utilizador.save(using=self._db)

        return utilizador

    def create_superuser(
        self,
        nome_utilizador,
        password=None,
        **extra_fields
    ):

        perfil_admin = Perfil.objects.get(pk=1)

        extra_fields.setdefault("perfil", perfil_admin)
        extra_fields.setdefault("activo", True)

        return self.create_user(
            nome_utilizador,
            password,
            **extra_fields
        )


# =========================================================
# MODELO: UTILIZADOR
# =========================================================

class Utilizador(AbstractBaseUser):

    id_utilizador = models.AutoField(primary_key=True)

    perfil = models.ForeignKey(
        Perfil,
        on_delete=models.DO_NOTHING,
        db_column="id_perfil",
        related_name="utilizadores"
    )

    curso = models.ForeignKey(
        Curso,
        on_delete=models.DO_NOTHING,
        db_column="id_curso",
        related_name="utilizadores",
        blank=True,
        null=True
    )

    nome_completo = models.CharField(max_length=150)

    nome_utilizador = models.CharField(
        max_length=50,
        unique=True
    )

    password = models.CharField(
        max_length=255,
        db_column="senha"
    )

    last_login = None

    email = models.CharField(
        max_length=120,
        unique=True,
        blank=True,
        null=True
    )

    telefone = models.CharField(
        max_length=30,
        blank=True,
        null=True
    )

    numero_estudante = models.CharField(
        max_length=30,
        unique=True,
        blank=True,
        null=True
    )

    numero_funcionario = models.CharField(
        max_length=30,
        unique=True,
        blank=True,
        null=True
    )

    # Guarda o caminho ou identificador da fotografia.
    # O ficheiro propriamente dito fica no armazenamento.
    foto = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    activo = models.BooleanField(default=True)

    data_registo = models.DateTimeField()

    objects = UtilizadorManager()

    USERNAME_FIELD = "nome_utilizador"
    REQUIRED_FIELDS = ["nome_completo"]

    class Meta:
        managed = False
        db_table = "utilizador"
        ordering = ["nome_completo"]
        verbose_name = "Utilizador"
        verbose_name_plural = "Utilizadores"

    def __str__(self):
        return self.nome_completo

    # -----------------------------------------------------
    # PROPRIEDADES DE AUTENTICAÇÃO
    # -----------------------------------------------------

    @property
    def is_active(self):
        return self.activo

    @property
    def is_staff(self):
        return self.perfil_id in (1, 2)

    @property
    def is_superuser(self):
        return self.perfil_id == 1

    def get_full_name(self):
        return self.nome_completo

    def get_short_name(self):
        return self.nome_utilizador

    def has_perm(self, perm, obj=None):
        return self.is_active and self.is_staff

    def has_module_perms(self, app_label):
        return self.is_active and self.is_staff

    # -----------------------------------------------------
    # URL DA FOTOGRAFIA DO PERFIL
    # COMPATÍVEL COM CLOUDINARY E ARMAZENAMENTO LOCAL
    # -----------------------------------------------------

    @property
    def foto_url(self):

        if not self.foto:
            return ""

        # Fotografias que já possuem um endereço externo.
        if self.foto.startswith(("http://", "https://")):
            return self.foto

        # Caminhos absolutos existentes, preservados.
        if self.foto.startswith("/"):
            return self.foto

        # Obtém o endereço através do armazenamento activo.
        # Cloudinary em produção ou armazenamento local
        # quando o Cloudinary não estiver configurado.
        try:
            return default_storage.url(self.foto)

        except Exception:
            return ""
