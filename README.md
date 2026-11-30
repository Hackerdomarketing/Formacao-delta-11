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
- **Delta-11 v7.1 (novo, opcional).** Fica na pasta `v7/`. O produto começa por uma conversa com o ATLAS, que vê junto
  com você o que você mostra: cole ou arraste um print na conversa, solte arquivos na pasta `referencias/` do produto,
  peça uma pesquisa; com o navegador ligado (digite `/chrome` no Claude Code, ou `@browser` no VS Code), ele também abre
  e olha sites com você. **Num produto com tela, o PIXEL faz de 3 a 5 protótipos que funcionam**, feitos com as mesmas
  peças do produto, e o ATLAS os abre no seu navegador: você escolhe vendo e pede mudanças na hora. O que você aprova
  vira o começo do produto, sem ser refeito. **O programa que abre o produto e vira o ATLAS é o Claude Code** (no
  terminal ou no VS Code), pela sua assinatura do Claude ou pela conta do Console da Anthropic. A porta do Codex continua
  instalada, mas parada até uma próxima versão. As entradas do Kimi, do Kilo e do MiniMax e a troca de IA (`--ia`)
  saíram na v7.1 (o que mudou está no `.delta-11/CHANGELOG.md`).

  | Onde | Situação |
  |---|---|
  | Mac, com o Claude Code | provado em 2026-11-11 (v7.0.0); a v7.1.0 passou em todos os testes do Delta-11 em 2026-11-30 |
  | Windows, direto (sem Linux por dentro), com o Claude Code | a v7.0 foi provada numa máquina Windows do GitHub em 2026-11-20; **a v7.1 ainda não foi provada no Windows**. O passo a passo é o `v7/03-motor/GUIA-DO-WINDOWS.md` |
  | Linux e WSL | o v7 não instala: use o Mac, o Windows direto ou o v6.4.1 |

  Num produto com tela, o v7.1 precisa do **Node** (22.12 ou mais nova) já na primeira conversa: é nele que o ATLAS
  instala, uma vez só, as peças dos protótipos.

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
