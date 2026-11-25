"""Tradutor do Kilo Code (o comando `kilo`; MiniMax, Kimi, DeepSeek, GLM e outras IAs): o evento dele vira o pedido comum do motor.

O Kilo Code não tem vigia por comando: o que ele tem é um plugin, um arquivo `.kilo/plugins/delta11-trava.js` dentro do produto, que roda dentro do próprio Kilo e
tem o gancho `tool.execute.before`. O plugin (porta-de-entrada/kilo/delta11-trava.js) monta o evento deste tradutor com o que o Kilo lhe disse e chama a trava com
`trava.py kilo` (e o aviso de abertura com `situacao.py kilo`). O evento do plugin:
  hook_event_name  "PreToolUse" (antes de uma ferramenta) ou "UserPromptSubmit" (a primeira mensagem da conversa: o aviso de abertura)
  session_id       a conversa do Kilo (`sessionID`)
  cwd              a pasta em que o Kilo foi aberto
  agent_name       o agente da conversa, como o Kilo o diz em `chat.params` e `chat.message` ("" quando o plugin não o soube)
  tool_name        o nome da ferramenta no Kilo (`delta11-<papel>_<ferramenta>`, `task`, `bash`, ...)
  tool_input       os argumentos que o modelo mandou (`args`)
  raw              (opcional) o que o Kilo mandou ao plugin, sem mexer: só para a captura do ensaio

O Kilo não diz qual agente chamou a ferramenta no gancho: só diz a conversa. Por isso o papel, como no Kimi Code, vem do NOME DA FERRAMENTA: cada papel tem um servidor do
Delta-11 só dele (`delta11-<papel>`, no `kilo.jsonc` do produto) e o Kilo chama a ferramenta dele de `delta11-<papel>_<ferramenta>`. O agente que o plugin soube pelo
`chat.params` serve de conferência: se os dois dizem papéis diferentes, o pedido fica sem papel e a trava o barra. A chamada de outro agente (`task`) é o único pedido
que não vem de um servidor: o papel é o agente da conversa, `background` vira `run_in_background`, e o texto da chamada (`prompt`) segue junto, porque a trava lê
nele a pasta do quadro do CRONOS.

Tudo o que não é ferramenta de um servidor do Delta-11, `task` ou um dos três agendamentos do ATLAS (o terminal, os arquivos, a web e o resto do Kilo) chega sem papel, e a trava o barra. O servidor de cada papel é a
proteção que não depende deste gancho; este é a segunda linha.

A tradução das ferramentas do servidor é a do Kimi Code (motores/kimi_code.py, a mesma que o servidor faz por dentro): o que o gancho confere é o que o servidor confere.
A pasta do produto vem do `cwd` do evento. Só biblioteca padrão.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

NOME = "Kilo Code"
AQUI = Path(__file__).resolve().parent
SEM_RAIZ = "o evento do Kilo Code não diz uma pasta de produto do Delta-11 (sem `.delta-11/motor/VERSAO` na pasta dele nem acima)."
EVENTOS = {"PreToolUse": "antes", "PostToolUse": "depois", "UserPromptSubmit": "abertura"}
PREFIXO_DO_SERVIDOR = "delta11-"
SEPARADOR_DO_KILO = "_"  # o Kilo junta o nome do servidor e o da ferramenta com `_`: `delta11-front_escrever`
FERRAMENTA_DE_CHAMAR_AGENTE = "task"
AGENDAMENTOS = {"cron_create": "CronCreate", "cron_list": "CronList", "cron_delete": "CronDelete"}  # o Kilo os tem como ferramentas nativas; só o ATLAS (o agente principal) agenda
AGENTE_QUE_AGENDA = "atlas"
ARGUMENTOS_DA_CHAMADA = {"description", "prompt", "subagent_type", "task_id", "command", "background"}  # `model`, `provider` e `variant` o modelo não escolhe
_pasta_do_evento = ""  # o cwd do último evento traduzido: o `raiz()` não recebe o evento
_kimi = None


def do_kimi():
    """O tradutor do Kimi Code, de que este usa a tradução das ferramentas do servidor, a conferência da pasta do produto e o mapa da trava."""
    global _kimi
    if _kimi is None:
        especificacao = importlib.util.spec_from_file_location("motor_kimi_code_do_kilo", AQUI / "kimi_code.py")
        modulo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)
        _kimi = modulo
    return _kimi


def argumento_do_terminal(texto: str) -> str:
    return do_kimi().argumento_do_terminal(texto)


def do_servidor(nome: str) -> tuple[str, str] | None:
    """(papel, ferramenta) de `delta11-<papel>_<ferramenta>`; None se a ferramenta não é de um servidor do Delta-11. O papel não tem `_` (só hífen); a ferramenta pode ter."""
    if not isinstance(nome, str) or not nome.startswith(PREFIXO_DO_SERVIDOR):
        return None
    papel, separador, ferramenta = nome[len(PREFIXO_DO_SERVIDOR):].partition(SEPARADOR_DO_KILO)
    return (papel.lower(), ferramenta) if papel and separador and ferramenta else None


def da_chamada_de_agente(dados: dict) -> dict:
    """Os dados do `Agent` do Claude Code para uma chamada `task` do Kilo; ValueError se a chamada traz o que o modelo não escolhe (outro modelo, por exemplo)."""
    if set(dados) - ARGUMENTOS_DA_CHAMADA:
        raise ValueError("a chamada de agente do Kilo traz argumentos que o modelo não escolhe (model, provider, variant)")
    chamado = dados.get("subagent_type")
    if not isinstance(chamado, str):
        raise ValueError("`subagent_type` é um texto")
    em_segundo_plano = dados.get("background")
    if em_segundo_plano is not None and not isinstance(em_segundo_plano, bool):
        raise ValueError("`background` é verdadeiro ou falso")
    texto = dados.get("prompt")  # a trava lê nele a pasta do quadro do CRONOS ('Conduza .delta-11/quadro/<X>/'): sem o texto, nenhum CRONOS é ligado pelo Kilo
    return {"subagent_type": chamado.lower(), "prompt": texto if isinstance(texto, str) else "", "run_in_background": em_segundo_plano is True}


def traduzir(evento: dict) -> dict:
    global _pasta_do_evento
    kimi = do_kimi()
    nome = evento.get("tool_name") or ""
    dados = evento.get("tool_input")
    dados = dados if isinstance(dados, dict) else {}
    pasta = evento.get("cwd") or ""
    _pasta_do_evento = pasta
    do_agente = evento.get("agent_name") if isinstance(evento.get("agent_name"), str) else ""
    do_agente = do_agente.lower()
    papel, ferramenta, entrada, arquivos = "", nome, dados, []
    achado = do_servidor(nome)
    if achado:
        # O servidor diz o papel; o agente da conversa, quando o plugin o soube, tem de concordar. Discordando, o pedido fica sem papel.
        papel = achado[0] if not do_agente or do_agente == achado[0] else ""
        try:
            ferramenta, entrada, arquivos = kimi.da_ferramenta_do_servidor(achado[1], dados, kimi.mapa_da_trava())
            dado_da_pasta = dados.get(kimi.CAMPO_DA_PASTA)
            base = raiz()
            if isinstance(dado_da_pasta, str) and dado_da_pasta:  # como o servidor: a pasta do pedido, relativa à raiz do produto
                informada = Path(dado_da_pasta).expanduser()
                pasta = str(informada if informada.is_absolute() else (base or Path(pasta)) / dado_da_pasta)
            elif base:
                pasta = str(base)  # sem `pasta`, o servidor roda na raiz do produto
        except ValueError:
            papel, ferramenta, entrada, arquivos = "", nome, dados, []  # uso errado: não se traduz e fica sem papel (um nome que a trava não conhece passaria, com papel)
    elif nome == FERRAMENTA_DE_CHAMAR_AGENTE:
        papel = do_agente
        try:
            ferramenta, entrada, arquivos = "Agent", da_chamada_de_agente(dados), []
        except ValueError:
            papel, ferramenta, entrada = "", nome, dados  # chamada que o modelo não pode fazer: sem papel, a trava a barra
    elif nome in AGENDAMENTOS:
        papel = do_agente if do_agente == AGENTE_QUE_AGENDA else ""  # o agendamento é do agente principal: outro agente que o chame fica sem papel
        ferramenta = AGENDAMENTOS[nome]
    return {
        "evento": EVENTOS.get(str(evento.get("hook_event_name") or ""), ""),
        "papel": papel,
        "agente_id": "",
        "sessao": evento.get("session_id") or "",
        "pasta": pasta,
        "ferramenta": ferramenta,
        "dados": entrada,
        "arquivos": arquivos,
        "origem": evento.get("source") or "",
        "conversa": "",
        "conversa_do_agente": "",
    }


def raiz_a_partir_de(pasta: str) -> Path | None:
    """A pasta do produto: a primeira, de `pasta` para cima, que tem `.delta-11/motor/VERSAO` e não é uma cópia de candidata (`.claude/worktrees/`)."""
    return do_kimi().raiz_a_partir_de(pasta)


def raiz() -> Path | None:
    return raiz_a_partir_de(_pasta_do_evento)


def avisar(texto_do_aviso: str) -> None:
    """O aviso de abertura sai puro na saída do `situacao.py`, que o plugin junta à primeira mensagem da conversa."""
    print(texto_do_aviso)


def processo_do_motor() -> int:
    """Não sabemos qual processo é o do Kilo desta conversa (o nome do programa muda por sistema): 0, como a trava do registro entende `não achou`."""
    return 0


def processo_vivo(pid: int, sessao: str = "") -> bool:  # `sessao` só serve ao Codex (a conversa viva pelo arquivo da sessão); aqui o processo basta
    return pid > 0 and _gaveta().processo_existe(pid, False)


def _gaveta():
    for pasta in (AQUI.parent, AQUI.parent.parent):
        if (pasta / "sistemas" / "__init__.py").is_file():
            especificacao = importlib.util.spec_from_file_location("sistemas", pasta / "sistemas" / "__init__.py")
            modulo = importlib.util.module_from_spec(especificacao)
            especificacao.loader.exec_module(modulo)
            return modulo.gaveta()
    raise FileNotFoundError("falta a gaveta do sistema (sistemas/) ao lado dos ganchos: o motor do Delta-11 não está instalado por inteiro")


def pastas_privadas() -> list[Path]:
    """Onde o Kilo guarda o login (`auth.json`), as conversas (o banco de sessões) e a configuração pessoal (que pode ter a chave da IA): ninguém lê. Respeita o
    `XDG_DATA_HOME` e o `XDG_CONFIG_HOME` que o Kilo respeita."""
    casa = Path.home()
    privadas = [casa / ".local" / "share" / "kilo", casa / ".config" / "kilo", casa / ".kilocode", casa / ".kilo"]
    for variavel, subpasta in (("XDG_DATA_HOME", "kilo"), ("XDG_CONFIG_HOME", "kilo")):
        valor = os.environ.get(variavel, "")
        if valor:
            privadas.append(Path(valor).expanduser() / subpasta)
    return privadas


def caches_liberados(principal: Path) -> list[Path]:
    """O Kilo Code não tem caixa de areia: quem solta caches para o terminal é a caixa do produto, que não depende do Kilo."""
    return []
