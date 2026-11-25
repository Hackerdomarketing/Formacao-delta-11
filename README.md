# FORMAÇÃO Δ-11 (v6.3)

Sistema de desenvolvimento de software por inteligência artificial, que roda dentro do Claude Code.

**10 agentes especializados + 1 comandante humano.** Você digita um comando (`d11`) e descreve o que quer construir.
O ATLAS conversa com você e desenha o sistema; depois o CRONOS, o gerente do time, chama os outros agentes sozinho,
vários ao mesmo tempo, cada um na sua cópia isolada do projeto. Você acompanha tudo por um painel que abre sozinho
no navegador e só é chamado para decisões de negócio, contas e pagamentos, ou antes de publicar algo.

| Agente | Papel |
|---|---|
| ATLAS | Arquiteto |
| CRONOS | Gerente e orquestrador |
| VAULT · BACK · ENGINE | Banco de dados · Servidor · Regras e integrações |
| FRONT · PIXEL · FORM | Telas · Visual · Formulários |
| SHIELD · SCOUT | Qualidade e segurança · Diagnóstico e correção |

---

## Qual Delta-11 usar

Esta pasta traz dois sistemas. Eles não se misturam.

- **Delta-11 v6.4.1 (o que você já usa, e continua sendo o padrão).** Começa um projeto com `novo-projeto.sh`, você
  chama o time com `d11` e atualiza com `git pull` + `bash sincronizar.sh`. Tudo o que está neste README, daqui para
  baixo, é dele. Nada muda para quem continua nele.
- **Delta-11 v7 (novo, opcional).** Fica na pasta `v7/`. O produto começa por uma conversa com o ATLAS, que vê junto com
  você o que você mostra: cole ou arraste um print na conversa, solte arquivos na pasta `referencias/` do produto, peça
  uma pesquisa; com o navegador ligado (digite `/chrome` no Claude Code, ou `@browser` no VS Code), ele também abre e olha
  sites com você. **Qualquer um destes programas abre o produto e vira o ATLAS:** o Claude Code (no terminal ou no VS
  Code), o Codex, o Kimi Code e o Kilo Code. O **MiniMax** também entra direto, sem o Claude Code: pelo Codex com o
  MiniMax como cérebro, no atalho `delta11-minimax`. **Cada IA entra pela assinatura ou pela chave da API**, como você já paga:
  o Claude Code, o Codex e o Kimi Code oferecem os dois jeitos no login deles; e uma IA de outra empresa dentro do Claude
  Code entra por um perfil que diz quem paga (`--ia minimax-assinatura` ou `--ia minimax-api`, `kimi-assinatura` ou
  `kimi-api`, `glm-assinatura`, `deepseek-api` ou um gateway). A chave fica num arquivo do Delta-11 fora dos produtos
  (`~/.delta-11/chaves-das-ias.env`), que os agentes não leem. A tabela completa está na Parte 5 do guia
  `v7/03-motor/GUIA-DO-WINDOWS.md`.

  | Onde | Situação |
  |---|---|
  | Mac, com o Claude Code | provado em 2026-11-11 (desde a v7.0.0) e de novo em 2026-11-20 |
  | Mac, com o Claude Code e a assinatura do MiniMax (`--ia minimax-assinatura`) | provado em 2026-11-20 |
  | Mac, com o Codex 0.172.0 | provado em sessões reais no Orca 1.4.273 e na linha de comando em 2026-11-25: ATLAS, conector, CRONOS e controle de aplicativo pelo CUA |
  | Mac, com o Kimi Code ou o Kilo Code | ligado e conferido pelos testes do Delta-11 em 2026-11-20 |
  | Mac, com o MiniMax direto pelo Codex (`delta11-minimax`) e a assinatura do MiniMax | provado em 2026-11-20 (o ATLAS respondeu pelo MiniMax e o vigia barrou o que devia) |
  | Windows, direto (sem Linux por dentro), com qualquer um dos quatro | provado numa máquina Windows do GitHub em 2026-11-20. O passo a passo é o `v7/03-motor/GUIA-DO-WINDOWS.md` |
  | Linux e WSL | o v7 não instala: use o Mac, o Windows direto ou o v6.4.1 |

  Para criar um produto no Mac (no Windows, o comando está no guia):

  ```bash
  bash ~/Documents/VSCODE/Formacao-delta-11/novo-produto-v7.sh ~/projetos/meu-produto
  ```

  Depois abra a pasta `~/projetos/meu-produto` no programa que você usa e converse com o ATLAS (no fim, o instalador
  diz o que falta para cada programa). Para passar um projeto que já
  está no v6 para o v7, use `novo-produto-v7.sh --passar-do-v6 <pasta> --ensaio` (o `--ensaio` só mostra o que
  aconteceria, sem mudar nada). O manual do v7 é `v7/03-motor/LEIA-ME.md`.

O `sincronizar.sh` **não atualiza** produtos do v7 (ele os pula): o v7 se atualiza com
`bash novo-produto-v7.sh --atualizar ~/projetos/meu-produto`, depois de um `git pull` aqui.

No Codex, a confiança da pasta e dos hooks é conferida separadamente. `/hooks` pertence ao terminal interativo; no chat do Orca, use “Continuar no terminal” quando houver aprovação realmente pendente. Abra uma conversa nova após atualizar. O controle CUA aceita apenas as operações que o Delta-11 consegue conferir; acesso ao navegador depende do conector disponível.

## Requisitos

- **Claude Code**
- **git**
- **python3** (vigias automáticos e monitor)
- **node** (vigias em JavaScript e o próprio projeto)
- **jq** — opcional; só o `sincronizar.sh` precisa dele
- **Sistema:** macOS (completo); Linux; Windows pelo Git Bash ou WSL. O monitor automático a cada 5 minutos é só do
  macOS.

## Instalação (uma vez)

```bash
cd ~/Documents/VSCODE/Formacao-delta-11     # a pasta onde está a Formação Δ-11
bash instalar.sh
```

O instalador confere os requisitos, protege senhas e chaves no `.gitignore`, anota a pasta como fonte oficial, liga
o monitor (macOS, com a sua confirmação) e, se você quiser, guarda uma cópia privada no GitHub.

## Primeiro uso

```bash
bash ~/Documents/VSCODE/Formacao-delta-11/novo-projeto.sh ~/projetos/meu-app
```

Abra a pasta `~/projetos/meu-app` no Claude Code e digite:

```
d11

Quero construir [descreva seu projeto]
```

O painel (`.delta-11/painel.html`) abre sozinho e o ATLAS começa a conversa. O modo padrão é `automatico`: as fases
avançam sozinhas quando as revisões ficam verdes. Para aprovar cada fase, digite `modo manual`.

## Atualizar os projetos

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git pull
bash sincronizar.sh --dry-run    # mostra o que mudaria, sem gravar
bash sincronizar.sh              # leva os arquivos de sistema a todos os projetos
```

O `sincronizar.sh` nunca mexe nos dados dos projetos (quadro de tarefas, memória, planos, modo de trabalho).

## Testes do sistema

```bash
HOME="$(mktemp -d)" bash .delta-11/tests/rodar-todos.sh
```

## Documentação

- **[GUIA-DO-COMANDANTE.md](GUIA-DO-COMANDANTE.md)** — manual de uso em linguagem simples (comece por aqui)
- **[.delta-11/CHANGELOG.md](.delta-11/CHANGELOG.md)** — história das versões e decisões D1–D39 da v6.3
- **[CLAUDE.md](CLAUDE.md)** — manual completo que os agentes leem automaticamente

## Estrutura

```
CLAUDE.md                ← manual dos agentes
instalar.sh              ← instalação (uma vez)
novo-projeto.sh          ← cria um projeto novo
sincronizar.sh           ← leva atualizações a todos os projetos
.delta-11/
├── operativos/          ← identidade dos 10 agentes
├── protocolos/          ← regras e procedimentos (13 fases)
├── sub-agentes/         ← ajudantes chamados pelo CRONOS e pelo SHIELD
├── hooks/               ← os 37 vigias automáticos
├── conhecimento/        ← bases de conhecimento por papel
├── templates/           ← modelos de documentos
├── tests/               ← testes do próprio sistema
├── memoria/             ← memória do projeto (por projeto)
├── kanban.md            ← quadro de tarefas (só o CRONOS escreve)
└── painel.html          ← painel visual do comandante
```
