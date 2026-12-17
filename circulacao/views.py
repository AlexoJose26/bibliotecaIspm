"""Agregador de compatibilidade das views de Circula??o."""
from circulacao.emprestimos.views import (
    emprestimo_lista,
    emprestimo_criar,
    emprestimo_devolver,
    emprestimo_detalhe,
    emprestimo_estado_atual,
    emprestimo_ficha,
)

from circulacao.solicitacoes.views import (
    solicitacao_emprestimo_ficha,
    solicitacao_emprestimo_criar,
    solicitacao_emprestimo_lista,
    solicitacao_emprestimo_detalhe,
    solicitacao_emprestimo_aprovar,
    solicitacao_emprestimo_rejeitar,
    solicitacao_emprestimo_cancelar,
    solicitacao_emprestimo_confirmar_entrega,
)

from circulacao.leituras.views import (
    leitura_lista,
    leitura_criar,
    leitura_detalhe,
    leitura_terminar,
)
from circulacao.reservas.views import (
    reserva_lista,
    reserva_criar,
    reserva_detalhe,
    reserva_cancelar,
    reserva_atualizar_estado,
)

from circulacao.multas.views import (
    multa_lista,
    multa_criar,
    multa_detalhe,
    multa_pagar,
    multa_anular,
    multa_submeter_pagamento,
    pagamentos_lista,
    pagamento_detalhe,
    pagamento_comprovativo,
    pagamento_confirmar,
    pagamento_rejeitar,
)
