#!/usr/bin/env python3
"""Relógio do motor (gancho depois de cada ferramenta): dá a hora a quem não tem terminal (ARQUITETO, PESQUISADOR, Documentador) e a quem conduz
(ATLAS, CRONOS, com o terminal vigiado só para olhar), para medir as esperas das regras e anotar o tempo no quadro. Ao ATLAS, diz também o que o motor sabe
de cada CRONOS desta conversa: com sinal (a conversa dele, ou a dos agentes que ele chamou, mudou há menos de
`silencio_max`) ou sem sinal, e travado (a linha de um agente dele parada há mais de `travado_max`); é por isso, e não
pelo quadro, que o vigia decide se um CRONOS caiu. Ao CRONOS e ao ATLAS, diz o trabalho do time em cada quadro aberto
(o tempo dos CRONOS trabalhando, sem a espera pelo dono e pelo tempo), para o freio do tempo; ao ARQUITETO, o de todos
os quadros, também os selados, para o limite que sobra a cada camada. Todo tempo é o do Mac acordado: depois de um sono, diz ao
ATLAS quanto o Mac dormiu, para ele conferir o vigia na hora; e diz a ele o quadro com linhas "trabalhando" sem CRONOS vivo
(o trabalho parado no meio). Ao CRONOS, avisa o brief gravado com seção ausente ou em branco e o `PARA CRONOS:` sem destino
(`conferencia.avisos_ao_cronos`). Ao Documentador, que não tem terminal, diz quantas palavras e tokens tem o arquivo que ele
acabou de escrever, para a referência `estado_max`."""
import json
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
    if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
        fluxo.reconfigure(encoding="utf-8")

try:
    import motor
    pedido = motor.ler(aceita_vazio=True)  # pelo tradutor do programa dito no comando; sem ele, o relógio cala
    agentes = json.loads((AQUI / "lugares.json").read_text(encoding="utf-8"))["agentes"]
    papel = pedido["papel"]
    import registro_de_cronos as reg
    reg.anotar_sono()
    try:
        reg.registrar_resultado_codex(pedido)
    except Exception:
        pass  # falha de conciliação não apaga o relógio nem confirma uma ação desconhecida
    try:
        import cua_repl
        cua_repl.registrar_resultado(pedido, (motor.raiz(obrigatoria=False) or Path(".")).resolve(), AQUI)
    except Exception:
        pass  # retorno desconhecido não confirma aliases e não impede os demais avisos
    digital = None
    notas_da_digital: list[str] = []
    avisos_da_digital: list[str] = []  # a impressão digital do produto (só com a porta do Codex): grava as escritas liberadas e compara com a foto
    try:
        import impressao_digital as digital  # noqa: F811
        raiz_do_produto = (motor.raiz(obrigatoria=False) or digital.raiz_pela_foto(pedido["pasta"]) or Path(".")).resolve()  # sem `.delta-11` (renomeada de fora), a foto acha a pasta
        if digital.ativa(raiz_do_produto):
            import trava
            avisos_da_digital = digital.registrar_escritas(raiz_do_produto, pedido, trava.conferir)
            notas_da_digital = digital.aprovar_pelo_time(raiz_do_produto)  # a nota de aprovação que esta ferramenta escreveu já vale aqui
            avisos_da_digital += digital.comparar(raiz_do_produto)
    except Exception as erro:
        avisos_da_digital = [f"não deu para conferir a impressão digital do produto ({type(erro).__name__}: {erro})"]
    if agentes.get(papel, {}).get("terminal") == "—" or papel in ("atlas", "cronos"):  # o ATLAS e o CRONOS têm o terminal vigiado (2026-11-21), mas o relógio é o que lhes diz o estado dos CRONOS e o aviso da impressão digital
        texto = "Hora agora (motor do Delta-11): " + time.strftime("%Y-%m-%d %H:%M %z")
        raiz = (motor.raiz(obrigatoria=False) or Path(".")).resolve()
        if papel == "documentador" and pedido["ferramenta"] in ("Write", "Edit"):
            for escrito in (Path(a) for a in pedido["arquivos"]):  # todo arquivo que ele escreveu (no Claude Code, um só)
                if escrito.is_file():
                    conteudo = escrito.read_text(encoding="utf-8", errors="replace")
                    texto += f". {escrito.name}: {len(conteudo.split())} palavras, cerca de {round(len(conteudo) / 4)} tokens (caracteres ÷ 4)"
                    # a lei Tamanhos no arquivo de estado: a medida já sai aqui; acima da referência, o Documentador ouve na hora
                    valores = raiz / ".delta-11" / "motor" / "valores.json"
                    if escrito.resolve().parent == raiz / ".delta-11" / "estado" and valores.is_file():
                        estado_max = json.loads(valores.read_text(encoding="utf-8")).get("valores", {}).get("estado_max", [0])[0]
                        if estado_max and round(len(conteudo) / 4) > estado_max:
                            texto += (f", acima da referência do arquivo de estado (`estado_max`: {estado_max} tokens): encurte, "
                                      "preservando o sentido das decisões e o critério literal")
        if papel == "cronos":
            import registro_de_cronos as reg
            meu = next((r for r in reg.registros() if r.get("agente") and r.get("agente") == pedido["agente_id"]), None)
            if meu and meu.get("quadro"):
                # o quadro que ele conduz e os que ele abriu depois (o CRONOS da camada conduz todas as equipes da Camada 5)
                conduzidos = list(dict.fromkeys([meu["quadro"], *reg.quadros_conduzidos(meu, raiz)]))
                texto += ". " + reg.frase_do_trabalho(conduzidos)
                import re
                for conduzido in conduzidos:
                    pasta = raiz / ".delta-11" / "quadro" / conduzido
                    quadro_md = (pasta / "quadro.md").read_text(encoding="utf-8", errors="replace") if (pasta / "quadro.md").is_file() else ""
                    situ = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", quadro_md, re.IGNORECASE)
                    rodando = [l.name for l in (pasta / "linhas").glob("*.md") if reg.papel_da_linha(l) != "cronos" and reg.trabalhando_na_linha(l)
                               and reg.acordado_desde(l.stat().st_mtime) < int(reg.mapa()["silencio_max_minutos"]) * 60]
                    if situ and situ.group(1).strip().strip("*_ ").lower().startswith("esperando o dono") and rodando:
                        texto += (f". O quadro {conduzido} diz esperando o dono com agentes trabalhando ({', '.join(rodando)}): esperando o dono "
                                  "só quando nenhum trabalha; até lá, a situação é aberto")
                try:  # os avisos automáticos (Tarefa 7): falham sozinhos, e os outros avisos do relógio continuam
                    import importlib.util
                    especificacao = importlib.util.spec_from_file_location("conferencia_do_relogio", AQUI / "conferencia.py")
                    conferencia = importlib.util.module_from_spec(especificacao)
                    especificacao.loader.exec_module(conferencia)
                    for aviso in conferencia.avisos_ao_cronos(raiz, conduzidos, pedido, reg.PASTA / "pedidos" / "avisados.json", time.time()):
                        texto += (" " if texto.endswith(".") else ". ") + aviso
                except Exception:
                    pass
        if papel == "arquiteto":
            import registro_de_cronos as reg
            todos = reg.quadros_com_trabalho()
            if todos:
                texto += ". " + reg.frase_do_trabalho(todos)
        if papel == "atlas":
            import registro_de_cronos as reg
            sessao = pedido["sessao"]

            caidos = {r.get("agente"): reg.como_parou(r) for r in reg.caidos_a_retomar(raiz, sessao)}

            def estado(r: dict) -> str:
                if r.get("agente") in caidos:
                    return f"{caidos[r.get('agente')]}: para seguir de onde parou, mande mensagem a ele, ou ligue outro no lugar"
                if not reg.ativo(r):
                    return "trabalhando, SEM SINAL há silencio_max: caiu"
                parados = reg.travados(r, raiz)
                if parados:
                    return f"trabalhando, com sinal. Linha antiga ({', '.join(parados)}): confira a atividade do agente antes de decidir se precisa de substituição"
                return "trabalhando, com sinal"
            estados = [f"{r.get('quadro')} (agentId {r.get('agente')}): " + estado(r)
                       for r in reg.registros() if r.get("sessao") == sessao and r.get("agente") and r.get("trabalhando") and reg.conversa_roda(r)
                       and (r.get("agente") in caidos or not reg.como_parou(r))]  # o caído que já tem substituto, ou de quadro fechado, sai da lista
            if estados:
                texto += ". CRONOS desta conversa, pelo motor: " + "; ".join(estados) + "."
            abertos = [q for q in reg.quadros_com_trabalho() if reg.quadro_aberto(raiz, q)]
            if abertos:
                texto += ". " + reg.frase_do_trabalho(abertos)
            no_meio = reg.parados_no_meio(raiz)
            if no_meio:
                texto += (". Trabalho parado no meio (ligue um CRONOS do quadro, que segue por ele, mesmo que o quadro diga que espera o dono): "
                          + "; ".join(no_meio) + ".")
            acordou, dormiu = reg.ultimo_sono()
            avisado = reg.SONO.parent / "avisado"
            ja = avisado.read_text(encoding="utf-8").strip() if avisado.is_file() else ""
            if dormiu >= 300 and time.time() - acordou < 3600 and ja != str(acordou):
                avisado.write_text(str(acordou), encoding="utf-8")
                texto += (f". O Mac dormiu {int(dormiu // 60)} min, até {time.strftime('%H:%M', time.localtime(acordou))}: o sono não conta como "
                          "silêncio, linha parada nem trabalho do time; confira agora o vigia (CronList) e, se ele não aparece, agende-o de novo.")
        if notas_da_digital:
            texto += ". Impressão digital: " + "; ".join(notas_da_digital)
        if avisos_da_digital:
            texto += ". " + (digital.frase_do_aviso(avisos_da_digital) if digital else "IMPRESSÃO DIGITAL DO PRODUTO MUDOU: " + "; ".join(avisos_da_digital) + ". Pare o trabalho nisso e avise o dono.")
        motor.avisar(texto)  # no Claude Code, o additionalContext do gancho depois da ferramenta
except Exception:
    pass
sys.exit(0)
