#!/usr/bin/env python3
"""Pulso do vigia de fora da conversa (ganchos/vigia-de-fora.py), das medidas (ganchos/medidas.py) e do lançador que o sistema roda.

Com uma cópia dos ganchos numa pasta temporária, um produto de mentira e um aviso de mentira no lugar da notificação, prova que:
a queda com a conversa fechada avisa uma vez e só uma; o time esperando o dono avisa; um time em ordem não avisa; a página de
estado é escrita com o que pede o dono, o caminho e as medidas; o sinal de vida é gravado e o aviso de abertura diz quando ele
para; o lançador, com a pasta do produto apagada, apaga a própria ficha e o registro; as medidas contam cada resposta uma vez,
a carga ao nascer e o gasto pelo preço de tabela; o painel do dono sai do quadro nos três arquivos que ele lê (a camada aberta, a
transmissão, cada estado de tarefa, a espera do dono, a gravação atômica) e abre no fato novo e ao começar a conversa, uma vez a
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
        pagina = raiz / ".delta-11" / "estado.html"
        texto = pagina.read_text(encoding="utf-8") if pagina.is_file() else ""
        caso("a página de estado é escrita, com o caminho e quanto falta", "1 de 7 camadas seladas" in texto and "2. Regras</b>: aberta agora" in texto, texto[:400])
        caso("a página diz quem trabalha", "camada-2: back-1" in texto, texto[:600])
        caso("a página traz o peso do processo e do produto", "palavras do produto: 4" in texto, texto[-900:])
        sinal = ganchos / "vivos" / "vigia" / "sinal.json"
        caso("o sinal de vida é gravado", sinal.is_file() and json.loads(sinal.read_text(encoding="utf-8")).get("quando", 0) > 0)

        reg.gravar("cronos-caido.json", {"agente": "cronos-caido", "quadro": "camada-2", "trabalhando": True, "pid": pid_morto(),
                                         "motor": "claude-code", "sessao": "s1", "mudou": time.time(), "inicio_da_vez": time.time()})
        codigo, saida = rodar()
        caso("a conversa fechou com o CRONOS trabalhando: avisa o dono", len(falso.avisos) == 1 and "fechou com o CRONOS de camada-2" in falso.avisos[0], repr(falso.avisos))
        caso("e abre a página", falso.abertas == [str(pagina)], repr(falso.abertas))
        caso("a página mostra a queda no que pede o dono", "fechou com o CRONOS de camada-2" in pagina.read_text(encoding="utf-8"))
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
        caso("o aviso de abertura aponta a página", any("estado.html" in f for f in frases), repr(frases))
        dado = json.loads(sinal.read_text(encoding="utf-8"))
        dado["quando"] = time.time() - 3600
        sinal.write_text(json.dumps(dado), encoding="utf-8")
        historico = ganchos / "vivos" / "sono" / "historico.json"
        historico.unlink(missing_ok=True)
        frases = situacao.vigia_de_fora(raiz, mapa)
        caso("o vigia que parou de dar sinal é dito ao ATLAS (Sinal de vida)", any("parou de dar sinal" in f for f in frases), repr(frases))

        # O painel do dono (o "Centro de comando" do v6): o vigia traduz o quadro para os três arquivos que ele lê.
        caso("produto sem o painel instalado: o vigia não cria a pasta do painel", not (raiz / ".delta-11" / "painel").exists())
        pasta_do_painel = raiz / ".delta-11" / "painel"
        pasta_do_painel.mkdir(parents=True)
        shutil.copy2(MOTOR / "painel" / "painel.html", pasta_do_painel / "painel.html")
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

        def ler_js(nome: str, variavel: str):
            texto = (pasta_do_painel / nome).read_text(encoding="utf-8")
            corpo = texto.split(f"window.{variavel} = ", 1)[1].rsplit(";", 1)[0]
            return json.loads(corpo)

        rodar()
        try:
            kanban, pulsos, monitor = ler_js("kanban-data.js", "KANBAN_DATA"), ler_js("pulsos-data.js", "D11_PULSOS"), ler_js("monitor-data.js", "D11_MONITOR")
        except (OSError, IndexError, ValueError) as falha:
            kanban, pulsos, monitor = {}, {}, {}
            caso("os três arquivos do painel saem no formato que o painel lê (window.X = {...};)", False, repr(falha))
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
        caso("o painel lê os mesmos nomes de papel que o motor grava", all(f"'{p.upper()}'" in (pasta_do_painel / "painel.html").read_text(encoding="utf-8")
                                                                            for p in vigia.painel.PAPEIS))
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
        caso("no fato novo, o vigia abre o painel (e não a página de estado)", falso.abertas[antes:] == [str(pasta_do_painel / "painel.html")], repr(falso.abertas[antes:]))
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
    print("OK — o vigia de fora, o painel, a página de estado e as medidas passaram em todos os casos.")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
