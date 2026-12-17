
from django.conf import settings
from django.db import models
from django.utils import timezone


class PedidoAquisicao(models.Model):

    class Estado(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        APROVADO = "aprovado", "Aprovado"
        RECUSADO = "recusado", "Recusado"
        ADQUIRIDO = "adquirido", "Adquirido"

    id_pedido = models.AutoField(
        primary_key=True,
        db_column="id_pedido"
    )

    utilizador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        db_column="id_utilizador",
        related_name="pedidos_aquisicao",
        verbose_name="Utilizador"
    )

    curso = models.ForeignKey(
        "usuarios.Curso",
        on_delete=models.SET_NULL,
        db_column="id_curso",
        related_name="pedidos_aquisicao",
        null=True,
        blank=True,
        verbose_name="Curso"
    )

    titulo = models.CharField(
        max_length=200,
        verbose_name="Título do livro"
    )

    autor = models.CharField(
        max_length=150,
        null=True,
        blank=True,
        verbose_name="Autor"
    )

    justificacao = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        verbose_name="Justificação"
    )

    data_pedido = models.DateTimeField(
        default=timezone.now,
        editable=False,
        verbose_name="Data do pedido"
    )

    estado = models.CharField(
        max_length=10,
        choices=Estado.choices,
        default=Estado.PENDENTE,
        verbose_name="Estado"
    )

    class Meta:
        managed = False
        db_table = "pedido_aquisicao"
        ordering = ["-data_pedido"]
        verbose_name = "Pedido de aquisição"
        verbose_name_plural = "Pedidos de aquisição"

    def __str__(self):
        return self.titulo
