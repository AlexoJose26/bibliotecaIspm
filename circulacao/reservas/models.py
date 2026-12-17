from django.db import models
from django.utils import timezone
from django.db.models import Case, When, Value, CharField
from django.db.models.functions import Cast, Concat, Now


class Reserva(models.Model):
    ESTADOS = [
        ("pendente", "Pendente"),
        ("atendida", "Atendida"),
        ("cancelada", "Cancelada"),
        ("expirada", "Expirada"),
    ]

    id_reserva = models.AutoField(primary_key=True)

    leitor = models.ForeignKey(
        "usuarios.Utilizador",
        on_delete=models.DO_NOTHING,
        db_column="id_leitor",
        related_name="reservas",
    )

    livro = models.ForeignKey(
        "catalogo.Livro",
        on_delete=models.DO_NOTHING,
        db_column="id_livro",
        related_name="reservas",
    )

    data_reserva = models.DateTimeField(
        default=timezone.now
    )

    estado = models.CharField(
        max_length=9,
        choices=ESTADOS,
        default="pendente",
    )

    observacoes = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )

    chave_pendente = models.GeneratedField(
        expression=Case(
            When(
                estado="pendente",
                then=Concat(
                    Cast("leitor", output_field=CharField()),
                    Value("-"),
                    Cast("livro", output_field=CharField()),
                ),
            ),
            default=Value(None),
            output_field=CharField(max_length=30),
        ),
        output_field=CharField(max_length=30),
        db_persist=False,
    )

    class Meta:
        managed = False
        db_table = "reserva"
        ordering = ["-data_reserva"]
        verbose_name = "Reserva"
        verbose_name_plural = "Reservas"

    def __str__(self):
        return f"Reserva #{self.id_reserva}"

    @property
    def estado_display(self):
        return dict(self.ESTADOS).get(self.estado, self.estado)
