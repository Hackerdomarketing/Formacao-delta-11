# Dinheiro e cobrança

**Vale para:** software que cobra, dá desconto, guarda saldo, libera algo pago, reembolsa ou paga comissão. **Não se aplica quando:** nada no produto tem valor em dinheiro nem limite comprado.

## Nunca pode faltar
1. Preço, desconto, moeda, total e saldo são calculados no servidor, a partir do catálogo. O cliente envia só identificadores, quantidade e código do cupom.
2. Só se libera com confirmação do provedor de pagamento: aviso (webhook) com assinatura ou senha conferida, seguido de consulta à interface de programação (API) dele, batendo valor, moeda, produto, conta, ambiente e situação com o pedido. Página de "obrigado" e comprovante não provam nada.
3. O mesmo aviso ou pedido repetido produz um único efeito. Toda cobrança criada no provedor leva chave de idempotência estável entre tentativas.
4. Limite de cupom, saldo e estoque é conferido e consumido numa única operação do banco, na transação do pedido.
5. Pagamento desfeito (reembolso, contestação (chargeback), devolução, inclusive MED do Pix, e cancelamento da compra): retire em cadeia tudo que nasceu dele (acesso, crédito, saldo, bônus, troca, melhoria, comissão, repasse); o já gasto ou sacado vira dívida. Dívida não é dinheiro: antes de enviar devolução, reserve atomicamente saldo do recebedor, ou reserva autorizada pelo dono, que a cubra. Sem cobertura ou com contestação aberta, não envie; avise. Por todas as vias, o devolvido nunca passa do pago.
6. Número e código de segurança do cartão nunca passam pelo seu servidor nem são gravados: use o formulário do provedor.

## Como construir
- Guarde dinheiro em inteiros na menor unidade (centavos). Arredonde num só lugar; parcelas somam o total.
- Quantidade: inteira, positiva, com máximo. Total com piso; zero só se intencional.
- Cupom: validade, limite total, um uso por usuário (restrição de unicidade), produto permitido, regra de acúmulo.
- No aviso: leia os bytes crus, autentique em tempo constante, recuse horário fora da janela (quando assinado), grave o identificador do evento com unicidade, só então responda sucesso; processe em fila.
- Pedido só muda por transições permitidas; aviso atrasado não reabre cancelado, reembolsado ou contestado.
- Crédito, troca e repasse guardam o pagamento de origem; reembolso parcial desfaz a parte; devoluções, créditos e contestação somados nunca passam do valor recebido.
- Prazo ou condição que segura dinheiro (liberação, saque, garantia) nunca depende de dado que o interessado muda: fixe no pagamento; mudança só adia.
- Pix: um código dinâmico por pedido, de prazo curto; confira identificador da transação (`txid`) e valor exato.
- Concilie o provedor com seu banco.

## Como provar
Escreva antes; reprova sem a proteção, passa com ela.
- Pedido com preço 0,01, desconto inventado ou quantidade -1, 0, 0,5: recusado ou ignorado.
- Vinte pedidos simultâneos com cupom de uso único: um aceito.
- Aviso sem assinatura, com valor menor ou de outro produto: nada liberado.
- Mesmo aviso três vezes: um efeito.
- Retorno "aprovado" sem pagamento: continua pendente.
- Reembolso com crédito trocado ou gasto, ou repasse sacado: tudo retirado; dívida registrada; sem saldo do recebedor, devolução não enviada.
- Interessado antecipa data ou condição depois do pagamento: dinheiro continua preso.

## Erros comuns
- Cobrar pelo preço de um campo e entregar o produto de outro.
