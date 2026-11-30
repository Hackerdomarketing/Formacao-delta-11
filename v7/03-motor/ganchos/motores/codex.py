"""Tradutor do Codex (OpenAI): transforma o evento dos vigias dele no pedido comum do motor.

Formato conferido no código-fonte do Codex 0.170.0 (marca `rust-v0.170.0`, https://github.com/openai/codex/tree/rust-v0.170.0):
  entrada   codex-rs/hooks/schema/generated/{pre-tool-use,post-tool-use,session-start,subagent-start,subagent-stop}.command.input.schema.json
            campos: session_id, turn_id, transcript_path (texto ou nulo), cwd, hook_event_name, model, permission_mode, tool_name,
            tool_input, tool_use_id; agent_id e agent_type só nos agentes chamados; source no SessionStart;
            agent_transcript_path e last_assistant_message no SubagentStop.
  nomes     codex-rs/core/src/tools/hook_names.rs (apply_patch, spawn_agent, Bash), codex-rs/core/src/tools/registry.rs (`function_hook_tool_name`:
            o nome plano da ferramenta, `multi_agent_v1send_input` na V1) e codex-rs/core/src/tools/handlers/mcp.rs (`mcp__<servidor>__<ferramenta>`).
            Atualização comprovada no 0.172.0 (captura real, 25/11/2026): a V2 manda `collaborationspawn_agent`,
            `collaborationwait_agent` etc., namespace concatenado SEM ponto. `registry.rs:function_hook_tool_name`
            só dá nome especial ao spawn default/V1; a V2 usa `flat_tool_name`. O Post de spawn traz tool_response como string JSON.
  entrada   do `apply_patch`: `{"command": "<o patch inteiro>"}` (core/src/tools/handlers/apply_patch.rs, `pre_tool_use_payload`);
            os arquivos estão nas linhas `*** Add File: `, `*** Update File: `, `*** Delete File: ` e `*** Move to: ` (apply-patch/src/parser.rs; o
            leitor do Codex apara cada linha: este tradutor também).
  saída     codex-rs/hooks/src/engine/output_parser.rs: código 2 e o motivo na saída de erros barram; `permissionDecision: "allow"` só vale com
            `updatedInput` (e substitui os argumentos de uma ferramenta MCP); o SubagentStop espera JSON na saída (`{}`); o relógio volta em
            `hookSpecificOutput.additionalContext`, como no Claude Code.
O que nenhuma fonte confirma sem rodar o Codex está marcado "A PROVAR NO ENSAIO" (reports/2026-11-18-etapa-1/roteiro-do-ensaio.md).

O papel vem de `agent_type` (o nome do arquivo do agente em `.codex/agents/`); sem ele a conversa é a principal, que é o ATLAS. Um agente
chamado sem papel nenhum (`default`) não é papel do Delta-11: a trava barra. As ferramentas do servidor do Delta-11 (`mcp__delta11__*`) vêm
traduzidas para a mesma ferramenta do Claude Code que a trava já sabe conferir (ler = Read, escrever = Write, terminal = Bash...), e QUALQUER
coisa inesperada nelas (ferramenta, argumento, tipo) recusa. Só biblioteca padrão.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import time
from pathlib import Path

NOME = "Codex"
VERSAO_PROVADA = "0.170.0"  # a do código lido; o instalador exige no mínimo esta
AQUI = Path(__file__).resolve().parent
SEM_RAIZ = "o tradutor do Codex não achou a pasta do produto (os ganchos vivem em <produto>/.claude/hooks/delta-11/)."
EVENTOS = {"PreToolUse": "antes", "PostToolUse": "depois", "SessionStart": "abertura",
           "SubagentStart": "inicio-de-agente", "SubagentStop": "fim-de-agente"}
SERVIDOR = "delta11"
PREFIXO_DO_SERVIDOR = f"mcp__{SERVIDOR}__"
NOMES_DO_PROCESSO = ("codex",)
VARIAVEL_DA_CAPTURA = "DELTA11_CAPTURAR_EVENTOS"
MARCAS_DO_PATCH = ("*** Add File: ", "*** Update File: ", "*** Delete File: ", "*** Move to: ")
ALVOS_DO_PAI = {"main", "root", "/root", "parent", "pai"}  # como o filho pode chamar a conversa principal (A PROVAR NO ENSAIO: o nome que o Codex aceita)
# As ferramentas de mensagem: V2 (`send_message`, `followup_task`) e V1 (`send_input`, que o gancho vê como `multi_agent_v1send_input`).
FERRAMENTAS_DE_MENSAGEM = {"send_message", "send_input", "multi_agent_v1send_input", "followup_task"}
FERRAMENTAS_DE_PARAR = {"close_agent", "multi_agent_v1close_agent", "interrupt_agent"}
FERRAMENTAS_DE_AGENTES = {"spawn_agent", "resume_agent", "wait_agent", "list_agents", *FERRAMENTAS_DE_MENSAGEM, *FERRAMENTAS_DE_PARAR}
ALIASES_DE_AGENTES = {prefixo + nome: nome for prefixo in ("collaboration", "collaboration.", "functions.")
                     for nome in FERRAMENTAS_DE_AGENTES}


def nome_da_ferramenta(nome: str) -> str:
    """Aliases conhecidos do Codex; nunca remove um namespace MCP ou de outro servidor. Qualquer outro nome que termine em
    `spawn_agent` (o V1 com prefixo colado, um prefixo novo) também é a chamada de agente, para a trava conferir igual."""
    if nome in ALIASES_DE_AGENTES:
        return ALIASES_DE_AGENTES[nome]
    if not nome.startswith("mcp__") and nome != "spawn_agent" and nome.endswith("spawn_agent"):
        return "spawn_agent"
    return nome
# Cada ferramenta do servidor: os argumentos que ela aceita (o servidor-mcp.py é a fonte; o pulso confere que as duas listas são iguais).
ARGUMENTOS_DO_SERVIDOR = {
    "ler": {"caminho", "inicio", "limite", "pasta"},
    "buscar": {"padrao", "caminho", "glob", "ignorar_maiusculas", "limite", "pasta"},
    "listar": {"padrao", "caminho", "pasta"},
    "escrever": {"caminho", "conteudo", "pasta"},
    "editar": {"caminho", "antigo", "novo", "todos", "pasta"},
    "terminal": {"comando", "pasta", "tempo_limite"},
    "esteira": {"argumentos", "pasta", "tempo_limite"},
    "caixa_do_produto": {"argumentos", "pasta", "tempo_limite"},
    "tela_do_app": {"argumentos", "pasta", "tempo_limite"},
    "relogio": {"pasta"},
}
CAMPO_DO_CARIMBO = "carimbo"  # o mesmo de carimbo.CAMPO (o pulso confere)


class PedidoInvalido(ValueError):
    """O evento do Codex traz algo que o tradutor não entende: a trava barra, com este texto (nunca deixa passar o que não leu).
    `mostrar` diz à trava que o texto vai ao agente (os outros erros de leitura dizem só "não conseguiu ler o pedido")."""
    mostrar = True


def texto_do(valor: object, nome: str, obrigatorio: bool = False) -> str:
    if valor is None:
        if obrigatorio:
            raise PedidoInvalido(f"a ferramenta do Delta-11 pede o argumento `{nome}`.")
        return ""
    if not isinstance(valor, str):
        raise PedidoInvalido(f"o argumento `{nome}` da ferramenta do Delta-11 é um texto.")
    return valor


def lista_de_textos(valor: object, nome: str) -> list[str]:
    if valor is None:
        return []
    if not isinstance(valor, list) or not all(isinstance(x, str) for x in valor):
        raise PedidoInvalido(f"o argumento `{nome}` da ferramenta do Delta-11 é uma lista de textos.")
    return valor


def argumento_do_terminal(texto: str) -> str:
    """Um argumento no jeito que a trava aceita na linha da esteira e da caixa: solto, ou entre aspas simples (igual ao servidor-mcp.py)."""
    if texto and re.fullmatch(r"[^\s;&|<>`$()'\"]+", texto):
        return texto
    if "'" in texto or "\n" in texto or "\0" in texto:
        raise PedidoInvalido(f"o argumento {texto[:40]!r} não cabe na linha que a trava confere (aspa simples ou quebra de linha).")
    return f"'{texto}'"


def arquivos_do_patch(patch: str) -> list[str]:
    """Todos os arquivos que um patch do `apply_patch` escreve (o destino de um `Move to` também), na ordem em que aparecem.
    Cada linha é aparada, como o leitor do Codex faz (um marcador com espaços em volta conta); uma linha de conteúdo começa por `+`, ` ` ou `-`
    e nunca é confundida com um marcador, e na dúvida o arquivo entra (a trava só fica mais rígida). Sem `*** Begin Patch` ou sem arquivo: recusa."""
    linhas = [l.strip() for l in patch.splitlines()]
    corpo = [l for l in linhas if l]
    if not corpo or "*** Begin Patch" not in corpo or "*** End Patch" not in corpo:
        raise PedidoInvalido("o patch do apply_patch não tem `*** Begin Patch` e `*** End Patch`: a trava não sabe quais arquivos ele escreve.")
    achados = []
    for linha in linhas:
        for marca in MARCAS_DO_PATCH:
            if linha.startswith(marca):
                caminho = linha[len(marca):].strip()
                if not caminho:
                    raise PedidoInvalido(f"o patch do apply_patch tem `{marca.strip()}` sem caminho.")
                achados.append(caminho)
    if not achados:
        raise PedidoInvalido("o patch do apply_patch não diz nenhum arquivo (`*** Add File:`, `*** Update File:`, `*** Delete File:`).")
    return achados


def alvo_de_mensagem(alvo: str) -> str:
    """Para quem vai a mensagem. O filho que fala com a conversa principal vira `main`, como o mapa da trava diz; o resto é o texto do Codex
    (um agentId, ou o nome da tarefa, que a trava casa com o que o registro de CRONOS guardou)."""
    return "main" if alvo.strip().lower() in ALVOS_DO_PAI else alvo.strip()


def quadro_declarado_da_tarefa(tarefa: str, raiz: Path | None) -> str:
    """Contrato explícito para o alvo legível de uma chamada cujo message pode vir cifrado.
    `quadro_camada_2__retomada` declara o token `camada_2`; só um diretório real permitido pode corresponder.
    Nomes legados sem esse prefixo não declaram nada. Nunca deduz o quadro de um nome livre nem fabrica mensagem."""
    if not tarefa.startswith("quadro_"):
        return ""
    formato = re.fullmatch(r"quadro_([a-z0-9]+(?:_[a-z0-9]+)*)__([a-z0-9]+(?:_[a-z0-9]+)*)", tarefa)
    if not formato:
        raise PedidoInvalido("o task_name que declara o quadro usa `quadro_<token>__<identificador>`, com letras minúsculas e números separados por `_`.")
    if raiz is None:
        raise PedidoInvalido("não deu para conferir o quadro declarado no task_name: falta a pasta do produto.")
    raiz = raiz.resolve()
    base = raiz / ".delta-11" / "quadro"
    if base.parent.is_symlink() or base.is_symlink() or not base.is_dir() or base.resolve() != base:
        raise PedidoInvalido("o quadro declarado no task_name exige a pasta real `.delta-11/quadro`, sem redirecionamento.")
    encontrados = [p.name for p in base.iterdir() if re.fullmatch(r"[A-Za-z0-9-]+", p.name)
                   and p.name.lower().replace("-", "_") == formato.group(1)
                   and not p.is_symlink() and p.is_dir() and p.resolve().parent == base]
    if len(encontrados) != 1:
        raise PedidoInvalido("o token do quadro no task_name precisa corresponder a exatamente um diretório real permitido em `.delta-11/quadro`.")
    if encontrados[0] != encontrados[0].lower():
        raise PedidoInvalido("o nome real da pasta do quadro precisa estar em minúsculas; o motor não troca a grafia do caminho declarado.")
    return encontrados[0]


def mapa_da_trava() -> dict:
    return json.loads((AQUI.parent / "lugares.json").read_text(encoding="utf-8"))


def guardar_entrada(texto: str) -> None:
    """A captura dos eventos de verdade (para o ensaio): com DELTA11_CAPTURAR_EVENTOS=<pasta>, cada entrada bruta de um vigia vira um arquivo
    nessa pasta; sem a variável, não grava nada. Nunca atrapalha o vigia: qualquer erro daqui é engolido."""
    pasta = os.environ.get(VARIAVEL_DA_CAPTURA, "")
    if not pasta:
        return
    try:
        destino = Path(pasta).expanduser()
        destino.mkdir(parents=True, exist_ok=True)
        gancho = Path(sys.argv[0]).stem or "gancho"
        agora = time.time()
        nome = time.strftime("%Y%m%d-%H%M%S", time.localtime(agora)) + f"-{int((agora % 1) * 1_000_000):06d}-{os.getpid()}-{gancho}.json"
        (destino / nome).write_text(texto, encoding="utf-8")
    except Exception:
        pass


def ferramenta_do_terminal(sistema: str | None = None) -> str:
    """A ferramenta que a trava confere para o terminal do servidor: no Windows ele é o PowerShell (conferido com o leitor oficial dele, o mesmo que o
    servidor usa por dentro); no Mac, o Bash de sempre. `sistema` é `os.name` (os pulsos dizem o outro)."""
    return "PowerShell" if (sistema or os.name) == "nt" else "Bash"


def traduzir_ferramenta_do_servidor(nome: str, entrada: object, raiz: Path | None) -> dict:
    """`mcp__delta11__<x>` vira a ferramenta que a trava sabe conferir. Devolve {ferramenta, dados, arquivos, pasta, carimbo_de}."""
    curto = nome[len(PREFIXO_DO_SERVIDOR):]
    if curto not in ARGUMENTOS_DO_SERVIDOR:
        raise PedidoInvalido(f"{nome} não é uma ferramenta do servidor do Delta-11 (ler, buscar, listar, escrever, editar, terminal, esteira, caixa_do_produto, relogio, tela_do_app).")
    if not isinstance(entrada, dict):
        raise PedidoInvalido(f"os argumentos de {nome} não são um objeto.")
    argumentos = {k: v for k, v in entrada.items() if k != CAMPO_DO_CARIMBO}
    estranhos = sorted(set(argumentos) - ARGUMENTOS_DO_SERVIDOR[curto])
    if estranhos:
        raise PedidoInvalido(f"{nome} não tem o argumento {', '.join('`' + e + '`' for e in estranhos)}.")
    pasta = texto_do(argumentos.get("pasta"), "pasta")
    if pasta:
        base = Path(pasta).expanduser()
        pasta = str(base if base.is_absolute() else (raiz or Path(".")) / base)
    else:
        pasta = str(raiz) if raiz else ""
    arquivos: list[str] = []
    if curto == "ler":
        ferramenta, dados = "Read", {"file_path": texto_do(argumentos.get("caminho"), "caminho", True)}
    elif curto == "buscar":
        ferramenta, dados = "Grep", {"pattern": texto_do(argumentos.get("padrao"), "padrao", True)}
        if argumentos.get("caminho") is not None:
            dados["path"] = texto_do(argumentos["caminho"], "caminho")
        texto_do(argumentos.get("glob"), "glob")
    elif curto == "listar":
        ferramenta, dados = "Glob", {"pattern": texto_do(argumentos.get("padrao"), "padrao", True)}
        if argumentos.get("caminho") is not None:
            dados["path"] = texto_do(argumentos["caminho"], "caminho")
    elif curto == "escrever":
        caminho = texto_do(argumentos.get("caminho"), "caminho", True)
        ferramenta, dados, arquivos = "Write", {"file_path": caminho, "content": texto_do(argumentos.get("conteudo"), "conteudo", True)}, [caminho]
    elif curto == "editar":
        caminho = texto_do(argumentos.get("caminho"), "caminho", True)
        ferramenta, arquivos = "Edit", [caminho]
        dados = {"file_path": caminho, "old_string": texto_do(argumentos.get("antigo"), "antigo", True), "new_string": texto_do(argumentos.get("novo"), "novo", True)}
    elif curto == "terminal":
        ferramenta, dados = ferramenta_do_terminal(), {"command": texto_do(argumentos.get("comando"), "comando", True)}
    elif curto in ("esteira", "caixa_do_produto", "tela_do_app"):
        palavras = " ".join(argumento_do_terminal(x) for x in lista_de_textos(argumentos.get("argumentos"), "argumentos"))
        inicio = {"esteira": "sh esteira", "caixa_do_produto": mapa_da_trava()["caixa_do_produto"], "tela_do_app": mapa_da_trava()["tela_do_app"]}[curto]
        ferramenta, dados = "Bash", {"command": f"{inicio} {palavras}"}
    else:  # relogio: só o papel e a pasta; a trava confere o papel e a pausa
        ferramenta, dados = "relogio", {}
    return {"ferramenta": ferramenta, "dados": dados, "arquivos": arquivos, "pasta": pasta, "carimbo_de": {"ferramenta": curto, "argumentos": argumentos}}


def traduzir(evento: dict) -> dict:
    if not isinstance(evento, dict):
        raise PedidoInvalido("o evento do vigia do Codex não é um objeto JSON.")
    nome = nome_da_ferramenta(evento.get("tool_name") or "")
    if "spawn" in nome.lower() and nome != "spawn_agent" and not nome.startswith("mcp__") and (EVENTOS.get(evento.get("hook_event_name") or "") == "antes"):
        raise PedidoInvalido(f"`{nome}` cria agente por um caminho que o Delta-11 não confere: chame o papel com `spawn_agent` "
                             "(com `agent_type`, `task_name`, `message` e `fork_turns: \"none\"`).")
    entrada = evento.get("tool_input")
    agente, tipo = evento.get("agent_id") or "", evento.get("agent_type") or ""
    # A conversa principal não traz agent_type: é o ATLAS. Um agente chamado sempre traz (o `default` quando não tem papel): sem ele, sem papel.
    papel = tipo.lower() if tipo else ("" if agente else "atlas")
    raiz = None
    try:
        raiz = raiz_do_produto()
    except Exception:
        raiz = None
    pedido = {
        "evento": EVENTOS.get(str(evento.get("hook_event_name") or ""), ""),
        "papel": papel,
        "agente_id": agente,
        "sessao": evento.get("session_id") or "",
        "pasta": evento.get("cwd") or "",
        "ferramenta": nome,
        "dados": entrada if isinstance(entrada, dict) else (entrada or {}),
        "arquivos": [],
        "origem": evento.get("source") or "",
        "conversa": evento.get("transcript_path") or "",
        # O Claude Code guarda a conversa de cada agente numa pasta só dela; o Codex guarda todas as de um dia juntas. Só o fim do agente diz a dele.
        "conversa_do_agente": evento.get("agent_transcript_path") or "",
        # O Codex só chama agente em segundo plano (quem espera é o `wait_agent`): não há `run_in_background` para a trava conferir.
        "chamada_assincrona": True,
        "tool_use_id": evento.get("tool_use_id") or "",
        "entrada_original": entrada,
        "ferramenta_original": nome,
    }
    if "tool_response" in evento:
        pedido["tool_response"] = evento["tool_response"]
    if nome == "spawn_agent":
        pedido["acao_de_agente"] = "iniciar"
    elif nome in FERRAMENTAS_DE_PARAR:
        pedido["acao_de_agente"] = "parar"
        pedido["confirmar_depois"] = True
    elif nome in {"followup_task", "send_input", "multi_agent_v1send_input"}:
        pedido["acao_de_agente"] = "retomar"
    if pedido["evento"] == "depois" and nome == "apply_patch":  # o relógio mede o que o Documentador escreveu: aqui um patch ilegível só deixa a lista vazia
        try:
            pedido["ferramenta"] = "Edit"
            base = Path(pedido["pasta"] or ".")
            pedido["arquivos"] = [str(base / a) for a in arquivos_do_patch((entrada or {}).get("command") if isinstance(entrada, dict) and isinstance(entrada.get("command"), str) else "")]  # o relógio lê o arquivo: caminho inteiro, como o Claude Code dá
        except PedidoInvalido:
            pass
        return pedido
    if pedido["evento"] == "depois" and nome in (PREFIXO_DO_SERVIDOR + "escrever", PREFIXO_DO_SERVIDOR + "editar"):  # o relógio também registra o que o servidor escreveu
        try:
            traduzido = traduzir_ferramenta_do_servidor(nome, entrada, raiz)
            pedido.update(ferramenta=traduzido["ferramenta"], dados=traduzido["dados"], pasta=traduzido["pasta"] or pedido["pasta"])
            pedido["arquivos"] = [str(Path(a).expanduser() if Path(a).expanduser().is_absolute() else Path(pedido["pasta"] or ".") / Path(a).expanduser()) for a in traduzido["arquivos"]]
        except PedidoInvalido:
            pass  # a escrita que o servidor recusou não deixou arquivo: nada a registrar
        return pedido
    if pedido["evento"] != "antes" and nome not in FERRAMENTAS_DE_AGENTES:
        return pedido
    if nome == "apply_patch":
        pedido["ferramenta"], pedido["dados"] = "Edit", {"command": texto_do((entrada or {}).get("command") if isinstance(entrada, dict) else None, "command", True)}
        pedido["arquivos"] = arquivos_do_patch(pedido["dados"]["command"])
    elif nome == "Bash":
        pedido["dados"] = {"command": texto_do((entrada or {}).get("command") if isinstance(entrada, dict) else None, "command", True)}
    elif nome == "spawn_agent":
        dados = entrada if isinstance(entrada, dict) else {}
        # A lei Carga: o V2 copia a conversa de quem chama sem `fork_turns: "none"` (medido: 80 a 98 mil tokens ao nascer); o V1, com
        # `fork_context: true`. Só na hora de chamar (o "depois" do Codex pode vir com a entrada mudada, e já não há o que barrar).
        copia_v1 = dados.get("fork_context") not in (None, False)
        sem_copia = dados.get("fork_turns") == "none" or ("fork_turns" not in dados and dados.get("fork_context") is False)
        if pedido["evento"] == "antes" and (copia_v1 or not sem_copia):
            raise PedidoInvalido("chame o agente com `fork_turns: \"none\"`: ele começa só com a ordem na `message`, sem a conversa de quem chamou "
                                 "(a lei Carga do Delta-11; sem isso, o Codex copia a conversa inteira para o agente novo).")
        mensagem = dados.get("message") if isinstance(dados.get("message"), str) else ""
        itens = " ".join(i.get("text", "") for i in dados.get("items", []) if isinstance(i, dict) and isinstance(i.get("text"), str)) if isinstance(dados.get("items"), list) else ""
        pedido["ferramenta"] = "Agent"
        pedido["dados"] = {"subagent_type": dados.get("agent_type") if isinstance(dados.get("agent_type"), str) else "", "prompt": (mensagem + " " + itens).strip(),
                           "task_name": dados.get("task_name") if isinstance(dados.get("task_name"), str) else ""}
        if pedido["dados"]["subagent_type"] == "cronos":
            quadro = quadro_declarado_da_tarefa(pedido["dados"]["task_name"], raiz)
            if quadro:
                pedido["dados"].update(quadro_declarado=quadro, quadro_declarado_origem="task_name")
    elif nome in FERRAMENTAS_DE_MENSAGEM:
        dados = entrada if isinstance(entrada, dict) else {}
        pedido["ferramenta"] = "SendMessage"
        pedido["dados"] = {"to": alvo_de_mensagem(dados.get("target") if isinstance(dados.get("target"), str) else ""),
                           "message": dados.get("message") if isinstance(dados.get("message"), str) else ""}
    elif nome in FERRAMENTAS_DE_PARAR:
        dados = entrada if isinstance(entrada, dict) else {}
        pedido["ferramenta"] = "TaskStop"
        pedido["dados"] = {"task_id": dados.get("target") if isinstance(dados.get("target"), str) else ""}
    elif nome == "view_image":
        pedido["ferramenta"], pedido["dados"] = "Read", {"file_path": texto_do((entrada or {}).get("path") if isinstance(entrada, dict) else None, "path", True)}
    elif nome.startswith(PREFIXO_DO_SERVIDOR):
        pedido.update(traduzir_ferramenta_do_servidor(nome, entrada, raiz))
    # wait_agent, list_agents, resume_agent e as demais ferramentas do Codex ficam com o nome que o Codex deu: a trava só barra o que conhece
    # como perigoso (e toda ferramenta `mcp__` de outro servidor, que o Delta-11 não conhece).
    return pedido


def raiz_do_produto() -> Path:
    """A pasta do produto: onde vivem os ganchos (<produto>/.claude/hooks/delta-11/motores/codex.py). Quem manda é o lugar do arquivo que
    roda, não a pasta em que o Codex abriu (uma cópia de candidata tem a própria pasta .claude/ e a trava dela não é a do produto)."""
    return AQUI.parent.parent.parent.parent


def raiz() -> Path | None:
    achada = raiz_do_produto()
    return achada if (achada / ".delta-11").is_dir() else None


def avisar(texto: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": texto}}))


def resposta_vazia() -> str:
    """O que o vigia escreve quando não tem nada a dizer: o SubagentStop do Codex exige JSON na saída (texto simples é inválido)."""
    return "{}"


def carregar_o_carimbo():
    especificacao = importlib.util.spec_from_file_location("carimbo_do_vigia", AQUI.parent / "carimbo.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def liberar(pedido: dict, raiz_da_pasta: Path) -> str | None:
    """O que o vigia escreve quando a trava liberou o pedido. Numa ferramenta do servidor do Delta-11: o carimbo (`allow` com `updatedInput`
    igual aos argumentos mais o carimbo assinado com a chave do produto, que mora fora da pasta). Nas outras: nada (o Codex segue).
    Sem chave, o carimbo não nasce: levanta PedidoInvalido e a trava barra (o servidor recusaria de qualquer jeito, e assim o motivo chega
    ao agente). O `Bash` e o `apply_patch` nunca são carimbados."""
    if pedido.get("acao_de_agente") and pedido.get("evento") == "antes":
        import registro_de_cronos as registro
        registro.preparar_acao_codex(pedido)
    de = pedido.get("carimbo_de")
    if not de:
        return None
    carimbo = carregar_o_carimbo()
    try:
        chave = carimbo.ler_chave(carimbo.id_do_produto(raiz_da_pasta))
    except carimbo.ChaveIndisponivel as erro:
        raise PedidoInvalido(f"não deu para carimbar o pedido: {erro}. Quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`.")
    selo = carimbo.carimbar(chave, pedido["papel"], de["ferramenta"], de["argumentos"])
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                              "updatedInput": {**de["argumentos"], CAMPO_DO_CARIMBO: selo}}}, ensure_ascii=False)


def gaveta_do_sistema():
    """A gaveta do sistema (sistemas/), carregada pelo caminho: ao lado dos ganchos (na pasta instalada) ou em 03-motor (na fonte)."""
    for pasta in (AQUI.parent, AQUI.parent.parent):
        if (pasta / "sistemas" / "__init__.py").is_file():
            especificacao = importlib.util.spec_from_file_location("sistemas", pasta / "sistemas" / "__init__.py")
            modulo = importlib.util.module_from_spec(especificacao)
            especificacao.loader.exec_module(modulo)
            return modulo.gaveta()
    raise FileNotFoundError("falta a gaveta do sistema (sistemas/) ao lado dos ganchos: o motor do Delta-11 não está instalado por inteiro "
                            "(quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`).")


def processo_do_motor() -> int:
    """O processo do Codex desta conversa: o primeiro ancestral cujo programa se chama codex (A PROVAR NO ENSAIO: com o servidor de fundo
    compartilhado, o ancestral pode ser o mesmo para várias conversas; por isso a conversa só se sabe viva também pelo arquivo dela)."""
    gaveta = gaveta_do_sistema()
    return next((p for p in (gaveta.ancestral_chamado(n) for n in NOMES_DO_PROCESSO) if p), 0)


def pasta_das_conversas() -> Path:
    """Onde o Codex grava as conversas (`~/.codex/sessions/AAAA/MM/DD/rollout-<hora>-<id da conversa>.jsonl`, codex-rs/rollout/src/recorder.rs).
    Respeita a casa de mentira dos pulsos (carimbo.casa): nunca olha a casa de verdade num pulso."""
    return carregar_o_carimbo().casa() / ".codex" / "sessions"


def arquivo_da_conversa(sessao: str) -> Path | None:
    """O arquivo da conversa (o `rollout-...-<sessao>.jsonl`, que pode estar comprimido em `.jsonl.zst`); None se não achou ou se a sessão não parece um id."""
    if not sessao or not re.fullmatch(r"[A-Za-z0-9-]+", sessao):
        return None
    pasta = pasta_das_conversas()
    if not pasta.is_dir():
        return None
    achados = [a for a in pasta.glob(f"*/*/*/rollout-*-{sessao}.jsonl*") if a.is_file()]
    return max(achados, key=lambda a: a.stat().st_mtime) if achados else None


def _metadados_da_conversa(arquivo: Path) -> dict:
    """Compatibilidade com session_meta 0.171/0.172: lê só a primeira linha, nunca conteúdo de mensagens.
    A transcrição não é uma API estável. Sem esse formato, os hooks e seus sinais continuam sendo a fonte primária."""
    try:
        with arquivo.open(encoding="utf-8") as fluxo:
            linha = json.loads(fluxo.readline())
        if linha.get("type") != "session_meta":
            return {}
        dados = linha["payload"]
        origem = dados.get("source")
        origem = origem.get("subagent", {}).get("thread_spawn", {}) if isinstance(origem, dict) else {}
        return {"id": dados.get("id"), "pai": origem.get("parent_thread_id"), "tarefa": origem.get("agent_path")}
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return {}


def identidade_do_agente(agente: str, conversa: str = "") -> dict:
    arquivo = Path(conversa) if conversa else arquivo_da_conversa(agente)
    dados = _metadados_da_conversa(arquivo) if arquivo else {}
    return dados if dados.get("id") == agente else {}


def sinais_do_agente(registro: dict, *, incluir_proprio: bool = True) -> list[float]:
    """Somente o agente e seus descendentes: outras conversas na mesma pasta diária não dão sinal por ele."""
    propria = Path(registro["conversa_do_agente"]) if registro.get("conversa_do_agente") else arquivo_da_conversa(registro.get("agente", ""))
    pasta = pasta_das_conversas()
    dias = {pasta / time.strftime("%Y/%m/%d"),
            pasta / time.strftime("%Y/%m/%d", time.localtime(registro.get("quando") or registro.get("mudou") or time.time()))}
    if propria and propria.is_file():
        dias.add(propria.parent)
    arquivos = {a for dia in dias for a in dia.glob("*.jsonl") if a.is_file()}
    metadados = {a: _metadados_da_conversa(a) for a in arquivos}
    ids = {registro.get("agente")}
    for a, dados in metadados.items():
        if dados.get("pai") == registro.get("sessao") and registro.get("tarefa_canonica") and dados.get("tarefa") == registro["tarefa_canonica"]:
            ids.add(dados.get("id"))
            propria = a
    ids.discard(None)
    coordenadores = ids.copy()
    while True:
        novos = {d.get("id") for d in metadados.values() if d.get("pai") in ids and d.get("id")}
        if novos <= ids:
            break
        ids.update(novos)
    if not incluir_proprio:
        ids.difference_update(coordenadores)
    sinais = [a.stat().st_mtime for a, dados in metadados.items() if dados.get("id") in ids]
    if incluir_proprio and propria and propria.is_file():
        sinais.append(propria.stat().st_mtime)
    return sinais


def nome_e_o_codex(nome: str, sistema: str | None = None) -> bool:
    """O programa se chama `codex`; no Windows, `codex.exe` (o nome lá não diferencia maiúsculas). `sistema` é `os.name` (os pulsos dizem o outro)."""
    nome = os.path.basename(nome)
    if (sistema or os.name) == "nt":
        nome = nome.lower().removesuffix(".exe")
    return nome in NOMES_DO_PROCESSO


def processo_vivo(pid: int, sessao: str = "") -> bool:
    """A conversa do Codex ainda roda. O processo existe e se chama codex (um número reaproveitado por outro programa não passa) e, quando a
    conversa se conhece (`sessao`) e o arquivo dela foi achado, esse arquivo mudou há menos de `silencio_max` com o computador acordado: só o
    número do processo não basta, porque o Codex pode ter um servidor de fundo que vive além das conversas. Sem o arquivo, vale o processo."""
    if pid <= 0:
        return False
    gaveta = gaveta_do_sistema()
    if not gaveta.processo_existe(pid, False) or not nome_e_o_codex(gaveta.nome_do_processo(pid)):
        return False
    arquivo = arquivo_da_conversa(sessao)
    if arquivo is None:
        return True
    if str(AQUI.parent) not in sys.path:
        sys.path.insert(0, str(AQUI.parent))
    import registro_de_cronos as registro
    return registro.acordado_desde(arquivo.stat().st_mtime) < int(registro.mapa()["silencio_max_minutos"]) * 60


def pastas_privadas() -> list[Path]:
    return [carregar_o_carimbo().casa() / ".codex" / "sessions", carregar_o_carimbo().casa() / ".codex" / "archived_sessions"]


def caches_liberados(principal: Path) -> list[Path]:
    """Os caches em que a caixa do terminal grava: os mesmos de sempre, que moram na configuração do Claude Code da pasta (o motor comum)."""
    config = json.loads((principal / ".claude" / "settings.json").read_text(encoding="utf-8"))
    return [Path(c).expanduser() for c in config.get("sandbox", {}).get("filesystem", {}).get("allowWrite", [])]
