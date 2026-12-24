#!/usr/bin/env python3
"""Pulso do agente caído (ganchos/registro_de_cronos.py): o agente do Claude Code que caiu por erro da API, ou que o dono parou, deixa de
contar como vivo, mesmo com outros agentes escrevendo na mesma pasta de conversas.

O fim dele não passa pelo gancho: o registro continua "trabalhando". Antes, ele só deixava de contar quando NENHUMA conversa da pasta
mudava por `silencio_max`; com o substituto trabalhando, o caído aparecia "trabalhando, com sinal" no aviso, segurava a vaga de ARQUITETO
e o relógio somava o tempo dele junto do time, sem parar.

Roda: python3 -I testar-agente-caido.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import atexit
import contextlib
import importlib.util
import io
import json
import os
import runpy
import shutil
import sys
import tempfile
import time
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `�` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

MOTOR = Path(__file__).resolve().parent.parent
erros: list[str] = []


def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
    print(("  ok — " if certo else "  ERRADO — ") + nome + ("" if certo else f" ({detalhe})"))
    if not certo:
        erros.append(nome)


def carregar_o_registro(base: Path):
    """O registro como a instalação o deixa: ao lado dele, o tradutor, a gaveta do sistema e o mapa da trava."""
    ganchos = base / ".claude" / "hooks" / "delta-11"
    ganchos.mkdir(parents=True)
    shutil.copytree(MOTOR / "ganchos", ganchos, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
    shutil.copytree(MOTOR / "sistemas", ganchos / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(MOTOR / "agentes" / "lugares.json", ganchos / "lugares.json")
    sys.path.insert(0, str(ganchos))
    sys.dont_write_bytecode = True
    import registro_de_cronos
    return registro_de_cronos


def mensagem(tipo: str, texto: str, **mais) -> dict:
    return {"type": tipo, "message": {"role": tipo, "content": [{"type": "text", "text": texto}]}, **mais}


NORMAL = mensagem("assistant", "entregue pela esteira")
ERRO_DA_API = mensagem("assistant", 'API Error: 503 {"type":"rate_limit_error"}', isApiErrorMessage=True, apiErrorStatus=503)
PARADO_PELO_DONO = mensagem("user", "[Request interrupted by user]")


def main() -> int:
    base = Path(tempfile.mkdtemp(prefix="pulso-agente-caido-")).resolve()
    atexit.register(shutil.rmtree, base, True)  # a pasta do pulso sai no fim, passe ou falhe
    reg = carregar_o_registro(base)
    os.chdir(base)
    reg.conversa_roda = lambda registro: True  # a conversa principal está aberta nos casos todos
    conversas = base / "subagents"
    conversas.mkdir()
    agora = time.time()

    def conversa(agente: str, *mensagens: dict, mudou: float | None = None, depois: str = "") -> str:
        arquivo = conversas / f"agent-{agente}.jsonl"
        arquivo.write_text("".join(json.dumps(m) + "\n" for m in mensagens) + depois, encoding="utf-8")
        if mudou:
            os.utime(arquivo, (mudou, mudou))
        return str(arquivo)

    def cronos(agente: str, *mensagens: dict, **opcoes) -> dict:
        return {"agente": agente, "quadro": "camada-3", "sessao": "s", "motor": "claude-code", "pid": os.getpid(), "trabalhando": True,
                "conversa_do_agente": conversa(agente, *mensagens, **opcoes), "inicio_da_vez": agora - 100, "ultimo_sinal": agora - 100}

    vivo = cronos("vivo", NORMAL)  # o substituto, que escreve agora na mesma pasta
    caido = cronos("caido", NORMAL, ERRO_DA_API, mudou=agora - 70)
    conferir("o CRONOS vivo conta", reg.ativo(vivo))
    conferir("o CRONOS que caiu no erro da API não conta, mesmo com o substituto escrevendo na mesma pasta", not reg.ativo(caido))
    conferir("o que o dono parou não conta", not reg.ativo(cronos("parado", NORMAL, PARADO_PELO_DONO)))
    conferir("linhas que não são mensagem depois do erro não o ressuscitam", not reg.ativo(cronos("com-resto", ERRO_DA_API, {"type": "system"}, depois="{meia linha")))
    conferir("retomado depois do erro (mensagem nova), volta a contar", reg.ativo(cronos("retomado", ERRO_DA_API, mensagem("user", "siga"), NORMAL)))
    conferir("uma resposta que só cita o erro da API no texto continua viva", reg.ativo(cronos("cita", mensagem("assistant", "[Request interrupted by user] e API Error: 503"))))
    conferir("conversa longa: o erro no fim de um arquivo grande é achado", not reg.ativo(cronos("grande", *[mensagem("assistant", "x" * 5000)] * 200, ERRO_DA_API)))

    for registro in (vivo, caido):
        reg.gravar(reg.nome_do_registro(registro["agente"]), registro)
    nomes = sorted(r["agente"] for r in reg.trabalhando_em("camada-3"))
    conferir("no quadro, só o vivo está trabalhando (a vaga do caído fica livre)", nomes == ["vivo"], str(nomes))
    soma = reg.trabalho("camada-3")
    conferir("o relógio do time conta o caído só até a queda (30 s), mais o vivo (100 s)", 125 <= soma <= 145, f"{soma} s")

    reg.esteiras_rodando = lambda raiz=None: [(["back"], ["camada-3"])]
    conferir("uma esteira rodando no quadro não ressuscita o caído", not reg.ativo(caido))

    # A retomada, contada sem gastar modelo: quem caiu, como, e o agentId. Só o último de cada quadro que ficou sem ninguém.
    def ids() -> list[str]:
        return sorted(r["agente"] for r in reg.caidos_a_retomar(base, "s"))
    reg.esteiras_rodando = lambda raiz=None: []
    for numero in ("4", "5"):
        pasta = base / ".delta-11" / "quadro" / f"camada-{numero}"
        pasta.mkdir(parents=True)
        (pasta / "abertura.md").write_text("# Abertura\n", encoding="utf-8")
        (pasta / "quadro.md").write_text("Situação: aberto\n" if numero == "4" else "Situação: selada\n", encoding="utf-8")
    for agente, quadro, mensagens, comeco in (("primeiro", "camada-4", (ERRO_DA_API,), 90), ("segundo", "camada-4", (NORMAL, ERRO_DA_API), 60),
                                               ("de-selada", "camada-5", (ERRO_DA_API,), 60)):
        reg.gravar(reg.nome_do_registro(agente), {**cronos(agente, *mensagens), "quadro": quadro, "inicio_da_vez": agora - comeco})
    conferir("a retomar: o último caído de cada quadro aberto; o do quadro com vivo (camada-3) e o do selado não", ids() == ["segundo"], str(ids()))

    def gancho(nome: str, evento: dict) -> str:
        """Roda o gancho de verdade, no mesmo processo (para a conversa contar como aberta), e devolve o que ele disse."""
        saida = io.StringIO()
        antes = sys.argv, sys.stdin
        sys.argv, sys.stdin = [nome, "claude-code"], io.TextIOWrapper(io.BytesIO(json.dumps(evento).encode("utf-8")), encoding="utf-8")
        try:
            with contextlib.redirect_stdout(saida), contextlib.suppress(SystemExit):
                runpy.run_path(str(base / ".claude" / "hooks" / "delta-11" / nome), run_name="__main__")
        finally:
            sys.argv, sys.stdin = antes
        texto = saida.getvalue()
        with contextlib.suppress(ValueError, KeyError):
            texto = json.loads(texto)["hookSpecificOutput"]["additionalContext"]
        return texto

    os.environ["CLAUDE_PROJECT_DIR"] = str(base)
    evento = {"session_id": "s", "cwd": str(base), "hook_event_name": "PostToolUse", "tool_name": "Read", "tool_input": {}}
    dito = gancho("relogio.py", {**evento, "agent_type": "atlas"})
    conferir("o aviso ao ATLAS diz quem caiu no erro da API, com o agentId, e como seguir",
             "camada-4 (agentId segundo): caiu no erro da API: para seguir de onde parou, mande mensagem a ele" in dito, dito[-600:])
    conferir("o caído que já tem quem siga no lugar sai da lista; o vivo fica", "(agentId primeiro)" not in dito and "(agentId caido)" not in dito
             and "(agentId vivo): trabalhando, com sinal" in dito, dito[-600:])
    dito = gancho("situacao.py", {**evento, "hook_event_name": "SessionStart", "source": "compact"})
    conferir("depois de a conversa ser resumida, o aviso de abertura traz o agentId do caído para retomar",
             "O CRONOS de camada-4 caiu no erro da API nesta conversa: agentId segundo" in dito, dito[:900])

    vigia = importlib.util.spec_from_file_location("vigia_do_pulso", base / ".claude" / "hooks" / "delta-11" / "vigia-de-fora.py")
    modulo = importlib.util.module_from_spec(vigia)
    vigia.loader.exec_module(modulo)
    frases = list(modulo.quedas(reg, base).values())
    conferir("o vigia de fora (sem modelo) avisa a pessoa do erro da API e manda retomar quando voltar",
             any(f.startswith("O CRONOS de camada-4 caiu no erro da API e ninguém seguiu no lugar.") for f in frases)
             and not any("camada-3" in f and "CRONOS de" in f for f in frases), str(frases))

    for agente, mensagens in (("arq-vivo", (NORMAL,)), ("arq-caido", (NORMAL, ERRO_DA_API)), ("arq-parado", (NORMAL, PARADO_PELO_DONO))):
        reg.ARQUITETOS.mkdir(parents=True, exist_ok=True)
        (reg.ARQUITETOS / f"{agente}.json").write_text(json.dumps({"agente": agente, "sessao": "s", "pid": os.getpid(), "motor": "claude-code",
                                                             "inicio": agora - 100, "conversa": conversa(agente, *mensagens)}), encoding="utf-8")
    nomes = sorted(Path(a["conversa"]).stem for a in reg.arquitetos_trabalhando())
    conferir("o ARQUITETO caído ou parado não segura a vaga; o vivo segura", nomes == ["agent-arq-vivo"], str(nomes))

    if erros:
        print(f"PULSO DO AGENTE CAÍDO FALHOU — {len(erros)}: " + "; ".join(erros))
        return 1
    print("PULSO DO AGENTE CAÍDO OK — quem caiu no erro da API ou foi parado não conta como vivo, não segura vaga e não soma no relógio.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
