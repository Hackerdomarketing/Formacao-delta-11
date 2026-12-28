# Controle de acesso — arquivo fundo de auditoria

## O que procurar no código

**Objeto sem dono na consulta** (referência direta insegura a objeto, insecure direct object reference). Sinal: busca, alteração ou exclusão só pelo identificador que veio do pedido. Falha porque "está logado" substitui "é dele". Onde se esconde: alterar e apagar, anexos, relatórios, rotas antigas, comandos, consumidores de fila. Para objeto alheio, o certo é responder "não encontrado".

**Função restrita aberta** (broken function level authorization). Sinal: rota administrativa com conferência só de login, ou papel testado apenas na interface. Página protegida com a rota de dados dela aberta.

**Atribuição em massa** (mass assignment). Sinal: corpo do pedido inteiro espalhado na gravação; lista de bloqueio em vez de lista permitida. Verifique nomes antigos, apelidos, objetos aninhados e linhas importadas.

**Leitura por campo.** Sinal: resposta que devolve o registro inteiro ou o objeto relacionado; parâmetros que pedem campos ou expansões. Compare as respostas irmãs (lista, detalhe, busca, erro, notificação).
- GraphQL: a conferência fica numa função da regra de negócio chamada por todo resolvedor que devolve o dado, inclusive `node(id:)`, entidades de federação e retorno de mutação; conferir só na raiz não basta.
- GraphQL: o carregador em lote (`DataLoader`) é criado de novo a cada pedido, ou leva o usuário na chave do cache (conferido em 2026-12-26; confira na documentação oficial).

**A conferência certa, não só a conferência.** Não basta a checagem de permissão existir: confira se é a checagem que a regra do negócio pede (papel, dono, estado, plano).

**Modelo de permissão.** Papel serve para funções dentro do cliente; atributo, para isolar e condicionar; relação, quando se compartilha com pessoas, grupos ou pastas herdadas. Sinal: compartilhamento feito com remendos, ou acesso herdado que não some ao sair do grupo. Acima de umas 20 combinações de papel e recurso, a função única tende a virar emaranhado: sinal para um motor de políticas externo.

**Autoridade vinda do pedido.** Sinal: dono, cliente, papel ou "já aprovado" lidos do corpo, cabeçalho, parâmetro ou armazenamento do aparelho. Cabeçalho "preenchido pelo intermediário": ache quem o preenche e se o cliente consegue enviá-lo antes.
- Identidade vinda de outro serviço interno não vale só por ter vindo de dentro: quem recebe confere a prova passada por quem autenticou.

**Controle ausente ou desigual.** Liste os controles que cada entrada deveria ter antes de ler o código. Compare irmãos: métodos, tipos de mensagem, versões, portas, chamadas internas, lote, exportação, importação. O método criado depois costuma ficar de fora. Grupo de rotas registrado antes da camada de autenticação, ou rota coringa, fica aberto. Lista de caminhos públicos comparada por prefixo ou sufixo deixa passar `..`, barra codificada, maiúsculas e barra final; a regra deve usar o mesmo caminho normalizado que o roteador usa.
- Versão velha da interface sem data de fim: procure a data por versão e confirme que a desligada deixou de responder.

**Instalação e primeiro administrador.** Sinal: "já está configurado?" lido num passo e a conta criada em outro; rota de instalação que continua aberta depois da primeira conta, ou que reinício, clone ou restauração reabrem.

**Fluxo em etapas.** Sinal: cadastro, aprovação, matrícula ou entrega cuja etapa vem do aparelho, sem transições permitidas guardadas no servidor. Procure: pular, voltar, estado inválido, repetir fluxo concluído, etapa 2 de 3 falhar e a 1 ficar feita.

**Prévia e rascunho.** A ficha de prévia abre um item só, com prazo. Rascunho não aparece em busca, listagem da interface, RSS, mapa do site nem relacionados, e nunca vai para cache público.

**Convite, indicação e transferência.** Destinatário e papel vêm do convite guardado, com prazo; o convite é consumido na mesma gravação que concede; autoindicação (mesma pessoa, conta ou pagamento) é recusada.

**Chave de funcionalidade como permissão.** Sinal: a mesma chave esconde o botão, mas a rota não confere nada; lista completa de chaves enviada ao aparelho (revela o que não foi lançado); padrão ligado em fluxo de risco; serviço de chaves fora do ar libera; grupo "interno" definido por domínio de e-mail não verificado. Marcadores de modo (desenvolvimento, depuração) que abrem atalhos: descubra o valor quando a variável está vazia.
- Mudança de chave sem registro de autor, valor antes e depois e hora, também quando a chave é variável de ambiente.
- Valores de chave iguais entre desenvolvimento e produção; em produto com vários clientes, chave, configuração, integrações e marca sem o cliente, inclusive no cache.
- Dependência entre chaves não anotada: teste a combinação proibida (A ligada com B desligada).
- Teste A/B em caixa de consentimento, texto de cobrança recorrente, botão de cancelar ou preço exibido diferente do cobrado: achado.

**Painel administrativo.** Sem segundo fator; mesmo cookie do aplicativo comum (injeção no aplicativo vira poder administrativo); administrador de um cliente alcançando outro; personificação sem registro, prazo ou restrição de escrita; registro que a própria aplicação consegue apagar; exportação sem limite; conta administrativa dividida entre pessoas.
- Personificação: cada ação grava o ator real e em nome de quem, em tabela separada, com alerta a cada uso e revisão periódica por administrador superior.
- Ação em massa: além de confirmar e autenticar de novo, digitar o nome do recurso ou a quantidade; acima de limite decidido pelo dono, segundo administrador aprova.
- Tarefa de fundo disparada pelo painel grava quem pediu, o que fez e o resultado; senão aparece como feita "pelo sistema".
- Acesso de pessoa à produção: pedido na hora, com prazo, motivo e registro; nenhuma chave permanente no computador de alguém.

**Registro de acesso.** Ação sensível grava permitidas e negadas: quem, ação, objeto, cliente, decisão, versão da regra e hora, sem dado pessoal. Leitura também entra: abrir ficha de cliente, buscar por CPF ou e-mail e exportar, com motivo.
- Trilha inalterável: no banco, `revoke update, delete, truncate` na tabela de auditoria para todos os papéis da aplicação, inclusive o de serviço; só `insert`.
- Cada linha guarda o resumo da anterior, para troca no meio aparecer; cópia periódica em armazenamento com trava de tempo que nem o administrador apaga.

**Ciclo de vida do poder** (cruza arquivos). Mapeie onde o poder é criado, usado, encerrado, copiado (sessão, token, cache, inscrição, tarefa agendada, configuração replicada) e quais caminhos dão o mesmo resultado (renovação, troca de código, retomada após segundo fator, outro tipo de credencial). Falha: um fluxo encerra e outro ainda aceita. Verifique:
- convite ou transferência aceitos depois que o emissor perdeu o poder, ou com papel vindo do pedido;
- rebaixamento, cancelamento ou pagamento falho que não encerra todas as cópias do direito;
- aprovação que não fica presa ao conteúdo aprovado, permite aprovar o próprio pedido ou é reutilizada;
- restauração que devolve permissão revogada;
- nome reutilizado (conta, espaço) herdando vínculos do antecessor;
- tarefa agendada ou fila sem usuário definido: de onde vem a autoridade?
- contagem de limite ou uso único feita como "ler e depois gravar" (duas chamadas simultâneas passam);
- alcance que cresce: compare token, chave, extensão ou conexão antes e depois de delegar, renovar, trocar de papel ou ler do cache; o novo nunca passa do antigo nem do poder atual.

**Prazo e relógio.** Hora guardada em UTC e lida do relógio do servidor; regra escrita dizendo se o limite inclui o instante final. Peças com fuso ou relógio diferentes conferem o mesmo prazo.

**Meio da migração.** Enquanto dado antigo e novo convivem, a permissão vale nos dois formatos, e registro sem o campo novo de dono é negado.

**Falha aberta.** Todo bloco de tratamento de erro, valor padrão e retorno antecipado numa decisão de segurança: o que o chamador recebe?

**Estado que sobrevive ao pedido.** Variável global, conexão reaproveitada ou contexto assíncrono guardando usuário de um pedido para o próximo.

**Forma conferida diferente da forma usada.** Comparação antes de decodificar, normalizar ou mudar maiúsculas.

### Só se o produto tem servidor de frente (proxy)
- Envoy: `headers_with_underscores_action` é `ALLOW` quando não configurado, e o serviço de trás pode ler `x_user` como `x-user`; peça `REJECT_REQUEST` ou `DROP_HEADER` (conferido em 2026-12-26; confira na documentação oficial).
- Regra geral: a limpeza do cabeçalho de identidade cobre todos os nomes que o serviço de trás trata como iguais.

### Só se o produto usa Cloudflare
- `CF-Connecting-IP`, `CF-IPCountry` e `Cf-Access-Jwt-Assertion` só valem vindos da borda; a origem fica fechada ao acesso direto (túnel ou mTLS) (conferido em 2026-12-26; confira na documentação oficial).
- `Cf-Access-Jwt-Assertion`: a origem confere a assinatura com a chave pública da conta e o `aud` da aplicação; assinatura sozinha não basta.
- Um Worker na mesma zona pode mudar `CF-Connecting-IP`: não trate esse cabeçalho como credencial.
- Política do Access: procure `bypass` (sem login e sem registro), `everyone`, domínio de e-mail largo, código por e-mail sozinho e `any_valid_service_token` ("Any Access Service Token"); Include soma (OU), Require exige (E) (conferido em 2026-12-26; confira na documentação oficial).
- Workers: qualquer Worker da mesma conta pode se ligar a um `entrypoint` nomeado e chamar seus métodos públicos; cada método confere quem chama (conferido em 2026-12-26; confira na documentação oficial).

### Só se o produto usa Superset
- `AUTH_ROLE_PUBLIC` e `PUBLIC_ROLE_LIKE` dão permissão a quem não entrou; `AUTH_USER_REGISTRATION` abre cadastro com o papel de `AUTH_USER_REGISTRATION_ROLE`: confira os dois papéis (conferido em 2026-12-26; confira na documentação oficial).
- Procure também `GUEST_ROLE_NAME` igual ao papel público e `VIEWER_PROMISCUOUS_MODE` ligado.

## Como atacar com o produto ligado
Só em cópia local, com usuários e dados de teste.
1. Crie dois usuários comuns em clientes distintos, um gestor e um administrador.
2. Como administrador, grave todos os pedidos de cada ação.
3. Repita cada um com a sessão do usuário comum e sem sessão.
4. Como A, troque identificadores pelos de B em ler, alterar, apagar, anexar, exportar e lote; inclua lote misturando itens próprios e alheios.
5. Acrescente `papel`, `dono`, `preco` e campos vistos nas respostas ao corpo das gravações.
6. Desligue a chave de funcionalidade e chame a rota; altere a chave no aparelho e tente de novo.
7. Varie método, versão, maiúsculas e barras do caminho.
8. Abra duas sessões, revogue o poder numa e continue na outra, inclusive conexões permanentes e tarefas já enfileiradas.
9. Envie ao mesmo tempo duas chamadas de uso único.
10. GraphQL: peça o objeto de B por dentro de um objeto de A e por `node(id:)`.
11. Mande dois pedidos simultâneos de primeiro administrador (só um cria); chame a rota depois de configurado, e depois de reiniciar ou restaurar: recusada.
12. Em cada fluxo em etapas, chame a última direto, repita a concluída e derrube o serviço no meio: recusado, sem efeito dobrado, desfeito ou retomável.
13. Com a prévia do item 1, peça o item 2; sem login, procure o rascunho em busca, interface, RSS e mapa do site; abra a prévia e peça o endereço público.
14. Aceite o mesmo convite duas vezes ao mesmo tempo (só um vale) e indique a si mesmo (recusado).
15. Rebaixe a pessoa e renove o token: o alcance diminui; nomeie a operação que o crescimento permitiria.
16. Com relógio fixo, teste um segundo antes, o instante e um segundo depois do vencimento, a virada da janela de limite e o relógio adiantado.
17. Mande `%2F`, `%2e%2e/`, barra repetida, ponto final, cabeçalho e parâmetro duas vezes; siga se autorização e roteador chegam ao mesmo objeto.
18. Com a credencial da aplicação, tente alterar e apagar uma linha da auditoria: recusado. Provoque uma negação e procure-a no registro.
19. Ação em massa sem o texto digitado, com quantidade diferente ou acima do limite sem segunda aprovação: não executa.
20. Mude uma chave em desenvolvimento (produção igual) e a do cliente A (B igual); as duas mudanças aparecem no registro.

## Alarmes falsos comuns
- Rota pública por intenção: confirme que não lê nem muda dado protegido.
- Conferência feita em camada anterior ou no próprio banco: cite a linha que a aplica a este caminho; se aplica, não é achado.
- Identificador difícil de adivinhar em link de compartilhamento desenhado assim, com escopo e validade: não é falha.
- Chave de funcionalidade lida no aparelho apenas para exibir, com rota protegida.
- Segunda camada ausente quando outra garante o mesmo.
- Regra que depende de infraestrutura fora do repositório: marque "precisa validar" e diga qual fato falta.
- Separar `AdminEntrypoint` de `UserEntrypoint` num Worker só organiza; não é cerca contra outro Worker da conta.

Só reporte com: quem alcança o caminho, controle ausente, onde o irmão o tem e o que acontece.

## Gravidade
- **Crítico:** ler ou alterar dado de outro; usuário comum executa ação administrativa; usuário se promove; recurso pago ou permissão decidida só no aparelho; estranho vira primeiro administrador.
- **Alto:** painel sem segundo fator; personificação sem registro ou prazo; poder revogado que continua valendo; exportação ou ação em massa sem limite nem confirmação; resolvedor aninhado sem conferência; etapa de cobrança ou aprovação pulável.
- **Médio:** decisão espalhada sem função central; ausência de testes da matriz; decisões de acesso sem registro; um administrador acumula executar e aprovar; trilha de auditoria alterável pela aplicação; rascunho visível antes da hora.
- **Baixo:** papéis duplicados por cliente; falta de procedimento de acesso de emergência; chave de funcionalidade esquecida no código; dependência entre chaves não anotada.
