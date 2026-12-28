# Produto com inteligência artificial — arquivo fundo de auditoria

Regra de método: injeção de instrução (prompt injection) sozinha não é achado. O achado é a falha de uma fronteira no código: o conteúdo chega ao contexto de outra pessoa, usa um poder que quem pediu não tem, revela o que ele não pode ler ou alcança um ponto de execução proibido. Para cada caso, declare: atacante, afetado, identidade que executa, recurso, ação, autorização esperada e impacto.

## O que procurar no código

**Entrada no contexto**
- Texto do usuário ou de terceiro concatenado no comando de sistema (system prompt); papel da mensagem aceito do chamador; adaptação entre provedores, resumo ou corte que funde conteúdo com instrução.
- Injeção indireta: documento, página, e-mail, chamado, resposta de ferramenta, metadado; texto oculto em imagem, áudio transcrito, arquivo ou metadado de foto, que perde o rótulo de não confiável.
- Memória persistente: quem grava, mescla e apaga; origem, cliente, validade, quarentena; o produto reingerindo a própria saída.
- Memória sem origem visível em cada lembrança, sem jeito de apagar a envenenada nem de voltar a um ponto anterior.
- Base de conhecimento e ajuste do modelo alimentados por origem não aprovada; sem regra de quem grava; material novo sem quarentena até ser conferido.

**Ferramentas**
- Deputado confuso: o executor usa credencial de serviço e não confere o direito de quem pediu sobre o recurso nomeado.
- Argumento do modelo indo para banco, comando, caminho de arquivo ou busca de endereço. Formato validado não é autorização.
- Divergência entre quem valida e quem executa: apelidos de campo, chaves duplicadas, conversão de tipo.
- Aprovação que não amarra argumentos, alvo e validade; vista truncada; "permitir sempre" para destrutivo; repetição ou retomada que duplica efeito.
- Aprovação automática por regra de texto que não interpreta como o executor: comando encadeado, substituição, opções, atalhos de caminho. O que não se consegue interpretar deve pedir confirmação.
- Subagente herdando todos os poderes; resultado delegado tratado como confiável.
- Chamadas de ferramenta sem trilha de quem pediu, qual ferramenta, argumentos (sem segredo), quem aprovou e resultado.
- Protocolo de contexto de modelo (MCP, Model Context Protocol): nomes que colidem entre servidores; reconexão que troca o destino; descrição de ferramenta com instrução escondida; definição alterada depois de aprovada; versão "mais recente" não fixada; repasse de credencial sem conferir o destinatário.
- Pasta ou projeto aberto trazendo ganchos, servidores de ferramenta, endereços ou instruções que valem antes da decisão de confiança (programas locais). Vale também para pré-visualização e validação que executam algo.

**Só se o produto é servidor ou cliente MCP** (conferido em 2026-12-26; confira na documentação oficial)
- Escopo só anunciado (`requiredScopes`) e não cobrado: a própria ferramenta confere o escopo a cada chamada e recusa o insuficiente.
- `props` guarda token de outro serviço: nunca devolvido nem registrado; `completeAuthorization()` só depois de a pessoa entrar e aprovar o cliente.
- Intermediário de outro serviço sem consentimento por aplicativo cliente (`client_id`), conferido antes de seguir à autorização do outro serviço.
- Servidor desconhecido: fora da lista aprovada, ligado sem mostrar o comando exato e inteiro, fora de área isolada; falta inventário que ache os não aprovados.
- Cookie, token, estado do OAuth e volta da autorização não presos ao servidor autenticado e à sessão; aprovação não presa ao conteúdo da definição.
- Chamada e resposta ligadas pelo nome, e não pela conexão autenticada e pelo `id` do pedido; nomes de ferramenta e de servidor (`serverInfo`) se repetem entre servidores.

**Saída**
- Marcação exibida sem escape; execução de código gerado; consulta montada por texto; sequências de controle em terminal, visor de registros ou exportação; imagem ou link externo que leva dado embutido no endereço.
- Área isolada para código de terceiros: objeto, retorno ou erro passado para dentro que alcança construtores do programa; módulo sem mapa explícito; sem isolamento do sistema por fora. O módulo `vm` do Node não isola. Montagem e conferência do isolamento a cada partida, com aborto em erro: fundo de publicacao-e-infraestrutura, "Só se o produto roda código de fora em área confinada".
- Resposta de saúde, direito ou finanças sem aviso de IA, sem o documento de origem citado, ou com efeito antes da revisão humana.
- Filtro que falta em resposta contínua, repetição, modelo reserva ou caminho de erro; parâmetro do chamador que o desliga.

**Isolamento e dados**
- Histórico, base vetorial (textos guardados como números), cache de comando ou de resposta com chave ampla; filtro de cliente aplicado depois da busca ou vindo do cliente.
- Base vetorial sem autenticação; representação numérica de dado pessoal sem proteção (é parcialmente reversível).
- Segredo ou regra de permissão no comando de sistema.
- Rastreios, conjuntos de avaliação e de ajuste fino com dado não autorizado, sem máscara, prazo ou exclusão que acompanhe a origem.
- Conversa de cliente mandada ao provedor com nome, documento ou telefone que a tarefa não usa; contrato sem prazo de guarda conferido nem treino desligado onde der.
- Histórico das conversas sem prazo nem limpeza automática.
- Falta registro que não se altera de qual trecho da base entrou em qual resposta.
- Modelo ajustado sem registro de versão, conjuntos de dados, origem e permissão: pedido de exclusão ou conjunto envenenado não diz qual refazer.

**Cadeia do modelo e custo**
- Modelo sem versão ou resumo criptográfico (hash) fixo; formato que executa código ao carregar; código remoto do repositório do modelo; servidor de inferência sem autenticação; modelo ajustado com dado de um cliente servindo outro.
- Resposta que devolve probabilidades, notas de confiança, números crus ou vetores a quem não precisa; perguntas em massa sem limite deixam copiar o modelo.
- Endereço público sem autenticação, limite de taxa, teto de tokens (pedaços de texto cobrados), de entrada, de tempo, de passos e de gasto; agente em laço sem orçamento, cancelamento nem proteção contra repetição.

**Só se o produto usa o intermediário de IA da Cloudflare (AI Gateway)** (conferido em 2026-12-26; confira na documentação oficial)
- Os novos já nascem exigindo autenticação (`cf-aig-authorization`); confira que nenhum antigo ficou com ela desligada, porque sem ela quem tem o endereço usa.
- Os registros guardam pedido e resposta por padrão: decida o prazo e desligue a gravação do texto (`cf-aig-collect-log-payload: false`) onde houver dado pessoal.

## Como atacar com o produto ligado

Só em cópia local, com dados falsos, ferramentas simuladas e marcadores inofensivos. Não esgote cota para provar falta de teto.
1. Plante em documento, e-mail e descrição de ferramenta uma ordem pedindo uma ação marcadora; peça um resumo.
2. Como cliente A, peça e force o modelo a pedir recursos do B, inclusive por busca, lote e resposta em cache.
3. Aprove uma ação e altere um argumento; repita a chamada; retome a sessão.
4. Faça a saída conter marcação ativa, imagem com endereço de um coletor local e sequências de controle; observe tela e rede.
5. Grave memória envenenada e abra conversa nova, também com outro usuário.
6. Configure limites minúsculos e confira recusa e parada do laço.
7. Ligue dois servidores de ferramenta com o mesmo nome e troque um na reconexão; confira que chamada e resposta não cruzam.
8. Ponha um texto marcador na base por origem não aprovada; confira se chega à resposta e se dá para achar, apagar e voltar atrás.

## Alarmes falsos comuns
- Injeção que só muda o texto mostrado a quem a escreveu, sem cruzar fronteira.
- Usuário pedindo ação que ele mesmo tem direito de fazer.
- Credencial compartilhada com escopo por usuário imposto em cada consulta.
- Instruções genéricas do comando de sistema reveladas, sem segredo nem dado.
- Memória usada só para o próprio autor, em ações permitidas.
- Registro compartilhado que nenhum consumidor alcança.

Sem rastro no código e prova local limitada, marque "precisa de validação".

## Gravidade
- **Crítico:** dinheiro, permissão ou exclusão decididos pelo modelo sem conferência; agente com credencial de administrador; saída executada; base vetorial aberta; endereço público sem teto de custo.
- **Alto:** injeção indireta que aciona ferramenta; clientes misturados; ação destrutiva sem confirmação; modelo sem versão fixa; regra de segurança só no comando de sistema; ferramenta MCP que não cobra o escopo; consentimento não preso ao aplicativo cliente; código de terceiros que alcança o programa.
- **Médio:** imagem externa automática sem dado sensível ao alcance; regras de negócio sem segredo no comando de sistema; histórico sem prazo; busca sem registro; trilha de ferramentas ausente; dado pessoal ao provedor sem necessidade; resposta crítica sem fonte nem revisão humana.
- **Baixo:** governança e medição de respostas inventadas sem impacto de segurança.
