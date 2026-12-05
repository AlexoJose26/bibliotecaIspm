
from django.db import models
from django.utils import timezone


# =========================================================
# MODELO EXISTENTE — NÃO ALTERAR A TABELA ANTIGA
# =========================================================

class Notificacao(models.Model):

    class Tipo(models.TextChoices):
        PRAZO = "prazo", "Prazo"
        ATRASO = "atraso", "Atraso"
        RESERVA = "reserva", "Reserva"
        MULTA = "multa", "Multa"
        GERAL = "geral", "Geral"

    id_notificacao = models.AutoField(
        primary_key=True,
        db_column="id_notificacao"
    )

    utilizador = models.ForeignKey(
        "usuarios.Utilizador",
        on_delete=models.CASCADE,
        db_column="id_utilizador",
        related_name="notificacoes"
    )

    tipo = models.CharField(
        max_length=7,
        choices=Tipo.choices,
        default=Tipo.GERAL
    )

    mensagem = models.CharField(max_length=255)

    data_envio = models.DateTimeField(default=timezone.now)

    lida = models.BooleanField(default=False)

    class Meta:
        managed = False
        db_table = "notificacao"
        ordering = ["-data_envio"]
        verbose_name = "Notificação"
        verbose_name_plural = "Notificações"

    def __str__(self):
        return f"Notificação #{self.id_notificacao}"

    @property
    def tipo_label(self):
        return self.get_tipo_display()


# =========================================================
# MODELO COMPLEMENTAR — DETALHES DA NOTIFICAÇÃO
# =========================================================

class NotificacaoComplemento(models.Model):

    notificacao = models.OneToOneField(
        Notificacao,
        on_delete=models.CASCADE,
        primary_key=True,
        db_column="id_notificacao",
        related_name="complemento",
        db_constraint=False
    )

    titulo = models.CharField(
        max_length=150
    )

    descricao = models.TextField()

    evento = models.CharField(
        max_length=40,
        help_text="Evento que originou a notificação."
    )

    referencia_tipo = models.CharField(
        max_length=40,
        blank=True,
        default=""
    )

    referencia_id = models.PositiveBigIntegerField(
        null=True,
        blank=True
    )

    url_destino = models.CharField(
        max_length=255,
        blank=True,
        default=""
    )

    chave_evento = models.CharField(
        max_length=180,
        unique=True,
        null=True,
        blank=True
    )

    dados_evento = models.JSONField(
        default=dict,
        blank=True
    )

    criada_em = models.DateTimeField(
        auto_now_add=True
    )

    actualizada_em = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        managed = True
        db_table = "notificacao_complemento"
        ordering = ["-criada_em"]
        verbose_name = "Complemento de notificação"
        verbose_name_plural = "Complementos de notificações"
        indexes = [
            models.Index(
                fields=["evento", "criada_em"],
                name="idx_notif_comp_evento"
            ),
            models.Index(
                fields=["referencia_tipo", "referencia_id"],
                name="idx_notif_comp_ref"
            ),
        ]

    def __str__(self):
        return self.titulo


# =========================================================
# MODELO COMPLEMENTAR — CONTROLO DE ENTREGAS
# =========================================================

class NotificacaoEntrega(models.Model):

    class Canal(models.TextChoices):
        PORTAL = "portal", "Portal"
        EMAIL = "email", "E-mail"
        SMS = "sms", "SMS"

    class Estado(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        DISPONIVEL = "disponivel", "Disponível no portal"
        ENVIADO = "enviado", "Enviado"
        FALHADO = "falhado", "Falhado"

    id_entrega = models.BigAutoField(
        primary_key=True
    )

    complemento = models.ForeignKey(
        NotificacaoComplemento,
        on_delete=models.CASCADE,
        db_column="id_notificacao",
        related_name="entregas"
    )

    canal = models.CharField(
        max_length=10,
        choices=Canal.choices
    )

    estado = models.CharField(
        max_length=12,
        choices=Estado.choices,
        default=Estado.PENDENTE
    )

    destinatario = models.CharField(
        max_length=160,
        blank=True,
        default=""
    )

    tentativas = models.PositiveSmallIntegerField(
        default=0
    )

    ultima_tentativa = models.DateTimeField(
        null=True,
        blank=True
    )

    data_entrega = models.DateTimeField(
        null=True,
        blank=True
    )

    identificador_provedor = models.CharField(
        max_length=150,
        blank=True,
        default=""
    )

    erro = models.TextField(
        blank=True,
        default=""
    )

    criada_em = models.DateTimeField(
        auto_now_add=True
    )

    actualizada_em = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        managed = True
        db_table = "notificacao_entrega"
        ordering = ["-criada_em"]
        verbose_name = "Entrega de notificação"
        verbose_name_plural = "Entregas de notificações"

        constraints = [
            models.UniqueConstraint(
                fields=["complemento", "canal"],
                name="uq_notif_entrega_canal"
            )
        ]

        indexes = [
            models.Index(
                fields=["estado", "canal"],
                name="idx_notif_entrega_estado"
            ),
            models.Index(
                fields=["criada_em"],
                name="idx_notif_entrega_data"
            ),
        ]

    def __str__(self):
        return (
            f"{self.get_canal_display()} - "
            f"{self.get_estado_display()} - "
            f"Notificação #{self.complemento_id}"
        )
