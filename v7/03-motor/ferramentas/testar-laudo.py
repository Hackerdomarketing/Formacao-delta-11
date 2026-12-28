#!/usr/bin/env python3
"""Pulso do laudo de segurança (ganchos/laudo.py) e da caça de chaves nos arquivos publicados (segredos.nos_arquivos).

Num produto de mentira com git: a situação de cada achado (quem pode dizer corrigido, risco aceito, alarme falso e decidido não
fazer), as linhas fora da forma, o laudo gravado com a versão auditada no pedido de auditoria, a saída sem resumo nem segredo, e a conferência da versão
final (chave na pasta publicada e falha grave conhecida de biblioteca). A base de falhas é um servidor local: nada vai à internet.
Uso: python3 -I -B v7/03-motor/ferramentas/testar-laudo.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import ast
import contextlib
import errno
import http.server
import importlib.util
import io
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date, timedelta
from pathlib import Path, PurePosixPath
from types import SimpleNamespace

if os.name == "nt":
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

GANCHOS = Path(__file__).resolve().parent.parent / "ganchos"
for _nome in [n for n in os.environ if n.startswith("GIT_")]:  # no gancho do envio, o git deixa variáveis que apontam para o repositório de verdade
    del os.environ[_nome]


def carregar(nome: str):
    especificacao = importlib.util.spec_from_file_location(nome, GANCHOS / f"{nome}.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


# A chave de mentira se monta em pedaços, para este arquivo não ter cara de chave.
CHAVE = "sk-ant-" + "api03-" + "MentiraDoPulso0123456789abcdef"
VALOR_DO_ENV = "valor-do-env-de-mentira-7788"
RESUMO = "RESUMO-QUE-NAO-PODE-SAIR"
PASTA_DO_LAUDO = ".delta-11/laudo-de-seguranca"
FALHAS_OSV = {
    ("lib-alta", "1.0.0"): [{"id": "GHSA-alta", "database_specific": {"severity": "HIGH"}}],
    ("lib-critica", "1.0.0"): [{"id": "GHSA-critica", "database_specific": {"severity": "CRITICAL"}}],
    ("lib-media", "1.0.0"): [{"id": "GHSA-media", "database_specific": {"severity": "MODERATE"}}],
    ("lib-maliciosa", "1.0.0"): [{"id": "MAL-2026-1"}],
}
PEDIDOS_AO_OSV: list[tuple[str, str, str]] = []


class BaseDeFalhas(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        pedido = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        nome, registro = pedido["package"]["name"], pedido["package"]["ecosystem"]
        PEDIDOS_AO_OSV.append((registro, nome, pedido["version"]))
        corpo = json.dumps({"vulns": FALHAS_OSV.get((nome, pedido["version"]), [])}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args):
        pass


def git(raiz: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(raiz), *args], capture_output=True, check=True).stdout.decode().strip()


def escrever(raiz: Path, arquivo: str, texto: str) -> None:
    (raiz / arquivo).parent.mkdir(parents=True, exist_ok=True)
    with open(raiz / arquivo, "w", encoding="utf-8", newline="") as aberto:  # o `newline` do `write_text` não existe no 3.9
        aberto.write(texto)


def atalho(alvo: Path | str, onde: Path) -> bool:
    """Cria o atalho; devolve False no sistema sem a permissão (o Windows comum), e o caso segue valendo no resto."""
    try:
        os.symlink(alvo, onde)
    except OSError:
        return False
    return True


def da_esteira(nomes: tuple, mundo: dict) -> str:
    """Executa em `mundo` só as definições pedidas da esteira (carregá-la inteira a roda). Devolve o que faltou, ou vazio."""
    try:
        arvore = ast.parse((GANCHOS.parent / "esteira" / "esteira.py").read_text(encoding="utf-8"))
        partes = [n for n in arvore.body if (isinstance(n, ast.FunctionDef) and n.name in nomes)
                  or (isinstance(n, ast.Assign) and any(getattr(alvo, "id", "") in nomes for alvo in n.targets))]
        exec(compile(ast.Module(body=partes, type_ignores=[]), "esteira.py", "exec"), mundo)
    except Exception as erro:
        return f"a esteira não se leu: {type(erro).__name__}: {erro}"
    faltam = [n for n in nomes if n not in mundo]
    return "faltou na esteira: " + ", ".join(faltam) if faltam else ""


def entregar(raiz: Path) -> None:
    git(raiz, "add", "-A")
    git(raiz, "commit", "-q", "--allow-empty", "-m", "entrega")


def main() -> int:
    falhas: list[str] = []
    contados = [0]

    def conferir(nome: str, certo: bool, detalhe: object = "") -> None:
        contados[0] += 1
        print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" ({str(detalhe)[:500]})"))
        if not certo:
            falhas.append(nome)

    if not (GANCHOS / "laudo.py").is_file():
        print(f"PULSO DO LAUDO FALHOU — o programa não existe: {GANCHOS / 'laudo.py'}")
        return 1
    laudo, segredos = carregar("laudo"), carregar("segredos")

    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), BaseDeFalhas)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    endereco = f"http://127.0.0.1:{servidor.server_address[1]}/osv"
    os.environ["DELTA11_OSV"] = endereco

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        ganchos_vazios = base / "sem-ganchos"
        ganchos_vazios.mkdir()
        contador = [0]

        def auditar(raiz: Path) -> None:
            """O que o `sh esteira auditoria` faz: fixa a versão do produto e a foto dos achados que já existem."""
            gravar = getattr(laudo, "gravar_a_versao_auditada", None)
            if gravar:
                gravar(raiz, laudo.versao_do_produto(raiz))

        def ambos(raiz: Path) -> None:
            """Quem não achou nada escreve o arquivo mesmo assim."""
            pasta = raiz / PASTA_DO_LAUDO / "achados"
            for papel in ("inspetor", "destruidor"):
                if not list(pasta.glob(f"{papel}-*.md")):
                    achados(raiz, f"{papel}-1", "Ataquei o login e não achei nada.")

        def produto(auditado: bool = True) -> Path:
            contador[0] += 1
            raiz = base / f"p{contador[0]:03d}"
            raiz.mkdir()
            escrever(raiz, ".gitignore", f"{PASTA_DO_LAUDO}/\ndist/\n.env\n")
            escrever(raiz, "src/app.js", "console.log('oi')\n")
            (raiz / PASTA_DO_LAUDO / "achados").mkdir(parents=True)
            for args in (("init", "-q", "-b", "main"), ("config", "user.name", "pulso"), ("config", "user.email", "pulso@exemplo.invalid"),
                         ("config", "core.autocrlf", "false"), ("config", "core.hooksPath", str(ganchos_vazios))):
                git(raiz, *args)
            entregar(raiz)
            if auditado:
                auditar(raiz)
            return raiz

        def achados(raiz: Path, nome: str, *linhas: str) -> None:
            escrever(raiz, f"{PASTA_DO_LAUDO}/achados/{nome}.md", "".join(l + "\n" for l in linhas))

        def decisoes(raiz: Path, *linhas: str) -> None:
            escrever(raiz, f"{PASTA_DO_LAUDO}/decisoes.md", "".join(l + "\n" for l in linhas))

        def achado(gravidade: str) -> str:
            return f"Achado: {gravidade} | injeção | src/app.js:1 | {RESUMO}"

        def rodar(funcao, *args) -> tuple[int, str]:
            saida = io.StringIO()
            with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(saida):
                try:
                    codigo = funcao(*args)
                except Exception as erro:  # um caso que quebra é um caso errado
                    codigo = 99
                    print(f"{type(erro).__name__}: {erro}")
            return codigo, saida.getvalue()

        def situacoes(raiz: Path, hoje: date | None = None) -> dict[str, str]:
            lidos, _ = laudo.ler_os_achados(raiz)
            das_decisoes, _ = laudo.ler_as_decisoes(raiz)
            return {a["numero"]: laudo.situacao(a, das_decisoes, hoje or date.today()) for a in lidos}

        def gravado(raiz: Path, nome: str = "laudo.json") -> dict:
            caminho = raiz / PASTA_DO_LAUDO / nome
            return json.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else {}

        # ---------- a situação de cada achado ----------
        raiz = produto()
        achados(raiz, "inspetor-1", "# Achados", "texto livre que não conta", achado("crítico"))
        conferir("um achado crítico sem mais nada: aberto, com o número do arquivo e a ordem", situacoes(raiz) == {"inspetor-1-1": "aberto"}, situacoes(raiz))
        ambos(raiz)
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("`montar` grava o laudo mesmo com achado aberto (sai 0), diz o número do aberto e nunca o resumo",
                 codigo == 0 and "inspetor-1-1" in saida and RESUMO not in saida and gravado(raiz), saida)

        auditada = gravado(raiz).get("versao", "")

        def correcao(texto: str) -> str:
            escrever(raiz, "src/app.js", texto)
            entregar(raiz)
            return git(raiz, "rev-parse", "HEAD")

        antes_dela = git(raiz, "rev-parse", "HEAD")
        c1 = correcao("corrigido\n")
        pedida = f"{antes_dela}/{git(raiz, 'rev-parse', c1 + '^{tree}')}"  # o `Versão:` do pedido de revisão
        escrever(raiz, "CLAUDE.md", "motor\n")
        entregar(raiz)
        c2 = git(raiz, "rev-parse", "HEAD")  # o mesmo conteúdo do produto
        c3 = correcao("outra\n")

        def reconferidos(destruidor: str | None, inspetor: str | None) -> dict[str, str]:
            for nome, versao in (("destruidor-1", destruidor), ("inspetor-2", inspetor)):
                (raiz / PASTA_DO_LAUDO / f"achados/{nome}.md").unlink(missing_ok=True)
                if versao:
                    achados(raiz, nome, f"Reconferido: inspetor-1-1 | {versao}")
            return situacoes(raiz)

        aberto, corrigido = {"inspetor-1-1": "aberto"}, {"inspetor-1-1": "corrigido"}
        for rotulo, destruidor, inspetor, esperado in (
                ("só pelo DESTRUIDOR: continua aberto", c1, None, aberto),
                ("pelos dois em versões diferentes: continua aberto", c1, c3, aberto),
                ("só por um INSPETOR: continua aberto", None, c1, aberto),
                ("pelos dois com o commit inteiro: corrigido", c1, c1, corrigido),
                ("o DESTRUIDOR com o commit e o INSPETOR com o `<base>/<arvore>` do pedido, da mesma versão: corrigido", c1, pedida, corrigido),
                ("em dois commits com o mesmo conteúdo do produto: corrigido", c1, c2, corrigido),
                ("em maiúsculas: aceito", c1.upper(), pedida.upper(), corrigido)):
            feito = reconferidos(destruidor, inspetor)
            conferir(f"reconferido {rotulo}", feito == esperado and not laudo.ler_os_achados(raiz)[1], (feito, laudo.ler_os_achados(raiz)[1]))
        reconferidos(c1, pedida)
        da_correcao = laudo.versao_do_produto(raiz, c1)
        conferir("`versoes_validas` junta a versão do laudo gravado com cada versão de correção, na conta de conteúdo",
                 len(da_correcao) == 40 and da_correcao != auditada and laudo.versoes_validas(raiz) == {auditada, da_correcao}, laudo.versoes_validas(raiz))
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("`versoes_corrigidas` leva a conta de conteúdo da correção, e a versão do laudo continua a auditada",
                 codigo == 0 and gravado(raiz).get("versoes_corrigidas") == [da_correcao] and gravado(raiz).get("versao") == auditada, saida + json.dumps(gravado(raiz)))
        FORMA = "a versão do Reconferido tem de ser a do pedido de revisão (`Versão: <base>/<arvore>`) ou um commit inteiro (40 letras)"
        DESCONHECIDA = "a versão do Reconferido não existe no git deste produto: copie o `Versão:` do pedido de revisão da correção"
        for rotulo, escrita, motivo in (("as 12 primeiras letras do commit", c1[:12], FORMA), ("um texto que não é hexadecimal", "versao-da-correcao", FORMA),
                                        ("um nome que o git aceitaria (HEAD)", "HEAD", FORMA), ("a base torta antes da árvore", f"abc/{c1}", FORMA),
                                        ("40 letras que o git não conhece", "ab" * 20, DESCONHECIDA)):
            feito = reconferidos(c1, escrita)
            recusas = laudo.ler_os_achados(raiz)[1]
            conferir(f"reconferido com {rotulo}: recusado com arquivo:linha e o motivo", feito == aberto and recusas == [f"achados/inspetor-2.md:1: {motivo}"], recusas)

        raiz = produto()
        achados(raiz, "inspetor-1", achado("alto"))
        hoje = date(2026, 5, 10)
        for rotulo, prazo, esperado in (("no futuro", hoje + timedelta(days=30), "risco aceito"), ("hoje (o dia do prazo ainda vale)", hoje, "risco aceito"),
                                        ("ontem", hoje - timedelta(days=1), "aberto")):
            decisoes(raiz, f"Risco aceito: inspetor-1-1 | o dono aceita | {prazo.isoformat()}")
            conferir(f"risco aceito com prazo {rotulo}: {esperado}", situacoes(raiz, hoje) == {"inspetor-1-1": esperado}, situacoes(raiz, hoje))
        decisoes(raiz, f"Risco aceito: inspetor-1-1 | o dono aceita | {(date.today() - timedelta(days=1)).isoformat()}")
        ambos(raiz)
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("`montar` usa a data de hoje: prazo de ontem deixa o achado aberto no laudo",
                 codigo == 0 and [a["situacao"] for a in gravado(raiz).get("achados", [])] == ["aberto"], saida)

        raiz = produto()
        achados(raiz, "destruidor-1", achado("alto"))
        achados(raiz, "inspetor-1", "Alarme falso: destruidor-1-1 | a rota não existe")
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("alarme falso de achado alto escrito por um INSPETOR não conta: aberto, o laudo se grava e a saída avisa com arquivo:linha",
                 codigo == 0 and situacoes(raiz) == {"destruidor-1-1": "aberto"} and "achados/inspetor-1.md:1" in saida and gravado(raiz), saida)
        decisoes(raiz, "Alarme falso: destruidor-1-1 | a rota não existe")
        conferir("o mesmo alarme falso em decisoes.md: alarme falso", situacoes(raiz) == {"destruidor-1-1": "alarme falso"}, situacoes(raiz))

        raiz = produto()
        achados(raiz, "inspetor-1", achado("médio"), "Alarme falso: inspetor-1-1 | não se alcança")
        ambos(raiz)
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("alarme falso de achado médio pelo mesmo INSPETOR que o levantou não conta: aberto, com aviso",
                 codigo == 0 and situacoes(raiz) == {"inspetor-1-1": "aberto"} and "achados/inspetor-1.md:2" in saida, saida)
        achados(raiz, "inspetor-2", "Alarme falso: inspetor-1-1 | não se alcança")
        conferir("por um segundo INSPETOR: alarme falso", situacoes(raiz) == {"inspetor-1-1": "alarme falso"}, situacoes(raiz))
        raiz = produto()
        achados(raiz, "destruidor-1", achado("baixo"))
        achados(raiz, "inspetor-1", "Alarme falso: destruidor-1-1 | não se alcança")
        conferir("achado baixo do DESTRUIDOR: qualquer INSPETOR diz alarme falso", situacoes(raiz) == {"destruidor-1-1": "alarme falso"}, situacoes(raiz))

        raiz = produto()
        achados(raiz, "inspetor-1", achado("médio"), achado("baixo"))
        decisoes(raiz, "Decidido não fazer: inspetor-1-1 | custa mais que o risco", "Decidido não fazer: inspetor-1-2 | idem")
        conferir("decidido não fazer de médio e de baixo", situacoes(raiz) == {"inspetor-1-1": "decidido não fazer", "inspetor-1-2": "decidido não fazer"},
                 situacoes(raiz))

        # ---------- as linhas recusadas ----------
        def recusada(nome: str, onde: str, inspetor: tuple = (), dos_ataques: tuple = (), do_atlas: tuple = (), estranho: str = "") -> None:
            raiz = produto()
            achados(raiz, "inspetor-1", achado("crítico"), achado("médio"), *inspetor)
            if dos_ataques:
                achados(raiz, "destruidor-1", *dos_ataques)
            ambos(raiz)
            if do_atlas:
                decisoes(raiz, *do_atlas)
            if estranho:
                escrever(raiz, f"{PASTA_DO_LAUDO}/achados/{estranho}", achado("alto") + "\n")
            codigo, saida = rodar(laudo.montar, raiz)
            conferir(f"recusada, com `montar` saindo 1 sem gravar e dizendo onde: {nome}",
                     codigo == 1 and onde in saida and not gravado(raiz) and RESUMO not in saida and laudo.ler_os_achados(raiz)[1], saida)

        recusada("gravidade que não existe", "achados/inspetor-1.md:3", inspetor=(f"Achado: gravíssimo | injeção | a.js:1 | {RESUMO}",))
        recusada("achado com dois campos", "achados/inspetor-1.md:3", inspetor=("Achado: alto | só dois campos",))
        recusada("achado com campo vazio", "achados/inspetor-1.md:3", inspetor=(f"Achado: alto |  | a.js:1 | {RESUMO}",))
        recusada("linha que começa pela palavra e não tem os dois-pontos", "achados/inspetor-1.md:3", inspetor=("Reconferido o fluxo inteiro",))
        recusada("não testado sem motivo", "achados/inspetor-1.md:3", inspetor=("Não testado: o envio de e-mail",))
        recusada("data do risco que não existe", "decisoes.md:1", do_atlas=("Risco aceito: inspetor-1-1 | o dono aceita | 2027-02-30",))
        recusada("data do risco fora de AAAA-MM-DD", "decisoes.md:1", do_atlas=("Risco aceito: inspetor-1-1 | o dono aceita | 30/12/2027",))
        recusada("decidido não fazer de achado crítico", "decisoes.md:1", do_atlas=("Decidido não fazer: inspetor-1-1 | dá trabalho",))
        recusada("risco aceito de achado médio", "decisoes.md:1", do_atlas=("Risco aceito: inspetor-1-2 | o dono aceita | 2099-01-01",))
        recusada("alarme falso de médio em decisoes.md", "decisoes.md:1", do_atlas=("Alarme falso: inspetor-1-2 | prova",))
        recusada("número de achado que não existe", "decisoes.md:1", do_atlas=("Alarme falso: inspetor-9-1 | prova",))
        recusada("reconferido de número que não existe", "achados/inspetor-1.md:3", inspetor=(f"Reconferido: inspetor-1-9 | {git(produto(), 'rev-parse', 'HEAD')}",))
        recusada("risco aceito num arquivo de achados", "achados/inspetor-1.md:3", inspetor=("Risco aceito: inspetor-1-1 | x | 2099-01-01",))
        recusada("decidido não fazer num arquivo de achados", "achados/inspetor-1.md:3", inspetor=("Decidido não fazer: inspetor-1-2 | x",))
        recusada("achado em decisoes.md", "decisoes.md:1", do_atlas=(achado("alto"),))
        recusada("não testado em decisoes.md", "decisoes.md:1", do_atlas=("Não testado: x | y",))
        recusada("reconferido em decisoes.md", "decisoes.md:1", do_atlas=(f"Reconferido: inspetor-1-1 | {'ab' * 20}",))
        recusada("alarme falso no arquivo do DESTRUIDOR", "achados/destruidor-1.md:1", dos_ataques=("Alarme falso: inspetor-1-2 | prova",))
        recusada("arquivo com nome estranho em achados/", "achados/anotacoes.md", estranho="anotacoes.md")

        raiz = produto()
        achados(raiz, "inspetor-1", achado("crítico"))
        (raiz / PASTA_DO_LAUDO / "achados/destruidor-1.md").write_bytes("Não testado: x | y\n".encode("utf-16"))
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("arquivo que não é texto UTF-8 é recusado, nunca lido como vazio", codigo == 1 and "destruidor-1.md" in saida and not gravado(raiz), saida)
        (raiz / PASTA_DO_LAUDO / "achados/destruidor-1.md").unlink()
        ambos(raiz)
        (raiz / PASTA_DO_LAUDO / "achados/.DS_Store").write_bytes(b"\0\1\2")
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("o arquivo que o sistema cria sozinho na pasta (.DS_Store) não trava o laudo", codigo == 0 and gravado(raiz), saida)

        raiz = produto()
        achados(raiz, "inspetor-1", "- Achado: Critico | injeção | a.js:1 | r", "* achado: MEDIO | sessão | b.js:2 | r", "Nao testado: o e-mail | sem chave")
        achados(raiz, "destruidor-1", "\ufeffnão testado: o pagamento | sem conta de teste")
        codigo, saida = rodar(laudo.montar, raiz)
        feito = gravado(raiz)
        conferir("maiúsculas, acentos, marcador de lista e a marca do começo do arquivo não atrapalham; o laudo grava a gravidade com acento",
                 codigo == 0 and [a["gravidade"] for a in feito.get("achados", [])] == ["crítico", "médio"] and len(feito.get("nao_testado", [])) == 2, saida + json.dumps(feito))
        conferir("o laudo.json traz `versao`, `versoes_corrigidas`, `achados` com a situação, `nao_testado` e `montado_em` (a data, para o sim do uso)",
                 {"versao", "versoes_corrigidas", "achados", "nao_testado", "arquivos_da_auditoria", "montado_em"} <= set(feito)
                 and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", str(feito.get("montado_em")))) and len(feito.get("versao", "")) == 40
                 and feito.get("versoes_corrigidas") == [] and all(a.get("situacao") == "aberto" for a in feito.get("achados", [])), json.dumps(feito))

        # ---------- a versão auditada ----------
        SEM_AUDITADA = "LAUDO: não há versão auditada: a auditoria da camada começa por `sh esteira auditoria`."
        sem_git = base / "sem-git"
        (sem_git / PASTA_DO_LAUDO / "achados").mkdir(parents=True)
        ambos(sem_git)
        for rotulo, onde in (("num produto sem git", sem_git), ("num produto com git", produto(auditado=False))):
            ambos(onde)
            codigo, saida = rodar(laudo.montar, onde)
            conferir(f"`montar` sem versão auditada, {rotulo}: sai 1 com a frase, sem laudo", codigo == 1 and SEM_AUDITADA in saida and not gravado(onde), saida)

        versao_do_produto = getattr(laudo, "versao_do_produto", lambda *a: "")
        ler_auditada = getattr(laudo, "ler_a_versao_auditada", lambda r: None)
        gravar_auditada = getattr(laudo, "gravar_a_versao_auditada", lambda r, v: None)

        raiz = produto()
        achados(raiz, "inspetor-1", achado("alto"))
        ambos(raiz)
        auditada = versao_do_produto(raiz)
        escrever(raiz, "src/nunca-auditado.js", "x\n")
        entregar(raiz)
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("um commit do produto depois do pedido de auditoria não muda a versão do laudo",
                 codigo == 0 and gravado(raiz).get("versao") == auditada != versao_do_produto(raiz), saida + json.dumps(gravado(raiz)))

        # ---------- um arquivo por quadro auditado: a reaberta não escreve por cima do achado antigo ----------
        raiz = produto()
        achados(raiz, "camada-5-inspetor-1", achado("crítico"))
        achados(raiz, "camada-5-r1-inspetor-1", achado("médio"))
        achados(raiz, "camada-5-r1-destruidor-1", achado("baixo"))
        achados(raiz, "inspetor-2", achado("baixo"))  # o nome antigo, sem a pasta do quadro, continua lido
        conferir("achados com a pasta do quadro no nome: cada auditoria tem o arquivo e o número dela, e o nome antigo continua lido",
                 situacoes(raiz) == {"camada-5-inspetor-1-1": "aberto", "camada-5-r1-inspetor-1-1": "aberto", "camada-5-r1-destruidor-1-1": "aberto",
                                     "inspetor-2-1": "aberto"} and not laudo.ler_tudo(raiz)["tortas"], (situacoes(raiz), laudo.ler_tudo(raiz)["tortas"]))
        achados(raiz, "camada-5-r1-inspetor-1", "Alarme falso: camada-5-r1-destruidor-1-1 | não se alcança")
        conferir("com o nome novo o papel continua lido: o INSPETOR diz alarme falso de achado baixo do DESTRUIDOR",
                 situacoes(raiz).get("camada-5-r1-destruidor-1-1") == "alarme falso", situacoes(raiz))
        achados(raiz, "camada-5-r1-destruidor-2", "Alarme falso: camada-5-inspetor-1-1 | prova")
        conferir("com o nome novo o DESTRUIDOR continua sem dizer alarme falso",
                 any("achados/camada-5-r1-destruidor-2.md:1" in torta for torta in laudo.ler_tudo(raiz)["tortas"]), laudo.ler_tudo(raiz)["tortas"])
        raiz = produto(auditado=False)
        auditar(raiz)
        achados(raiz, "camada-5-r1-inspetor-1", "nada")
        achados(raiz, "camada-5-r1-destruidor-1", "nada")
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("`montar` reconhece o INSPETOR e o DESTRUIDOR pelo nome novo", codigo == 0 and gravado(raiz).get("arquivos_da_auditoria") ==
                 ["achados/camada-5-r1-destruidor-1.md", "achados/camada-5-r1-inspetor-1.md"], saida)

        QUEM_NADA_ACHOU = "quem não achou nada escreve o arquivo mesmo assim, dizendo o que atacou ou leu"
        for quem, presentes in (("do INSPETOR", ("destruidor-1",)), ("do DESTRUIDOR", ("inspetor-1",)), ("do INSPETOR e do DESTRUIDOR", ())):
            raiz = produto()
            for nome in presentes:
                achados(raiz, nome, "nada")
            codigo, saida = rodar(laudo.montar, raiz)
            conferir(f"falta o arquivo {quem} sai 1 e diz quem falta",
                     codigo == 1 and f"falta arquivo {quem} em achados/" in saida and "desde o pedido de auditoria" in saida and QUEM_NADA_ACHOU in saida and not gravado(raiz), saida)

        raiz = produto(auditado=False)
        achados(raiz, "inspetor-1", achado("alto"))
        achados(raiz, "destruidor-1", "nada")
        auditar(raiz)
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("arquivo que já estava na foto e não mudou não conta", codigo == 1 and "falta arquivo do INSPETOR e do DESTRUIDOR em achados/" in saida and "desde o pedido de auditoria" in saida, saida)
        achados(raiz, "inspetor-1", achado("alto"), "li de novo")
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("e o que mudou conta: passa a faltar só o outro", codigo == 1 and "falta arquivo do DESTRUIDOR em achados/" in saida and "desde o pedido de auditoria" in saida, saida)
        achados(raiz, "destruidor-2", "nada")
        achados(raiz, "inspetor-10", "nada")
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("`arquivos_da_auditoria`: só os novos ou mudados desde a foto, em ordem",
                 codigo == 0 and gravado(raiz).get("arquivos_da_auditoria") == ["achados/destruidor-2.md", "achados/inspetor-1.md", "achados/inspetor-10.md"],
                 saida + json.dumps(gravado(raiz)))

        raiz = produto()
        ambos(raiz)
        auditar(raiz)  # segundo pedido na mesma versão
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("um segundo pedido na mesma versão guarda a foto: o que foi escrito entre os dois conta",
                 codigo == 0 and len(gravado(raiz).get("arquivos_da_auditoria", [])) == 2, saida)
        escrever(raiz, "src/app.js", "versao nova\n")
        entregar(raiz)
        auditar(raiz)
        nova = ler_auditada(raiz)
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("versão nova troca a foto: os arquivos de antes deixam de contar",
                 bool(nova) and nova[0] == versao_do_produto(raiz) and sorted(nova[1]) == ["achados/destruidor-1.md", "achados/inspetor-1.md"] and codigo == 1, (nova, saida))

        raiz = produto()
        ambos(raiz)
        caminho = raiz / PASTA_DO_LAUDO / "versao-auditada.json"
        boa = "a" * 40
        for torto in ("{", "[]", '"x"', json.dumps({"versao": "abc", "achados_no_pedido": {}}), json.dumps({"versao": boa.upper(), "achados_no_pedido": {}}),
                      json.dumps({"versao": boa, "achados_no_pedido": []}), json.dumps({"versao": boa, "achados_no_pedido": {"a": 1}}), json.dumps({"versao": boa})):
            escrever(raiz, f"{PASTA_DO_LAUDO}/versao-auditada.json", torto)
            conferir(f"`versao-auditada.json` torto se lê como nenhum: {torto[:60]}", ler_auditada(raiz) == ("", {}), ler_auditada(raiz))
        auditar(raiz)
        feito = ler_auditada(raiz)
        conferir("e um pedido novo por cima do arquivo torto tira foto nova", bool(feito) and feito[0] == versao_do_produto(raiz) and len(feito[1]) == 2, feito)
        for ruim in ("abc", "g" * 40, "", "a" * 64):
            codigo, saida = rodar(gravar_auditada, raiz, ruim)
            conferir(f"`gravar_a_versao_auditada` com versão fora de 40 letras hexadecimais ({ruim[:12]!r}): ValueError", codigo == 99 and "ValueError" in saida, saida)
        devolvido = gravar_auditada(raiz, "ABCDEF" + "0" * 34)
        conferir("em maiúsculas grava em minúsculas e devolve o caminho do arquivo",
                 devolvido == caminho and ler_auditada(raiz)[0] == "abcdef" + "0" * 34, (devolvido, ler_auditada(raiz)))

        raiz = produto()
        achados(raiz, "inspetor-1", "Achado: alto | só dois campos")
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("linha torta junto com a falta do DESTRUIDOR: uma recusa só, com as duas",
                 codigo == 1 and saida.count("LAUDO:") == 1 and "não gravei" in saida and "achados/inspetor-1.md:1:" in saida and "falta arquivo do DESTRUIDOR em achados/" in saida
                 and "desde o pedido de auditoria" in saida, saida)

        for rotulo, estragar in (("por linha torta", lambda r: achados(r, "inspetor-2", "Achado: alto | dois")),
                                 ("por falta de arquivo", lambda r: (r / PASTA_DO_LAUDO / "achados/destruidor-1.md").unlink()),
                                 ("por não haver versão auditada", lambda r: (r / PASTA_DO_LAUDO / "versao-auditada.json").unlink(missing_ok=True))):
            raiz = produto()
            ambos(raiz)
            codigo, saida = rodar(laudo.montar, raiz)
            tinha = bool(gravado(raiz))
            estragar(raiz)
            codigo, saida = rodar(laudo.montar, raiz)
            conferir(f"`montar` recusado {rotulo} não deixa o laudo velho", tinha and codigo == 1 and not gravado(raiz), saida)

        # ---------- só a versão entregue é a final ----------
        SEM_VERSAO = "não há versão entregue para auditar"
        raiz = produto()
        escrever(raiz, ".claude/hooks/delta-11/__pycache__/x.pyc", "x")
        escrever(raiz, ".mcp.json", "{}\n")
        escrever(raiz, ".rascunho/nota.txt", "x\n")
        escrever(raiz, "pacote/AGENTS.md", "x\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("arquivo novo que é do motor (ou rascunho) não é mudança do produto: a versão final passa", codigo == 0 and gravado(raiz, "versao-final.json"), saida)
        for rotulo, mexer in (("arquivo do produto mudado", lambda r: escrever(r, "src/app.js", "mudou\n")),
                              ("arquivo novo do produto, sem entregar", lambda r: escrever(r, "src/novo.js", "x\n")),
                              ("nome trocado de um arquivo do produto para dentro do motor", lambda r: ((r / ".delta-11/x").mkdir(parents=True, exist_ok=True), git(r, "mv", "src/app.js", ".delta-11/x/app.js")))):
            raiz = produto()
            mexer(raiz)
            codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
            conferir(f"`versao-final` com {rotulo}: sai 1", codigo == 1 and SEM_VERSAO in saida and not gravado(raiz, "versao-final.json"), saida)

        # ---------- a caça de chaves ----------
        raiz = produto()
        escrever(raiz, "dist/app.js", f"var a = 1\nvar chave = '{CHAVE}'\n")
        escrever(raiz, "dist/img.png", "\0" + CHAVE)
        escrever(raiz, "dist/env.js", f"x='{VALOR_DO_ENV}'\n")
        achadas = segredos.nos_arquivos(raiz, [raiz / "dist/app.js", raiz / "dist/img.png", raiz / "dist/env.js"], {VALOR_DO_ENV})
        conferir("`nos_arquivos` acha a chave plantada em dist/app.js e o valor do .env, com arquivo, linha, tipo e impressão; pula o que não é texto",
                 [(a, l) for a, l, _, _ in achadas] == [("dist/app.js", 2), ("dist/env.js", 1)] and achadas[0][2] == "chave da Anthropic" and len(achadas[0][3]) == 12, achadas)
        conferir("e a resposta não contém o valor de chave nenhuma", CHAVE not in repr(achadas) and VALOR_DO_ENV not in repr(achadas), achadas)

        # ---------- a versão final ----------
        def com_pasta_publicada(conteudo: str, pecas: list | None = None, linha: str = "publicado: dist\n") -> Path:
            raiz = produto()
            escrever(raiz, "esteira-comandos.txt", "testar: x\n" + linha)
            entregar(raiz)
            escrever(raiz, "dist/assets/app.js", conteudo)
            if pecas is not None:
                escrever(raiz, ".delta-11/pecas/preparadas.json", json.dumps({"loja": "npm", "base": "web", "pecas": pecas}))
            return raiz

        def lib(nome: str, **mais) -> dict:
            return {"nome": nome, "versao": "1.0.0", "territorio": "front", **mais}

        raiz = com_pasta_publicada("ok\n", [lib("lib-boa"), lib("lib-py", registro="pypi"), {"nome": "argparse", "ja_vem": True, "territorio": "front"}])
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        feito = gravado(raiz, "versao-final.json")
        conferir("`versao-final` sem chave: grava versao-final.json com a versão, `segredos: 0` e o resultado das bibliotecas",
                 codigo == 0 and len(feito.get("versao", "")) == 40 and feito.get("segredos") == 0 and feito.get("bibliotecas", {}).get("consultadas") == 2
                 and feito.get("pasta_publicada") == "dist" and "nenhuma_consultada" not in feito.get("bibliotecas", {}) and "nenhuma biblioteca" not in saida,
                 saida + json.dumps(feito))
        conferir("cada biblioteca se consulta no registro dela (o do topo quando a peça não diz); a que já vem com a linguagem não",
                 ("npm", "lib-boa", "1.0.0") in PEDIDOS_AO_OSV and ("PyPI", "lib-py", "1.0.0") in PEDIDOS_AO_OSV
                 and not any(n == "argparse" for _, n, _ in PEDIDOS_AO_OSV), PEDIDOS_AO_OSV)
        escrever(raiz, "dist/assets/app.js", f"\nk='{CHAVE}'\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("`versao-final` com a chave plantada: sai 1, diz arquivo:linha, nunca o valor, e a conferência antiga não fica valendo",
                 codigo == 1 and "dist/assets/app.js:2" in saida and CHAVE not in saida and not gravado(raiz, "versao-final.json"), saida)

        raiz = com_pasta_publicada(f"x='{VALOR_DO_ENV}'\n")
        escrever(raiz, ".env", f"SEGREDO={VALOR_DO_ENV}\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("o valor do .env dentro do que se publica: sai 1, sem mostrar o valor", codigo == 1 and "dist/assets/app.js:1" in saida and VALOR_DO_ENV not in saida, saida)

        # 28/12 (v7.1.23), 7.1, aviso com dono: a suspeita não impede; só avisa e pergunta ao dono se quer mudar, tirar ou manter.
        # Aviso sem resposta NUNCA recusa a versão final: ela passa (sai 0 e grava versao-final.json), a saída lista os avisos
        # ainda sem resposta (arquivo e linha, nunca o valor), o versao-final.json os guarda em `avisos_sem_resposta` (lista de
        # {"arquivo", "linha", "tipo"}) e `.delta-11/avisos-sem-resposta.md` fica para o ATLAS perguntar ao dono se tira ou troca. Os avisos vêm
        # de `.delta-11/quadro/<quadro>/avisos.md` (linhas `- <arquivo>, linha <n>: <tipo>`) e da própria pasta publicada; o que tem
        # `Aval: <arquivo>, linha <n> — <por quê>` no mesmo avisos.md está respondido. Valor do cofre e do .env e formato de fornecedor seguem barrando.
        import secrets as _segredos
        parecido = "".join(_segredos.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") for _ in range(20)) + "7Qz"
        para_o_atlas = lambda r: (r / ".delta-11/avisos-sem-resposta.md").read_text(encoding="utf-8") if (r / ".delta-11/avisos-sem-resposta.md").is_file() else ""
        raiz = com_pasta_publicada(f'ok\nconst SECRET_KEY = "{parecido}";\n')
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        feito = gravado(raiz, "versao-final.json")
        pendentes = feito.get("avisos_sem_resposta") or []
        conferir("28/12 7.1: valor numa variável de segredo, sem formato de fornecedor, na pasta publicada: a versão final passa e avisa com arquivo e linha, sem o valor",
                 codigo == 0 and bool(feito) and "dist/assets/app.js" in saida and "2" in saida and parecido not in saida
                 and any(a.get("arquivo") == "dist/assets/app.js" and a.get("linha") == 2 for a in pendentes) and parecido not in json.dumps(feito)
                 and "dist/assets/app.js" in para_o_atlas(raiz) and parecido not in para_o_atlas(raiz), saida + json.dumps(feito))

        raiz = com_pasta_publicada("ok\n")
        escrever(raiz, ".delta-11/quadro/camada-3/avisos.md", "- src/telas/inicio.js, linha 3: valor escrito numa variável de segredo\n- src/telas/outra.js, linha 1: código desligado no comentário\n"
                 "Aval: src/telas/outra.js, linha 1 — é o exemplo de uso da função\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        feito = gravado(raiz, "versao-final.json")
        pendentes = feito.get("avisos_sem_resposta") or []
        listado = [l for l in saida.splitlines() if "src/telas/inicio.js" in l and "3" in l]
        conferir("28/12 7.1: aviso da entrega sem resposta: a versão final passa, lista o aviso (arquivo e linha) e grava para o ATLAS; o respondido com Aval: não aparece",
                 codigo == 0 and bool(feito) and bool(listado) and "src/telas/outra.js" not in saida
                 and [(a.get("arquivo"), a.get("linha")) for a in pendentes] == [("src/telas/inicio.js", 3)]
                 and "src/telas/inicio.js" in para_o_atlas(raiz) and "src/telas/outra.js" not in para_o_atlas(raiz), saida + json.dumps(feito))

        # 28/12 (v7.1.23), seção 8: a `AIza` (Firebase, Maps) no que vai ao ar avisa e não barra, também guardada numa variável pública do
        # .env (o valor público pelo formato sai de valores_do_produto(sem_os_publicos=True)); registrada na lista de liberação
        # (`.delta-11/liberacoes/liberacoes.txt`, impressão SHA-256 do valor + o arquivo), passa sem aviso. Contrato em testar-env.py.
        import hashlib as _hashlib
        chave_do_google = "AI" + "za" + "".join(_segredos.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") for _ in range(35))
        raiz = com_pasta_publicada(f'ok\nconst firebaseConfig = {{ apiKey: "{chave_do_google}" }};\n')
        escrever(raiz, ".env", f"VITE_FIREBASE_API_KEY={chave_do_google}\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        feito = gravado(raiz, "versao-final.json")
        pendentes = feito.get("avisos_sem_resposta") or []
        conferir("28/12 seção 8: a `AIza` no que vai ao ar (e no VITE_ do .env): a versão final passa e avisa com arquivo e linha, sem o valor",
                 codigo == 0 and bool(feito) and chave_do_google not in saida and chave_do_google not in json.dumps(feito)
                 and any(a.get("arquivo") == "dist/assets/app.js" and a.get("linha") == 2 for a in pendentes), saida + json.dumps(feito))
        escrever(raiz, ".delta-11/liberacoes/liberacoes.txt", "%s\tdist/assets/app.js\trestrição conferida no console do Google\t2026-12-28\tdono\n"
                 % _hashlib.sha256(chave_do_google.encode("utf-8")).hexdigest())
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        feito = gravado(raiz, "versao-final.json")
        conferir("28/12 seção 8: a `AIza` registrada na lista de liberação para aquele arquivo: a versão final passa sem aviso dela",
                 codigo == 0 and bool(feito) and not [a for a in (feito.get("avisos_sem_resposta") or []) if a.get("arquivo") == "dist/assets/app.js"],
                 saida + json.dumps(feito))

        raiz = com_pasta_publicada("ok\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("28/12 7.1: sem aviso nenhum: a versão final passa, sem lista e sem arquivo para o ATLAS (proteção)",
                 codigo == 0 and not (gravado(raiz, "versao-final.json").get("avisos_sem_resposta") or []) and not para_o_atlas(raiz), saida)

        for nome, palavra in (("lib-alta", "alta"), ("lib-critica", "crítica"), ("lib-maliciosa", "maliciosa")):
            raiz = com_pasta_publicada("ok\n", [lib(nome)])
            codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
            conferir(f"biblioteca com falha {palavra}: sai 1, dizendo nome, versão e gravidade",
                     codigo == 1 and f"{nome}@1.0.0" in saida and palavra in saida and not gravado(raiz, "versao-final.json"), saida)
        raiz = com_pasta_publicada("ok\n", [lib("lib-media")])
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        avisos = gravado(raiz, "versao-final.json").get("bibliotecas", {}).get("avisos", [])
        conferir("falha média não trava: fica escrita como aviso no versao-final.json e na saída (nome, versão, gravidade)",
                 codigo == 0 and "lib-media@1.0.0" in saida and "média" in saida and [(a["nome"], a["versao"], a["gravidade"]) for a in avisos] == [("lib-media", "1.0.0", "média")],
                 saida + json.dumps(avisos))
        os.environ["DELTA11_OSV"] = "http://127.0.0.1:9/sem-rede"
        raiz = com_pasta_publicada("ok\n", [lib("lib-boa")])
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("consulta de falhas que não responde: sai 1", codigo == 1 and "lib-boa@1.0.0: a consulta de falhas conhecidas não respondeu" in saida and not gravado(raiz, "versao-final.json"), saida)
        os.environ["DELTA11_OSV"] = endereco

        raiz = produto()
        escrever(raiz, "dist/app.js", f"k='{CHAVE}'\n")  # fora do git e sem a linha `publicado:`: não se olha
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("sem a linha `publicado:`: olha os arquivos que o git acompanha, e o resultado diz `pasta publicada não declarada`",
                 codigo == 0 and "pasta publicada não declarada" in saida and gravado(raiz, "versao-final.json").get("pasta_publicada") == "pasta publicada não declarada", saida)
        escrever(raiz, "src/app.js", f"k='{CHAVE}'\n")
        entregar(raiz)
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("e a chave num arquivo que o git acompanha: sai 1", codigo == 1 and "src/app.js:1" in saida, saida)

        for rotulo, linha in (("que não existe", "publicado: saida\n"), ("vazia", "publicado: vazia\n"), ("sem nome", "publicado:\n"),
                              ("de fora do produto", "publicado: ../\n")):
            raiz = com_pasta_publicada("ok\n", linha=linha)
            (raiz / "vazia").mkdir()
            codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
            conferir(f"pasta publicada declarada {rotulo}: sai 1", codigo == 1 and "publicado" in saida and not gravado(raiz, "versao-final.json"), saida)

        raiz = com_pasta_publicada("ok\n")
        escrever(raiz, "src/app.js", "mudou\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("`versao-final` com mudança não entregue: sai 1", codigo == 1 and SEM_VERSAO in saida and not gravado(raiz, "versao-final.json"), saida)

        # ---------- emendas 07:10 ----------
        # E-a: a versão é a do produto
        raiz = produto()
        escrever(raiz, "referencias/estudo.md", "x\n")
        escrever(raiz, ".agents/skills/x.md", "x\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("arquivo não gravado em referencias/ e em .agents/ não impede o `versao-final`", codigo == 0 and gravado(raiz, "versao-final.json"), saida)
        antes = versao_do_produto(raiz)
        escrever(raiz, ".claude/hooks/delta-11/trava.py", "x\n")
        escrever(raiz, "CLAUDE.md", "x\n")
        escrever(raiz, ".gitignore", f"{PASTA_DO_LAUDO}/\ndist/\n.env\n.rascunho/\n")
        git(raiz, "add", "-A")
        git(raiz, "commit", "-q", "-m", "Delta-11: instalado")
        conferir("o commit `Delta-11: instalado` (motor, CLAUDE.md, .gitignore, referencias/) não muda a versão do produto",
                 len(antes) == 40 and versao_do_produto(raiz) == antes, (antes, versao_do_produto(raiz)))
        ambos(raiz)
        escrever(raiz, "src/app.js", "outra\n")
        entregar(raiz)
        conferir("um commit do produto muda a versão", len(versao_do_produto(raiz)) == 40 and versao_do_produto(raiz) != antes, versao_do_produto(raiz))
        rodar(laudo.montar, raiz)
        do_laudo = gravado(raiz).get("versao")
        rodar(laudo.conferir_a_versao_final, raiz)
        conferir("a versão do laudo é a auditada, e a do `versao-final` é a do HEAD",
                 do_laudo == antes and gravado(raiz, "versao-final.json").get("versao") == versao_do_produto(raiz), (antes, do_laudo, gravado(raiz, "versao-final.json")))
        conferir("cada peça do motor se carrega uma vez só", laudo.ao_lado("conferencia") is laudo.ao_lado("conferencia"))

        # E-1: valores públicos de propósito
        endereco_publico, token = "https://abcdefghij.supabase.co", "valor-secreto-de-verdade-123"
        raiz = com_pasta_publicada(f"url='{endereco_publico}'\n")
        escrever(raiz, ".env", f"VITE_SUPABASE_URL={endereco_publico}\nexport SUPABASE_URL={endereco_publico}\nVITE_SECRET_TOKEN={token}\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("valor que uma variável pública guarda (VITE_) passa no que vai ao ar", codigo == 0, saida)
        escrever(raiz, "dist/assets/app.js", f"t='{token}'\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("variável pública com palavra de segredo no nome não libera o valor", codigo == 1 and "dist/assets/app.js:1" in saida and token not in saida, saida)
        conferir("`valores_do_produto` sem o parâmetro continua com todos os valores",
                 segredos.valores_do_produto(raiz) == {endereco_publico, token}, len(segredos.valores_do_produto(raiz)))

        # E-2: arquivo grande
        enchimento = "var a = 1;\n" * 230000  # 2,5 MB
        raiz = com_pasta_publicada(enchimento + f"k='{CHAVE}'\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("chave na última linha de um arquivo de 2,5 MB: sai 1 com arquivo:linha", codigo == 1 and "dist/assets/app.js:230001" in saida, saida)
        raiz = com_pasta_publicada("\0" + enchimento + f"k='{CHAVE}'\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("arquivo grande com \\0 no começo não se lê e não trava", codigo == 0 and "NÃO foram lidos" not in saida
                 and "grandes_demais_sem_ler" not in gravado(raiz, "versao-final.json"), saida)

        # E-3: o aval do SHIELD
        raiz = produto()
        escrever(raiz, "testes/chave-falsa.test.js", f"const k = '{CHAVE}'\n")
        marca = segredos.impressao((raiz / "testes/chave-falsa.test.js").read_bytes())
        escrever(raiz, ".delta-11/quadro/camada-3/linhas/shield-1.md", f"Aval: testes/chave-falsa.test.js {marca}\n")
        entregar(raiz)
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("teste versionado com chave falsa e `Aval:` do SHIELD passa", codigo == 0, saida)
        escrever(raiz, "testes/chave-falsa.test.js", f"const k = '{CHAVE}';\n")
        entregar(raiz)
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("o mesmo arquivo com um byte mudado: sai 1 com arquivo:linha", codigo == 1 and "testes/chave-falsa.test.js:1" in saida, saida)

        # E-4: linha com enfeite
        for linha in (f"**Achado:** crítico | a | b:1 | {RESUMO}", f"## Achado: alto | a | b:1 | {RESUMO}", "> Reconferido: inspetor-1-1 | " + "ab" * 20,
                      f"1. Achado: baixo | a | b:1 | {RESUMO}", f"- **Achado**: médio | a | b:1 | {RESUMO}"):
            raiz = produto()
            achados(raiz, "inspetor-1", achado("crítico"), linha)
            ambos(raiz)
            codigo, saida = rodar(laudo.montar, raiz)
            conferir(f"linha com enfeite é recusada, com arquivo:linha e o motivo: {linha.split(RESUMO)[0]}",
                     codigo == 1 and "achados/inspetor-1.md:2: escreva a palavra do laudo sem nada antes" in saida and not gravado(raiz) and RESUMO not in saida, saida)
        raiz = produto()
        achados(raiz, "inspetor-1", "## Achados do Inspetor", "## Achado 1", achado("alto"), "| Achado | Gravidade |", "Achados: 3 no total")
        ambos(raiz)
        codigo, saida = rodar(laudo.montar, raiz)
        conferir("título sem dois-pontos logo depois da palavra continua texto livre", codigo == 0 and len(gravado(raiz).get("achados", [])) == 1, saida)

        # ---------- rodada de correção 1 ----------
        # item 2: tabela, caixa de marcar, plural e coluna de número antes
        COM_ENFEITE = "escreva a palavra do laudo sem nada antes nem no meio dela"
        NO_MEIO = ("palavra do laudo no plural ou fora do começo da linha: cada achado vai numa linha só, começando pela palavra no singular, como "
                   "`Achado: <gravidade> | <assunto> | <arquivo:linha> | <resumo>`")
        resto = f"crítico | a | b:1 | {RESUMO}"
        for motivo, arquivo, linha in ((COM_ENFEITE, "achados/inspetor-1.md", f"| Achado: {resto}"), (COM_ENFEITE, "achados/inspetor-1.md", f"- [ ] Achado: {resto}"),
                                       (COM_ENFEITE, "achados/inspetor-1.md", f"- [x] Achado: {resto}"), (COM_ENFEITE, "achados/inspetor-1.md", f"[X] Achado: {resto}"),
                                       (NO_MEIO, "achados/inspetor-1.md", f"Achados: {resto}"), (NO_MEIO, "achados/inspetor-1.md", "Não testados: o e-mail | sem chave"),
                                       (NO_MEIO, "achados/inspetor-1.md", "Reconferidos: inspetor-1-1 | " + "ab" * 20),
                                       (NO_MEIO, "decisoes.md", "Riscos aceitos: inspetor-1-1 | o dono aceita | 2099-01-01"),
                                       (NO_MEIO, "achados/inspetor-1.md", "Alarmes falsos: inspetor-1-1 | prova"),
                                       (NO_MEIO, "decisoes.md", "Decididos não fazer: inspetor-1-1 | custa"), (NO_MEIO, "achados/inspetor-1.md", f"| 1 | Achado: {resto}")):
            raiz = produto()
            escrever(raiz, f"{PASTA_DO_LAUDO}/{arquivo}", linha + "\n")
            ambos(raiz)
            codigo, saida = rodar(laudo.montar, raiz)
            conferir(f"recusada e não lida: {linha.split(RESUMO)[0]}", codigo == 1 and f"{arquivo}:1: {motivo}" in saida and not gravado(raiz)
                     and laudo.ler_os_achados(raiz)[0] == [] and RESUMO not in saida, saida)

        # item 3: CONTROLE e do_motor iguais aos da esteira
        mundo = {"PurePosixPath": PurePosixPath}
        faltou = da_esteira(("CONTROLE", "do_motor"), mundo)
        caminhos = (".delta-11/x", ".claude/x", "src/.claude/x", "CLAUDE.md", "sub/claude.md", "AGENTS.md", "docs/agents.md", ".mcp.json", "esteira",
                    "Esteira", ".worktreeinclude", "claude.local.md", "src/a.js")
        diferentes = [] if faltou else [c for c in caminhos if mundo["do_motor"](c) != laudo.do_motor(c)]
        conferir("a cópia de CONTROLE e de do_motor é igual à da esteira", not faltou and mundo["CONTROLE"] == laudo.CONTROLE and not diferentes,
                 faltou or (mundo["CONTROLE"] ^ laudo.CONTROLE, diferentes))

        # item 5: a linha `publicado:` se lê como a esteira lê
        def recusar_de_mentira(motivo):
            raise ValueError(motivo)

        mundo = {"re": re, "recusar": recusar_de_mentira}
        faltou = da_esteira(("CHAVES", "REPETIVEIS", "COMANDOS", "FORMATO", "ler_comandos"), mundo)
        do_laudo_le = getattr(laudo, "linha_publicado", lambda r: "o laudo não tem a leitura separada")
        for n, conteudo in enumerate((b"publicado: dist\n", b"publicado : dist\n", b"\xef\xbb\xbfpublicado: dist\n", b"# publicado: dist\n",
                                      b"publicado: dist\npublicado: saida\n", b"Publicado: dist\n", b"testar: x\r\npublicado: dist\r\n", b"publicado:\n")):
            pasta = base / f"comandos-{n}"
            pasta.mkdir()
            (pasta / "esteira-comandos.txt").write_bytes(conteudo)
            with open(pasta / "esteira-comandos.txt", encoding="utf-8", errors="replace") as aberto:
                texto = aberto.read()
            esperado = None if faltou else mundo["ler_comandos"](texto, tolerante=True).get("publicado")
            conferir(f"`publicado:` lido igual ao da esteira: {conteudo!r}", not faltou and do_laudo_le(pasta) == esperado, faltou or (do_laudo_le(pasta), esperado))

        # item 6: a raiz publicada e os atalhos
        for linha in ("publicado: .\n", "publicado: ./\n", "publicado: src/..\n"):
            raiz = com_pasta_publicada(f"k='{CHAVE}'\n", linha=linha)  # dist/ está fora do git
            escrever(raiz, ".env", f"SEGREDO={VALOR_DO_ENV}\n")
            escrever(raiz, ".delta-11/cofre/SERVICO", VALOR_DO_ENV + "-cofre\n")
            codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
            conferir(f"`{linha.strip()}` é a raiz: olha só os arquivos do git e grava a pasta \".\"",
                     codigo == 0 and gravado(raiz, "versao-final.json").get("pasta_publicada") == ".", saida)
        escrever(raiz, "src/app.js", f"k='{CHAVE}'\n")
        entregar(raiz)
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("e a chave num arquivo do git é achada com a raiz publicada", codigo == 1 and "src/app.js:1" in saida and CHAVE not in saida, saida)

        def com_atalho(rotulo: str, nome: str, linha: str, montar_atalho) -> None:
            raiz = com_pasta_publicada("ok\n", linha=linha)
            if not montar_atalho(raiz):
                return  # o sistema sem a permissão de criar atalho
            codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
            conferir(f"atalho no que vai ao ar, {rotulo}: sai 1 com o nome dele",
                     codigo == 1 and f"({nome}): troque o atalho pelo arquivo" in saida and CHAVE not in saida and not gravado(raiz, "versao-final.json"), saida)

        def e_entregar(raiz: Path, feito: bool) -> bool:
            entregar(raiz)
            return feito

        com_atalho("a pasta declarada", "site", "publicado: site\n", lambda r: e_entregar(r, atalho("dist", r / "site")))
        com_atalho("no caminho da pasta declarada", "a", "publicado: a/dist\n",
                   lambda r: (escrever(r, "real/dist/x.js", "ok\n"), e_entregar(r, atalho("real", r / "a")))[1])
        com_atalho("um arquivo dentro da pasta", "dist/x.js", "publicado: dist\n", lambda r: atalho("../src/app.js", r / "dist/x.js"))
        fora = base / "fora-do-produto"
        escrever(fora, "chave.js", f"k='{CHAVE}'\n")
        com_atalho("uma pasta de dentro, apontando para fora do produto", "dist/fora", "publicado: dist\n", lambda r: atalho(fora, r / "dist/fora"))
        com_atalho("acompanhado pelo git, com a raiz publicada", "src/atalho.js", "publicado: .\n", lambda r: e_entregar(r, atalho("app.js", r / "src/atalho.js")))
        com_atalho("acompanhado pelo git, sem a linha `publicado:`", "src/atalho.js", "", lambda r: e_entregar(r, atalho("app.js", r / "src/atalho.js")))

        def como_no_windows(raiz: Path) -> bool:  # o atalho que o git acompanha e que chega ao disco como arquivo comum
            git(raiz, "config", "core.symlinks", "false")
            escrever(raiz, "src/falso.js", "app.js")
            git(raiz, "update-index", "--add", "--cacheinfo", f"120000,{git(raiz, 'hash-object', '-w', 'src/falso.js')},src/falso.js")
            git(raiz, "commit", "-q", "-m", "atalho")
            return True

        com_atalho("de modo 120000 no git, arquivo comum no disco", "src/falso.js", "", como_no_windows)

        # item 7: sem a lista das peças
        raiz = com_pasta_publicada("ok\n")
        codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
        conferir("sem `preparadas.json`: passa, e o resultado e a saída dizem que nenhuma biblioteca foi consultada",
                 codigo == 0 and "aviso: nenhuma biblioteca foi consultada (não há .delta-11/pecas/preparadas.json)" in saida
                 and gravado(raiz, "versao-final.json").get("bibliotecas", {}).get("nenhuma_consultada")
                 == "nenhuma biblioteca foi consultada: não há .delta-11/pecas/preparadas.json", saida + json.dumps(gravado(raiz, "versao-final.json")))

        # item 8: o motivo certo de cada biblioteca que trava
        for rotulo, loja, peca, frase in (
                ("registro desconhecido", "npm", lib("lib-x", registro="inventado"), "lib-x@1.0.0: registro desconhecido (inventado)"),
                ("sem registro nenhum", "", lib("lib-x"), "lib-x@1.0.0: registro desconhecido (nenhum)"),
                ("sem versão", "npm", {"nome": "lib-s", "territorio": "front"}, "lib-s: peça sem versão em .delta-11/pecas/preparadas.json"),
                ("sem versão e sem registro", "", {"nome": "lib-s", "territorio": "front"}, "lib-s: peça sem versão em .delta-11/pecas/preparadas.json")):
            raiz = com_pasta_publicada("ok\n")
            escrever(raiz, ".delta-11/pecas/preparadas.json", json.dumps({"loja": loja, "base": "web", "pecas": [peca]}))
            codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
            conferir(f"biblioteca {rotulo}: trava com o motivo certo", codigo == 1 and f"  {frase}" in saida and "não respondeu" not in saida
                     and not gravado(raiz, "versao-final.json"), saida)

        # ---------- rodada de correção 2 ----------
        # item 1: a palavra escondida por sublinhado, riscado, etiqueta, caractere invisível ou espaço a mais
        for motivo, arquivo, linha in (
                *((COM_ENFEITE, "achados/inspetor-1.md", l) for l in (
                    f"__Achado__: {resto}", f"_Achado_: {resto}", "__Não testado__: o e-mail | sem chave", f"~~Achado~~: {resto}",
                    f"<b>Achado</b>: {resto}", f"<strong>Achado:</strong> {resto}", "\u200b" + f"Achado: {resto}", f"**Achado**: {resto}",
                    f"| Achado: {resto}")),
                (COM_ENFEITE, "decisoes.md", "Risco  aceito: inspetor-1-1 | o dono aceita | 2099-01-01"),
                *((NO_MEIO, "achados/inspetor-1.md", l) for l in (
                    f"__Achados__: {resto}", f"_Achados_: {resto}", f"| 1 | __Achado__: {resto}", f"(1) Achado: {resto}"))):
            raiz = produto()
            escrever(raiz, f"{PASTA_DO_LAUDO}/{arquivo}", linha + "\n")
            ambos(raiz)
            codigo, saida = rodar(laudo.montar, raiz)
            conferir(f"escondida, recusada e não lida: {ascii(linha.split(RESUMO)[0])}", codigo == 1 and f"{arquivo}:1: {motivo}" in saida
                     and not gravado(raiz) and laudo.ler_os_achados(raiz)[0] == [] and RESUMO not in saida, saida)
        for linha in ("## Achados do Inspetor", "## Achado 1", "| Achado | Gravidade |", "Achados: 3 no total", "| Gravidade | Quantidade |",
                      "Ataquei o login com senhas fracas; nenhum achado alto."):
            raiz = produto()
            achados(raiz, "inspetor-1", linha)
            lido = laudo.ler_tudo(raiz)
            conferir(f"continua texto livre: {linha}", not lido["tortas"] and not lido["achados"], lido)
        raiz = produto()
        achados(raiz, "inspetor-1", "Achado: crítico | a | b:1 | c", "- Achado: alto | a | b:1 | c", "Não testado: upload | sem tempo")
        lido = laudo.ler_tudo(raiz)
        conferir("a forma certa continua lida", not lido["tortas"] and len(lido["achados"]) == 2 and len(lido["nao_testado"]) == 1, lido)

        # item 2: linha enorme não trava a leitura
        for rotulo, linha, recusa in (("`achados: ` repetido, sem `|`", "achados: " * 111112, False),
                                      ("uma célula de 1 MB", "| alto | " + "a." * 500000 + " |", False)):
            raiz = produto()
            achados(raiz, "inspetor-1", linha)
            antes = time.perf_counter()
            lido = laudo.ler_tudo(raiz)
            levou = time.perf_counter() - antes
            conferir(f"linha de 1 MB se lê em menos de 5 s: {rotulo}", levou < 5 and bool(lido["tortas"]) == recusa, (levou, lido["tortas"][:1]))

        # item 7: achado em tabela, sem a palavra do laudo
        SEM_PALAVRA = ("linha com gravidade e arquivo:linha entre `|`, sem a palavra do laudo: se é um achado, escreva "
                       "`Achado: <gravidade> | <assunto> | <arquivo:linha> | <resumo>`; se não é, escreva a linha sem `|`")
        for linha in (f"| 1 | crítico | login | src/a.ts:3 | {RESUMO} |", f"- crítico | login | src/a.ts:3 | {RESUMO}",
                      f"| **Crítico** | login | `src/a.ts:3` | {RESUMO} |"):
            raiz = produto()
            achados(raiz, "inspetor-1", linha)
            ambos(raiz)
            codigo, saida = rodar(laudo.montar, raiz)
            conferir(f"achado em tabela é recusado: {linha.split(RESUMO)[0]}", codigo == 1 and f"achados/inspetor-1.md:1: {SEM_PALAVRA}" in saida
                     and not gravado(raiz) and laudo.ler_os_achados(raiz)[0] == [] and RESUMO not in saida, saida)
        for linha in ("| alto | 2 |", "| alto | 10:30 |", "cat src/a.ts:3 | grep alto", "| Gravidade | Quantidade |"):
            raiz = produto()
            achados(raiz, "inspetor-1", linha)
            lido = laudo.ler_tudo(raiz)
            conferir(f"tabela que não é achado continua texto livre: {linha}", not lido["tortas"], lido)
        raiz = produto()
        decisoes(raiz, "| alto | src/a.ts:3 | aceito |")
        conferir("em decisoes.md a tabela é texto livre", not laudo.ler_tudo(raiz)["tortas"], laudo.ler_tudo(raiz))

        # itens 3 e 5: separador do Windows e junção de pasta
        def juncao(onde: Path, alvo: Path) -> bool:
            return subprocess.run(["cmd", "/c", "mklink", "/J", str(onde), str(alvo)], capture_output=True).returncode == 0

        def troca_o_atalho(nome: str, raiz: Path, pedaco: str) -> None:
            codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
            conferir(nome, codigo == 1 and f"({pedaco}): troque o atalho pelo arquivo" in saida and not gravado(raiz, "versao-final.json"), saida)

        if os.name == "nt":
            raiz = com_pasta_publicada("ok\n", linha="publicado: a\\dist\n")
            escrever(raiz, "real/dist/x.js", "ok\n")
            # o git pode ver a junção como um arquivo novo `a`: ignorada, o produto segue entregue e o caso chega à recusa do atalho
            escrever(raiz, ".gitignore", (raiz / ".gitignore").read_text(encoding="utf-8") + "a\n")
            entregar(raiz)
            if juncao(raiz / "a", raiz / "real"):
                troca_o_atalho("`publicado: a\\dist` com `a` sendo uma junção", raiz, "a")
            else:
                conferir("`publicado: a\\dist` com `a` sendo uma junção", False, "a junção não foi criada")
            raiz = com_pasta_publicada("ok\n")
            escrever(raiz, "real/x.js", "ok\n")
            entregar(raiz)  # sem entregar, a resposta é "não há versão entregue" e a junção nem é olhada
            if juncao(raiz / "dist/junta", raiz / "real"):
                troca_o_atalho("junção de verdade dentro da pasta publicada", raiz, "dist/junta")
            else:
                conferir("junção de verdade dentro da pasta publicada", False, "a junção não foi criada")
        else:
            conferir("pulado neste sistema: só no Windows o `\\` separa pastas", True)
            conferir("pulado neste sistema: junção de pasta só existe no Windows", True)

        ponto = getattr(laudo, "e_ponto_de_atalho", lambda st: None)
        for rotulo, st, esperado in (
                ("pasta com a marca de junção", SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0xA0000003), True),
                ("com a marca de atalho do Windows", SimpleNamespace(st_mode=stat.S_IFREG, st_reparse_tag=0xA000000C), True),
                ("atalho comum, sem marca", SimpleNamespace(st_mode=stat.S_IFLNK), True),
                ("arquivo do OneDrive", SimpleNamespace(st_mode=stat.S_IFREG, st_reparse_tag=0x9000601A), False),
                ("marca zero", SimpleNamespace(st_mode=stat.S_IFDIR, st_reparse_tag=0), False),
                ("sem marca", SimpleNamespace(st_mode=stat.S_IFDIR), False)):
            conferir(f"`e_ponto_de_atalho`, {rotulo}: {esperado}", ponto(st) is esperado, ponto(st))

        def com_juncao_de_mentira(nome: str, raiz: Path, escolhido: str, pedaco: str) -> None:
            de_verdade = os.lstat  # por baixo do `olhar` e da varredura da pasta publicada

            def de_mentira(caminho, *args, **kwargs):
                if Path(caminho) == raiz / escolhido:
                    return SimpleNamespace(st_mode=stat.S_IFDIR | 0o755, st_reparse_tag=0xA0000003)
                return de_verdade(caminho, *args, **kwargs)

            os.lstat = de_mentira
            try:
                troca_o_atalho(nome, raiz, pedaco)
            finally:
                os.lstat = de_verdade

        raiz = com_pasta_publicada("ok\n")
        escrever(raiz, "dist/junta/x.js", "ok\n")
        com_juncao_de_mentira("junção dentro da pasta publicada", raiz, "dist/junta", "dist/junta")
        raiz = com_pasta_publicada("ok\n", linha="publicado: a/dist\n")
        escrever(raiz, "a/dist/x.js", "ok\n")
        com_juncao_de_mentira("junção no caminho da pasta publicada", raiz, "a", "a")
        raiz = com_pasta_publicada("ok\n", linha="publicado: .\n")
        escrever(raiz, "sub/x.js", "ok\n")
        entregar(raiz)
        com_juncao_de_mentira("junção com a raiz publicada, num arquivo do git", raiz, "sub", "sub")

        # item 6: o que não se consegue abrir
        def fechada(nome: str, raiz: Path, alvo: str, modo: int, acao: str, frase: str, depois=None) -> None:
            caminho = raiz / alvo
            if os.name == "nt":
                return conferir(f"pulado neste sistema: no Windows o chmod não fecha a leitura — {nome}", True)
            if os.geteuid() == 0:
                return conferir(f"pulado neste sistema: como root a permissão não vale — {nome}", True)
            antes = stat.S_IMODE(os.stat(caminho).st_mode)
            os.chmod(caminho, modo)
            try:
                if os.access(caminho, os.X_OK if modo else os.R_OK):
                    return conferir(f"pulado neste sistema: o chmod não fechou a pasta — {nome}", True)
                resultado = "laudo.json" if acao == "montar" else "versao-final.json"
                codigo, saida = rodar(laudo.main, [acao], raiz)
                conferir(nome, codigo == 1 and frase in saida and not (raiz / PASTA_DO_LAUDO / resultado).is_file() and CHAVE not in saida,
                         (codigo, saida))
                if depois:
                    depois(raiz)
            finally:
                os.chmod(caminho, antes)

        def sem_traceback(raiz: Path) -> None:
            feito = subprocess.run([sys.executable, "-I", "-B", str(GANCHOS / "laudo.py"), "versao-final"], cwd=raiz, capture_output=True,
                                   text=True, encoding="utf-8", errors="replace")
            conferir("e pela linha de comando sai 1, sem rastro do Python", feito.returncode == 1 and "Traceback" not in feito.stderr,
                     (feito.returncode, feito.stdout + feito.stderr))

        for nome, modo, frase, depois in (("pasta fechada dentro da publicada", 0o000, "não consegui abrir dist/fechada (PermissionError)", sem_traceback),
                                          ("pasta que lista e não deixa olhar", 0o444, "não consegui abrir dist/fechada/chave.js (PermissionError)", None)):
            raiz = com_pasta_publicada("ok\n")
            escrever(raiz, "dist/index.html", "<p>ok</p>\n")
            escrever(raiz, "dist/fechada/chave.js", f"k='{CHAVE}'\n")
            fechada(nome, raiz, "dist/fechada", modo, "versao-final", frase, depois)
        raiz = com_pasta_publicada("ok\n", linha="publicado: .\n")
        escrever(raiz, "sub/chave.js", f"k='{CHAVE}'\n")
        entregar(raiz)
        fechada("raiz publicada, pasta de um arquivo do git fechada", raiz, "sub", 0o444, "versao-final", "não consegui abrir sub/chave.js (PermissionError)")
        raiz = com_pasta_publicada("ok\n", [lib("lib-critica")])
        fechada("a lista das peças que não se abre", raiz, ".delta-11/pecas", 0o000, "versao-final",
                "não consegui abrir .delta-11/pecas/preparadas.json (PermissionError)")

        def tortas_dos_dois(raiz: Path) -> None:
            codigo, saida = rodar(lambda r: print(laudo.ler_os_achados(r)[1]) or 0, raiz)
            conferir("e `ler_os_achados` não levanta: recusa os dois arquivos",
                     codigo == 0 and "achados/destruidor-1.md" in saida and "achados/inspetor-1.md" in saida, saida)

        def torta_da_pasta(raiz: Path) -> None:
            codigo, saida = rodar(lambda r: print(laudo.ler_os_achados(r)[1]) or 0, raiz)
            conferir("e `ler_os_achados` diz que não listou a pasta", codigo == 0 and "achados: não consegui listar a pasta (PermissionError)" in saida, saida)

        for nome, modo, frase, depois in (
                ("`achados/` que não deixa olhar", 0o444, f"não consegui abrir {PASTA_DO_LAUDO}/achados/destruidor-1.md (PermissionError)", tortas_dos_dois),
                ("`achados/` fechada", 0o000, f"não consegui abrir {PASTA_DO_LAUDO}/achados (PermissionError)", torta_da_pasta)):
            raiz = produto()
            achados(raiz, "inspetor-1", achado("alto"))
            achados(raiz, "destruidor-1", "nada")
            fechada(nome, raiz, f"{PASTA_DO_LAUDO}/achados", modo, "montar", frase, depois)

        # o conselho da permissão só no erro de permissão; nos outros, o que houve, com o nome do arquivo que se tentava abrir
        class SemDisco(io.StringIO):
            def __init__(self, erro):
                super().__init__()
                self.erro = erro
            def read(self, *args):
                raise self.erro
            write = read

        permissao = "confira se o programa tem permissão de ler e gravar ali."
        for erro, diz, nao_diz in ((lambda: OSError(5, "o disco falhou"), "(OSError); o disco falhou.", "permissão"),
                                   (lambda: PermissionError(13, "negado"), f"(PermissionError); {permissao}", "negado")):
            for alvo, acao in ((f"{PASTA_DO_LAUDO}/achados/inspetor-1.md", "montar"), (f"{PASTA_DO_LAUDO}/laudo.json", "montar"),
                               ("esteira-comandos.txt", "versao-final")):
                raiz = com_pasta_publicada("ok\n")
                achados(raiz, "inspetor-1", achado("alto"))
                ambos(raiz)
                ler_os_bytes = Path.read_bytes
                def bytes_sem_disco(caminho):
                    if caminho == raiz / alvo:
                        raise erro()
                    return ler_os_bytes(caminho)
                def abrir_sem_disco(caminho, *args, **opcoes):
                    return SemDisco(erro()) if Path(caminho) == raiz / alvo else open(caminho, *args, **opcoes)
                Path.read_bytes, laudo.open = bytes_sem_disco, abrir_sem_disco
                try:
                    codigo, saida = rodar(laudo.main, [acao], raiz)
                finally:
                    Path.read_bytes = ler_os_bytes
                    del laudo.open
                conferir(f"{type(erro()).__name__} no meio de {alvo}: o nome do arquivo e o que houve", codigo == 1
                         and f"não consegui abrir {alvo} {diz}" in saida and nao_diz not in saida, (codigo, saida))

        for arquivo, conteudo, onde in ((f"{PASTA_DO_LAUDO}/achados/inspetor-1.md", achado("alto"), "achados/inspetor-1.md"),
                                        (f"{PASTA_DO_LAUDO}/decisoes.md", "só texto livre", "decisoes.md")):
            raiz = produto()
            contador[0] += 1
            fora_dali = base / f"atalhado-{contador[0]}.md"
            escrever(base, fora_dali.name, conteudo + "\n")
            nome = f"`{onde}` que é um atalho é recusado e não é lido"
            if not atalho(fora_dali, raiz / arquivo):
                conferir(f"pulado neste sistema: sem permissão de criar atalho — {nome}", True)
                continue
            ambos(raiz)
            codigo, saida = rodar(laudo.montar, raiz)
            conferir(nome, codigo == 1 and f"{onde}: é um atalho" in saida and RESUMO not in saida and not gravado(raiz)
                     and laudo.ler_os_achados(raiz)[0] == [], saida)

        # ---------- rodada de correção 3 ----------
        def recusada(motivo: str, arquivo: str, linha: str) -> None:
            raiz = produto()
            escrever(raiz, f"{PASTA_DO_LAUDO}/{arquivo}", linha + "\n")
            ambos(raiz)
            codigo, saida = rodar(laudo.montar, raiz)
            conferir(f"recusada e não lida, em {arquivo}: {ascii(linha.split(RESUMO)[0])}", codigo == 1 and f"{arquivo}:1: {motivo}" in saida
                     and not gravado(raiz) and laudo.ler_os_achados(raiz)[0] == [] and RESUMO not in saida, saida)

        def texto_livre(arquivo: str, linha: str) -> None:
            raiz = produto()
            escrever(raiz, f"{PASTA_DO_LAUDO}/{arquivo}", linha + "\n")
            lido = laudo.ler_tudo(raiz)
            conferir(f"texto livre, em {arquivo}: {ascii(linha)}", not lido["tortas"] and not lido["achados"], lido)

        # item 3: a etiqueta que envolve os `|`
        for arquivo in ("achados/inspetor-1.md", "decisoes.md"):
            for linha in (f"<!-- Achado: crítico | a | b:1 | {RESUMO} -->", f"Achados: <alto | a | b:1 | {RESUMO}>",
                          f"x Achado: <alto | a | b:1 | {RESUMO}>"):
                recusada(NO_MEIO, arquivo, linha)

        # item 4: o caractere invisível e a ênfase no meio da palavra
        for arquivo in ("achados/inspetor-1.md", "decisoes.md"):
            for palavra in ("Ach\u200bado", "Ach\u00adado", "**A**chado", "Ach\ufeffado", "Ach\u2060ado", "Ach\u200cado", "Ach\u200dado",
                            "Ac__ha__do", "Ac~~ha~~do", "Ac`ha`do",
                            "<b>A</b>chado", "Ach<!-- -->ado"):
                recusada(COM_ENFEITE, arquivo, f"{palavra}: crítico | a | b:1 | {RESUMO}")
        # rodada 4: invisível ou ênfase junto com a etiqueta que envolve os `|`
        for arquivo in ("achados/inspetor-1.md", "decisoes.md"):
            for linha in (f"<!-- Ach\u200bado: crítico | a | b:1 | {RESUMO} -->", f"<!-- **A**chado: crítico | a | b:1 | {RESUMO} -->",
                          f"x Ach\u00adado: <alto | a | b:1 | {RESUMO}>"):
                recusada(NO_MEIO, arquivo, linha)
        recusada(SEM_PALAVRA, "achados/inspetor-1.md", f"| <Crí\u200btico> | login | src/a.ts:3 | {RESUMO} |")
        texto_livre("decisoes.md", "| <Crí\u200btico> | login | src/a.ts:3 | r |")
        recusada(NO_MEIO, "achados/inspetor-1.md", f"x_Achado: alto | a | b:1 | {RESUMO}")  # só apagar o `_` daria `xAchado`
        recusada(NO_MEIO, "achados/inspetor-1.md", f"| 1 | Ach\u200bado: alto | a | b:1 | {RESUMO}")

        # item 5: a gravidade dentro de uma etiqueta, e o arquivo e a linha em células separadas
        for linha in (f"| <Crítico> | login | src/a.ts:3 | {RESUMO} |", f"| crítico | login | src/a.ts | 3 | {RESUMO} |",
                      f"| alto | `login.ts` | **12** | {RESUMO} |", f"| <b>Alto</b> | <src/a.ts> | <b>3</b> | {RESUMO} |",
                      f"| **C**rítico | login | src/a.ts:3 | {RESUMO} |"):
            recusada(SEM_PALAVRA, "achados/inspetor-1.md", linha)
        for linha in ("| alto | login | src/a.ts | muitas |", "| alto | o que houve. 3 vezes | 3 |", "| alto | src/a.ts | - | 3 |",
                      "| <alto> | 2 |", "| quantidade | src/a.ts | 3 |"):
            texto_livre("achados/inspetor-1.md", linha)
        for linha in ("| <Crítico> | login | src/a.ts:3 | r |", "| crítico | login | src/a.ts | 3 |"):
            texto_livre("decisoes.md", linha)

        for rotulo, linha, recusa in (("só `|`", "|" * 1000000, False), ("`<` repetido", "<" * 1000000, False),
                                      ("células de caminho e de número", "| alto " + "| a.ts | 3 " * 90000, True),
                                      ("ênfase repetida", "a*_~`\u200b" * 170000, False)):
            raiz = produto()
            achados(raiz, "inspetor-1", linha)
            antes = time.perf_counter()
            lido = laudo.ler_tudo(raiz)
            levou = time.perf_counter() - antes
            conferir(f"linha de 1 MB se lê em menos de 5 s: {rotulo}", levou < 5 and bool(lido["tortas"]) == recusa, (levou, lido["tortas"][:1]))

        # item 6: o nome que não pode existir é "não há"; os outros erros continuam
        def com_erro_do_windows(nome: str, raiz: Path, escolhido: str, codigo_do_windows: int, frase: str, funcoes=("lstat", "scandir"),
                                numero: int = errno.EINVAL) -> None:
            de_verdade = {f: getattr(os, f) for f in funcoes}

            def falsa(original):
                def funcao(caminho=".", *args, **kwargs):
                    if not isinstance(caminho, int) and Path(os.fsdecode(caminho)).name == escolhido:
                        erro = OSError(numero, "de mentira", os.fsdecode(caminho))
                        erro.winerror = codigo_do_windows
                        raise erro
                    return original(caminho, *args, **kwargs)
                return funcao

            for f in funcoes:
                setattr(os, f, falsa(de_verdade[f]))
            try:
                codigo, saida = rodar(laudo.main, ["versao-final"], raiz)
            finally:
                for f in funcoes:
                    setattr(os, f, de_verdade[f])
            conferir(nome, codigo == 1 and frase in saida and not gravado(raiz, "versao-final.json"), (codigo, saida))

        NAO_HA = "a pasta da linha `publicado:` (dist*) não existe ou está vazia"
        raiz = com_pasta_publicada("ok\n", linha="publicado: dist*\n")
        com_erro_do_windows("`publicado: dist*` com o erro 123 do Windows: não há", raiz, "dist*", 123, NAO_HA)
        com_erro_do_windows("o erro 123 só ao listar a pasta: não há", raiz, "dist*", 123, NAO_HA, ("scandir",))
        com_erro_do_windows("o laço de atalhos do Windows (1921) ao olhar continua erro", raiz, "dist*", 1921, "não consegui abrir dist* (OSError)")
        raiz = com_pasta_publicada("ok\n")
        com_erro_do_windows("o laço de atalhos do Windows (1921) ao listar continua erro", raiz, "dist", 1921, "não consegui abrir dist (OSError)",
                            ("scandir",))

        resolver = Path.resolve
        def resolve_de_mentira(self, *args, **kwargs):  # o `resolve` do Python antigo do Windows levanta o 123
            if self.name == "dist*":
                erro = OSError(errno.EINVAL, "de mentira", str(self))
                erro.winerror = 123
                raise erro
            return resolver(self, *args, **kwargs)
        raiz = com_pasta_publicada("ok\n", linha="publicado: dist*\n")
        Path.resolve = resolve_de_mentira
        try:
            codigo, saida = rodar(laudo.main, ["versao-final"], raiz)
        finally:
            Path.resolve = resolver
        conferir("o erro 123 ao resolver o caminho: não há", codigo == 1 and NAO_HA in saida, (codigo, saida))

        for rotulo, pasta in (("sozinho", "a" * 300), ("dentro de `dist/`", "dist/" + "a" * 300)):
            nome = f"`publicado:` com um pedaço de 300 letras, {rotulo}: não há"
            if os.name == "nt":
                conferir(f"pulado neste sistema: no Windows o erro do nome longo depende do caminho longo — {nome}", True)
                continue
            raiz = com_pasta_publicada("ok\n", linha=f"publicado: {pasta}\n")
            codigo, saida = rodar(laudo.main, ["versao-final"], raiz)
            conferir(nome, codigo == 1 and f"({pasta}) não existe ou está vazia" in saida and not gravado(raiz, "versao-final.json"), (codigo, saida))

        # rodada 4: o nome que a listagem (ou o índice) devolveu e não se deixa olhar recusa; nunca se pula calado
        for codigo_do_windows in (206, 3):  # o caminho longo demais no Windows: o mesmo tipo de erro de um arquivo que não existe
            for rotulo, escolhido, funcoes, onde in (("um arquivo", "fundo.js", ("lstat",), "dist/sub/fundo.js"),
                                                     ("uma pasta que não se olha", "sub", ("lstat",), "dist/sub"),
                                                     ("uma pasta que não se lista", "sub", ("scandir",), "dist/sub")):
                raiz = com_pasta_publicada("ok\n")
                escrever(raiz, "dist/sub/fundo.js", f"k='{CHAVE}'\n")
                com_erro_do_windows(f"erro {codigo_do_windows} do Windows na pasta publicada, {rotulo}: recusa", raiz, escolhido, codigo_do_windows,
                                    f"não consegui abrir {onde} (FileNotFoundError)", funcoes, errno.ENOENT)
            for linha in ("", "publicado: .\n"):
                raiz = com_pasta_publicada("ok\n", linha=linha)
                escrever(raiz, "src/app.js", f"k='{CHAVE}'\n")
                entregar(raiz)
                com_erro_do_windows(f"erro {codigo_do_windows} do Windows num arquivo do índice do git ({linha.strip() or 'sem `publicado:`'}): recusa",
                                    raiz, "app.js", codigo_do_windows, "não consegui abrir src/app.js (FileNotFoundError)", ("lstat",), errno.ENOENT)

        for linha in ("", "publicado: .\n"):
            raiz = com_pasta_publicada("ok\n", linha=linha)
            for nome_do_arquivo in (".delta-11/solto.md", ".delta-11/sumida/nota.md", ".delta-11/virou-arquivo/nota.md"):
                escrever(raiz, nome_do_arquivo, "x\n")
            entregar(raiz)
            for nome_do_arquivo in (".delta-11/solto.md", ".delta-11/sumida/nota.md", ".delta-11/virou-arquivo/nota.md"):
                (raiz / nome_do_arquivo).unlink()
            (raiz / ".delta-11/sumida").rmdir()
            (raiz / ".delta-11/virou-arquivo").rmdir()
            escrever(raiz, ".delta-11/virou-arquivo", "x\n")
            codigo, saida = rodar(laudo.main, ["versao-final"], raiz)
            conferir(f"arquivo do índice, de fora do produto, apagado do disco ({linha.strip() or 'sem `publicado:`'}): continua passando",
                     codigo == 0 and gravado(raiz, "versao-final.json"), (codigo, saida))

        raiz = produto()
        falta = getattr(laudo, "falta_mesmo", lambda r, n: None)
        conferir("o nome com outra caixa só conta como ausente onde a caixa separa arquivos (Linux)",
                 falta(raiz, "SRC/APP.JS") is (sys.platform == "linux") and falta(raiz, "src/app.js") is False
                 and falta(raiz, "src/nao.js") is True, (falta(raiz, "SRC/APP.JS"), falta(raiz, "src/app.js"), falta(raiz, "src/nao.js")))

        nome = "arquivo com chave num caminho mais longo que o limite do sistema, dentro da pasta publicada: recusa"
        if os.name == "nt":
            conferir(f"pulado neste sistema: no Windows não se cria pasta a partir de outra já aberta (`dir_fd`) — {nome}", True)
        else:
            raiz = com_pasta_publicada("ok\n")
            limite = 4096 if sys.platform == "linux" else 1024
            pedaco, abertas = "d" * 200, [os.open(raiz / "dist", os.O_RDONLY)]
            try:
                for _ in range(limite // len(pedaco) + 2):
                    os.mkdir(pedaco, dir_fd=abertas[-1])
                    abertas.append(os.open(pedaco, os.O_RDONLY, dir_fd=abertas[-1]))
                arquivo = os.open("chave.js", os.O_WRONLY | os.O_CREAT, 0o644, dir_fd=abertas[-1])
                os.write(arquivo, f"k='{CHAVE}'\n".encode())
                os.close(arquivo)
                codigo, saida = rodar(laudo.main, ["versao-final"], raiz)
                conferir(nome, codigo == 1 and f"não consegui abrir dist/{pedaco}" in saida and not gravado(raiz, "versao-final.json")
                         and CHAVE not in saida, (codigo, saida[-400:]))
            finally:  # de baixo para cima, sempre a partir da pasta aberta: o caminho inteiro não cabe numa chamada
                with contextlib.suppress(FileNotFoundError):
                    os.unlink("chave.js", dir_fd=abertas[-1])
                os.close(abertas.pop())
                while abertas:
                    with contextlib.suppress(FileNotFoundError):
                        os.rmdir(pedaco, dir_fd=abertas[-1])
                    os.close(abertas.pop())

        # item 7: a pasta publicada se grava com `/` também quando escrita com `\`
        if os.name == "nt":
            raiz = com_pasta_publicada("ok\n", linha="publicado: a\\dist\n")
            escrever(raiz, "a/dist/x.js", "ok\n")
            codigo, saida = rodar(laudo.conferir_a_versao_final, raiz)
            conferir("`publicado: a\\dist` grava a pasta como `a/dist`", codigo == 0
                     and gravado(raiz, "versao-final.json").get("pasta_publicada") == "a/dist", (saida, gravado(raiz, "versao-final.json")))
        else:
            conferir("pulado neste sistema: só no Windows o `\\` separa pastas — a gravação com `/`", True)

        # ---------- a linha de comando ----------
        raiz = produto()
        ambos(raiz)
        feito = subprocess.run([sys.executable, "-I", "-B", str(GANCHOS / "laudo.py"), "montar"], cwd=raiz, capture_output=True, text=True, encoding="utf-8", errors="replace")
        conferir("`laudo.py montar` pela linha de comando grava o laudo do produto da pasta atual", feito.returncode == 0 and gravado(raiz), feito.stdout + feito.stderr)
        feito = subprocess.run([sys.executable, "-I", "-B", str(GANCHOS / "laudo.py"), "versao-final"], cwd=raiz, capture_output=True, text=True, encoding="utf-8", errors="replace")
        conferir("`laudo.py versao-final` pela linha de comando", feito.returncode == 0 and gravado(raiz, "versao-final.json"), feito.stdout + feito.stderr)
        codigo, saida = rodar(laudo.main, ["outra-coisa"], raiz)
        conferir("ação que não existe: diz o uso e sai 2", codigo == 2 and "versao-final" in saida, saida)
    servidor.shutdown()
    if falhas:
        print(f"PULSO DO LAUDO FALHOU — {len(falhas)} de {contados[0]}: " + "; ".join(falhas))
        return 1
    print(f"PULSO DO LAUDO OK — {contados[0]} casos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
