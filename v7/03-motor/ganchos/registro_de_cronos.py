"""Registro de CRONOS do motor do Delta-11 v7 (usado pela trava, pelo aviso de abertura e pelo gancho cronos-vivo).

Um CRONOS é conhecido pelo `agentId` que o programa de agentes devolve e pela pasta do quadro que ele conduz (tirada da
mensagem `Conduza .delta-11/quadro/<X>/`). "Trabalhando" vai do início ao fim da vez dele (ganchos de início e de fim
de agente); "a conversa dele roda" é o processo do programa de agentes que chamou o gancho estar vivo (qual processo é,
o tradutor diz: motor.py). O tempo de cada vez se
soma no trabalho do time daquele quadro (`trabalho/<quadro>.json`): a espera pelo dono e pelo tempo não conta, porque o
CRONOS encerra esperando; o relógio o diz ao CRONOS e ao ATLAS, para o freio do tempo.

Todo tempo aqui é tempo com o Mac acordado: o sono (e o computador desligado) não conta como silêncio, como linha parada
nem como trabalho do time. O motor guarda em `vivos/sono/historico.json` cada vez que o relógio da parede se afasta do relógio que para
no sono, e desconta essa diferença de toda idade que mede.
"""
from __future__ import annotations

import json
import hashlib
import os
import re
import time
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

import motor

PASTA = Path(__file__).resolve().parent / "vivos"
SONO = PASTA / "sono" / "historico.json"  # fora de vivos/*.json, que são os registros de CRONOS
ARQUITETOS = PASTA / "arquitetos"
QUADRO_NA_MENSAGEM = re.compile(r"\.delta-11/quadro/([A-Za-z0-9-]+)/")
QUADRO_DE_EQUIPE = re.compile(r"funcionalidade-[a-z0-9]+(?:-[a-z0-9]+)*")  # o quadro da equipe de uma funcionalidade (Camada 5)
QUADRO_CONDUZIDO = re.compile(r"\bconduz\w*\s*:?\s*[`'\"]?\.delta-11/quadro/([A-Za-z0-9-]+)/", re.IGNORECASE)


def quadro_conduzido(texto: str):
    """A pasta que o CRONOS conduz: a que vem depois de "Conduza"; sem ela, a única citada.
    Devolve "" quando a mensagem não cita pasta e None quando cita mais de uma sem dizer qual conduz
    (a issue #9: o recado que citava o estado da camada anterior registrava o CRONOS nela)."""
    conduzidos = {q.lower() for q in QUADRO_CONDUZIDO.findall(texto or "")}
    if conduzidos:
        return conduzidos.pop() if len(conduzidos) == 1 else None
    citados = {q.lower() for q in QUADRO_NA_MENSAGEM.findall(texto or "")}
    if not citados:
        return ""
    return citados.pop() if len(citados) == 1 else None


def mapa() -> dict:
    """Os valores vêm do mapa da trava (gerado de valores.md); sem ele, quem chamou barra ou avisa o defeito."""
    return json.loads((PASTA.parent / "lugares.json").read_text(encoding="utf-8"))


def acordado_agora() -> float:
    """O relógio que para quando o Mac dorme e volta a zero quando ele liga: o tempo acordado desde que ligou."""
    return time.clock_gettime(time.CLOCK_UPTIME_RAW) if hasattr(time, "CLOCK_UPTIME_RAW") else time.monotonic()


def ligado_em() -> float:
    """Quando o Mac ligou (relógio da parede), pelo relógio que conta também o sono: a marca do boot."""
    com_sono = getattr(time, "CLOCK_MONOTONIC_RAW", getattr(time, "CLOCK_BOOTTIME", None))
    return time.time() - (time.clock_gettime(com_sono) if com_sono is not None else time.monotonic())


def mesmo_boot(a: float, b: float) -> bool:
    return abs(a - b) < 120


def deslocamento() -> float:
    """O relógio da parede menos o que para quando o Mac dorme: dentro de um mesmo boot, só cresce no sono."""
    return time.time() - acordado_agora()


def agora_no_historico() -> list:
    return [time.time(), deslocamento(), ligado_em(), acordado_agora()]


def historico_do_sono() -> list:
    """Um registro por trecho acordado: [parede, deslocamento, boot, acordado] do último sinal desse trecho. Um trecho novo
    começa quando o Mac dorme (o deslocamento muda) ou liga de novo (o boot muda)."""
    try:
        return [h for h in json.loads(SONO.read_text(encoding="utf-8")) if isinstance(h, list) and len(h) == 4]
    except (OSError, ValueError):
        return []


def anotar_sono() -> None:
    """Cada gancho chama: no mesmo trecho, o último sinal anda (no máximo uma gravação por minuto); depois de um sono ou de
    um boot, começa outro trecho. A gravação é atômica: um arquivo novo trocado de uma vez."""
    novo = agora_no_historico()
    historico = historico_do_sono()
    ultimo = historico[-1] if historico else None
    if ultimo and mesmo_boot(ultimo[2], novo[2]) and abs(novo[1] - ultimo[1]) < 60:
        if novo[0] - ultimo[0] < 10:
            return
        historico[-1] = novo
    else:
        historico.append(novo)
    historico = [h for h in historico if novo[0] - h[0] < 30 * 86400][-400:]
    SONO.parent.mkdir(parents=True, exist_ok=True)
    provisorio = SONO.with_name(f".historico-{os.getpid()}.json")
    provisorio.write_text(json.dumps(historico), encoding="utf-8")
    os.replace(provisorio, SONO)


def _trecho_de(quando: float, historico: list) -> list:
    """O trecho acordado em que `quando` caiu. Até o último sinal de um trecho, é dele. Depois do último sinal e antes do
    primeiro instante possível do trecho seguinte (o último sinal mais o sono que veio, ou o boot novo), ainda é dele: o Mac
    só dormiu depois. O que vem depois do último trecho guardado é o de agora."""
    trechos = historico + [agora_no_historico()]
    for h, seguinte in zip(trechos, trechos[1:]):
        if quando <= h[0]:
            return h
        if mesmo_boot(h[2], seguinte[2]):
            if seguinte[1] - h[1] >= 60 and quando < h[0] + (seguinte[1] - h[1]):
                return h
        elif quando < seguinte[2]:
            return h
    return trechos[-1]


def acordado_desde(inicio: float, fim: float | None = None) -> float:
    """Os segundos com o Mac acordado entre `inicio` e `fim` (agora, sem fim). No mesmo boot: a parede menos o sono. Com
    um reinício no meio: o que faltava do boot de `inicio` até o último sinal dele, mais os boots do meio, mais o do fim."""
    ate = time.time() if fim is None else fim
    historico = historico_do_sono()
    de = _trecho_de(inicio, historico)
    para = agora_no_historico() if fim is None else _trecho_de(ate, historico)
    if mesmo_boot(de[2], para[2]):
        return max(0.0, (ate - inicio) - max(0.0, para[1] - de[1]))
    ultimos: dict = {}
    for h in historico:  # o último sinal de cada boot: até ali o Mac estava acordado
        chave = next((k for k in ultimos if mesmo_boot(k, h[2])), h[2])
        ultimos[chave] = h
    do_inicio = next((h for k, h in ultimos.items() if mesmo_boot(k, de[2])), de)
    no_de = max(0.0, do_inicio[3] - (inicio - de[1]))
    meio = sum(h[3] for k, h in ultimos.items() if de[2] + 120 <= k <= para[2] - 120)
    no_fim = max(0.0, ate - para[1])
    return min(max(0.0, ate - inicio), no_de + meio + no_fim)


def ultimo_sono() -> tuple[float, float]:
    """(quando o Mac voltou, quantos segundos ficou dormindo ou desligado): o maior intervalo que terminou na última hora;
    (0, 0) sem nenhum."""
    historico = historico_do_sono()
    achados = []
    for antes, depois in zip(historico, historico[1:]):
        if mesmo_boot(antes[2], depois[2]):
            parado, voltou = depois[1] - antes[1], antes[0] + (depois[1] - antes[1])
        else:  # ligou de novo: do último sinal do boot anterior até o boot novo
            parado, voltou = depois[2] - antes[0], depois[2]
        if parado >= 60 and time.time() - voltou < 3600:
            achados.append((voltou, parado))
    return max(achados, key=lambda a: a[1]) if achados else (0.0, 0.0)


def esteiras_rodando(raiz: Path | None = None) -> list[tuple[list[str], list[str]]]:
    """As esteiras que rodam agora: (os nomes de quem entrega, os quadros abertos quando ela começou), pelo sinal que cada
    uma deixa em `.delta-11/esteira/rodando/<nomes>-<pid>` (o de um processo morto não conta)."""
    pasta = (raiz or motor.raiz(obrigatoria=False) or Path(".")) / ".delta-11" / "esteira" / "rodando"
    achadas = []
    for sinal in sorted(pasta.glob("*")) if pasta.is_dir() else []:
        m = re.fullmatch(r"(.+)-(\d+)", sinal.name)
        if not m:
            continue
        try:
            linhas = sinal.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        comeco = motor.gaveta_do_sistema().inicio_do_processo(m.group(2))
        if not comeco or len(linhas) < 2 or linhas[1].strip() != comeco:
            try:
                sinal.unlink()  # o processo morreu (ou o número é de outro): o sinal sai
            except OSError:
                pass
            continue
        achadas.append((m.group(1).split(","), linhas[0].split()))
    return achadas


def quadros_conduzidos(registro: dict, raiz: Path) -> list[str]:
    """Os quadros que este CRONOS conduz: o dele, os que ele escreveu e, na Camada 5, o de toda equipe aberta (um CRONOS só conduz
    todas, mesmo a equipe em cujo quadro ele ainda não escreveu)."""
    conduzidos = {registro.get("quadro"), *registro.get("quadros", [])} - {None, ""}
    pasta = raiz / ".delta-11" / "quadro"
    if pasta.is_dir() and alcanca_a_quinta(registro.get("quadro") or ""):
        conduzidos |= {p.name for p in pasta.iterdir() if QUADRO_DE_EQUIPE.fullmatch(p.name) and quadro_aberto(raiz, p.name)}
    return sorted(conduzidos)


def quadro_se_mexe(registro: dict, raiz: Path) -> bool:
    """Algo nos quadros deste CRONOS mudou há menos de `travado_max` (Mac acordado): o `quadro.md`, uma linha, uma esteira."""
    limite = int(mapa()["travado_max_minutos"]) * 60
    quadros = set(quadros_conduzidos(registro, raiz))
    if any(set(dela) & quadros for _, dela in esteiras_rodando(raiz)):
        return True
    for quadro in quadros:
        pasta = raiz / ".delta-11" / "quadro" / quadro
        sinais = [a.stat().st_mtime for a in [pasta / "quadro.md", *(pasta / "linhas").glob("*.md")] if a.is_file()]
        if sinais and acordado_desde(max(sinais)) <= limite:
            return True
    return False


def equipe_tem_sinal(registro: dict, raiz: Path) -> bool:
    if quadro_se_mexe(registro, raiz):
        return True
    if registro.get("motor") == "codex":
        sinais = motor.tradutor_de("codex").sinais_do_agente(registro, incluir_proprio=False)
        return bool(sinais and acordado_desde(max(sinais)) < int(mapa()["silencio_max_minutos"]) * 60)
    return False


def processo_da_conversa() -> int:
    """O processo do programa de agentes desta conversa (o tradutor diz qual; no Claude Code, o ancestral chamado claude)."""
    return motor.processo_do_motor()


def roda(pid: int, programa: str = "", sessao: str = "") -> bool:
    """A conversa daquele processo ainda roda (o processo vive e é do programa de agentes que gravou o registro: o campo `motor`; a `sessao` é
    a conversa dele, que o Codex confere pelo arquivo da conversa)."""
    return motor.processo_vivo(pid, programa, sessao)


def conversa_roda(registro: dict) -> bool:
    """A conta única de "a conversa deste CRONOS ainda roda" (o vigia de fora, o painel, a trava e o relógio). No Codex, o arquivo da conversa do
    ATLAS fica parado enquanto ele espera o CRONOS: com o processo do Codex vivo, o sinal recente do próprio agente também prova a conversa
    (a issue #19: o painel dizia "a conversa fechou" com o CRONOS respondendo depois de retomado)."""
    pid, programa, sessao = registro.get("pid", 0), registro.get("motor", ""), registro.get("sessao", "")
    if roda(pid, programa, sessao):
        return True
    return programa == "codex" and roda(pid, programa, "") and ativo(registro)


def registros() -> list[dict]:
    if not PASTA.is_dir():
        return []
    achados = []
    for arquivo in sorted(PASTA.glob("*.json")):
        try:
            dado = json.loads(arquivo.read_text(encoding="utf-8"))
        except (ValueError, FileNotFoundError):  # estragado, ou apagado por outra conversa entre a lista e a leitura
            continue
        if not isinstance(dado, dict):
            continue
        if not isinstance(dado.get("quadro", ""), str):  # campo estragado é campo que falta
            dado["quadro"] = ""
        if "quadros" in dado:
            dado["quadros"] = [q for q in dado["quadros"] if isinstance(q, str)] if isinstance(dado["quadros"], list) else []
        dado["_arquivo"] = str(arquivo)
        achados.append(dado)
    return achados


def gravar(nome: str, dado: dict) -> None:
    PASTA.mkdir(exist_ok=True)
    destino = PASTA / nome
    provisorio = PASTA / f".registro-{os.getpid()}-{time.time_ns()}.tmp"
    provisorio.write_text(json.dumps({k: v for k, v in dado.items() if not k.startswith("_")}), encoding="utf-8")
    os.replace(provisorio, destino)


def nome_do_registro(agente: str) -> str:
    """Um nome de tarefa (/root/...) nunca vira caminho no disco."""
    return (agente if re.fullmatch(r"[A-Za-z0-9_-]+", agente) else "codex-" + hashlib.sha256(agente.encode()).hexdigest()) + ".json"


def refere_ao_agente(r: dict, alvo: str) -> bool:
    if not alvo:
        return False
    if alvo in (r.get("agente"), r.get("tarefa_canonica")):
        return True
    return "/" not in alvo and alvo == r.get("tarefa")


def _acao_codex(pedido: dict) -> tuple[Path, str]:
    identidade = [pedido.get("sessao"), pedido.get("tool_use_id")]
    nome = hashlib.sha256(json.dumps(identidade).encode()).hexdigest()
    dados = [*identidade, pedido.get("papel"), pedido.get("agente_id"), pedido.get("ferramenta_original"), pedido.get("entrada_original"), pedido.get("dados")]
    selo = hashlib.sha256(json.dumps(dados, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return PASTA / "acoes-codex" / (nome + ".json"), selo


def preparar_acao_codex(pedido: dict) -> None:
    """Reserva uma chamada já liberada; nenhuma ação é dada como executada no PreToolUse."""
    if not pedido.get("tool_use_id") or not pedido.get("sessao") or not pedido.get("acao_de_agente"):
        return
    arquivo, selo = _acao_codex(pedido)
    reserva = {"selo": selo, "quando": time.time()}
    if pedido["acao_de_agente"] == "retomar":
        # Como o alvo estava na hora da chamada: o Post decide por isto, não pelo relógio (no Windows o relógio anda de 15 em 15 ms,
        # e o fim do agente e a chamada caíam no mesmo instante: o agente que terminou depois voltava a "trabalhando").
        alvo = (pedido.get("dados") or {}).get("to") or ""
        alvos = [r for r in registros() if r.get("motor") == "codex" and r.get("sessao") == pedido["sessao"] and refere_ao_agente(r, alvo)]
        if len(alvos) == 1:
            reserva.update(alvo_trabalhava=bool(alvos[0].get("trabalhando")), mudou_do_alvo=alvos[0].get("mudou", 0))
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(reserva), encoding="utf-8")


def _resultado_codex(valor):
    """Saída nativa JSON, ou o mesmo JSON num bloco textual; erro e formato desconhecido não confirmam ação."""
    if isinstance(valor, str):
        try:
            return _resultado_codex(json.loads(valor))
        except ValueError:
            return None
    if not isinstance(valor, dict) or valor.get("isError") or valor.get("error"):
        return None
    if "content" in valor:
        if valor.get("isError") is not False or not isinstance(valor["content"], list):
            return None
        textos = [b.get("text", "") for b in valor["content"] if isinstance(b, dict) and b.get("type") == "text"]
        return _resultado_codex("".join(textos))
    return valor


def registrar_resultado_codex(pedido: dict) -> None:
    """Confirma apenas o Post da chamada liberada, com mesma sessão, id e argumentos. É idempotente."""
    if pedido.get("motor") != "codex" or pedido.get("evento") != "depois":
        return
    agente = pedido.get("agente_id") or ""
    if agente:
        conhecido = registro_do_agente_codex(agente)
        if conhecido and conhecido.get("trabalhando"):
            antigo = conhecido.get("_arquivo")
            if conhecido["agente"] != agente:
                conhecido["agente"] = agente
                conversa = motor.tradutor_de("codex").arquivo_da_conversa(agente)
                if conversa:
                    conhecido["conversa_do_agente"] = str(conversa)
            conhecido["ultimo_sinal"] = time.time()
            gravar(nome_do_registro(conhecido["agente"]), conhecido)
            if antigo and Path(antigo).name != nome_do_registro(conhecido["agente"]):
                Path(antigo).unlink(missing_ok=True)
    if not pedido.get("acao_de_agente") or not pedido.get("tool_use_id") or "tool_response" not in pedido:
        return
    arquivo, selo = _acao_codex(pedido)
    try:
        antes = json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if antes.get("selo") != selo or not 0 <= time.time() - antes.get("quando", 0) <= 600:
        return
    arquivo.unlink(missing_ok=True)  # até a falha consome a chamada; nunca repete efeitos
    resposta = _resultado_codex(pedido["tool_response"])
    acao, dados = pedido["acao_de_agente"], pedido.get("dados", {})
    sessao = pedido["sessao"]
    if acao == "iniciar":
        if dados.get("subagent_type") != "cronos" or not isinstance(resposta, dict):
            return
        agente = resposta.get("agent_id") or ""
        tarefa = resposta.get("task_name") or ""
        if not ((isinstance(agente, str) and re.fullmatch(r"[A-Za-z0-9_-]+", agente)) or
                (isinstance(tarefa, str) and re.fullmatch(r"/root(?:/[A-Za-z0-9_-]+)+", tarefa))):
            return
        declarado = dados.get("quadro_declarado") if dados.get("quadro_declarado_origem") == "task_name" else ""
        quadro = declarado or quadro_conduzido(dados.get("prompt") or "") or ""
        if not quadro:
            return
        curta = dados.get("task_name") or (tarefa.rsplit("/", 1)[-1] if tarefa else "")
        if tarefa and tarefa.rsplit("/", 1)[-1] != curta:
            return  # a resposta deve identificar a mesma tarefa solicitada e conferida
        meus = [r for r in registros() if r.get("motor") == "codex" and r.get("sessao") == sessao]
        conhecido = next((r for r in meus if r.get("agente") and
                          ((agente and r["agente"] == agente) or (curta and r.get("tarefa") == curta))), None)
        # SubagentStart/Stop podem ter rodado antes deste Post. Ele só acrescenta os aliases, sem ressuscitar um encerrado.
        if conhecido is None:
            conhecido = next((r for r in meus if not r.get("agente") and r.get("quadro") == quadro
                              and r.get("tarefa", "") == curta), {})
            if conhecido.get("_arquivo"):
                Path(conhecido["_arquivo"]).unlink(missing_ok=True)
            conhecido.update(agente=agente or "codex-" + hashlib.sha256((sessao + tarefa).encode()).hexdigest(),
                             quadro=quadro, sessao=sessao, motor="codex", pid=processo_da_conversa(),
                             trabalhando=True, inicio_da_vez=antes["quando"], mudou=antes["quando"], ultimo_sinal=time.time())
        conhecido.update(tarefa=curta)
        if tarefa:
            conhecido["tarefa_canonica"] = tarefa
        gravar(nome_do_registro(conhecido["agente"]), conhecido)
        return
    alvo = dados.get("to") if acao == "retomar" else dados.get("task_id")
    conhecidos = [r for r in registros() if r.get("motor") == "codex" and r.get("sessao") == sessao and refere_ao_agente(r, alvo or "")]
    if len(conhecidos) != 1:
        return
    r = conhecidos[0]
    if acao == "parar" and isinstance(resposta, dict) and "previous_status" in resposta:
        parado(r["agente"])
    elif acao == "retomar" and (pedido["tool_response"] == "" or
            isinstance(resposta, dict) and (resposta.get("submission_id") or resposta.get("status") == "running")):
        if "alvo_trabalhava" in antes:  # parado na hora da chamada e nada mudou desde então: a retomada o reabre
            reabre = not antes["alvo_trabalhava"] and r.get("mudou", 0) == antes["mudou_do_alvo"]
        else:
            reabre = r.get("mudou", 0) <= antes["quando"]
        if reabre or r.get("trabalhando"):
            # A retomada traz o processo de agora (a conversa pode ter sido aberta de novo) e o arquivo da conversa do agente (a issue #19).
            r["pid"] = processo_da_conversa() or r.get("pid", 0)
            arquivo = motor.tradutor_de("codex").arquivo_da_conversa(r.get("agente", "")) if not r.get("conversa_do_agente") else None
            if arquivo:
                r["conversa_do_agente"] = str(arquivo)
            r["ultimo_sinal"] = time.time()
            if not r.get("trabalhando"):
                r.update(trabalhando=True, inicio_da_vez=time.time(), mudou=time.time())
            gravar(nome_do_registro(r["agente"]), r)


def registro_do_agente_codex(agente: str, sessao: str = "", conversa: str = "") -> dict | None:
    """Casa o id do hook com o nome canônico devolvido por spawn, sem ler as mensagens da conversa."""
    meus = [r for r in registros() if r.get("motor") == "codex" and (not sessao or r.get("sessao") == sessao)]
    direto = next((r for r in meus if r.get("agente") == agente), None)
    if direto:
        return direto
    tradutor = motor.tradutor_de("codex")
    identidade = tradutor.identidade_do_agente(agente, conversa)
    return next((r for r in meus if identidade.get("pai") == r.get("sessao") and
                 identidade.get("tarefa") and identidade["tarefa"] == r.get("tarefa_canonica")), None)


def trabalhando_em(quadro: str) -> list[dict]:
    """CRONOS desse quadro que estão trabalhando agora, numa conversa que ainda roda."""
    equipe = QUADRO_DE_EQUIPE.fullmatch(quadro)
    return [r for r in registros() if (r.get("quadro") == quadro or quadro in r.get("quadros", [])
            or (equipe and alcanca_a_quinta(r.get("quadro") or ""))) and r.get("trabalhando") and conversa_roda(r) and ativo(r)]


def velho(registro: dict) -> bool:
    """Outro CRONOS, de outra conversa, conduziu o mesmo quadro depois deste: o que este tem na memória ficou velho."""
    quadros = {registro.get("quadro"), *registro.get("quadros", [])} - {None, ""}
    return any(r.get("sessao") != registro.get("sessao") and quadros & {r.get("quadro"), *r.get("quadros", [])}
               and r.get("mudou", 0) > registro.get("mudou", 0) for r in registros())


def parado(agente: str) -> None:
    """O ATLAS parou o CRONOS (TaskStop): o gancho de fim não roda; ele deixa de trabalhar aqui (a vez dele conta até o último sinal)."""
    for r in registros():
        if r.get("agente") == agente:
            if r.get("trabalhando") and r.get("inicio_da_vez"):
                somar_trabalho(r.get("quadro", ""), vez_acordada(r))
            r.update({"trabalhando": False, "mudou": time.time(), "inicio_da_vez": 0})
            gravar(nome_do_registro(agente), r)
    (ARQUITETOS / nome_do_registro(agente)).unlink(missing_ok=True)  # um ARQUITETO parado também deixa de barrar os outros


def quadro_aberto(raiz: Path, quadro: str) -> bool:
    """Uma camada ou pedido com abertura ou quadro, e a situação do quadro não diz selado, encerrado, feito nem parada."""
    pasta = raiz / ".delta-11" / "quadro" / quadro
    texto = (pasta / "quadro.md").read_text(encoding="utf-8", errors="replace") if (pasta / "quadro.md").is_file() else ""
    if not (pasta / "abertura.md").is_file() and not texto:
        return False
    m = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto, re.IGNORECASE)
    valor = m.group(1).strip().strip("*_ ").lower() if m else ""
    return not (valor.startswith(("selad", "encerrad", "feit")) or re.match(r"parada\b", valor))


CREATED_BY_THE_SYSTEM = {"thumbs.db", "desktop.ini"}  # e os que começam com ponto (.DS_Store): não são de quem escreve o caderno


def read_amendments(root: Path) -> list[dict]:
    """O caderno de emendas da Luz (tudo o que está em `.delta-11/luz/emendas/`, menos os arquivos ocultos), para a trava e para a conferência. Um campo por linha, no começo da linha.
    `is_amendment`: arquivo comum (pasta, ligação simbólica e arquivo ilegível não são) com o nome `<AAAA-MM-DD>-<nome-curto>.md`; o que não é
    vem sem texto e não vale para nada, só para a conferência o acusar; `luz` ou `emendas` que não é pasta comum (ligação simbólica, mesmo quebrada, junção do Windows, arquivo) ou que não se consegue olhar também, e nada dela se lê.
    `has_text`: o `Acrescenta:` ou o `Troca:` preenchido na própria linha; `contradiction`: os campos do texto que não combinam (`both_texts`, os dois juntos; `text_in_wrong_field`, o trecho trocado com o texto no `Acrescenta:`; `no_old_excerpt`, o `Troca:` sem o trecho trocado), ou vazio. `situation`: uma de `AMENDMENT_SITUATIONS`, ou vazio se falta, se é outra palavra ou se há duas diferentes; `open` e `done`: aberta e feita;
    `approved`: o `Sim do dono:` com data e hora que existem e já chegaram; `awaiting_approval`: a linha do sim está lá, vazia; `changes_light`: o
    `Trecho da Luz trocado:` preenchido, que vem em `old_excerpt` (o `Troca:`, em `new_excerpt`); `counts_words`: feita que só acrescenta e ainda não entrou na Luz; `layer`: a camada mais baixa
    atingida (0 sem número de 1 a 7). A substituída e a recusada não valem para nada. Pasta ausente e arquivo ilegível não derrubam."""
    found = []

    def named(entries: list[Path], name: str) -> list[Path]:
        # em qualquer tamanho de letra: a resposta é a mesma no disco que diferencia maiúsculas e no que não
        return [entry for entry in entries if entry.name.lower() == name]

    def open_folder(folder: Path) -> list[Path]:
        """O que há na pasta comum. O que tem o nome dela e não é pasta comum, ou não se consegue olhar, entra na lista só com o nome, para a conferência o acusar."""
        import laudo  # só quando a pasta existe: é dele a forma de reconhecer a junção do Windows, que o `is_symlink` não vê
        try:
            if not laudo.e_ponto_de_atalho(os.lstat(folder)):
                return sorted(folder.iterdir())  # num arquivo comum, também é `OSError`
        except OSError:
            pass  # o que não se consegue olhar não vale
        found.append({"name": folder.name, "is_amendment": False, "text": "", **amendment_state("")})
        return []

    try:
        project_entries = sorted((root / ".delta-11").iterdir())
    except OSError:
        return []
    for light in named(project_entries, "luz"):
        for folder in named(open_folder(light), "emendas"):
            for item in open_folder(folder):
                if item.name.startswith(".") or item.name.lower() in CREATED_BY_THE_SYSTEM:
                    continue
                text = ""
                try:
                    is_amendment = bool(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}-.+\.md", item.name)) and item.is_file() and not item.is_symlink()
                    if is_amendment:
                        text = unicodedata.normalize("NFC", item.read_text(encoding="utf-8", errors="replace")).lstrip("\ufeff")
                except OSError:
                    is_amendment = False
                found.append({"name": item.name, "is_amendment": is_amendment, "text": text, **amendment_state(text)})
    return found


AMENDMENT_SITUATIONS = ("aberta", "feita", "substituída", "recusada")


def is_real_date(value: str, pattern: str, date_format: str) -> bool:
    """O valor tem o formato pedido e é uma data que existe e já chegou (com um dia de folga, por causa do fuso)."""
    try:
        return bool(re.fullmatch(pattern, value)) and datetime.strptime(value, date_format) <= datetime.now() + timedelta(days=1)
    except ValueError:  # o formato certo com uma data que não existe
        return False


def amendment_state(text: str) -> dict:
    text = re.sub(r"(?ms)^[ \t]*(```|~~~).*?(?:^[ \t]*\1[^\n]*$|\Z)", "", text)  # um exemplo em bloco de código não é campo

    def values(field: str) -> list[str]:
        return [line[len(field):].strip() for line in text.splitlines() if line.lower().startswith(field.lower())]

    def is_filled(field: str) -> bool:
        # o molde sem preencher (`<o trecho velho>`) e o "nenhum" de quem não troca nada não são valor
        value = (values(field) or [""])[0]
        return bool(re.search(r"\w", value)) and not re.fullmatch(r"<[^>]*>|nenhum[.]?|não[.]?", value, re.IGNORECASE)

    situations = {value.rstrip(".").lower() for value in values("Situação:")}
    situation = situations.pop() if len(situations) == 1 else ""
    situation = situation if situation in AMENDMENT_SITUATIONS else ""
    approvals = values("Sim do dono:")
    entered_light = any(is_real_date(value, r"[0-9]{4}-[0-9]{2}-[0-9]{2}", "%Y-%m-%d") for value in values("Entrou na Luz:"))
    adds, replaces, changes_light = is_filled("Acrescenta:"), is_filled("Troca:"), is_filled("Trecho da Luz trocado:")
    contradiction = ("both_texts" if adds and replaces else "text_in_wrong_field" if adds and changes_light
                     else "no_old_excerpt" if replaces and not changes_light else "")
    layer = re.match(r"[1-7]\b", (values("Camada mais baixa atingida:") or [""])[0])
    return {"situation": situation, "open": situation == "aberta", "done": situation == "feita",
            "approved": bool(approvals) and is_real_date(approvals[0], r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}", "%Y-%m-%d %H:%M"),
            "awaiting_approval": bool(approvals) and not any(approvals),
            "has_text": adds or replaces, "contradiction": contradiction,
            "changes_light": changes_light,
            "old_excerpt": (values("Trecho da Luz trocado:") or [""])[0], "new_excerpt": (values("Troca:") or [""])[0],
            "counts_words": situation == "feita" and adds and not replaces and not entered_light,
            "layer": int(layer.group()) if layer else 0}


CAMADA_1 = re.compile(r"^(?:camadas?|bloco)-1(?:-|$)", re.IGNORECASE)  # a Camada 1, sozinha, num bloco (`camada-1-2`) ou reaberta (`camada-1-r1`)


def dia_1_aberto(raiz: Path) -> bool:
    """O Dia 1 (a Camada 1, a Luz) está aberto: ela nunca selou (não há arquivo de estado dela) ou foi reaberta e a
    reabertura não selou. Nele, o ATLAS mexe no navegador e nos programas do dono sem hora liberada."""
    estado = raiz / ".delta-11" / "estado"
    if not (estado.is_dir() and any(CAMADA_1.match(a.stem) for a in estado.glob("*.md"))):
        return True
    quadro = raiz / ".delta-11" / "quadro"
    return quadro.is_dir() and any(p.is_dir() and CAMADA_1.match(p.name) and quadro_aberto(raiz, p.name) for p in quadro.iterdir())


def hora_liberada(raiz: Path) -> str:
    """Até quando o dono liberou a tela ("AAAA-MM-DD HH:MM"), pela mesma conta da tela do app (`tela-do-app.py`,
    `liberada_ate`): um fato, um lugar. Sem hora liberada, ou com ela vencida, devolve vazio."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("tela_do_app", PASTA.parent / "tela-do-app.py")
    tela = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tela)
    try:
        return tela.liberada_ate(raiz)
    except tela.Recusa:
        return ""


def pode_mexer(raiz: Path) -> bool:
    """Mexer na tela, no navegador e nos programas do dono: no Dia 1, ou na hora que ele liberou."""
    return dia_1_aberto(raiz) or bool(hora_liberada(raiz))


TRABALHO = PASTA / "trabalho"


def fim_da_vez(registro: dict) -> float | None:
    """Agora (None); para um CRONOS caído (sem sinal), a última vez que a conversa dele mudou."""
    conversa = Path(registro.get("conversa_do_agente") or "")
    if conversa.is_file() and not ativo(registro):
        return min(time.time(), conversa.stat().st_mtime)
    return None


def vez_acordada(registro: dict) -> float:
    """Os segundos da vez em curso de um CRONOS, com o Mac acordado (o sono não é trabalho do time)."""
    return acordado_desde(registro["inicio_da_vez"], fim_da_vez(registro)) if registro.get("inicio_da_vez") else 0.0


def somar_trabalho(quadro: str, segundos: float) -> None:
    if not quadro or segundos <= 0:
        return
    TRABALHO.mkdir(parents=True, exist_ok=True)
    arquivo = TRABALHO / f"{quadro}.json"
    try:
        antes = float(json.loads(arquivo.read_text(encoding="utf-8")).get("segundos", 0))
    except (OSError, ValueError):
        antes = 0.0
    arquivo.write_text(json.dumps({"quadro": quadro, "segundos": antes + segundos}), encoding="utf-8")


def trabalho(quadro: str) -> int:
    """Os segundos de trabalho do time num quadro: as vezes dos CRONOS dele que terminaram, mais a que está em curso."""
    try:
        feito = float(json.loads((TRABALHO / f"{quadro}.json").read_text(encoding="utf-8")).get("segundos", 0))
    except (OSError, ValueError):
        feito = 0.0
    em_curso = sum(vez_acordada(r) for r in registros()
                   if r.get("quadro") == quadro and r.get("trabalhando") and r.get("inicio_da_vez") and conversa_roda(r))
    return int(feito + em_curso)


def quadros_com_trabalho() -> list[str]:
    nomes = {a.stem for a in TRABALHO.glob("*.json")} if TRABALHO.is_dir() else set()
    return sorted(nomes | {r["quadro"] for r in registros() if r.get("quadro") and r.get("trabalhando") and r.get("inicio_da_vez")})


def frase_do_trabalho(quadros: list[str]) -> str:
    """O que o relógio diz: `Trabalho do time em <quadro>: <minutos> min`, um por quadro."""
    return " ".join(f"Trabalho do time em {q}: {trabalho(q) // 60} min." for q in quadros)


CAMADAS = PASTA / "camadas"  # a camada original em que cada agente (fora o CRONOS) escreveu a própria linha
CAMADA_GUARDADA_DIAS = 30  # um agente de conversa antiga não volta: a anotação dele sai sozinha


def anotacao_do_agente(pedido: dict) -> dict:
    """O que o motor guardou de um agente (fora o CRONOS): a camada ou a equipe em que escreveu a própria linha (`camada`), o quadro em que
    nasceu (`nascimento`) e o nome da linha dele ali (`linha`, como `destruidor-1`). No Codex o nome do agente pode se repetir entre conversas: lá só vale a mesma conversa."""
    if not pedido.get("agente_id"):
        return {}
    try:
        anterior = json.loads((CAMADAS / nome_do_registro(pedido["agente_id"])).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(anterior, dict) or (pedido.get("motor") == "codex" and anterior.get("sessao") != pedido.get("sessao")):
        return {}
    if not all(isinstance(anterior.get(campo, ""), str) for campo in ("camada", "nascimento", "linha")):
        return {}  # um campo estragado derruba a anotação inteira: a metade que sobra faria o agente de uma equipe passar por alguém de fora
    camada, nascimento = anterior.get("camada", "").lower(), anterior.get("nascimento", "").lower()
    if camada and not (re.fullmatch(r"camada-\d+", camada) or QUADRO_DE_EQUIPE.fullmatch(camada)):
        return {}  # só a camada original e a equipe se gravam em `camada`: esta foi mexida
    if nascimento.startswith("funcionalidade-") and camada != nascimento:
        return {}  # nascido numa equipe e sem dizer que é dela: a gravação põe os dois juntos, então esta foi mexida
    return anterior


def anotacao_estragada(pedido: dict) -> bool:
    """A anotação deste agente existe e não diz de que quadro ele é (cortada, ou com um campo estragado): não se sabe se ele é de uma equipe."""
    if not pedido.get("agente_id") or (pedido.get("papel") or "") == "cronos":
        return False
    try:
        guardada = json.loads((CAMADAS / nome_do_registro(pedido["agente_id"])).read_text(encoding="utf-8"))
    except OSError:  # não há anotação
        return False
    except ValueError:
        return True
    if not isinstance(guardada, dict):
        return True
    if pedido.get("motor") == "codex" and guardada.get("sessao") != pedido.get("sessao"):
        return False  # é de outra conversa
    meu = anotacao_do_agente(pedido)
    return not (meu.get("camada") or meu.get("nascimento"))


def gravar_anotacao_do_agente(pedido: dict, campos: dict) -> None:
    CAMADAS.mkdir(parents=True, exist_ok=True)
    for velha in CAMADAS.glob("*.json"):
        try:
            if time.time() - velha.stat().st_mtime > CAMADA_GUARDADA_DIAS * 86400:
                velha.unlink()
        except OSError:
            pass  # outra conversa apagou primeiro
    provisorio = CAMADAS / f".camada-{os.getpid()}-{time.time_ns()}.tmp"
    provisorio.write_text(json.dumps({**campos, "sessao": pedido.get("sessao") or "", "quando": time.time()}), encoding="utf-8")
    os.replace(provisorio, CAMADAS / nome_do_registro(pedido["agente_id"]))


def anotar_camada_do_agente(pedido: dict, camada: str, linha: str) -> str:
    """Um papel por agente, entre camadas: o agente que escreveu a própria linha numa camada original não escreve a de outra
    (a regra do CRONOS em `anotar_quadros`, para os outros papéis). Reaberturas, pedidos e o alarme não chegam aqui.
    Devolve o motivo da recusa, ou "". No Codex o nome do agente pode se repetir entre conversas: lá só vale a mesma conversa."""
    anterior = anotacao_do_agente(pedido)
    if anterior.get("camada") and anterior["camada"] != camada:
        return (f"um papel por agente: este agente trabalhou em {anterior['camada']}, e cada papel de {camada} é um agente novo. "
                "Avise quem chamou você e encerre; ele põe outro agente.")
    if not anterior.get("camada"):
        nascido = anterior.get("nascimento")
        gravar_anotacao_do_agente(pedido, {"camada": camada, "nascimento": nascido or camada, "linha": anterior.get("linha", "") if nascido else linha})
    return ""


def anotar_nascimento(pedido: dict, quadro: str, linha: str) -> None:
    """Todo agente fica anotado no quadro em que nasceu: o da primeira linha própria que escreveu. Só a primeira vez grava."""
    anterior = anotacao_do_agente(pedido)
    if not anterior.get("nascimento") and not anterior.get("camada"):
        gravar_anotacao_do_agente(pedido, {"nascimento": quadro, "linha": linha})


def registro_do_cronos(pedido: dict) -> dict | None:
    agente = pedido.get("agente_id") or ""
    if not agente:
        return None
    if pedido.get("motor") == "codex":
        return registro_do_agente_codex(agente, conversa=pedido.get("conversa") or "")
    return next((r for r in registros() if r.get("agente") == agente), None)


def registro_estragado(pedido: dict) -> bool:
    """O registro deste CRONOS existe e não diz que quadro ele conduz (cortado, ou sem o quadro). Todo registro nasce com o quadro: sem ele, o
    CRONOS de outra camada passaria pelo CRONOS da Camada 5 nos quadros das equipes."""
    if not pedido.get("agente_id"):
        return False
    meu = registro_do_cronos(pedido)
    if meu is not None:
        return not meu.get("quadro")
    try:
        json.loads((PASTA / nome_do_registro(pedido["agente_id"])).read_text(encoding="utf-8"))
    except OSError:  # não há registro
        return False
    except ValueError:
        return True
    return True  # há registro, e ele não é o de um CRONOS


def quadro_de_nascimento(pedido: dict) -> str:
    """O quadro em que o agente nasceu: o do registro, para o CRONOS; o da primeira linha própria, para os outros. Sem anotação, ""."""
    if (pedido.get("papel") or "") == "cronos":
        return ((registro_do_cronos(pedido) or {}).get("quadro") or "").lower()
    anterior = anotacao_do_agente(pedido)
    return (anterior.get("nascimento") or anterior.get("camada") or "").lower()


def equipe_do_agente(pedido: dict) -> str:
    """O quadro da equipe de funcionalidade (`funcionalidade-<nome>`) a que o agente pertence, ou "", pela própria linha escrita no quadro da
    equipe. O CRONOS não é de equipe nenhuma: o da camada conduz todas (26/12)."""
    if (pedido.get("papel") or "") == "cronos":
        return ""
    quadro = (anotacao_do_agente(pedido).get("camada") or "").lower()
    return quadro if QUADRO_DE_EQUIPE.fullmatch(quadro) else ""


def alcanca_a_quinta(quadro: str) -> bool:
    """O quadro da Camada 5, de uma reaberta dela ou da pasta antiga que junta camadas e a inclui (`camada-5`, `camada-5-r1`, `camada-4-5-r1`),
    como em `conferencia.alcanca_a_quinta`, sem os quadros das equipes."""
    achado = re.fullmatch(r"camada-([1-7](?:-[1-7])*)(?:-r[1-9][0-9]*)?", quadro.lower())
    camadas = [int(n) for n in achado.group(1).split("-")] if achado else []
    return bool(camadas) and min(camadas) <= 5 <= max(camadas)


def anotar_quadros(pedido: dict, quadros: set[str]) -> str:
    """Confere a atribuição antes de registrar as reaberturas de uma mesma escrita."""
    r = registro_do_cronos(pedido)
    if r is None:
        return ""
    origem = r.get("quadro", "")
    for quadro in sorted(quadros):
        if QUADRO_DE_EQUIPE.fullmatch(quadro) and quadro != origem:
            if alcanca_a_quinta(origem):
                continue  # um CRONOS só, o da camada, conduz todas as equipes (26/12)
            return (f"este CRONOS conduz {origem}: o quadro de uma equipe de funcionalidade é do CRONOS da Camada 5 (ou de uma reaberta que "
                    "a alcança). Leve o recado a ele.")
        if re.fullmatch(r"camada-\d+", quadro) and quadro != origem:
            return f"este CRONOS conduz {origem}. Para conduzir {quadro}, o ATLAS chama um CRONOS novo com os dois últimos estados disponíveis."
    anteriores = set(r.get("quadros", []))
    novos = quadros - anteriores - {origem}
    if novos:
        r["quadros"] = sorted(anteriores | novos)
        gravar(nome_do_registro(r["agente"]), r)
    return ""


def parou_sem_o_gancho(conversa: Path) -> str:
    """Como parou o agente do Claude Code que caiu no erro da API (o limite de uso, o servidor fora) ou que o dono parou; "" quando não
    parou assim. A última mensagem da conversa dele é isso, e o gancho de fim não veio. Retomado, a conversa ganha mensagem nova e ele volta a contar. (22/12: três CRONOS caídos
    no erro 429 apareciam "trabalhando, com sinal" porque o substituto escrevia na mesma pasta, e o relógio somava os quatro.)"""
    try:
        with conversa.open("rb") as arquivo:
            arquivo.seek(max(0, arquivo.seek(0, os.SEEK_END) - 262144))  # o fim basta, e a conversa pode ter muitos megabytes
            linhas = arquivo.read().decode("utf-8", errors="replace").split("\n")
    except OSError:
        return ""
    for linha in reversed(linhas):
        try:
            dado = json.loads(linha)
        except ValueError:
            continue  # a linha em branco, a que ainda está sendo escrita e a que o corte do começo partiu
        if not isinstance(dado, dict) or dado.get("type") not in ("user", "assistant"):
            continue
        if dado.get("isApiErrorMessage") is True:
            return "caiu no erro da API"
        conteudo = (dado.get("message") or {}).get("content")
        if isinstance(conteudo, list):
            conteudo = "".join(str(b.get("text", "")) for b in conteudo if isinstance(b, dict))
        return "foi parado" if dado["type"] == "user" and str(conteudo).startswith("[Request interrupted by user") else ""
    return ""


def como_parou(registro: dict) -> str:
    """Como o CRONOS deste registro parou sem o gancho de fim; "" no Codex e quando não parou assim."""
    if registro.get("motor") == "codex":
        return ""
    return parou_sem_o_gancho(Path(registro.get("conversa_do_agente") or ""))


def caidos_a_retomar(raiz: Path, sessao: str) -> list[dict]:
    """Em cada quadro aberto que ficou sem ninguém, o último CRONOS desta conversa, se caiu ou foi parado: é quem o ATLAS retoma por
    mensagem, pelo `agentId`, quando o limite de uso ou o servidor voltam. O motor conta sozinho, sem gastar modelo."""
    ultimos = {}
    for r in sorted(registros(), key=lambda r: r.get("inicio_da_vez") or 0):
        if r.get("sessao") == sessao and r.get("agente") and r.get("trabalhando") and r.get("quadro") and not velho(r):
            ultimos[r["quadro"]] = r
    return [r for quadro, r in ultimos.items() if como_parou(r) and not trabalhando_em(quadro)
            and (quadro_aberto(raiz, quadro) or not (raiz / ".delta-11" / "quadro" / quadro / "quadro.md").is_file())]


def ativo(registro: dict) -> bool:
    """Um CRONOS que caiu no erro da API ou que o dono parou não conta (`parou_sem_o_gancho`). Parado sem o gancho de fim por
    outro motivo, deixa de contar quando a conversa toda para de mudar por `silencio_max` com o Mac acordado: a dele e a dos agentes
    que ele chamou (esperando um lote longo, só a dos chamados muda). Uma esteira rodando num quadro dele é sinal: o Construtor
    espera a entrega, sem escrever."""
    if registro.get("motor") == "codex":
        quadros = {registro.get("quadro"), *registro.get("quadros", [])} - {None, ""}
        if any(set(dela) & quadros for _, dela in esteiras_rodando()):
            return True
        sinais = motor.tradutor_de("codex").sinais_do_agente(registro)
        sinais.append(registro.get("ultimo_sinal") or registro.get("mudou") or registro.get("quando") or 0)
        return acordado_desde(max(sinais)) < int(mapa()["silencio_max_minutos"]) * 60
    conversa = Path(registro.get("conversa_do_agente") or "")
    if not conversa.is_file():
        return True
    if parou_sem_o_gancho(conversa):
        return False
    quadros = {registro.get("quadro"), *registro.get("quadros", [])} - {None, ""}
    if any(set(dela) & quadros for _, dela in esteiras_rodando()):
        return True
    pasta = conversa.parent
    conversas = list(pasta.glob("*.jsonl"))  # a principal não conta: o ATLAS e o vigia dele a mudam sempre
    mudou = max(c.stat().st_mtime for c in conversas if c.is_file())
    return acordado_desde(mudou) < int(mapa()["silencio_max_minutos"]) * 60


def trabalhando_na_linha(linha: Path) -> bool:
    try:
        texto = linha.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    m = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto, re.IGNORECASE)
    return bool(m and m.group(1).strip().strip("*_ ").lower().startswith("trabalhando"))


def papel_da_linha(linha: Path) -> str:
    return re.sub(r"-\d+\.md$", "", linha.name).lower()


def substituida(linha: Path) -> bool:
    """O CRONOS anotou no quadro dele que o agente desta linha foi substituído: uma linha do `quadro.md` cita o nome desta linha (`front-3`)
    e diz `substituído` (a Situação do brief, ou a seção "Briefs devolvidos e agentes substituídos"). Quem fecha a
    linha de quem caiu é o CRONOS, no quadro, que é dele; ninguém escreve na linha de outro. Antes, a linha de quem caiu dizia "trabalhando"
    para sempre (no painel, os falsos travados; no vigia, o falso trabalho parado), e a primeira tentativa adivinhava pela hora de uma linha
    mais nova do mesmo papel: com dois agentes do mesmo papel trabalhando juntos, o que caía sumia dos alarmes sem ninguém no lugar dele."""
    try:
        texto = (linha.parent.parent / "quadro.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    cita = re.compile(r"(?<![\w-])" + re.escape(linha.stem) + r"(?:\.md)?(?![\w-])", re.IGNORECASE)
    # O nome logo depois de "substituído por" é o substituto, que segue trabalhando: ele não conta (antes, `front-3 substituído por
    # front-4` tirava dos alarmes também o front-4).
    substituto = re.compile(r"substitu[ií]\w*\s+(?:por|pel[oa])\s+\S+", re.IGNORECASE)
    # A tabela "Pedidos dos agentes" cita a linha de quem pediu ao lado do pedido, que pode dizer "substituir" sem ninguém ter caído.
    linhas, nos_pedidos = [], False
    for l in texto.splitlines():
        if l.startswith("## "):
            nos_pedidos = l[3:].strip().lower().startswith("pedidos dos agentes")
        elif not nos_pedidos:
            linhas.append(l)
    return any(re.search(r"substitu[ií]", l, re.IGNORECASE) and cita.search(substituto.sub(" ", l)) for l in linhas)


def roda_por_ela(linha: Path, rodando: list[tuple[list[str], list[str]]]) -> bool:
    """Algo roda agora por conta desta linha: a esteira entregando pelo papel dela, ou um comando longo do produto pela caixa no quadro dela
    (a caixa não sabe de quem é o comando: enquanto ela roda, nenhuma linha daquele quadro conta como caída). Uma conta só, a do vigia e a
    do painel."""
    papel, quadro = papel_da_linha(linha), linha.parent.parent.name
    # Na equipe, só a esteira daquele quadro vale: o BACK de pagamento entregando não é sinal do BACK de agenda.
    equipe = QUADRO_DE_EQUIPE.fullmatch(quadro)
    return any((papel in nomes and (not equipe or quadro in dela)) or (nomes == ["caixa"] and quadro in dela) for nomes, dela in rodando)


def travados(registro: dict, raiz: Path) -> list[str]:
    """As linhas dos agentes deste CRONOS com a situação "trabalhando" e paradas há mais de `travado_max` com o Mac
    acordado: o agente dá sinal e não avança (valores.md). Linha mudada antes deste CRONOS começar é de um lote que já
    acabou: não conta. A esteira rodando por um agente é sinal dele. A linha do próprio CRONOS só conta parada quando
    nada no quadro se mexe: nem o `quadro.md`, nem a linha de um agente, nem uma esteira (ele espera os que chamou)."""
    limite, comeco = int(mapa()["travado_max_minutos"]) * 60, registro.get("mudou", 0)
    rodando = esteiras_rodando(raiz)
    achados, se_mexe = [], quadro_se_mexe(registro, raiz)
    for quadro in quadros_conduzidos(registro, raiz):
        pasta = raiz / ".delta-11" / "quadro" / quadro
        # Equipe que já fechou não tem mais ninguém trabalhando: linha velha dela não é agente travado.
        if QUADRO_DE_EQUIPE.fullmatch(quadro) and (pasta / "quadro.md").is_file() and not quadro_aberto(raiz, quadro):
            continue
        for linha in sorted((pasta / "linhas").glob("*.md")):
            try:
                quando = linha.stat().st_mtime
            except OSError:
                continue
            if not trabalhando_na_linha(linha) or comeco > quando or acordado_desde(quando) <= limite or substituida(linha):
                continue
            papel = papel_da_linha(linha)
            if (papel == "cronos" and se_mexe) or roda_por_ela(linha, rodando):
                continue
            achados.append(f"{quadro}/linhas/{linha.name}")
    return achados


def selo_declarado_incompleto(pasta: Path) -> bool:
    quadro = pasta / "quadro.md"
    if not quadro.is_file():
        return False
    texto = quadro.read_text(encoding="utf-8", errors="replace")
    if not re.search(r"^\s*[*_]*situa[cç][aã]o[*_]*\s*:\s*[*_ ]*selad[oa]\b", texto, re.I | re.M):
        return False
    selo = pasta / "selo.md"
    if not selo.is_file():
        return True
    registro = selo.read_text(encoding="utf-8", errors="replace")
    decisoes = re.findall(r"^\s*[*_]*decis[aã]o[*_]*\s*:(.*)$", registro, re.I | re.M)
    if [valor.strip(" *_\t\r").casefold() for valor in decisoes] != ["selado"]:
        return True
    linhas = iter(registro.splitlines())
    for linha in linhas:
        campos = [c.strip().casefold() for c in linha.strip().strip("|").split("|")]
        if len(campos) == 3 and campos[0] == "critério" and campos[1].startswith("prova") and campos[2] == "cumprido":
            break
    else:
        return True
    separador = next(linhas, "").strip().strip("|").split("|")
    if len(separador) != 3 or not all(re.fullmatch(r":?-{3,}:?", c.strip()) for c in separador):
        return True
    quantidade = 0
    for linha in linhas:
        if not linha.lstrip().startswith("|"):
            break
        campos = [c.strip() for c in re.split(r"(?<!\\)\|", linha.strip().strip("|"))]
        if len(campos) != 3 or not all(campos):
            return True
        if any(not any(letra.isalnum() for letra in campo) for campo in campos[:2]):
            return True
        resultado = campos[2].strip("*_ ").casefold()
        if resultado not in {"sim", "cumprido", "cumprida", "aprovado", "aprovada", "ok", "✓", "✔", "✅"}:
            return True
        quantidade += 1
    return quantidade == 0


def parados_no_meio(raiz: Path) -> list[str]:
    """Os quadros abertos com linhas "trabalhando" paradas há mais de `silencio_max` (Mac acordado), sem nenhum CRONOS
    trabalhando neles e sem esteira: o trabalho parou no meio (a conversa fechou, o CRONOS caiu), mesmo que o quadro diga
    que espera o dono. Uma frase por quadro."""
    limite = int(mapa()["silencio_max_minutos"]) * 60
    rodando = esteiras_rodando(raiz)
    frases = []
    quadros = raiz / ".delta-11" / "quadro"
    for pasta in sorted(p for p in quadros.iterdir() if p.is_dir()) if quadros.is_dir() else []:
        if pasta.name.startswith("camada-") and selo_declarado_incompleto(pasta):
            frases.append(f"{pasta.name}: o quadro diz selada; peça ao Selador que confira a decisão e a prova de cada critério.")
            continue
        if not quadro_aberto(raiz, pasta.name) or trabalhando_em(pasta.name.lower()) or any(pasta.name in dela for _, dela in rodando):
            continue
        conclusao = conclusao_do_quadro(pasta)
        paradas = [l.name for l in sorted((pasta / "linhas").glob("*.md")) if trabalhando_na_linha(l)
                   and l.stat().st_mtime > conclusao and acordado_desde(l.stat().st_mtime) > limite and not substituida(l)]
        if paradas:
            frases.append(f"{pasta.name}: {', '.join(paradas)} dizem trabalhando, sem nenhum CRONOS vivo nele")
    return frases


def conclusao_do_quadro(pasta: Path) -> float:
    """A conclusão explícita de uma vez posterior substitui suas linhas antigas, sem apagá-las.
    Só encerrar/pausar/falhar não é concluir; linhas que mudaram depois continuam sendo conferidas."""
    concluidas = []
    for linha in (pasta / "linhas").glob("cronos-*.md"):
        try:
            texto = linha.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto, re.IGNORECASE)
            valor = m.group(1).strip().strip("*_ ").lower() if m else ""
            if re.match(r"(?:encerrad[oa]\s*:\s*)?(?:pedido feito|conclu[ií]d[oa]|feit[oa]|selad[oa])\b", valor):
                concluidas.append(linha.stat().st_mtime)
        except OSError:
            continue
    return max(concluidas, default=0)


def anotar_pedido_de_arquiteto(sessao: str) -> None:
    """A trava deixou chamar um ARQUITETO: até ele começar (`cronos_nascer_max`), o pedido já conta como um trabalhando."""
    ARQUITETOS.mkdir(parents=True, exist_ok=True)
    (ARQUITETOS / f"pedido-{int(time.time() * 1000)}.json").write_text(json.dumps({"sessao": sessao, "inicio": time.time(), "pedido": True}), encoding="utf-8")


def arquiteto(agente: str, sessao: str, inicio: bool, conversa: str) -> None:
    """Gancho de início e fim do ARQUITETO: um por vez (a trava recusa o segundo enquanto este trabalha)."""
    arquivo = ARQUITETOS / f"{agente}.json"
    if not inicio:
        arquivo.unlink(missing_ok=True)
        return
    ARQUITETOS.mkdir(parents=True, exist_ok=True)
    for pedido in sorted(ARQUITETOS.glob("pedido-*.json"))[:1]:  # o pedido que virou este ARQUITETO
        pedido.unlink(missing_ok=True)
    arquivo.write_text(json.dumps({"agente": agente, "sessao": sessao, "pid": processo_da_conversa(), "motor": motor.programa(), "inicio": time.time(), "conversa": conversa}),
                       encoding="utf-8")


def arquitetos_trabalhando() -> list[dict]:
    """Os ARQUITETOS que trabalham agora: a conversa do Claude Code viva e a deles mudando há menos de `silencio_max`
    (o que caiu sem o gancho de fim deixa de contar, e o registro dele sai)."""
    limite = int(mapa()["silencio_max_minutos"]) * 60
    vivos = []
    for arquivo in sorted(ARQUITETOS.glob("*.json")) if ARQUITETOS.is_dir() else []:
        try:
            dado = json.loads(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if dado.get("pedido"):
            if time.time() - dado.get("inicio", 0) < recente():
                vivos.append(dado)
            else:
                arquivo.unlink(missing_ok=True)
            continue
        conversa = Path(dado.get("conversa") or "")
        mudou = conversa.stat().st_mtime if conversa.is_file() else dado.get("inicio", 0)
        if conversa_roda(dado) and acordado_desde(mudou) < limite and not parou_sem_o_gancho(conversa):
            vivos.append(dado)
        else:
            arquivo.unlink(missing_ok=True)
    return vivos


def recente() -> int:
    """`cronos_nascer_max` (valores.md): um pedido de CRONOS que não começou nesse tempo não começa mais."""
    return int(mapa()["cronos_nascer_max_segundos"])


def pedidos_recentes(sessao: str) -> list[dict]:
    agora = time.time()
    return [r for r in registros() if r.get("sessao") == sessao and not r.get("agente") and agora - r.get("quando", 0) < recente()]


def anotar_pedido(quadro: str, sessao: str, tarefa: str = "") -> None:
    """`tarefa`: o nome que o programa deu ao agente ao chamá-lo (o Codex endereça pelo nome da tarefa); vazio no Claude Code, que usa o agentId."""
    dado = {"quadro": quadro, "sessao": sessao, "pid": processo_da_conversa(), "motor": motor.programa(), "trabalhando": False, "agente": "", "quando": time.time()}
    if tarefa:
        dado["tarefa"] = tarefa
    gravar(f"pedido-{sessao}-{quadro}-{int(time.time() * 1000)}.json", dado)
