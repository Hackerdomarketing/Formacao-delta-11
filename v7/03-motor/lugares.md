# Onde fica cada coisa na pasta do produto — a fonte da trava

> `ferramentas/montar-agentes.py` lê esta tabela e monta, a partir dela, o trecho "Onde você escreve e lê" de cada agente e o mapa da trava (`agentes/lugares.json`). Edite aqui; nunca nos agentes.

Como ler: `<X>` é a pasta da camada ou do pedido (`camada-3`, `pedido-12`); `<nome>` é o nome do agente; `<n>` é um número. A primeira linha que bate com o arquivo decide. **Escreve:** os nomes dos agentes; `o dono da linha` (só a própria); `todos`; `todos, só arquivo novo` (cria, nunca reescreve o de outro); `ninguém`; `os Construtores do território` (só nas pastas do seu território, em `.delta-11/regras/enderecos.txt`; arquivo fora de todo território é do BACK; sem esse arquivo, qualquer Construtor no código); `os Construtores sem territórios` (qualquer Construtor, só sem esse arquivo: o caminho pequeno, com um Construtor só, que escreve todo o código, testes e `esteira-comandos.txt` inclusive). **Lê:** `todos`, `todos menos ...` ou `só ...`. Quem só lê numa pasta (o `leitor-do-teste`) está na tabela dos agentes.

| lugar | o que é | escreve | lê |
|---|---|---|---|
| `.delta-11/luz.md` | a Luz do produto | atlas | todos menos revisor |
| `.delta-11/nome-do-produto.txt` | o nome curto do painel; mudá-lo não reabre a Camada 1 | atlas | todos |
| `.delta-11/luz/amostras/` | direções que o dono vê, cópias da base | atlas, pixel | todos menos revisor |
| `.delta-11/luz/emendas/` | o caderno de emendas da Luz: um arquivo por emenda, `<AAAA-MM-DD>-<nome-curto>.md` | atlas | todos menos revisor |
| `.delta-11/regras/enderecos.txt` | a pasta de cada território, uma por linha: `<nome> <pasta>/` | cronos, arquiteto | todos |
| `.delta-11/regras/` | as regras do produto (Camada 2) | cronos, arquiteto | todos menos revisor |
| `.delta-11/estado/` | o arquivo de estado de cada camada selada (`camada-<N>.md`) | documentador | todos menos revisor |
| `.delta-11/licoes.md` | as lições do produto | documentador | todos menos revisor, destruidor |
| `.delta-11/quadro/<X>/abertura.md` | o critério da camada e o decidido não fazer | cronos | todos menos revisor |
| `.delta-11/quadro/<X>/inimigos.md` | um inimigo de cada tipo (na Camada 3, também o componente mais crítico) | cronos | todos menos revisor |
| `.delta-11/quadro/<X>/plano-de-tarefas.md` | o plano de tarefas | cronos | todos menos revisor |
| `.delta-11/quadro/<X>/linhas/<nome>-<n>.md` | a linha de cada agente: bloqueios, revisão, aviso final e relato | o dono da linha | todos menos revisor, destruidor |
| `.delta-11/quadro/<X>/selo.md` | a decisão do Selador | selador | todos menos revisor, destruidor |
| `.delta-11/quadro/<X>/escolha.md` | a candidata do coração que o Selador escolheu (Camada 3), e por quê | selador | todos menos revisor, destruidor |
| `.delta-11/quadro/<X>/candidatas/` | as linhas das candidatas, trazidas das cópias pela esteira antes de apagá-las (`<cópia>-<nome>-<n>.md`) | ninguém | todos menos revisor, destruidor |
| `.delta-11/quadro/<X>/` | o quadro (`quadro.md`: briefs, quem faz, dependências, avisos, descobertas, devolvidos, substituídos) e `briefs/` | cronos | todos menos revisor, destruidor |
| `.delta-11/teste-guardado/` | o teste das Camadas 1 e 2, um arquivo por Destruidor (`<X>-destruidor-<n>.md`) | destruidor | só destruidor, selador |
| `.delta-11/leitor/` | o que o teste deixa o agente novo ler, numa pasta nova por teste (`<X>-<n>/`), e `atual.txt`, com o nome da pasta do teste em curso | selador | só selador |
| `.delta-11/cofre/` | os segredos entregues pelo dono (fora do git) | atlas | só back, atlas |
| `.delta-11/registro/impressao-aprovada/` | o time aprova o que a impressão digital acusou | atlas, cronos | todos |
| `.delta-11/registro/` | a história do projeto | todos, só arquivo novo | só documentador, atlas |
| `.delta-11/pausa.md` | o Pausar do dono: com `Situação: pausado`, só o ATLAS e o SCOUT (que mantém no ar o que já está) seguem, e cada um só põe em dia a própria linha (o CRONOS, o `quadro.md`); na volta, o ATLAS escreve `Situação: retomado` antes de chamar alguém (vale a última) | atlas | todos |
| `.delta-11/alarmes/` | o aviso que o alarme do produto deixa aqui (uma lei escreve) e, ao lado de cada um, `<aviso>.resolvido`, que o SCOUT escreve depois que a correção entrou e o erro sumiu; aviso reescrito depois dele volta a valer | scout | todos |
| `.delta-11/motor/modelos/testes-do-fruto.md` | o modelo dos testes (o Revisor usa a linha da camada dele) | ninguém | todos |
| `.delta-11/motor/modelos/linha.md` | o modelo da linha de cada agente | ninguém | todos |
| `.delta-11/pedidos-das-leis/` | o que uma lei pede ao ATLAS (fora o alarme) e `<pedido>.tratado`, que ele escreve ao encaminhar | atlas | todos |
| `.delta-11/laudo-de-seguranca/achados/<X>-inspetor-<n>.md` | os achados de segurança do INSPETOR, um arquivo por quadro auditado | inspetor | só atlas, cronos, inspetor, selador |
| `.delta-11/laudo-de-seguranca/achados/<X>-destruidor-<n>.md` | os achados de segurança do DESTRUIDOR, um arquivo por quadro auditado | destruidor | só atlas, cronos, destruidor, inspetor, selador |
| `.delta-11/laudo-de-seguranca/decisoes.md` | decisões do laudo | atlas, cronos | só atlas, cronos, inspetor, selador |
| `.delta-11/laudo-de-seguranca/` | o laudo de segurança, sigiloso (fora do git); só o programa que o monta escreve o resto | ninguém | só atlas, cronos, inspetor, selador |
| `.delta-11/motor/seguranca/fundos/` | os fundos das fichas de segurança, só para quem audita | ninguém | só inspetor, destruidor |
| `.delta-11/motor/` | os outros modelos (com os números), que contam como o produto é feito, e a versão instalada | ninguém | todos menos revisor |
| `.delta-11/tela-liberada.md` | até quando o dono liberou a tela | atlas | todos |
| `.delta-11/publicar-sem-github.md` | a liberação do dono | atlas | todos |
| `.delta-11/painel/` | o painel do dono, o "Centro de comando" (`painel.html`, que o instalador põe) e os cinco arquivos que ele lê (`kanban-data.js`, `pulsos-data.js`, `monitor-data.js`, `medidas-data.js`, com o gasto e o peso, e `seladas-data.js`, as camadas seladas), traduzidos do quadro e das medidas; só o motor escreve (o vigia de fora e o aviso de abertura), nenhum agente; fica fora do git | ninguém | todos |
| `.delta-11/pecas/` | as peças prontas preparadas para o produto: a lista (`preparadas.json`, que a esteira usa para recusar peça fora dela) e o manual da versão de cada uma (`manuais/`); só o programa de preparação, que o CRONOS roda, escreve; fica fora do git e vai para as cópias das candidatas | ninguém | todos |
| `.delta-11/esteira/` | o relato inteiro de cada entrega, o sinal de cada esteira que roda (`rodando/`) e as fotos das telas com a versão do código e os cliques de cada tarefa (`capturas/`); a esteira escreve, fica fora do git | ninguém | todos menos revisor |
| `.delta-11/experiencia/tarefas.md` | as tarefas de cada tela, com os cliques máximos, sem dizer como a tela é feita | pixel | todos |
| `.delta-11/experiencia/` | a Experiência do produto: o mapa dos cliques (`fluxo.md`) | pixel | todos menos revisor |
| `.delta-11/` | qualquer outro arquivo aqui | ninguém | todos menos revisor |
| `.claude/` | a configuração, os agentes, as travas e as cópias das candidatas (`worktrees/`) | ninguém | todos |
| `.codex/` | a configuração do Codex | ninguém | todos |
| `.agents/` | as skills do Codex | ninguém | todos |
| `CLAUDE.md` | a porta de entrada do produto (a do motor) | ninguém | todos |
| `AGENTS.md` | a porta de entrada neutra, para os outros programas de agentes (a do motor) | ninguém | todos |
| `CLAUDE.local.md` | instruções locais de outro sistema | ninguém | todos |
| `.mcp.json` | ferramentas de fora ligadas à pasta | ninguém | todos |
| `.worktreeinclude` | o que vai para as cópias das candidatas (do instalador) | ninguém | todos |
| `.env` | os segredos que a estrutura do cofre gera para o produto rodar aqui (fica fora do git; a caixa o lê para os testes) | back | só atlas |
| `.env.local` | os segredos locais do produto, como o `.env` (fica fora do git; a caixa o lê para os testes) | back | só atlas |
| `.env.example` | o modelo do `.env`: só os nomes das variáveis, sem os valores (vai ao git) | os Construtores do território, scout | todos |
| `.env.<X>` | os outros segredos do produto, como o `.env` (`.env.producao`, `.env.test`...; fora do git; a caixa os lê para os testes; 19/12) | back | só atlas |
| `.gitignore` | o que fica fora do git; as linhas do Delta-11 não saem | back, scout, os Construtores sem territórios | todos |
| `esteira` | o programa da esteira, do motor: um `sh` curto na raiz que chama o programa em Python, `.claude/hooks/delta-11/esteira.py` (o instalador põe e troca os dois; com defeito, é achado para o Delta-11); os comandos do produto ficam em `esteira-comandos.txt`, código do BACK (sem territórios, de qualquer Construtor) | ninguém | todos |
| `.git/` | o histórico do git (só a esteira e os ganchos mexem) | ninguém | todos menos revisor, destruidor |
| `.rascunho/` | os roteiros de ataque e de teste de quem confere, um arquivo novo por roteiro (fora do git; nada do produto os usa) | destruidor, inspetor, revisor, selador | todos |
| `referencias/estudos/` | os estudos feitos com o dono (skills de pesquisa) | atlas | todos menos revisor |
| `referencias/` | o que o dono solta para mostrar (prints, PDFs, planilhas); o ATLAS guarda o que o dono traz, a pedido dele | atlas | todos menos revisor |
| o código do produto | todo o resto da pasta | os Construtores do território, scout | todos |
