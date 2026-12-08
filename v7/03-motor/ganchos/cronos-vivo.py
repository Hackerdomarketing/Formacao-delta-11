#!/usr/bin/env python3
"""Gancho de início e fim do CRONOS e do ARQUITETO (no Claude Code, SubagentStart e SubagentStop): marca no registro quando o
CRONOS trabalha e soma a vez dele (com o Mac acordado) no trabalho do time do quadro; do ARQUITETO, só que ele trabalha (um por
vez). Lê o evento pelo tradutor (motor.py) do programa dito no comando."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import registro_de_cronos as reg  # noqa: E402
import motor  # noqa: E402


def main() -> None:
    pedido = motor.ler(aceita_vazio=True)
    agente, sessao = pedido["agente_id"], pedido["sessao"]
    inicio = pedido["evento"] == "inicio-de-agente"
    reg.anotar_sono()
    if pedido["papel"] == "arquiteto":
        reg.arquiteto(agente, sessao, inicio, pedido["conversa_do_agente"])
        return
    conhecido = (reg.registro_do_agente_codex(agente, sessao, pedido["conversa_do_agente"])
                 if pedido.get("motor") == "codex" else next((r for r in reg.registros() if r.get("agente") == agente), None))
    if conhecido is None and inicio:
        pendentes = sorted(reg.pedidos_recentes(sessao), key=lambda r: r["_arquivo"])  # pedido velho que não começou não conta
        if pendentes:
            conhecido = pendentes[0]
            os.remove(conhecido["_arquivo"])
            conhecido["_arquivo"] = ""
    if conhecido is None:
        return
    if inicio and pedido.get("motor") == "codex" and conhecido.get("agente") and not conhecido.get("trabalhando"):
        return  # nascimento repetido/tardio não desfaz Stop; só followup confirmado reabre a vez
    antigo = conhecido.get("_arquivo")
    conversa = pedido["conversa_do_agente"] or conhecido.get("conversa_do_agente", "")
    if not conversa and pedido.get("motor") == "codex":
        arquivo = motor.tradutor_de("codex").arquivo_da_conversa(agente)
        conversa = str(arquivo) if arquivo else ""
    agora = time.time()
    if not inicio and conhecido.get("trabalhando") and conhecido.get("inicio_da_vez"):
        reg.somar_trabalho(conhecido.get("quadro", ""), reg.acordado_desde(conhecido["inicio_da_vez"]))
    # O início pode repetir ou chegar depois do Post de spawn: nunca reinicia a contagem da mesma vez.
    comeco = conhecido.get("inicio_da_vez") if inicio and conhecido.get("trabalhando") else agora
    conhecido.update({"agente": agente, "trabalhando": inicio, "mudou": agora, "pid": reg.processo_da_conversa() or conhecido.get("pid", 0), "motor": reg.motor.programa(),
                      "conversa_do_agente": conversa, "inicio_da_vez": comeco if inicio else 0, "ultimo_sinal": agora})
    reg.gravar(reg.nome_do_registro(agente), conhecido)
    if antigo and Path(antigo).name != reg.nome_do_registro(agente):
        Path(antigo).unlink(missing_ok=True)


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception:
        pass
    try:  # o SubagentStop do Codex exige JSON na saída (texto simples é inválido): `{}`; o Claude Code não quer nada
        vazia = motor.resposta_vazia()
        if vazia:
            print(vazia)
    except Exception:
        pass
    sys.exit(0)
