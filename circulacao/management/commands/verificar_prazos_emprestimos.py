
from django.core.management.base import BaseCommand
from django.utils import timezone

from circulacao.models import Emprestimo
from notificacoes.services import (
    notificar_evento_prazo_emprestimo,
)


class Command(BaseCommand):
    help = (
        "Verifica os prazos dos empréstimos e "
        "envia notificações aos leitores."
    )

    def handle(self, *args, **options):

        hoje = timezone.localdate()

        emprestimos = (
            Emprestimo.objects
            .filter(data_devolucao__isnull=True)
            .select_related(
                "leitor",
                "exemplar",
                "exemplar__livro",
            )
        )

        processados = 0
        avisos_2_dias = 0
        avisos_1_dia = 0
        avisos_atraso = 0

        for emprestimo in emprestimos.iterator():

            dias_restantes = (
                emprestimo.data_prevista - hoje
            ).days

            evento = None

            if dias_restantes == 2:
                evento = "prazo_2_dias"

            elif dias_restantes == 1:
                evento = "prazo_1_dia"

            elif dias_restantes <= 0:
                evento = "atraso"

            if not evento:
                continue

            try:
                notificar_evento_prazo_emprestimo(
                    emprestimo,
                    evento,
                )

                processados += 1

                if evento == "prazo_2_dias":
                    avisos_2_dias += 1

                elif evento == "prazo_1_dia":
                    avisos_1_dia += 1

                elif evento == "atraso":
                    avisos_atraso += 1

            except Exception as erro:
                self.stderr.write(
                    self.style.ERROR(
                        f"Erro no empréstimo #{emprestimo.pk}: "
                        f"{erro}"
                    )
                )

        self.stdout.write(
            self.style.SUCCESS(
                "Verificação de prazos concluída.\n"
                f"Notificações processadas: {processados}\n"
                f"Avisos de 2 dias: {avisos_2_dias}\n"
                f"Avisos de 1 dia: {avisos_1_dia}\n"
                f"Avisos de atraso: {avisos_atraso}"
            )
        )
