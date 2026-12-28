#!/usr/bin/env python3
"""Pulso dos defeitos do próprio Delta-11 (ganchos/defeitos_do_delta_11.py): com um produto de mentira numa pasta temporária e um `gh` de
mentira que grava o que recebeu, prova que a pergunta ao dono sai uma vez por dia e só com defeito novo, que o `segurar` prende uma vez e
nunca duas seguidas, que o `aviso` só fala na hora, que cada uma das quatro respostas faz o que deve, que o pedido igual já aberto recebe
um comentário em vez de um pedido novo, que a limpeza tira caminho, nome do produto, e-mail e segredo, e que sem o `gh` o endereço do
navegador sai montado. Não usa a internet, não abre navegador e não chama o GitHub.

Uso: python3 -I -B 03-motor/ferramentas/testar-defeitos-do-delta-11.py
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

MOTOR = Path(__file__).resolve().parent.parent
PROGRAMA = MOTOR / "ganchos" / "defeitos_do_delta_11.py"
especificacao = importlib.util.spec_from_file_location("defeitos_do_delta_11", PROGRAMA)
defeitos = importlib.util.module_from_spec(especificacao)
especificacao.loader.exec_module(defeitos)

FALHAS: list[str] = []
HOJE = "2026-12-12"
AMANHA = "2026-12-13"
NOME_DO_PRODUTO = "loja-da-maria-xyz"

# O gh de mentira: grava cada chamada (uma por linha, em JSON) e responde como o de verdade.
GH_FALSO = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["GH_LOG"], "a", encoding="utf-8") as f:
    f.write(json.dumps(args, ensure_ascii=False) + "\n")
if args[:2] == ["auth", "status"]:
    sys.exit(1 if os.environ.get("GH_SEM_LOGIN") else 0)
if args[:2] == ["issue", "list"]:
    print(os.environ.get("GH_LISTA", "[]"))
    sys.exit(0)
if args[:2] == ["issue", "create"]:
    if "--label" in args and os.environ.get("GH_ETIQUETA_FALHA"):
        print("could not add label: 'vindo-do-delta-11' not found", file=sys.stderr)
        sys.exit(1)
    n = 0
    for linha in open(os.environ["GH_LOG"], encoding="utf-8"):
        if json.loads(linha)[:2] == ["issue", "create"]:
            n += 1
    print("https://github.com/Hackerdomarketing/Formacao-delta-11/issues/" + str(100 + n))
    sys.exit(0)
if args[:2] == ["issue", "comment"]:
    print("https://github.com/Hackerdomarketing/Formacao-delta-11/issues/" + args[2] + "#issuecomment-1")
    sys.exit(0)
sys.exit(1)
'''


def caso(nome: str, condicao: bool, detalhe: str = "") -> None:
    if not condicao:
        FALHAS.append(f"{nome}: {detalhe}")


class Ambiente:
    """Um produto de mentira, com o gh de mentira ao lado."""

    def __init__(self, base: Path, nome: str = NOME_DO_PRODUTO):
        self.base = base
        self.raiz = base / nome
        (self.raiz / ".delta-11" / "motor").mkdir(parents=True)
        self.registro = base / f"gh-{nome}.log"
        self.gh = base / "gh-falso.py"
        if not self.gh.exists():
            self.gh.write_text(GH_FALSO, encoding="utf-8")
        self.env_extra: dict[str, str] = {}

    @property
    def pasta(self) -> Path:
        return self.raiz / ".delta-11" / "registro" / "defeitos-do-delta-11"

    def versao(self, texto: str = '{"delta11": "v7", "motor_commit": "abc1234"}') -> None:
        (self.raiz / ".delta-11" / "motor" / "VERSAO").write_text(texto, encoding="utf-8")

    def defeito(self, nome: str, titulo: str, aconteceu: str = "O motor recusou 3 entregas seguidas.", prova: str = "57 entregas, 47 recusadas",
                extra: str = "") -> Path:
        self.pasta.mkdir(parents=True, exist_ok=True)
        arquivo = self.pasta / f"{HOJE}-{nome}.md"
        arquivo.write_text(f"Título: {titulo}\nParte: motor\nO que aconteceu: {aconteceu}\nO que prova: {prova}\n{extra}", encoding="utf-8")
        return arquivo

    def situacao(self, arquivo: Path) -> str:
        for linha in arquivo.read_text(encoding="utf-8").splitlines():
            if linha.startswith("Situação:"):
                return linha.split(":", 1)[1].strip()
        return ""

    def chamadas(self) -> list[list[str]]:
        if not self.registro.exists():
            return []
        return [json.loads(l) for l in self.registro.read_text(encoding="utf-8").splitlines() if l.strip()]

    def rodar(self, *argumentos: str, entrada: str = "", hoje: str = HOJE, sem_gh: bool = False, **env: str) -> tuple[int, str, str]:
        ambiente = {**os.environ, "DELTA11_HOJE": hoje, "DELTA11_SEM_NAVEGADOR": "1", "GH_LOG": str(self.registro)}
        for velha in ("GH_SEM_LOGIN", "GH_LISTA", "GH_ETIQUETA_FALHA", "CLAUDE_PROJECT_DIR"):
            ambiente.pop(velha, None)
        ambiente["DELTA11_GH"] = f"{sys.executable} {self.base / 'nao-existe-gh'}" if sem_gh else f"{sys.executable} {self.gh}"
        ambiente.update(self.env_extra)
        ambiente.update(env)
        feito = subprocess.run([sys.executable, "-I", "-B", str(PROGRAMA), "--raiz", str(self.raiz), *argumentos], input=entrada, capture_output=True,
                               text=True, encoding="utf-8", env=ambiente, timeout=120)
        return feito.returncode, feito.stdout, feito.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as temporaria:
        base = Path(temporaria)

        # --- sem pasta e sem pendentes
        a = Ambiente(base, "vazio")
        codigo, saida, _ = a.rodar("hora-de-perguntar")
        caso("sem a pasta dos defeitos, hora-de-perguntar sai 1 e não imprime nada", codigo == 1 and saida == "", f"{codigo} {saida!r}")
        codigo, saida, _ = a.rodar("pendentes")
        caso("sem a pasta, pendentes sai 0 e conta zero", codigo == 0 and "Pendentes: 0" in saida, f"{codigo} {saida!r}")
        a.pasta.mkdir(parents=True)
        codigo, _, _ = a.rodar("hora-de-perguntar")
        caso("a pasta existe mas vazia: sai 1", codigo == 1, str(codigo))
        (a.pasta / "2026-12-12-ja-resolvido.md").write_text("Título: antigo\nParte: regra\nSituação: o dono disse não\n", encoding="utf-8")
        codigo, saida, _ = a.rodar("hora-de-perguntar")
        caso("só defeito já resolvido: sai 1", codigo == 1 and saida == "", f"{codigo} {saida!r}")
        codigo, saida, _ = a.rodar("aviso", entrada="")
        caso("sem pendentes o aviso não imprime nada e sai 0", codigo == 0 and saida == "", f"{codigo} {saida!r}")

        # --- com um pendente: pergunta, uma vez por dia
        p = Ambiente(base, "um-pendente")
        d1 = p.defeito("recusas", "A trava recusa entregas boas")
        p.defeito("tempo", "O vigia dispara cedo demais")
        codigo, saida, _ = p.rodar("pendentes")
        caso("pendentes lista os títulos e a contagem", codigo == 0 and "A trava recusa entregas boas" in saida and "O vigia dispara cedo demais" in saida
             and "Pendentes: 2" in saida, saida)
        codigo, saida, _ = p.rodar("hora-de-perguntar")
        caso("com pendente, hora-de-perguntar sai 0 e traz a lista e as 4 respostas",
             codigo == 0 and "2 problemas" in saida and "A trava recusa entregas boas" in saida
             and all(palavra in saida for palavra in ("Sim", "Não", "Sempre sim", "Nunca")), saida)
        caso("a pergunta traz o texto exato de cada pedido (o dono lê antes do sim), diz que o repositório oficial é público e que nada dele sai",
             "O motor recusou 3 entregas seguidas." in saida and "57 entregas, 47 recusadas" in saida and "**Parte do Delta-11:** motor" in saida
             and "repositório oficial do Delta-11" in saida and "público" in saida and "sem o nome do seu produto" in saida, saida)
        caso("só mostrar a pergunta não marca nada: quem marca é a ordem dada ao ATLAS", p.situacao(d1) == "" and not (p.pasta / "escolha.txt").exists(), p.situacao(d1))
        codigo, _, _ = p.rodar("perguntado")
        escolha = (p.pasta / "escolha.txt").read_text(encoding="utf-8") if (p.pasta / "escolha.txt").exists() else ""
        caso("perguntado grava a última pergunta de hoje", codigo == 0 and f"Última pergunta: {HOJE}" in escolha and "Escolha: perguntar" in escolha, escolha)
        caso("e marca cada defeito mostrado como perguntado hoje (a resposta do dono vale só para eles)", p.situacao(d1) == f"perguntado {HOJE}", p.situacao(d1))
        codigo, saida, _ = p.rodar("hora-de-perguntar")
        caso("depois de perguntado hoje, sai 1 (uma vez por dia)", codigo == 1 and saida == "", f"{codigo} {saida!r}")
        codigo, saida, _ = p.rodar("hora-de-perguntar", hoje=AMANHA)
        caso("no dia seguinte, sem defeito novo, não pergunta de novo (só defeito novo faz a pergunta acontecer)", codigo == 1 and saida == "", f"{codigo} {saida!r}")
        caso("o defeito perguntado e sem resposta continua na fila", "Pendentes: 2" in p.rodar("pendentes")[1])
        p.defeito("terceiro", "Um defeito que chegou depois")
        codigo, saida, _ = p.rodar("hora-de-perguntar", hoje=AMANHA)
        caso("com um defeito novo no dia seguinte, a pergunta volta e traz os três juntos",
             codigo == 0 and "3 problemas" in saida and "Um defeito que chegou depois" in saida and "A trava recusa entregas boas" in saida, f"{codigo} {saida[:200]!r}")

        # --- a resposta vale só para o que o dono viu na pergunta
        c = Ambiente(base, "corrida")
        c.versao()
        visto = c.defeito("visto", "Defeito que o dono viu")
        c.rodar("aviso", entrada=json.dumps({"hook_event_name": "UserPromptSubmit"}))
        depois = c.defeito("depois", "Defeito anotado depois da pergunta")
        c.rodar("resposta", "nao")
        caso("o não do dono não alcança o defeito anotado depois da pergunta", c.situacao(visto) == "o dono disse não" and c.situacao(depois) == "",
             f"{c.situacao(visto)!r} {c.situacao(depois)!r}")
        c2 = Ambiente(base, "corrida-do-sim")
        c2.versao()
        visto = c2.defeito("visto", "Defeito que o dono viu")
        c2.rodar("segurar", entrada=json.dumps({"stop_hook_active": False, "hook_event_name": "Stop"}))
        depois = c2.defeito("depois", "Defeito anotado depois da pergunta")
        c2.rodar("resposta", "sim")
        criacoes = [x for x in c2.chamadas() if x[:2] == ["issue", "create"]]
        caso("o sim do dono envia só o que ele leu: o defeito anotado depois espera a pergunta seguinte",
             len(criacoes) == 1 and c2.situacao(visto).startswith("enviado https://") and c2.situacao(depois) == "", f"{criacoes} {c2.situacao(depois)!r}")
        sem_pergunta = Ambiente(base, "sem-pergunta")
        d_sp0 = sem_pergunta.defeito("um", "Defeito que ninguém perguntou")
        sem_pergunta.rodar("resposta", "sim")
        caso("resposta sim sem pergunta feita não envia nada", not sem_pergunta.chamadas() and sem_pergunta.situacao(d_sp0) == "", str(sem_pergunta.chamadas()))

        # --- o que não é um defeito anotado não vira pergunta
        m = Ambiente(base, "malformado")
        m.pasta.mkdir(parents=True)
        (m.pasta / "vazio.md").write_text("", encoding="utf-8")
        (m.pasta / "binario.md").write_bytes(bytes(range(256)) * 20)
        (m.pasta / "so-titulo.md").write_text("Título: sem dizer o que aconteceu\n", encoding="utf-8")
        codigo, saida, _ = m.rodar("hora-de-perguntar")
        caso("arquivo vazio, binário ou sem `O que aconteceu` não vira pergunta ao dono", codigo == 1 and saida == "", f"{codigo} {saida[:200]!r}")
        frase_solta = m.defeito("frase", "Defeito com a palavra situação no meio", aconteceu="A linha do agente dizia.\nSituação: trabalhando para sempre")
        caso("uma `Situação:` qualquer no meio da narrativa não tira o defeito da fila", "Pendentes: 1" in m.rodar("pendentes")[1], m.rodar("pendentes")[1])
        longo = Ambiente(base, "longo")
        longo.defeito("longo", "Defeito com texto enorme", aconteceu="a" * 300000)
        import time as _relogio
        comeco = _relogio.time()
        codigo, saida, _ = longo.rodar("previa")
        caso("um texto enorme sem espaços não deixa a limpeza parada (cada campo é cortado antes)", codigo == 0 and _relogio.time() - comeco < 20 and len(saida) < 20000,
             f"{_relogio.time() - comeco:.1f}s {len(saida)}")

        # --- segurar
        s = Ambiente(base, "fim-de-resposta")
        s.defeito("um", "Defeito para segurar")
        codigo, saida, _ = s.rodar("segurar", entrada=json.dumps({"stop_hook_active": True}))
        caso("segurar com stop_hook_active não imprime nada, sai 0 e não grava a pergunta", codigo == 0 and saida == "" and not (s.pasta / "escolha.txt").exists(),
             f"{codigo} {saida!r}")
        codigo, saida, _ = s.rodar("segurar", entrada=json.dumps({"stop_hook_active": False, "hook_event_name": "Stop"}))
        try:
            bloqueio = json.loads(saida)
        except ValueError:
            bloqueio = {}
        caso("segurar prende uma vez, com o motivo", codigo == 0 and bloqueio.get("decision") == "block" and "Defeito para segurar" in bloqueio.get("reason", "")
             and "resposta" in bloqueio.get("reason", ""), saida)
        codigo, saida, _ = s.rodar("segurar", entrada=json.dumps({"stop_hook_active": False}))
        caso("segurar não prende de novo no mesmo dia", codigo == 0 and saida == "", f"{codigo} {saida!r}")
        codigo, saida, _ = s.rodar("segurar", entrada=json.dumps({"stop_hook_active": False}), hoje=AMANHA)
        caso("no dia seguinte, sem defeito novo, segurar não prende", codigo == 0 and saida == "", saida)
        s.defeito("dois", "Outro defeito para segurar")
        codigo, saida, _ = s.rodar("segurar", entrada=json.dumps({"stop_hook_active": False}), hoje=AMANHA)
        caso("com defeito novo no dia seguinte, segurar prende de novo, com os dois", '"block"' in saida and "Outro defeito para segurar" in saida
             and "Defeito para segurar" in saida, saida)
        codigo, saida, _ = s.rodar("segurar", entrada="isto não é json", hoje="2026-12-20")
        caso("segurar com a entrada quebrada não trava (sai 0)", codigo == 0, f"{codigo} {saida!r}")

        # --- aviso
        v = Ambiente(base, "aviso")
        v.defeito("um", "Defeito para avisar")
        codigo, saida, _ = v.rodar("aviso", entrada=json.dumps({"hook_event_name": "SessionStart", "source": "startup"}))
        try:
            aviso = json.loads(saida)
        except ValueError:
            aviso = {}
        saida_do_gancho = aviso.get("hookSpecificOutput", {})
        caso("aviso imprime JSON válido com o nome do evento que veio", codigo == 0 and saida_do_gancho.get("hookEventName") == "SessionStart"
             and "Defeito para avisar" in saida_do_gancho.get("additionalContext", "") and "resposta sim" in saida_do_gancho.get("additionalContext", "")
             and "O motor recusou 3 entregas seguidas." in saida_do_gancho.get("additionalContext", ""), saida)
        codigo, saida, _ = v.rodar("aviso", entrada="{}")
        caso("dada a ordem ao ATLAS, o aviso se cala no mesmo dia (não repete a cada mensagem do dono)", codigo == 0 and saida == "", f"{codigo} {saida!r}")
        codigo, saida, _ = v.rodar("segurar", entrada=json.dumps({"stop_hook_active": False, "hook_event_name": "Stop"}))
        caso("e o fim de resposta não prende o ATLAS que já recebeu a ordem hoje (a pergunta não sai em dobro)", codigo == 0 and saida == "", f"{codigo} {saida!r}")
        v2 = Ambiente(base, "aviso-vazio")
        v2.defeito("um", "Defeito para avisar sem entrada")
        codigo, saida, _ = v2.rodar("aviso", entrada="")
        caso("aviso com entrada vazia usa UserPromptSubmit", codigo == 0 and json.loads(saida or "{}").get("hookSpecificOutput", {}).get("hookEventName") == "UserPromptSubmit", saida)

        # --- resposta nao
        n = Ambiente(base, "nao")
        d_nao = n.defeito("um", "Defeito dispensado")
        n.rodar("perguntado")
        codigo, _, _ = n.rodar("resposta", "nao")
        codigo2, saida2, _ = n.rodar("pendentes")
        caso("resposta nao marca o dono disse não, grava a pergunta e não chama o gh",
             codigo == 0 and n.situacao(d_nao) == "o dono disse não" and "Pendentes: 0" in saida2 and not n.chamadas()
             and f"Última pergunta: {HOJE}" in (n.pasta / "escolha.txt").read_text(encoding="utf-8"), f"{n.situacao(d_nao)!r} {n.chamadas()}")

        # --- resposta nunca
        u = Ambiente(base, "nunca")
        d_nunca = u.defeito("um", "Defeito para nunca")
        u.rodar("resposta", "nunca")
        caso("resposta nunca grava nunca e marca o defeito", u.situacao(d_nunca) == "não enviado (o dono escolheu nunca)"
             and "Escolha: nunca" in (u.pasta / "escolha.txt").read_text(encoding="utf-8") and not u.chamadas(), u.situacao(d_nunca))
        novo = u.defeito("dois", "Defeito que chegou depois do nunca")
        codigo, saida, _ = u.rodar("hora-de-perguntar", hoje=AMANHA)
        caso("com a escolha nunca, não pergunta mais, mesmo com defeito novo", codigo == 1 and saida == "" and u.situacao(novo) == "não enviado (o dono escolheu nunca)",
             f"{codigo} {saida!r} {u.situacao(novo)!r}")

        # --- resposta sim, com o gh de mentira
        e = Ambiente(base, "envio")
        e.versao()
        d_sim = e.defeito("um", "A trava recusa entregas boas", extra="Arquivo do Delta-11: v7/03-motor/ganchos/trava.py\n")
        e.rodar("perguntado")
        codigo, saida, _ = e.rodar("resposta", "sim")
        chamadas = e.chamadas()
        criacoes = [c for c in chamadas if c[:2] == ["issue", "create"]]
        caso("resposta sim com gh cria um pedido, com título, repositório e etiqueta",
             codigo == 0 and len(criacoes) == 1 and criacoes[0][criacoes[0].index("-R") + 1] == defeitos.REPOSITORIO_OFICIAL
             and criacoes[0][criacoes[0].index("--title") + 1] == "[Delta-11 v7 abc1234] A trava recusa entregas boas"
             and criacoes[0][criacoes[0].index("--label") + 1] == "vindo-do-delta-11", str(chamadas))
        corpo = criacoes[0][criacoes[0].index("--body") + 1] if criacoes else ""
        caso("o corpo traz parte, o que aconteceu, o que prova, arquivo, versão e sistema",
             all(t in corpo for t in ("motor", "3 entregas seguidas", "57 entregas, 47 recusadas", "v7/03-motor/ganchos/trava.py", "v7 abc1234",
                                      defeitos.nome_do_sistema())), corpo)
        caso("marca enviado com o endereço que o gh devolveu", e.situacao(d_sim) == f"enviado https://github.com/{defeitos.REPOSITORIO_OFICIAL}/issues/101", e.situacao(d_sim))
        caso("a busca de pedido igual usou o título, nos abertos e nos fechados", any(c[:2] == ["issue", "list"] and "--state" in c and "all" in c
                                                                          and any("in:title" in x for x in c) for c in chamadas), str(chamadas))
        caso("nenhum navegador foi aberto e nada sobrou pendente", "Pendentes: 0" in e.rodar("pendentes")[1])

        # --- a etiqueta não existe no repositório: tenta de novo sem ela
        et = Ambiente(base, "etiqueta")
        et.versao()
        d_et = et.defeito("um", "Defeito com a etiqueta faltando")
        et.rodar("perguntado")
        et.rodar("resposta", "sim", GH_ETIQUETA_FALHA="1")
        criacoes = [c for c in et.chamadas() if c[:2] == ["issue", "create"]]
        caso("falha por causa da etiqueta: tenta de novo sem --label e marca enviado", len(criacoes) == 2 and "--label" in criacoes[0] and "--label" not in criacoes[1]
             and et.situacao(d_et).startswith("enviado https://"), f"{criacoes} {et.situacao(d_et)!r}")

        # --- pedido igual já aberto: comenta em vez de criar
        r = Ambiente(base, "repetido")
        r.versao()
        d_rep = r.defeito("um", "A trava recusa entregas boas")
        lista_aberta = json.dumps([{"number": 7, "title": "[Delta-11 v7 0000000] A trava recusa entregas boas"}, {"number": 8, "title": "Outro assunto"}])
        r.rodar("perguntado")
        r.rodar("resposta", "sim", GH_LISTA=lista_aberta)
        chamadas = r.chamadas()
        comentarios = [c for c in chamadas if c[:2] == ["issue", "comment"]]
        caso("pedido igual aberto: comenta no número dele e não cria outro",
             len(comentarios) == 1 and comentarios[0][2] == "7" and not any(c[:2] == ["issue", "create"] for c in chamadas)
             and "Aconteceu de novo: versão v7 abc1234" in comentarios[0][comentarios[0].index("--body") + 1]
             and f"sistema {defeitos.nome_do_sistema()}" in comentarios[0][comentarios[0].index("--body") + 1]
             and r.situacao(d_rep) == f"enviado https://github.com/{defeitos.REPOSITORIO_OFICIAL}/issues/7", f"{chamadas} {r.situacao(d_rep)!r}")

        # --- pedido igual já fechado (issue #3): a anotação de até o dia em que ele fechou é prova antiga e vira comentário nele
        fc = Ambiente(base, "fechado-antes")
        fc.versao()
        d_fc = fc.defeito("um", "A esteira foi cortada")
        lista_fechada = json.dumps([{"number": 1, "title": "[Delta-11 v7 0000000] A esteira foi cortada", "state": "CLOSED", "closedAt": f"{HOJE}T09:24:16Z"}])
        fc.rodar("perguntado")
        _, saida_fc, _ = fc.rodar("resposta", "sim", GH_LISTA=lista_fechada)
        chamadas = fc.chamadas()
        comentarios = [c for c in chamadas if c[:2] == ["issue", "comment"]]
        caso("pedido igual fechado depois da anotação: comenta no fechado, não cria outro e diz ao ATLAS que já foi corrigido",
             len(comentarios) == 1 and comentarios[0][2] == "1" and not any(c[:2] == ["issue", "create"] for c in chamadas)
             and f"anotado em {HOJE}" in comentarios[0][comentarios[0].index("--body") + 1] and "Já corrigido" in saida_fc
             and fc.situacao(d_fc) == f"enviado https://github.com/{defeitos.REPOSITORIO_OFICIAL}/issues/1", f"{chamadas} {saida_fc!r}")

        # --- pedido igual fechado antes da anotação: o defeito voltou, e o pedido novo aponta o antigo
        vt = Ambiente(base, "voltou")
        vt.versao()
        vt.defeito("um", "A esteira foi cortada")
        lista_antiga = json.dumps([{"number": 1, "title": "[Delta-11 v7 0000000] A esteira foi cortada", "state": "CLOSED", "closedAt": "2026-12-10T09:24:16Z"},
                                   {"number": 9, "title": "A esteira foi cortada de outro jeito", "state": "OPEN", "closedAt": None}])
        vt.rodar("perguntado")
        vt.rodar("resposta", "sim", GH_LISTA=lista_antiga)
        criacoes = [c for c in vt.chamadas() if c[:2] == ["issue", "create"]]
        caso("pedido igual fechado antes da anotação: cria um novo que diz que voltou e aponta o #1; o título só parecido não conta",
             len(criacoes) == 1 and not any(c[:2] == ["issue", "comment"] for c in vt.chamadas())
             and "Voltou depois da correção:** igual ao #1, fechado em 2026-12-10" in criacoes[0][criacoes[0].index("--body") + 1], str(vt.chamadas()))

        # --- o pedido diz quando o defeito foi anotado, se não foi hoje (a versão é a do envio)
        an = Ambiente(base, "data-velha")
        an.versao()
        an.pasta.mkdir(parents=True)
        (an.pasta / "2026-12-10-velho.md").write_text("Título: Defeito anotado antes\nParte: motor\nO que aconteceu: caiu\nO que prova: 1 de 1\n", encoding="utf-8")
        an.rodar("perguntado")
        an.rodar("resposta", "sim")
        criacoes = [c for c in an.chamadas() if c[:2] == ["issue", "create"]]
        caso("o corpo traz o dia em que o defeito foi anotado, quando não é hoje",
             len(criacoes) == 1 and "**Anotado em:** 2026-12-10" in criacoes[0][criacoes[0].index("--body") + 1], str(criacoes))
        caso("o defeito anotado hoje não repete a data", "Anotado em" not in corpo, corpo)

        # --- a limpeza do que sai
        l = Ambiente(base, NOME_DO_PRODUTO)
        l.versao()
        chave = "ghp_" + "A1b2C3d4" * 5  # em pedaços: escrita inteira, a varredura de segredos da publicação a tomaria por chave de verdade
        aws = "AKIA" + "ABCDEFGH" + "12345678"
        raiz_real = str(l.raiz.resolve())
        (l.raiz / ".delta-11" / "nome-do-produto.txt").write_text("Vendedor Veloz\n", encoding="utf-8")
        (l.raiz / ".delta-11" / "luz.md").write_text("# Luz do produto: Funil Turbinado — vender mais\n", encoding="utf-8")
        ficha = "eyJ" + "hbGciOiJIUzI1NiJ9" + "." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0" + "." + "abcDEF123456"
        sujo = (f"Falhou em {l.raiz}/src/a.py e em {raiz_real}/src/b.py, no /Users/maria/clientes/AcmeCorp/c.py, em /home/joao/trabalho/d.py, "
                f"em C:\\Users\\Maria Souza\\Documents\\e.py e em c:\\users\\pedro\\f.py. A trava de {l.raiz}/.claude/hooks/delta-11/trava.py barrou. "
                f"O produto {NOME_DO_PRODUTO}, que o painel chama de Vendedor Veloz e a Luz de Funil Turbinado, e o e-mail maria.souza@exemplo.com.br "
                f"apareceram, com a chave {chave}, a {aws}, a ficha {ficha} e o cabeçalho Bearer abcdefghijklmnop1234567890.")
        d_limpo = l.defeito("sujo", f"Título com {NOME_DO_PRODUTO} e maria@exemplo.com.br", aconteceu=sujo, prova=f"{chave} aparece 2 vezes")
        l.rodar("perguntado")
        l.rodar("resposta", "sim")
        criacoes = [c for c in l.chamadas() if c[:2] == ["issue", "create"]]
        enviado = json.dumps(criacoes[0]) if criacoes else ""
        corpo = criacoes[0][criacoes[0].index("--body") + 1] if criacoes else ""
        titulo = criacoes[0][criacoes[0].index("--title") + 1] if criacoes else ""
        vazou = [t for t in (chave, aws, "maria", "Maria", "joao", NOME_DO_PRODUTO, "exemplo.com.br", "Souza", str(l.base), "AcmeCorp", "clientes", "pedro",
                             "Vendedor Veloz", "Funil Turbinado", ficha, "abcdefghijklmnop1234567890", "src/a.py", "trabalho") if t in enviado]
        caso("a limpeza tirou caminhos, nome do produto, e-mail e chaves de tudo o que saiu", len(criacoes) == 1 and not vazou, f"vazou {vazou}: {enviado}")
        caso("no lugar entraram as marcas combinadas", all(m in corpo for m in ("<pasta>", "<e-mail>", "<segredo tirado>")) and "<produto>" in (corpo + titulo)
             and "<pasta>/…" in corpo and "<pasta>/.claude/hooks/delta-11/trava.py" in corpo, corpo)
        caso("o arquivo do defeito continua como o agente escreveu (a limpeza é só do que sai)", chave in d_limpo.read_text(encoding="utf-8"))

        # --- a prévia mostra o texto limpo e não envia nem muda nada
        codigo, saida, _ = l.rodar("previa")
        caso("previa não chama o gh", codigo == 0 and len([c for c in l.chamadas() if c[:2] == ["issue", "create"]]) == 1)

        # --- resposta sempre: grava, envia, e depois manda enviar sem perguntar
        w = Ambiente(base, "sempre")
        w.versao()
        d_s1 = w.defeito("um", "Primeiro defeito")
        codigo, saida, _ = w.rodar("resposta", "sempre")
        caso("resposta sempre grava a escolha e envia o que estava pendente", codigo == 0 and "Escolha: sempre" in (w.pasta / "escolha.txt").read_text(encoding="utf-8")
             and w.situacao(d_s1).startswith("enviado https://"), f"{w.situacao(d_s1)!r}")
        codigo, saida, _ = w.rodar("hora-de-perguntar")
        caso("com tudo enviado, nem sob o sempre há o que fazer", codigo == 1 and saida == "", f"{codigo} {saida!r}")
        w.defeito("dois", "Segundo defeito")
        codigo, saida, _ = w.rodar("hora-de-perguntar")
        caso("sempre + defeito novo: manda enviar sem perguntar (sem a pergunta ao dono)",
             codigo == 0 and "Envie sem perguntar" in saida and "resposta sim" in saida and "Posso avisar" not in saida, f"{codigo} {saida!r}")
        codigo, saida, _ = w.rodar("aviso", entrada='{"hook_event_name": "UserPromptSubmit"}')
        caso("sempre + defeito novo: o aviso manda o ATLAS enviar sem perguntar", "resposta sim" in saida and "sem perguntar" in saida, saida)
        codigo, saida, _ = w.rodar("resposta", "sim")
        criacoes = [c for c in w.chamadas() if c[:2] == ["issue", "create"]]
        codigo2, _, _ = w.rodar("hora-de-perguntar")
        caso("o ATLAS roda resposta sim sob o sempre: envia sozinho e encerra o assunto", codigo == 0 and len(criacoes) == 2 and codigo2 == 1, f"{len(criacoes)} {codigo2}")

        # --- sem o gh: o endereço do navegador
        b = Ambiente(base, "sem-gh")
        d_b = b.defeito("um", "Defeito sem o gh", aconteceu="Muito texto. " * 2000, prova="12 vezes em 3 dias")
        b.rodar("perguntado")
        codigo, saida, _ = b.rodar("resposta", "sim", sem_gh=True)
        enderecos = [l for l in saida.splitlines() if l.startswith("https://github.com/")]
        endereco = enderecos[0] if enderecos else ""
        partes = urllib.parse.urlparse(endereco)
        consulta = urllib.parse.parse_qs(partes.query)
        caso("sem o gh, imprime o endereço da página de novo pedido, com título, corpo e etiqueta",
             codigo == 0 and partes.path == f"/{defeitos.REPOSITORIO_OFICIAL}/issues/new" and consulta.get("labels") == ["vindo-do-delta-11"]
             and consulta.get("title", [""])[0].startswith("[Delta-11 versão desconhecida] Defeito sem o gh") and "Parte do Delta-11" in consulta.get("body", [""])[0],
             saida[:500])
        caso("o endereço cabe em cerca de 7000 letras, mesmo com o texto enorme", 0 < len(endereco) <= 7000, str(len(endereco)))
        caso("marca aberto no navegador com a data", b.situacao(d_b) == f"aberto no navegador {HOJE}", b.situacao(d_b))
        caso("sem o gh, nenhuma chamada ao gh foi gravada", not b.chamadas())

        # --- sem o gh e sem navegador: o dono recebe o texto e o endereço, e o programa não diz que abriu
        sn = Ambiente(base, "sem-navegador")
        d_sn = sn.defeito("um", "Defeito num computador sem navegador")
        sn.rodar("perguntado")
        codigo, saida, _ = sn.rodar("resposta", "sim", sem_gh=True, DELTA11_SEM_NAVEGADOR="falha")
        caso("sem navegador: mostra o texto e o endereço para o dono copiar, e não marca como aberto",
             codigo == 0 and "Não consegui abrir o navegador" in saida and "**O que aconteceu:**" in saida and "issues/new?" in saida
             and sn.situacao(d_sn) == f"endereço mostrado ao dono {HOJE}", f"{sn.situacao(d_sn)!r} {saida[:300]}")

        # --- gh sem login conta como sem gh
        sl = Ambiente(base, "sem-login")
        d_sl = sl.defeito("um", "Defeito com o gh sem login")
        sl.rodar("perguntado")
        sl.rodar("resposta", "sim", GH_SEM_LOGIN="1")
        caso("gh sem login: só confere o login e cai no navegador",
             all(c[:2] == ["auth", "status"] for c in sl.chamadas()) and sl.situacao(d_sl).startswith("aberto no navegador"), f"{sl.chamadas()} {sl.situacao(d_sl)!r}")

        # --- sempre, mas sem como enviar sozinho: fica pendente, mostra o endereço e não repete o aviso no mesmo dia
        sp = Ambiente(base, "sempre-sem-gh")
        sp.versao()
        sp.rodar("resposta", "sempre", sem_gh=True)
        d_sp = sp.defeito("um", "Defeito sob o sempre e sem o gh")
        codigo, saida, _ = sp.rodar("resposta", "sim", sem_gh=True)
        caso("sempre + sem gh: deixa pendente e imprime o endereço para mostrar ao dono",
             codigo == 0 and sp.situacao(d_sp) == "" and "https://github.com/" in saida and "issues/new?" in saida, f"{sp.situacao(d_sp)!r} {saida[:300]}")
        codigo, saida, _ = sp.rodar("hora-de-perguntar", sem_gh=True)
        caso("o envio que parou não faz o aviso repetir no mesmo dia", codigo == 1 and saida == "", f"{codigo} {saida!r}")
        codigo, _, _ = sp.rodar("hora-de-perguntar", hoje=AMANHA, sem_gh=True)
        caso("no dia seguinte volta a mandar tentar", codigo == 0, str(codigo))
        codigo, saida, _ = sp.rodar("segurar", entrada=json.dumps({"stop_hook_active": False, "hook_event_name": "Stop"}), hoje=AMANHA, sem_gh=True)
        codigo2, saida2, _ = sp.rodar("segurar", entrada=json.dumps({"stop_hook_active": False, "hook_event_name": "Stop"}), hoje=AMANHA, sem_gh=True)
        codigo3, saida3, _ = sp.rodar("aviso", entrada=json.dumps({"hook_event_name": "UserPromptSubmit"}), hoje=AMANHA, sem_gh=True)
        caso("sob o sempre, o fim de resposta prende uma vez só no dia, e o aviso não repete depois", '"block"' in saida and saida2 == "" and saida3 == "",
             f"{saida[:80]!r} {saida2!r} {saida3!r}")

        # --- a escolha guardada em arquivo e a raiz achada subindo as pastas
        sub = Ambiente(base, "subindo")
        sub.defeito("um", "Defeito achado de uma subpasta")
        fundo = sub.raiz / "src" / "fundo"
        fundo.mkdir(parents=True)
        ambiente = {**os.environ, "DELTA11_HOJE": HOJE}
        ambiente.pop("CLAUDE_PROJECT_DIR", None)
        feito = subprocess.run([sys.executable, "-I", "-B", str(PROGRAMA), "pendentes"], capture_output=True, text=True, encoding="utf-8", env=ambiente, cwd=fundo)
        caso("sem --raiz, o programa sobe as pastas até achar .delta-11", feito.returncode == 0 and "Pendentes: 1" in feito.stdout, feito.stdout + feito.stderr)

        # --- a hora de hoje usada sem a variável é a de verdade
        caso("a data de hoje, sem a variável de teste, é a do relógio", defeitos.hoje() in (os.environ.get("DELTA11_HOJE"), datetime.date.today().isoformat()))

        # --- 25/12: a nota é gravada inteira ou não é tocada, pela mesma gravação do resto do motor
        nota = base / "nota-inteira.md"
        nota.write_text("Situação: pendente\n", encoding="utf-8")
        gravar_de_verdade = Path.write_bytes

        def disco_cheio(arquivo, dados):
            gravar_de_verdade(arquivo, dados[: len(dados) // 2])
            raise OSError(28, "disco cheio")

        Path.write_bytes = disco_cheio
        try:
            defeitos.gravar_inteiro(nota, "Situação: enviada\n")
            caiu = False
        except OSError:
            caiu = True
        finally:
            Path.write_bytes = gravar_de_verdade
        caso("com o disco cheio no meio, a nota do defeito fica como estava e nada sobra",
             caiu and nota.read_text(encoding="utf-8") == "Situação: pendente\n" and not list(base.glob("*.novo")), f"caiu {caiu}, {nota.read_bytes()!r}, {list(base.glob('*nota*'))}")

        # --- o programa compila e a esteira ao lado é lida sem ser importada
        caso("os formatos de segredo vêm da esteira, sem rodá-la", any(tipo == "token do GitHub" for tipo, _ in defeitos.formatos_de_segredo()))

    if FALHAS:
        print(f"DEFEITOS DO DELTA-11 FALHOU — {len(FALHAS)} caso(s):")
        for f in FALHAS:
            print("  - " + f)
        return 1
    print("OK — os defeitos do Delta-11 passaram em todos os casos (pergunta uma vez por dia, quatro respostas, gh de mentira, limpeza do texto, endereço do navegador).")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
