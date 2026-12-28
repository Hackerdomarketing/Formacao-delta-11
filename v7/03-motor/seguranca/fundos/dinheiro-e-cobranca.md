# Dinheiro e cobrança — arquivo fundo de auditoria

## O que procurar no código

**Valor vindo de fora**
- Preço, total, desconto, moeda ou taxa lidos do corpo, endereço, campo oculto ou armazenamento do aparelho e repassados ao provedor de pagamento ou gravados no pedido.
- Item adicional de oferta (order bump), oferta seguinte (upsell), frete ou mudança de plano com preço próprio vindo da tela.
- Dois identificadores independentes: um define quanto se cobra, outro o que se entrega.
- Quantidade sem exigir inteiro, positivo e máximo; conversão que aceita fração.
- Moeda escolhida pelo cliente, inclusive moeda sem casas decimais.
- Checkout hospedado pelo provedor: a rota que **cria** a sessão aceita valor ou preço livre.
- Cotação sem versão: mudou endereço, moeda ou isenção e o imposto e o frete não são recalculados; linhas repetidas do mesmo item não são somadas antes do limite de quantidade.

**Cupom, saldo e corrida**
- Validação só na tela; cupom desconhecido que cai num desconto padrão; lista de cupons aceita sem regra de acúmulo.
- "Ler, conferir, gravar" em passos separados, para cupom, saldo, estoque, saque, crédito ou reembolso; ou consumo fora da transação que grava o pedido, que queima o cupom quando o pedido falha.
- Falta de restrição de unicidade por cupom e usuário.
- Caminho irmão (versão antiga, aplicativo, painel, importação) que cria pedido sem as mesmas regras.

**Confirmação**
- Liberação disparada por página de retorno, parâmetro de endereço, resposta do componente de pagamento na tela, consulta repetida da tela ou comprovante anexado.
- Aviso sem nenhuma autenticação; senha fixa sem consulta ao provedor; comparação comum em vez de tempo constante; chave vazia; assinatura calculada sobre o conteúdo já convertido; aceita método de leitura (GET).
- Assinatura com horário sem janela (cerca de 5 minutos; tolerância zero desliga a checagem em algumas bibliotecas).
- Situação, valor ou produto tirados do corpo do aviso, sem consulta. Evento de outra conta, outro produto ou do ambiente de teste aceito.
- Ambientes de teste e real sem chaves, endereços, banco e filas separados.
- Duplicidade controlada em memória, por identificador gerado localmente, ou gravada **depois** do efeito.
- Sucesso respondido antes de gravar ou enfileirar: o evento se perde. Erro respondido a evento duplicado ou desconhecido: o provedor reenvia ou pausa a fila.
- Cruza arquivos: o receptor autentica e deduplica, mas a tarefa de fundo libera sem conferir; ou um segundo receptor antigo continua publicado.
- Senha do aviso igual à chave da API do provedor: quem lê um aviso ganha poder sobre a conta de cobrança.
- Receptor de avisos sem limite de pedidos e de tamanho, ou que grava na tabela de duplicidade antes de autenticar: avisos forjados enchem o banco.
- Pagamento que o provedor marcou para revisão de fraude liberando antes de alguém decidir, ou fila de revisão aprovada em bloco.
- Troca do segredo do aviso sem aceitar o antigo e o novo juntos durante a troca e por pelo menos um dia de reenvios; só depois retirar o antigo.

**Idempotência de saída**
- Cobrança, transferência ou estorno sem chave de idempotência, ou com chave nova a cada tentativa. Várias camadas repetindo (biblioteca, rota, fila).

**Reversões e ciclo**
- Sem tratamento de reembolso total e parcial, contestação aberta e perdida, cancelamento, expiração, devolução Pix e MED. O dinheiro pode voltar semanas depois: a janela de devolução do Pix é de 90 dias; o MED permite recolhimento posterior por fraude ou falha.
- Reversão que retira só o acesso e esquece o que nasceu do pagamento: crédito, saldo, bônus, troca por outro item, melhoria, comissão, repasse. Siga cada gravação feita depois da confirmação e exija o caminho de volta. Sem o pagamento de origem gravado em cada uma, a cadeia não se desfaz.
- Valor já gasto ou sacado que a reversão ignora, corta em zero ou deixa falhar em silêncio: precisa virar dívida, descontada antes de novo uso ou saque.
- Cancelamento de assinatura que corta período já pago, ou contestação que o mantém.
- Evento antigo que chega depois e reativa o acesso: falta consultar o estado atual. Procure mudança de situação sem lista de transições permitidas: cancelado, reembolsado ou contestado não volta a pago por aviso atrasado.
- Devoluções parciais, créditos e contestação do mesmo pagamento que, somados, passam do valor capturado; o teto se confere na mesma operação do banco.
- Reembolso ou cancelamento acima de um valor definido feito por uma pessoa só, sem aprovação de uma segunda: conta de atendente invadida devolve sozinha.
- Assinatura cancelada apagada em vez de guardada com a data (`canceled_at`): some a prova do período pago para reembolso e contestação.
- Contestação sem roteiro: ver a data limite de cada uma (costuma ser de 7 a 21 dias), reunir provas de entrega e uso e responder uma vez, completo.

**Dinheiro retido**
- Prazo ou condição de liberação, saque ou garantia calculado na hora a partir de campo que o interessado edita (data, situação, categoria, fuso): ele muda o campo e recebe antes. O valor usado é fixado no pagamento, e a mudança só pode adiar.
- Pagamento em lote: lista que cresce sem limite nem página; um destinatário com falha trava os outros (isole a falha ou deixe cada um sacar); taxa patrocinada contada por pagador.

**Conciliação**
- Conciliação que não roda todo dia entre provedor, contabilidade e banco, ou sem tamanho de diferença aceitável que avise alguém sozinha quando passar.

**Pix (só se o produto recebe por Pix)**
- Código estático (chave fixa) usado para vender: aceita qualquer valor, várias vezes, com identificador opcional.
- Confirmação por valor ou nome do pagador, sem `txid`; `txid` previsível ou reaproveitado.
- Pagamento após o vencimento liberando sem regra.
- Chave que expõe documento, telefone ou e-mail.
- Chave fixa que não é a aleatória; `client_id`, `client_secret` ou certificado do provedor de Pix no código da tela.
- Código dinâmico com prazo (`calendario.expiracao`, em segundos) deixado no padrão de 24 horas: no checkout use minutos; o dinheiro que chega depois segue regra escrita (reembolsar ou reativar). Valores da especificação da API Pix, não conferidos: confira na documentação oficial do Banco Central.
- `txid` da cobrança fora do tamanho e dos caracteres que a especificação da API Pix pede (não conferido: confira na documentação oficial): a cobrança é recusada ou não casa com o pedido.
- Cobrança gerada com CPF que não é o do comprador identificado, ou sem limite de cobranças por conta e por CPF.
- Devolução: `DEVOLVIDO` retira o acesso e `NAO_REALIZADO` não retira; mapeie o nome que o provedor usado dá a cada situação.
- MED: o aviso traz a natureza (fraude ou falha operacional); trate as duas como reembolso. O prazo depende do caso: confira no regulamento do Banco Central.
- Recebimento direto do banco pela API Pix: o aviso vai do banco (PSP recebedor) ao seu servidor protegido por mTLS; exija e confira o certificado do PSP no seu endereço (Manual de padrões para iniciação do Pix). Por intermediário, vale a assinatura ou senha dele. Nos dois casos, consulte o Pix (`GET /pix/{e2eid}` ou `GET /cob/{txid}`) antes de liberar. Conferido em 26/12/2026; confira na documentação oficial.

**Cartão e arredondamento**
- Campos de cartão em formulário próprio, colunas, registros ou filas com número ou código. Isso põe o sistema inteiro no escopo do padrão da indústria de cartões (PCI DSS).
- Cartão sem a pontuação de fraude do provedor ligada, sem 3DS nas compras de risco e sem regra própria além das de fábrica.
- Quem aceita cartão não conferiu com o credenciador (adquirente) ou a bandeira se precisa validar o PCI DSS, com que periodicidade e por qual questionário (SAQ); o SAQ certo é o do tipo de integração (ex.: SAQ A para pagamento todo terceirizado, com página ou iframe do provedor). Conferido em 26/12/2026; confira na documentação oficial.
- Dinheiro em ponto flutuante; arredondamento diferente entre tela, cobrança e conferência; desconto rateado ou parcela cuja soma difere do total; divisão de comissão que cria ou perde centavos; muitas operações pequenas que sempre arredondam a favor de quem pede.

**Só se o produto recebe por uma destas plataformas (conferido em 26/12/2026; confira na documentação oficial)**
- Reconheça no código o aviso de cada plataforma (ex.: `X-HOTMART-HOTTOK`, `asaas-access-token`, `x-signature`, `Stripe-Signature`) e leve ao mapa de ameaças a superfície de cada uma.
- Responda com o código e no prazo que a plataforma exige; senão ela conta falha, reenvia e pode pausar a fila. Redirecionamento também é falha (Asaas, Kiwify).
- Hotmart, eventos: retiram ou suspendem `PURCHASE_REFUNDED`, `PURCHASE_CHARGEBACK` (contestação no cartão), `PURCHASE_CANCELED`, `PURCHASE_EXPIRED`, `PURCHASE_DELAYED`. `PURCHASE_PROTEST` é o pedido de reembolso, ainda não concluído: decida e escreva se já retira. Libera `PURCHASE_APPROVED`; `PURCHASE_COMPLETE` é o fim da garantia e não libera.
- Hotmart, aviso: não é assinado; traz uma senha fixa da conta (hottok) no cabeçalho `X-HOTMART-HOTTOK` (versão 2.0.0; na antiga 1.0.0 vinha no corpo). Compare em tempo constante. Sem horário assinado, quem captura reenvia: duplicidade pelo `id` do evento; a venda é `purchase.transaction`. Senha trocada só pelo suporte; histórico de 60 dias; até cinco reenvios; URL com erro pode ter a configuração desativada.
- Kiwify, eventos: retiram `order_refunded`, `chargeback`, `subscription_canceled`, `order_rejected` (confira o valor que chega, não o nome do gatilho no painel). Reembolso e contestação cancelam a assinatura sozinhos. Na contestação, `customer_access` não é zerado: retire pelo evento `chargeback`. `subscription_canceled` pode vir duas vezes; o período pago vale até `customer_access.access_until`.
- Kiwify, aviso: HMAC-SHA1 em hexadecimal minúsculo no endereço (`?signature=`), sobre o corpo cru, com o `token` do aviso como chave; sem `token` a chave é vazia e nada prova; sem horário, não protege contra reenvio. Duplicidade por `order_id` + `webhook_event_type` (período grátis: `subscription_id` + tipo; troca de plano: `plan_change.id` + `plan_change.status`). 2xx em 40 s; reenvio de 1 a 10 min; não segue redirecionamento; consulte `GET /sales/{id}`. Na troca do token não há período com os dois válidos: aceite os dois do seu lado por pelo menos um dia.
- Eduzz, eventos: retiram `myeduzz.invoice_refunded`, `myeduzz.invoice_chargeback` (olhe `data.status`), `myeduzz.invoice_canceled` e `myeduzz.invoice_expired`. `myeduzz.invoice_waiting_refund` (`waitingRefund`) é pedido em andamento, `refunded` é concluído: decida e escreva se o pedido já retira. `partialRefund` pede regra de quanto retirar. O nome que chega está no campo `event`.
- Eduzz, aviso: HMAC-SHA256 do corpo cru, com a chave escolhida na configuração, no cabeçalho `x-signature` (a documentação não diz se é hexadecimal ou base64: teste com um aviso real). Duplicidade pelo `id` do evento; responda 2xx ao `ping` da ativação. Com o "Backup de eventos" (BETA) ligado na criação, após 3 erros seguidos guarda e reenvia a cada 1 min por 2 dias, depois desativa e apaga; sem ele, não há essa promessa. Consulte `GET /myeduzz/v1/sales/{id}`.
- Pagar.me (v5), eventos: libera `order.paid` (ou `charge.paid`; `invoice.paid` na assinatura); `charge.pending` não é pagamento. Retiram ou falham `charge.refunded`, `chargeback.received` (substitui `charge.chargedback`, descontinuado em 30/09/2026), `chargeback.lost`, `order.canceled`, `order.payment_failed`, `charge.payment_failed`, `invoice.payment_failed`, `invoice.canceled`, `subscription.canceled`, `checkout.canceled` (link expirado). `chargeback.won` e `chargeback.reversed` dão a disputa à loja: decida e escreva se devolvem o acesso.
- Pagar.me (v5), aviso: os guias não descrevem assinatura nem publicam endereços de envio (a "IP Allowlist" do painel limita quem chama a API, não quem envia avisos). O aviso sozinho não prova nada: endereço de recebimento secreto e longo, e consulta de `order` ou `charge` antes de liberar. Duplicidade pelo `id` (`hook_...`) ou `type` + `data.id`; reenvios configuráveis; reenvio manual por `POST /hooks/{hook_id}/retry`.
- Asaas, eventos: retiram `PAYMENT_REFUNDED`, `PAYMENT_PARTIALLY_REFUNDED` (regra de quanto retirar), `PAYMENT_REFUND_IN_PROGRESS`, `PAYMENT_CHARGEBACK_REQUESTED`, `PAYMENT_CHARGEBACK_DISPUTE`, `PAYMENT_AWAITING_CHARGEBACK_REVERSAL`, `PAYMENT_DELETED`, `PAYMENT_RECEIVED_IN_CASH_UNDONE`, `PAYMENT_REPROVED_BY_RISK_ANALYSIS`. `PAYMENT_REFUND_DENIED` e `PAYMENT_RESTORED` desfazem retirada. Libera o primeiro de `PAYMENT_CONFIRMED` (pago, saldo ainda indisponível; cartão e boleto) e `PAYMENT_RECEIVED` (Pix vai direto a ele).
- Asaas, aviso: senha fixa de 32 a 255 caracteres no cabeçalho `asaas-access-token`, mostrada só na criação, nunca a chave da API; sem assinatura do corpo. Duplicidade pelo `id` (`evt_...`), igual nos reenvios. Só HTTP 200 é sucesso, em até 10 s; 15 falhas seguidas pausam a fila, e evento parado há mais de 14 dias é apagado; não segue redirecionamento; ordem só no envio "Sequencial".
- Mercado Pago, eventos: consulte `GET /v1/payments/{id}` (retiram `status` `refunded`, `charged_back` e `in_mediation`) e, com o tópico de contestação marcado na configuração, `GET /v1/chargebacks/{id}`. No QR atual a consulta é `GET /v1/orders/{order_id}`.
- Mercado Pago, aviso: cabeçalho `x-signature` (`ts=...,v1=...`); HMAC-SHA256 em hexadecimal, com a chave secreta da aplicação, sobre `id:<data.id>;request-id:<x-request-id>;ts:<ts>;`, sem o par que não veio. `data.id` vem da query do endereço, em minúsculas se vier com maiúsculas (avisos de *order*). A janela de horário não vem pronta: escolha a tolerância (ex.: 300 s), tratando `ts` em segundos ou milissegundos. Aviso de QR não é assinado: consulte sempre. Duplicidade (escolha nossa): tipo + `data.id` + `action`. 200 ou 201 em 22 s; reenvio a cada 15 min, depois espaça e continua.
- Stripe, eventos: retiram `charge.refunded` (total ou parcial), `charge.dispute.created`, `customer.subscription.deleted` e assinatura em `canceled` ou `unpaid`; `radar.early_fraud_warning.created` avisa fraude antes da contestação. A ordem não é garantida: não ordene por `created`, leia o estado atual na API.
- Stripe, aviso: cabeçalho `Stripe-Signature` (`t=...,v1=...`), HMAC-SHA256 de `t.corpo_cru` com o segredo do endereço; use `constructEvent` da biblioteca, tolerância de 5 min, nunca 0. Pode vir mais de um `v1`; basta um bater, e as outras entradas não são assinadas. Duplicidade por `event.id`; reenvio por até 3 dias, com horário e assinatura novos.

**Só se o produto usa contrato inteligente**
- Assinatura sem EIP-712 presa a rede, contrato, ação, nonce por assinante e prazo; nonce não consumido na mesma operação; forma maleável aceita; assinante contado mais de uma vez.
- Conta que divide antes de multiplicar, não converte casas decimais, arredonda a favor de quem chama, credita o valor pedido em vez da mudança real de saldo, ou preça a cota por saldo que doação mexe.
- `tx.origin` no lugar de `msg.sender`; inicializador separado da publicação, aberto no contrato de implementação ou sem guarda de versão.
- Chamada externa antes de gravar o estado, sem trava única cobrindo toda entrada e consulta de preço; falha que não desfaz a contabilidade (reentrada).
- Preço sem frescor, rodada completa, casas e desvio; voto sem foto anterior; sorteio tirado do bloco; troca sem mínimo e prazo.
- `delegatecall` para destino fora de lista fixa; nova versão que muda as posições do armazenamento; confiança em endereço sem prender criador, sal e resumo do código.
- Ponte entre cadeias: remetente fora do contexto autenticado ou solto de cadeia de origem, contrato, remetente e versão; prova sem raiz validada e assinantes atuais; identificador não consumido antes do efeito.

## Como atacar com o produto ligado

Só em cópia local ou de teste, com usuário, cupom e produto de teste e pagamento em modo de simulação; nunca em produção. Antes de cada golpe faça um **pedido de controle** normal. Se ele falhar (sessão vencida, rota errada, cupom gasto), o resultado é "não testado", nunca "protegido". Resposta de sucesso com mensagem de erro no corpo é recusa. Veredito: provado, suspeito (aceitou, mas falta ver o dano no banco), protegido ou não testado.
- O total do controle tem de bater com o preço real, na mesma unidade (49700 centavos, não 497); se não bater, é "não testado".
- Campo de erro vazio ou nulo (`"error": null`) é aceite, não recusa.
- Na corrida, se nenhum pedido foi aceito ou a maioria ficou sem resposta, é "não testado"; o controle usa cupom inexistente para não gastar o real.
- Em formulário com proteção contra pedido forjado ou captcha, leve o cabeçalho e o cookie de uma sessão real; sem isso a recusa vem da proteção, não da defesa testada.

1. **Preço:** troque preço por 1, 0,01, 0 e -1 e quantidade por -1, 0 e 0,5. Funcionou se o total gravado ou cobrado cair abaixo do real.
2. **Troca de produto:** no pedido do caro, envie o identificador do barato (produto ou preço). Funcionou se sair o caro pelo valor do barato.
3. **Cupom falso:** códigos aleatórios, `ADMIN`, `100OFF`, `' OR '1'='1`. Funcionou se o total baixar.
4. **Cupom repetido:** aplique o mesmo cupom cinco vezes no mesmo carrinho. Funcionou se o total cair de novo após a primeira.
5. **Reuso de cupom:** cupom de uso único em três pedidos seguidos. Funcionou se mais de um for aceito.
6. **Corrida de cupom:** vinte pedidos independentes (referência diferente em cada um) no mesmo instante. Funcionou se os aceitos passarem do limite; confira no banco.
7. **Injeção:** em campos, parâmetros e cabeçalhos do pedido e do login, envie marcação com script, fragmentos de consulta de banco e operadores de banco de documentos; compare condição verdadeira com falsa. Funcionou se o script voltar ativo numa página, surgir erro de banco novo, o login passar sem senha ou a resposta mudar conforme a condição (suspeito).
8. **Limite de tentativas:** trinta senhas erradas; depois repita declarando outro endereço de rede em cabeçalho de encaminhamento. Funcionou se nunca bloquear ou se a troca liberar.
9. **Página de obrigado:** abra a de um pedido não pago acrescentando "aprovado" ao endereço. Funcionou se aparecer ou for gravado o acesso.
10. **Aviso falso:** envie pagamento aprovado com assinatura inventada (e outro sem nenhuma) e consulte o pedido. Funcionou se virar pago.
11. **Aviso repetido:** reenvie três vezes um aviso válido capturado no modo de simulação. Funcionou se crédito, acesso, comissão ou mensagem somarem de novo. Se o original for recusado ou não tiver efeito, é "não testado".
12. **Registro alheio:** abra o seu pedido (controle) e troque o identificador pelo de outro usuário de teste. Funcionou se aparecerem dados dele.

Complementos manuais: reembolso e devolução simulados (o acesso deve sair); reembolso depois de gastar, trocar ou sacar o crédito (tudo deve sair, a diferença virar dívida e o próximo crédito ou saque descontá-la); aviso de aprovado reenviado depois do reembolso (não reabre); como interessado, alterar cada campo ligado ao prazo de liberação e pedir o saque (deve continuar preso); aviso com valor menor, moeda diferente ou produto barato; cupom vencido ou de outro produto; pagamento depois do vencimento; derrubar o processo entre o efeito e a confirmação da mensagem e reprocessar.

Mais complementos: duas devoluções parciais e uma contestação do mesmo pagamento (a soma não passa do recebido); reembolso alto por uma conta só (pede segunda aprovação); subir e descer de plano no meio do período, várias vezes, conferindo cobrança e crédito proporcional; mudar endereço ou moeda depois da cotação (imposto e frete recalculados); dividir o mesmo item em várias linhas (limite de quantidade vale para a soma).

## Alarmes falsos comuns
- Preço recebido e apenas exibido ou comparado, com o valor cobrado vindo do catálogo: seguro. Siga o dado até a cobrança.
- Pagamento por valor livre (doação, depósito de saldo): o valor é do cliente por desenho; exija mínimo, máximo e crédito igual ao valor confirmado.
- Tela consultando a situação do pedido só para mostrar: seguro se não decide nem grava.
- "Ler e gravar" protegido por bloqueio de linha, transação de isolamento suficiente ou atualização condicional: não há corrida.
- Aviso sem janela de horário quando o provedor não assina horário: aceitável com duplicidade por identificador e consulta à API.
- Chave pública do provedor no código da tela: é pública por desenho; a secreta não.
- Total zero por cupom de cortesia previsto na regra.

## Gravidade
- **Crítico:** obter produto ou dinheiro sem pagar, pagar menos à vontade ou duplicar valor. Ex.: preço do pedido aceito; aviso sem autenticação; página de retorno liberando; cartão gravado; cobrança repetida pela nova tentativa; corrida em cupom de 100% ou em saque; crédito ou troca que sobrevive ao reembolso; devoluções somadas acima do recebido.
- **Alto:** perda real com alguma condição. Ex.: senha fixa sem consulta nem conferência de valor; repetição que libera duas vezes; reembolso que não revoga; interessado que antecipa a liberação do dinheiro; cupom vencido aceito; corrida em cupom parcial; confirmação Pix sem `txid`.
- **Médio:** perda limitada ou operacional. Ex.: sucesso antes de gravar; processamento pesado dentro do receptor; códigos de cupom previsíveis sem limite; pagamento tardio sem regra; falta de conciliação.
- **Baixo:** higiene. Ex.: troca de segredo do aviso sem janela de transição; cancelamento apagado sem data; conversão de moeda sem data da taxa; falta de alerta para assinaturas inválidas.

Crédito, comissão, saque ou estorno em dobro elevam o achado de repetição para crítico.
