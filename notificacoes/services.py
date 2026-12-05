
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import (
    Notificacao,
    NotificacaoComplemento,
    NotificacaoEntrega,
)


logger = logging.getLogger(__name__)


# =========================================================
# CONFIGURAÇÃO DOS EVENTOS DE RESERVA
# =========================================================

EVENTOS_RESERVA = {
    "criada": {
        "titulo": "Reserva submetida",
        "descricao": (
            "A sua solicitação de reserva foi registada "
            "com sucesso e aguarda análise da Biblioteca."
        ),
        "mensagem": (
            "A sua reserva foi submetida e aguarda confirmação."
        ),
    },
    "atendida": {
        "titulo": "Reserva atendida",
        "descricao": (
            "A Biblioteca actualizou a sua reserva para o estado "
            "atendida. Consulte os detalhes para obter mais informações."
        ),
        "mensagem": "A sua reserva foi atendida pela Biblioteca.",
    },
    "cancelada": {
        "titulo": "Reserva cancelada",
        "descricao": (
            "A sua reserva foi cancelada. Consulte os detalhes "
            "para verificar as informações associadas."
        ),
        "mensagem": "A sua reserva foi cancelada.",
    },
    "expirada": {
        "titulo": "Reserva expirada",
        "descricao": (
            "A sua reserva foi marcada como expirada pela Biblioteca."
        ),
        "mensagem": "A sua reserva expirou.",
    },
}


# =========================================================
# ENVIO DE E-MAIL
# =========================================================

def enviar_entrega_email(entrega_id):
    """
    Processa uma entrega de e-mail.

    - Incrementa o número de tentativas.
    - Regista a data da tentativa.
    - Envia através do SMTP configurado no Django.
    - Marca como enviado quando o SMTP aceita a mensagem.
    - Marca como falhado quando ocorre um erro.

    Esta função não envia SMS.
    """

    try:
        with transaction.atomic():
            entrega = (
                NotificacaoEntrega.objects
                .select_for_update()
                .select_related(
                    "complemento__notificacao__utilizador"
                )
                .get(pk=entrega_id)
            )

            # Impedir o reenvio de mensagens já enviadas.
            if entrega.estado == NotificacaoEntrega.Estado.ENVIADO:
                return

            # Esta função processa exclusivamente e-mail.
            if entrega.canal != NotificacaoEntrega.Canal.EMAIL:
                return

            if entrega.estado not in (
                NotificacaoEntrega.Estado.PENDENTE,
                NotificacaoEntrega.Estado.FALHADO,
            ):
                return

            destinatario = (entrega.destinatario or "").strip()

            entrega.tentativas += 1
            entrega.ultima_tentativa = timezone.now()
            entrega.erro = ""

            if not destinatario:
                entrega.estado = NotificacaoEntrega.Estado.FALHADO
                entrega.erro = (
                    "O utilizador não possui um endereço de e-mail "
                    "registado."
                )
                entrega.save(
                    update_fields=[
                        "estado",
                        "tentativas",
                        "ultima_tentativa",
                        "erro",
                        "actualizada_em",
                    ]
                )
                return

            complemento = entrega.complemento
            utilizador = complemento.notificacao.utilizador

            titulo = complemento.titulo
            descricao = complemento.descricao

            nome = (
                getattr(utilizador, "first_name", "") or
                getattr(utilizador, "username", "") or
                "Utilizador"
            )

            corpo = (
                f"Olá, {nome}.\n\n"
                f"{descricao}\n\n"
                "Esta mensagem foi enviada automaticamente "
                "pelo Sistema de Gestão da Biblioteca ISPM.\n\n"
                "Consulte a sua notificação no portal da Biblioteca."
            )

            if complemento.url_destino:
                corpo += (
                    f"\n\nReferência no portal: "
                    f"{complemento.url_destino}"
                )

            # Guardar o início da tentativa antes do envio.
            entrega.save(
                update_fields=[
                    "tentativas",
                    "ultima_tentativa",
                    "erro",
                    "actualizada_em",
                ]
            )

        # O envio é feito fora da transacção da base de dados.
        resultado = send_mail(
            subject=f"Biblioteca ISPM | {titulo}",
            message=corpo,
            from_email=settings.DEFAULT_FROM_EMAIL or None,
            recipient_list=[destinatario],
            fail_silently=False,
        )

        if resultado != 1:
            raise RuntimeError(
                "O servidor SMTP não confirmou o envio do e-mail."
            )

        # O SMTP aceitou a mensagem.
        with transaction.atomic():
            entrega = (
                NotificacaoEntrega.objects
                .select_for_update()
                .get(pk=entrega_id)
            )

            entrega.estado = NotificacaoEntrega.Estado.ENVIADO
            entrega.data_entrega = timezone.now()
            entrega.erro = ""

            entrega.save(
                update_fields=[
                    "estado",
                    "data_entrega",
                    "erro",
                    "actualizada_em",
                ]
            )

        logger.info(
            "E-mail da notificação %s enviado para %s.",
            entrega_id,
            destinatario,
        )

    except Exception as exc:
        logger.exception(
            "Falha ao enviar a entrega de e-mail %s.",
            entrega_id,
        )

        # Registar a falha sem desfazer a reserva ou a notificação.
        try:
            with transaction.atomic():
                entrega = (
                    NotificacaoEntrega.objects
                    .select_for_update()
                    .get(pk=entrega_id)
                )

                entrega.estado = NotificacaoEntrega.Estado.FALHADO
                entrega.data_entrega = None
                entrega.erro = str(exc)

                entrega.save(
                    update_fields=[
                        "estado",
                        "data_entrega",
                        "erro",
                        "actualizada_em",
                    ]
                )

        except Exception:
            logger.exception(
                "Não foi possível actualizar o estado da entrega %s.",
                entrega_id,
            )


# =========================================================
# CRIAÇÃO CENTRAL DE NOTIFICAÇÕES
# =========================================================

@transaction.atomic
def criar_notificacao(
    utilizador,
    tipo,
    titulo,
    descricao,
    mensagem,
    evento,
    referencia_tipo="",
    referencia_id=None,
    url_destino="",
    chave_evento=None,
    dados_evento=None,
):
    """
    Cria uma notificação nas tabelas:

        notificacao
        notificacao_complemento
        notificacao_entrega

    Canais:

        Portal: disponível imediatamente.
        E-mail: enviado automaticamente após a confirmação
                da transacção.
        SMS: preparado, mas sem envio activo.

    A chave_evento evita notificações duplicadas.
    """

    if not utilizador or not utilizador.is_authenticated:
        raise ValueError(
            "É necessário indicar um utilizador autenticado."
        )

    if not mensagem or len(mensagem) > 255:
        raise ValueError(
            "A mensagem deve conter entre 1 e 255 caracteres."
        )

    if not titulo:
        raise ValueError(
            "O título da notificação é obrigatório."
        )

    if chave_evento:
        existente = (
            NotificacaoComplemento.objects
            .select_related("notificacao")
            .filter(chave_evento=chave_evento)
            .first()
        )

        if existente:
            return existente.notificacao

    dados_evento = dados_evento or {}

    try:
        with transaction.atomic():

            notificacao = Notificacao.objects.create(
                utilizador=utilizador,
                tipo=tipo,
                mensagem=mensagem,
                data_envio=timezone.now(),
                lida=False,
            )

            complemento = NotificacaoComplemento.objects.create(
                notificacao=notificacao,
                titulo=titulo,
                descricao=descricao,
                evento=evento,
                referencia_tipo=referencia_tipo,
                referencia_id=referencia_id,
                url_destino=url_destino,
                chave_evento=chave_evento,
                dados_evento=dados_evento,
            )

            agora = timezone.now()

            email = (
                getattr(utilizador, "email", "") or ""
            ).strip()

            telefone = (
                getattr(utilizador, "telefone", "") or ""
            ).strip()

            # -------------------------------------------------
            # CANAL 1: PORTAL
            # -------------------------------------------------

            NotificacaoEntrega.objects.create(
                complemento=complemento,
                canal=NotificacaoEntrega.Canal.PORTAL,
                estado=NotificacaoEntrega.Estado.DISPONIVEL,
                destinatario=str(utilizador.pk),
                tentativas=0,
                data_entrega=agora,
            )

            # -------------------------------------------------
            # CANAL 2: E-MAIL
            # -------------------------------------------------

            entrega_email = NotificacaoEntrega.objects.create(
                complemento=complemento,
                canal=NotificacaoEntrega.Canal.EMAIL,
                estado=NotificacaoEntrega.Estado.PENDENTE,
                destinatario=email,
            )

            # Só executar depois da confirmação da transacção
            # mais externa, incluindo a transacção da reserva.
            transaction.on_commit(
                lambda entrega_id=entrega_email.pk:
                    enviar_entrega_email(entrega_id)
            )

            # -------------------------------------------------
            # CANAL 3: SMS
            # -------------------------------------------------
            # Mantém-se independente do e-mail.
            # Não existe envio activo enquanto não for escolhido
            # e configurado um fornecedor SMS.

            NotificacaoEntrega.objects.create(
                complemento=complemento,
                canal=NotificacaoEntrega.Canal.SMS,
                estado=NotificacaoEntrega.Estado.PENDENTE,
                destinatario=telefone,
            )

            return notificacao

    except IntegrityError:
        # Tratar uma eventual criação simultânea do mesmo evento.
        if chave_evento:
            existente = (
                NotificacaoComplemento.objects
                .select_related("notificacao")
                .filter(chave_evento=chave_evento)
                .first()
            )

            if existente:
                return existente.notificacao

        raise


# =========================================================
# NOTIFICAÇÕES DE RESERVAS
# =========================================================

def notificar_evento_reserva(reserva, evento):
    """
    Cria uma notificação para o leitor associado à reserva.

    Eventos suportados:

        criada
        atendida
        cancelada
        expirada
    """

    configuracao = EVENTOS_RESERVA.get(evento)

    if not configuracao:
        raise ValueError(
            f"Evento de reserva não suportado: {evento}"
        )

    reserva_id = reserva.pk
    leitor = reserva.leitor
    livro = reserva.livro

    titulo = configuracao["titulo"]
    mensagem = configuracao["mensagem"]

    descricao = (
        f"{configuracao['descricao']} "
        f"Livro: {livro.titulo}. "
        f"Referência da reserva: #{reserva_id}. "
        f"Estado actual: {reserva.get_estado_display()}."
    )

    if reserva.observacoes:
        descricao += (
            f" Observações: {reserva.observacoes}"
        )

    chave_evento = f"reserva:{reserva_id}:{evento}"

    return criar_notificacao(
        utilizador=leitor,
        tipo=Notificacao.Tipo.RESERVA,
        titulo=titulo,
        descricao=descricao,
        mensagem=mensagem,
        evento=f"reserva_{evento}",
        referencia_tipo="reserva",
        referencia_id=reserva_id,
        url_destino=f"/reservas/{reserva_id}/",
        chave_evento=chave_evento,
        dados_evento={
            "reserva_id": reserva_id,
            "livro_id": livro.pk,
            "livro_titulo": livro.titulo,
            "estado": reserva.estado,
            "evento": evento,
        },
    )


# =========================================================
# NOTIFICACOES PARA ADMINISTRADORES E BIBLIOTECARIOS
# =========================================================

def notificar_funcionarios_novo_evento(
    titulo,
    descricao,
    mensagem,
    evento,
    referencia_tipo,
    referencia_id,
    url_destino,
    dados_evento=None,
):
    """
    Notifica todos os administradores e bibliotecários activos
    sobre um novo pedido submetido por um leitor.

    Cada funcionário recebe a sua própria notificação.
    """

    from usuarios.models import Utilizador

    funcionarios = Utilizador.objects.filter(
        perfil_id__in=(1, 2),
        activo=True,
    )

    notificacoes_criadas = []

    for funcionario in funcionarios.iterator():

        notificacao = criar_notificacao(
            utilizador=funcionario,
            tipo=Notificacao.Tipo.GERAL,
            titulo=titulo,
            descricao=descricao,
            mensagem=mensagem,
            evento=evento,
            referencia_tipo=referencia_tipo,
            referencia_id=referencia_id,
            url_destino=url_destino,
            chave_evento=(
                f"{referencia_tipo}:{referencia_id}:"
                f"{evento}:funcionario:{funcionario.pk}"
            ),
            dados_evento=dados_evento or {},
        )

        notificacoes_criadas.append(notificacao)

    return notificacoes_criadas


# =========================================================
# NOTIFICACOES DE SOLICITACOES DE EMPRESTIMO
# =========================================================

def notificar_estado_solicitacao_emprestimo(pedido, evento):
    """
    Notifica o estudante ou docente quando o estado da
    solicitação de empréstimo é actualizado.
    """

    configuracoes = {
        "aprovada": {
            "titulo": "Solicitação de empréstimo aprovada",
            "mensagem": (
                "A sua solicitação de empréstimo foi aprovada "
                "pela Biblioteca ISPM."
            ),
            "descricao": (
                "A sua solicitação foi aprovada. Aguarde a "
                "confirmação da entrega física do exemplar."
            ),
        },
        "rejeitada": {
            "titulo": "Solicitação de empréstimo rejeitada",
            "mensagem": (
                "A sua solicitação de empréstimo não foi aprovada."
            ),
            "descricao": (
                "A Biblioteca analisou a sua solicitação e decidiu "
                "não a aprovar."
            ),
        },
    }

    configuracao = configuracoes.get(evento)

    if not configuracao:
        raise ValueError(
            f"Estado de solicitação não suportado: {evento}"
        )

    livro = pedido.exemplar.livro

    descricao = (
        f"{configuracao['descricao']} "
        f"Livro: {livro.titulo}. "
        f"Referência: #{pedido.pk}."
    )

    if pedido.parecer_funcionario:
        descricao += (
            f" Parecer da Biblioteca: "
            f"{pedido.parecer_funcionario}"
        )

    return criar_notificacao(
        utilizador=pedido.leitor,
        tipo=Notificacao.Tipo.GERAL,
        titulo=configuracao["titulo"],
        descricao=descricao,
        mensagem=configuracao["mensagem"],
        evento=f"solicitacao_emprestimo_{evento}",
        referencia_tipo="solicitacao_emprestimo",
        referencia_id=pedido.pk,
        url_destino=(
            f"/circulacao/solicitacoes/{pedido.pk}/"
        ),
        chave_evento=(
            f"solicitacao_emprestimo:{pedido.pk}:{evento}"
        ),
        dados_evento={
            "solicitacao_id": pedido.pk,
            "livro_id": livro.pk,
            "livro_titulo": livro.titulo,
            "estado": pedido.estado,
        },
    )


# =========================================================
# NOTIFICAÇÕES DE MULTAS
# =========================================================

def notificar_multa_criada(multa):
    """
    Informa o leitor quando uma multa é registada.
    """

    emprestimo = multa.emprestimo
    leitor = emprestimo.leitor
    livro = emprestimo.exemplar.livro

    return criar_notificacao(
        utilizador=leitor,
        tipo=Notificacao.Tipo.MULTA,
        titulo="Nova multa registada",
        descricao=(
            f"A Biblioteca ISPM registou uma multa associada "
            f"ao empréstimo do livro '{livro.titulo}'. "
            f"Valor da multa: {multa.valor}. "
            f"Referência da multa: #{multa.pk}. "
            "Consulte os detalhes para obter mais informações."
        ),
        mensagem=(
            f"Foi registada uma multa de {multa.valor} "
            f"relativa ao livro '{livro.titulo}'."
        ),
        evento="multa_criada",
        referencia_tipo="multa",
        referencia_id=multa.pk,
        url_destino=f"/multas/{multa.pk}/",
        chave_evento=f"multa:{multa.pk}:criada",
        dados_evento={
            "multa_id": multa.pk,
            "emprestimo_id": emprestimo.pk,
            "livro_id": livro.pk,
            "livro_titulo": livro.titulo,
            "valor": str(multa.valor),
            "estado": multa.estado,
        },
    )


def notificar_multa_paga_funcionarios(multa, pagamento=None):
    """
    Informa os administradores e bibliotecários activos
    quando o pagamento de uma multa é confirmado.
    """

    emprestimo = multa.emprestimo
    leitor = emprestimo.leitor
    livro = emprestimo.exemplar.livro

    descricao = (
        f"O pagamento da multa #{multa.pk} foi confirmado. "
        f"Leitor: {leitor}. "
        f"Livro: {livro.titulo}. "
        f"Valor recebido: {multa.valor}."
    )

    if pagamento:
        descricao += (
            f" Referência do pagamento: #{pagamento.pk}."
        )

    return notificar_funcionarios_novo_evento(
        titulo="Pagamento de multa confirmado",
        descricao=descricao,
        mensagem=(
            f"O pagamento da multa #{multa.pk} "
            "foi confirmado."
        ),
        evento="multa_paga",
        referencia_tipo="multa",
        referencia_id=multa.pk,
        url_destino=f"/multas/{multa.pk}/",
        dados_evento={
            "multa_id": multa.pk,
            "pagamento_id": pagamento.pk if pagamento else None,
            "emprestimo_id": emprestimo.pk,
            "livro_titulo": livro.titulo,
            "valor": str(multa.valor),
            "estado": multa.estado,
        },
    )


# =========================================================
# NOTIFICAÇÕES DOS PRAZOS DE EMPRÉSTIMO
# =========================================================

def notificar_evento_prazo_emprestimo(emprestimo, evento):
    """
    Notifica o leitor sobre a proximidade ou ultrapassagem
    do prazo de devolução.

    Eventos:
        prazo_2_dias
        prazo_1_dia
        atraso
    """

    configuracoes = {
        "prazo_2_dias": {
            "tipo": Notificacao.Tipo.PRAZO,
            "titulo": "Devolução prevista daqui a 2 dias",
            "mensagem": (
                "Faltam 2 dias para terminar o prazo "
                "de devolução do seu empréstimo."
            ),
            "descricao": (
                "Informamos que faltam 2 dias para a data "
                "prevista de devolução do livro."
            ),
        },
        "prazo_1_dia": {
            "tipo": Notificacao.Tipo.PRAZO,
            "titulo": "Devolução prevista para amanhã",
            "mensagem": (
                "O prazo de devolução do seu empréstimo "
                "termina amanhã."
            ),
            "descricao": (
                "A data prevista para devolver o livro "
                "é amanhã. Evite ultrapassar o prazo."
            ),
        },
        "atraso": {
            "tipo": Notificacao.Tipo.ATRASO,
            "titulo": "Prazo de devolução ultrapassado",
            "mensagem": (
                "O prazo de devolução do seu empréstimo "
                "já terminou."
            ),
            "descricao": (
                "A data prevista para a devolução do livro "
                "já foi ultrapassada. Contacte a Biblioteca "
                "para regularizar a situação."
            ),
        },
    }

    configuracao = configuracoes.get(evento)

    if not configuracao:
        raise ValueError(
            f"Evento de prazo não suportado: {evento}"
        )

    livro = emprestimo.exemplar.livro
    data_prevista = emprestimo.data_prevista

    descricao = (
        f"{configuracao['descricao']} "
        f"Livro: {livro.titulo}. "
        f"Data prevista de devolução: "
        f"{data_prevista.strftime('%d/%m/%Y')}. "
        f"Referência do empréstimo: #{emprestimo.pk}."
    )

    chave_evento = (
        f"emprestimo:{emprestimo.pk}:"
        f"{evento}:{data_prevista.isoformat()}"
    )

    return criar_notificacao(
        utilizador=emprestimo.leitor,
        tipo=configuracao["tipo"],
        titulo=configuracao["titulo"],
        descricao=descricao,
        mensagem=configuracao["mensagem"],
        evento=evento,
        referencia_tipo="emprestimo",
        referencia_id=emprestimo.pk,
        url_destino=(
            f"/circulacao/emprestimos/{emprestimo.pk}/"
        ),
        chave_evento=chave_evento,
        dados_evento={
            "emprestimo_id": emprestimo.pk,
            "livro_id": livro.pk,
            "livro_titulo": livro.titulo,
            "data_prevista": data_prevista.isoformat(),
            "evento": evento,
        },
    )
