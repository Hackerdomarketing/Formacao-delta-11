#!/usr/bin/env python3
"""Pulso do vigia de fora da conversa (ganchos/vigia-de-fora.py), das medidas (ganchos/medidas.py) e do lançador que o sistema roda.

Com uma cópia dos ganchos numa pasta temporária, um produto de mentira e um aviso de mentira no lugar da notificação, prova que:
a queda com a conversa fechada avisa uma vez e só uma; o time esperando o dono avisa; um time em ordem não avisa; o painel
recebe o gasto, a carga ao nascer e o peso, pela mesma conta das medidas; o nome no topo do painel vem do nome curto, da Luz
cortada ou da pasta; o sinal de vida é gravado e o aviso de abertura diz quando ele para; o lançador, com a pasta do produto apagada, apaga a própria ficha e o registro; as medidas contam cada resposta uma vez,
a carga ao nascer e o gasto pelo preço de tabela; o painel do dono sai do quadro nos arquivos que ele lê (a camada aberta, a
transmissão, cada estado de tarefa, a espera do dono, as medidas, a gravação atômica) e abre no fato novo e ao começar a conversa, uma vez a
cada 8 horas por produto, venha de quem vier; o trabalho parado no meio avisa uma vez, mesmo com outra linha do quadro andando. Não usa a notificação de verdade nem o LaunchAgent do Mac.

Uso: python3 -I -B 03-motor/ferramentas/testar-vigia-de-fora.py
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MOTOR = Path(__file__).resolve().parent.parent
FALHAS: list[str] = []


def caso(nome: str, condicao: bool, detalhe: str = "") -> None:
    if not condicao:
        FALHAS.append(f"{nome}: {detalhe[:600]}")


def escrever(arquivo: Path, texto: str) -> None:
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(texto, encoding="utf-8")


def carregar(ganchos: Path, nome: str, arquivo: str):
    sys.path.insert(0, str(ganchos))
    especificacao = importlib.util.spec_from_file_location(nome, ganchos / arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


class AvisoFalso:
    def __init__(self, real):
        self.real, self.avisos, self.abertas = real, [], []

    def __getattr__(self, nome):
        return getattr(self.real, nome)

    def avisar_o_dono(self, titulo, texto):
        self.avisos.append(texto)
        return True

    def abrir_a_pagina(self, pagina):
        self.abertas.append(str(pagina))
        return True


def pid_morto() -> int:
    feito = subprocess.Popen([sys.executable, "-c", "pass"])
    feito.wait()
    return feito.pid


def main() -> int:
    with tempfile.TemporaryDirectory() as temporaria:
        base = Path(temporaria)
        ganchos = base / "produto" / ".claude" / "hooks" / "delta-11"
        shutil.copytree(MOTOR / "ganchos", ganchos, ignore=shutil.ignore_patterns("__pycache__", "vivos"))
        shutil.copytree(MOTOR / "sistemas", ganchos / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(MOTOR / "agentes" / "lugares.json", ganchos / "lugares.json")
        raiz = base / "produto"
        escrever(raiz / ".delta-11" / "motor" / "VERSAO", json.dumps({"delta11": "v7", "motor": "claude-code"}))
        subprocess.run(["git", "init", "-q", str(raiz)], check=True)
        escrever(raiz / "app" / "lista.py", "def anotar(item):\n    return item\n")
        subprocess.run(["git", "-C", str(raiz), "add", "app/lista.py"], check=True)
        quadro = raiz / ".delta-11" / "quadro"
        escrever(quadro / "camada-1" / "abertura.md", "# Abertura\n")
        escrever(quadro / "camada-1" / "quadro.md", "# Quadro\n\nSituação: selada\n")
        escrever(quadro / "camada-1" / "selo.md", "Decisão: SELADO\n")
        escrever(quadro / "camada-2" / "abertura.md", "# Abertura da camada 2 com as regras do produto\n")
        escrever(quadro / "camada-2" / "quadro.md", "# Quadro\n\nSituação: trabalhando\n")
        escrever(quadro / "camada-2" / "linhas" / "back-1.md", "# back-1\nSituação: trabalhando\n")

        os.environ["HOME"] = str(base / "casa")  # as medidas procuram as conversas na casa do dono: aqui, uma de mentira
        os.environ["USERPROFILE"] = str(base / "casa")  # no Windows, a casa vem desta variável, não do HOME
        vigia = carregar(ganchos, "vigia_de_fora", "vigia-de-fora.py")
        import motor
        falso = AvisoFalso(motor.gaveta_do_sistema())
        motor.gaveta_do_sistema = lambda: falso
        reg = carregar(ganchos, "registro_de_cronos", "registro_de_cronos.py")

        def rodar(*extra: str) -> tuple[int, str]:
            saida = io.StringIO()
            with contextlib.redirect_stdout(saida):
                codigo = vigia.main(["claude-code", str(raiz), *extra])
            return codigo, saida.getvalue()

        codigo, saida = rodar()
        caso("time em ordem: nada a avisar", codigo == 0 and falso.avisos == [], saida + repr(falso.avisos))
        # O painel do dono (o "Centro de comando" do v6): o vigia traduz o quadro e as medidas para os arquivos que ele lê.
        caso("produto sem o painel instalado: o vigia não cria a pasta do painel nem a página de estado antiga",
             not (raiz / ".delta-11" / "painel").exists() and not (raiz / ".delta-11" / "estado.html").exists())
        pasta_do_painel = raiz / ".delta-11" / "painel"
        pasta_do_painel.mkdir(parents=True)
        shutil.copy2(MOTOR / "painel" / "painel.html", pasta_do_painel / "painel.html")
        pagina = pasta_do_painel / "painel.html"

        def ler_js(nome: str, variavel: str):
            texto = (pasta_do_painel / nome).read_text(encoding="utf-8")
            corpo = texto.split(f"window.{variavel} = ", 1)[1].rsplit(";", 1)[0]
            return json.loads(corpo)

        rodar()
        caso("a página de estado não é mais gravada", not (raiz / ".delta-11" / "estado.html").exists())
        medidas_do_painel = ler_js("medidas-data.js", "D11_MEDIDAS")
        caso("o painel recebe o peso do processo e do produto", medidas_do_painel.get("peso", {}).get("produto") == 4, repr(medidas_do_painel))
        caso("sem conversa nenhuma, o painel diz que o gasto não foi informado, e por quê", medidas_do_painel.get("gasto", {}).get("informado") is False
             and medidas_do_painel["gasto"].get("motivo"), repr(medidas_do_painel))
        sinal = ganchos / "vivos" / "vigia" / "sinal.json"
        caso("o sinal de vida é gravado", sinal.is_file() and json.loads(sinal.read_text(encoding="utf-8")).get("quando", 0) > 0)

        reg.gravar("cronos-caido.json", {"agente": "cronos-caido", "quadro": "camada-2", "trabalhando": True, "pid": pid_morto(),
                                         "motor": "claude-code", "sessao": "s1", "mudou": time.time(), "inicio_da_vez": time.time()})
        codigo, saida = rodar()
        caso("a conversa fechou com o CRONOS trabalhando: avisa o dono", len(falso.avisos) == 1 and "fechou com o CRONOS de camada-2" in falso.avisos[0], repr(falso.avisos))
        caso("e abre o painel", falso.abertas == [str(pagina)], repr(falso.abertas))
        caso("o painel mostra a queda nos alertas", "fechou com o CRONOS de camada-2" in (pasta_do_painel / "monitor-data.js").read_text(encoding="utf-8"))
        codigo, saida = rodar()
        caso("o mesmo fato não avisa de novo", len(falso.avisos) == 1 and len(falso.abertas) == 1, repr(falso.avisos))
        reg.gravar("cronos-cedo.json", {"agente": "cronos-cedo", "quadro": "camada-5", "trabalhando": True, "pid": pid_morto(),
                                        "motor": "claude-code", "sessao": "s5", "mudou": time.time(), "inicio_da_vez": time.time()})
        rodar()
        caso("o CRONOS que cai antes de escrever o quadro também é queda", len(falso.avisos) == 2 and "CRONOS de camada-5" in falso.avisos[-1], repr(falso.avisos))
        (ganchos / "vivos" / "cronos-cedo.json").unlink()
        falso.avisos.pop()
        caso("o sinal de vida não vira registro de CRONOS", all("avisados" not in r for r in reg.registros()), repr(reg.registros()))
        original = vigia.quedas
        vigia.quedas = lambda *a: (_ for _ in ()).throw(RuntimeError("detector quebrado"))
        codigo, saida = rodar()
        vigia.quedas = original
        caso("um detector que quebra não cala a rodada: a página e o sinal saem, e a falha fica anotada", codigo == 0
             and "detector quebrado" in " ".join(json.loads(sinal.read_text(encoding="utf-8")).get("falhas", [])), sinal.read_text(encoding="utf-8")[:300])
        registro_caido = json.loads((ganchos / "vivos" / "cronos-caido.json").read_text(encoding="utf-8"))
        real_roda, real_ativo = reg.roda, reg.ativo
        reg.roda, reg.ativo = (lambda *a: True), (lambda r: False)
        rodar()
        reg.roda, reg.ativo = real_roda, real_ativo
        caso("o mesmo CRONOS sem sinal e depois com a conversa fechada: um aviso só", len(falso.avisos) == 1, repr(falso.avisos))
        falso_falha = {"ok": False}
        avisar_real = AvisoFalso.avisar_o_dono
        AvisoFalso.avisar_o_dono = lambda self, t, x: falso_falha["ok"]
        AvisoFalso.abrir_a_pagina = lambda self, p: (self.abertas.append(str(p)), False)[1]
        reg.gravar("cronos-mudo.json", {"agente": "cronos-mudo", "quadro": "camada-2", "trabalhando": True, "pid": pid_morto(),
                                        "motor": "claude-code", "sessao": "s9", "mudou": time.time(), "inicio_da_vez": time.time() + 1})
        abertas = len(falso.abertas)
        vigia.painel.MARCA_DE_ABERTURA.unlink(missing_ok=True)  # a aba aberta há menos de 8 horas: o vigia nem tentaria abrir
        rodar()
        rodar()
        caso("sem notificação nem página: o fato não conta como dado e tenta de novo", len(falso.abertas) == abertas + 2
             and not any(k.startswith("queda:cronos-mudo") for k in json.loads(sinal.read_text(encoding="utf-8"))["avisados"]), repr(falso.abertas[abertas:]))
        AvisoFalso.avisar_o_dono = avisar_real
        AvisoFalso.abrir_a_pagina = lambda self, p: (self.abertas.append(str(p)), True)[1]
        rodar()
        (ganchos / "vivos" / "cronos-mudo.json").unlink()

        # 24/12: a queda que outro CRONOS já assumiu. O registro de quem caiu fica "trabalhando" para sempre; quando o substituto terminava e o
        # quadro ficava aberto (à espera do dono ou de uma reabertura), as quedas antigas voltavam e o painel dizia PARADO com o time trabalhando.
        base_da_hora = time.time() - 9000
        def cronos_de(agente: str, quadro_dele: str, comecou: float, terminou: float = 0, **mais) -> None:
            reg.gravar(f"{agente}.json", {"agente": agente, "quadro": quadro_dele, "sessao": "s1", "motor": "claude-code", "pid": pid_morto(), "quando": base_da_hora + comecou,
                                          "trabalhando": not terminou, "inicio_da_vez": 0 if terminou else base_da_hora + comecou, "mudou": base_da_hora + (terminou or comecou), **mais})
        def quedas_de(quadro_dele: str) -> list[str]:
            return sorted(chave.split(":")[1] for chave, frase in vigia.quedas(reg, raiz).items() if chave.startswith("queda:") and f"CRONOS de {quadro_dele} " in frase)
        cronos_de("a-caiu-1", "camada-6", 0)
        cronos_de("a-caiu-2", "camada-6", 1000)
        caso("dois CRONOS caídos no mesmo quadro, sem ninguém depois: a queda aparece, uma vez, a do último", quedas_de("camada-6") == ["a-caiu-2"], repr(quedas_de("camada-6")))
        cronos_de("a-terminou", "camada-6", 2000, terminou=3000)
        caso("outro CRONOS assumiu o quadro depois da queda e já terminou: as quedas antigas não voltam", quedas_de("camada-6") == [], repr(quedas_de("camada-6")))
        cronos_de("a-caiu-3", "camada-6", 4000)
        caso("o CRONOS que cai depois do que terminou, sem substituto, é queda", quedas_de("camada-6") == ["a-caiu-3"], repr(quedas_de("camada-6")))
        cronos_de("a-pelo-outro", "pedido-90", 5000, terminou=6000, quadros=["camada-6"])
        caso("quem conduziu o quadro junto de outro (`quadros`) também assumiu", quedas_de("camada-6") == [], repr(quedas_de("camada-6")))
        cronos_de("a-caiu-1", "camada-6", 0, inicio_da_vez=base_da_hora + 7000)
        caso("o CRONOS antigo retomado depois do substituto, e que caiu de novo, é queda", quedas_de("camada-6") == ["a-caiu-1"], repr(quedas_de("camada-6")))
        cronos_de("b-de-outro-quadro", "camada-7", 8000, terminou=8500)
        reg.gravar("sem-agente.json", {"agente": "", "quadro": "camada-6", "sessao": "s1", "motor": "claude-code", "trabalhando": False, "quando": base_da_hora + 8600})
        caso("um CRONOS de outro quadro, ou um pedido que não chegou a nascer, não trata a queda", quedas_de("camada-6") == ["a-caiu-1"], repr(quedas_de("camada-6")))
        # A queda sem substituto, com outro CRONOS trabalhando noutro quadro: o fato segue no painel, sem dizer que o time inteiro parou.
        monitor_de = lambda: [a for a in vigia.painel.alertas(vigia.quedas(reg, raiz), time.time(), reg) if a["tipo"] == "morte" and "camada-6" in a["mensagem"]]
        so_a_queda = monitor_de()
        real_roda, real_ativo = reg.conversa_roda, reg.ativo
        reg.conversa_roda = reg.ativo = lambda r: r.get("agente") == "c-vivo"
        cronos_de("c-vivo", "pedido-91", 8800)
        com_outro_vivo = monitor_de()
        reg.conversa_roda, reg.ativo = real_roda, real_ativo
        caso("a queda diz ao painel se outro CRONOS trabalha agora", [a.get("outro_trabalha") for a in so_a_queda + com_outro_vivo] == [False, True], repr((so_a_queda, com_outro_vivo)))
        for agente in ("a-caiu-1", "a-caiu-2", "a-caiu-3", "a-terminou", "a-pelo-outro", "b-de-outro-quadro", "sem-agente", "c-vivo"):
            (ganchos / "vivos" / f"{agente}.json").unlink()

        escrever(quadro / "camada-2" / "quadro.md", "# Quadro\n\nSituação: esperando o dono (momento 1)\n")
        medidas_mod = carregar(ganchos, "medidas", "medidas.py")
        conversa_atlas = base / "casa" / ".claude" / "projects" / medidas_mod.re.sub(r"[^A-Za-z0-9]", "-", str(raiz)) / "s1.jsonl"
        escrever(conversa_atlas, "")
        antes = len(falso.avisos)
        rodar()
        caso("o time espera o dono com a conversa do ATLAS aberta: o vigia não atropela", len(falso.avisos) == antes, repr(falso.avisos[antes:]))
        velho = time.time() - 3 * 3600
        os.utime(conversa_atlas, (velho, velho))
        codigo, saida = rodar()
        caso("o time esperando o dono, com a conversa parada, avisa", len(falso.avisos) == antes + 1 and "espera você em camada-2" in falso.avisos[-1], repr(falso.avisos))
        escrever(quadro / "camada-2" / "quadro.md", "# Quadro\n\nSituação: esperando o dono (momento 1)\n\nmais uma nota\n")
        rodar()
        caso("mexer no quadro sem mudar a espera não avisa de novo", len(falso.avisos) == antes + 1, repr(falso.avisos[antes:]))

        escrever(quadro / "camada-2" / "quadro.md", "# Quadro\n\nSituação: selada\n")
        antes = len(falso.avisos)
        rodar()
        caso("quadro selado: o CRONOS que ficou no registro não é queda", len(falso.avisos) == antes, repr(falso.avisos[antes:]))

        situacao = carregar(ganchos, "situacao", "situacao.py")
        mapa = json.loads((ganchos / "lugares.json").read_text(encoding="utf-8"))
        caso("sem a ficha do instalador, o aviso de abertura não fala do vigia", situacao.vigia_de_fora(raiz, mapa) == [])
        escrever(ganchos / "vivos" / "vigia" / "ficha.json", json.dumps({"nome": "x", "ficha": str(base / "ficha-que-existe.plist"), "intervalo_minutos": 2, "registro": "r"}))
        escrever(base / "ficha-que-existe.plist", "x")
        frases = situacao.vigia_de_fora(raiz, mapa)
        caso("o aviso de abertura aponta o painel e não fala mais da página de estado", any("painel/painel.html" in f for f in frases)
             and not any("estado.html" in f for f in frases), repr(frases))
        dado = json.loads(sinal.read_text(encoding="utf-8"))
        dado["quando"] = time.time() - 3600
        sinal.write_text(json.dumps(dado), encoding="utf-8")
        historico = ganchos / "vivos" / "sono" / "historico.json"
        historico.unlink(missing_ok=True)
        frases = situacao.vigia_de_fora(raiz, mapa)
        caso("o vigia que parou de dar sinal é dito ao ATLAS (Sinal de vida)", any("parou de dar sinal" in f for f in frases), repr(frases))

        c3 = quadro / "camada-3"
        escrever(c3 / "abertura.md", "# Abertura da camada 3\n")
        tabela = ("| Brief | Território | Quem faz (linha) | Depende de | Começou | Acabou | Situação |\n|---|---|---|---|---|---|---|\n"
                  "| briefs/back-1.md (a base) | Leis do produto | linhas/back-1.md | — | 2026-11-29 10:00 | | trabalhando |\n"
                  "| briefs/vault-1.md (o Documento) | Dados | linhas/vault-1.md | — | 2026-11-29 10:00 | 10:20 | encerrado |\n"
                  "| briefs/engine-1.md (o Serviço) | Servidor | | vault-1 | | | esperando |\n"
                  "| shield (as provas do Documento) | Contratos, pulsos e provas | linhas/shield-1.md | — | 10:05 | | trabalhando |\n"
                  "| revisão do lote | Inspetor | linhas/inspetor-1.md | — | 10:21 | | pausado no meio |\n"
                  "| algo sem dono dito | ? | | | | | esperando |\n")
        def quadro_3(situacao_do_quadro: str) -> None:
            escrever(c3 / "quadro.md", f"# Quadro de camada-3 (do CRONOS)\n\nSituação: {situacao_do_quadro}\n\n## Briefs\n{tabela}\n## Descobertas\n")
        quadro_3("trabalhando (pelo cronos-1)")
        escrever(c3 / "briefs" / "back-1.md", "# Brief back-1 — camada-3 (a base do produto no ar)\n\n## Por que fazer\nx\n")
        escrever(c3 / "briefs" / "vault-1.md", "# Brief vault-1 — camada-3 (o Documento)\n")
        escrever(c3 / "briefs" / "engine-1.md", "# Brief engine-1 — camada-3 (o Serviço)\n")
        escrever(c3 / "briefs" / "front-1.md", "# Brief front-1 — camada-3 (a tela do editor)\n")
        escrever(c3 / "linhas" / "back-1.md", "# Linha de back-1 — camada-3\n\nSituação: trabalhando\n")
        escrever(c3 / "linhas" / "vault-1.md", "# Linha de vault-1 — camada-3\n\nSituação: encerrado (a esteira respondeu ENTROU)\n")
        escrever(c3 / "linhas" / "shield-1.md", "# Linha de shield-1 — camada-3\n\nSituação: bloqueado: falta a chave de teste do dono\n")
        escrever(c3 / "linhas" / "cronos-1.md", "# Linha de cronos-1 — camada-3\n\nSituação: trabalhando (abrindo a camada)\n")
        git = ["git", "-C", str(raiz), "-c", "user.name=pulso", "-c", "user.email=pulso@exemplo.invalid"]
        subprocess.run([*git, "commit", "-q", "-m", "base"], check=True)
        cabeca = subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        for arvore, quem in (("a" * 40, "engine"), ("b" * 40, "vault")):
            escrever(raiz / ".delta-11" / "esteira" / "revisao" / f"{cabeca[:12]}-{arvore[:12]}.md",
                     f"# Pedido de revisão do código\n\nVersão: {cabeca}/{arvore}\nAutor: {quem}\nCamada: camada-3\nArquivos:\n- servidor/a.ts\n- servidor/b.ts\n")
        escrever(c3 / "linhas" / "inspetor-2.md", f"# Linha de inspetor-2\n\nSituação: encerrado\n\nVersão aprovada: {cabeca}/{'b' * 40}\n")

        rodar()
        try:
            kanban, pulsos, monitor = ler_js("kanban-data.js", "KANBAN_DATA"), ler_js("pulsos-data.js", "D11_PULSOS"), ler_js("monitor-data.js", "D11_MONITOR")
        except (OSError, IndexError, ValueError) as falha:
            kanban, pulsos, monitor = {}, {}, {}
            caso("os arquivos do painel saem no formato que o painel lê (window.X = {...};)", False, repr(falha))
        caso("o painel mostra a camada aberta pelo nome", kanban.get("fase_atual") == "Camada 3 · Coração", repr(kanban.get("fase_atual")))
        caso("a transmissão do gerente é a situação do quadro", (kanban.get("mensagem_cronos") or {}).get("texto") == "Situação: trabalhando (pelo cronos-1)"
             and (kanban.get("mensagem_cronos") or {}).get("precisa_comandante") is None, repr(kanban.get("mensagem_cronos")))
        caso("a hora vem em ISO com fuso", bool(re.search(r"T\d\d:\d\d:\d\d[+-]\d\d:\d\d$", kanban.get("ultima_atualizacao") or "")), repr(kanban.get("ultima_atualizacao")))
        fazendo = {t["agente"]: t for t in kanban.get("fazendo", [])}
        caso("brief com linha viva = fazendo, e o CRONOS que conduz também", set(fazendo) == {"BACK", "CRONOS"}, repr(kanban.get("fazendo")))
        caso("o resumo é a primeira frase do brief", fazendo.get("BACK", {}).get("resumo_humano") == "a base do produto no ar", repr(fazendo.get("BACK")))
        caso("entrega que ENTROU e linha com relato final = concluído", [t["por"] for t in kanban.get("concluido", [])] == ["VAULT", "INSPETOR"], repr(kanban.get("concluido")))
        caso("brief sem agente = a fazer do papel (o da tabela e o que a tabela não cita)", [t["id"] for t in kanban.get("a_fazer", {}).get("ENGINE", [])] == ["engine-1"]
             and [t["id"] for t in kanban.get("a_fazer", {}).get("FRONT", [])] == ["front-1"], repr(kanban.get("a_fazer")))
        caso("bloqueio escrito na linha = bloqueado, com o motivo", [(t["agente"], "chave" in t["motivo"]) for t in kanban.get("bloqueado", [])] == [("SHIELD", True)],
             repr(kanban.get("bloqueado")))
        caso("pedido de revisão sem resposta do Inspetor = em revisão; o já aprovado, não", [t["por"] for t in kanban.get("revisao", [])] == ["ENGINE"], repr(kanban.get("revisao")))
        todas = json.dumps(kanban, ensure_ascii=False)
        caso("o que não dá para saber (pausado, sem dono) fica de fora", "algo sem dono" not in todas and "revisão do lote" not in todas, todas[:800])
        caso("os papéis do v7 têm coluna no a fazer", set(kanban.get("a_fazer", {})) >= {"ARQUITETO", "INSPETOR", "SELADOR", "PESQUISADOR", "SCOUT"}, repr(list(kanban.get("a_fazer", {}))))
        caso("o sinal de vida de quem trabalha sai em pulsos-data.js", "BACK" in pulsos.get("agentes", {}) and pulsos["agentes"]["BACK"].get("ultimo_sinal"), repr(pulsos))
        caso("sem fato do vigia, o monitor sai sem alerta", monitor.get("alertas") == [] and monitor.get("verificado_em"), repr(monitor))
        caso("a camada aberta leva o nome oficial da camada, o mesmo do núcleo comum", vigia.painel.NOMES_DAS_CAMADAS == {
            1: "Luz", 2: "Regras", 3: "Coração", 4: "Ritmo", 5: "Expansão", 6: "Consciência", 7: "Centro"}, repr(vigia.painel.NOMES_DAS_CAMADAS))
        caso("o painel não leva mais os campos da versão 6 que ninguém preenche", not ({"heartbeats", "total_ondas", "complexidade"} & set(kanban))
             and all("aprovado" not in t for t in kanban.get("concluido", [])) and all("worktree" not in a for a in pulsos.get("agentes", {}).values()), repr(list(kanban)))
        caso("o painel lê os mesmos nomes de papel que o motor grava", all(f"'{p}'" in (pasta_do_painel / "painel.html").read_text(encoding="utf-8")
                                                                            for p in vigia.painel.PAPEIS))
        caso("o painel recebe as camadas seladas (seladas-data.js) e a página as lê", isinstance(ler_js("seladas-data.js", "D11_SELADAS"), list)
             and 'data-arquivo="seladas-data.js"' in (pasta_do_painel / "painel.html").read_text(encoding="utf-8"), repr(ler_js("seladas-data.js", "D11_SELADAS")))
        selado = base / "produto-selado"
        for pasta_do_quadro, selo in (("camada-1", "Decisão: SELADO\n"), ("camada-2", "Decisão: SELADO\n"), ("camada-3", "Decisão: SELADO\n"), ("camada-3-r1", ""),
                                      ("camada-4", "Decisão: SELADO\n"), ("camadas-5-6", "Decisão: devolvido\n")):
            escrever(selado / ".delta-11" / "quadro" / pasta_do_quadro / "selo.md", selo)
        caso("as seladas: vale a reabertura mais nova de cada camada; uma reabertura aberta (a 3) tira o selo das de cima; devolvido não é selado",
             vigia.painel.camadas_seladas(selado) == [1, 2], repr(vigia.painel.camadas_seladas(selado)))
        caso("a reabertura aberta: a camada de cima que já estava selada (a 4) é a que será conferida de novo, não a que falta fazer",
             vigia.painel.camadas_a_reconferir(selado) == [4], repr(vigia.painel.camadas_a_reconferir(selado)))
        # O nome no topo: o nome curto escrito, senão o título da Luz cortado, senão a pasta.
        outro = base / "outro-produto"
        nome_de = lambda: vigia.painel.projeto(outro)
        caso("sem Luz nem nome curto, o topo mostra o nome da pasta", nome_de() == "outro-produto", nome_de())
        escrever(outro / ".delta-11" / "luz.md", "# Luz do produto: Caderno de Receitas — para quem cozinha em casa\n\ncorpo\n")
        caso("sem nome curto, o título da Luz é cortado no primeiro \" — \" ou \":\"", nome_de() == "Caderno de Receitas", nome_de())
        escrever(outro / ".delta-11" / "luz.md", "# Luz — Cantinho do Estudo (a versão para quem começa)\n")
        caso("e antes de um parêntese", nome_de() == "Cantinho do Estudo", nome_de())
        escrever(outro / ".delta-11" / "luz.md", "# Luz do produto: " + "Aplicativo para organizar a agenda de todos os professores da escola " * 2 + "\n")
        caso("título sem corte e comprido: no máximo 48 letras, sem partir palavra", 0 < len(nome_de()) <= 49 and nome_de().endswith("…")
             and nome_de()[:-1] in "Aplicativo para organizar a agenda de todos os professores da escola", nome_de())
        escrever(outro / ".delta-11" / "nome-do-produto.txt", "\nCaderno Vivo\nsegunda linha que não conta\n")
        caso("com o nome curto escrito, vale a primeira linha dele, sem olhar a Luz", nome_de() == "Caderno Vivo", nome_de())

        # 08/12, os defeitos do painel achados num produto de verdade.
        estado = vigia.painel.estado_da_tarefa
        caso("\"pronto para entregar\" não é concluído; \"pronto às 20:29\" é", estado("pronto para entregar", "", "", False, False) == "fazendo"
             and estado("pronto às 20:29", "", "", False, False) == "concluido")
        caso("as palavras livres do CRONOS contam: construindo = fazendo, espera = a fazer, parado = bloqueado",
             estado("construindo a tela", "", "", False, False) == "fazendo" and estado("espera o vault-1", "", "", False, False) == "a_fazer"
             and estado("parado às 11:00", "", "", False, False) == "bloqueado")
        caso("brief esperando com a linha que existe e também espera = a fazer", estado("esperando", "esperando o brief", "", False, True) == "a_fazer")
        velha = c3 / "linhas" / "front-9.md"
        escrever(velha, "# Linha de front-9\n\nSituação: trabalhando\n")
        os.utime(velha, (time.time() - 3 * 3600, time.time() - 3 * 3600))
        caso("linha trabalhando sem mudar há mais de travado_max = sem sinal (bloqueado), não fazendo para sempre",
             vigia.painel.sem_sinal(velha, True) and not vigia.painel.sem_sinal(c3 / "linhas" / "back-1.md", True)
             and estado("", "trabalhando", "", True, True, True) == "bloqueado")
        velha.unlink()
        real_registros, real_roda, real_ativo = reg.registros, reg.roda, reg.ativo
        reg.registros = lambda: [{"agente": "cronos-velho", "quadro": "camada-3", "trabalhando": True, "pid": 1, "mudou": time.time(), "inicio_da_vez": 1},
                                 {"agente": "cronos-novo", "quadro": "camada-3", "trabalhando": True, "pid": 2, "mudou": time.time(), "inicio_da_vez": 2}]
        reg.roda, reg.ativo = (lambda pid, *a: pid == 2), (lambda r: r.get("pid") == 2)
        try:
            sem_queda = not any(k.startswith("queda:cronos-velho") for k in vigia.quedas(reg, raiz))
        finally:
            reg.registros, reg.roda, reg.ativo = real_registros, real_roda, real_ativo
        caso("com um CRONOS novo vivo no mesmo quadro, a queda do anterior sai dos alertas", sem_queda)

        antes = len(falso.abertas)
        vigia.painel.MARCA_DE_ABERTURA.unlink(missing_ok=True)
        quadro_3("esperando o dono: escolher a candidata do editor")
        rodar()
        kanban, monitor = ler_js("kanban-data.js", "KANBAN_DATA"), ler_js("monitor-data.js", "D11_MONITOR")
        caso("esperando o dono vira precisa_comandante", (kanban.get("mensagem_cronos") or {}).get("precisa_comandante") == "esperando o dono: escolher a candidata do editor",
             repr(kanban.get("mensagem_cronos")))
        caso("no fato novo, o vigia abre o painel", falso.abertas[antes:] == [str(pasta_do_painel / "painel.html")], repr(falso.abertas[antes:]))
        caso("a espera do dono também vai aos alertas do painel", any(a.get("tipo") == "dono" and "camada-3" in a.get("mensagem", "") for a in monitor.get("alertas", [])), repr(monitor))
        caso("os fatos do vigia viram alertas que o painel entende", [a["tipo"] for a in vigia.painel.alertas(
            {"queda:c1:1": "A conversa do time fechou com o CRONOS de camada-3 trabalhando.", "travado:camada-3/linhas/back-1.md:1": "travado",
             "parado:camada-3: back-1.md dizem trabalhando:1": "Trabalho parado no meio: camada-3: back-1.md dizem trabalhando"}, time.time())] == ["morte", "travado", "orfa"])

        conteudo = (pasta_do_painel / "kanban-data.js").read_text(encoding="utf-8")
        real_replace = vigia.painel.os.replace
        def troca_que_cai(*a):
            raise OSError("disco cheio no meio")
        vigia.painel.os.replace = troca_que_cai
        try:
            vigia.painel.gravar_js(pasta_do_painel / "kanban-data.js", "KANBAN_DATA", {"projeto": "x" * 50000})
        except OSError:
            pass
        finally:
            vigia.painel.os.replace = real_replace
        caso("gravação atômica: uma troca que cai deixa o arquivo de antes inteiro", (pasta_do_painel / "kanban-data.js").read_text(encoding="utf-8") == conteudo)
        for sobra in pasta_do_painel.glob(".*.tmp"):
            sobra.unlink()
        rodar()
        caso("a rodada normal não deixa temporário na pasta do painel", not list(pasta_do_painel.glob(".*.tmp")), repr(list(pasta_do_painel.iterdir())))

        antes = len(falso.abertas)
        caso("a aba que o vigia abriu vale para a conversa: ela não abre outra antes de 8 horas", not vigia.painel.abrir_na_conversa(raiz, falso)
             and len(falso.abertas) == antes, repr(falso.abertas[antes:]))
        vigia.painel.MARCA_DE_ABERTURA.unlink()
        caso("ao começar a conversa, o painel abre", vigia.painel.abrir_na_conversa(raiz, falso) and falso.abertas[antes:] == [str(pasta_do_painel / "painel.html")],
             repr(falso.abertas[antes:]))
        caso("e não abre de novo antes de 8 horas", not vigia.painel.abrir_na_conversa(raiz, falso) and len(falso.abertas) == antes + 1, repr(falso.abertas[antes:]))
        AvisoFalso.abrir_a_pagina = lambda self, p: (_ for _ in ()).throw(OSError("sem navegador"))
        vigia.painel.MARCA_DE_ABERTURA.unlink()
        caso("navegador que não abre não derruba a conversa", vigia.painel.abrir_na_conversa(raiz, falso) is False)
        AvisoFalso.abrir_a_pagina = lambda self, p: (self.abertas.append(str(p)), True)[1]
        frases = situacao.vigia_de_fora(raiz, mapa)
        caso("o aviso de abertura aponta o painel", any("painel/painel.html" in f for f in frases), repr(frases))
        quadro_3("selada")

        # O trabalho parado no meio avisa uma vez: outra linha do mesmo quadro mexer não é fato novo; a mesma linha parar de novo é.
        c4 = quadro / "camada-4"
        escrever(c4 / "abertura.md", "# Abertura da camada 4\n")
        escrever(c4 / "quadro.md", "# Quadro\n\nSituação: trabalhando\n")
        parada = c4 / "linhas" / "shield-1.md"
        escrever(parada, "# Linha de shield-1\n\nSituação: trabalhando\n")
        horas_atras = time.time() - 3 * 3600
        os.utime(parada, (horas_atras, horas_atras))
        vigia.painel.MARCA_DE_ABERTURA.unlink(missing_ok=True)
        antes, abertas = len(falso.avisos), len(falso.abertas)
        rodar()
        caso("trabalho parado no meio, sem CRONOS vivo: avisa o dono", len(falso.avisos) == antes + 1 and "shield-1.md" in falso.avisos[-1], repr(falso.avisos[antes:]))
        escrever(c4 / "linhas" / "back-1.md", "# Linha de back-1\n\nSituação: trabalhando\n")
        rodar()
        caso("outra linha do mesmo quadro mexer não repete o aviso do trabalho parado", len(falso.avisos) == antes + 1, repr(falso.avisos[antes:]))
        os.utime(parada, (horas_atras + 600, horas_atras + 600))
        rodar()
        caso("a mesma linha mexer e parar de novo é fato novo: notifica", len(falso.avisos) == antes + 2, repr(falso.avisos[antes:]))
        caso("o vigia abre o painel uma vez a cada 8 horas: no fato seguinte só notifica, e a aba aberta se atualiza sozinha",
             len(falso.abertas) == abertas + 1, repr(falso.abertas[abertas:]))
        escrever(c4 / "quadro.md", "# Quadro\n\nSituação: encerrada\n")

        # 12/12, o agente que cai (defeito 9 de 08/12): ninguém escreve na linha de outro; quem a fecha é o CRONOS, no quadro dele
        # (a Situação `substituído` do brief, ou o nome da linha na tabela dos substituídos). Sem isso, a linha segue dizendo "trabalhando".
        TRES_HORAS, DEZ_HORAS = 3 * 3600, 10 * 3600
        cabeca_da_tabela = ("## Briefs\n| Brief | Território | Quem faz (linha) | Depende de | Começou | Acabou | Situação |\n"
                            "|---|---|---|---|---|---|---|\n")

        def cronos_de(nome: str) -> dict:
            return {"agente": "cronos-da-queda", "quadro": nome, "trabalhando": True, "pid": os.getpid(), "motor": "claude-code",
                    "sessao": "sq", "mudou": 1, "inicio_da_vez": 1}

        def montar_quadro(nome: str, texto: str, linhas: dict) -> Path:
            """Um quadro aberto com as linhas "trabalhando" dadas (nome da linha -> há quantos segundos ela não muda)."""
            pasta = quadro / nome
            shutil.rmtree(pasta, ignore_errors=True)
            escrever(pasta / "abertura.md", f"# Abertura de {nome}\n")
            escrever(pasta / "quadro.md", texto)
            for arquivo, parada_ha in linhas.items():
                linha = pasta / "linhas" / arquivo
                escrever(linha, f"# Linha de {linha.stem}\n\nSituação: trabalhando\n")
                os.utime(linha, (time.time() - parada_ha, time.time() - parada_ha))
            return pasta

        @contextlib.contextmanager
        def com_cronos_vivo(registros_falsos: list):
            guardado = reg.registros, reg.roda, reg.ativo, reg.conversa_roda
            reg.registros, reg.roda, reg.ativo, reg.conversa_roda = (lambda: registros_falsos), (lambda *a: True), (lambda r: True), (lambda r: True)
            try:
                yield
            finally:
                reg.registros, reg.roda, reg.ativo, reg.conversa_roda = guardado

        def observar_queda(nome: str, texto: str, linhas: dict) -> dict:
            """O que cada lugar diz de um quadro com linhas "trabalhando" paradas: o detector de travados, o de trabalho parado, o vigia
            (com e sem CRONOS vivo, pelo `quedas` e pela rodada inteira) e o painel."""
            montar_quadro(nome, texto, linhas)
            antes = len(falso.avisos)
            vigia.painel.MARCA_DE_ABERTURA.unlink(missing_ok=True)
            rodar()
            kanban, monitor = ler_js("kanban-data.js", "KANBAN_DATA"), ler_js("monitor-data.js", "D11_MONITOR")
            visto = {"travados": reg.travados(cronos_de(nome), raiz),
                     "parados": [f for f in reg.parados_no_meio(raiz) if f.startswith(nome + ":")],
                     "chaves_sem_cronos": [k for k in vigia.quedas(reg, raiz) if nome in k],
                     "avisos": [a for a in falso.avisos[antes:] if nome in a],
                     "alertas": [a for a in monitor.get("alertas", []) if nome in json.dumps(a, ensure_ascii=False)],
                     "bloqueadas": [t for t in kanban.get("bloqueado", []) if t["id"].startswith(("front", "back"))],
                     "fazendo": [t["id"] for t in kanban.get("fazendo", [])],
                     "substituidas": sorted(l.stem for l in (quadro / nome / "linhas").glob("*.md") if reg.substituida(l))}
            with com_cronos_vivo([cronos_de(nome)]):
                visto["travado_com_cronos"] = {k: f for k, f in vigia.quedas(reg, raiz).items() if k.startswith("travado:") and nome in k}
            shutil.rmtree(quadro / nome, ignore_errors=True)
            return visto

        def sem_alarme(visto: dict) -> bool:
            return (not visto["travados"] and not visto["parados"] and not visto["chaves_sem_cronos"] and not visto["avisos"]
                    and not visto["alertas"] and not visto["bloqueadas"] and not visto["travado_com_cronos"])

        uma_linha = lambda nome_da_linha, situacao_do_brief: (
            f"# Quadro\n\nSituação: aberto\n\n{cabeca_da_tabela}| briefs/front-1.md (a tela do editor) | Estrutura da tela | linhas/{nome_da_linha}.md | — | 10:00 | | {situacao_do_brief} |\n")
        controle = observar_queda("pedido-91", uma_linha("front-3", "trabalhando"), {"front-3.md": TRES_HORAS})
        caso("controle: a linha que diz trabalhando e não muda há mais de travado_max, sem nada no quadro, é queda para todos (travados, parado, painel)",
             controle["travados"] == ["pedido-91/linhas/front-3.md"] and len(controle["parados"]) == 1 and len(controle["avisos"]) == 1
             and [(t["agente"], t["caiu"]) for t in controle["bloqueadas"]] == [("FRONT", True)], repr(controle))
        no_brief = observar_queda("pedido-92", uma_linha("front-3", "substituído"), {"front-3.md": TRES_HORAS})
        caso("o CRONOS marcou o brief como substituído com o nome da linha: não é travado, nem trabalho parado, nem aviso, nem alerta, nem tarefa caída no painel",
             sem_alarme(no_brief) and "front-3" not in no_brief["fazendo"], repr(no_brief))
        so_na_tabela = ("# Quadro\n\nSituação: aberto\n\n## Briefs devolvidos e agentes substituídos (a conta do peso)\n| Brief | O que aconteceu | Quando |\n|---|---|---|\n"
                        "| briefs/front-1.md | o agente front-3 caiu e foi substituído por front-4 | 11:10 |\n")
        na_tabela = observar_queda("pedido-93", so_na_tabela, {"front-3.md": TRES_HORAS})
        caso("anotado só na tabela dos briefs devolvidos e agentes substituídos (o nome da linha e a palavra na mesma linha): o mesmo, nenhum alarme",
             sem_alarme(na_tabela) and "front-3" not in na_tabela["fazendo"], repr(na_tabela))
        com_substituto = observar_queda("pedido-95", so_na_tabela, {"front-3.md": TRES_HORAS, "front-4.md": 0})
        caso("a issue #19: 'front-3 substituído por front-4' fecha só o front-3; o substituto front-4 segue contado como trabalhando",
             com_substituto["substituidas"] == ["front-3"], repr(com_substituto["substituidas"]))
        dois_do_mesmo_papel = observar_queda("pedido-94", "# Quadro\n\nSituação: aberto\n", {"front-3.md": TRES_HORAS, "front-4.md": 0})
        caso("dois agentes do mesmo papel, o front-3 parado e o front-4 escrito agora, sem nada no quadro: o front-3 segue caído (a hora da linha mais nova não o esconde)",
             dois_do_mesmo_papel["travados"] == ["pedido-94/linhas/front-3.md"] and len(dois_do_mesmo_papel["parados"]) == 1
             and "front-3.md" in dois_do_mesmo_papel["parados"][0] and "front-4.md" not in dois_do_mesmo_papel["parados"][0]
             and [(t["id"], t["caiu"]) for t in dois_do_mesmo_papel["bloqueadas"]] == [("front-3", True)] and dois_do_mesmo_papel["fazendo"] == ["front-4"]
             and len(dois_do_mesmo_papel["travado_com_cronos"]) == 1, repr(dois_do_mesmo_papel))
        o_30 = ("# Quadro\n\nSituação: aberto\n\n" + cabeca_da_tabela
                + "| briefs/front-2.md (a outra tela) | Estrutura da tela | linhas/front-30.md | — | 10:00 | | substituído |\n")
        nome_inteiro = observar_queda("pedido-95", o_30, {"front-3.md": TRES_HORAS, "front-30.md": TRES_HORAS})
        caso("o quadro diz que o front-30 foi substituído: o front-3 não é dado por substituído (o nome casa inteiro), e o front-30 sai dos alarmes",
             nome_inteiro["travados"] == ["pedido-95/linhas/front-3.md"] and [t["id"] for t in nome_inteiro["bloqueadas"]] == ["front-3"]
             and len(nome_inteiro["parados"]) == 1 and "front-30.md" not in nome_inteiro["parados"][0] and "front-3.md" in nome_inteiro["parados"][0]
             and nome_inteiro["substituidas"] == ["front-30"] and dois_do_mesmo_papel["substituidas"] == [] and no_brief["substituidas"] == ["front-3"],
             repr(nome_inteiro))

        # O texto da queda sem substituto: o agente caiu, o CRONOS põe outro no lugar, o dono não precisa fazer nada. Quem espera o dono é só o bloqueio de verdade.
        queda = dois_do_mesmo_papel["bloqueadas"][0] if dois_do_mesmo_papel["bloqueadas"] else {}
        caso("no painel, o agente caído leva caiu=true, precisa=CRONOS e a frase de que o CRONOS põe outro no lugar (nunca a decisão do dono)",
             queda.get("caiu") is True and queda.get("precisa") == "CRONOS" and "caiu" in queda.get("motivo", "")
             and "CRONOS põe outro no lugar" in queda.get("motivo", "") and "decisão" not in queda.get("motivo", ""), repr(queda))
        montar_quadro("pedido-96", "# Quadro\n\nSituação: aberto\n", {})
        escrever(quadro / "pedido-96" / "linhas" / "back-1.md", "# Linha de back-1\n\nSituação: bloqueado: falta a chave do banco, só o dono tem\n")
        vigia.painel.gravar(raiz)
        preso = [t for t in ler_js("kanban-data.js", "KANBAN_DATA").get("bloqueado", []) if t["id"] == "back-1"]
        shutil.rmtree(quadro / "pedido-96", ignore_errors=True)
        caso("o bloqueio de verdade (a linha diz bloqueado) segue pedindo o dono: caiu=false, precisa=ATLAS",
             len(preso) == 1 and preso[0]["caiu"] is False and preso[0]["precisa"] == "ATLAS" and "falta a chave" in preso[0]["motivo"], repr(preso))
        # A issue #31 (24/12): a linha de quem parou e já foi substituído seguia em "bloqueado" para sempre, e a tela dizia Parado com o time trabalhando.
        s = quadro / "pedido-95"
        escrever(s / "abertura.md", "# Abertura\n")
        escrever(s / "quadro.md", "# Quadro\n\nSituação: aberto\n\n| Brief | Território | Quem faz (linha) | Depende de | Começou | Acabou | Situação |\n|---|---|---|---|---|---|---|\n"
                 "| `briefs/back-1.md` | BACK | back-1 (`linhas/back-1.md`) | shield-1 | 10:00 | 10:20 | substituído (a pausa; o próximo é o back-2) |\n"
                 "| `briefs/front-1.md` | FRONT | front-1 (`linhas/front-1.md`) | nada | 10:00 | 10:20 | substituído (caiu; o que escreveu serve) |\n"
                 "| `briefs/back-2.md` | BACK | back-2 (`linhas/back-2.md`) | nada | 10:30 | | trabalhando |\n\n"
                 "## Briefs devolvidos e agentes substituídos\n- engine-1 foi substituído pelo engine-2; o próximo é o vault-1.\n")
        for nome, situ in (("back-1", "parado na parte 2 (a esteira recusou)"), ("front-1", "trabalhando; falta provar"), ("back-2", "bloqueado: falta a chave do serviço"),
                           ("shield-1", "bloqueado: falta a decisão do dono"), ("engine-1", "parado pela pausa"), ("engine-2", "trabalhando"), ("vault-1", "bloqueado: sem espaço"),
                           ("cronos-1", "bloqueado pelo motor"), ("cronos-2", "trabalhando")):
            escrever(s / "linhas" / f"{nome}.md", f"# Linha de {nome}\n\nSituação: {situ}\n")
        achadas_no_quadro = vigia.painel.tarefas(raiz, s, reg)
        ids = {coluna: sorted(t["id"] for t in achadas_no_quadro[coluna]) for coluna in ("bloqueado", "fazendo")}
        caso("quem parou e já foi substituído (pela tabela ou pela nota do quadro) sai de bloqueado; o CRONOS antigo também, com outro depois dele",
             not {"back-1", "engine-1", "cronos-1"} & set(ids["bloqueado"]), repr(ids))
        caso("quem a tabela diz substituído sai de fazendo, mesmo com a linha dizendo trabalhando", "front-1" not in ids["fazendo"], repr(ids))
        caso("o bloqueio de verdade fica: o de quem entrou no lugar (`o próximo é o back-2`) e o de quem só é citado na linha de um substituído",
             ids["bloqueado"] == ["back-2", "shield-1", "vault-1"], repr(ids))
        caso("quem trabalha segue em fazendo", ids["fazendo"] == ["cronos-2", "engine-2"], repr(ids))
        escrever(s / "linhas" / "cronos-2.md", "# Linha de cronos-2\n\nSituação: bloqueado: falta a resposta do dono\n")
        caso("o CRONOS mais novo bloqueado, sem ninguém depois dele, é bloqueio", "cronos-2" in [t["id"] for t in vigia.painel.tarefas(raiz, s, reg)["bloqueado"]])
        shutil.rmtree(s)
        texto_do_painel = (MOTOR / "painel" / "painel.html").read_text(encoding="utf-8")
        caso("o painel não diz mais \"Pode ter travado\" nem \"em silêncio\" do agente que caiu",
             "Pode ter travado" not in texto_do_painel and "está em silêncio" not in texto_do_painel and "!t.caiu" in texto_do_painel)
        node = shutil.which("node")
        if node:
            # O renderizador da tela roda no node, sem navegador: só o que ele usa da página é imitado.
            programa_js = r"""
const fs = require('fs');
const vm = require('vm');
const html = fs.readFileSync(process.env.PAINEL_HTML, 'utf8');
const pedacos = html.split('<script>').map(p => p.split('</script>')[0]);
const renderizador = pedacos.find(p => p.includes('Renderizador do Centro de Comando'));
const nada = () => {};
const janela = { addEventListener: nada, innerWidth: 1400, innerHeight: 900 };
const contexto = { window: janela, document: { readyState: 'loading', addEventListener: nada }, location: { search: '', hash: '' }, console };
vm.createContext(contexto);
vm.runInContext(renderizador, contexto);
const p = janela.D11Painel;
const cartao = bloqueado => p.statusCard(p.buildView({ kanban: { fase_atual: 'Camada 3 · Coração', fazendo: [], bloqueado }, monitor: { alertas: [] } }));
const so = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
const caiu = { agente: 'FRONT', caiu: true, precisa: 'CRONOS', motivo: 'o FRONT caiu; o CRONOS põe outro no lugar' };
const preso = { agente: 'BACK', caiu: false, precisa: 'ATLAS', motivo: 'falta a chave do banco' };
const sel = p.buildView({ kanban: { fase_atual: 'Camada 4 · Ritmo' }, sealed: [1, 2, 3] });
const front = { agente: 'VAULT', desc: 'as tabelas', resumo_humano: 'As tabelas' };
const fechou = { tipo: 'morte', agente: 'CRONOS', motivo: 'a conversa do time fechou', mensagem: 'A conversa fechou.' };
const travou = { tipo: 'travado', agente: 'ENGINE', silencio_min: 100, mensagem: 'Um agente caiu: o CRONOS põe outro no lugar.' };
const comPreso = (bloqueado, fazendo, alertas) => { const v = p.buildView({ kanban: { fase_atual: 'Camada 3 · Coração', fazendo, bloqueado }, monitor: { alertas: alertas || [] } });
  return { estado: v.state, back: (v.roles.back || {}).status, cartao: so(p.statusCard(v)) }; };
const comQueda = outro => { const v = p.buildView({ kanban: { fase_atual: 'Camada 2 · Regras', fazendo: [{ agente: 'CRONOS', desc: 'conduz' }] },
  monitor: { alertas: [{ tipo: 'morte', agente: 'CRONOS', motivo: 'a conversa do time fechou', mensagem: 'O CRONOS de camada-4 caiu.', outro_trabalha: outro }] } });
  return { estado: v.state, cronos: v.roles.cronos.status, cartao: so(p.statusCard(v)) }; };
console.log(JSON.stringify({ caiu: so(cartao([caiu])), preso: so(cartao([preso])), misto: so(cartao([caiu, preso])),
  estado: p.buildView({ kanban: { fase_atual: 'Camada 3 · Coração', bloqueado: [caiu] } }).state, seladas: sel.sealedCount, foco: sel.focus,
  presoSo: comPreso([preso], []), presoComOutro: comPreso([preso], [front]), caiuComOutro: comPreso([caiu], [front]), quedaComLinha: comPreso([], [front], [fechou]),
  travadoComOutro: comPreso([], [front], [travou]),
  queda: comQueda(false), quedaComOutro: comQueda(true), reaberta: (v => ({ cartao: so(p.statusCard(v)), trilha: so(p.trail(v)), pct: v.percent }))(p.buildView({
    kanban: { fase_atual: 'Camada 2 · Regras (reaberta 1x)', a_reconferir: [3] }, sealed: [1] })) }));
"""
            feito_js = subprocess.run([node, "-e", programa_js], capture_output=True, text=True, encoding="utf-8", timeout=60,
                                      env={**os.environ, "PAINEL_HTML": str(MOTOR / "painel" / "painel.html")})
            try:
                js = json.loads(feito_js.stdout)
            except ValueError:
                js = {}
                caso("o renderizador do painel.html roda no node, sem navegador", False, feito_js.stdout + feito_js.stderr)
            if js:
                caso("painel, o agente que caiu: \"Um agente caiu\", o CRONOS põe outro no lugar e você não precisa fazer nada (nunca a decisão do dono)",
                     "Um agente caiu" in js["caiu"] and "CRONOS põe outro no lugar" in js["caiu"] and "Você não precisa fazer nada" in js["caiu"]
                     and "decisão" not in js["caiu"], js.get("caiu"))
                caso("painel, o bloqueio de verdade pede a decisão do dono", "Parado" in js["preso"] and "precisa da sua decisão" in js["preso"], js.get("preso"))
                caso("painel, um que caiu e um preso: o preso vem primeiro (a tela lê o campo caiu)",
                     "Parado" in js["misto"] and "Falta a chave do banco" in js["misto"] and "precisa da sua decisão" in js["misto"], js.get("misto"))
                caso("painel, o bloqueio de verdade sem ninguém trabalhando: PARADO", js["presoSo"]["estado"] == "parado" and "Falta a chave do banco" in js["presoSo"]["cartao"], repr(js["presoSo"]))
                caso("painel, o bloqueio com outro agente trabalhando: o time anda, o agente dele fica parado, e o cartão conta o motivo e que pede a decisão da pessoa",
                     js["presoComOutro"]["estado"] == "andando" and js["presoComOutro"]["back"] == "parado" and "alta a chave do banco" in js["presoComOutro"]["cartao"]
                     and "precisa da sua decisão" in js["presoComOutro"]["cartao"], repr(js["presoComOutro"]))
                caso("painel, o que caiu com outro agente trabalhando: o time anda, e a nota não pede nada à pessoa", js["caiuComOutro"]["estado"] == "andando"
                     and "CRONOS põe outro no lugar" in js["caiuComOutro"]["cartao"] and "decisão" not in js["caiuComOutro"]["cartao"], repr(js["caiuComOutro"]))
                caso("painel, o travado com outro agente trabalhando: o time anda, com a nota", js["travadoComOutro"]["estado"] == "andando" and "Um agente caiu" in js["travadoComOutro"]["cartao"],
                     repr(js["travadoComOutro"]))
                caso("painel, a conversa fechou e uma linha ainda diz trabalhando: PARADO, porque a linha não prova que alguém trabalha", js["quedaComLinha"]["estado"] == "parado", repr(js["quedaComLinha"]))
                caso("painel, a queda sem ninguém trabalhando: PARADO, e o CRONOS parado", js["queda"]["estado"] == "parado" and js["queda"]["cronos"] == "parado", repr(js["queda"]))
                caso("painel, a queda num quadro com outro CRONOS trabalhando: o time anda, o CRONOS trabalha, e a queda segue escrita no cartão",
                     js["quedaComOutro"]["estado"] == "andando" and js["quedaComOutro"]["cronos"] == "trab" and "etapa 4 caiu" in js["quedaComOutro"]["cartao"], repr(js["quedaComOutro"]))
                caso("painel, reabertura: a camada de cima já selada diz CONFERIR DE NOVO, e o cartão explica; a porcentagem segue a dos selos",
                     js["reaberta"]["trilha"].count("CONFERIR DE NOVO") == 1 and "já estava pronta" in js["reaberta"]["cartao"] and js["reaberta"]["pct"] == 14, repr(js["reaberta"]))
                caso("painel, as camadas seladas do motor contam na torre: 3 seladas, a 4 aberta e em destaque", js["seladas"] == 3 and js["foco"] == 4, repr(js))

        # O vigia avisa o dono com as mesmas palavras: com um CRONOS vivo para pôr outro no lugar, só diz que caiu; sem nenhum, segue pedindo o dono.
        frase_do_vigia = next(iter(dois_do_mesmo_papel["travado_com_cronos"].values()), "")
        caso("o vigia, com o CRONOS vivo, diz que o agente caiu, que o CRONOS põe outro no lugar e que o dono não precisa fazer nada (e não \"está travado\")",
             "caiu" in frase_do_vigia and "O CRONOS põe outro no lugar" in frase_do_vigia and "não precisa fazer nada" in frase_do_vigia
             and "pedido-94" in frase_do_vigia and "front-3" in frase_do_vigia and "está travado" not in frase_do_vigia, frase_do_vigia)
        caso("o vigia, sem nenhum CRONOS vivo para pôr outro no lugar, segue chamando o dono: abrir a conversa e pedir ao ATLAS",
             len(dois_do_mesmo_papel["avisos"]) == 1 and "sem nenhum CRONOS vivo" in dois_do_mesmo_papel["avisos"][0]
             and "Abra a conversa e peça ao ATLAS" in dois_do_mesmo_papel["avisos"][0], repr(dois_do_mesmo_papel["avisos"]))

        # O sinal de vida da caixa do produto (12/12): um comando longo rodando pela caixa não escreve nada no quadro; o sinal diz que o time espera.
        caixa = carregar(ganchos, "caixa_do_produto", "caixa-do-produto.py")
        caso("a caixa do produto tem o sinal de vida (SinalDeVida)", hasattr(caixa, "SinalDeVida"))
        fonte_da_caixa = (ganchos / "caixa-do-produto.py").read_text(encoding="utf-8")
        # Desde 19/12 os dois jeitos passam por `rodar`, que mascara os segredos na saída dos testes.
        caso("a caixa deixa o sinal nos dois jeitos de rodar um comando (a caixa do Linux e a do Mac)",
             len(re.findall(r"with SinalDeVida\(principal\):\n\s+codigo = rodar\(", fonte_da_caixa)) == 2)

        def produto_da_caixa(nome: str, quadros: dict) -> Path:
            """Um produto de mentira só com quadros (nome -> texto do quadro.md; None = a pasta vazia, como as `camada-N` que o instalador cria)."""
            mini = base / nome
            for pasta, texto in quadros.items():
                (mini / ".delta-11" / "quadro" / pasta).mkdir(parents=True)
                if texto is not None:
                    escrever(mini / ".delta-11" / "quadro" / pasta / "abertura.md", f"# Abertura de {pasta}\n")
                    escrever(mini / ".delta-11" / "quadro" / pasta / "quadro.md", texto)
            return mini

        def sinais_de(mini: Path) -> list:
            pasta = mini / ".delta-11" / "esteira" / "rodando"
            return sorted(a.name for a in pasta.glob("*")) if pasta.is_dir() else []

        if hasattr(caixa, "SinalDeVida"):
            inicio_deste = motor.gaveta_do_sistema().inicio_do_processo(os.getpid())
            com_um_aberto = produto_da_caixa("produto-caixa-1", {"camada-7": "# Quadro\n\nSituação: selada\n", "camada-8": "# Quadro\n\nSituação: trabalhando\n"})
            with caixa.SinalDeVida(com_um_aberto):
                durante = sinais_de(com_um_aberto)
                conteudo = (com_um_aberto / ".delta-11" / "esteira" / "rodando" / f"caixa-{os.getpid()}").read_text(encoding="utf-8").splitlines() if durante else []
                lidas = reg.esteiras_rodando(com_um_aberto)
            caso("durante o comando, a caixa deixa .delta-11/esteira/rodando/caixa-<pid>: na 1ª linha o quadro aberto (não o selado), na 2ª a hora de início do processo",
                 durante == [f"caixa-{os.getpid()}"] and conteudo == ["camada-8", inicio_deste], repr((durante, conteudo)))
            caso("o motor lê o sinal da caixa: esteiras_rodando devolve aquele quadro", lidas == [(["caixa"], ["camada-8"])], repr(lidas))
            caso("e o sinal some depois do comando (esteiras_rodando volta a vazio)", sinais_de(com_um_aberto) == [] and reg.esteiras_rodando(com_um_aberto) == [])
            try:
                with caixa.SinalDeVida(com_um_aberto):
                    raise RuntimeError("o comando falhou")
            except RuntimeError:
                pass
            caso("o comando que falha também apaga o sinal", sinais_de(com_um_aberto) == [], repr(sinais_de(com_um_aberto)))
            os.environ["DELTA11_PELA_ESTEIRA"] = "1"
            try:
                with caixa.SinalDeVida(com_um_aberto):
                    pela_esteira = sinais_de(com_um_aberto)
            finally:
                del os.environ["DELTA11_PELA_ESTEIRA"]
            caso("chamada pela esteira (DELTA11_PELA_ESTEIRA=1), a caixa não deixa sinal: a esteira já deixa o dela", pela_esteira == [], repr(pela_esteira))
            todos_fechados = produto_da_caixa("produto-caixa-2", {"camada-7": "# Quadro\n\nSituação: selada\n", "camada-8": "# Quadro\n\nSituação: encerrado\n",
                                                                  "pedido-1": "# Quadro\n\nSituação: feito (pedido)\n", "pedido-2": "# Quadro\n\nSituação: parada (o Parar do dono)\n"})
            sem_quadro = base / "produto-caixa-3"
            sem_quadro.mkdir()
            with caixa.SinalDeVida(todos_fechados), caixa.SinalDeVida(sem_quadro):
                sem_aberto = sinais_de(todos_fechados) + sinais_de(sem_quadro)
            caso("sem nenhum quadro aberto (todos selados, encerrados, feitos ou parados, ou nenhum quadro), a caixa não deixa sinal", sem_aberto == [], repr(sem_aberto))
            com_pasta_vazia = produto_da_caixa("produto-caixa-4", {"camada-5": None, "camada-8": "# Quadro\n\nSituação: trabalhando\n"})
            so_pasta_vazia = produto_da_caixa("produto-caixa-5", {"camada-5": None, "camada-6": None})
            with caixa.SinalDeVida(com_pasta_vazia), caixa.SinalDeVida(so_pasta_vazia):
                citados = [(a.read_text(encoding="utf-8").splitlines() or [""])[0].split() for a in (com_pasta_vazia / ".delta-11/esteira/rodando").glob("caixa-*")]
                so_vazia = sinais_de(so_pasta_vazia)
            abertos_pelo_motor = [q for q in ("camada-5", "camada-8") if reg.quadro_aberto(com_pasta_vazia, q)]
            caso("a caixa conta como aberto o mesmo que o motor: uma pasta de quadro vazia (sem abertura.md nem quadro.md, como as camada-N que o instalador cria) não conta",
                 citados == [abertos_pelo_motor] and so_vazia == [], repr((citados, abertos_pelo_motor, so_vazia)))

            # O sinal da caixa vale para quem espera: o trabalho do quadro não é "parado no meio", e a linha do CRONOS não é "travada".
            esperando = produto_da_caixa("produto-caixa-6", {"camada-8": "# Quadro\n\nSituação: trabalhando\n"})
            for nome_da_linha in ("cronos-1.md", "back-1.md"):
                linha = esperando / ".delta-11" / "quadro" / "camada-8" / "linhas" / nome_da_linha
                escrever(linha, f"# Linha de {linha.stem}\n\nSituação: trabalhando\n")
                os.utime(linha, (time.time() - TRES_HORAS, time.time() - TRES_HORAS))
            os.utime(esperando / ".delta-11" / "quadro" / "camada-8" / "quadro.md", (time.time() - TRES_HORAS, time.time() - TRES_HORAS))
            cronos_8 = cronos_de("camada-8")
            antes_da_caixa = (reg.parados_no_meio(esperando), reg.travados(cronos_8, esperando))
            with caixa.SinalDeVida(esperando):
                parados_durante, travados_durante = reg.parados_no_meio(esperando), reg.travados(cronos_8, esperando)
                se_mexe = reg.quadro_se_mexe(cronos_8, esperando)
            caso("controle: sem a caixa rodando, o quadro parado há horas é trabalho parado e a linha do CRONOS é travada",
                 len(antes_da_caixa[0]) == 1 and "sem nenhum CRONOS vivo" in antes_da_caixa[0][0] and "camada-8/linhas/cronos-1.md" in antes_da_caixa[1], repr(antes_da_caixa))
            caso("com o sinal caixa-<pid> de um processo vivo citando o quadro: nenhum trabalho parado no meio, a linha do CRONOS não é travada e o quadro se mexe",
                 parados_durante == [] and "camada-8/linhas/cronos-1.md" not in travados_durante and se_mexe, repr((parados_durante, travados_durante, se_mexe)))
            caso("controle: sem a caixa rodando, a linha do BACK parada há horas também é travada", "camada-8/linhas/back-1.md" in antes_da_caixa[1], repr(antes_da_caixa))
            caso("com a caixa rodando um comando longo no quadro, a linha de quem espera o comando (o BACK) não conta como caída, no vigia nem no painel",
                 travados_durante == [] and reg.roda_por_ela(esperando / ".delta-11/quadro/camada-8/linhas/back-1.md", [(["caixa"], ["camada-8"])])
                 and not reg.roda_por_ela(esperando / ".delta-11/quadro/camada-8/linhas/back-1.md", [(["caixa"], ["camada-9"])])
                 and reg.roda_por_ela(esperando / ".delta-11/quadro/camada-8/linhas/back-1.md", [(["back"], [])]), repr(travados_durante))


        # Rodando um comando de verdade pela caixa (onde a caixa do computador deixa: dentro de outra caixa ou sem a do Linux, ela recusa e isto não vale).
        montar_quadro("pedido-97", "# Quadro\n\nSituação: trabalhando\n", {})
        escrever(raiz / ".claude" / "settings.json", "{}")  # a caixa lê daqui os caches que o programa de agentes libera
        feito_na_caixa = subprocess.run([sys.executable, "-I", "-B", str(ganchos / "caixa-do-produto.py"), "/bin/sh", "-c",
                                         "ls .delta-11/esteira/rodando; head -n 1 .delta-11/esteira/rodando/caixa-*"],
                                        cwd=raiz, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        if feito_na_caixa.returncode == 0:
            caso("rodando um comando de verdade pela caixa: o sinal existe durante, cita o quadro aberto, e some quando o comando acaba",
                 "caixa-" in feito_na_caixa.stdout and "pedido-97" in feito_na_caixa.stdout
                 and not list((raiz / ".delta-11" / "esteira" / "rodando").glob("caixa-*")), feito_na_caixa.stdout + feito_na_caixa.stderr)
        elif not (feito_na_caixa.returncode == 2 and feito_na_caixa.stderr.startswith("caixa do produto:")):
            caso("rodando um comando de verdade pela caixa: o comando roda", False, feito_na_caixa.stdout + feito_na_caixa.stderr)
        shutil.rmtree(quadro / "pedido-97", ignore_errors=True)
        (raiz / ".claude" / "settings.json").unlink(missing_ok=True)

        # Painel e vigia contam o "parado há quanto tempo" pela mesma conta: o Mac dormindo não conta, e a esteira rodando é sinal de quem a roda.
        sono_de_antes = reg.SONO.read_text(encoding="utf-8") if reg.SONO.is_file() else None

        def mac_dormiu(horas: float) -> None:
            """Finge um Mac que dormiu `horas` das últimas 10: um trecho acordado de 10 horas atrás, e o relógio que para no sono já `horas` atrás do da parede."""
            reg.SONO.parent.mkdir(parents=True, exist_ok=True)
            reg.SONO.write_text(json.dumps([[time.time() - DEZ_HORAS + 10, reg.deslocamento() - horas * 3600, reg.ligado_em(), reg.acordado_agora()]]), encoding="utf-8")

        def mac_acordado() -> None:
            if sono_de_antes is None:
                reg.SONO.unlink(missing_ok=True)
            else:
                reg.SONO.write_text(sono_de_antes, encoding="utf-8")

        def painel_diz(nome: str, linha_texto: str) -> dict:
            pasta = quadro / nome
            vigia.painel.gravar(raiz)
            kanban = ler_js("kanban-data.js", "KANBAN_DATA")
            return {"sem_sinal": vigia.painel.sem_sinal(pasta / "linhas" / linha_texto, True),
                    "travados": reg.travados(cronos_de(nome), raiz),
                    "bloqueadas": [t["id"] for t in kanban["bloqueado"]], "fazendo": [t["id"] for t in kanban["fazendo"]]}

        montar_quadro("pedido-98", "# Quadro\n\nSituação: trabalhando\n", {"back-1.md": DEZ_HORAS})
        try:
            mac_dormiu(9.9)
            dormiu = painel_diz("pedido-98", "back-1.md")
            alerta_dormido = vigia.painel.alertas({f"travado:pedido-98/linhas/back-1.md:{int(time.time() - DEZ_HORAS)}": "x"}, time.time())
        finally:
            mac_acordado()
        acordado = painel_diz("pedido-98", "back-1.md")
        alerta_acordado = vigia.painel.alertas({f"travado:pedido-98/linhas/back-1.md:{int(time.time() - DEZ_HORAS)}": "x"}, time.time())
        shutil.rmtree(quadro / "pedido-98", ignore_errors=True)
        caso("controle: com o Mac acordado as 10 horas, a linha parada é travada no painel e no vigia (a mesma resposta)",
             acordado["sem_sinal"] and acordado["travados"] == ["pedido-98/linhas/back-1.md"] and acordado["bloqueadas"] == ["back-1"], repr(acordado))
        caso("a linha trabalhando com 10 horas, num Mac que dormiu quase todo o tempo: o painel não a dá por travada (como o vigia), e segue fazendo",
             not dormiu["sem_sinal"] and dormiu["travados"] == [] and dormiu["bloqueadas"] == [] and dormiu["fazendo"] == ["back-1"], repr(dormiu))
        caso("o alerta de travado conta o silêncio com o Mac acordado: depois de uma noite de sono não diz 10 horas",
             alerta_dormido[0]["silencio_min"] < 90 and alerta_acordado[0]["silencio_min"] >= 590, repr((alerta_dormido, alerta_acordado)))
        montar_quadro("pedido-99", "# Quadro\n\nSituação: trabalhando\n", {"front-1.md": TRES_HORAS})
        sinal_da_esteira = raiz / ".delta-11" / "esteira" / "rodando" / f"front-{os.getpid()}"
        escrever(sinal_da_esteira, "pedido-99\n" + motor.gaveta_do_sistema().inicio_do_processo(os.getpid()) + "\n")
        try:
            com_esteira = painel_diz("pedido-99", "front-1.md")
        finally:
            sinal_da_esteira.unlink(missing_ok=True)
        sem_esteira = painel_diz("pedido-99", "front-1.md")
        shutil.rmtree(quadro / "pedido-99", ignore_errors=True)
        caso("a esteira rodando pelo papel da linha é sinal dele: o painel não o dá por caído (como o vigia); sem a esteira, dá",
             not com_esteira["sem_sinal"] and com_esteira["travados"] == [] and com_esteira["bloqueadas"] == [] and com_esteira["fazendo"] == ["front-1"]
             and sem_esteira["sem_sinal"] and sem_esteira["travados"] == ["pedido-99/linhas/front-1.md"], repr((com_esteira, sem_esteira)))
        vigia.painel.gravar(raiz)

        especificacao = importlib.util.spec_from_file_location("instalar", MOTOR / "ferramentas" / "instalar.py")
        instalar = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(instalar)
        caso("o painel fica fora do git", ".delta-11/painel/" in instalar.IGNORAR_NO_GIT)
        logs = base / "logs"
        ficha, registro = base / "ficha.plist", logs / "vigia.log"
        def lancar(pasta, impressao):
            logs.mkdir(exist_ok=True)
            ficha.write_text("x", encoding="utf-8")
            registro.write_text("x", encoding="utf-8")
            for marca in ("acesso", "mudado"):
                Path(f"{registro}.{marca}").write_text("", encoding="utf-8")  # o aviso do lançador já foi dado: o pulso não manda notificação de verdade
            return subprocess.run([sys.executable, "-I", "-B", "-c", instalar.LANCADOR_DO_VIGIA, str(pasta), "claude-code",
                                   "com.delta-11.vigia.pulso-inexistente", str(ficha), str(registro), impressao],
                                  capture_output=True, text=True, timeout=120, env={**os.environ, "PATH": "/usr/bin:/bin"})
        impressao = instalar.impressao_dos_ganchos(ganchos)
        escrever(ganchos / "vivos" / "registro-novo.json", "{}")
        escrever(ganchos / "__pycache__" / "x.json", "{}")
        caso("o que muda sozinho durante o trabalho (vivos/, __pycache__/) não muda a impressão dos ganchos", instalar.impressao_dos_ganchos(ganchos) == impressao)
        escrever(ganchos / "motores" / "novo.py", "x = 1\n")
        caso("um programa novo entre os ganchos muda a impressão", instalar.impressao_dos_ganchos(ganchos) != impressao)
        (ganchos / "motores" / "novo.py").unlink()
        feito = lancar(base / "pasta-que-sumiu", impressao)
        caso("pasta do produto apagada: o lançador apaga a ficha, o registro e a pasta dele", not ficha.exists() and not logs.exists(), feito.stderr)
        feito = lancar(base / "disco-de-fora" / "produto", impressao)
        caso("disco de fora desligado (nem a pasta de cima existe): o lançador espera, sem se apagar", ficha.exists() and feito.returncode == 0, feito.stderr)
        trancada = base / "trancada"
        (trancada / "produto").mkdir(parents=True)
        trancada.chmod(0)
        feito = lancar(trancada / "produto", impressao)
        trancada.chmod(0o755)
        caso("sem permissão de ler a pasta (a privacidade do Mac): o lançador não se apaga e sai com 1", ficha.exists() and feito.returncode == 1, feito.stderr)
        feito = lancar(raiz, impressao)
        caso("com a pasta, o lançador roda o vigia", feito.returncode == 0, feito.stdout + feito.stderr)
        feito = lancar(raiz, "outra-impressao")
        caso("motor mudado fora da instalação: o lançador não roda o vigia", feito.returncode == 1 and ficha.exists(), feito.stdout + feito.stderr)
        caso("o lançador roda o python3 por um caminho que sobrevive à atualização", "/Cellar/" not in instalar.python_estavel(), instalar.python_estavel())

        medidas = carregar(ganchos, "medidas", "medidas.py")
        conversas = base / "casa" / ".claude" / "projects" / medidas.re.sub(r"[^A-Za-z0-9]", "-", str(raiz))
        uso = {"input_tokens": 10, "cache_creation_input_tokens": 1000, "cache_read_input_tokens": 0, "output_tokens": 100,
               "cache_creation": {"ephemeral_1h_input_tokens": 1000, "ephemeral_5m_input_tokens": 0}}
        resposta = json.dumps({"message": {"id": "msg_1", "model": "claude-sonnet-5-5", "usage": uso}})
        escrever(conversas / "s1.jsonl", resposta + "\n" + resposta + "\n")
        escrever(conversas / "s1" / "subagents" / "agent-a.jsonl", json.dumps({"message": {"id": "msg_2", "model": "claude-opus-5-5", "usage": uso}}) + "\n")
        escrever(conversas / "s1" / "subagents" / "agent-a.meta.json", json.dumps({"agentType": "cronos", "description": "Abrir a camada"}))
        copia = json.dumps({"message": {"id": "msg_1", "model": "claude-sonnet-5-5", "usage": uso, "content": [{"type": "text", "text": "x"}]}})
        escrever(conversas / "s1" / "subagents" / "agent-b.jsonl", copia + "\n" + json.dumps({"message": {"id": "msg_3", "model": "claude-haiku-5-5", "usage": uso}}) + "\n")
        escrever(conversas / "s1" / "subagents" / "agent-b.meta.json", json.dumps({"agentType": "leitor-do-teste"}))
        gasto = medidas.agentes(raiz, "claude-code")
        leitor = gasto.get("por_papel", {}).get("leitor-do-teste", {})
        caso("o agente que nasce de uma cópia da conversa não conta de novo as respostas dela", [a for a in gasto["agentes"] if a["papel"] == "leitor-do-teste"][0]["respostas"] == 1, json.dumps(gasto))
        caso("modelo sem preço na tabela sai marcado, nunca com o preço de outro", leitor.get("sem_preco") is True and leitor.get("gasto") == 0, json.dumps(leitor))
        atlas = [a for a in gasto.get("agentes", []) if a["papel"] == "atlas"]
        caso("a mesma resposta gravada duas vezes conta uma", atlas and atlas[0]["respostas"] == 1 and atlas[0]["saida"] == 100, json.dumps(gasto))
        caso("a carga ao nascer é o primeiro pedido inteiro", atlas and atlas[0]["carga_ao_nascer"] == 1010, json.dumps(gasto))
        caso("o gasto sai pelo preço de tabela do modelo (Sonnet e Opus)", gasto.get("por_papel", {}).get("atlas", {}).get("gasto") == round((10 * 2 + 1000 * 4 + 100 * 10) / 1e6, 2)
             and gasto.get("partidas") == 2 and "cronos" in gasto.get("por_papel", {}), json.dumps(gasto))
        rodar()
        medidas_do_painel = ler_js("medidas-data.js", "D11_MEDIDAS")
        do_gasto = medidas_do_painel.get("gasto", {})
        por_papel = {linha["papel"]: linha for linha in do_gasto.get("por_papel", [])}
        caso("o painel recebe o gasto total, o gasto por papel e a carga ao nascer, pela mesma conta das medidas",
             do_gasto.get("informado") is True and do_gasto.get("total") == gasto["gasto_total"] and do_gasto.get("partidas") == gasto["partidas"]
             and por_papel.get("atlas", {}).get("maior_carga_ao_nascer") == 1010 and por_papel.get("leitor-do-teste", {}).get("sem_preco") is True
             and por_papel.get("cronos", {}).get("gasto") == gasto["por_papel"]["cronos"]["gasto"], json.dumps(medidas_do_painel, ensure_ascii=False))
        caso("o painel mostra o maior gasto primeiro", [l["gasto"] for l in do_gasto.get("por_papel", [])] == sorted((l["gasto"] for l in do_gasto.get("por_papel", [])), reverse=True))
        antes_das_medidas = (pasta_do_painel / "medidas-data.js").read_text(encoding="utf-8")
        vigia.painel.gravar(raiz)
        caso("o aviso de abertura não mede de novo: as medidas de antes ficam", (pasta_do_painel / "medidas-data.js").read_text(encoding="utf-8") == antes_das_medidas)
        escrever(raiz / "app" / "novo.py", "um dois tres\n")
        tocado = base / "fsmonitor-rodou"
        escrever(base / "fsmonitor.sh", f"#!/bin/sh\ntouch {tocado}\n")
        (base / "fsmonitor.sh").chmod(0o755)
        subprocess.run(["git", "-C", str(raiz), "config", "core.fsmonitor", str(base / "fsmonitor.sh")], check=True)
        peso = medidas.peso(raiz)
        caso("o git das medidas não roda programa do produto (core.fsmonitor)", not tocado.exists(), str(peso))
        caso("as palavras do produto contam também o que ainda não foi guardado", peso["produto"] == 7, str(peso))
        escrever(raiz / "app" / "café.py", "nove dez\n")
        caso("um arquivo com acento no nome também conta (o git o devolve como é)", medidas.peso(raiz)["produto"] == 9, str(medidas.peso(raiz)))
        sessoes = base / "casa" / ".codex" / "sessions" / "2026" / "11" / "28"
        def rollout(nome, cabeca, linhas):
            escrever(sessoes / f"rollout-{nome}.jsonl", "\n".join(json.dumps(l) for l in [{"ordinal": 0, "type": "session_meta", "payload": cabeca}, *linhas]) + "\n")
        def contagem(ordem, total, ultimo):
            return {"ordinal": ordem, "type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": total, "last_token_usage": ultimo}}}
        uso_a = {"input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 50}
        rollout("principal", {"cwd": str(raiz), "id": "p1"}, [{"ordinal": 1, "type": "turn_context", "payload": {"model": "gpt-a"}}, contagem(2, uso_a, uso_a)])
        uso_pai = {"input_tokens": 90000, "cached_input_tokens": 0, "output_tokens": 9}
        uso_filho = {"input_tokens": 3000, "cached_input_tokens": 1000, "output_tokens": 70}
        rollout("filho", {"cwd": str(raiz), "agent_role": "cronos", "agent_nickname": "Bacon", "subagent_history_start_ordinal": 3},
                [{"ordinal": 1, "type": "turn_context", "payload": {"model": "gpt-do-pai"}}, contagem(2, uso_pai, uso_pai),
                 {"ordinal": 3, "type": "turn_context", "payload": {"model": "gpt-do-filho"}}, contagem(4, uso_filho, uso_filho)])
        escrever(sessoes / "rollout-filho.jsonl", (sessoes / "rollout-filho.jsonl").read_text(encoding="utf-8") + '{"ordinal": 5, "type": "event_msg", "payload": {"type": "tok')
        rollout("outra-pasta", {"cwd": "/outra/pasta"}, [contagem(1, uso_a, uso_a)])
        do_codex = {c["descricao"]: c for c in medidas.conversas_do_codex(raiz)}
        caso("o Codex: só as conversas desta pasta, e a principal conta como o ATLAS", set(do_codex) == {"conversa principal", "Bacon"}
             and do_codex["conversa principal"]["papel"] == "atlas", json.dumps(do_codex))
        filho = do_codex.get("Bacon", {})
        caso("o Codex: o agente nascido de cópia conta só o que é dele (modelo e carga), e a linha pela metade não perde a conversa",
             filho.get("modelo") == "gpt-do-filho" and filho.get("carga_ao_nascer") == 3000 and filho.get("saida") == 70 and filho.get("entrada") == 2000, json.dumps(filho))
        juntos = medidas.agentes(raiz)
        caso("as duas portas somam na mesma medida, e o Codex sai sem preço", juntos.get("programas") == ["claude-code", "codex"]
             and juntos["por_papel"]["cronos"]["sem_preco"] is True, json.dumps(juntos.get("por_papel", {}).get("cronos")))
        cache = ganchos / "vivos" / "vigia" / "medidas-codex.json"
        caso("o que já foi lido do Codex fica guardado, e a releitura usa o guardado", cache.is_file() and len(medidas.conversas_do_codex(raiz)) == 2)

        os.environ["DELTA11_SEM_VIGIA"] = "1"
        antes = list(instalar.avisos)
        instalar.ligar_o_vigia_de_fora(raiz, "claude-code")
        caso("com DELTA11_SEM_VIGIA, o instalador não liga nada", instalar.avisos == antes, repr(instalar.avisos))

    if FALHAS:
        print(f"FALHOU — {len(FALHAS)} caso(s):")
        print("\n".join("  - " + f for f in FALHAS))
        return 1
    print("OK — o vigia de fora, o painel (com o gasto e o peso) e as medidas passaram em todos os casos.")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
