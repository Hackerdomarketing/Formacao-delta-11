# Limites de uso e custo — arquivo fundo de auditoria

Só é achado de disponibilidade quando há: entrada não confiável, custo desproporcional ou retido, ausência de limite efetivo e dano a outra pessoa, ao serviço compartilhado ou ao bolso do operador. Antes de dizer "sem limite", procure tetos no formato, na fila, no banco, na porta de entrada e por cliente.

## O que procurar no código

**Amplificação de processamento**
- Expressão regular com retrocesso catastrófico (ReDoS), inclusive construída com texto do usuário.
- Interpretação, validação recursiva, percurso de grafo ou expansão de modelo sem limite de profundidade e cardinalidade.
- Descompactação de arquivo, imagem, fonte, documento ou tabela de compressão sem teto **após** cada expansão.
- Pedido pequeno que gera varredura, junção, ordenação, agregação ou leque de chamadas; campos de expansão e filtros sem limite.
- Consultas flexíveis (GraphQL): contar apelidos, fragmentos, listas e várias operações num pedido; só profundidade não basta.
- Trabalho caro (criptografia, descompactação, chamada externa) antes da autenticação e do primeiro filtro.

**Acúmulo**
- Corpo ou arquivo lido inteiro na memória; sessões, inscrições, chaves de cache, rótulos de métricas ou tarefas pendentes crescendo com texto do usuário.
- Conexões, arquivos, cursores, temporizadores, processos e temporários não liberados em erro, cancelamento ou interpretação parcial.
- Trabalho que continua depois de o cliente desistir.
- Execução de código de terceiros sem limite de tempo, memória, processos, disco e saída, ou limite que reinicia na repetição; processos filhos sobrevivendo.

**Cotas**
- Contador por dimensão escolhida pelo atacante (endereço, cabeçalho, rota, maiúsculas, identificador de tarefa); contador em memória local; corrida entre ler e somar; reinício por reconexão ou troca de conta; estouro numérico.
- Endereço do cliente lido do primeiro valor do cabeçalho de encaminhamento, ou confiança em intermediários mais ampla que a real; origem alcançável direto, contornando a rede de entrega.
- Bloqueio só por conta alvo: terceiro tranca a vítima.
- Tarefas de baixa prioridade segurando trabalhadores ou conexões de banco dos outros; prioridade ou plano lidos de campo do pedido.
- Rota sem login nem limite de pedidos fora de uma lista escrita das rotas públicas de propósito.
- Porta de entrada da API que confere a credencial, com o serviço atrás aceitando pedido sem conferir de novo.
- Chave da API sem cota própria: uma chave de parceiro com defeito ou vazada consome o serviço de todos.
- Pedidos sem endereço de rede conhecido juntos numa chave "desconhecido" com o limite comum; use limite geral conservador para esse grupo e alerte.
- Sem teto de página e de total no servidor, ou volume lido não somado por pessoa entre lista, busca, exportação e perfil.
- Rotas equivalentes de leitura devolvendo campos diferentes: todas devolvem os mesmos campos mínimos.
- Cópia em massa de páginas, catálogo e preços por robô, sem detecção nem limite por visitante.
- Pagamento sem limite próprio de tentativas por usuário, endereço e cartão recusado, sem pontuação de fraude do provedor nem confirmação do comprador no banco (3DS).
- Cadastro, contato e captação sem desafio invisível conferido no servidor, aplicado só nos fluxos de risco para não derrubar a conversão.
- Desafio contra robô conferido sem checar ação, endereço esperado, prazo e uso único; falha ou silêncio do fornecedor precisa negar, em toda rota do mesmo efeito, e a prova precisa ter sido emitida para a mesma sessão ou conta que faz o pedido.
- Robô barrado só pelo nome do navegador (`User-Agent`), que qualquer um troca.
- Cota sem teto por plano, por dia e por mês, ou sem aviso ao cliente antes do corte.
- Produto que só atende alguns países sem bloquear os demais na borda; valide a parte legal antes, porque pode ser discriminação.

**Gasto**
- Chamada paga sem teto de unidades, tamanho de saída e valor, por pagador estável; repetições, chamadas filhas e trabalho desacoplado fora da conta.
- Inteligência artificial sem teto de unidades de texto de entrada e saída, histórico, lote e uso simultâneo; modelo arbitrário escolhido pelo pedido.
- Chave de serviço pago exposta.
- Retransmissor de chamadas ou armazenamento público servindo tráfego a estranhos.
- Sem alerta de orçamento e de anomalia; registros guardados para sempre; arquivos e cópias sem expiração.
- Reserva de cota fora da chave pagador, unidade e período; ajuste que aceita valor negativo; reserva não liberada no cancelamento.
- Alerta de gasto sem número: comece por avisar na hora o dia acima de 2 vezes a média e os 80% do orçamento previsto do mês (regra da casa).
- Sem painel do gasto do dia por conta de cliente, à vista do dono, para achar quem abusa antes do teto global cortar todos.
- Sem aviso próprio para o volume de dados que sai da nuvem: pega fatura-surpresa e cópia em massa feita por invasor.
- Retenção sem número: comece por 30 dias para registros (regra da casa), salvo obrigação legal que peça outro prazo.

**Falha e recuperação**
- Exceção, parada forçada, laço infinito ou ciclo de travas alcançável por entrada externa.
- Repetições sincronizadas sem teto; camadas que multiplicam tentativas; caminho reserva sem os limites do principal.
- Registro envenenado no início da fila ou da rotina de partida, causando reinício em laço; reinício sem espera crescente; recuperação que reconstrói o estado sem cota.
- Reinício sem orçamento total; gatilho gravado sem quarentena depois de um número fixo de falhas; sonda de saúde que não tolera o aquecimento.
- Chamada a serviço de fora sem disjuntor: depois de falhas seguidas, pare de chamar por um tempo, responda logo e teste aos poucos.
- Corte de carga contornável por rota alternativa ou parâmetro que foge do cache.
- Travas ou concessões sem prazo nem ordem.
- Trava segura durante chamada de fora, disco ou rede; condição não reconferida ao acordar; conflito sem espera, prendendo dois para sempre.

**Borda da interface**
- Sem limite de corpo; sem validação de formato; respostas de erro com pilha ou consulta; origem cruzada refletida ou `*` com credenciais; registros com credenciais; métodos desnecessários; documentação interativa ou descrição do esquema aberta em produção; versão antiga publicada sem os limites da nova.
- Método `TRACE` aceito, ou rota que aceita qualquer método (`app.all`) sem a conferência feita nos outros métodos.
- Proteção contra inundação (DDoS) e regras gerenciadas desligadas quando a plataforma oferece, sem desafio invisível nos picos.
- Limite só na borda ou só na aplicação: a borda corta volume, a aplicação corta por conta; os dois precisam existir.

**Só se o produto roda atrás de intermediário conhecido** (conferido em 2026-12-26; confira na documentação oficial)
- Vercel: endereço por `ipAddress()` de `@vercel/functions` ou por `x-real-ip`, que a própria plataforma grava.
- Cloudflare: `CF-Connecting-IP` só vale se a origem aceita conexões apenas da Cloudflare (Authenticated Origin Pulls ou Tunnel).
- Express: `trust proxy` com o número real de saltos, nunca `true`, que pega o valor forjável mais à esquerda.
- Sem intermediário: use o endereço da conexão e ignore `X-Forwarded-For`.

**Só se o produto usa GraphQL ou gRPC** (conferido em 2026-12-26; confira na documentação oficial)
- Peso por campo, somando diretivas, listas com tamanho vindo de variável e vários pedidos num envio; recuse acima do total antes de executar.
- Introspecção, sugestões de campo nos erros ("Did you mean"), console interativo, definição da federação e reflexão do gRPC abertos em produção; libere por ambiente ou usuário; confira em cada endereço e porta que serve a interface, não só no principal.
- Sugestões: Apollo Server 4 e 5 usa `hideSchemaDetailsFromClientErrors: true`; no 6 vale `validationOptions: { hideSuggestions: true }` do GraphQL.js 17.

**Só se o produto tem motor de busca com índice próprio**
- Campo do índice criado a partir de nome escolhido pelo usuário, ou índice sem teto fixo de campos: milhares de nomes derrubam a busca de todos.

**Só se o produto tem leitor próprio de protocolo de rede**
- Custo por conexão sem conta: abrir e cancelar fluxos, continuação de cabeçalho, atualização de tabelas e assinaturas a experimentar, com teto mesmo sem pedido completo.
- Serviço sem conexão (UDP) que responde mais do que recebeu antes de validar o endereço, sem cota de saída por usuário.

**Só se o produto executa código enviado por usuário**
- Trabalhador reutilizado sem, em toda saída (normal, prazo, cancelamento, queda, partida falha), encerrar o grupo de processos e esperar seu fim, fechar arquivos, revogar credenciais e apagar temporários antes de liberar.
- Contador que não olha compilação e chamadas ao programa hospedeiro; pilha e tabelas sem limite; sem limite do sistema operacional por execução.

## Como atacar com o produto ligado

Só em cópia local ou de teste, isolada, com teto de memória e processador e serviços pagos simulados. Aumente em poucos degraus e pare quando a falta de limite ficar visível; nunca teste de estresse em ambiente compartilhado ou produção.
1. Envie corpo, arquivo, lista e aninhamento logo abaixo, no teto e acima.
2. Envie arquivo comprimido pequeno com alta expansão moderada; meça memória e disco.
3. Contra cada expressão regular suspeita, texto repetitivo que quase casa, com 10, 20 e 30 caracteres; observe o salto de tempo.
4. Peça páginas enormes, negativas e sem parâmetro.
5. Trinta tentativas de entrar; repita trocando o cabeçalho de origem e a grafia do alvo.
6. Dispare pedidos paralelos na última unidade da cota; conte chamadas ao simulador.
7. Desconecte no meio; veja se o trabalho para.
8. Repita entradas malformadas e confira se conexões e arquivos abertos voltam ao patamar.
9. Faça a dependência falhar e conte tentativas totais.
10. Alterne lista, busca, exportação e perfil com a mesma conta: a soma lida precisa bloquear.
11. Mande o desafio contra robô sem prova, repetida, de outra ação e com o fornecedor fora do ar; chame a rota da API direto.
12. No pagamento simulado, tente vários cartões recusados seguidos: o limite próprio corta antes do provedor.
13. Chame cada rota sem credencial, direto no serviço e com métodos `TRACE` e incomuns.

## Alarmes falsos comuns
- Falta de limite de pedidos não basta: pode haver teto de tamanho, fila, restrição no banco ou porta de entrada.
- Trabalho que só consome o processo de quem pediu, no próprio aparelho, não é falha de serviço.
- Expressão regular em motor de tempo linear, ou com entrada curta e limitada, não trava.
- Teto pode estar na infraestrutura fora do repositório: marque "precisa confirmar" e diga qual teto verificar.
- Escala automática não é limite: pode apenas aumentar a fatura.
- Lista de tamanho fixo por natureza dispensa paginação.
- Esquema GraphQL ou gRPC descoberto só é achado se revelar algo protegido ou uma operação mal autorizada.

## Gravidade
- **Crítico:** um anônimo derruba o serviço de todos com pouco esforço, ou gera gasto sem teto. Ex.: serviço pago aberto; chave exposta; um pedido que trava o processo compartilhado e volta após reinício; disparo pago sem limite.
- **Alto:** dano compartilhado com condição (usuário autenticado, volume moderado). Ex.: sem limite em entrar, código, busca cara ou envio; endereço forjável zerando o limite; descompactação sem teto; lista sem paginação em tabela grande; erros que revelam segredos.
- **Médio:** degradação recuperável. Ex.: vazamento lento de conexões; repetição sem espera; bloqueio que permite trancar a vítima; falta de teto de corpo com outro limite acima; sem alerta de gasto.
- **Baixo:** higiene. Ex.: resposta de limite sem tempo de espera; retenção infinita de registros; recursos esquecidos ainda cobrados.

Pese esforço do atacante, alcance entre clientes, persistência e dificuldade de recuperar.
