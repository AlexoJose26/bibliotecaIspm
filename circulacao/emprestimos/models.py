import uuid
from django.db import models


class Emprestimo(models.Model):

    id_emprestimo = models.AutoField(primary_key=True)

    leitor = models.ForeignKey(
        "usuarios.Utilizador",
        on_delete=models.DO_NOTHING,
        db_column="id_leitor",
        related_name="emprestimos",
    )

    exemplar = models.ForeignKey(
        "catalogo.Exemplar",
        on_delete=models.DO_NOTHING,
        db_column="id_exemplar",
        related_name="emprestimos",
    )

    funcionario = models.ForeignKey(
        "usuarios.Utilizador",
        on_delete=models.DO_NOTHING,
        db_column="id_funcionario",
        related_name="emprestimos_atendidos",
    )

    data_emprestimo = models.DateTimeField()

    data_prevista = models.DateField()

    data_devolucao = models.DateTimeField(
        blank=True,
        null=True,
    )

    estado = models.CharField(max_length=9)

    observacoes = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )

    class Meta:
        managed = False
        db_table = "emprestimo"
        ordering = ["-data_emprestimo"]
        verbose_name = "Empréstimo"
        verbose_name_plural = "Empréstimos"

    def __str__(self):
        return f"Empréstimo #{self.id_emprestimo}"

    @property
    def esta_aberto(self):
        return self.data_devolucao is None
