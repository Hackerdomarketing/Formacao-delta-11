"""A porta do Kimi Code no montador do Delta-11 v7 (Etapa 2 do plano): o que se GERA a partir das fontes de sempre, para o Kimi abrir um produto como o ATLAS.

Não tem fonte própria: lê `agentes.md`, `rotas.md`, `lugares.md` e as páginas, pelo montador (`montar-agentes.py`, que o chama). Gera, em `porta-de-entrada/kimi/`:
  agents/<papel>.md   a página de cada agente no formato do Kimi (`.kimi-code/agents/`): `tools` só com o servidor do papel (`mcp__delta11-<papel>__*`), mais `Agent`
                      e `TaskStop` (e os agendamentos do ATLAS) para quem chama os outros; `subagents` só com as rotas de `rotas.md`.
  mcp.json            um servidor do Delta-11 por papel (`delta11-<papel>`, `--papel <papel>`), cada um só com as ferramentas que o papel tem em `agentes.md`.
  config-modelo.toml  o que o `config.toml` da casa do Delta-11 (`~/.delta-11/kimi`) precisa ter: as ferramentas nativas desligadas, o tempo dos agentes chamados,
                      as regras de permissão e os três vigias; o instalador o JUNTA ao que já existe (config_do_kimi.py). `@VIGIA@` é o comando do vigia.

Três peças seguram o Kimi, e nenhuma depende do vigia (que, no Kimi, deixa passar quando falha): as ferramentas nativas desligadas, a lista `tools` de cada papel
e o servidor de cada papel, que falha fechado. O vigia é a segunda linha.
"""
from __future__ import annotations

import json
import re

PASTA_DAS_PAGINAS = "agents"
NATIVAS_DESLIGADAS = ["Bash", "Write", "Edit", "Read", "Glob", "Grep", "ReadMediaFile"]  # ReadMediaFile abriria qualquer arquivo de imagem ou vídeo, sem a trava
DO_CLAUDE_PARA_O_SERVIDOR = {"Read": "ler", "Grep": "buscar", "Glob": "listar", "Write": "escrever", "Edit": "editar", "Bash": "terminal"}
AGENDAMENTOS = ["CronCreate", "CronList", "CronDelete"]  # só o agente principal os tem no Kimi; o ATLAS agenda o vigia de silêncio com eles
TEMPO_DAS_FERRAMENTAS_MS = 660_000  # o servidor deixa um comando rodar até 600 s (a esteira); o Kimi espera um pouco mais
INICIO_E_FIM_DO_BLOCO = ("# >>> delta-11 (bloco do instalador: ele o reescreve a cada atualização; o que for escrito aqui dentro se perde) >>>", "# <<< delta-11 <<<")


def papeis_chamados(papel: str, rotas: list[dict]) -> list[str]:
    """Quem este papel chama como subagente (`rotas.md`; a mensagem e o recado pela resposta não são chamadas). Ordem de aparição, sem repetir."""
    chamados: list[str] = []
    for r in rotas:
        if r["quem"] == papel and r["jeito"] not in ("mensagem", "pela resposta"):
            chamados += [c for c in r["chama"] if c not in chamados]
    return chamados


def nomes_das_ferramentas(agente: dict) -> list[str]:
    """As ferramentas do Claude Code do papel (coluna `ferramentas` de agentes.md), sem os argumentos de `Agent(...)`."""
    return re.findall(r"mcp__[a-z0-9-]+__\*|[A-Za-z]+", re.sub(r"\([^)]*\)", "", agente["ferramentas"]))


def quem_cria_copias(rotas: list[dict]) -> list[str]:
    """Cópias pela esteira (Codex e Kimi): quem chama candidatas numa cópia isolada (`jeito: cópia isolada` em `rotas.md`; hoje, o CRONOS). O Kimi Code não cria a cópia
    de um agente chamado: quem a cria é a esteira (`sh esteira <papel> --nova-copia <nome>`), pela ferramenta `esteira` do servidor do papel."""
    return sorted({r["quem"] for r in rotas if r["jeito"] == "cópia isolada"})


def ferramentas_do_servidor(agente: dict, usam_a_tela: list[str], rotas: list[dict] | None = None) -> list[str]:
    """As ferramentas do servidor do Delta-11 que o papel tem: a coluna `ferramentas` traduzida (Read = ler, Grep = buscar...), mais `relogio` (o relógio do motor
    não chega ao Kimi depois de cada ferramenta: o agente o pede). Quem tem terminal tem a caixa do produto; a esteira, só o terminal livre; a tela, quem a usa."""
    tem = nomes_das_ferramentas(agente)
    lista = [DO_CLAUDE_PARA_O_SERVIDOR[f] for f in tem if f in DO_CLAUDE_PARA_O_SERVIDOR]
    if "Bash" in tem:
        if agente["nome"] not in ("atlas", "cronos"):  # o terminal deles é só para olhar (montar-agentes.SO_OLHAM): não rodam o produto
            lista.append("caixa_do_produto")
        if agente["terminal"] == "livre":
            lista.append("esteira")
        if agente["nome"] in usam_a_tela:
            lista.append("tela_do_app")
    if "esteira" not in lista and agente["nome"] in quem_cria_copias(rotas or []):  # Cópias pela esteira (Codex e Kimi): só para pedir a cópia da candidata (a trava confere)
        lista.append("esteira")
    return [*lista, "relogio"]


def ferramentas_da_pagina(agente: dict, rotas: list[dict]) -> list[str]:
    """A lista `tools` da página: o servidor do papel e, para quem chama, `Agent` e `TaskStop` (e os agendamentos do ATLAS)."""
    nome, tem = agente["nome"], nomes_das_ferramentas(agente)
    lista = [f"mcp__delta11-{nome}__*"]
    if papeis_chamados(nome, rotas):
        lista.append("Agent")
    if "TaskStop" in tem:
        lista.append("TaskStop")
    lista += [a for a in AGENDAMENTOS if a in tem]
    return lista


def trecho_do_kimi(extra: str, agente: dict, ferramentas: list[str], cria_copias: bool = False) -> str:
    """O trecho "o motor do Delta-11" da página, no jeito do Kimi: o mesmo texto do Claude Code, com o que é só dele trocado (a busca pelo terminal, o SendMessage) e o
    que o Kimi tem de diferente dito numa seção curta. A linha `Quem te chama` fica só com os nomes (o motivo de cada chamada está na linha de quem chama)."""
    papel = agente["nome"]
    saida: list[str] = []
    for linha in extra.split("\n"):
        if linha.startswith("No Mac, quem tem terminal não tem as ferramentas Grep e Glob"):
            continue  # no Kimi, quem tem terminal tem `buscar` e `listar`, e a trava confere cada arquivo achado
        linha = linha.replace("; no Mac, busque com `grep -rn`", "")  # a linha curta do terminal do ATLAS e do CRONOS: aqui eles têm `buscar`
        if linha.startswith("- **Mensagem ao ATLAS**"):
            linha = re.sub(r" Como: .*$", " Como: o Kimi Code não tem SendMessage: encerre a resposta com a marca; o ATLAS a lê.", linha)
        elif linha.startswith("- **Mensagem ao "):
            linha = re.sub(r" Como: .*$", " Como: `Agent` com `resume` e o `agentId` dele, começando pelo que mudou (o Kimi Code não tem SendMessage).", linha)
        elif linha.startswith("- **Quem te chama ou te manda recado:**"):
            quem = re.findall(r"(?:^|; )([A-ZÀ-Ú][A-ZÀ-Ú-]+) \(", linha.split(":** ", 1)[1])
            linha = "- **Quem te chama ou te manda recado:** " + ", ".join(quem) + "."
        saida.append(linha)
    texto = "\n".join(saida)
    secao = [f"## Neste programa (Kimi Code)", f"Suas ferramentas são as do servidor `delta11-{papel}`: {', '.join(f'`{f}`' for f in ferramentas)}."]
    if "esteira" in ferramentas or "caixa_do_produto" in ferramentas:
        secao.append("`esteira` e `caixa_do_produto` recebem os argumentos em lista; `tempo_limite` (segundos, até 600) faz o papel de `timeout`.")
    if cria_copias:  # Cópias pela esteira (Codex e Kimi)
        secao.append("A cópia de cada candidata: `esteira` com `[\"" + papel + "\", \"--nova-copia\", \"<nome>\"]` (nome com letras, números e hífen); ela devolve `CAMINHO: .claude/worktrees/<nome>`: passe esse caminho à candidata.")
    secao.append("O relógio do motor não chega sozinho depois de cada ferramenta: chame `relogio` ao começar e a cada etapa.")
    return "\n".join(secao) + "\n\n" + texto


def pagina_do_kimi(m, agente: dict, lugares: list[dict], rotas: list[dict]) -> tuple[str, int]:
    """(texto da página do Kimi, palavras que o motor acrescenta). A frente é a do Kimi; o corpo e o trecho do motor são os da página do Claude Code."""
    texto, _, _ = m.montar(agente, lugares, rotas)
    corpo_e_extra = texto.split("\n---\n\n", 1)[1]  # depois do cabeçalho (frontmatter) do Claude
    corpo, extra = corpo_e_extra.rsplit("\n\n---\n\n", 1)
    ferramentas = ferramentas_do_servidor(agente, m.USAM_A_TELA, rotas)
    extra_kimi = trecho_do_kimi(extra.rstrip("\n"), agente, ferramentas, agente["nome"] in quem_cria_copias(rotas))
    frente = ["---", f"name: {agente['nome']}", f"description: {json.dumps(agente['quando usar'], ensure_ascii=False)}", "tools:"]
    frente += [f"  - {f}" for f in ferramentas_da_pagina(agente, rotas)]
    chamados = papeis_chamados(agente["nome"], rotas)
    if chamados:
        frente += ["subagents:", *[f"  - {c}" for c in chamados]]
    frente.append("---")
    cabecalho = len(m.CABECALHO_CORPO.format(papel=agente["papel"], palavras=m.valores()["palavras_por_pagina"][0]).split()) if (m.PAGINAS / f"{agente['papel'].upper()}.md").is_file() else 0
    return "\n".join(frente) + "\n\n" + corpo + "\n\n---\n\n" + extra_kimi + "\n", len(extra_kimi.split()) + cabecalho


def mcp_json(agentes: list[dict], usam_a_tela: list[str], rotas: list[dict] | None = None) -> str:
    """`.kimi-code/mcp.json`: um servidor por papel, com os argumentos fixos (o papel vem da linha de comando, nunca do agente). O comando `python3` é o do Mac:
    o instalador o troca pelo do sistema (sistemas/). O Kimi roda o servidor na pasta do produto, onde o caminho de `args` vale."""
    servidores = {}
    for a in agentes:
        servidores[f"delta11-{a['nome']}"] = {
            "command": "python3",
            "args": ["-I", "-B", ".claude/hooks/delta-11/servidor-mcp.py", "--papel", a["nome"]],
            "enabledTools": ferramentas_do_servidor(a, usam_a_tela, rotas),
            "toolTimeoutMs": TEMPO_DAS_FERRAMENTAS_MS,
        }
    return json.dumps({"mcpServers": servidores}, ensure_ascii=False, indent=2) + "\n"


def modelo_do_config(travado_max_minutos: int) -> str:
    """O que o `config.toml` da casa do Delta-11 precisa ter. Ordem: as duas tabelas simples (`tools`, `subagent`), que o instalador junta chave a chave se o arquivo já as
    tem; depois as listas de tabelas (vigias e regras), que ele só acrescenta, dentro do bloco do instalador."""
    ferramentas = json.dumps(NATIVAS_DESLIGADAS)
    vigia = lambda evento, quando, matcher="": (f'[[hooks]]\nevent = "{evento}"\n' + (f'matcher = "{matcher}"\n' if matcher else "")
                                                 + f'command = "@VIGIA@ {quando}"\ntimeout = 30\n')
    regra = lambda padrao, motivo: f'[[permission.rules]]\ndecision = "allow"\npattern = "{padrao}"\nreason = "{motivo}"\n'
    return "\n".join([
        "# Modelo do config.toml da casa do Delta-11 para o Kimi Code (~/.delta-11/kimi). GERADO por montar-agentes.py (porta_do_kimi.py); o instalador o junta ao que já existe.",
        "# `@VIGIA@` é o comando do vigia, que o instalador escreve.",
        "",
        "[tools]",
        f"disabled = {ferramentas}",
        "",
        "[subagent]",
        f"timeout_ms = {travado_max_minutos * 60 * 1000}",
        "",
        vigia("PreToolUse", "antes", "^mcp__delta11-"),
        vigia("SessionStart", "abertura"),
        vigia("UserPromptSubmit", "prompt"),
        regra("Agent", "chamar um agente do Delta-11: a lista `subagents` de cada página diz quem pode chamar quem"),
        regra("TaskStop", "o ATLAS e o CRONOS encerram um agente que caiu"),
        regra("mcp__delta11-*", "as ferramentas do servidor do Delta-11: cada papel só tem as dele, e a trava confere cada pedido"),
        *[regra(a, "o ATLAS agenda o vigia de silêncio") for a in AGENDAMENTOS],
    ]) + "\n"


def gerar(m, agentes: list[dict], lugares: list[dict], rotas: list[dict]) -> tuple[dict[str, str], dict[str, int]]:
    """({caminho relativo a porta-de-entrada/kimi/: texto}, {papel: palavras que o motor acrescenta na página do Kimi})."""
    arquivos: dict[str, str] = {}
    palavras: dict[str, int] = {}
    for a in agentes:
        arquivos[f"{PASTA_DAS_PAGINAS}/{a['nome']}.md"], palavras[a["nome"]] = pagina_do_kimi(m, a, lugares, rotas)
    arquivos["mcp.json"] = mcp_json(agentes, m.USAM_A_TELA, rotas)
    arquivos["config-modelo.toml"] = modelo_do_config(m.valores()["travado_max"][0])
    return arquivos, palavras
