#!/usr/bin/env python3
"""Pulso da preparação das peças (ganchos/pecas.py): com uma loja e um Context7 de mentira, prova que a lista só é gravada com
todas as peças conferidas, que o manual é buscado uma vez só, que o identificador achado fica guardado, que peça fora do cardápio
só entra pela porta de fora (loja, espera, licença, uso, abandono, falha grave e lista 'fora') e que, sem manual, a lista sai com
a linha que diz por quê. Não usa a internet nem a cota do dono: a contagem de uso e as falhas conhecidas vêm de um servidor local.

Uso: python3 -I -B 03-motor/ferramentas/testar-pecas.py
"""
from __future__ import annotations

import contextlib
import http.server
import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
from pathlib import Path, PureWindowsPath
from unittest import mock

MOTOR = Path(__file__).resolve().parent.parent
especificacao = importlib.util.spec_from_file_location("pecas", MOTOR / "ganchos" / "pecas.py")
pecas = importlib.util.module_from_spec(especificacao)
especificacao.loader.exec_module(pecas)

FALHAS: list[str] = []


def caso(nome: str, condicao: bool, detalhe: str = "") -> None:
    if not condicao:
        FALHAS.append(f"{nome}: {detalhe}")


CARDAPIO = {"bases": {
    "web": {"loja": "npm", "base": [
        {"nome": "boa", "versao": "1.2.3", "licenca": "MIT", "territorio": "front", "para": "a tela", "context7": "/x/boa", "pergunta": "como usar"},
        {"nome": "sem-id", "versao": "2.0.0", "licenca": "MIT", "territorio": "pixel", "para": "a aparência", "context7": "", "pergunta": "como"},
    ], "quando_precisar": [
        {"nome": "extra", "versao": "3.0.0", "licenca": "MIT", "territorio": "front", "para": "a mais", "context7": "/x/extra", "pergunta": "como"},
        {"nome": "licenca-errada", "versao": "1.0.0", "licenca": "MIT", "territorio": "front", "para": "x", "context7": "/x/l", "pergunta": "como"},
        {"nome": "de-teste", "versao": "1.0.0-beta.1", "licenca": "MIT", "territorio": "front", "para": "x", "context7": "/x/t", "pergunta": "como"},
        {"nome": "sem-manual", "versao": "1.0.0", "licenca": "MIT", "territorio": "front", "para": "x", "context7": "/x/falha", "pergunta": "como"},
    ], "cuidados": ["um cuidado"]},
    "py": {"loja": "pypi", "base": [
        {"nome": "argparse", "ja_vem": True, "territorio": "front", "para": "comandos"},
        {"nome": "rich", "versao": "15.0.0", "licenca": "MIT", "territorio": "pixel", "para": "texto", "context7": "/x/rich", "pergunta": "como"},
    ], "quando_precisar": []},
}, "fora": [{"nome": "barrada", "motivo": "abandonada pelo autor"}], "porta_de_fora": {"espera_dias": 7, "baixadas_por_semana_min": 5000,
    "sem_versao_nova_dias_max": 730, "licencas": ["MIT", "BSD-3-Clause"]}}

# a loja de mentira da porta de fora: versão → dias desde a publicação
FICHAS = {
    "fora-boa": ({"1.0.0": 60, "1.1.0": 30, "1.2.0": 2, "2.0.0-beta.1": 40}, "MIT"),
    "fora-gpl": ({"1.0.0": 60}, "GPL-3.0"),
    "fora-pouca": ({"1.0.0": 60}, "MIT"),
    "fora-velha": ({"1.0.0": 900}, "MIT"),
    "fora-grave": ({"1.0.0": 60, "1.1.0": 30}, "MIT"),
    "fora-leve": ({"1.0.0": 60}, "MIT OR GPL-3.0"),
    "@escopo/fora": ({"3.0.0": 20}, "BSD-3-Clause"),
}
BAIXADAS = {"fora-pouca": 10}
FALHAS_OSV = {("fora-grave", "1.1.0"): [{"id": "GHSA-alta", "database_specific": {"severity": "HIGH"}}],
              ("fora-leve", "1.0.0"): [{"id": "GHSA-media", "database_specific": {"severity": "MODERATE"}}]}


class RedeFalsa(http.server.BaseHTTPRequestHandler):
    def responder(self, dados) -> None:
        corpo = json.dumps(dados).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self) -> None:
        nome = self.path.split("/baixadas/", 1)[1]
        self.responder({"downloads": BAIXADAS.get(nome, 90000)})

    def do_POST(self) -> None:
        pedido = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.responder({"vulns": FALHAS_OSV.get((pedido["package"]["name"], pedido["version"]), [])})

    def log_message(self, *args) -> None:
        pass

NPM_FALSO = r'''#!/usr/bin/env python3
import json, os, sys
from datetime import datetime, timedelta, timezone
fichas = json.loads(os.environ["FICHAS"])
if sys.argv[3:5] == ["time", "license"]:
    if sys.argv[2] not in fichas:
        print("npm error 404 Not Found", file=sys.stderr)
        sys.exit(1)
    versoes, licenca = fichas[sys.argv[2]]
    agora = datetime.now(timezone.utc)
    print(json.dumps({"time": {"created": "2020-01-01T00:00:00Z", **{v: (agora - timedelta(days=d)).isoformat() for v, d in versoes.items()}}, "license": licenca}))
    sys.exit(0)
peca = sys.argv[2]
nome, versao = peca.rsplit("@", 1)
licenca = "GPL-3.0" if nome == "licenca-errada" else fichas.get(nome, [None, "MIT"])[1]
print(json.dumps({"version": versao, "license": licenca, "dependencies": {"a": "1"}}))
'''

CTX7_FALSO = r'''#!/usr/bin/env python3
import json, os, sys
with open(os.environ["CONTAGEM"], "a") as f:
    f.write(" ".join(sys.argv[1:3]) + "\n")
if sys.argv[1] == "library":
    print(json.dumps([{"id": "/achado/" + sys.argv[2]}]))
    sys.exit(0)
ident = sys.argv[2]
if ident == "/x/falha":
    print("quota exceeded", file=sys.stderr)
    sys.exit(1)
versao = sys.argv[sys.argv.index("--tag") + 1]
entregue = "9.9.9" if ident.startswith("/achado/") else versao
print(json.dumps({"libraryId": ident + ("@" + entregue if entregue == versao else ""), "version": {"requested": versao, "served": None if ident.startswith("/achado/") else versao, "status": "unverified"},
                  "codeSnippets": [{"codeTitle": "Exemplo", "codeDescription": "faz", "codeList": [{"language": "JavaScript", "code": "usar()"}]}],
                  "infoSnippets": [{"pageTitle": "Nota", "content": "cuidado"}]}))
'''


def produto(pasta: Path) -> Path:
    (pasta / ".delta-11" / "motor").mkdir(parents=True)
    (pasta / ".delta-11" / "motor" / "cardapio.json").write_text(json.dumps(CARDAPIO), encoding="utf-8")
    return pasta


def rodar(raiz: Path, *args: str) -> tuple[int, str]:
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida):
        codigo = pecas.main(list(args), raiz)
    return codigo, saida.getvalue()


def main() -> int:
    with tempfile.TemporaryDirectory() as temporaria:
        base = Path(temporaria)
        for nome, texto in (("npm", NPM_FALSO), ("ctx7", CTX7_FALSO)):
            (base / nome).write_text(texto, encoding="utf-8")
            (base / nome).chmod(0o755)
        contagem = base / "contagem.txt"
        servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RedeFalsa)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        endereco = f"http://127.0.0.1:{servidor.server_address[1]}"
        os.environ.update({"DELTA11_NPM": f"{sys.executable} {base / 'npm'}", "DELTA11_CTX7": f"{sys.executable} {base / 'ctx7'}", "CONTAGEM": str(contagem),
                           "FICHAS": json.dumps(FICHAS), "DELTA11_BAIXADAS_NPM": f"{endereco}/baixadas", "DELTA11_OSV": f"{endereco}/osv"})

        raiz = produto(base / "p1")
        codigo, saida = rodar(raiz, "web", "extra")
        lista = json.loads((raiz / ".delta-11/pecas/preparadas.json").read_text(encoding="utf-8")) if (raiz / ".delta-11/pecas/preparadas.json").is_file() else {}
        nomes = [p["nome"] for p in lista.get("pecas", [])]
        caso("a base e a peça a mais saem conferidas e gravadas", codigo == 0 and nomes == ["boa", "sem-id", "extra"], saida)
        caso("cada peça leva o caminho do manual", all(p["manual"].startswith(".delta-11/pecas/manuais/") for p in lista.get("pecas", [])), json.dumps(lista))
        manual = raiz / ".delta-11/pecas/manuais/boa@1.2.3.md"
        caso("o manual traz o exemplo da peça", manual.is_file() and "usar()" in manual.read_text(encoding="utf-8"), saida)
        caso("os cuidados da base vão na lista", lista.get("cuidados") == ["um cuidado"], json.dumps(lista))
        guardados = json.loads((raiz / ".delta-11/pecas/identificadores.json").read_text(encoding="utf-8"))
        caso("o identificador achado fica guardado", guardados.get("sem-id") == "/achado/sem-id", json.dumps(guardados))
        caso("a versão não confirmada pelo índice é avisada", "não confirmou a versão 2.0.0 (entregou: não confirmada)" in saida, saida)
        caso("o manual diz a versão de que é", "versão do manual: a mesma da peça" in manual.read_text(encoding="utf-8"), manual.read_text(encoding="utf-8")[:300])
        consultas = contagem.read_text(encoding="utf-8").splitlines()
        caso("uma consulta por peça, mais uma para achar a que não tinha identificador", len(consultas) == 4, "\n".join(consultas))

        codigo, saida = rodar(raiz, "web", "extra")
        caso("rodar de novo não consulta o Context7", codigo == 0 and len(contagem.read_text(encoding="utf-8").splitlines()) == 4 and "já estava guardado" in saida, saida)

        raiz = produto(base / "p2")
        codigo, saida = rodar(raiz, "web", "licenca-errada")
        caso("licença diferente do cardápio barra e não grava a lista", codigo == 1 and "a licença na loja é GPL-3.0" in saida and not (raiz / ".delta-11/pecas/preparadas.json").exists(), saida)

        codigo, saida = rodar(produto(base / "p3"), "web", "de-teste")
        caso("versão de teste barra", codigo == 1 and "versão de teste, não final" in saida, saida)

        codigo, saida = rodar(produto(base / "p4"), "web", "nao-existe")
        caso("peça fora do cardápio sem território é dita, com o jeito de pedir pela porta de fora", codigo == 2 and "front:nao-existe" in saida, saida)

        raiz = produto(base / "f1")
        codigo, saida = rodar(raiz, "web", "front:fora-boa", "pixel:@escopo/fora", "--sem-manual")
        lista = json.loads((raiz / ".delta-11/pecas/preparadas.json").read_text(encoding="utf-8")) if (raiz / ".delta-11/pecas/preparadas.json").is_file() else {}
        fora = {p["nome"]: p for p in lista.get("pecas", []) if p.get("de_fora")}
        caso("a peça de fora aprovada entra na lista, com território e a marca de fora", codigo == 0 and fora.get("fora-boa", {}).get("territorio") == "front"
             and fora.get("@escopo/fora", {}).get("territorio") == "pixel", saida)
        caso("sem versão pedida, vale a mais nova final publicada há 7 dias ou mais", fora.get("fora-boa", {}).get("versao") == "1.1.0", json.dumps(fora))

        def barra(pasta: str, pedido: str, trecho: str, nome: str) -> None:
            raiz = produto(base / pasta)
            codigo, saida = rodar(raiz, "web", "extra", pedido, "--sem-manual")
            caso(nome, codigo == 1 and trecho in saida and not (raiz / ".delta-11/pecas/preparadas.json").exists(), saida)

        barra("f2", "front:inventada", "a IA pode ter inventado o nome", "nome que a loja não tem barra e não grava a lista")
        barra("f3", "front:fora-gpl", "a licença GPL-3.0 não está na lista", "licença fora da lista barra")
        barra("f4", "front:fora-pouca", "10 baixadas por semana", "peça pouco usada barra")
        barra("f5", "front:fora-velha", "parece abandonada", "peça sem versão nova há mais de 730 dias barra")
        barra("f6", "front:barrada", "abandonada pelo autor", "peça da lista 'fora' do cardápio barra")
        barra("f7", "front:fora-boa@1.2.0", "menos de 7 dias", "versão publicada há menos de 7 dias barra")
        barra("f8", "front:fora-boa@2.0.0-beta.1", "versão de teste", "versão de teste pedida barra")
        barra("f9", "front:fora-grave@1.1.0", "falha grave conhecida", "versão pedida com falha alta barra")
        barra("f10", "front:", "escreva <território>:<nome>", "pedido sem nome é dito")

        codigo, saida = rodar(produto(base / "f11"), "web", "front:fora-grave", "--sem-manual")
        caso("sem versão pedida, pula a versão com falha grave e fica com a mais nova limpa", codigo == 0 and "fora-grave@1.0.0" in saida and "Puladas por falha grave: 1.1.0" in saida, saida)
        codigo, saida = rodar(produto(base / "f12"), "web", "front:fora-leve", "--sem-manual")
        caso("falha média só avisa, e a licença com OR vale se uma das duas está na lista", codigo == 0 and "GHSA-media (moderate)" in saida, saida)

        os.environ["DELTA11_OSV"] = "http://127.0.0.1:9/sem-rede"
        barra("f13", "front:fora-boa", "não consegui consultar as falhas conhecidas", "sem a consulta das falhas, a peça de fora não entra")
        os.environ["DELTA11_OSV"] = f"{endereco}/osv"

        codigo, saida = rodar(produto(base / "p5"), "outra")
        caso("base que não existe é dita", codigo == 2 and "as que existem: web, py" in saida, saida)

        raiz = produto(base / "p6")
        codigo, saida = rodar(raiz, "web", "sem-manual")
        lista = json.loads((raiz / ".delta-11/pecas/preparadas.json").read_text(encoding="utf-8"))
        sem = [p for p in lista["pecas"] if p["nome"] == "sem-manual"]
        caso("sem resposta do Context7, a peça entra sem manual e a linha diz por quê", codigo == 0 and sem and sem[0]["manual"] == "" and "FALTA manual de sem-manual" in saida, saida)

        loja = base / "pypi" / "rich" / "15.0.0"
        loja.mkdir(parents=True)
        (loja / "json").write_text(json.dumps({"info": {"version": "15.0.0", "license_expression": "MIT", "requires_dist": ["a", "b"]}, "urls": []}), encoding="utf-8")
        os.environ["DELTA11_PYPI"] = (base / "pypi").as_uri()
        raiz = produto(base / "p7")
        codigo, saida = rodar(raiz, "py")
        lista = json.loads((raiz / ".delta-11/pecas/preparadas.json").read_text(encoding="utf-8"))
        caso("a base do Python confere no PyPI e o que já vem não se instala", codigo == 0 and lista["pecas"][0] == {"nome": "argparse", "ja_vem": True, "territorio": "front", "para": "comandos"}
             and "puxa 2 outras peças" in saida, saida)

        codigo, saida = rodar(produto(base / "p8"), "web", "--sem-manual")
        caso("--sem-manual confere e grava sem consultar", codigo == 0 and "manual de" not in saida, saida)

        real = json.loads((MOTOR / "pecas" / "cardapio.json").read_text(encoding="utf-8"))
        for nome_da_base, tipo in real["bases"].items():
            for peca in [*tipo["base"], *tipo["quando_precisar"]]:
                caso(f"cardápio de verdade, {nome_da_base}/{peca.get('nome')}: campos completos",
                     peca.get("ja_vem") or all(peca.get(c) for c in ("nome", "versao", "licenca", "territorio", "para", "pergunta")), json.dumps(peca))
                caso(f"cardápio de verdade, {peca.get('nome')}: versão exata e final",
                     peca.get("ja_vem") or (not pecas.PRE_LANCAMENTO.search(peca["versao"]) and not peca["versao"][:1] in "^~><="), peca.get("versao", ""))

        # O Windows (12/12): o caminho gravado no arquivo de dados é sempre com `/`, e `npm`/`npx` (no Windows, `npm.cmd`/`npx.cmd`) são achados pelo caminho inteiro.
        # Provado sem um Windows: o caminho de mentira é de Windows (barra invertida) e o `which` e o `subprocess` são trocados por imitações.
        try:
            gravado = pecas.caminho_no_produto(PureWindowsPath("C:/produto/.delta-11/pecas/manuais/boa@1.2.3.md"), PureWindowsPath("C:/produto"))
            caso("o caminho do manual gravado no arquivo de dados usa a barra normal, mesmo num caminho de Windows", gravado == ".delta-11/pecas/manuais/boa@1.2.3.md", gravado)
        except Exception as erro:
            caso("o caminho do manual gravado no arquivo de dados usa a barra normal, mesmo num caminho de Windows", False, repr(erro))
        lista_p1 = json.loads((base / "p1/.delta-11/pecas/preparadas.json").read_text(encoding="utf-8"))
        caso("nenhum manual da lista gravada tem barra invertida", all("\\" not in item["manual"] for item in lista_p1["pecas"]), json.dumps(lista_p1))
        try:
            chamadas = []
            achados = {"npm": "C:\\node\\npm.cmd", "npx": "C:\\node\\npx.cmd"}
            falso_run = lambda partes, **resto: chamadas.append(list(partes)) or mock.Mock(returncode=0, stdout="{}", stderr="")
            with mock.patch.object(pecas.shutil, "which", side_effect=lambda nome: achados.get(nome)), mock.patch.object(pecas.subprocess, "run", side_effect=falso_run):
                pecas.rodar(["npm", "view", "x", "--json"])
                pecas.rodar(["npx", "-y", "ctx7@0.13.1", "docs"])
                pecas.rodar(["programa-que-o-sistema-nao-acha", "a"])
            caso("o programa `npm` é chamado pelo caminho inteiro que o sistema acha (o `npm.cmd` do Windows)", chamadas[0] == ["C:\\node\\npm.cmd", "view", "x", "--json"], str(chamadas))
            caso("o `npx` também; os argumentos seguem como estavam", chamadas[1] == ["C:\\node\\npx.cmd", "-y", "ctx7@0.13.1", "docs"], str(chamadas))
            caso("o programa que o sistema não acha segue com o nome que veio", chamadas[2] == ["programa-que-o-sistema-nao-acha", "a"], str(chamadas))
        except Exception as erro:
            caso("o programa `npm` é chamado pelo caminho inteiro que o sistema acha (o `npm.cmd` do Windows)", False, repr(erro))

        servidor.shutdown()

    if FALHAS:
        print(f"FALHOU — {len(FALHAS)} caso(s):")
        print("\n".join("  - " + f for f in FALHAS))
        return 1
    print("OK — a preparação das peças passou em todos os casos.")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
