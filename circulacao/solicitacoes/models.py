import uuid
from django.db import models


def gerar_referencia_solicitacao():
    """
    Gera uma referência única e difícil de adivinhar.
    Exemplo: ISPM-A81F39C72D4E6B105F2A
    """
    return f"ISPM-{uuid.uuid4().hex[:20].upper()}"


class SolicitacaoEmprestimo(models.Model):

    ESTADOS = [
        ("pendente", "Pendente"),
        ("aprovada", "Aprovada"),
        ("rejeitada", "Rejeitada"),
        ("cancelada", "Cancelada"),
        ("concluida", "Concluída"),
    ]

    id_solicitacao = models.AutoField(primary_key=True)

    # Referência da ficha digital.
    # null=True permite preencher os registos antigos
    # numa etapa segura da migração.
    referencia = models.CharField(
        max_length=25,
        unique=True,
        blank=True,
        null=True,
        editable=False,
        default=gerar_referencia_solicitacao,
    )

    leitor = models.ForeignKey(
        "usuarios.Utilizador",
        on_delete=models.DO_NOTHING,
        db_column="id_leitor",
        related_name="solicitacoes_emprestimo",
    )

    exemplar = models.ForeignKey(
        "catalogo.Exemplar",
        on_delete=models.DO_NOTHING,
        db_column="id_exemplar",
        related_name="solicitacoes_emprestimo",
    )

    funcionario = models.ForeignKey(
        "usuarios.Utilizador",
        on_delete=models.DO_NOTHING,
        db_column="id_funcionario",
        related_name="solicitacoes_emprestimo_atendidas",
        blank=True,
        null=True,
    )

    data_solicitacao = models.DateTimeField(
        auto_now_add=True,
    )

    data_decisao = models.DateTimeField(
        blank=True,
        null=True,
    )

    data_conclusao = models.DateTimeField(
        blank=True,
        null=True,
    )

    estado = models.CharField(
        max_length=10,
        choices=ESTADOS,
        default="pendente",
    )

    observacoes = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )

    parecer_funcionario = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )

    class Meta:
        managed = True
        db_table = "solicitacao_emprestimo"
        ordering = ["-data_solicitacao"]
        verbose_name = "Solicitação de empréstimo"
        verbose_name_plural = "Solicitações de empréstimo"

    def save(self, *args, **kwargs):
        if not self.referencia:
            self.referencia = gerar_referencia_solicitacao()

            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {"referencia"}

        super().save(*args, **kwargs)

    @property
    def esta_pendente(self):
        return self.estado == "pendente"

    @property
    def esta_aprovada(self):
        return self.estado == "aprovada"

    @property
    def foi_concluida(self):
        return self.estado == "concluida"
