<div align="center">

<img src="docs/banner-en.jpg" alt="Formação Delta-11. One mission. Eleven agents. An unfair advantage. A special-forces operative in tactical goggles above a squad advancing through a burning street, with a glowing red Delta triangle." width="100%">

# Formação Δ-11
<a name="english"></a>

**An AI software team for people who don't code. You describe the product, pick its look from working prototypes, and 11 Claude Code agents build it layer by layer. Each agent works under a lock that limits what it can touch.**

[![Version](https://img.shields.io/badge/version-7.1.23-6f42c1)](CHANGELOG.md)
[![Runs on](https://img.shields.io/badge/runs%20on-macOS%20%7C%20Windows%20%7C%20Linux-black)](#requirements)
[![Built for](https://img.shields.io/badge/built%20for-Claude%20Code-d97757)](https://code.claude.com/docs)
[![License](https://img.shields.io/badge/license-use%2C%20no%20resale-blue)](LICENSE)

[Leia em português (Brasil)](#pt-br)

</div>

---

Most people who try to build software with AI get stuck in the same place. The first screens come out fast. Then one fix breaks something else, the agent rewrites what already worked, says "done" without testing, and nobody can tell what state the project is in.

The Delta-11 turns that one-assistant chat into a team with rules. You talk to just one agent, **ATLAS**, in plain language. ATLAS writes the product brief with you, gets you **3 to 5 working prototypes** to choose from, and directs the other 10 agents through **7 sealed layers**, from the first conversation to the product running on its own.

**Quick start** (Mac, with [the requirements](#requirements) installed; on Windows, follow the [Windows guide](v7/03-motor/GUIA-DO-WINDOWS.md)):

```bash
git clone https://github.com/Hackerdomarketing/Formacao-delta-11.git ~/Documents/VSCODE/Formacao-delta-11
bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh ~/projetos/my-product
cd ~/projetos/my-product && claude
```

## What changes compared to Claude Code alone

<img src="docs/comparacao-en.jpg" alt="“Build my sales app.” Left, Claude Code alone: fixes one thing, breaks another; rewrites what already worked; no one knows where it stands; says “done”. Right, Claude Code + Delta-11: 1 Luz, the product brief; 2 3–5 working prototypes; 3 tested pipeline; 4 independent seal. Sealed before it ships. 11 agents, 7 sealed layers, 17 rounds of live rehearsals." width="100%">

| | Claude Code alone | Claude Code + Delta-11 |
|---|:---:|:---:|
| You choose the look from 3–5 clickable prototypes built from the product's real parts | ❌ | ✅ |
| Each agent can write only in its own area, enforced by a lock (not just asked in the prompt) | ❌ | ✅ |
| Code enters the product only through an automatic pipeline that runs the tests | ❌ | ✅ |
| Loosening or deleting a test is refused unless the test owner signs off | ❌ | ✅ |
| Every stage is sealed by an independent checker before the next one opens | ❌ | ✅ |
| Owner dashboard showing who is working and where the product stands | ❌ | ✅ |

## How it works

1. **You talk to ATLAS.** Paste or drag a screenshot into the chat, drop files in the product's `referencias/` folder, or ask for research. With the browser connected (`/chrome` in the terminal, `@browser` in VS Code), ATLAS opens and looks at websites with you.
2. **ATLAS writes the "Luz"** with you: a document of up to 4 pages saying who the product is for, what it does and how decisions get made. Every later stage is checked against it.
3. **PIXEL builds 3 to 5 working prototypes** of the screens and ATLAS opens them in your browser. You choose by looking and ask for changes on the spot. The one you approve becomes the start of the product and is never rebuilt from scratch.
4. **CRONOS runs each layer.** It writes the tasks and calls the builders (FRONT, ENGINE, VAULT, FORM, BACK, SHIELD). Then the Destroyer attacks the result, the Reviewer and the Inspector check it, and the Sealer decides SEALED or BLOCKED. A layer only opens after the previous one is sealed.

<img src="docs/camadas-en.jpg" alt="The mission: 7 sealed layers. Seven red territory circles drawn over a city at night, one inside the other, watched by “You + ATLAS”: 1 Light is the outer circle, then 2 Rules, 3 Heart (prototypes, MVP), 4 Rhythm, 5 Expansion, 6 Awareness, and 7 Center at the core, “running on its own”. Each layer opens only after the previous one is sealed." width="100%">

| Layer | What must be alive before it is sealed |
|---|---|
| 1 · Light | Who it's for, what it's for, how to decide, and what it looks like |
| 2 · Rules | The product's rules, the screen flow and the structure that separates its parts |
| 3 · Heart | The prototypes become the MVP: competing candidate versions are built, the best one is chosen, and its main flow delivers the promised result end to end |
| 4 · Rhythm | The cycles that keep it running without maintenance, plus an alert when something drifts |
| 5 · Expansion | The rest of the features, built on top of the heart |
| 6 · Awareness | Who can do what, and improvements driven by real usage data |
| 7 · Center | Automation switched on |

**Only ATLAS talks to you.** Every other agent reports to it, and ATLAS fixes what it can on its own before asking you anything.

<details>
<summary><b>The team: 11 agents and the checkers</b></summary>

| Agent | What it does |
|---|---|
| ATLAS | Talks to you from the first request to layer 7 and keeps the Luz |
| ARQUITETO | Designs the structure of a large product |
| CRONOS | Opens and runs each layer, splits the work, keeps the board |
| PIXEL | Prototypes in layer 1, then experience and appearance |
| FRONT | Screen structure |
| FORM | Forms |
| ENGINE | Server |
| VAULT | Data |
| BACK | Pipeline, publishing, alarms and secrets |
| SHIELD | Contracts, tests and proofs |
| SCOUT | Fixes errors the production alarm points to |

**The checkers** don't build: they attack, review and seal what the agents deliver. The Destroyer (Destruidor) attacks the layer looking for breaks, the Reviewer (Revisor) reviews it, the Inspector (Inspetor) reviews every code version, the Sealer (Selador) seals or blocks it with a test taken by a fresh reader (Leitor do teste), the Documenter (Documentador) writes the state file after each seal, and the Researcher (Pesquisador) finds ready-made parts when nothing fits.

Judgment roles and PIXEL run on Opus; builders and record-keepers run on Sonnet.
</details>

## Tested before release

- **Every version is published only after every Delta-11 test passes on a Mac, a Linux and a Windows machine of GitHub** (Windows Server 2025), including the lock, the pipeline and a real install in a folder with spaces and accents. If one of the three fails, the version is not published. A run on Windows 11 with a real conversation with ATLAS is still to come.
- **17 rounds of rehearsals with real agents** in throwaway folders. In those rounds a builder tried to sneak a direct commit past the pipeline and was blocked, a second CRONOS on the same layer was refused, and a test that failed kept the code out.
- The installer only installs after its own checks pass on your machine.

Details: [`v7/03-motor/LEIA-ME.md`](v7/03-motor/LEIA-ME.md).

<a name="requirements"></a>
## Requirements

| You need | Why |
|---|---|
| **Mac, Windows or Linux** | v7.1 installs and runs on macOS, directly on Windows (since 7.1.4) and on Linux (since 7.1.8). See [where it runs](#where-it-runs) |
| **[Claude Code](https://code.claude.com/docs)** (terminal or VS Code) | It opens the product folder and becomes ATLAS. Use your Claude subscription or an Anthropic Console account |
| **git** | Downloads the Formação and keeps the product's history |
| **python3 3.9+** | Runs the installer, the lock and the pipeline. The `python3` that ships with macOS (3.9.6) works |
| **Node 22.12+** | Only for products with screens: ATLAS uses it in the first conversation to install the prototype parts |

### Where it runs

| Where | Status |
|---|---|
| Mac, with Claude Code | Supported |
| Windows (native), with Claude Code | Supported since 7.1.4: the install and every test pass on a GitHub Windows machine (Windows Server 2025). Follow [`GUIA-DO-WINDOWS.md`](v7/03-motor/GUIA-DO-WINDOWS.md). Not yet tried on Windows 11 with a real conversation with ATLAS. The watcher that warns you while the conversation is closed runs only on Mac and Linux for now: on Windows, a stopped agent shows up when the conversation opens again. 6.4.1 stays available ([how](#still-on-641)) |
| Linux, with Claude Code | Supported since 7.1.8. Needs `bubblewrap` and `socat` (the installer checks them and, if one is missing, stops and shows the command to install it) |
| WSL | Not supported: the installer refuses before changing anything. On Windows, use it directly |

## Install

**1. Download the Formação (once):**

```bash
mkdir -p ~/Documents/VSCODE
git clone https://github.com/Hackerdomarketing/Formacao-delta-11.git ~/Documents/VSCODE/Formacao-delta-11
```

**2. Create a product.** Replace `my-product` with your product's name. The folder doesn't need to exist yet:

```bash
bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh ~/projetos/my-product
```

**How to know it worked:** the last lines start with `OK — Delta-11 v7 instalado em ~/projetos/my-product`, list the agents, lock, pipeline and opening notice it switched on, and end with `Quem responde é o ATLAS.` The installer speaks Brazilian Portuguese. If something is missing, it says what and installs nothing.

## First use

Open the product folder in Claude Code and start a new conversation:

```bash
cd ~/projetos/my-product && claude
```

In VS Code: open the folder, open the Claude panel and accept the folder trust question if it shows up.

ATLAS answers. Tell it what you want in your own words, for example:

> I want a simple app where my sales team logs each day's sales and I see the week's total.

From there ATLAS asks what it needs, writes the Luz with you and, for a product with screens, opens the prototypes in your browser for you to choose. Keep the computer on and the conversation open while a layer is running.

## What comes in this repository

```
README.md      ← this page
CHANGELOG.md   ← what changed in each version
LICENSE        ← terms of use
instalar.sh    ← the official installer: creates, updates or migrates a product
v7/
├── 02-regras/ ← the team's rules and each role's page
└── 03-motor/  ← the engine: agents, lock, pipeline, installer and guides
```

## What gets created in your product folder

| Where | What it is |
|---|---|
| `.claude/agents/` | The agents and the checkers |
| `.claude/hooks/delta-11/` | The lock, the opening notice, the clock and the pipeline program |
| `CLAUDE.md`, `AGENTS.md` | The product's entry door (rewritten by `--atualizar`) |
| `esteira`, `esteira-comandos.txt` | The pipeline and the product's install, build, test and publish commands |
| `.delta-11/luz.md` | The Luz you write with ATLAS |
| `.delta-11/luz/amostras/` | The prototypes you choose from |
| `.delta-11/estado/` | One state file per sealed layer |
| `.delta-11/quadro/` | Each layer's board: tasks, who does them, warnings, seal |
| `.delta-11/painel/` | Your dashboard, the "Centro de comando" (kept out of git) |
| `.delta-11/cofre/` | Secrets you hand to ATLAS (kept out of git) |
| `.delta-11/registro/` | The project's history |

Your product's own code lives in the folders the team defines in layer 2.

## Update

```bash
bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/my-product
```

It brings the new version by itself and updates **every** project with Delta-11 on this computer, from any older version. It shows the list first and asks for one "pode" (yes). Nothing from the previous version is left behind; going back is through git. Through Claude Code: Claude shows you the list in the conversation, you say "pode", and it runs again with `--pode`.

From v7.1.20 on you can also just ask in the conversation: "is Delta-11 up to date?" or "update Delta-11". ATLAS checks GitHub, waits for your "pode" and updates without you leaving the conversation. It takes 10 to 30 minutes and keeps running by itself; ask "did it finish?" or open a new conversation. When a new version exists, the opening of the conversation tells ATLAS to offer it (checked once a day).

Then open a new conversation in the product.

## Move a project from 6.4.1 to 7.1

```bash
bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --passar-do-v6 ~/projetos/old-project --ensaio
```

`--ensaio` only shows what would happen and changes nothing. Without it, the move runs for real: the old version is saved in git first (the `antes-do-v7` tag) and then replaced, so it can be undone through git. Any older Delta-11 (3 to 6) moves the same way, and the update above moves them for you.

<a name="still-on-641"></a>
## Still on 6.4.1?

6.4.1 is frozen: it gets no new features. It lives on the `v6` branch of this repository, and your 6.x projects keep working. To stay on it:

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git fetch
git switch v6
```

From then on, `git pull` and `bash sincronizar.sh` work as before on the `v6` branch, and `instalar.sh` is the 6.4.1 one.

<details>
<summary>If git complains about local changes, or you no longer use 6.x on the Mac</summary>

**"local changes would be overwritten":** the 6.x installer or monitor writes files in this folder. Run `git stash` and repeat the command.

**Turn off the 6.x monitor** after moving to 7.1:

```bash
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/com.delta11.monitor.plist
rm ~/Library/LaunchAgents/com.delta11.monitor.plist
```
</details>

## Documentation

- [`v7/03-motor/LEIA-ME.md`](v7/03-motor/LEIA-ME.md): the v7 manual
- [`v7/03-motor/GUIA-DO-WINDOWS.md`](v7/03-motor/GUIA-DO-WINDOWS.md): Windows, from zero to the first conversation
- [`CHANGELOG.md`](CHANGELOG.md): what changed in each version

The manual and guides are in Brazilian Portuguese.

## Author and license

Created by **Hackerdomarketing**.

You can use the Formação Δ-11 for personal or commercial work, including to build products for yourself, your company or your clients, and the products you build are yours. Reselling or redistributing the Formação itself, modified or not, is not allowed. Full terms: [LICENSE](LICENSE).

---

<a name="pt-br"></a>

<div align="center">

<img src="docs/banner-pt.jpg" alt="Formação Delta-11. Uma missão. Onze agentes. Uma vantagem injusta. Uma operadora de forças especiais com óculos táticos acima de um esquadrão avançando por uma rua em chamas, com um triângulo Delta vermelho aceso." width="100%">

# Formação Δ-11

**Um time de software feito de IA para quem não programa. Você descreve o produto, escolhe a cara dele entre protótipos que funcionam, e 11 agentes do Claude Code o constroem camada por camada. Cada agente trabalha preso a uma trava que limita o que ele pode mexer.**

[![Versão](https://img.shields.io/badge/vers%C3%A3o-7.1.23-6f42c1)](CHANGELOG.md)
[![Roda no](https://img.shields.io/badge/roda%20no-macOS%20%7C%20Windows%20%7C%20Linux-black)](#o-que-voce-precisa)
[![Feito para](https://img.shields.io/badge/feito%20para-Claude%20Code-d97757)](https://code.claude.com/docs)
[![Licença](https://img.shields.io/badge/licen%C3%A7a-uso%2C%20sem%20revenda-blue)](LICENSE)

[Read in English](#english)

</div>

---

Quem tenta construir software com IA costuma travar no mesmo ponto. As primeiras telas saem rápido. Depois um conserto quebra outra coisa, o agente refaz o que já funcionava, diz "pronto" sem testar, e ninguém sabe mais em que pé o projeto está.

O Delta-11 troca aquela conversa com um assistente só por um time com regras. Você conversa com um agente só, o **ATLAS**, em palavras simples. Ele escreve com você o documento do produto, coloca **de 3 a 5 protótipos que funcionam** para você escolher e conduz os outros 10 agentes por **7 camadas seladas**, da primeira conversa até o produto rodando sozinho.

**Começo rápido** (Mac, com [o que você precisa](#o-que-voce-precisa) já instalado; no Windows, siga o [guia do Windows](v7/03-motor/GUIA-DO-WINDOWS.md)):

```bash
git clone https://github.com/Hackerdomarketing/Formacao-delta-11.git ~/Documents/VSCODE/Formacao-delta-11
bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh ~/projetos/meu-produto
cd ~/projetos/meu-produto && claude
```

## O que muda em relação ao Claude Code sozinho

<img src="docs/comparacao-pt.jpg" alt="“Cria meu app de vendas.” À esquerda, Claude Code sozinho: conserta uma coisa, quebra outra; refaz o que já funcionava; ninguém sabe em que pé está; diz “pronto”. À direita, Claude Code + Delta-11: 1 Luz, o documento do produto; 2 3 a 5 protótipos que funcionam; 3 esteira com testes; 4 selo independente. Selado antes de sair. 11 agentes, 7 camadas seladas, 17 rodadas de ensaio real." width="100%">

| | Claude Code sozinho | Claude Code + Delta-11 |
|---|:---:|:---:|
| Você escolhe a cara do produto entre 3 a 5 protótipos clicáveis, feitos com as peças reais dele | ❌ | ✅ |
| Cada agente só escreve na sua área, e quem garante é uma trava (não um pedido no prompt) | ❌ | ✅ |
| O código só entra no produto por uma esteira automática que roda os testes | ❌ | ✅ |
| Afrouxar ou apagar um teste é recusado sem o aval de quem cuida dos testes | ❌ | ✅ |
| Cada etapa é selada por um conferente independente antes de a próxima abrir | ❌ | ✅ |
| Painel do dono mostrando quem está trabalhando e em que pé está o produto | ❌ | ✅ |

## Como funciona

1. **Você conversa com o ATLAS.** Cole ou arraste um print na conversa, solte arquivos na pasta `referencias/` do produto ou peça uma pesquisa. Com o navegador ligado (`/chrome` no terminal, `@browser` no VS Code), ele também abre e olha sites com você.
2. **O ATLAS escreve a Luz** com você: um documento de até 4 páginas que diz para quem é o produto, para que serve e como decidir. Tudo o que vem depois é conferido contra ela.
3. **O PIXEL faz de 3 a 5 protótipos que funcionam** das telas, e o ATLAS os abre no seu navegador. Você escolhe vendo e pede mudanças na hora. O que você aprova vira o começo do produto, sem ser refeito.
4. **O CRONOS conduz cada camada.** Ele escreve as tarefas e chama quem constrói (FRONT, ENGINE, VAULT, FORM, BACK, SHIELD). Depois o Destruidor ataca o resultado, o Revisor e o Inspetor conferem, e o Selador decide SELADO ou BLOQUEADO. Uma camada só abre depois que a anterior foi selada.

<img src="docs/camadas-pt.jpg" alt="A missão: 7 camadas seladas. Sete círculos vermelhos de território desenhados sobre uma cidade à noite, um dentro do outro, vistos por “Você + ATLAS”: 1 Luz é o círculo de fora, depois 2 Regras, 3 Coração (protótipos, MVP), 4 Ritmo, 5 Expansão, 6 Consciência e 7 Centro no núcleo, “rodando sozinho”. Cada camada só abre depois que a anterior foi selada." width="100%">

| Camada | O que precisa estar vivo para selar |
|---|---|
| 1 · Luz | Para quem é, para que serve, como decidir e a cara do produto |
| 2 · Regras | As regras do produto, o caminho das telas e a estrutura que separa as partes |
| 3 · Coração | Os protótipos viram o MVP: versões candidatas são construídas, a melhor é escolhida, e o caminho principal dela entrega o resultado prometido de ponta a ponta |
| 4 · Ritmo | Os ciclos que mantêm o produto funcionando sem manutenção, e o aviso quando algo sai do ritmo |
| 5 · Expansão | O resto das funcionalidades, sobre o coração |
| 6 · Consciência | Quem pode o quê, e melhorias a partir do uso real |
| 7 · Centro | Lançamento oficial: o automático ligado, sem construção nova |

**Só o ATLAS fala com você.** Os outros agentes respondem a ele, e o ATLAS conserta o que pode sozinho antes de te perguntar qualquer coisa.

<details>
<summary><b>O time: 11 agentes e os conferentes</b></summary>

| Agente | O que faz |
|---|---|
| ATLAS | Conversa com você do primeiro pedido à Camada 7 e guarda a Luz |
| ARQUITETO | Desenha a estrutura de um produto grande |
| CRONOS | Abre e conduz cada camada, divide o trabalho, cuida do quadro |
| PIXEL | Protótipos na Camada 1; depois, experiência e aparência |
| FRONT | Estrutura das telas |
| FORM | Formulários |
| ENGINE | Servidor |
| VAULT | Dados |
| BACK | Esteira, publicação, alarmes e cofre |
| SHIELD | Contratos, testes e provas |
| SCOUT | Conserta o erro que o alarme do produto aponta |

**Os conferentes** não constroem: eles atacam, revisam e selam o que os agentes entregam. O Destruidor ataca a camada procurando o que quebra, o Revisor a revisa, o Inspetor revisa cada versão de código, o Selador sela ou bloqueia com um teste feito por um leitor novo (o Leitor do teste), o Documentador escreve o arquivo de estado depois de cada selo, e o Pesquisador acha peças prontas quando nenhuma serve.

Os papéis de julgamento e o PIXEL rodam no Opus; quem constrói e quem registra roda no Sonnet.
</details>

## Testado antes de sair

- **Toda versão só é publicada depois de passar em todos os testes do Delta-11 numa máquina Mac, numa Linux e numa Windows do GitHub** (Windows Server 2025), inclusive os da trava, da esteira e uma instalação de verdade numa pasta com espaço e acento. Se um dos três reprova, a versão não sai. Ainda falta a prova num Windows 11 com uma conversa de verdade com o ATLAS.
- **17 rodadas de ensaio com agentes de verdade**, em pastas descartáveis. Nelas, um construtor tentou fazer commit direto escondido da esteira e foi barrado, um segundo CRONOS na mesma camada foi recusado, e um teste que falhou deixou o código de fora.
- O instalador só instala depois que as conferências dele passam no seu computador.

Detalhes: [`v7/03-motor/LEIA-ME.md`](v7/03-motor/LEIA-ME.md).

<a name="o-que-voce-precisa"></a>
## O que você precisa

| Você precisa de | Para quê |
|---|---|
| **Mac, Windows ou Linux** | A v7.1 instala e roda no macOS, direto no Windows (desde a 7.1.4) e no Linux (desde a 7.1.8). Veja [onde roda](#onde-roda) |
| **[Claude Code](https://code.claude.com/docs)** (terminal ou VS Code) | É ele que abre a pasta do produto e vira o ATLAS. Pela sua assinatura do Claude ou pela conta do Console da Anthropic |
| **git** | Baixa a Formação e guarda a história do produto |
| **python3 3.9 ou mais novo** | Roda o instalador, a trava e a esteira. O `python3` que já vem no Mac (3.9.6) serve |
| **Node 22.12 ou mais novo** | Só em produto com tela: o ATLAS o usa na primeira conversa para instalar as peças dos protótipos |

### Onde roda

| Onde | Situação |
|---|---|
| Mac, com o Claude Code | Funciona |
| Windows (direto), com o Claude Code | Funciona desde a 7.1.4: a instalação e todos os testes passam numa máquina Windows do GitHub (Windows Server 2025). Siga o [`GUIA-DO-WINDOWS.md`](v7/03-motor/GUIA-DO-WINDOWS.md). Ainda não foi provada num Windows 11 com uma conversa de verdade com o ATLAS. O vigia que avisa com a conversa fechada ainda é só do Mac e do Linux: no Windows, um agente parado aparece quando a conversa abrir de novo. A 6.4.1 continua disponível ([como](#ainda-usa-a-641)) |
| Linux, com o Claude Code | Funciona desde a 7.1.8. Precisa do `bubblewrap` e do `socat` (o instalador os confere e, se faltar um, para e mostra o comando para instalar) |
| WSL | Não roda: o instalador recusa antes de mexer em qualquer coisa. No Windows, use direto |

## Instalar

**1. Baixe a Formação (uma vez só):**

```bash
mkdir -p ~/Documents/VSCODE
git clone https://github.com/Hackerdomarketing/Formacao-delta-11.git ~/Documents/VSCODE/Formacao-delta-11
```

**2. Crie um produto.** Troque `meu-produto` pelo nome do seu produto. A pasta pode ainda não existir:

```bash
bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh ~/projetos/meu-produto
```

**Como saber que deu certo:** as últimas linhas começam com `OK — Delta-11 v7 instalado em ~/projetos/meu-produto`, listam os agentes, a trava, a esteira e o aviso de abertura que ele ligou, e terminam com `Quem responde é o ATLAS.` Se faltar alguma coisa, ele diz o quê e não instala nada.

## Primeiro uso

Abra a pasta do produto no Claude Code e comece uma conversa nova:

```bash
cd ~/projetos/meu-produto && claude
```

No VS Code: abra a pasta, abra o painel do Claude e aceite a pergunta de confiança na pasta, se ela aparecer.

Quem responde é o ATLAS. Diga o que você quer, do seu jeito. Por exemplo:

> Quero um app simples em que meu time de vendas registre as vendas do dia e eu veja o total da semana.

Daí em diante, o ATLAS pergunta o que precisa, escreve a Luz com você e, num produto com tela, abre os protótipos no seu navegador para você escolher. Deixe o computador ligado e a conversa aberta enquanto uma camada anda.

## O que vem neste repositório

```
README.md      ← esta página
CHANGELOG.md   ← o que mudou em cada versão
LICENSE        ← os termos de uso
instalar.sh    ← o instalador oficial: cria, atualiza ou passa um produto para o v7
v7/
├── 02-regras/ ← as regras do time e a página de cada papel
└── 03-motor/  ← o motor: agentes, trava, esteira, instalador e guias
```

## O que é criado na pasta do seu produto

| Onde | O que é |
|---|---|
| `.claude/agents/` | Os agentes e os conferentes |
| `.claude/hooks/delta-11/` | A trava, o aviso de abertura, o relógio e o programa da esteira |
| `CLAUDE.md`, `AGENTS.md` | A porta de entrada do produto (o `--atualizar` a regrava) |
| `esteira`, `esteira-comandos.txt` | A esteira e os comandos do produto para instalar, montar, testar e publicar |
| `.delta-11/luz.md` | A Luz que você escreve com o ATLAS |
| `.delta-11/luz/amostras/` | Os protótipos que você escolhe |
| `.delta-11/estado/` | Um arquivo de estado por camada selada |
| `.delta-11/quadro/` | O quadro de cada camada: tarefas, quem faz, avisos, selo |
| `.delta-11/painel/` | O seu painel, o "Centro de comando" (fora do git) |
| `.delta-11/cofre/` | Os segredos que você entrega ao ATLAS (fora do git) |
| `.delta-11/registro/` | A história do projeto |

O código do seu produto fica nas pastas que o time define na Camada 2.

## Atualizar

```bash
bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --atualizar ~/projetos/meu-produto
```

Ele traz a versão nova sozinho e atualiza **todos** os projetos com o Delta-11 neste computador, de qualquer versão anterior. Mostra a lista antes e pede um "pode" só. Nada da versão anterior fica para trás; a volta atrás é pelo git. Pelo Claude Code: ele mostra a lista na conversa, você diz "pode" e ele roda de novo com `--pode`.

A partir da v7.1.20, também dá para pedir na conversa: "o Delta-11 está atualizado?" ou "atualiza o Delta-11". O ATLAS confere com o GitHub, espera o seu "pode" e atualiza sem você sair da conversa. Leva de 10 a 30 minutos e segue sozinha; pergunte "terminou?" ou abra uma conversa nova. Quando existe versão nova, a abertura da conversa manda o ATLAS oferecer (a conferência é feita uma vez por dia).

Depois, abra uma conversa nova no produto.

## Passar um projeto da 6.4.1 para a 7.1

```bash
bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --passar-do-v6 ~/projetos/projeto-antigo --ensaio
```

O `--ensaio` só mostra o que aconteceria, sem mudar nada. Sem ele, a passagem é feita de verdade: a versão antiga é guardada no git antes (a marca `antes-do-v7`) e depois substituída, com volta atrás pelo git. Qualquer Delta-11 antigo (da 3 à 6) passa do mesmo jeito, e a atualização acima já faz isso por você.

## Ainda usa a 6.4.1?

A 6.4.1 está congelada: não recebe mais novidades. Ela fica guardada no ramo `v6` [uma linha separada deste mesmo repositório], e os seus projetos da 6 continuam funcionando. Para continuar nela:

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git fetch
git switch v6
```

Daí em diante, o `git pull` e o `bash sincronizar.sh` funcionam como antes no ramo `v6`, e o `instalar.sh` é o da 6.4.1.

<details>
<summary>Se o git reclamar de mudanças locais, ou se você não usa mais a 6 no Mac</summary>

**"local changes would be overwritten":** é o instalador ou o monitor da 6, que gravam arquivos nesta pasta. Rode `git stash` e repita o comando.

**Desligue o monitor da 6** depois de passar para a 7.1:

```bash
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/com.delta11.monitor.plist
rm ~/Library/LaunchAgents/com.delta11.monitor.plist
```
</details>

## Documentação

- [`v7/03-motor/LEIA-ME.md`](v7/03-motor/LEIA-ME.md): o manual do v7
- [`v7/03-motor/GUIA-DO-WINDOWS.md`](v7/03-motor/GUIA-DO-WINDOWS.md): do zero até a primeira conversa no Windows
- [`CHANGELOG.md`](CHANGELOG.md): o que mudou em cada versão

## Autoria e licença

Criado por **Hackerdomarketing**.

Você pode usar a Formação Δ-11 em trabalho pessoal ou comercial, inclusive para construir produtos para você, para a sua empresa ou para os seus clientes, e os produtos que você constrói são seus. Não é permitido revender nem redistribuir a própria Formação, alterada ou não. Termos completos: [LICENSE](LICENSE).
