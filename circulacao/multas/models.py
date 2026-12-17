
import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.utils import timezone


class ArmazenamentoPrivadoPagamentos(FileSystemStorage):

    def __init__(self, *args, **kwargs):
        kwargs["location"] = Path(settings.BASE_DIR) / "private_pagamentos"
        kwargs["base_url"] = None
        super().__init__(*args, **kwargs)


armazenamento_pagamentos = ArmazenamentoPrivadoPagamentos()


def caminho_comprovativo(instance, filename):
    extensao = Path(filename).suffix.lower()
    return f"comprovativos/{uuid.uuid4().hex}{extensao}"


class Multa(models.Model):

    ESTADOS = [
        ("pendente", "Pendente"),
        ("paga", "Paga"),
        ("anulada", "Anulada"),
    ]

    id_multa = models.AutoField(primary_key=True)

    emprestimo = models.OneToOneField(
        "circulacao.Emprestimo",
        on_delete=models.DO_NOTHING,
        db_column="id_emprestimo",
        related_name="multa",
    )

    valor = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    estado = models.CharField(
        max_length=8,
        choices=ESTADOS,
        default="pendente",
    )

    data_criacao = models.DateTimeField(auto_now_add=True)

    data_pagamento = models.DateTimeField(
        blank=True,
        null=True,
    )

    class Meta:
        managed = False
        db_table = "multa"
        ordering = ["-data_criacao"]
        verbose_name = "Multa"
        verbose_name_plural = "Multas"

    def __str__(self):
        return f"Multa #{self.id_multa} - {self.get_estado_display()}"


class PagamentoMulta(models.Model):

    METODOS = [
        ("iban", "Transferência bancária - IBAN"),
    ]

    ESTADOS = [
        ("em_analise", "Em análise"),
        ("confirmado", "Confirmado"),
        ("rejeitado", "Rejeitado"),
    ]

    id_pagamento = models.AutoField(primary_key=True)

    multa = models.ForeignKey(
        "multas.Multa",
        on_delete=models.PROTECT,
        related_name="pagamentos",
        db_constraint=False,
    )

    metodo = models.CharField(
        max_length=15,
        choices=METODOS,
        default="iban",
    )

    valor = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    referencia_transferencia = models.CharField(
        max_length=100,
        blank=True,
    )

    comprovativo = models.FileField(
        upload_to=caminho_comprovativo,
        storage=armazenamento_pagamentos,
    )

    estado = models.CharField(
        max_length=15,
        choices=ESTADOS,
        default="em_analise",
    )

    observacoes = models.TextField(
        blank=True,
    )

    data_submissao = models.DateTimeField(
        default=timezone.now,
    )

    data_validacao = models.DateTimeField(
        null=True,
        blank=True,
    )

    funcionario_validacao = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="pagamentos_multas_validados",
        db_constraint=False,
    )

    class Meta:
        managed = True
        db_table = "pagamento_multa"
        ordering = ["-data_submissao"]
        verbose_name = "Pagamento de multa"
        verbose_name_plural = "Pagamentos de multas"
        indexes = [
            models.Index(
                fields=["estado", "data_submissao"],
                name="ix_pag_multa_estado_data",
            ),
            models.Index(
                fields=["multa", "estado"],
                name="ix_pag_multa_multa_estado",
            ),
        ]

    def __str__(self):
        return (
            f"Pagamento #{self.id_pagamento} "
            f"- Multa #{self.multa_id} "
            f"- {self.get_estado_display()}"
        )
