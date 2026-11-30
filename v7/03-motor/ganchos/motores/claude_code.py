"""Tradutor do Claude Code (o programa em que o v7 nasceu): o evento dele já é o pedido comum do motor.

A tradução é a identidade: os nomes das ferramentas e a entrada delas são os do Claude Code. Acrescenta só o nome comum
do evento, a lista dos arquivos que a ação escreve (um só no Claude Code) e o caminho da conversa do agente chamado.

Junção do Windows: no Windows os papéis do Claude Code não têm `Bash` nem `PowerShell` e trabalham pelas ferramentas do servidor do Delta-11
(`mcp__delta11__*`). Aqui elas são traduzidas como o tradutor do Codex faz (ler = Read, escrever = Write, terminal = o terminal do sistema...), e o
vigia, depois que a trava libera, devolve o carimbo em `updatedInput` (`liberar`). Formato conferido na documentação oficial do Claude Code,
https://code.claude.com/docs/en/hooks, seção "PreToolUse decision control": `permissionDecision: "allow"` pula o pedido de permissão e `updatedInput`
"replaces the entire input object, so include unchanged fields alongside modified ones"; as regras de negar e de perguntar valem mesmo assim.
Nomes das ferramentas de servidor MCP: `mcp__<servidor>__<ferramenta>` (https://code.claude.com/docs/en/permissions, seção "MCP"). Nada disso muda o que o
Claude Code faz no Mac: lá ninguém chama `mcp__delta11__*`.
Campos que o Claude Code manda e o motor não usa (permission_mode, prompt_id, effort, tool_use_id...) ficam de fora:
nenhum deles diz qual programa é, nem muda o que a trava decide.
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

NOME = "Claude Code"
AQUI = Path(__file__).resolve().parent
PREFIXO_DO_SERVIDOR = "mcp__delta11__"  # o servidor do Delta-11 (o mesmo nome do tradutor do Codex)
SEM_RAIZ = "sem CLAUDE_PROJECT_DIR não dá para saber onde fica o produto."
EVENTOS = {"PreToolUse": "antes", "PostToolUse": "depois", "SessionStart": "abertura",
           "SubagentStart": "inicio-de-agente", "SubagentStop": "fim-de-agente"}
ESCREVEM = ("Write", "Edit", "NotebookEdit")


def tradutor_do_codex():
    """O tradutor do Codex, carregado pelo caminho: ele sabe traduzir as ferramentas do servidor do Delta-11 e carimbar (um código só, para os dois programas)."""
    if "codex" not in _carregados:
        especificacao = importlib.util.spec_from_file_location("motor_codex_para_o_claude", AQUI / "codex.py")
        modulo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)
        _carregados["codex"] = modulo
    return _carregados["codex"]


_carregados: dict = {}


def traduzir(evento: dict) -> dict:
    pedido = traduzir_comum(evento)
    ferramenta = pedido["ferramenta"]
    if not (isinstance(ferramenta, str) and ferramenta.startswith(PREFIXO_DO_SERVIDOR)):
        return pedido
    # Junção do Windows: uma ferramenta do servidor do Delta-11 vira a ferramenta do Claude Code que a trava sabe conferir. Qualquer coisa
    # inesperada nela recusa (PedidoInvalido, com o texto que vai ao agente).
    codex = tradutor_do_codex()
    raiz_do_produto = raiz()
    if pedido["evento"] == "antes":
        pedido.update(codex.traduzir_ferramenta_do_servidor(ferramenta, evento.get("tool_input"), raiz_do_produto))
    elif pedido["evento"] == "depois" and ferramenta in (PREFIXO_DO_SERVIDOR + "escrever", PREFIXO_DO_SERVIDOR + "editar"):  # o relógio registra o que o servidor escreveu
        try:
            traduzido = codex.traduzir_ferramenta_do_servidor(ferramenta, evento.get("tool_input"), raiz_do_produto)
            pedido.update(ferramenta=traduzido["ferramenta"], dados=traduzido["dados"], pasta=traduzido["pasta"] or pedido["pasta"])
            pedido["arquivos"] = [str(Path(a).expanduser() if Path(a).expanduser().is_absolute() else Path(pedido["pasta"] or ".") / Path(a).expanduser()) for a in traduzido["arquivos"]]
        except codex.PedidoInvalido:
            pass  # a escrita que o servidor recusou não deixou arquivo: nada a registrar
    return pedido


ACERTA_A_CHAMADA = True  # o vigia devolve os dados acertados em `updatedInput` (ver `liberar`)

def liberar(pedido: dict, raiz_da_pasta: Path) -> str | None:
    """O que o vigia escreve quando a trava liberou o pedido: numa ferramenta do servidor do Delta-11, o carimbo (`allow` com `updatedInput` igual aos
    argumentos mais o carimbo assinado com a chave do produto, que mora fora da pasta). Nas outras ferramentas, nada (o Claude Code segue como
    sempre). Sem chave, o carimbo não nasce e a trava barra."""
    if pedido.get("corrigir"):  # a trava acertou o jeito da chamada: o Claude Code roda com os dados corrigidos, sem recusa
        return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                                  "updatedInput": {**pedido["dados"], **pedido["corrigir"]}}}, ensure_ascii=False)
    if not pedido.get("carimbo_de"):  # fora das ferramentas do servidor do Delta-11 (no Mac, sempre): nada a dizer, sem nem carregar o tradutor do Codex
        return None
    return tradutor_do_codex().liberar(pedido, raiz_da_pasta)


def traduzir_comum(evento: dict) -> dict:
    ferramenta = evento.get("tool_name", "")
    dados = evento.get("tool_input") or {}
    agente = evento.get("agent_id") or ""
    caminho = (dados.get("file_path") or dados.get("notebook_path") or "") if ferramenta in ESCREVEM and isinstance(dados, dict) else ""
    return {
        "evento": EVENTOS.get(str(evento.get("hook_event_name") or ""), ""),
        "papel": (evento.get("agent_type") or "").lower(),
        "agente_id": agente,
        "sessao": evento.get("session_id") or "",
        "pasta": evento.get("cwd") or "",
        "ferramenta": ferramenta,
        "dados": dados,
        "arquivos": [caminho] if caminho else [],
        "origem": evento.get("source") or "",
        "conversa": evento.get("transcript_path") or "",
        # A do agente chamado vem no fim dele; no começo, fica ao lado da conversa principal, em subagents/.
        "conversa_do_agente": evento.get("agent_transcript_path")
        or (str(evento.get("transcript_path", "")).removesuffix(".jsonl") + f"/subagents/agent-{agente}.jsonl"),
    }


def raiz() -> Path | None:
    valor = os.environ.get("CLAUDE_PROJECT_DIR", "")
    return Path(valor) if valor else None


def avisar(texto: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": texto}}))


def gaveta_do_sistema():
    """A gaveta do sistema (sistemas/), carregada pelo caminho: ao lado dos ganchos (na pasta instalada) ou em 03-motor (na fonte).
    Ela sabe o que muda de um sistema para outro (os processos, o `ps`); este programa só pergunta."""
    for pasta in (AQUI.parent, AQUI.parent.parent):
        if (pasta / "sistemas" / "__init__.py").is_file():
            especificacao = importlib.util.spec_from_file_location("sistemas", pasta / "sistemas" / "__init__.py")
            modulo = importlib.util.module_from_spec(especificacao)
            especificacao.loader.exec_module(modulo)
            return modulo.gaveta()
    raise FileNotFoundError("falta a gaveta do sistema (sistemas/) ao lado dos ganchos: o motor do Delta-11 não está instalado por inteiro "
                            "(quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`).")


def processo_do_motor() -> int:
    """O processo do Claude Code desta conversa: o primeiro ancestral cujo programa se chama claude."""
    return gaveta_do_sistema().ancestral_chamado("claude")


def processo_vivo(pid: int, sessao: str = "") -> bool:  # `sessao` só serve ao Codex: aqui o processo basta
    if pid <= 0:
        return False
    gaveta = gaveta_do_sistema()
    return gaveta.processo_existe(pid, False) and nome_e_o_claude(gaveta.nome_do_processo(pid))


def nome_e_o_claude(nome: str, sistema: str | None = None) -> bool:
    """O programa se chama `claude`; no Windows, `claude.exe` (o nome lá não diferencia maiúsculas). `sistema` é `os.name` (os pulsos dizem o outro)."""
    nome = os.path.basename(nome)
    if (sistema or os.name) == "nt":
        nome = nome.lower().removesuffix(".exe")
    return nome == "claude"


def pastas_privadas() -> list[Path]:
    return [Path.home() / ".claude" / "projects"]


def caches_liberados(principal: Path) -> list[Path]:
    """Os que a caixa de areia do Claude Code libera para gravar (`allowWrite` de `.claude/settings.json`)."""
    config = json.loads((principal / ".claude" / "settings.json").read_text(encoding="utf-8"))
    return [Path(c).expanduser() for c in config.get("sandbox", {}).get("filesystem", {}).get("allowWrite", [])]
