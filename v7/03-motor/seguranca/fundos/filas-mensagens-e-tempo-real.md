# Filas, mensagens e tempo real — arquivo fundo de auditoria

Para cada família de mensagem, desenhe: produtor → intermediário (broker) → consumidor → armazenamento. Em cada salto anote quem está autenticado, de onde vêm dono e objeto, o que é validado e qual efeito ocorre. Compare o caminho normal com repetição, rejeitadas, reprocessamento, migração e porta de entrada alternativa: a regra precisa sobreviver a todos.

## O que procurar no código

**Identidade do emissor**
- Aviso ou mensagem tratada como administrativa, retorno de provedor ou replicação só porque o corpo diz ser.
- Canal autenticado (certificado mútuo, credencial do intermediário), mas usuário ou cliente escolhido por campo que quem chama controla.
- Assinatura conferida sobre conteúdo convertido e remontado; ou há campo não assinado ao lado do assinado sendo usado.
- Interceptador de autenticação aplicado a chamadas simples e ausente em fluxos contínuos (streams), reflexão, verificação de saúde ou rota convertida.
- Aplicativos de mensagem conectados por vias não oficiais costumam mandar avisos sem assinatura: exija segredo longo no endereço, lista de origens e nenhuma ação sensível sem confirmar na fonte.

**Dono e escopo**
- Autorização feita pelo envelope (rota, cabeçalho) e ação feita pelo corpo, com cliente ou conta divergentes.
- Tópico, padrão com curinga, grupo de consumo, fila de resposta ou rota de rejeitadas montados com texto escolhido pelo cliente.
- Lote ou fluxo autorizado uma vez, com itens posteriores de outros objetos.
- Tarefa criada com permissão válida e executada depois da revogação, sem conferir de novo.
- Identificador de correlação previsível ou reaproveitado, permitindo que resposta, cancelamento ou confirmação de um satisfaça a espera de outro.
- Fila de rejeitadas, rastreamento e telas de operação com segredos ou dados de vários clientes acessíveis a quem tem menos confiança.
- Fila e rejeitadas sem cifra em repouso; ver fundo de `publicacao-e-infraestrutura`.

**Repetição, ordem e transação**
- Sem chave de duplicidade; chave conferida **depois** da mudança; chave que colide entre clientes ou operações; chave criada no consumo.
- Deduplicação do intermediário tratada como garantia: ela vale por janela curta e não cobre o seu banco nem serviços externos.
- Confirmação antes de gravar (perde o trabalho) ou gravação sem tratar confirmação perdida (duplica).
- Banco e publicação em passos separados em fluxo crítico.
- Evento antigo (cancelado, revogado) chegando depois e sobrescrevendo.
- Vários consumidores que juntos fazem uma transição e podem parar pela metade.

**Falha da fila**
- Sem limite de tentativas nem fila de rejeitadas; um registro ruim na frente trava partição, varredura de início ou migração.
- Exceção não tratada que derruba o processo compartilhado.
- Camadas que repetem em sequência (biblioteca, tratador, fila, supervisor) sem orçamento total.
- Encerramento do processo que mata trabalho em andamento; prazo de invisibilidade menor que o processamento.
- Tarefa agendada em várias cópias sem trava distribuída.
- Prazo de invisibilidade abaixo de 2 vezes o processamento mais lento (P99), ou mais tentativas que o teto de 3 a 5 antes das rejeitadas.
- Fila sem medida de tamanho e de idade da mensagem mais antiga, ou alerta de rejeitadas que não dispara já com a primeira (acima de 0).
- Rejeitadas sem caminho pronto de reprocessar por mensagem e por intervalo de tempo; reprocessamento correto: achar a causa, corrigir e reenviar em lotes pequenos, por roteiro escrito.
- Consumidor sem limite de mensagens em mãos (`prefetch`, `max_messages`): um pico esgota a memória e derruba os trabalhadores em laço.
- Mensagens do mesmo objeto, quando a ordem importa, sem ir para o mesmo grupo ou partição com um consumidor por vez.
- Evento não crítico sem prazo de validade: a fila cresce e, na volta, dispara avisos vencidos.
- Fila compartilhada sem cota por cliente de mensagens enfileiradas e de tarefas simultâneas.
- Trabalhador que chama serviço externo sem teto de chamadas por tempo somando todas as cópias.
- Chave de idempotência guardada sem resumo do pedido, resposta, situação e vencimento (24 horas a 7 dias): mesma chave com conteúdo diferente vira repetição.
- Registro de aviso já processado apagado antes de 7 a 30 dias, ou antes do fim do período de reenvio do provedor.

**Tempo real**
- Conexão aceita e autenticada só pela primeira mensagem, ou nunca.
- Envio global; entrada em sala sem conferir pertencimento; nome de sala previsível.
- Origem não conferida com sessão em cookie, ou aceita origem nula ou curinga: outro site usa a sessão da vítima (sequestro de canal entre sites).
- Retomada por identificador do último evento sem prender a posição ao mesmo usuário, cliente e filtro.
- Sem tamanho máximo, validação de formato, limite de mensagens e conexões; buffer por cliente sem teto; presença sem prazo.
- Credencial fixa de servidor de retransmissão de chamadas (TURN) no código da tela.
- Publicação conferida só pela entrada na sala: quem só pode ouvir manda mensagem para todos.
- Credencial que vence com o canal aberto sem fechar nem renovar pela mesma conexão.
- Abertura do canal com sessão em cookie sem token preso à sessão, além da conferência de origem.
- Subprotocolo (`Sec-WebSocket-Protocol`) aceito fora de lista fechada.
- Reconexão do aparelho sem espera crescente, variação aleatória e teto: depois de uma queda, todos voltam juntos.
- Sala, sessão, documento ou espaço de trabalho de vida longa aberto pelo nome sem autorizar; cliente conectado gravando estado que depois escolhe recurso ou define permissão.

**Aviso de saída**
- Endereço do usuário sem bloqueio de rede local, privada e de metadados da nuvem (falsificação de pedido pelo servidor, SSRF); validado só no cadastro; segue redirecionamento; resposta exibida inteira; segredo de assinatura único para todos; sem horário e identificador assinados.
- Destino aceito sem HTTPS ou fora de uma lista de portas permitidas.
- Assinatura com MD5 ou SHA-1, ou segredo curto: exija HMAC-SHA256 ou SHA-512 e segredo aleatório de 32 bytes ou mais.
- Segredo do cliente mostrado inteiro depois da criação; deve aparecer uma só vez.
- Programa que entrega roda com credencial da nuvem ou na mesma rede; deve ficar em rede separada, com o serviço de metadados exigindo senha de sessão (IMDSv2).
- Sem limite de entregas abertas por destino: um destino lento prende os trabalhadores e atrasa todos.
- Repetição sem calendário (por exemplo 1 min, 5 min, 30 min, 2 h, 5 h) por 24 a 72 horas.
- Esgotadas as tentativas, destino não marcado como falho, dono não avisado; falha por dias sem desativar o destino nem botão de reenviar evento.
- Domínio provado pelo cliente diferente do que recebe a entrega; trocar o destino deve pedir nova prova.
- Lista de endereços de rede de onde saem os avisos não publicada, obrigando o cliente a deixar o receptor aberto.
- Formato aberto de aviso assinado (Standard Webhooks, conferido em 26/12/2026; confira na documentação oficial): `webhook-id`, `webhook-timestamp` em segundos, `webhook-signature` = `v1,` + base64 do HMAC-SHA256 de `id.timestamp.corpo`; na troca de chave, assinaturas separadas por espaço; resposta 3xx conta como falha.
- Instrução ao cliente que recebe: conferir sobre o corpo cru, em tempo constante, recusar horário fora de tolerância curta (usamos 5 minutos; o padrão não fixa) e usar `webhook-id` contra duplicidade.

**Aviso de entrada**
- Recebimento de avisos na mesma porta da interface normal, sem endereço dedicado com limite de pedidos e recursos próprios.
- Teste e produção com o mesmo endereço de aviso ou o mesmo segredo no fornecedor: cada ambiente tem cadastro próprio (na Stripe, cada endpoint tem seu segredo `whsec_`; conferido em 26/12/2026, confira na documentação oficial).

**Só se o produto usa Supabase Realtime** (conferido em 26/12/2026; confira na documentação oficial)
- Canal privado exige três ajustes: regras de linha em `realtime.messages` comparando `realtime.topic()` com o cliente do usuário; canal com `config: { private: true }`; "Allow public access" desligado.

**Formato**
- Variante desconhecida, discriminador ausente ou valor zero caindo num padrão com mais poder; dois leitores que interpretam os mesmos bytes de formas diferentes (campo duplicado, envelope contra corpo).
- Número de ordem, índice, tamanho e estado recebidos na mensagem são conferidos contra o que este lado criou ou espera; ver fundo de `entradas-hostis`.

**Só se o produto tem protocolo próprio de conexão**
- Sem lista de tipos de mensagem e dos estados que aceitam cada um; comando que não confere a autenticação da própria conexão; erro, prazo, comandos em sequência, troca de protocolo ou retomada que não refazem o estado; o que não está na lista deve ser recusado.

**Só se o produto fala com equipamento industrial**
- Negar por padrão; autorizar cada função, faixa de endereços, unidade e modo; a ponte preserva quem chamou; recusar modo sem autenticação.

**Só se o produto é máquina replicada (cadeia de blocos)**
- Toda conferência antes de mudar estado ou votar; um só formato; mesmos limites na admissão e na execução; regras por versão; resultado sem depender de ordem de mapa, ponto flutuante, relógio ou plataforma.

## Como atacar com o produto ligado

Só em cópia local ou de teste, com dois usuários de teste; nunca em produção.
1. Publique a mesma mensagem cinco vezes, em paralelo. Conte efeitos no banco.
2. Copie uma mensagem legítima de A, troque o identificador do objeto pelo de B e injete. Depois troque o dono no corpo mantendo o envelope.
3. Envie aviso sem assinatura, com um byte alterado, com horário antigo e do ambiente errado.
4. Coloque uma mensagem malformada antes de uma válida. A válida deve sair; a ruim deve parar nas rejeitadas.
5. Mate o consumidor entre o efeito e a confirmação; reinicie.
6. Entregue "cancelado" antes de "criado" e depois o inverso.
7. Abra o canal sem sessão; com sessão de A, peça a sala de B e padrões com curinga; observe o que chega.
8. De uma página em outra origem local, abra o canal com o cookie de A.
9. Com o canal aberto, retire o papel de A; publique dado novo. Reconecte pedindo eventos antigos.
10. Cadastre como destino um endereço da própria máquina e um que redirecione para ela.
11. Mande a mesma amostra pequena a cada versão do formato e a cada linguagem: campo duplicado, ausente, desconhecido, no limite, repetido e fora de ordem; todos decidem igual.
12. Com sessão de leitor, publique na sala: recusado.
13. Abra o canal com credencial curta e espere o prazo: as mensagens param.
14. Derrube o servidor com muitos conectados: a volta é espalhada.
15. Enfileire milhares de tarefas como um cliente: os outros continuam sendo atendidos.
16. Mande um comando antes do login no protocolo próprio: recusado.

## Alarmes falsos comuns
- Falta de chave de idempotência numa operação naturalmente repetível (definir situação fixa, recalcular total do zero): não há dano. Confirme que não dispara envio nem cobrança.
- Autorização ou isolamento pode estar na configuração do intermediário, fora do repositório: registre como "precisa confirmar", com o fato exato que falta.
- Canal público de dado público dispensa autenticação.
- Canal autenticado por chave enviada explicitamente (não cookie) depende menos da origem.
- Formato validado não prova autoria, e ausência de validação não prova falha: siga o campo até a decisão e o efeito.
- Só há divergência de leitura se existirem dois leitores reais e um valor relevante diferente.

## Gravidade
- **Crítico:** forjar efeito sensível ou ler e alterar dado de outro cliente. Ex.: aviso sem conferência liberando algo; envio global de pedidos; canal sem autenticação com dados pessoais; repetição que cobra duas vezes; teste e produção na mesma fila; destino de aviso alcançando metadados da nuvem.
- **Alto:** dano com condição. Ex.: origem não conferida; segredo em claro na mensagem; sem fila de rejeitadas; sem limites no canal; revogação que não derruba o fluxo; banco e publicação separados em fluxo crítico.
- **Médio:** confiabilidade com impacto limitado. Ex.: repetição sem espera crescente; mensagem ruim que derruba um trabalhador; conexões mortas acumulando; prazo de invisibilidade curto.
- **Baixo:** higiene. Ex.: mensagem sem versão de formato; presença sem prazo; permissão ampla no intermediário sem exposição.
