# Formação Δ-11 — Delta-11 v7.1

O Delta-11 é um time de agentes de inteligência artificial que constrói software para quem não programa. Você conversa
com o ATLAS, o líder do time: ele entende o que você quer, mostra protótipos que funcionam para você escolher vendo e
conduz o resto do time até o produto estar pronto e rodando.

**A versão oficial é a 7.1.** O que mudou em cada versão está no [CHANGELOG.md](CHANGELOG.md). A versão antiga, a 6.4.1,
está congelada no ramo `v6` (veja [Ainda usa a 6.4.1?](#ainda-usa-a-641) no fim desta página).

## Como funciona

- **O produto começa por uma conversa com o ATLAS.** Ele vê junto com você o que você mostra: cole ou arraste um print
  na conversa, solte arquivos na pasta `referencias/` do produto, peça uma pesquisa. Com o navegador ligado (digite
  `/chrome` no Claude Code, ou `@browser` no VS Code), ele também abre e olha sites com você.
- **Num produto com tela, o PIXEL faz de 3 a 5 protótipos que funcionam**, feitos com as mesmas peças do produto, e o
  ATLAS os abre no seu navegador. Você escolhe vendo e pede mudanças na hora. O que você aprova vira o começo do
  produto, sem ser refeito.
- **O programa que abre o produto e vira o ATLAS é o Claude Code** (no terminal ou no VS Code), pela sua assinatura do
  Claude ou pela conta do Console da Anthropic.

## Onde roda

| Onde | Situação |
|---|---|
| Mac, com o Claude Code | a v7.1 passou em todos os testes do Delta-11 em 2026-11-30 |
| Windows, direto (sem Linux por dentro), com o Claude Code | **a v7.1 ainda não instala no Windows.** O teste numa máquina Windows do GitHub, em 2026-11-30, mostrou que a conferência que o instalador faz antes de instalar falha lá. No Windows, use a 6.4.1 por enquanto (veja [Ainda usa a 6.4.1?](#ainda-usa-a-641)). O passo a passo do v7 no Windows, para quando ele instalar, é o [`v7/03-motor/GUIA-DO-WINDOWS.md`](v7/03-motor/GUIA-DO-WINDOWS.md) |
| Linux e WSL | o v7 não instala: use o Mac ou o Windows direto |

## O que você precisa

- **Claude Code**
- **git**
- **python3**, na versão 3.9 ou mais nova
- **Node**, na versão 22.12 ou mais nova, num produto com tela, já na primeira conversa: é nele que o ATLAS instala,
  uma vez só, as peças dos protótipos

## Baixar a Formação (uma vez)

```bash
mkdir -p ~/Documents/VSCODE
git clone https://github.com/Hackerdomarketing/Formacao-delta-11.git ~/Documents/VSCODE/Formacao-delta-11
```

No Windows, o guia mostra este passo no PowerShell.

## Criar um produto

O instalador oficial do Delta-11 é o `instalar.sh`. No Mac (no Windows, o comando está no guia):

```bash
bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh ~/projetos/meu-produto
```

Troque `meu-produto` pelo nome do seu produto. A pasta pode ainda não existir. No fim, o instalador diz o que falta.
Depois, abra a pasta no Claude Code e converse com o ATLAS. No terminal:

```bash
cd ~/projetos/meu-produto && claude
```

## Atualizar

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git pull
bash instalar.sh --atualizar ~/projetos/meu-produto
```

Depois, abra uma conversa nova no produto.

## Passar um projeto da 6.4.1 para a 7.1

```bash
bash ~/Documents/VSCODE/Formacao-delta-11/instalar.sh --passar-do-v6 ~/projetos/projeto-antigo --ensaio
```

O `--ensaio` só mostra o que aconteceria, sem mudar nada. Sem ele, a passagem é feita de verdade, com cópia de segurança
e com volta atrás.

## Ainda usa a 6.4.1?

A 6.4.1 está congelada: não recebe mais novidades. Ela continua guardada no ramo `v6` [uma linha separada deste mesmo
repositório], e os seus projetos da 6 continuam funcionando.

**Para continuar na 6.4.1**, rode:

```bash
cd ~/Documents/VSCODE/Formacao-delta-11
git fetch
git switch v6
```

Daí em diante, o `git pull` e o `bash sincronizar.sh` funcionam como antes, dentro do ramo `v6`. No ramo `v6`, o
`instalar.sh` é o da 6.4.1. Se você já atualizou e
as ferramentas da 6 sumiram desta pasta (`novo-projeto.sh`, `sincronizar.sh`), os mesmos três comandos as trazem de volta.

**Se um comando do git reclamar de mudanças locais** ("local changes would be overwritten"), é o instalador ou o monitor
da 6, que gravam arquivos nesta pasta. Rode `git stash` e repita o comando.

**Se você passou para a 7.1 e não usa mais a 6 no Mac**, desligue o monitor automático da 6, que roda a partir desta
pasta:

```bash
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/com.delta11.monitor.plist
rm ~/Library/LaunchAgents/com.delta11.monitor.plist
```

## Documentação

- [`v7/03-motor/LEIA-ME.md`](v7/03-motor/LEIA-ME.md): o manual do Delta-11 v7
- [`v7/03-motor/GUIA-DO-WINDOWS.md`](v7/03-motor/GUIA-DO-WINDOWS.md): do zero até a primeira conversa no Windows
- [`CHANGELOG.md`](CHANGELOG.md): o que mudou em cada versão

## O que tem nesta pasta

```
README.md            ← esta página
CHANGELOG.md         ← o que mudou em cada versão
instalar.sh          ← o instalador oficial: cria, atualiza ou passa um produto para o v7
v7/
├── 02-regras/       ← as regras do time e a página de cada papel
└── 03-motor/        ← o motor: agentes, travas, esteira, instalador e guias
```
