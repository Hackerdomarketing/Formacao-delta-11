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
import types
from pathlib import Path

MOTOR = Path(__file__).resolve().parent.parent
V7 = MOTOR.parent
REGRAS = V7 / "02-regras"
PAGINAS = REGRAS / "paginas"
SAIDA = MOTOR / "agentes"
MAPA = SAIDA / "lugares.json"
AGENTS_MD = MOTOR / "porta-de-entrada" / "AGENTS.md"
PORTA_DO_KIMI = MOTOR / "porta-de-entrada" / "kimi"  # Etapa 2 — Kimi Code: o que se gera para ele; vigia.py e os atalhos moram aqui, escritos à mão
PORTA_DO_KILO = MOTOR / "porta-de-entrada" / "kilo"  # Etapa 4 — Kilo: o que se gera para ele; o plugin e os atalhos moram aqui, escritos à mão
CONSTRUTORES = ["vault", "engine", "front", "pixel", "form", "back", "shield"]
CODIGO_E_COPIAS = "o código do produto e as cópias das candidatas (`.claude/worktrees/`)"
SO_OLHAM = ("atlas", "cronos")  # terminal vigiado só para conferir (decisão do Rafa, 2026-11-21)
# Quem mexe no código lê só o brief, o código e estes lugares (a carga dele); listar o resto só gastaria leitura.
# A caixa de areia barra o terminal de todos aqui (relativo à raiz do produto); a configuração da pasta usa esta lista.
NAO_GRAVA_PELO_TERMINAL = [".delta-11", ".git", "esteira", "CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".mcp.json", ".gitignore", ".worktreeinclude", ".claude/rules", ".claude/CLAUDE.md", ".codex", ".kimi-code", ".kilo", "delta11-kimi", "delta11-kimi.cmd",
                           ".claude/worktrees/*/.claude", ".claude/worktrees/*/.delta-11"]  # nas cópias das candidatas, a trava e as linhas delas
# Segredos e o teste guardado: o terminal de ninguém os lê (a ferramenta de ler, a trava confere quem pode).
# O jeito de rodar o produto: o único comando, além da esteira, que roda fora da caixa de areia do Claude Code.
CAIXA_DO_PRODUTO = "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py"
# Ver e usar a janela de um app de Mac: também fora da caixa de areia, só para quem constrói e quem confere o app.
TELA_DO_APP = "python3 -I -B .claude/hooks/delta-11/tela-do-app.py"
PORTAS_DO_ATLAS = "python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py"
USAM_AS_PORTAS = ["atlas"]  # o disco e o GitHub, que a caixa não alcança (decisão do Rafa, 2026-11-22)
USAM_A_TELA = ["revisor"]  # a tela do Mac do dono: só quem confere usando, na hora que ele libera; quem constrói prova pelo código
# Também as chaves pessoais de quem usa o computador: a rede da caixa do produto é livre.
NAO_LE_PELO_TERMINAL = [".delta-11/teste-guardado", ".delta-11/cofre", ".delta-11/leitor", "~/.claude", "~/.ssh", "~/.aws", "~/.gnupg", "~/.netrc", "~/.docker/config.json", "~/.secretctl", "~/.codex", "~/.kimi-code", "~/.delta-11"]
# Etapa 4 — Kilo: os atalhos dele ninguém grava; o login, a configuração pessoal e as conversas dele (a chave da IA fica lá) o terminal de ninguém lê.
NAO_GRAVA_PELO_TERMINAL += ["delta11-kilo", "delta11-kilo.cmd"]
# A porta do MiniMax (o Codex com o MiniMax): os atalhos dela ninguém grava (a casa dela, ~/.delta-11/codex-minimax, já está em "o terminal não lê", pelo ~/.delta-11).
NAO_GRAVA_PELO_TERMINAL += ["delta11-minimax", "delta11-minimax.cmd"]
NAO_LE_PELO_TERMINAL += ["~/.local/share/kilo", "~/.config/kilo", "~/.kilocode", "~/.kilo"]
LE_QUEM_MEXE_NO_CODIGO = {"`.delta-11/esteira/`", "`.delta-11/regras/enderecos.txt`", "`.delta-11/regras/`", "`.delta-11/estado/`", "`.delta-11/motor/`", "`.delta-11/cofre/`", "`.delta-11/quadro/<X>/`"}
# As portas por onde um programa de agentes entra no produto, e onde cada uma instala a página do ATLAS (a conversa principal, sem página de papel).
# Hoje só o Claude Code; o Codex, o Kimi Code e o Kilo entram nas etapas deles (o instalador recusa as que ainda não existem).
PORTAS = {"claude-code": ("Claude Code", ".claude/agents/atlas.md"),
          "codex": ("Codex", ".codex/config.toml")}  # Etapa 1 — Codex
PORTAS["kimi"] = ("Kimi Code", ".kimi-code/agents/atlas.md")  # Etapa 2 — Kimi Code
PORTAS["kilo"] = ("Kilo", ".kilo/agents/atlas.md")  # Etapa 4 — Kilo
PROGRAMAS_QUE_VEM_DEPOIS = ("Codex", "Kimi Code", "Kilo")
INICIO_DO_AVISO_DE_ABERTURA = "Situação do produto, contada pelo motor do Delta-11"  # como situacao.py abre o aviso que o ATLAS recebe ao abrir a conversa
CABECALHO_CORPO = "Você é o {papel} do Delta-11 v7. A sua página está abaixo: siga só ela. Os números estão ao lado de cada nome, entre parênteses; cada página tem {palavras} palavras (conte as do que você escreve).\n\n"

_spec = importlib.util.spec_from_file_location("gerar", REGRAS / "ferramentas" / "gerar-paginas.py")
gerar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gerar)


def texto_do_agents_md() -> str:
    """O AGENTS.md neutro do produto (o que Codex, Kimi Code e Kilo leem): o instalador o escreve em todo produto, em `porta-de-entrada/`.
    Nunca diz "você é o ATLAS" a todos: só a conversa principal, sem página de papel, é o ATLAS; quem tem página de papel segue só ela."""
    paginas = "\n".join(f"  - {nome}: `{pagina}`" + (" (o campo `developer_instructions`)" if nome == "Codex" else "") for nome, pagina in PORTAS.values())
    faltam = [n for n in PROGRAMAS_QUE_VEM_DEPOIS if n not in {nome for nome, _ in PORTAS.values()}]
    pendentes = (f"  - {', '.join(faltam[:-1])} e {faltam[-1]}: a página entra quando a porta deles for instalada" if len(faltam) > 1 else f"  - {faltam[0]}: a página entra quando a porta dele for instalada"
                 ) + " (as portas desta pasta estão em `.delta-11/motor/VERSAO`, campo `portas`).\n\n" if faltam else "\n"
    return (
        "<!-- delta-11 v7: escrito pelo instalador do motor; o --atualizar o troca -->\n"
        "# O Delta-11 v7 está instalado nesta pasta\n\n"
        "Esta pasta é um produto construído pelo Delta-11 v7: um time de agentes com papéis separados (ATLAS, CRONOS, FRONT, BACK e outros). "
        "O que cada papel pode escrever e ler é decidido pelos vigias do Delta-11 (`.claude/hooks/delta-11/`), não por este arquivo.\n\n"
        "Quem é você aqui:\n"
        "- Se você tem uma página de papel (foi chamado como FRONT, BACK, CRONOS, Revisor ou outro agente), siga só essa página. Nada neste arquivo a muda.\n"
        "- Só a conversa principal, a que não tem página de papel, é o ATLAS: ela conversa com o dono. A página do ATLAS, em cada programa:\n"
        f"{paginas}\n"
        f"{pendentes}"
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


def trecho_do_motor(agente: dict, lugares: list[dict], rotas: list[dict]) -> str:
    nome = agente["nome"]
    linhas = ["## Onde você escreve e lê (o motor do Delta-11)"]
    marcas = re.search(r"^\*\*Marcas:\*\*.*$", (MOTOR / "rotas.md").read_text(encoding="utf-8"), re.M).group(0)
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
                                   "só nas pastas do seu território (`.delta-11/regras/enderecos.txt`; sem esse arquivo, todo o código, `.gitignore` inclusive)."))
                else:
                    escreve.append(f"- {l['lugar']}: {l['o_que_e']}.")
            elif pode_ler(nome, l) and l["lugar"] not in ("o código do produto", "`.delta-11/`", "`.claude/`", "`.git/`") and (
                    nome not in CONSTRUTORES + ["scout"] or l["lugar"] in LE_QUEM_MEXE_NO_CODIGO):
                le.append(l["lugar"])
        linhas += ["Você escreve só em (a trava barra o resto):", *escreve]
        # Quem lê quase tudo (o ATLAS, o CRONOS...): a lista curta do que NÃO lê diz o mesmo em menos palavras. Só quando alcança as três pastas
        # que as listas pulam (`.delta-11/`, `.claude/`, `.git/`) e o código, senão "todo o resto" seria mentira.
        nao_le = [l["lugar"] for l in lugares if not pode_escrever(nome, l) and not pode_ler(nome, l)]
        especiais = [l for l in lugares if l["lugar"] in ("o código do produto", "`.delta-11/`", "`.claude/`", "`.git/`")]
        if nome not in CONSTRUTORES + ["scout"] and all(pode_ler(nome, l) for l in especiais) and len(nao_le) * 3 < len(le):
            linhas.append("Fora daí, você lê tudo (o código e `.claude/worktrees/` inclusive) menos " + ", ".join(nao_le) + "; a trava os barra.")
        else:
            if nome not in CONSTRUTORES + ["scout"]:
                le.append(CODIGO_E_COPIAS)
            if le:
                linhas.append("Você lê também: " + ", ".join(le) + ".")
            if any(not pode_ler(nome, l) for l in lugares):
                linhas.append("A trava barra a leitura do que não está nestas listas" + (", fora o código." if nome in CONSTRUTORES + ["scout"] else "."))
    if nome in SO_OLHAM:  # o ATLAS e o CRONOS: o terminal vigiado só para conferir, sem rodar o produto (as linhas longas da caixa não são para eles)
        linhas.append("Terminal vigiado, só para olhar (a trava barra gravar, apagar e o git; no Mac, busque com `grep -rn`)."
                      + (f" Fora da caixa, sozinho na linha, na raiz, rode você: `{PORTAS_DO_ATLAS}` `disco`, `liberar-disco <sobra>` (após o \"pode\" do dono), "
                         "`repositorio <conta>/<nome>`." if nome in USAM_AS_PORTAS else ""))
    elif agente["terminal"] in ("vigiado", "livre"):
        linhas.append("A hora da sua linha (Atualizado), tire-a do terminal (`date '+%Y-%m-%d %H:%M'`); nunca a escreva de cabeça.")
        linhas.append("No Mac, quem tem terminal não tem as ferramentas Grep e Glob: busque pelo terminal, com o caminho de uma pasta do código (`grep -rn texto src/`).")
    if nome in SO_OLHAM:
        pass
    elif agente["terminal"] == "vigiado":
        linhas.append("Pelo terminal, a trava barra gravar arquivo e mexer no git" + (" e tocar em `.delta-11/`" if nome in ("revisor", "destruidor") else "") + "; testes e o produto rodam à vontade.")
    elif agente["terminal"] == "livre":
        linhas.append("O terminal grava só no código do produto e nos caches das ferramentas (a caixa de areia barra `.delta-11/` e os arquivos de controle da raiz).")
    if agente["terminal"] in ("vigiado", "livre") and nome not in SO_OLHAM:
        olhar = " olhar" if agente["terminal"] == "vigiado" else ""
        linhas.append("Rodar o produto (testes, navegador de teste, servidor, banco, as ferramentas dos serviços como `gh` e `supabase`): sozinho na linha, na pasta em que você trabalha, `" + CAIXA_DO_PRODUTO + olhar + " <comando>` (para encadear, o comando é `sh -c '<comandos>'`); a cópia de uma candidata, da raiz: `" + CAIXA_DO_PRODUTO + olhar + " --raiz .claude/worktrees/<cópia> <comando>`, que roda dentro dela. Fora dela o navegador não abre e o banco não conecta; dentro, ela lê o `.env` e nunca grava em `.git/`, `.delta-11/` nem `.claude/`. O `ps` não roda em caixa nenhuma: `pgrep -fl` e `pkill -f` pela caixa.")
        if olhar:
            linhas.append("Com `olhar`, a pasta fica só para ler: a montagem grava só no que o git ignora. Os seus roteiros de ataque ou de teste: escreva-os em `.rascunho/<seu-nome>-<n>.<extensão>` pela ferramenta de escrever e rode-os pela caixa (de lá eles acham as dependências do produto); um programa na linha, `node -e '...'`, também serve.")
    if nome in USAM_A_TELA:
        linhas.append("A janela do app de Mac (o `app:` dos comandos da esteira), sozinha na linha, na raiz: `" + TELA_DO_APP + " <ação>` (`abrir`, `ver`, `foto` em `.rascunho/`, `clicar \"<rótulo>\"`, `digitar \"<texto>\"`, `tecla`, `atalho`, `fechar`).")
    if nome in CONSTRUTORES:
        linhas.append("Entregar à esteira: na raiz do produto, exatamente `sh esteira <seu-nome> <os arquivos que você mudou>` (o nome do papel, como `front`, não o da sua linha; quando o brief manda entregar junto com outro território: `sh esteira <seu-nome>,<o-outro> <os arquivos dos dois>`) (sem `cd`, redirecionamento nem `$(...)` na mesma linha); ela responde por último ENTROU ou RECUSOU, com o motivo, e guarda o relato inteiro em `.delta-11/esteira/`. Ela pode demorar: chame-a com o maior tempo do terminal (`timeout` 600000); se ela for para segundo plano, não encerre antes da resposta (leia o relato dela até a última linha). A história do git é só da esteira: o terminal de ninguém grava em `.git/`. Numa cópia isolada, deixe o trabalho sem commit; a esteira o pega da cópia.")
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
            chamam.setdefault(r["quem"], []).append(r["quando"])
    if chamam:
        linhas.append("- **Quem te chama ou te manda recado:** " + "; ".join(f"{q.upper()} ({'; '.join(qs)})" for q, qs in chamam.items()) + ".")
    if not minhas:
        linhas.append("- Você não chama ninguém.")
    return gerar.com_valores("\n".join(linhas))


def montar(agente: dict, lugares: list[dict], rotas: list[dict]) -> tuple[str, int, int]:
    principal = agente["nome"] == "atlas"
    frente = ["---", f"name: {agente['nome']}", f"description: {json.dumps(agente['quando usar'], ensure_ascii=False)}",
              f"tools: {agente['ferramentas']}", f"model: {agente['modelo']}"]
    if not principal:
        frente += ["permissionMode: auto", "omitClaudeMd: true"]
    frente += [f"color: {agente['cor']}", "---"]
    papel_arquivo = PAGINAS / f"{agente['papel'].upper()}.md"
    if papel_arquivo.is_file():
        pagina = re.sub(r"^<!-- GERADO.*?-->\n\n", "", papel_arquivo.read_text(encoding="utf-8"))
        corpo = CABECALHO_CORPO.format(papel=agente["papel"], palavras=valores()["palavras_por_pagina"][0]) + pagina.rstrip()
    else:
        corpo = (MOTOR / f"corpo-do-{agente['nome']}.md").read_text(encoding="utf-8").rstrip()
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
    texto = (MOTOR / "agentes.md").read_text(encoding="utf-8").split("## Ferramentas de fora", 1)
    if len(texto) != 2:
        raise SystemExit("agentes.md: falta a seção \"Ferramentas de fora\"")
    listas = {m.group(1).replace(" ", "_"): nomes(m.group(2)) for m in re.finditer(r"^- \*\*([a-z ]+):\*\* (.+)$", texto[1], re.MULTILINE)}
    for chave in ("ver", "ver_pelo_computer_do_navegador", "programas_proibidos"):
        if not listas.get(chave):
            raise SystemExit(f"agentes.md: a seção \"Ferramentas de fora\" não traz a lista **{chave.replace('_', ' ')}:**")
    return {"servidores": servidores, **{k: listas[k] for k in ("ver", "ver_pelo_computer_do_navegador", "programas_proibidos")}}


def mapa(agentes: list[dict], lugares: list[dict], rotas: list[dict]) -> str:
    v = valores()
    return json.dumps({
        "aviso": "GERADO por v7/03-motor/ferramentas/montar-agentes.py a partir de lugares.md, rotas.md e agentes.md. Não edite.",
        "construtores": CONSTRUTORES,
        "agentes": {a["nome"]: {"terminal": a["terminal"], "so_le_em": a["só lê em"].strip("`") if a["só lê em"] != "—" else ""} for a in agentes},
        "lugares": [{k: l[k] for k in ("lugar", "regex", "fixo", "escreve", "le")} for l in lugares],
        "rotas": [{k: r[k] for k in ("quem", "chama", "jeito")} for r in rotas if r["jeito"] != "pela resposta"],
        "lugares_que_o_terminal_nao_grava": NAO_GRAVA_PELO_TERMINAL,
        "silencio_max_minutos": v["silencio_max"][0],
        "travado_max_minutos": v["travado_max"][0],
        "cronos_nascer_max_segundos": v["cronos_nascer_max"][0],
        "espaco_livre_min_gb": v["espaco_livre_min"][0],
        "tela_liberada_max_horas": v["tela_liberada_max"][0],
        "lugares_que_o_terminal_nao_le": NAO_LE_PELO_TERMINAL,
        "caixa_do_produto": CAIXA_DO_PRODUTO,
        "tela_do_app": TELA_DO_APP,
        "usam_a_tela": USAM_A_TELA,
        "portas_do_atlas": PORTAS_DO_ATLAS,
        "usam_as_portas": USAM_AS_PORTAS,
        "ferramentas_de_fora": ferramentas_de_fora(agentes),
    }, ensure_ascii=False, indent=1) + "\n"


# ---------- Etapa 1 — Codex: a configuração que o instalador copia para `.codex/` do produto ----------
# Os arquivos de `porta-de-entrada/codex/` são MODELOS: `{{PASTA_DO_PRODUTO}}` e `{{PYTHON}}` são trocados pelo instalador (no hooks.json, depois de ler o JSON; no
# TOML, pelo caminho com barras normais). Formato conferido no Codex 0.170.0 (marca rust-v0.170.0): `features.multi_agent_v2` (booleano ou tabela), `features.shell_tool`,
# `agents.max_depth` (só V1), `agents.max_concurrent_threads_per_session`, `mcp_servers.<id>.{command,args,cwd,default_tools_approval_mode,startup_timeout_sec,tool_timeout_sec}` em
# https://github.com/openai/codex/blob/rust-v0.170.0/codex-rs/core/config.schema.json ; o formato do `hooks.json` em https://learn.chatgpt.com/docs/hooks .
PORTA_DO_CODEX = MOTOR / "porta-de-entrada" / "codex"
ESFORCO_DO_CODEX = {"opus": "high", "sonnet": "medium"}  # o modelo (`model`) não é fixado: o agente herda o que o dono configurou no Codex
PASTA_NO_MODELO, PYTHON_NO_MODELO = "{{PASTA_DO_PRODUTO}}", "{{PYTHON}}"
CODEX_ADENDO = (
    "\n\n---\n\n## No Codex (o motor do Delta-11)\n"
    "As ferramentas desta página têm outro nome no Codex; o terminal do Codex está desligado e tudo passa pelo servidor `delta11` (o vigia carimba cada pedido):\n"
    "- Read, Grep, Glob, Write, Edit: `ler`, `buscar`, `listar`, `escrever`, `editar` do servidor `delta11` (`caminho`, `padrao`...). Para mudar arquivos de texto existentes, `apply_patch` também vale, na mesma regra de lugar.\n"
    "- Bash: `terminal` (`comando`). `sh esteira <papel> <arquivos>`: `esteira` com `argumentos` (a lista, um por item). A caixa do produto e a tela do app: `caixa_do_produto` e `tela_do_app`, também com `argumentos`.\n"
    "- Agent (chamar um papel): `spawn_agent` com `agent_type` (o nome do papel, como `cronos`), `task_name` (um nome curto sem espaço) e `message`. Guarde o identificador devolvido. Esperar: `wait_agent`. SendMessage: `send_message`; para acordar agente encerrado, `followup_task`; `target` é o identificador ou nome completo devolvido. Parar: `interrupt_agent` (V2) ou `close_agent` quando existir (V1). Use os nomes e argumentos expostos pela ferramenta deste Codex.\n"
    "- Ao chamar CRONOS, declare o quadro no `task_name`: `quadro_<pasta_com_sublinhados>__<identificador>`, por exemplo `quadro_camada_2__retomada` para `.delta-11/quadro/camada-2/`. A pasta precisa existir; troque cada hífen por sublinhado e use letras minúsculas/números no identificador. Mantenha também a pasta na mensagem. O Codex V2 cifra a mensagem antes do vigia: este nome explícito permite conferir e acompanhar o alvo. Texto legível divergente recusa; todas as permissões continuam valendo. Durante a medição da Camada 7, mensagem cifrada não comprova a exceção de reabertura pelo ARQUITETO.\n"
    "- O relógio: o `relogio` do servidor dá a hora do motor, e cada ferramenta depois dela também a traz. A trava barra o que o papel não pode, com a frase do motivo: não tente outro caminho.\n"
)
# Cópias pela esteira (Codex e Kimi): o Codex não cria a cópia isolada de um agente chamado; quem a cria é a esteira, e quem a pede é quem chama candidatas (rotas.md; hoje, o CRONOS).
CODEX_COPIAS = ("- A cópia de cada candidata: `esteira` com `argumentos` = `[\"{papel}\", \"--nova-copia\", \"<nome>\"]` (nome com letras, números e hífen); ela devolve `CAMINHO: .claude/worktrees/<nome>`. "
                "Chame a candidata com `spawn_agent` e passe esse caminho: ela trabalha pelo servidor com `pasta` = o caminho.\n")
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
    """`.codex/hooks.json`: os mesmos vigias do Claude Code (porta-de-entrada/settings.json), com o programa dito no fim do comando."""
    def vigia(programa: str, tempo: int) -> dict:
        return {"type": "command", "command": comando_do_vigia(programa), "timeout": tempo}
    return json.dumps({
        "description": "delta-11 v7: escrito pelo instalador do motor; o --atualizar o troca.",
        "hooks": {
            "PreToolUse": [{"matcher": "*", "hooks": [vigia("trava.py", 60)]}],
            "PostToolUse": [{"matcher": "*", "hooks": [vigia("relogio.py", 30)]}],
            "SessionStart": [{"matcher": "startup|resume|clear|compact|fork", "hooks": [vigia("situacao.py", 60)]}],
            "SubagentStart": [{"matcher": "cronos|arquiteto", "hooks": [vigia("cronos-vivo.py", 30)]}],
            "SubagentStop": [{"matcher": "documentador", "hooks": [vigia("guardar-registro.py", 60)]},
                             {"matcher": "cronos", "hooks": [vigia("cronos-vivo.py", 30), vigia("guardar-registro.py", 60)]},
                             {"matcher": "arquiteto", "hooks": [vigia("cronos-vivo.py", 30)]}],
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
        "max_depth = 3\n"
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
    return (
        "# delta-11 v7: escrito pelo instalador do motor; o --atualizar o troca.\n"
        f"name = {toml_curto(agente['nome'])}\n"
        f"description = {toml_curto(agente['quando usar'])}\n"
        f"model_reasoning_effort = {toml_curto(ESFORCO_DO_CODEX[agente['modelo']])}\n"
        f"developer_instructions = {toml_de_texto(corpo_do_agente(agente, lugares, rotas) + CODEX_ADENDO + (CODEX_COPIAS.replace('{papel}', agente['nome']) if agente['nome'] in {r['quem'] for r in rotas if r['jeito'] == 'cópia isolada'} else ''))}\n\n"
        "[features]\n"
        "shell_tool = false\n")


def arquivos_do_codex(agentes: list[dict], lugares: list[dict], rotas: list[dict]) -> dict[Path, str]:
    """Tudo que o motor gera para o Codex, por caminho: o instalador copia estes modelos para `.codex/` do produto."""
    saida = {PORTA_DO_CODEX / "hooks.json": texto_do_hooks_do_codex(),
             PORTA_DO_CODEX / "config.toml": texto_do_config_do_codex(next(a for a in agentes if a["nome"] == "atlas"), lugares, rotas)}
    for a in agentes:
        saida[PORTA_DO_CODEX / "agents" / f"{a['nome']}.toml"] = texto_do_agente_do_codex(a, lugares, rotas)
    return saida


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
    # perfis-de-ia.json mora nesta pasta mas é fonte escrita à mão (as IAs que um produto pode usar), não gerada: não é sobra.
    problemas, esperados = [], {"lugares.json", "perfis-de-ia.json"}
    # O brief do BACK e do SHIELD leva a Luz compacta, o contrato da esteira e as linhas das leis da camada (carga.md):
    # para o trabalho, sobra ao menos meia página na camada que tem mais linhas.
    contrato = len((MOTOR / "modelos" / "esteira.md").read_text(encoding="utf-8").split())
    por_camada: dict[str, int] = {}
    for linha in (REGRAS / "modelos" / "leis-do-produto.md").read_text(encoding="utf-8").splitlines():
        celulas = [c.strip() for c in linha.strip().strip("|").split("|")]
        if len(celulas) == 3 and re.search(r"\d", celulas[2]):
            for camada in re.findall(r"\d+", celulas[2]):
                por_camada[camada] = por_camada.get(camada, 0) + len(linha.split())
    leis = max(por_camada.values(), default=0)
    sobra = brief - contrato - v["luz_compacta_max"][0] * por_pagina - leis
    if sobra < por_pagina // 2:
        problemas.append(f"brief do BACK e do SHIELD: contrato ({contrato}) + Luz compacta + linhas das leis ({leis}) deixam {sobra} palavras do brief_max para o trabalho")
    for a in agentes:
        nome = f"{a['nome']}.md"
        esperados.add(nome)
        texto, palavras_pagina, palavras_motor = montar(a, lugares, rotas)
        if palavras_pagina > limite_pagina:
            problemas.append(f"{nome}: a página tem {palavras_pagina} palavras (limite {limite_pagina})")
        if palavras_motor > limite_motor:
            problemas.append(f"{nome}: o motor acrescenta {palavras_motor} palavras (limite motor_max, {limite_motor})")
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
    # Etapa 2 — Kimi Code: as páginas no formato do Kimi, o mcp.json e o modelo do config.toml (porta_do_kimi.py).
    kimi = importlib.util.module_from_spec(importlib.util.spec_from_file_location("porta_do_kimi", MOTOR / "ferramentas" / "porta_do_kimi.py"))
    kimi.__spec__.loader.exec_module(kimi)
    arquivos_do_kimi, palavras_do_kimi = kimi.gerar(types.SimpleNamespace(**globals()), agentes, lugares, rotas)
    for nome_do_agente, palavras in palavras_do_kimi.items():
        if palavras > limite_motor:
            problemas.append(f"kimi/agents/{nome_do_agente}.md: o motor acrescenta {palavras} palavras (limite motor_max, {limite_motor})")
    for relativo, conteudo in arquivos_do_kimi.items():
        destino = PORTA_DO_KIMI / relativo
        if conferir:
            if not destino.is_file() or destino.read_text(encoding="utf-8") != conteudo:
                problemas.append(f"porta-de-entrada/kimi/{relativo} desatualizado (rode montar-agentes.py)")
        else:
            destino.parent.mkdir(parents=True, exist_ok=True)
            with open(destino, "w", encoding="utf-8", newline="\n") as arquivo:  # o write_text(newline=) só existe a partir do Python 3.10
                arquivo.write(conteudo)
    paginas_do_kimi = PORTA_DO_KIMI / kimi.PASTA_DAS_PAGINAS
    problemas += [f"porta-de-entrada/kimi/agents/{p.name} sem agente em agentes.md" for p in sorted(paginas_do_kimi.iterdir())
                  if paginas_do_kimi.is_dir() and f"agents/{p.name}" not in arquivos_do_kimi]
    # Etapa 4 — Kilo: as páginas no formato do Kilo e o kilo.jsonc (porta_do_kilo.py).
    kilo = importlib.util.module_from_spec(importlib.util.spec_from_file_location("porta_do_kilo", MOTOR / "ferramentas" / "porta_do_kilo.py"))
    kilo.__spec__.loader.exec_module(kilo)
    arquivos_do_kilo, palavras_do_kilo = kilo.gerar(types.SimpleNamespace(**globals()), agentes, lugares, rotas)
    for nome_do_agente, palavras in palavras_do_kilo.items():
        if palavras > limite_motor:
            problemas.append(f"kilo/agents/{nome_do_agente}.md: o motor acrescenta {palavras} palavras (limite motor_max, {limite_motor})")
    for relativo, conteudo in arquivos_do_kilo.items():
        destino = PORTA_DO_KILO / relativo
        if conferir:
            if not destino.is_file() or destino.read_text(encoding="utf-8") != conteudo:
                problemas.append(f"porta-de-entrada/kilo/{relativo} desatualizado (rode montar-agentes.py)")
        else:
            destino.parent.mkdir(parents=True, exist_ok=True)
            with open(destino, "w", encoding="utf-8", newline="\n") as arquivo:  # o write_text(newline=) só existe a partir do Python 3.10
                arquivo.write(conteudo)
    paginas_do_kilo = PORTA_DO_KILO / kilo.PASTA_DAS_PAGINAS
    problemas += [f"porta-de-entrada/kilo/agents/{p.name} sem agente em agentes.md" for p in sorted(paginas_do_kilo.iterdir())
                  if paginas_do_kilo.is_dir() and f"agents/{p.name}" not in arquivos_do_kilo]
    texto_mapa = mapa(agentes, lugares, rotas)
    if conferir:
        if not MAPA.is_file() or MAPA.read_text(encoding="utf-8") != texto_mapa:
            problemas.append("lugares.json desatualizado (rode montar-agentes.py)")
    else:
        MAPA.write_text(texto_mapa, encoding="utf-8")
    do_codex = arquivos_do_codex(agentes, lugares, rotas)  # Etapa 1 — Codex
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
    sys.exit(main())
