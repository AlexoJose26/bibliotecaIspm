import uuid

import circulacao.models
from django.db import migrations, models


def preencher_referencias(apps, schema_editor):
    SolicitacaoEmprestimo = apps.get_model(
        "circulacao",
        "SolicitacaoEmprestimo",
    )

    for pedido in SolicitacaoEmprestimo.objects.filter(
        referencia__isnull=True
    ).iterator():

        referencia = f"ISPM-{uuid.uuid4().hex[:20].upper()}"

        while SolicitacaoEmprestimo.objects.filter(
            referencia=referencia
        ).exists():
            referencia = f"ISPM-{uuid.uuid4().hex[:20].upper()}"

        pedido.referencia = referencia
        pedido.save(update_fields=["referencia"])


class Migration(migrations.Migration):

    dependencies = [
        ("circulacao", "0002_solicitacaoemprestimo"),
    ]

    operations = [

        # 1. Criar o campo inicialmente sem unicidade e sem valor predefinido.
        migrations.AddField(
            model_name="solicitacaoemprestimo",
            name="referencia",
            field=models.CharField(
                max_length=25,
                blank=True,
                null=True,
                editable=False,
            ),
        ),

        # 2. Atribuir uma referência diferente a cada registo antigo.
        migrations.RunPython(
            preencher_referencias,
            migrations.RunPython.noop,
        ),

        # 3. Activar a unicidade e o gerador automático.
        migrations.AlterField(
            model_name="solicitacaoemprestimo",
            name="referencia",
            field=models.CharField(
                max_length=25,
                unique=True,
                blank=True,
                null=True,
                editable=False,
                default=circulacao.models.gerar_referencia_solicitacao,
            ),
        ),
    ]
