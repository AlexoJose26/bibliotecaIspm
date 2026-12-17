import uuid
from django.db import models


class LeituraPresencial(models.Model):

    id_leitura = models.AutoField(primary_key=True)

    leitor = models.ForeignKey(
        "usuarios.Utilizador",
        on_delete=models.DO_NOTHING,
        db_column="id_leitor",
        related_name="leituras_presenciais",
    )

    exemplar = models.ForeignKey(
        "catalogo.Exemplar",
        on_delete=models.DO_NOTHING,
        db_column="id_exemplar",
        related_name="leituras_presenciais",
    )

    funcionario = models.ForeignKey(
        "usuarios.Utilizador",
        on_delete=models.DO_NOTHING,
        db_column="id_funcionario",
        related_name="leituras_atendidas",
    )

    hora_inicio = models.DateTimeField()

    hora_fim = models.DateTimeField(
        blank=True,
        null=True,
    )

    assinatura_ok = models.BooleanField(default=False)

    observacoes = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )

    class Meta:
        managed = False
        db_table = "leitura_presencial"
        ordering = ["-hora_inicio"]
        verbose_name = "Leitura presencial"
        verbose_name_plural = "Leituras presenciais"

    def __str__(self):
        return f"Leitura presencial #{self.id_leitura}"

    @property
    def esta_activa(self):
        return self.hora_fim is None
