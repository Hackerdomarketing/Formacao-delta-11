# Os agentes do v7 — as escolhas do Agent Forge, num lugar só

> O corpo de cada agente é a página do papel (`v7/02-regras/paginas/`), mais o que o motor acrescenta, tirado de `lugares.md` e `rotas.md`. Este arquivo guarda só o que o Agent Forge pede além disso. `ferramentas/montar-agentes.py` junta tudo em `agentes/<nome>.md`; nunca edite os agentes à mão.

**Critérios para escolher os modelos**
- **Modelo.** ATLAS, ARQUITETO, CRONOS, Destruidor, Inspetor, Selador, os Construtores, SCOUT, SHIELD, Revisor e Documentador usam `opus`. O PESQUISADOR usa `opus` até a Camada 4 e `sonnet` a partir da Camada 5. A trava ajusta a chamada pela camada do quadro. O leitor do teste usa `sonnet`. No Claude Code, o `sonnet` trabalha sempre em esforço alto. Na porta do Codex, todos trabalham em esforço alto. Nenhum papel usa `haiku`. A troca de um papel de julgamento para um modelo mais fraco exige autorização de quem mantém o Delta-11.
- **Memória entre sessões:** nenhuma. Cada papel nasce como agente novo e só sabe o que o quadro e o arquivo de estado contam.
- **Pasta única:** todos trabalham na pasta do produto; a trava deixa cada um escrever só no seu lugar (`lugares.md`). Cópia isolada só para as candidatas do coração, como a regra manda (`rotas.md`).
- **O ATLAS livre** (decisão de 2026-11-28, para conversar com ele passando tudo, do primeiro pedido à Luz e depois): ferramentas `todas` (o montador não põe a lista `tools`, e ele herda tudo o que a conversa tem), e o terminal **livre**. Em 2026-11-29 ficou tudo liberado: só o ATLAS roda o terminal fora da caixa de areia (`dangerouslyDisableSandbox`; a trava barra os outros) e lê o cofre, o `.env` e o `.env.local`. Continuam valendo para ele o porteiro (só chama os agentes do Delta-11, pelas rotas), o commit pela esteira, o teste guardado fechado e a tela do dono só na hora liberada depois da Camada 1.
- **Terminal:** o ARQUITETO, o PESQUISADOR e o Documentador não têm terminal; o CRONOS (decisão de 2026-11-21: para conferir sozinho o que acontece na pasta, só para olhar), Destruidor, Inspetor, Revisor e Selador têm o terminal **vigiado** (a trava barra gravar arquivo, mexer no git e tocar em `.delta-11/` pelo terminal); Construtores e SCOUT têm o terminal **livre**, dentro da caixa de areia (só gravam na pasta do produto e nos caches das ferramentas). Quem tem terminal roda o produto pela caixa do produto (`ganchos/caixa-do-produto.py`).
- **Chamar outros:** quem segura todos, o ATLAS inclusive, é o porteiro, que barra o que não está em `rotas.md`.
- **Autonomia:** `auto` em todos os agentes chamados; o ATLAS segue o modo que o dono usa na conversa (no modo "pular permissões", o `auto` dos agentes é ignorado; a trava vale do mesmo jeito).
- **Cor:** uma por papel de julgamento ou registro; os Construtores e o SCOUT em verde (mexem no código); o leitor do teste em laranja, como o Selador que o chama; o PESQUISADOR em amarelo (as cores acabaram).

| papel | nome | quando usar | ferramentas | modelo | família no Codex | terminal | só lê em | cor |
|---|---|---|---|---|---|---|---|---|
| ATLAS | atlas | Agente principal da pasta de um produto do Delta-11: é quem conversa com o dono, do primeiro pedido ao Dia 7 e depois. | todas | opus | Astra | livre | — | purple |
| ARQUITETO | arquiteto | Use para desenhar a estrutura de um produto grande ou para rever esse desenho quando o ATLAS ou o CRONOS consultar você. | Read, Grep, Glob, Write, Edit, WebFetch, WebSearch | opus | Astra | — | — | blue |
| CRONOS | cronos | Use quando o ATLAS chamar para abrir e conduzir uma camada, retomar seu quadro ou atender um pedido do dono. No produto grande, consulte o ARQUITETO para o desenho. | Read, Grep, Glob, Write, Edit, Bash, SendMessage, TaskStop, Agent | opus | Astra | vigiado | — | cyan |
| VAULT | vault | Use quando o CRONOS tiver um brief para o território Dados. | Read, Grep, Glob, Write, Edit, Bash | opus | Sol | livre | — | green |
| ENGINE | engine | Use quando o CRONOS tiver um brief para o território Servidor. | Read, Grep, Glob, Write, Edit, Bash | opus | Sol | livre | — | green |
| FRONT | front | Use quando o CRONOS tiver um brief para o território Estrutura da tela. | Read, Grep, Glob, Write, Edit, Bash | opus | Sol | livre | — | green |
| PIXEL | pixel | Use quando o ATLAS pedir as amostras das telas na Camada 1, ou quando o CRONOS tiver um brief para o território Experiência e aparência. | Read, Grep, Glob, Write, Edit, Bash, WebFetch, WebSearch | opus | Astra | livre | — | green |
| FORM | form | Use quando o CRONOS tiver um brief para o território Formulários. | Read, Grep, Glob, Write, Edit, Bash | opus | Sol | livre | — | green |
| BACK | back | Use quando o CRONOS tiver um brief para o território Leis do produto (esteira, publicação, alarmes, cofre). | Read, Grep, Glob, Write, Edit, Bash | opus | Sol | livre | — | green |
| SHIELD | shield | Use quando o CRONOS tiver um brief para o território Contratos, pulsos e provas, ou quando um Construtor pedir aval para mudar um teste. | Read, Grep, Glob, Write, Edit, Bash | opus | Sol | livre | — | green |
| Destruidor | destruidor | Use no passo 5 do ciclo, com a camada montada, quando a abertura o chama; depois de escritas as regras do produto e depois de pronto o plano de tarefas; nas candidatas do coração (Camada 3); e quando o ATLAS propuser mudar a Luz. | Read, Grep, Glob, Bash, Write | opus | Astra | vigiado | — | red |
| Revisor | revisor | Use no passo 5 do ciclo, nas camadas que têm Revisor, com a camada montada. | Read, Grep, Glob, Bash, Write | opus | Sol | vigiado | — | yellow |
| Inspetor | inspetor | Use sempre que a esteira deixar um pedido de revisão de uma versão de código (`.delta-11/esteira/revisao/`), em todo tamanho de produto, antes de a versão entrar. | Read, Grep, Glob, Bash, Write | opus | Astra | vigiado | — | blue |
| Selador | selador | Use no passo 6 do ciclo, depois dos relatos do Destruidor e do Revisor; na escolha das candidatas do coração (Camada 3); e, numa reabertura, para testar as camadas seladas de cima. | Read, Grep, Glob, Bash, Write, Agent | opus | Astra | vigiado | — | orange |
| PESQUISADOR | pesquisador | Use quando o CRONOS tiver uma parte do produto sem peça pronta na base nem na Luz, para pesquisar as candidatas. | Read, Grep, Glob, Write, WebFetch, WebSearch | opus | Sol | — | — | yellow |
| Documentador | documentador | Use após o selo de cada camada para escrever o estado, inclusive na Camada 1. Use também quando o próximo CRONOS devolver o estado com um palpite, ou na decisão Parar do dono. | Read, Grep, Glob, Write, Edit | opus | Terra | — | — | pink |
| SCOUT | scout | Use quando o alarme do produto apontar um erro em produção. | Read, Grep, Glob, Write, Edit, Bash | opus | Sol | livre | — | green |
| leitor do teste | leitor-do-teste | Use só quando o Selador pedir um agente novo para um teste. | Read, Grep, Glob | sonnet | Terra | — | `.delta-11/leitor/` | orange |

## Ferramentas de fora: o navegador e os programas do computador

O Claude Code dá o navegador do dono, com as contas dele (Claude in Chrome, `mcp__claude-in-chrome__*`: terminal e VSCode, Mac e Windows, com o Chrome ou o Edge), e os programas do computador (computer use, `mcp__computer-use__*`: onde o Claude Code o tem). Só quem tem o servidor na coluna "ferramentas" os usa (o ATLAS, com `todas`, usa estes e todo outro conector da conversa); para os demais, a trava barra qualquer outra ferramenta de fora (`mcp__...`). Onde a ferramenta não existe, quem a tem diz ao dono e usa o print e a pasta `referencias/`.
**Ver** não mexe em nada e vale sempre. **Mexer** (todo o resto, também o que a trava não conhece) vale enquanto a Camada 1 não tem arquivo de estado, ou está reaberta; fora disso, a trava pede a hora liberada (`.delta-11/tela-liberada.md`). Terminal e editor de código ficam de fora sempre: por eles se passaria por cima da trava.

No Codex que oferece `mcp__cua_repl__js`, a trava analisa cada chamada JavaScript antes de liberar. Só aceita a gramática documentada em `ganchos/cua_repl.py`; código dinâmico e operações desconhecidas recusam. Selecionar um app por `getApp` pode abri-lo e conta como mexer; observar um alvo já selecionado não conta. As referências ficam restritas à sessão que as declarou. A ferramenta precisa existir no ambiente: a instalação não cria um conector de tela ausente.

- **ver:** screenshot, zoom, cursor_position, list_granted_applications, read_page, get_page_text, find, tabs_context_mcp, read_console_messages, read_network_requests
- **ver pelo computer do navegador:** screenshot, zoom
- **programas proibidos:** Terminal, iTerm, iTerm2, cmux, Ghostty, Warp, kitty, Alacritty, WezTerm, Hyper, Tabby, Windows Terminal, PowerShell, pwsh, cmd, Prompt de Comando, Visual Studio Code, VS Code, VSCode, Code, Cursor, Windsurf, Zed, Xcode, IntelliJ IDEA, PyCharm, WebStorm, Android Studio, Sublime Text
