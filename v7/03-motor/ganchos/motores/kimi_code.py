"""Tradutor do Kimi Code (Moonshot AI, o comando `kimi`): o evento dele vira o pedido comum do motor.

O Kimi Code não diz qual agente chamou a ferramenta (o evento não traz agente, e todos os agentes dividem a sessão). Por isso o papel vem do NOME
DA FERRAMENTA: cada papel tem um servidor do Delta-11 só dele (`delta11-<papel>`, em `.kimi-code/mcp.json`), e a ferramenta chega ao vigia como
`mcp__delta11-<papel>__<ferramenta>`. As ferramentas nativas ficam desligadas (`[tools] disabled`), e a lista `tools` de cada papel só tem o servidor
dele: o vigia é a segunda linha. Uma ferramenta que chegue aqui sem ser de um servidor do Delta-11 não tem papel, e a trava a barra.

A tradução das ferramentas do servidor é a mesma que o servidor faz por dentro (ler = Read, buscar = Grep, listar = Glob, escrever = Write,
editar = Edit, terminal/esteira/caixa_do_produto/tela_do_app = Bash): o que o vigia confere é o que o servidor confere. Pedido que o servidor
recusaria por uso errado (um argumento de tipo errado) não se traduz: chega à trava com o nome original e ela o barra.

A pasta do produto vem do `cwd` do evento: sobe as pastas até achar `.delta-11/motor/VERSAO` (as cópias de candidatas em `.claude/worktrees/` não valem).
Só biblioteca padrão.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

NOME = "Kimi Code"
AQUI = Path(__file__).resolve().parent
SEM_RAIZ = "o evento do Kimi Code não diz uma pasta de produto do Delta-11 (sem `.delta-11/motor/VERSAO` na pasta dele nem acima)."
EVENTOS = {"PreToolUse": "antes", "PostToolUse": "depois", "UserPromptSubmit": "abertura",
           "SubagentStart": "inicio-de-agente", "SubagentStop": "fim-de-agente"}
PREFIXO_DO_SERVIDOR = "mcp__delta11-"
CLIENTE_DA_EXTENSAO_DO_VSCODE = "kimi_code_vscode"
CAMPO_DA_PASTA = "pasta"
_pasta_do_evento = ""  # o cwd do último evento traduzido: o `raiz()` não recebe o evento


def argumento_do_terminal(texto: str) -> str:
    """Um argumento no jeito que a trava aceita na linha da esteira, da caixa e da tela: solto, ou entre aspas simples (igual ao servidor)."""
    if texto and re.fullmatch(r"[^\s;&|<>`$()'\"]+", texto):
        return texto
    if "'" in texto or "\n" in texto or "\0" in texto:
        raise ValueError(f"o argumento {texto[:40]!r} não cabe na linha que a trava confere")
    return f"'{texto}'"


def texto(dados: dict, nome: str, obrigatorio: bool = True) -> str:
    valor = dados.get(nome)
    if valor is None and not obrigatorio:
        return ""
    if not isinstance(valor, str):
        raise ValueError(f"o argumento `{nome}` é um texto")
    return valor


def palavras(dados: dict) -> str:
    lista = dados.get("argumentos")
    if not isinstance(lista, list) or not all(isinstance(x, str) for x in lista):
        raise ValueError("o argumento `argumentos` é uma lista de textos")
    return " ".join(argumento_do_terminal(x) for x in lista)


def mapa_da_trava() -> dict:
    """O `lugares.json` que mora ao lado dos ganchos (na pasta instalada) ou em `agentes/` (na fonte)."""
    for pasta in (AQUI.parent, AQUI.parent.parent / "agentes"):
        if (pasta / "lugares.json").is_file():
            return json.loads((pasta / "lugares.json").read_text(encoding="utf-8"))
    raise FileNotFoundError("falta o lugares.json ao lado dos ganchos")


def ferramenta_do_terminal(sistema: str | None = None) -> str:
    """No Windows o terminal do servidor é o PowerShell (a trava o confere com o leitor oficial dele, como o servidor por dentro); no Mac, o Bash de sempre.
    `sistema` é `os.name` (os pulsos dizem o outro)."""
    return "PowerShell" if (sistema or os.name) == "nt" else "Bash"


def da_ferramenta_do_servidor(nome: str, dados: dict, mapa: dict) -> tuple[str, dict, list[str]]:
    """(ferramenta do Claude Code, entrada, arquivos que escreve) de uma ferramenta do servidor; ValueError se o uso está errado."""
    if nome == "ler":
        return "Read", {"file_path": texto(dados, "caminho")}, []
    if nome in ("buscar", "listar"):
        entrada = {"pattern": texto(dados, "padrao")}
        if texto(dados, "caminho", False):
            entrada["path"] = texto(dados, "caminho", False)
        return ("Grep" if nome == "buscar" else "Glob"), entrada, []
    if nome == "escrever":
        return "Write", {"file_path": texto(dados, "caminho"), "content": texto(dados, "conteudo")}, [texto(dados, "caminho")]
    if nome == "editar":
        return "Edit", {"file_path": texto(dados, "caminho"), "old_string": texto(dados, "antigo"), "new_string": texto(dados, "novo")}, [texto(dados, "caminho")]
    if nome == "terminal":
        return ferramenta_do_terminal(), {"command": texto(dados, "comando")}, []
    if nome == "esteira":
        return "Bash", {"command": "sh esteira " + palavras(dados)}, []
    if nome == "caixa_do_produto":
        return "Bash", {"command": mapa["caixa_do_produto"] + " " + palavras(dados)}, []
    if nome == "tela_do_app":
        return "Bash", {"command": mapa["tela_do_app"] + " " + palavras(dados)}, []
    if nome == "relogio":
        return "relogio", {}, []
    raise ValueError(f"o servidor do Delta-11 não tem a ferramenta `{nome}`")


def do_servidor(nome: str) -> tuple[str, str] | None:
    """(papel, ferramenta) de `mcp__delta11-<papel>__<ferramenta>`; None se a ferramenta não é de um servidor do Delta-11."""
    if not nome.startswith(PREFIXO_DO_SERVIDOR):
        return None
    papel, separador, ferramenta = nome[len(PREFIXO_DO_SERVIDOR):].partition("__")
    return (papel.lower(), ferramenta) if papel and separador and ferramenta else None


def traduzir(evento: dict) -> dict:
    global _pasta_do_evento
    nome = evento.get("tool_name") or ""
    dados = evento.get("tool_input")
    dados = dados if isinstance(dados, dict) else {}
    pasta = evento.get("cwd") or ""
    _pasta_do_evento = pasta
    papel, ferramenta, entrada, arquivos = "", nome, dados, []
    achado = do_servidor(nome) if isinstance(nome, str) else None
    if achado:
        papel = achado[0]
        try:
            ferramenta, entrada, arquivos = da_ferramenta_do_servidor(achado[1], dados, mapa_da_trava())
            dado_da_pasta = dados.get(CAMPO_DA_PASTA)
            if isinstance(dado_da_pasta, str) and dado_da_pasta:  # como o servidor: a pasta do pedido, relativa à raiz do produto
                base = raiz()
                pasta = str((Path(dado_da_pasta).expanduser() if Path(dado_da_pasta).expanduser().is_absolute() else (base or Path(pasta)) / dado_da_pasta))
            elif raiz():
                pasta = str(raiz())  # sem `pasta`, o servidor roda na raiz do produto
        except ValueError:
            ferramenta, entrada, arquivos = nome, dados, []  # uso errado: não se traduz, e a trava barra o que não conhece
    return {
        "evento": EVENTOS.get(str(evento.get("hook_event_name") or ""), ""),
        "papel": papel or (evento.get("agent_name") or "").lower(),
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


def da_extensao_do_vscode(evento: dict) -> bool:
    """O evento veio da extensão do VS Code (o `client_type` dela), não do terminal."""
    return evento.get("client_type") == CLIENTE_DA_EXTENSAO_DO_VSCODE


def raiz_a_partir_de(pasta: str) -> Path | None:
    """A pasta do produto: a primeira, de `pasta` para cima, que tem `.delta-11/motor/VERSAO` e não é uma cópia de candidata (`.claude/worktrees/`)."""
    if not pasta:
        return None
    atual = Path(pasta).expanduser()
    for candidata in (atual, *atual.parents):
        if (candidata / ".delta-11" / "motor" / "VERSAO").is_file() and ".claude/worktrees" not in candidata.as_posix() + "/":
            return candidata
    return None


def raiz() -> Path | None:
    return raiz_a_partir_de(_pasta_do_evento)


def avisar(texto_do_aviso: str) -> None:
    """O Kimi Code não aceita contexto extra depois da ferramenta (o gancho `PostToolUse` só observa): o texto sai puro, que é o que ele
    junta à conversa no `UserPromptSubmit` (o aviso de abertura)."""
    print(texto_do_aviso)


def processo_do_motor() -> int:
    """Não sabemos qual processo é o do Kimi Code desta conversa (o nome do programa muda por sistema): 0, como a trava do registro entende `não achou`."""
    return 0


def processo_vivo(pid: int, sessao: str = "") -> bool:  # `sessao` só serve ao Codex (a conversa viva pelo arquivo da sessão); aqui o processo basta
    gaveta = _gaveta()
    return pid > 0 and gaveta.processo_existe(pid, False)


def _gaveta():
    import importlib.util
    for pasta in (AQUI.parent, AQUI.parent.parent):
        if (pasta / "sistemas" / "__init__.py").is_file():
            especificacao = importlib.util.spec_from_file_location("sistemas", pasta / "sistemas" / "__init__.py")
            modulo = importlib.util.module_from_spec(especificacao)
            especificacao.loader.exec_module(modulo)
            return modulo.gaveta()
    raise FileNotFoundError("falta a gaveta do sistema (sistemas/) ao lado dos ganchos: o motor do Delta-11 não está instalado por inteiro")


def casa_do_kimi() -> Path:
    """O `KIMI_CODE_HOME` do Delta-11: o que o atalho `delta11-kimi` põe (o login e as conversas do Kimi moram nela)."""
    valor = os.environ.get("KIMI_CODE_HOME", "")
    return Path(valor).expanduser() if valor else Path.home() / ".delta-11" / "kimi"


def pastas_privadas() -> list[Path]:
    """Onde o Kimi Code guarda as conversas e o login: ninguém lê (a do Delta-11 e a de uso pessoal)."""
    return [casa_do_kimi(), Path.home() / ".kimi-code"]


def caches_liberados(principal: Path) -> list[Path]:
    """O Kimi Code não tem caixa de areia: quem solta caches para o terminal é a caixa do produto, que não depende do Kimi."""
    return []
