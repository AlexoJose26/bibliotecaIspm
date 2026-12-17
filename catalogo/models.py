from django.conf import settings

from django.db import models


class Autor(models.Model):
    id_autor = models.AutoField(primary_key=True)
    nome = models.CharField(max_length=150)
    biografia = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = "autor"
        ordering = ["nome"]
        verbose_name = "Autor"
        verbose_name_plural = "Autores"

    def __str__(self):
        return self.nome


class Categoria(models.Model):
    id_categoria = models.AutoField(primary_key=True)
    nome = models.CharField(max_length=100, unique=True)
    descricao = models.CharField(max_length=200, blank=True, null=True)

    class Meta:
        managed = False
        db_table = "categoria"
        ordering = ["nome"]
        verbose_name = "Categoria"
        verbose_name_plural = "Categorias"

    def __str__(self):
        return self.nome


class Editora(models.Model):
    id_editora = models.AutoField(primary_key=True)
    nome = models.CharField(max_length=150, unique=True)
    contacto = models.CharField(max_length=80, blank=True, null=True)
    endereco = models.CharField(max_length=200, blank=True, null=True)

    class Meta:
        managed = False
        db_table = "editora"
        ordering = ["nome"]
        verbose_name = "Editora"
        verbose_name_plural = "Editoras"

    def __str__(self):
        return self.nome


class Livro(models.Model):
    id_livro = models.AutoField(primary_key=True)

    editora = models.ForeignKey(
        Editora,
        on_delete=models.DO_NOTHING,
        db_column="id_editora",
        related_name="livros",
        blank=True,
        null=True
    )

    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.DO_NOTHING,
        db_column="id_categoria",
        related_name="livros",
        blank=True,
        null=True
    )

    titulo = models.CharField(max_length=200)
    isbn = models.CharField(max_length=20, unique=True, blank=True, null=True)
    ano_publicacao = models.SmallIntegerField(blank=True, null=True)
    edicao = models.CharField(max_length=40, blank=True, null=True)
    descricao = models.TextField(blank=True, null=True)
    data_registo = models.DateTimeField()

    autores = models.ManyToManyField(
        Autor,
        through="LivroAutor",
        related_name="livros"
    )

    cursos = models.ManyToManyField(
        "usuarios.Curso",
        through="LivroCurso",
        related_name="livros"
    )

    class Meta:
        managed = False
        db_table = "livro"
        ordering = ["titulo"]
        verbose_name = "Livro"
        verbose_name_plural = "Livros"

    def __str__(self):
        return self.titulo


class Exemplar(models.Model):
    id_exemplar = models.AutoField(primary_key=True)

    livro = models.ForeignKey(
        Livro,
        on_delete=models.DO_NOTHING,
        db_column="id_livro",
        related_name="exemplares"
    )

    codigo = models.CharField(max_length=40, unique=True)
    localizacao = models.CharField(max_length=80, blank=True, null=True)
    estado = models.CharField(max_length=10)
    observacoes = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False
        db_table = "exemplar"
        ordering = ["codigo"]
        verbose_name = "Exemplar"
        verbose_name_plural = "Exemplares"

    def __str__(self):
        return self.codigo


class LivroAutor(models.Model):
    id_livro_autor = models.AutoField(primary_key=True)

    livro = models.ForeignKey(
        Livro,
        on_delete=models.DO_NOTHING,
        db_column="id_livro",
        related_name="relacoes_autores"
    )

    autor = models.ForeignKey(
        Autor,
        on_delete=models.DO_NOTHING,
        db_column="id_autor",
        related_name="relacoes_livros"
    )

    class Meta:
        managed = False
        db_table = "livro_autor"
        unique_together = (("livro", "autor"),)
        verbose_name = "Autor do livro"
        verbose_name_plural = "Autores dos livros"

    def __str__(self):
        return f"{self.livro} - {self.autor}"


class LivroCurso(models.Model):
    id_livro_curso = models.AutoField(primary_key=True)

    livro = models.ForeignKey(
        Livro,
        on_delete=models.DO_NOTHING,
        db_column="id_livro",
        related_name="relacoes_cursos"
    )

    curso = models.ForeignKey(
        "usuarios.Curso",
        on_delete=models.DO_NOTHING,
        db_column="id_curso",
        related_name="relacoes_livros"
    )

    TIPOS = [
    ("basica", "Bibliografia básica"),
    ("complementar", "Bibliografia complementar"),
    ]

    tipo = models.CharField(
        max_length=12,
        choices=TIPOS,
        default="basica",
    )

    class Meta:
        managed = False
        db_table = "livro_curso"
        unique_together = (("livro", "curso"),)
        verbose_name = "Associação livro-curso"
        verbose_name_plural = "Associações livro-curso"

    def __str__(self):
        return f"{self.livro} - {self.curso}"


class LivroDigital(models.Model):
    id_livro_digital = models.AutoField(primary_key=True)

    livro = models.ForeignKey(
        Livro,
        on_delete=models.DO_NOTHING,
        db_column="id_livro",
        related_name="versoes_digitais"
    )

    FORMATOS = [
    ("pdf", "PDF"),
    ("epub", "EPUB"),
    ("outro", "Outro"),
    ]

    formato = models.CharField(
        max_length=5,
        choices=FORMATOS,
        default="pdf",
    )
    caminho = models.CharField(max_length=255)
    activo = models.BooleanField(default=True)

    class Meta:
        managed = False
        db_table = "livro_digital"
        verbose_name = "Livro digital"
        verbose_name_plural = "Livros digitais"

    def __str__(self):
        return f"{self.livro} ({self.formato})"


class ConsultaCatalogo(models.Model):
    """Regista pesquisas e consultas ?s obras do cat?logo."""

    id_consulta = models.AutoField(primary_key=True)

    utilizador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="consultas_catalogo",
    )

    livro = models.ForeignKey(
        "catalogo.Livro",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="consultas_catalogo",
    )

    termo_pesquisa = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    data_consulta = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "consulta_catalogo"
        ordering = ["-data_consulta"]
        verbose_name = "Consulta ao cat?logo"
        verbose_name_plural = "Consultas ao cat?logo"

    def __str__(self):
        if self.livro_id:
            return f"Consulta: {self.livro.titulo}"
        return f"Pesquisa: {self.termo_pesquisa}"
