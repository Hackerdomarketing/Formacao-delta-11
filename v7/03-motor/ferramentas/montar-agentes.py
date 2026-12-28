#!/usr/bin/env python3
"""Monta os agentes do v7 e o mapa da trava, a partir de quatro fontes (um fato, um lugar).

- ../agentes.md: as escolhas de cada agente (ferramentas, modelo, terminal, cor).
- ../lugares.md: quem escreve e quem lê cada lugar da pasta do produto.
- ../rotas.md: quem chama quem, quando e de que jeito.
- v7/02-regras/paginas/: a página de cada papel (o corpo do agente).
Cada agente = frontmatter + página + "Onde você escreve e lê" + "Como você chama e quem te chama".
O mapa da trava e do porteiro vai para ../agentes/lugares.json. Nunca edite agentes/ à mão.
Uso: python3 montar-agentes.py            (escreve em ../agentes/)
     python3 montar-agentes.py --conferir (só confere; sai com 1 se algo estiver desatualizado ou grande demais)
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

MOTOR = Path(__file__).resolve().parent.parent
V7 = MOTOR.parent
REGRAS = V7 / "02-regras"
PAGINAS = REGRAS / "paginas"
SAIDA = MOTOR / "agentes"
MAPA = SAIDA / "lugares.json"
AGENTS_MD = MOTOR / "porta-de-entrada" / "AGENTS.md"
CONSTRUTORES = ["vault", "engine", "front", "pixel", "form", "back", "shield"]
ENTREGAM_A_ESTEIRA = CONSTRUTORES + ["scout"]  # o SCOUT entrega à esteira também, mas sozinho e sem cópia isolada
SEM_TETO_DE_PALAVRAS = ("atlas",)  # A página do ATLAS deve comportar todas as suas regras.
CODIGO_E_COPIAS = "o código do produto e as cópias das candidatas (`.claude/worktrees/`)"
SO_OLHAM = ("cronos",)  # terminal vigiado só para conferir (decisão de 2026-11-21; o ATLAS saiu daqui em 2026-11-28: terminal livre)
# Quem mexe no código lê só o brief, o código e estes lugares (a carga dele); listar o resto só gastaria leitura.
# A caixa de areia barra o terminal de todos aqui (relativo à raiz do produto); a configuração da pasta usa esta lista.
NAO_GRAVA_PELO_TERMINAL = [".delta-11", ".git", "esteira", "CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".mcp.json", ".gitignore", ".worktreeinclude", ".claude/rules", ".claude/CLAUDE.md", ".codex", ".agents",
                           ".claude/worktrees/*/.claude", ".claude/worktrees/*/.delta-11"]  # nas cópias das candidatas, a trava e as linhas delas
# Segredos e o teste guardado: o terminal de ninguém os lê (a ferramenta de ler, a trava confere quem pode).
# O jeito de rodar o produto: o único comando, além da esteira, que roda fora da caixa de areia do Claude Code.
CAIXA_DO_PRODUTO = "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py"
# Ver e usar a janela de um app de Mac: também fora da caixa de areia, só para quem constrói e quem confere o app.
TELA_DO_APP = "python3 -I -B .claude/hooks/delta-11/tela-do-app.py"
PORTAS_DO_ATLAS = "python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py"
USAM_AS_PORTAS = ["atlas"]  # o disco e o GitHub, que a caixa não alcança (decisão de 2026-11-22)
USAM_A_TELA = ["revisor"]  # a tela do Mac do dono: só quem confere usando, na hora que ele libera; quem constrói prova pelo código
# Também as chaves pessoais de quem usa o computador: a rede da caixa do produto é livre.
NAO_LE_PELO_TERMINAL = [".delta-11/teste-guardado", ".delta-11/cofre", ".delta-11/leitor", ".delta-11/laudo-de-seguranca", "~/.claude", "~/.ssh", "~/.aws", "~/.gnupg", "~/.netrc", "~/.docker/config.json", "~/.secretctl", "~/.codex", "~/.delta-11"]
# Nenhum agente lê arquivo de segredo pelo terminal, em pasta nenhuma; só o `.env.example` (os nomes) continua lido.
ARQUIVOS_DE_SEGREDO_QUE_O_TERMINAL_NAO_LE = ["./**/.env", "./**/.env.*", "./**/*.pem", "./**/*.key", "./**/credentials.json", "./**/.dev.vars"]
EXEMPLO_QUE_O_TERMINAL_LE = ["./.env.example"]
# As chaves conhecidas não chegam ao terminal dos agentes (a do Claude, as dos formatos de segredo e as das hospedagens).
CHAVES_QUE_O_TERMINAL_NAO_RECEBE = ["ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GITHUB_TOKEN", "GH_TOKEN", "GITLAB_TOKEN", "NPM_TOKEN", "SLACK_BOT_TOKEN",
                                     "STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_ACCESS_TOKEN",
                                     "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "GOOGLE_API_KEY",
                                     "VERCEL_TOKEN", "NETLIFY_AUTH_TOKEN", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_API_KEY", "FLY_API_TOKEN", "RAILWAY_TOKEN", "RENDER_API_KEY"]
LE_QUEM_MEXE_NO_CODIGO = {"`.delta-11/esteira/`", "`.delta-11/regras/enderecos.txt`", "`.delta-11/regras/`", "`.delta-11/estado/`", "`.delta-11/motor/`", "`.delta-11/cofre/`", "`.delta-11/quadro/<X>/`"}
# Quem constrói a tela (o FRONT, que a constrói fiel, e o PIXEL, que a desenha) lê também a Experiência, a Luz com a cara do produto, as
# amostras da direção escolhida e o que o dono mostrou.
LE_QUEM_MEXE_NA_TELA = {"`.delta-11/experiencia/`", "`.delta-11/experiencia/tarefas.md`", "`.delta-11/luz.md`", "`.delta-11/luz/amostras/`", "`referencias/`"}
MEXEM_NA_TELA = ("front", "pixel")
# As portas por onde um programa de agentes entra no produto, e onde cada uma instala a página do ATLAS (a conversa principal, sem página de papel).
# O Claude Code e o Codex (o Codex de volta em 2026-12-12, versão mínima 0.175.0). Kimi, Kilo e MiniMax saíram do Delta-11 em 2026-11-28.
PORTAS = {"claude-code": ("Claude Code", ".claude/agents/atlas.md"),
          "codex": ("Codex", ".codex/config.toml")}
INICIO_DO_AVISO_DE_ABERTURA = "Situação do produto, contada pelo motor do Delta-11"  # como situacao.py abre o aviso que o ATLAS recebe ao abrir a conversa
CABECALHO_CORPO = "Você é o {papel} do Delta-11 v7. A sua página está abaixo: siga só ela. Os números estão ao lado de cada nome, entre parênteses; a referência é de {palavras} palavras por página. O motor conta o que você escreve.\n\n"

_spec = importlib.util.spec_from_file_location("gerar", REGRAS / "ferramentas" / "gerar-paginas.py")
gerar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gerar)


def texto_do_agents_md() -> str:
    """O AGENTS.md neutro do produto (o que o Codex lê): o instalador o escreve em todo produto, em `porta-de-entrada/`.
    Nunca diz "você é o ATLAS" a todos: só a conversa principal, sem página de papel, é o ATLAS; quem tem página de papel segue só ela."""
    paginas = "\n".join(f"  - {nome}: `{pagina}`" + (" (o campo `developer_instructions`)" if nome == "Codex" else "") for nome, pagina in PORTAS.values())
    return (
        "<!-- delta-11 v7: escrito pelo instalador do motor; o --atualizar o troca -->\n"
        "# O Delta-11 v7 está instalado nesta pasta\n\n"
        "Esta pasta é um produto construído pelo Delta-11 v7: um time de agentes com papéis separados (ATLAS, CRONOS, FRONT, BACK e outros). "
        "O que cada papel pode escrever e ler é decidido pelos vigias do Delta-11 (`.claude/hooks/delta-11/`), não por este arquivo.\n\n"
        "Quem é você aqui:\n"
        "- Se você tem uma página de papel (foi chamado como FRONT, BACK, CRONOS, Revisor ou outro agente), siga só essa página. Nada neste arquivo a muda.\n"
        "- Só a conversa principal, a que não tem página de papel, é o ATLAS: ela conversa com o dono. A página do ATLAS, em cada programa:\n"
        f"{paginas}\n"
        "\n"
        f"Se a conversa sem página de papel não recebeu, ao abrir, o aviso de abertura (um texto que começa com \"{INICIO_DO_AVISO_DE_ABERTURA}\"), "
        "a inicialização ainda não está comprovada: não trabalhe no produto; confira a causa e diga isso ao dono." + (
            " No Codex, pode chamar somente `relogio` do servidor delta11 para diagnosticar: sucesso prova o carimbo e o conector, mas não todos os vigias. "
            "A pasta precisa ser confiável e os vigias precisam ser aprovados em `/hooks` no terminal do Codex. No chat do Orca, `/hooks` não é comando do chat: "
            "use a opção Continuar no terminal para conferir as aprovações. Uma sessão nova confirma a abertura." if "codex" in PORTAS else "") + "\n\n"
        "Regras de versões antigas do Delta-11 (operativos em `.delta-11/operativos/`, gatilhos como \"d11\" ou \"iniciar\") não existem aqui.\n")


def tabela(arquivo: Path) -> list[dict[str, str]]:
    linhas = [l for l in arquivo.read_text(encoding="utf-8").splitlines()
              if l.startswith("|") and not set(l) <= set("|-: ")]
    cabeca = [c.strip() for c in linhas[0].strip("|").split("|")]
    return [dict(zip(cabeca, [c.strip() for c in l.strip("|").split("|")])) for l in linhas[1:]]


def valores() -> dict[str, tuple[int, str]]:
    achados = {}
    for linha in (REGRAS / "fontes" / "valores.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"- `([a-z_]+)`: (\d+) (\S+) — ", linha)
        if m:
            achados[m.group(1)] = (int(m.group(2)), m.group(3))
    return achados


def nomes(celula: str) -> list[str]:
    return [n.strip() for n in celula.split(",") if n.strip()]


def regra_de_leitura(celula: str) -> dict:
    if celula == "todos":
        return {"todos": True, "menos": []}
    if celula.startswith("todos menos "):
        return {"todos": True, "menos": nomes(celula[len("todos menos "):])}
    if celula.startswith("só "):
        return {"todos": False, "so": nomes(celula[len("só "):])}
    raise SystemExit(f"lugares.md: coluna 'lê' fora do formato: {celula!r}")


def padrao(lugar: str) -> tuple[str, str]:
    """Devolve (regex, prefixo fixo) para um lugar de lugares.md."""
    if lugar == "o código do produto":
        return "", ""
    caminho = lugar.strip("`")
    regex = ""
    for parte in re.split(r"(<[a-zX]+>)", caminho):
        regex += {"<X>": "[^/]+", "<N>": "[0-9]+", "<nome>": "(?P<nome>[a-z-]+?)", "<n>": "[0-9]+"}.get(parte, re.escape(parte))
    regex = "^" + regex + (".*$" if caminho.endswith("/") else "$")
    fixo = caminho.split("<")[0]
    return regex, fixo


def ler_lugares(agentes: list[dict]) -> list[dict]:
    conhecidos = {a["nome"] for a in agentes}
    lugares = []
    for l in tabela(MOTOR / "lugares.md"):
        regex, fixo = padrao(l["lugar"])
        escreve = l["escreve"]
        if escreve in ("todos", "ninguém", "o dono da linha"):
            quem = [escreve]
        elif escreve == "todos, só arquivo novo":
            quem = ["todos_novo"]
        else:
            quem = []
            for n in nomes(escreve):
                quem.append({"os Construtores do território": "construtores", "os Construtores sem territórios": "construtores_sem_territorios"}.get(n, n))
        for n in quem + regra_de_leitura(l["lê"]).get("menos", []) + regra_de_leitura(l["lê"]).get("so", []):
            if n not in conhecidos | {"todos", "todos_novo", "ninguém", "o dono da linha", "construtores", "construtores_sem_territorios"}:
                raise SystemExit(f"lugares.md: '{n}' não é um agente de agentes.md")
        lugares.append({"lugar": l["lugar"], "o_que_e": l["o que é"], "regex": regex, "fixo": fixo,
                        "escreve": quem, "le": regra_de_leitura(l["lê"])})
    return lugares


def ler_rotas(agentes: list[dict]) -> list[dict]:
    conhecidos = {a["nome"] for a in agentes}
    rotas = []
    for r in tabela(MOTOR / "rotas.md"):
        chamados = [n for c in nomes(r["chama"]) for n in (CONSTRUTORES if c == "construtores" else [c])]
        for n in [r["quem"], *chamados]:
            if n not in conhecidos:
                raise SystemExit(f"rotas.md: '{n}' não é um agente de agentes.md")
        if r["jeito"] not in ("segundo plano", "primeiro plano", "pela resposta", "cópia isolada", "mensagem"):
            raise SystemExit(f"rotas.md: jeito desconhecido {r['jeito']!r}")
        rotas.append({"quem": r["quem"], "chama": chamados, "quando": r["quando"], "jeito": r["jeito"], "como": r["como"]})
    return rotas


def pode_escrever(nome: str, lugar: dict) -> bool:
    q = lugar["escreve"]
    return ("todos" in q or "todos_novo" in q or "o dono da linha" in q or nome in q or ("construtores" in q and nome in CONSTRUTORES))


def pode_ler(nome: str, lugar: dict) -> bool:
    le = lugar["le"]
    return (nome not in le["menos"]) if le["todos"] else (nome in le["so"])


def sem_os_ja_cobertos(lugares: list[str]) -> list[str]:
    """Numa lista do que o papel não lê, o lugar cuja pasta já está na mesma lista não se repete: a pasta diz o mesmo."""
    pastas = [p.strip("`") for p in lugares if p.endswith("/`")]
    return [l for l in lugares if not any(l.strip("`") != p and l.strip("`").startswith(p) for p in pastas)]


def quando_deste_chamado(quando: str, nome: str) -> str:
    """Um `quando` dividido por papel ("Documentador: ... Demais: ...") mostra a cada chamado só a parte dele: a outra é ordem do chamador a outro papel."""
    m = re.fullmatch(r"(\w+): (.+?)\. Demais: (.+)", quando)
    if not m:
        return quando
    return m.group(2) if m.group(1).lower() == nome else m.group(3)


def trecho_do_motor(agente: dict, lugares: list[dict], rotas: list[dict]) -> str:
    nome = agente["nome"]
    linhas = ["## Onde você escreve e lê (o motor do Delta-11)"]
    marcas = re.search(r"^\*\*Pelo fato, não pela palavra:\*\*.*$", (MOTOR / "rotas.md").read_text(encoding="utf-8"), re.M).group(0)
    if agente["só lê em"] != "—":
        linhas.append(f"Você só lê dentro de {agente['só lê em']} e não escreve em lugar nenhum; a trava barra o resto.")
    else:
        escreve, le = [], []
        for l in lugares:
            if l["lugar"] in ("`.delta-11/`", "`.claude/`", "`.git/`"):
                continue
            if pode_escrever(nome, l):
                if "o dono da linha" in l["escreve"]:
                    escreve.append(f"- `.delta-11/quadro/<X>/linhas/{nome}-<n>.md`: a sua linha (nunca a de outro).")
                elif "todos_novo" in l["escreve"]:
                    # só o ATLAS, e só em `.delta-11/registro/`: a nota que ele mesmo criou, ele edita até ela ir para o histórico do git (o selo); a trava confere (`autor_da_nota`, `selada`)
                    da_nota = "; a sua nota: editável até o git" if nome == "atlas" and l["lugar"] == "`.delta-11/registro/`" else ""
                    escreve.append(f"- {l['lugar']}: {l['o_que_e']} (só arquivo novo{da_nota}).")
                elif l["lugar"] == "o código do produto":
                    escreve.append("- o código do produto, " + ("em qualquer território." if nome == "scout" else
                                   "só nas pastas do seu território (`.delta-11/regras/enderecos.txt`; antes de o CRONOS escrever esse arquivo, todo o código, `.gitignore` inclusive)."))
                else:
                    escreve.append(f"- {l['lugar']}: {l['o_que_e']}.")
            elif pode_ler(nome, l) and l["lugar"] not in ("o código do produto", "`.delta-11/`", "`.claude/`", "`.git/`") and (
                    nome not in ENTREGAM_A_ESTEIRA or l["lugar"] in LE_QUEM_MEXE_NO_CODIGO
                    or (nome in MEXEM_NA_TELA and l["lugar"] in LE_QUEM_MEXE_NA_TELA)):
                le.append(l["lugar"])
        linhas += ["Você escreve só em (a trava barra o resto):", *escreve]
        # Quem lê quase tudo (o ATLAS, o CRONOS...): a lista curta do que NÃO lê diz o mesmo em menos palavras. Só quando alcança as três pastas
        # que as listas pulam (`.delta-11/`, `.claude/`, `.git/`) e o código, senão "todo o resto" seria mentira.
        nao_le = [l["lugar"] for l in lugares if not pode_ler(nome, l)]
        especiais = [l for l in lugares if l["lugar"] in ("o código do produto", "`.delta-11/`", "`.claude/`", "`.git/`")]
        if nome not in ENTREGAM_A_ESTEIRA and all(pode_ler(nome, l) for l in especiais) and len(nao_le) * 3 < len(le):
            linhas.append("Fora daí, você lê tudo (o código e `.claude/worktrees/` inclusive) menos " + ", ".join(sem_os_ja_cobertos(nao_le)) + "; a trava os barra.")
        else:
            if nome not in ENTREGAM_A_ESTEIRA:
                le.append(CODIGO_E_COPIAS)
            if le:
                linhas.append("Você lê também: " + ", ".join(le) + ".")
            if any(not pode_ler(nome, l) for l in lugares):
                linhas.append("A trava barra a leitura do que não está nestas listas" + (", fora o código." if nome in ENTREGAM_A_ESTEIRA else "."))
    if nome == "atlas" and agente["terminal"] == "livre":  # decisão de 2026-11-28: o ATLAS livre
        linhas.append("Você herda cada ferramenta da conversa (skills, rede, conectores, o cofre). Terminal livre: instale, rode, pesquise; "
                      "se a caixa de areia barrar (pasta, site, painel, navegador), rode de novo fora dela (`dangerouslyDisableSandbox`). "
                      "O commit fica com a esteira; o código do produto é do time. Para rodar o produto: `" + CAIXA_DO_PRODUTO + " <comando>`."
                      + f" Fora da caixa, sozinho na linha, na raiz: `{PORTAS_DO_ATLAS}` `disco`, `liberar-disco <sobra>` (após o \"pode\" do dono), `repositorio <conta>/<nome>`, `versao` (diz se há Delta-11 novo) e `atualizar --pode` (só após o \"pode\" do dono: atualiza todos os projetos do computador e segue sozinha por minutos, sem prender o terminal; `atualizar --andamento` diz se terminou, e então o dono fecha e abre a conversa).")
    elif nome in SO_OLHAM:  # o CRONOS: o terminal vigiado só para conferir, sem rodar o produto (as linhas longas da caixa não são para ele)
        linhas.append("Terminal vigiado, só para olhar (a trava barra gravar, apagar e o git). A caixa do produto roda sozinha na linha, na raiz. "
                      "Busque numa pasta do código ou em `.delta-11/quadro/` (`grep -rn <texto> <pasta>`; no PowerShell, `Get-ChildItem <pasta> -Recurse | Select-String <texto>`), nunca na raiz: passaria pelos segredos.")
    elif agente["terminal"] in ("vigiado", "livre"):
        linhas.append("A hora da sua linha (Atualizado), tire-a da ferramenta `relogio` ou do terminal (no Mac e no Linux, `date '+%Y-%m-%d %H:%M'`; no Windows, "
                      "`Get-Date -Format 'yyyy-MM-dd HH:mm'`); nunca a escreva de cabeça.")
        linhas.append("No Mac, quem tem terminal não tem as ferramentas Grep e Glob: busque pelo terminal, com o caminho de uma pasta do código (`grep -rn texto src/`).")
    if nome in SO_OLHAM or nome == "atlas":
        pass
    elif agente["terminal"] == "vigiado":
        linhas.append("Pelo terminal, a trava barra gravar arquivo e mexer no git" + (" e tocar em `.delta-11/`" if nome in ("revisor", "destruidor") else "") + "; testes e o produto rodam à vontade.")
    elif agente["terminal"] == "livre":
        linhas.append("O terminal grava só no código do produto e nos caches das ferramentas (a caixa de areia barra `.delta-11/` e os arquivos de controle da raiz).")
    if agente["terminal"] in ("vigiado", "livre") and nome not in SO_OLHAM and nome != "atlas":
        olhar = " olhar" if agente["terminal"] == "vigiado" else ""
        linhas.append("Rodar o produto (testes, navegador de teste, servidor, banco, as ferramentas dos serviços como `gh` e `supabase`): sozinho na linha, na pasta em que você trabalha, `" + CAIXA_DO_PRODUTO + olhar + " <comando>` (para encadear, o comando é `sh -c '<comandos>'`); a cópia de uma candidata, da raiz: `" + CAIXA_DO_PRODUTO + olhar + " --raiz .claude/worktrees/<cópia> <comando>`, que roda dentro dela. Fora dela o navegador não abre e o banco não conecta; dentro, ela lê o `.env` e nunca grava em `.git/`, `.delta-11/` nem `.claude/`. O `ps` não roda em caixa nenhuma: `pgrep -fl` e `pkill -f` pela caixa.")
        if olhar:
            linhas.append("Com `olhar`, a pasta fica só para ler: a montagem grava só no que o git ignora. Os seus roteiros de ataque ou de teste: escreva-os em `.rascunho/<pasta do quadro>-<seu-nome>-<n>.<extensão>` (`camada-3-inspetor-1-1.mjs`; outro quadro aberto tem um agente com o seu nome) pela ferramenta de escrever e rode-os pela caixa (de lá eles acham as dependências do produto); um programa na linha, `node -e '...'`, também serve.")
    if nome in USAM_A_TELA:
        linhas.append("A janela do app de Mac (o `app:` dos comandos da esteira), sozinha na linha, na raiz: `" + TELA_DO_APP + " <ação>` (`abrir`, `ver`, `foto` em `.rascunho/`, `clicar \"<rótulo>\"`, `digitar \"<texto>\"`, `tecla`, `atalho`, `fechar`).")
    if nome in ENTREGAM_A_ESTEIRA:
        construtor = nome in CONSTRUTORES
        linhas.append("Entregar à esteira: na raiz do produto, exatamente `sh esteira <seu-nome> <os arquivos que você mudou>` (o nome do papel, como `" + ("front" if construtor else "scout") + "`, não o da sua linha"
                      + ("; quando o brief manda entregar junto com outro território: `sh esteira <seu-nome>,<o-outro> <os arquivos dos dois>`" if construtor else "; você entrega sozinho, nunca junto com outro papel")
                      + ") (sem `cd`, redirecionamento nem `$(...)` na mesma linha); ela responde por último ENTROU, RECUSOU ou AGUARDANDO REVISÃO, com o motivo, e guarda o relato inteiro em `.delta-11/esteira/`. " + ("Até a Camada 4, antes" if construtor else "Antes") + " de entregar, rode os testes inteiros, pela caixa: `" + CAIXA_DO_PRODUTO + " <o comando da linha testar: de esteira-comandos.txt>` (e o da linha `conferir-tipos:`, se houver)" + ("; em pedido pequeno ou da Camada 5 em diante, só os da pasta do brief (o comando está na sua página)" if construtor else "") + "; só entregue com tudo verde. Ela pode demorar: chame-a com o maior tempo do terminal (`timeout` 600000); se ela for para segundo plano, não encerre antes da resposta (leia o relato dela até a última linha). A história do git é só da esteira: o terminal de ninguém grava em `.git/`. Mudou um teste que já existe: `sh esteira <seu-nome> --impressao <o teste>` dá, antes de entregar, a linha `Aval:` que o SHIELD copia e a diferença em `.rascunho/` (responde MOSTROU: nada entra)."
                      + (" Numa cópia isolada, deixe o trabalho sem commit; a esteira o pega da cópia." if construtor else ""))
    minhas = [r for r in rotas if r["quem"] == nome]
    if minhas:
        linhas.append("`<X>` é a pasta da camada ou do pedido (`camada-3`, `pedido-12`).")
        linhas.append(marcas)

    linhas += ["", "## Como você chama e quem te chama (o motor do Delta-11)"]
    for r in minhas:
        alvo = ", ".join(r["chama"]).upper()
        verbo = {"pela resposta": "Recado ao", "mensagem": "Mensagem ao"}.get(r["jeito"], "Chame o")
        linhas.append(f"- **{verbo} {alvo}** ({r['jeito']}). Quando: {r['quando']}. Como: {r['como']}.")
    chamam: dict[str, list[str]] = {}
    for r in rotas:
        if nome in r["chama"]:
            chamam.setdefault(r["quem"], []).append(quando_deste_chamado(r["quando"], nome))
    if chamam:
        linhas.append("- **Quem te chama ou te manda recado:** " + "; ".join(f"{q.upper()} ({'; '.join(qs)})" for q, qs in chamam.items()) + ".")
    if not minhas:
        linhas.append("- Você não chama ninguém.")
    return gerar.com_valores("\n".join(linhas))


def montar(agente: dict, lugares: list[dict], rotas: list[dict]) -> tuple[str, int, int]:
    if agente["modelo"] not in {"fable", "opus", "sonnet"}:
        raise SystemExit(f"{agente['nome']}: família do Claude Code inválida em agentes.md: {agente['modelo']}")
    familia = agente["família no Codex"]
    if familia not in ESFORCO_POR_FAMILIA:
        raise SystemExit(f"{agente['nome']}: família do Codex inválida em agentes.md: {familia}")
    principal = agente["nome"] == "atlas"
    frente = ["---", f"name: {agente['nome']}", f"description: {json.dumps(agente['quando usar'], ensure_ascii=False)}",
              *([] if agente["ferramentas"] == "todas" else [f"tools: {agente['ferramentas']}"]), f"model: {agente['modelo']}"]  # `todas`: sem a lista, herda tudo da conversa
    if not principal:
        frente += [f"effort: {esforco_no_claude_code(agente)}", "permissionMode: auto", "omitClaudeMd: true"]
    frente += [f"color: {agente['cor']}", "---"]
    papel_arquivo = PAGINAS / f"{agente['papel'].upper()}.md"
    if papel_arquivo.is_file():
        pagina = re.sub(r"^<!-- GERADO.*?-->\n\n", "", papel_arquivo.read_text(encoding="utf-8"))
        corpo = CABECALHO_CORPO.format(papel=agente["papel"], palavras=valores()["palavras_por_pagina"][0]) + pagina.rstrip()
    else:
        corpo = (MOTOR / f"corpo-do-{agente['nome']}.md").read_text(encoding="utf-8").rstrip()
    modelo = agente["modelo"].capitalize()
    for pares in modelos_por_camada([agente]).values():
        depois = pares["da_5_em_diante"]
        modelo += f" ({depois['model'].capitalize()}, em esforço {'alto' if depois['effort'] == 'high' else 'médio'}, da Camada 5 em diante)"
    corpo += f"\n\nModelos previstos para este papel: {modelo} no Claude Code e {familia} no Codex."
    extra = trecho_do_motor(agente, lugares, rotas)
    texto = "\n".join(frente) + "\n\n" + corpo + "\n\n---\n\n" + extra + "\n"
    cabecalho = len(CABECALHO_CORPO.format(papel=agente["papel"], palavras=valores()["palavras_por_pagina"][0]).split()) if papel_arquivo.is_file() else 0
    return texto, len(corpo.split()) - cabecalho, len(extra.split()) + cabecalho  # o cabeçalho é do motor, não regra do papel


def ferramentas_de_fora(agentes: list[dict]) -> dict:
    """A seção "Ferramentas de fora" de agentes.md: quem usa cada servidor (pela coluna "ferramentas", `mcp__<servidor>__*`),
    o que é ver (vale sempre) e os programas que ninguém abre."""
    servidores: dict[str, list[str]] = {}
    for a in agentes:
        for servidor in re.findall(r"mcp__([a-z0-9_-]+)__\*", a["ferramentas"]):
            servidores.setdefault(servidor, []).append(a["nome"])
    livres = [a["nome"] for a in agentes if a["ferramentas"] == "todas"]  # o ATLAS (2026-11-28): todo conector da conversa, a tela do dono inclusive
    for servidor in ("claude-in-chrome", "computer-use", "cua_repl"):
        servidores.setdefault(servidor, []).extend(n for n in livres if n not in servidores[servidor])
    texto = (MOTOR / "agentes.md").read_text(encoding="utf-8").split("## Ferramentas de fora", 1)
    if len(texto) != 2:
        raise SystemExit("agentes.md: falta a seção \"Ferramentas de fora\"")
    listas = {m.group(1).replace(" ", "_"): nomes(m.group(2)) for m in re.finditer(r"^- \*\*([a-z ]+):\*\* (.+)$", texto[1], re.MULTILINE)}
    for chave in ("ver", "ver_pelo_computer_do_navegador", "programas_proibidos"):
        if not listas.get(chave):
            raise SystemExit(f"agentes.md: a seção \"Ferramentas de fora\" não traz a lista **{chave.replace('_', ' ')}:**")
    return {"servidores": servidores, "livres": livres, **{k: listas[k] for k in ("ver", "ver_pelo_computer_do_navegador", "programas_proibidos")}}


def mapa(agentes: list[dict], lugares: list[dict], rotas: list[dict]) -> str:
    v = valores()
    return json.dumps({
        "aviso": "GERADO por v7/03-motor/ferramentas/montar-agentes.py a partir de lugares.md, rotas.md e agentes.md. Não edite.",
        "construtores": CONSTRUTORES,
        "agentes": {a["nome"]: {"terminal": a["terminal"], "so_le_em": a["só lê em"].strip("`") if a["só lê em"] != "—" else ""} for a in agentes},
        "modelos_por_camada": modelos_por_camada(agentes),
        "lugares": [{k: l[k] for k in ("lugar", "regex", "fixo", "escreve", "le")} for l in lugares],
        "rotas": [{k: r[k] for k in ("quem", "chama", "jeito")} for r in rotas if r["jeito"] != "pela resposta"],
        "lugares_que_o_terminal_nao_grava": NAO_GRAVA_PELO_TERMINAL,
        "silencio_max_minutos": v["silencio_max"][0],
        "travado_max_minutos": v["travado_max"][0],
        "vigia_de_fora_intervalo_minutos": v["vigia_de_fora_intervalo"][0],
        "cronos_nascer_max_segundos": v["cronos_nascer_max"][0],
        "espaco_livre_min_gb": v["espaco_livre_min"][0],
        "primeira_versao_max_horas": v["primeira_versao_max"][0],  # o prazo da cópia parada com a Camada 3 aberta (23/12)
        "coracao_candidatas_max": v["coracao_candidatas_max"][0],  # o teto de cópias de candidata abertas (23/12)
        "publicacao_rodadas_max": v["publicacao_rodadas_max"][0],
        "tela_liberada_max_horas": v["tela_liberada_max"][0],
        "lugares_que_o_terminal_nao_le": NAO_LE_PELO_TERMINAL,
        "arquivos_de_segredo_que_o_terminal_nao_le": ARQUIVOS_DE_SEGREDO_QUE_O_TERMINAL_NAO_LE,
        "exemplo_que_o_terminal_le": EXEMPLO_QUE_O_TERMINAL_LE,
        "chaves_que_o_terminal_nao_recebe": CHAVES_QUE_O_TERMINAL_NAO_RECEBE,
        "caixa_do_produto": CAIXA_DO_PRODUTO,
        "tela_do_app": TELA_DO_APP,
        "usam_a_tela": USAM_A_TELA,
        "portas_do_atlas": PORTAS_DO_ATLAS,
        "usam_as_portas": USAM_AS_PORTAS,
        "ferramentas_de_fora": ferramentas_de_fora(agentes),
    }, ensure_ascii=False, indent=1) + "\n"


# ---------- Etapa 1 — Codex: a configuração que o instalador copia para `.codex/` do produto ----------
# Os arquivos de `porta-de-entrada/codex/` são MODELOS: `{{PASTA_DO_PRODUTO}}` e `{{PYTHON}}` são trocados pelo instalador (no hooks.json, depois de ler o JSON; no
# TOML, pelo caminho com barras normais). Formato conferido no Codex 0.175.0 (marca rust-v0.175.0; relido na 0.177.3): `features.multi_agent_v2` (booleano ou tabela),
# `features.shell_tool`, `agents.max_concurrent_threads_per_session`, `mcp_servers.<id>.{command,args,cwd,default_tools_approval_mode,startup_timeout_sec,tool_timeout_sec}` em
# https://github.com/openai/codex/blob/rust-v0.175.0/codex-rs/core/config.schema.json ; o formato do `hooks.json` em https://learn.chatgpt.com/docs/hooks . `agents.max_depth`
# saiu (12/12): só vale na V1 e dava a ideia falsa de um teto. `onFailure: "block"` (desde a 0.173.0, protocol/src/hooks.rs) para quem não pode falhar calado.
PORTA_DO_CODEX = MOTOR / "porta-de-entrada" / "codex"

# O esforço de raciocínio de cada família: `effort:` nos agentes chamados do Claude Code (o ATLAS fica com o esforço que o dono escolhe na conversa).
# No Codex (`model_reasoning_effort`), todas as famílias usam esforço alto.
ESFORCO_POR_FAMILIA = {"Astra": "high", "Sol": "medium", "Terra": "medium"}
ESFORCO_NO_CODEX = {familia: "high" for familia in ESFORCO_POR_FAMILIA}


def esforco_no_claude_code(agente: dict) -> str:
    """O Sonnet sempre usa esforço alto no Claude Code.
    Os outros modelos seguem a família. Na porta do Codex vale `ESFORCO_NO_CODEX`."""
    return "high" if agente["modelo"] == "sonnet" else ESFORCO_POR_FAMILIA[agente["família no Codex"]]


# Quem muda de modelo da Camada 5 em diante, no Claude Code; até a 4 vale a tabela de agentes.md. Quem acerta a chamada
# é a trava (`acerto_do_modelo`), pelos pares que o mapa leva.
MODELO_DA_CAMADA_5_EM_DIANTE = {"pesquisador": "sonnet"}


def modelos_por_camada(agentes: list[dict]) -> dict:
    """Os dois pares de cada papel que muda: {papel: {"ate_a_4": {model, effort}, "da_5_em_diante": {model, effort}}}."""
    def par(agente: dict) -> dict:
        return {"model": agente["modelo"], "effort": esforco_no_claude_code(agente)}

    return {a["nome"]: {"ate_a_4": par(a), "da_5_em_diante": par({**a, "modelo": MODELO_DA_CAMADA_5_EM_DIANTE[a["nome"]]})}
            for a in agentes if a["nome"] in MODELO_DA_CAMADA_5_EM_DIANTE}


PASTA_NO_MODELO, PYTHON_NO_MODELO = "{{PASTA_DO_PRODUTO}}", "{{PYTHON}}"
CODEX_ADENDO = (
    "\n\n---\n\n## No Codex (o motor do Delta-11)\n"
    "As ferramentas desta página têm outro nome no Codex; o terminal do Codex está desligado e tudo passa pelo servidor `delta11` (o vigia carimba cada pedido):\n"
    "- Read, Grep, Glob, Write, Edit: `ler`, `buscar`, `listar`, `escrever`, `editar` do servidor `delta11` (`caminho`, `padrao`...). Para mudar arquivos de texto existentes, `apply_patch` também vale, na mesma regra de lugar.\n"
    "- Bash: `terminal` (`comando`). `sh esteira <papel> <arquivos>`: `esteira` com `argumentos` (a lista, um por item). A caixa do produto e a tela do app: `caixa_do_produto` e `tela_do_app`, também com `argumentos`.\n"
    "- Agent (chamar um papel): `spawn_agent` com `agent_type` (o nome do papel, como `cronos`), `task_name` (um nome curto sem espaço), `message` (a ordem inteira: o agente não vê esta conversa) e `fork_turns: \"none\"` (sem ele, a trava barra). Guarde o identificador devolvido. Esperar: `wait_agent`; ver os que existem: `list_agents`. SendMessage: `send_message`; para acordar agente encerrado, `followup_task` (V2); `target` é o identificador ou nome completo devolvido (a conversa principal é `/root`). Parar: `stop_agent` (V3), `interrupt_agent` (V2) ou `close_agent` (V1). Use os nomes e argumentos expostos pela ferramenta deste Codex.\n"
    "- Ao chamar CRONOS, declare o quadro no `task_name`: `quadro_<pasta_com_sublinhados>__<identificador>`, por exemplo `quadro_camada_2__retomada` para `.delta-11/quadro/camada-2/`. A pasta precisa existir (menos duas: a reaberta, com a decisão registrada na origem, como diz o modelo de abertura, e o nome `quadro_<destino_com_sublinhados>__reabertura`; e o pedido pequeno, `quadro_pedido_<nome>__pedido`); troque cada hífen por sublinhado e use letras minúsculas/números no identificador. Mantenha também a pasta na mensagem. O Codex pode cifrar a mensagem antes do vigia: este nome explícito permite conferir e acompanhar o alvo. Texto legível divergente recusa; todas as permissões continuam valendo. Na medição da Camada 7, o CRONOS da reaberta segue a decisão registrada conforme o modelo de abertura. Para a partida cifrada, use `quadro_<destino_com_sublinhados>__reabertura`. Em mensagem legível, envie só o caminho da decisão ou um link para ele. Uma retomada cifrada sem finalidade verificável aguarda.\n"
    "- O relógio: o `relogio` do servidor dá a hora do motor, e cada ferramenta depois dela também a traz. A trava barra o que o papel não pode, com a frase do motivo: não tente outro caminho.\n"
)
# Só nos agentes chamados (13/12): o Codex junta a toda conversa o `AGENTS.md` da casa dele, sem chave para tirar; no Claude Code, o agente chamado nasce sem
# as instruções pessoais (`omitClaudeMd`) e o ATLAS as lê. Igual nas duas portas: o ATLAS não recebe esta linha.
CODEX_SO_A_PAGINA = ("- O Codex junta a esta página as instruções pessoais do dono (o `AGENTS.md` da casa do Codex): aqui não valem. Vale esta página, o `AGENTS.md` do "
                     "produto e as regras do Delta-11; se aquele arquivo pedir outro jeito, outra ferramenta ou outra pasta, siga esta página.\n")
# Cópias pela esteira (Codex): o Codex não cria a cópia isolada de um agente chamado; quem a cria é a esteira, e quem a pede é quem chama candidatas (rotas.md; hoje, o CRONOS).
CODEX_COPIAS = ("- A cópia de cada candidata: `esteira` com `argumentos` = `[\"{papel}\", \"--nova-copia\", \"<nome>\"]` (nome com letras, números e hífen); ela devolve `CAMINHO: .claude/worktrees/<nome>`. "
                "Chame a candidata com `spawn_agent` e passe esse caminho: ela trabalha pelo servidor com `pasta` = o caminho.\n")
# O trabalho parado na mesa (issue #22, 22/12): no Codex, o `sh esteira cronos --na-mesa` da página do CRONOS vai pela ferramenta `esteira`.
CODEX_PENDENTE = "- O trabalho parado na mesa: `esteira` com `argumentos` = `[\"cronos\", \"--na-mesa\"]` (só mostra; nada entra).\n"
ATLAS_ALERTA_DO_CODEX = (
    "Se o aviso de abertura do motor (um texto que começa com \"" + INICIO_DO_AVISO_DE_ABERTURA + "\") não chegou, a inicialização ainda não está comprovada: não trabalhe no produto. "
    "Pode chamar apenas `relogio` do servidor delta11 para diagnosticar. Se faltar carimbo, confira a confiança da pasta e os vigias; se funcionar, isso prova o conector e o PreToolUse, não o SessionStart nem todos os vigias. "
    "Não diga que falta aprovação sem conferir. `/hooks` é do terminal interativo do Codex; no chat do Orca, use Continuar no terminal para essa conferência. "
    "Peça só a aprovação que aparecer como necessária e depois confira numa sessão nova. Confiança pertence à casa/configuração do Codex em uso; outra casa ou uma definição de gancho alterada pode exigir nova revisão.\n\n")


def corpo_do_agente(agente: dict, lugares: list[dict], rotas: list[dict]) -> str:
    """O texto do agente sem o frontmatter do Claude Code: a página do papel mais o que o motor acrescenta."""
    texto = montar(agente, lugares, rotas)[0]
    return re.sub(r"\A---\n.*?\n---\n\n", "", texto, count=1, flags=re.DOTALL)


def toml_de_texto(texto: str) -> str:
    """Um texto em várias linhas como texto literal do TOML (nada é interpretado: barras e aspas ficam como estão)."""
    if "'''" in texto:
        raise SystemExit("o texto de um agente tem três aspas simples seguidas: não cabe num texto literal do TOML")
    return "'''\n" + texto.rstrip() + "\n'''"


def toml_curto(texto: str) -> str:
    return json.dumps(texto, ensure_ascii=False)  # um texto curto de uma linha: as aspas do JSON valem como as do TOML


def comando_do_vigia(programa: str) -> str:
    return f'{PYTHON_NO_MODELO} -B "{PASTA_NO_MODELO}/.claude/hooks/delta-11/{programa}" codex'


def texto_do_hooks_do_codex() -> str:
    """`.codex/hooks.json`: os mesmos vigias do Claude Code (porta-de-entrada/settings.json), com o programa dito no fim do comando. A trava e o
    aviso de abertura param a ação se o próprio vigia quebrar (`onFailure: "block"`); o dos defeitos nunca prende a conversa por um defeito dele."""
    def vigia(programa: str, tempo: int, parar_na_falha: bool = False) -> dict:
        gancho = {"type": "command", "command": comando_do_vigia(programa), "timeout": tempo}
        return {**gancho, "onFailure": "block"} if parar_na_falha else gancho
    return json.dumps({
        "description": "delta-11 v7: escrito pelo instalador do motor; o --atualizar o troca.",
        "hooks": {
            "PreToolUse": [{"matcher": "*", "hooks": [vigia("trava.py", 60, parar_na_falha=True)]}],
            "PostToolUse": [{"matcher": "*", "hooks": [vigia("relogio.py", 30)]}],
            "SessionStart": [{"matcher": "startup|resume|clear|compact|fork",
                              "hooks": [vigia("situacao.py", 60, parar_na_falha=True), vigia("defeitos_do_delta_11.py", 30)]}],
            "SubagentStart": [{"matcher": "cronos|arquiteto", "hooks": [vigia("cronos-vivo.py", 30)]}],
            "SubagentStop": [{"matcher": "documentador", "hooks": [vigia("guardar-registro.py", 60)]},
                             {"matcher": "cronos", "hooks": [vigia("cronos-vivo.py", 30), vigia("guardar-registro.py", 60)]},
                             {"matcher": "arquiteto", "hooks": [vigia("cronos-vivo.py", 30)]}],
            "UserPromptSubmit": [{"hooks": [vigia("defeitos_do_delta_11.py", 30)]}],
            "Stop": [{"hooks": [vigia("defeitos_do_delta_11.py", 30)]}],
        }}, ensure_ascii=False, indent=1) + "\n"


def texto_do_config_do_codex(atlas: dict, lugares: list[dict], rotas: list[dict]) -> str:
    """`.codex/config.toml`: o ATLAS na conversa principal (`developer_instructions`), os agentes chamados da versão 2, o terminal do Codex desligado e o servidor do Delta-11."""
    instrucoes = ATLAS_ALERTA_DO_CODEX + corpo_do_agente(atlas, lugares, rotas) + CODEX_ADENDO
    return (
        "# delta-11 v7: escrito pelo instalador do motor; o --atualizar o troca (o que o dono já tinha fora destas marcas é mantido).\n"
        "# BEGIN delta-11\n"
        f"developer_instructions = {toml_de_texto(instrucoes)}\n\n"
        "[features]\n"
        "multi_agent_v2 = true\n"
        "shell_tool = false\n\n"
        "[agents]\n"
        "max_concurrent_threads_per_session = 6\n\n"
        "[mcp_servers.delta11]\n"
        f"command = {toml_curto(PYTHON_NO_MODELO)}\n"
        f"args = [\"-I\", \"-B\", {toml_curto(PASTA_NO_MODELO + '/.claude/hooks/delta-11/servidor-mcp.py')}, \"--carimbo\"]\n"
        f"cwd = {toml_curto(PASTA_NO_MODELO)}\n"
        "default_tools_approval_mode = \"approve\"\n"
        "startup_timeout_sec = 30\n"
        "tool_timeout_sec = 3600\n"
        "# END delta-11\n")


def texto_do_agente_do_codex(agente: dict, lugares: list[dict], rotas: list[dict]) -> str:
    """`.codex/agents/<papel>.toml`: name, description, a página (`developer_instructions`), o esforço e o terminal do Codex desligado."""
    corpo = corpo_do_agente(agente, lugares, rotas)
    return (
        "# delta-11 v7: escrito pelo instalador do motor; o --atualizar o troca.\n"
        f"name = {toml_curto(agente['nome'])}\n"
        f"description = {toml_curto(agente['quando usar'])}\n"
        f"# família do modelo: {agente['família no Codex']}\n"
        f"model_reasoning_effort = {toml_curto(ESFORCO_NO_CODEX[agente['família no Codex']])}\n"
        f"developer_instructions = {toml_de_texto(corpo + CODEX_ADENDO + CODEX_SO_A_PAGINA + (CODEX_COPIAS.replace('{papel}', agente['nome']) if agente['nome'] in {r['quem'] for r in rotas if r['jeito'] == 'cópia isolada'} else '') + (CODEX_PENDENTE if agente['nome'] == 'cronos' else ''))}\n\n"
        "[features]\n"
        "shell_tool = false\n")


def arquivos_do_codex(agentes: list[dict], lugares: list[dict], rotas: list[dict]) -> dict[Path, str]:
    """Tudo que o motor gera para o Codex, por caminho: o instalador copia estes modelos para `.codex/` do produto."""
    saida = {PORTA_DO_CODEX / "hooks.json": texto_do_hooks_do_codex(),
             PORTA_DO_CODEX / "config.toml": texto_do_config_do_codex(next(a for a in agentes if a["nome"] == "atlas"), lugares, rotas)}
    for a in agentes:
        saida[PORTA_DO_CODEX / "agents" / f"{a['nome']}.toml"] = texto_do_agente_do_codex(a, lugares, rotas)
    return saida


# Os vigias do Claude Code que o Codex não tem como ter (evento, programa). Hoje nenhum: todo vigia de um vale no outro.
SO_NO_CLAUDE_CODE: set[tuple[str, str]] = set()


def vigias_por_evento(ganchos: dict) -> dict[tuple[str, str], bool]:
    """(evento, programa) -> se o vigia para a ação quando ele mesmo quebra. O programa é o arquivo .py no comando."""
    achados: dict[tuple[str, str], bool] = {}
    for evento, grupos in ganchos.items():
        for grupo in grupos:
            for gancho in grupo.get("hooks", []):
                programa = re.search(r"delta-11/([\w-]+\.py)", gancho.get("command", ""))
                if programa:
                    chave = (evento, programa.group(1))
                    achados[chave] = achados.get(chave, False) or gancho.get("onFailure") == "block"
    return achados


def diferencas_entre_as_portas(hooks_do_codex: str) -> list[str]:
    """Todo vigia do Claude Code (porta-de-entrada/settings.json) tem o seu igual no Codex, no mesmo evento, e quem para na falha lá para aqui.
    Sem esta conferência, um vigia ligado só no Claude Code passava calado (foi assim com os defeitos do Delta-11, em 12/12)."""
    claude = vigias_por_evento(json.loads((MOTOR / "porta-de-entrada" / "settings.json").read_text(encoding="utf-8")).get("hooks", {}))
    codex = vigias_por_evento(json.loads(hooks_do_codex).get("hooks", {}))
    problemas = []
    for (evento, programa), para in sorted(claude.items()):
        if (evento, programa) in SO_NO_CLAUDE_CODE:
            continue
        if (evento, programa) not in codex:
            problemas.append(f"o vigia {programa} ({evento}) está no Claude Code e falta no Codex (texto_do_hooks_do_codex)")
        elif para and not codex[(evento, programa)]:
            problemas.append(f"o vigia {programa} ({evento}) para a ação na falha no Claude Code e não no Codex (onFailure)")
    return problemas


def main() -> int:
    conferir = "--conferir" in sys.argv
    if len(sys.argv) > 1 and not conferir:
        print(__doc__)
        return 0 if sys.argv[1] in ("-h", "--help") else 2
    agentes = tabela(MOTOR / "agentes.md")
    lugares, rotas = ler_lugares(agentes), ler_rotas(agentes)
    v = valores()
    por_pagina = v["palavras_por_pagina"][0]
    limite_pagina, limite_motor = v["pagina_papel_max"][0] * por_pagina, v["motor_max"][0] * por_pagina
    leitura, brief = v["leitura_max"][0] * por_pagina, v["brief_max"][0] * por_pagina
    problemas, esperados = [], {"lugares.json"}
    # O brief do BACK e do SHIELD leva um recorte da Luz, o contrato da esteira e as linhas das leis da camada (carga.md):
    # para o trabalho, sobra ao menos meia página na camada que tem mais linhas.
    contrato = len((MOTOR / "modelos" / "esteira.md").read_text(encoding="utf-8").split())
    por_camada: dict[str, int] = {}
    for linha in (REGRAS / "modelos" / "leis-do-produto.md").read_text(encoding="utf-8").splitlines():
        celulas = [c.strip() for c in linha.strip().strip("|").split("|")]
        if len(celulas) == 3 and re.search(r"\d", celulas[2]):
            for camada in re.findall(r"\d+", celulas[2]):
                por_camada[camada] = por_camada.get(camada, 0) + len(linha.split())
    leis = max(por_camada.values(), default=0)
    sobra = brief - contrato - leis
    if sobra < por_pagina // 2:
        problemas.append(f"brief do BACK e do SHIELD: contrato ({contrato}) + linhas das leis ({leis}) deixam {sobra} palavras do brief_max para o recorte da Luz e o trabalho")
    for a in agentes:
        nome = f"{a['nome']}.md"
        esperados.add(nome)
        texto, palavras_pagina, palavras_motor = montar(a, lugares, rotas)
        sem_teto = a["nome"] in SEM_TETO_DE_PALAVRAS
        # O CRONOS tem os tetos dele, em palavras.
        da_pagina = v.get(f"pagina_{a['nome']}_max", (limite_pagina, ""))[0]
        do_motor = v.get(f"motor_{a['nome']}_max", (limite_motor, ""))[0]
        if palavras_pagina > da_pagina and not sem_teto:
            problemas.append(f"{nome}: a página tem {palavras_pagina} palavras (limite {da_pagina})")
        if palavras_motor > do_motor and not sem_teto:
            problemas.append(f"{nome}: o motor acrescenta {palavras_motor} palavras (limite motor_max, {do_motor})")
        if a["nome"] in CONSTRUTORES and palavras_pagina + palavras_motor + brief > leitura:
            problemas.append(f"{nome}: página + motor + brief_max passam de leitura_max ({leitura} palavras)")
        alvo = SAIDA / nome
        if conferir:
            if not alvo.is_file() or alvo.read_text(encoding="utf-8") != texto:
                problemas.append(f"{nome} desatualizado (rode montar-agentes.py)")
        else:
            SAIDA.mkdir(exist_ok=True)
            alvo.write_text(texto, encoding="utf-8")
            print(f"{nome:22s} página {palavras_pagina:5d} + motor {palavras_motor:4d} palavras")
    texto_agents = texto_do_agents_md()
    if conferir:
        if not AGENTS_MD.is_file() or AGENTS_MD.read_text(encoding="utf-8") != texto_agents:
            problemas.append("porta-de-entrada/AGENTS.md desatualizado (rode montar-agentes.py)")
    else:
        AGENTS_MD.write_text(texto_agents, encoding="utf-8")
    texto_mapa = mapa(agentes, lugares, rotas)
    if conferir:
        if not MAPA.is_file() or MAPA.read_text(encoding="utf-8") != texto_mapa:
            problemas.append("lugares.json desatualizado (rode montar-agentes.py)")
    else:
        MAPA.write_text(texto_mapa, encoding="utf-8")
    do_codex = arquivos_do_codex(agentes, lugares, rotas)
    problemas += diferencas_entre_as_portas(do_codex[PORTA_DO_CODEX / "hooks.json"])
    for caminho, conteudo in do_codex.items():
        if conferir:
            if not caminho.is_file() or caminho.read_text(encoding="utf-8") != conteudo:
                problemas.append(f"porta-de-entrada/codex/{caminho.relative_to(PORTA_DO_CODEX).as_posix()} desatualizado (rode montar-agentes.py)")
        else:
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text(conteudo, encoding="utf-8")
    if PORTA_DO_CODEX.is_dir():
        problemas += [f"porta-de-entrada/codex/{a.relative_to(PORTA_DO_CODEX).as_posix()} sem agente em agentes.md" for a in sorted(PORTA_DO_CODEX.rglob("*"))
                      if a.is_file() and a not in do_codex]
    sobra = sorted(p.name for p in SAIDA.iterdir() if p.name not in esperados) if SAIDA.is_dir() else []
    problemas += [f"{s} sem agente em agentes.md" for s in sobra]
    for modelo in (MOTOR / "modelos").glob("*.md"):
        for achado in re.findall(r"linhas/[^\s`)]+", modelo.read_text(encoding="utf-8")):
            if not re.fullmatch(r"linhas/<nome>-<n>\.md", achado):
                problemas.append(f"modelos/{modelo.name}: nome de linha fora do padrão linhas/<nome>-<n>.md ({achado})")
    if problemas:
        print("BLOQUEADO — " + "; ".join(problemas))
        return 1
    print(f"OK — {len(agentes)} agentes e o mapa da trava em dia.")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
