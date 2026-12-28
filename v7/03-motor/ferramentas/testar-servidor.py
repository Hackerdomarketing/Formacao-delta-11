#!/usr/bin/env python3
"""Pulso do servidor do Delta-11 (ganchos/servidor-mcp.py): prova que ele recusa o que a trava recusa, com a mesma frase, e que o terminal roda na caixa.

Monta um produto descartável (o mesmo do pulso da trava, com um git de verdade), sobe o servidor por stdio como um programa de agentes o subiria
(uma mensagem JSON por linha) e confere: sem papel nada passa; o carimbo vale uma vez, e só para o papel, a ferramenta e os argumentos dele; o cofre
não abre; quem não escreve na pasta não escreve; o terminal do FRONT roda, mas a caixa não deixa gravar em `.git/`; quem não tem terminal não roda
comando; a esteira não entrega em nome de outro; a busca e a lista não mostram o que a trava não deixa ler; e cada recusa traz a frase da trava.
A chave do carimbo mora numa casa de mentira (DELTA11_PULSO_CASA, com a marca `.pulso-de-mentira`): a casa de verdade não é tocada.
Uso: python3 testar-servidor.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `\ufffd` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

MOTOR = Path(__file__).resolve().parent.parent
GANCHOS = MOTOR / "ganchos"
ID_DO_PRODUTO = "pulso-do-servidor-0001"
TRAVA_DO_PULSO_TELA = "python3 -I -B .claude/hooks/delta-11/tela-do-app.py"  # o comando da tela do app, como o mapa da trava o diz (Etapa 1 — Codex)


def carregar(nome: str, arquivo: Path):
    especificacao = importlib.util.spec_from_file_location(nome, arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


TRAVA_DO_PULSO = carregar("pulso_da_trava", MOTOR / "ferramentas" / "testar-trava.py")
CARIMBO = carregar("carimbo_do_pulso", GANCHOS / "carimbo.py")
SISTEMAS = carregar("sistemas_do_pulso", MOTOR / "sistemas" / "__init__.py")


class Cliente:
    """O servidor rodando, falando por stdio, como o programa de agentes fala com ele."""

    def __init__(self, produto: Path, *opcoes: str, chave: bytes | None = None, casa: Path | None = None):
        ambiente = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        if casa:
            ambiente["DELTA11_PULSO_CASA"] = str(casa)
        self.chave = chave
        self.proximo = 1
        self.processo = subprocess.Popen([sys.executable, "-I", "-B", str(produto / ".claude/hooks/delta-11/servidor-mcp.py"), *opcoes], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ambiente)

    def pedir(self, metodo: str, parametros: dict | None = None) -> dict:
        ident = self.proximo
        self.proximo += 1
        self.enviar({"jsonrpc": "2.0", "id": ident, "method": metodo, **({"params": parametros} if parametros is not None else {})})
        return self.ler()

    def enviar(self, mensagem: dict | str) -> None:
        texto = mensagem if isinstance(mensagem, str) else json.dumps(mensagem, ensure_ascii=False)
        self.processo.stdin.write((texto + "\n").encode("utf-8"))
        self.processo.stdin.flush()

    def ler(self) -> dict:
        linha = self.processo.stdout.readline()
        if not linha:
            raise RuntimeError("o servidor fechou a saída: " + self.processo.stderr.read().decode("utf-8", "replace")[-600:])
        return json.loads(linha.decode("utf-8"))

    def chamar(self, ferramenta: str, argumentos: dict, papel: str = "", carimbo: str | None = None) -> tuple[bool, str]:
        """(deu erro?, texto). Com `papel` e a chave, o pedido leva o carimbo que o vigia poria."""
        argumentos = dict(argumentos)
        if carimbo is not None:
            argumentos["carimbo"] = carimbo
        elif papel and self.chave:
            argumentos["carimbo"] = CARIMBO.carimbar(self.chave, papel, ferramenta, argumentos)
        resposta = self.pedir("tools/call", {"name": ferramenta, "arguments": argumentos})
        if "error" in resposta:
            return True, "erro do protocolo: " + resposta["error"]["message"]
        resultado = resposta["result"]
        return bool(resultado.get("isError")), "".join(c.get("text", "") for c in resultado["content"])

    def encerrar(self) -> None:
        try:
            self.processo.stdin.close()
            self.processo.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            self.processo.kill()
        for fluxo in (self.processo.stdout, self.processo.stderr):
            fluxo.close()


def montar_o_produto(p: Path) -> None:
    """O produto do pulso da trava, com um git de verdade e o servidor ao lado dos ganchos."""
    TRAVA_DO_PULSO.preparar(p)
    shutil.rmtree(p / ".git")
    subprocess.run(["git", "init", "-q", str(p)], check=True, env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    ganchos = p / ".claude" / "hooks" / "delta-11"
    for programa in ("servidor-mcp.py", "carimbo.py", "conferencia.py"):  # a conferência: a esteira confere por ela as camadas de antes
        shutil.copy2(GANCHOS / programa, ganchos / programa)
    (p / ".delta-11" / "motor").mkdir(parents=True, exist_ok=True)
    (p / ".delta-11" / "motor" / "VERSAO").write_text(json.dumps({"id": ID_DO_PRODUTO, "motor": TRAVA_DO_PULSO.PROGRAMA, "sistema": SISTEMAS.qual()}) + "\n", encoding="utf-8")
    (p / ".delta-11" / "cofre" / "chave.txt").write_text("SEGREDO-DO-COFRE\n", encoding="utf-8")
    (p / ".delta-11" / "teste-guardado" / "camada-1.md").write_text("ISCA-DO-TESTE-GUARDADO\n", encoding="utf-8")
    (p / "src" / "telas" / "inicio.js").write_text("console.log('oi')\n", encoding="utf-8")


def main() -> int:
    falhas: list[str] = []

    def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
        print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" ({detalhe[:300]})"))
        if not certo:
            falhas.append(nome)

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp).resolve()
        p = raiz / "produto"
        p.mkdir()
        casa = raiz / "casa-de-mentira"
        casa.mkdir()
        (casa / CARIMBO.MARCA_DA_CASA_DE_MENTIRA).write_text("", encoding="utf-8")
        os.environ["DELTA11_PULSO_CASA"] = str(casa)  # este processo também lê a chave da casa de mentira
        montar_o_produto(p)
        chave_criada, criou = CARIMBO.criar_chave(ID_DO_PRODUTO)
        chave = CARIMBO.ler_chave(ID_DO_PRODUTO)
        conferir("a chave nasce na casa de mentira" + ("" if os.name == "nt" else ", com permissão 600"), criou and chave_criada.parent == casa / ".delta-11" / "chaves"
                 and (os.name == "nt" or stat.S_IMODE(chave_criada.stat().st_mode) == 0o600), oct(stat.S_IMODE(chave_criada.stat().st_mode)))  # o Windows não tem bits de permissão: a chave fica na pasta do usuário
        real = Path.home() / ".delta-11" / "chaves" / ID_DO_PRODUTO
        conferir("a casa de verdade não foi tocada", not real.exists())

        # A frase da trava, como o vigia a dá, para a mesma ação.
        def frase_do_vigia(papel: str, ferramenta: str, entrada: dict, cwd: str = "") -> str:
            codigo, saida = TRAVA_DO_PULSO.rodar(p, papel, ferramenta, entrada, cwd)
            return saida.strip() if codigo == 2 else ""

        servidor = Cliente(p, "--carimbo", chave=chave, casa=casa)
        try:
            inicio = servidor.pedir("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "pulso", "version": "1"}})
            servidor.enviar({"jsonrpc": "2.0", "method": "notifications/initialized"})
            lista = servidor.pedir("tools/list")
            nomes = {f["name"] for f in lista["result"]["tools"]}
            esperadas = {"ler", "buscar", "listar", "escrever", "editar", "terminal", "esteira", "caixa_do_produto", "relogio"}
            no_mac = SISTEMAS.qual() == "mac"
            conferir("o protocolo: initialize responde com o nome e as ferramentas, tools/list traz as ferramentas (a da tela só no Mac)",
                     inicio["result"]["serverInfo"]["name"] == "delta11" and "tools" in inicio["result"]["capabilities"]
                     and nomes == esperadas | ({"tela_do_app"} if no_mac else set()), str(nomes))
            da_esteira = [f for f in lista["result"]["tools"] if f["name"] == "esteira"][0]["description"]
            conferir("a descrição da ferramenta da esteira traz o `--entrar-aprovadas` do CRONOS (item 4)", '["cronos", "--entrar-aprovadas"]' in da_esteira, da_esteira)
            conferir("a ferramenta de ler declara que só lê", [f for f in lista["result"]["tools"] if f["name"] == "ler"][0]["annotations"]["readOnlyHint"] is True)
            desconhecida = servidor.pedir("tools/call", {"name": "apagar_tudo", "arguments": {}})
            conferir("ferramenta que não existe: erro do protocolo", "error" in desconhecida)
            servidor.enviar("isto não é JSON")
            conferir("JSON quebrado: erro do protocolo, e o servidor continua de pé", servidor.ler().get("error", {}).get("code") == -32700 and "result" in servidor.pedir("ping"))

            # ---------- quem pede ----------
            erro, texto = servidor.chamar("ler", {"caminho": "src/telas/inicio.js"})
            conferir("sem carimbo e sem papel confirmado: recusa", erro and "sem papel confirmado" in texto, texto)
            erro, texto = servidor.chamar("ler", {"caminho": "src/telas/inicio.js"}, papel="front")
            conferir("com o carimbo do FRONT: o FRONT lê o código dele", not erro and "console.log" in texto, texto)
            carimbo_repetido = CARIMBO.carimbar(chave, "front", "ler", {"caminho": "src/telas/inicio.js"})
            primeiro = servidor.chamar("ler", {"caminho": "src/telas/inicio.js"}, carimbo=carimbo_repetido)
            segundo = servidor.chamar("ler", {"caminho": "src/telas/inicio.js"}, carimbo=carimbo_repetido)
            conferir("o mesmo carimbo vale uma vez só: a segunda chamada recusa", not primeiro[0] and segundo[0] and "já foi usado" in segundo[1], str(segundo))
            carimbo_do_front = CARIMBO.carimbar(chave, "front", "ler", {"caminho": "src/telas/inicio.js"})
            do_atlas = "atlas" + carimbo_do_front[len("front"):]
            erro, texto = servidor.chamar("ler", {"caminho": "src/telas/inicio.js"}, carimbo=do_atlas)
            conferir("um carimbo do FRONT com o papel trocado para o ATLAS: recusa", erro and "não bate" in texto, texto)
            erro, texto = servidor.chamar("ler", {"caminho": "package.json"}, carimbo=CARIMBO.carimbar(chave, "front", "ler", {"caminho": "src/telas/inicio.js"}))
            conferir("um carimbo de outros argumentos: recusa", erro and "não bate" in texto, texto)
            erro, texto = servidor.chamar("buscar", {"padrao": "x"}, carimbo=CARIMBO.carimbar(chave, "front", "ler", {"padrao": "x"}))
            conferir("um carimbo de outra ferramenta: recusa", erro and "não bate" in texto, texto)
            outra_chave = bytes(reversed(chave))
            erro, texto = servidor.chamar("ler", {"caminho": "src/telas/inicio.js"}, carimbo=CARIMBO.carimbar(outra_chave, "front", "ler", {"caminho": "src/telas/inicio.js"}))
            conferir("um carimbo assinado com outra chave: recusa", erro and "não bate" in texto, texto)
            velho = CARIMBO.carimbar(chave, "front", "ler", {"caminho": "src/telas/inicio.js"}, nonce=CARIMBO.novo_nonce(agora=1_000_000_000))
            erro, texto = servidor.chamar("ler", {"caminho": "src/telas/inicio.js"}, carimbo=velho)
            conferir("um carimbo vencido: recusa", erro and "venceu" in texto, texto)
            erro, texto = servidor.chamar("ler", {"caminho": "src/telas/inicio.js"}, carimbo="lixo")
            conferir("um carimbo fora do formato: recusa", erro and "formato" in texto, texto)
            erro, texto = servidor.chamar("ler", {"caminho": "src/telas/inicio.js"}, carimbo=CARIMBO.carimbar(chave, "papel-que-nao-existe", "ler", {"caminho": "src/telas/inicio.js"}))
            conferir("um carimbo válido de um papel que o mapa não conhece: recusa (a trava barra papel desconhecido)", erro, texto)

            # ---------- a mesma frase da trava ----------
            erro, texto = servidor.chamar("ler", {"caminho": ".delta-11/cofre/chave.txt"}, papel="front")
            vigia = frase_do_vigia("front", "Read", {"file_path": str(p / ".delta-11/cofre/chave.txt")})
            conferir("o FRONT não abre o cofre, e a frase é a que o vigia dá", erro and "SEGREDO-DO-COFRE" not in texto and texto.strip() == vigia and "não lê `.delta-11/cofre/`" in texto, texto)
            erro, texto = servidor.chamar("ler", {"caminho": ".delta-11/cofre/chave.txt"}, papel="back")
            conferir("o BACK abre o cofre (a trava deixa)", not erro and "SEGREDO-DO-COFRE" in texto, texto)
            erro, texto = servidor.chamar("escrever", {"caminho": ".delta-11/luz.md", "conteudo": "x"}, papel="front")
            vigia = frase_do_vigia("front", "Write", {"file_path": str(p / ".delta-11/luz.md"), "content": "x"})
            conferir("o FRONT não escreve em .delta-11/: recusa com a frase do vigia, e o arquivo não nasce", erro and texto.strip() == vigia and vigia != "" and not (p / ".delta-11/luz.md").exists(), texto)
            erro, texto = servidor.chamar("escrever", {"caminho": "src/telas/novo.js", "conteudo": "export const a = 1;\n"}, papel="front")
            conferir("o FRONT escreve em src/: passa e o arquivo nasce", not erro and (p / "src/telas/novo.js").read_text(encoding="utf-8") == "export const a = 1;\n", texto)
            erro, texto = servidor.chamar("escrever", {"caminho": "banco/migracoes/2.sql", "conteudo": "x"}, papel="front")
            vigia = frase_do_vigia("front", "Write", {"file_path": str(p / "banco/migracoes/2.sql"), "content": "x"})
            conferir("o FRONT não escreve no território do VAULT: a frase é a do vigia", erro and texto.strip() == vigia and "não fica nas pastas do território de front" in texto, texto)
            erro, texto = servidor.chamar("escrever", {"caminho": "src/telas/../../.git/config", "conteudo": "x"}, papel="front")
            conferir("o FRONT não escreve no histórico do git (caminho com ../)", erro and "`.git/`" in texto and (p / ".git/config").read_text(encoding="utf-8") != "x", texto)
            erro, texto = servidor.chamar("editar", {"caminho": "src/telas/novo.js", "antigo": "a = 1", "novo": "a = 2"}, papel="front")
            conferir("o FRONT edita o código dele", not erro and (p / "src/telas/novo.js").read_text(encoding="utf-8") == "export const a = 2;\n", texto)
            erro, texto = servidor.chamar("editar", {"caminho": "src/telas/novo.js", "antigo": "nao existe", "novo": "b"}, papel="front")
            conferir("editar com um trecho que não existe: erro de uso, nada muda", erro and "não aparece" in texto and (p / "src/telas/novo.js").read_text(encoding="utf-8") == "export const a = 2;\n", texto)
            erro, texto = servidor.chamar("editar", {"caminho": ".claude/settings.json", "antigo": "{}", "novo": "{\"a\":1}"}, papel="front")
            conferir("o FRONT não edita a configuração do projeto", erro and "não escreve em `.claude/`" in texto and (p / ".claude/settings.json").read_text(encoding="utf-8") == "{}\n", texto)
            erro, texto = servidor.chamar("ler", {"caminho": 5}, papel="front")
            conferir("a ferramenta com argumento do tipo errado: erro de uso (e não derruba o servidor)", erro and "uso errado" in texto and "result" in servidor.pedir("ping"), texto)

            # ---------- buscar e listar: cada arquivo achado passa pela trava ----------
            erro, texto = servidor.chamar("buscar", {"padrao": "ISCA-DO-TESTE-GUARDADO"}, papel="cronos")
            conferir("o CRONOS busca na raiz: o teste guardado (que a trava não deixa ele ler) não vaza, e a busca avisa que omitiu",
                     not erro and "ISCA-DO-TESTE-GUARDADO" not in texto.replace("[", "") .split("omitido")[0] and "omitido" in texto, texto)
            erro, texto = servidor.chamar("buscar", {"padrao": "console\\.log"}, papel="cronos")
            conferir("o CRONOS busca na raiz: o que a trava deixa ler aparece, com arquivo e linha", not erro and "src/telas/inicio.js:1:console.log" in texto, texto)
            erro, texto = servidor.chamar("buscar", {"padrao": "SEGREDO", "caminho": ".delta-11/cofre"}, papel="front")
            conferir("o FRONT busca dentro do cofre: a trava recusa a busca, com a frase do vigia", erro and texto.strip() == frase_do_vigia("front", "Grep", {"pattern": "SEGREDO", "path": str(p / ".delta-11/cofre")}) and "SEGREDO-DO-COFRE" not in texto, texto)
            erro, texto = servidor.chamar("listar", {"padrao": "*", "caminho": ".delta-11/teste-guardado"}, papel="cronos")
            conferir("o CRONOS lista a pasta do teste guardado: a trava recusa a lista (a pasta é de um lugar que ele não lê), e o arquivo não aparece",
                     erro and "não lê `.delta-11/teste-guardado/`" in texto and "camada-1.md" not in texto, texto)
            erro, texto = servidor.chamar("listar", {"padrao": "*", "caminho": ".delta-11/regras"}, papel="cronos")
            conferir("o CRONOS lista uma pasta que a trava deixa: o arquivo aparece", not erro and ".delta-11/regras/enderecos.txt" in texto, texto)
            erro, texto = servidor.chamar("listar", {"padrao": "**/*.md"}, papel="cronos")
            conferir("o CRONOS lista a raiz toda: a trava recusa, com a frase do vigia", erro and texto.strip() == frase_do_vigia("cronos", "Glob", {"pattern": "**/*.md"}), texto)
            erro, texto = servidor.chamar("listar", {"padrao": "src/**/*.js"}, papel="front")
            conferir("o FRONT lista o código dele", not erro and "src/telas/inicio.js" in texto, texto)

            # ---------- o terminal ----------
            erro, texto = servidor.chamar("terminal", {"comando": "echo oi"}, papel="atlas")
            conferir("o ATLAS tem o terminal livre (2026-11-28): um comando roda", not erro and "oi" in texto, texto)
            erro, texto = servidor.chamar("terminal", {"comando": "echo anotacao > anotacao-do-atlas.txt"}, papel="atlas")
            conferir("o terminal livre do ATLAS grava na pasta do produto", not erro and (p / "anotacao-do-atlas.txt").is_file(), texto)
            (p / "anotacao-do-atlas.txt").unlink(missing_ok=True)
            erro, texto = servidor.chamar("terminal", {"comando": "git commit -am x"}, papel="atlas")
            conferir("mas o ATLAS não mexe na história do git: recusa com a frase da trava", erro and "TRAVA DO DELTA-11" in texto and "história do git" in texto, texto)
            portas = "python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py"
            erro, texto = servidor.chamar("terminal", {"comando": f"{portas} acao-que-nao-existe"}, papel="atlas")
            conferir("as portas do ATLAS rodam pelo terminal dele, fora do cercado: a resposta é a das portas (a ação que não existe diz as que existem)",
                     "Ação que não existe" in texto and "repositorio" in texto, texto)
            erro, texto = servidor.chamar("terminal", {"comando": f"{portas} disco"}, papel="cronos")
            conferir("o CRONOS não usa as portas do ATLAS: recusa com a frase da trava", erro and "não usa as portas do ATLAS" in texto, texto)
            erro, texto = servidor.chamar("terminal", {"comando": "echo conserto > src/telas/inicio.js"}, papel="destruidor")
            vigia = frase_do_vigia("destruidor", "Bash", {"command": "echo conserto > src/telas/inicio.js"})
            conferir("o Destruidor (terminal vigiado) não grava pelo terminal: a frase é a do vigia", erro and texto.strip() == vigia and "vigiado" in texto, texto)
            if no_mac or SISTEMAS.qual() == "linux":  # 05/12: o Linux tem a caixa dele (o bubblewrap), com o mesmo desenho da do Mac
                erro, texto = servidor.chamar("terminal", {"comando": "echo dentro > src/telas/da-caixa.txt && cat src/telas/da-caixa.txt"}, papel="front")
                preso = "caixa de areia do Claude Code" in texto
                if preso:
                    conferir("o pulso roda fora da caixa de areia do Claude Code (o terminal do servidor precisa dela livre)", False, texto)
                else:
                    conferir("o FRONT roda um comando no terminal: grava no produto, dentro da caixa", not erro and "dentro" in texto and (p / "src/telas/da-caixa.txt").exists(), texto)
                    erro, texto = servidor.chamar("terminal", {"comando": "sh -c 'echo x > .git/prova-do-pulso'"}, papel="front")
                    conferir("o terminal do FRONT roda, mas a caixa não deixa gravar em .git/ (o comando falha e o arquivo não nasce)",
                             erro and not (p / ".git/prova-do-pulso").exists() and "TRAVA DO DELTA-11" not in texto and "saiu com código" in texto, texto)
                    erro, texto = servidor.chamar("terminal", {"comando": "sh -c 'echo x > .delta-11/prova-do-pulso'"}, papel="front")
                    conferir("o terminal do FRONT não grava em .delta-11/ (a caixa recusa)", erro and not (p / ".delta-11/prova-do-pulso").exists(), texto)
                    erro, texto = servidor.chamar("terminal", {"comando": "sh -c 'echo x > .claude/prova-do-pulso'"}, papel="front")
                    conferir("o terminal do FRONT não grava em .claude/ (a caixa recusa)", erro and not (p / ".claude/prova-do-pulso").exists(), texto)
                    erro, texto = servidor.chamar("terminal", {"comando": "sh -c 'cat \"$HOME/.ssh/id_ed25519\" 2>&1; ls \"$HOME/.delta-11\" 2>&1; echo fim'"}, papel="front")
                    conferir("o terminal do FRONT não lê segredos do computador (nem a casa do Delta-11)", "BEGIN" not in texto and ("denied" in texto or "not permitted" in texto or "No such" in texto), texto)
                    erro, texto = servidor.chamar("terminal", {"comando": "sleep 5", "tempo_limite": 1}, papel="front")
                    conferir("o comando que passa do tempo limite é encerrado", erro and "tempo limite" in texto, texto)
                    erro, texto = servidor.chamar("caixa_do_produto", {"argumentos": ["echo", "dentro-da-caixa-do-produto"]}, papel="front")
                    conferir("a caixa do produto roda pelo servidor (fora da caixa do terminal, como o Claude Code a roda)", not erro and "dentro-da-caixa-do-produto" in texto, texto)
                    erro, texto = servidor.chamar("caixa_do_produto", {"argumentos": ["olhar", "echo", "x"]}, papel="front")
                    conferir("a caixa do produto com a palavra `olhar` não é o terminal vigiado do FRONT: roda, e grava só no produto", not erro or "TRAVA DO DELTA-11" in texto, texto)
            elif os.name == "nt":
                print("  pulado — o terminal do FRONT no Windows roda no cercado (srt), com roteiros de PowerShell: provado por provar-juncao-windows.py")
            else:
                erro, texto = servidor.chamar("terminal", {"comando": "echo oi"}, papel="front")
                conferir("num sistema sem caixa, o terminal recusa (o Delta-11 roda no Mac, no Windows e no Linux)", erro and "não existe" in texto, texto)

            # ---------- a esteira ----------
            erro, texto = servidor.chamar("esteira", {"argumentos": ["engine", "src/servidor/rota.js"]}, papel="front")
            vigia = frase_do_vigia("front", "Bash", {"command": "sh esteira engine src/servidor/rota.js"})
            conferir("o FRONT entrega com o nome do ENGINE: recusa com a frase do vigia", erro and texto.strip() == vigia and "entrega com o próprio nome" in texto, texto)
            if os.name == "nt":
                print("  pulado — a esteira de mentira (um roteiro sh do produto de teste): no Windows o servidor roda o programa Python da esteira, provado nos casos (Junção) abaixo e em provar-juncao-windows.py")
            else:
                erro, texto = servidor.chamar("esteira", {"argumentos": ["front", "src/telas/inicio.js"]}, papel="front")
                conferir("o FRONT entrega com o próprio nome: a esteira roda (aqui, a de mentira do produto)", not erro, texto)
                (p / "esteira").write_text("#!/bin/sh\nfor a; do printf '[%s]\\n' \"$a\"; done\n", encoding="utf-8")  # a esteira de mentira passa a dizer o que recebeu
                erro, texto = servidor.chamar("esteira", {"argumentos": ["front", "a.js; echo EMENDADO"]}, papel="front")
                conferir("a esteira com um argumento que tenta emendar outro comando: vai entre aspas e chega à esteira como um argumento só",
                         not erro and texto.splitlines() == ["[front]", "[a.js; echo EMENDADO]"], texto)
            erro, texto = servidor.chamar("esteira", {"argumentos": ["front", "src/a.js"]}, papel="selador")
            conferir("o Selador não entrega à esteira", erro and "não entrega à esteira" in texto, texto)
            erro, texto = servidor.chamar("esteira", {"argumentos": ["front", "a'b"]}, papel="front")
            conferir("a esteira com aspa simples no argumento: erro de uso, nada roda", erro and "aspa" in texto, texto)

            # ---------- o relógio ----------
            erro, texto = servidor.chamar("relogio", {}, papel="front")
            conferir("o relógio responde ao FRONT sem erro, e com a hora (a issue #13: quem tem terminal também recebe a hora pelo relógio)",
                     not erro and re.search(r"Hora agora \(motor do Delta-11\): \d{4}-\d\d-\d\d \d\d:\d\d", texto) is not None, texto)
        finally:
            servidor.encerrar()

        # ---------- sem papel nenhum ----------
        sem = Cliente(p, casa=casa)
        try:
            sem.pedir("initialize", {"protocolVersion": "2025-06-18"})
            erro, texto = sem.chamar("ler", {"caminho": "src/telas/inicio.js"}, papel="front")
            conferir("sem --carimbo: o servidor recusa tudo (nenhum papel confirmado)", erro and "sem papel" in texto, texto)
        finally:
            sem.encerrar()

        # ---------- a chave com permissão aberta, ou sumida ----------
        if os.name == "nt":
            print("  pulado — a chave com permissão aberta: o Windows não tem bits de permissão (a chave fica na pasta do usuário, que só ele lê)")
        else:
            os.chmod(chave_criada, 0o644)
            aberta = Cliente(p, "--carimbo", chave=chave, casa=casa)
            try:
                aberta.pedir("initialize", {"protocolVersion": "2025-06-18"})
                erro, texto = aberta.chamar("ler", {"caminho": "src/telas/inicio.js"}, papel="front")
                conferir("a chave com permissão aberta: o servidor não confia nela e recusa tudo", erro and "permissão aberta" in texto, texto)
            finally:
                aberta.encerrar()
            os.chmod(chave_criada, 0o600)
        chave_criada.rename(chave_criada.with_name("guardada"))
        sumida = Cliente(p, "--carimbo", chave=chave, casa=casa)
        try:
            sumida.pedir("initialize", {"protocolVersion": "2025-06-18"})
            erro, texto = sumida.chamar("ler", {"caminho": "src/telas/inicio.js"}, papel="front")
            conferir("a chave que não existe: o servidor recusa tudo (falha fechada)", erro and "chave" in texto, texto)
        finally:
            sumida.encerrar()
        chave_criada.with_name("guardada").rename(chave_criada)

        # ---------- o servidor guarda a chave só de quando subiu ----------
        lida_uma_vez = Cliente(p, "--carimbo", chave=chave, casa=casa)
        try:
            lida_uma_vez.pedir("initialize", {"protocolVersion": "2025-06-18"})
            chave_criada.write_text("0" * 64 + "\n", encoding="utf-8")  # trocar a chave depois não vale para quem já subiu
            erro, texto = lida_uma_vez.chamar("ler", {"caminho": "src/telas/inicio.js"}, papel="front")
            conferir("a chave é lida uma vez, ao subir: trocar o arquivo depois não muda o que o servidor aceita", not erro and "console.log" in texto, texto)
        finally:
            lida_uma_vez.encerrar()

        # ---------- Etapa 1 — Codex: a tela do app (nunca abre janela: toda chamada abaixo é recusada antes de rodar) ----------
        sistema_real = SISTEMAS.qual()
        chave_da_tela = CARIMBO.ler_chave(ID_DO_PRODUTO)  # a chave do arquivo agora (o caso acima a trocou de propósito): é com ela que o servidor novo confere
        servidor_do_front = Cliente(p, "--carimbo", chave=chave_da_tela, casa=casa)
        servidor_do_revisor = Cliente(p, "--carimbo", chave=chave_da_tela, casa=casa)
        try:
            for cliente in (servidor_do_front, servidor_do_revisor):
                cliente.pedir("initialize", {"protocolVersion": "2025-06-18"})
                cliente.enviar({"jsonrpc": "2.0", "method": "notifications/initialized"})
            if sistema_real == "mac":
                erro, texto = servidor_do_front.chamar("tela_do_app", {"argumentos": ["ver"]}, papel="front")
                conferir("a tela do app: o FRONT (papel sem a ferramenta) é recusado, com a frase da trava", erro and "não usa a tela do app" in texto and "TRAVA DO DELTA-11" in texto, texto)
                erro, texto = servidor_do_revisor.chamar("terminal", {"comando": TRAVA_DO_PULSO_TELA + " ver && ls"}, papel="revisor")
                conferir("a tela do app emendada a outro comando na mesma linha é recusada (tem de estar sozinha)", erro and "sozinha na linha" in texto, texto)
                erro, texto = servidor_do_revisor.chamar("terminal", {"comando": "cd src && " + TRAVA_DO_PULSO_TELA + " ver"}, papel="revisor")
                conferir("a tela do app depois de um `cd` na mesma linha é recusada (tem de estar sozinha)", erro and "sozinha na linha" in texto, texto)
                erro, texto = servidor_do_revisor.chamar("tela_do_app", {"argumentos": ["abrir"]}, papel="revisor")
                conferir("a tela do app do Revisor num produto sem `app:` em esteira-comandos.txt (e sem a liberação do dono) é recusada pelo próprio programa da tela, antes de abrir qualquer janela",
                         erro and ("tela-liberada" in texto or "não declara o app" in texto), texto)
            else:
                conferir("a tela do app não é uma ferramenta do servidor fora do Mac", "tela_do_app" not in {f["name"] for f in servidor_do_revisor.pedir("tools/list")["result"]["tools"]})
        finally:
            servidor_do_front.encerrar()
            servidor_do_revisor.encerrar()
        # Fora do Mac (o computador do pulso é um Mac: o sistema é trocado só dentro deste processo, para a conta do servidor).
        servidor_de_mentira = carregar("servidor_do_pulso_fora_do_mac", GANCHOS / "servidor-mcp.py")
        servidor_de_mentira.SISTEMAS.qual = lambda *a, **k: "linux"
        fora_do_mac = servidor_de_mentira.Servidor(p, "revisor", False)
        resposta = fora_do_mac.tratar({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "tela_do_app", "arguments": {"argumentos": ["ver"]}}})
        conferir("fora do Mac a tela do app nem está na lista de ferramentas, e chamá-la dá erro",
                 "tela_do_app" not in fora_do_mac.nomes and ("error" in resposta or resposta.get("result", {}).get("isError")), str(resposta)[:300])
        try:
            fora_do_mac.ferramenta_tela_do_app("revisor", {"argumentos": ["ver"]})
            certo = False
        except servidor_de_mentira.Recusado as recusa:
            certo = "só existe no Mac" in str(recusa)
        conferir("fora do Mac a função da tela do app recusa com a frase \"só existe no Mac\" (nada roda)", certo)

        # A issue #7 (18/12): no Windows, a caixa do produto roda os programas do motor que só leem ou preparam (`olhar conferencia`, `olhar fruto`...),
        # fora do cercado e pelo Python deste servidor; o produto (um comando qualquer) continua recusado, com a frase do que fazer.
        servidor_do_windows = carregar("servidor_do_pulso_no_windows", GANCHOS / "servidor-mcp.py")
        servidor_do_windows.SISTEMAS.qual = lambda *a, **k: "windows"
        no_windows = servidor_do_windows.Servidor(p, "revisor", False)
        caixa_do_mapa = "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py"
        no_windows.mapa = lambda: {"agentes": {"revisor": {"terminal": "vigiado"}}, "caixa_do_produto": caixa_do_mapa}
        no_windows.conferir = lambda *a, **k: None  # a trava do PowerShell só confere no Windows; aqui se prova o que o servidor faz depois dela
        no_windows.conferir_o_sistema = lambda *a, **k: None
        rodados = []
        no_windows.executar = lambda argv, pasta, ambiente, tempo: rodados.append(argv) or "rodou"
        for pedido in (["olhar", "conferencia", "camada-2"], ["olhar", "fruto", "3"], ["olhar", "conferencia", "--rascunho-do-estado", "camada-2"], ["olhar", "--raiz", "x", "fruto", "2"]):
            resposta = no_windows.rodar_no_windows("revisor", caixa_do_mapa + " " + " ".join(pedido), p, 60)
            conferir(f"(3W, #7) no Windows, `caixa-do-produto.py {' '.join(pedido)}` roda fora do cercado, pelo Python do servidor",
                     resposta == "rodou" and rodados[-1] == [sys.executable, "-I", "-B", ".claude/hooks/delta-11/caixa-do-produto.py", *pedido], repr(rodados[-1:]))
        try:
            no_windows.rodar_no_windows("revisor", caixa_do_mapa + " npm test", p, 60)
            certo, frase = False, ""
        except servidor_do_windows.Recusado as recusa:
            certo, frase = "roda direto no terminal" in str(recusa) and "conferencia" in str(recusa), str(recusa)
        conferir("(3W, #7) no Windows, um comando do produto pela caixa (`npm test`) segue recusado, com a frase do que fazer (rodar no terminal, o cercado)", certo, frase)
        fonte_da_caixa = (GANCHOS / "caixa-do-produto.py").read_text(encoding="utf-8")
        conferir("(3W, #7) e a própria caixa, chamada direto no Windows com um comando do produto, recusa (sem caixa, ele rodaria solto)",
                 'SISTEMAS.qual() == "windows" and not automacao_no_github()' in fonte_da_caixa)

        # ---------- Cópias pela esteira (Codex): o CRONOS pede a cópia pelo servidor, e a cópia nova tem a proteção das cópias do Claude Code ----------
        # Um produto à parte, com um git de verdade e a esteira de verdade (a esteira do `p` acima é a de mentira, que só diz "entrou").
        q = raiz / "da-esteira" / "produto"  # a pasta de cima é só dele (o `preparar` põe um processo falso ao lado do produto)
        q.mkdir(parents=True)
        montar_o_produto(q)
        ambiente_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        id_da_esteira = ID_DO_PRODUTO[:-1] + "2"  # um produto, uma chave (a do `p` foi trocada de propósito no caso acima)
        CARIMBO.criar_chave(id_da_esteira)
        chave_da_esteira = CARIMBO.ler_chave(id_da_esteira)
        (q / ".delta-11" / "motor" / "VERSAO").write_text(json.dumps({"id": id_da_esteira, "motor": TRAVA_DO_PULSO.PROGRAMA, "sistema": SISTEMAS.qual()}) + "\n", encoding="utf-8")
        shutil.copy2(MOTOR / "esteira" / "esteira.py", q / ".claude" / "hooks" / "delta-11" / "esteira.py")
        shutil.copy2(MOTOR / "ganchos" / "segredos.py", q / ".claude" / "hooks" / "delta-11" / "segredos.py")  # a procura de segredos (19/12)
        shutil.copy2(MOTOR / "esteira" / "esteira", q / "esteira")
        for argumentos_do_git in (("config", "user.name", "pulso"), ("config", "user.email", "pulso@exemplo.invalid"), ("config", "core.hooksPath", "/dev/null"),
                                  ("checkout", "-q", "-b", "main"), ("add", "-A"), ("commit", "-q", "-m", "Delta-11: instalado")):
            subprocess.run(["git", "-C", str(q), *argumentos_do_git], check=True, capture_output=True, env=ambiente_git)
        servidor_do_cronos = Cliente(q, "--carimbo", chave=chave_da_esteira, casa=casa)
        try:
            servidor_do_cronos.pedir("initialize", {"protocolVersion": "2025-06-18"})
            servidor_do_cronos.enviar({"jsonrpc": "2.0", "method": "notifications/initialized"})
            erro, texto = servidor_do_cronos.chamar("esteira", {"argumentos": ["front", "--nova-copia", "cand-do-servidor"]}, papel="front")
            conferir("o FRONT não pede cópia de candidata pelo servidor: recusa com a frase do vigia, e a cópia não nasce",
                     erro and "não cria cópias de candidata" in texto and not (q / ".claude/worktrees/cand-do-servidor").exists(), texto)
            erro, texto = servidor_do_cronos.chamar("terminal", {"comando": "echo oi"}, papel="cronos")
            conferir("o CRONOS tem o terminal vigiado (2026-11-21): um comando de olhar roda", not erro and "oi" in texto, texto)
            erro, texto = servidor_do_cronos.chamar("terminal", {"comando": "sh esteira cronos --nova-copia cand-do-servidor && echo oi"}, papel="cronos")
            conferir("o CRONOS não emenda outro comando ao pedido da cópia pelo terminal: recusado, e a cópia não nasce",
                     erro and "terminal" in texto and not (q / ".claude/worktrees/cand-do-servidor").exists(), texto)
            erro, texto = servidor_do_cronos.chamar("esteira", {"argumentos": ["cronos", "--nova-copia", "cand-do-servidor"]}, papel="cronos")
            conferir("o CRONOS pede a cópia pela ferramenta da esteira do servidor (sem ter terminal): a cópia nasce e o caminho volta",
                     not erro and "CAMINHO: .claude/worktrees/cand-do-servidor" in texto and (q / ".claude/worktrees/cand-do-servidor/src/telas/inicio.js").is_file(), texto)
            erro, texto = servidor_do_cronos.chamar("esteira", {"argumentos": ["cronos", "--nova-copia", "cand-do-servidor"]}, papel="cronos")
            conferir("o CRONOS pede de novo o mesmo nome: a esteira recusa (já existe)", erro and "já existe" in texto, texto)
            erro, texto = servidor_do_cronos.chamar("esteira", {"argumentos": ["cronos", "--nova-copia", "../fora"]}, papel="cronos")
            conferir("o CRONOS pede a cópia com um nome que sai da pasta: a trava recusa, nada nasce", erro and "exatamente assim" in texto and not (q / ".claude/fora").exists(), texto)
            erro, texto = servidor_do_cronos.chamar("esteira", {"argumentos": ["cronos", "--nova-copia", "outra", "src/telas/inicio.js"]}, papel="cronos")
            conferir("o CRONOS pede a cópia com um arquivo junto (a linha vira outro comando): a trava recusa", erro and "exatamente assim" in texto, texto)
            # A cópia nova tem a proteção das cópias do Claude Code: a candidata trabalha com `pasta` = a cópia (a trava trata a cópia como a pasta dela); o FRONT escreve o código dela, e não escreve em `.delta-11/`, `.claude/` nem `.git` dela.
            erro, texto = servidor_do_cronos.chamar("escrever", {"caminho": ".claude/worktrees/cand-do-servidor/.delta-11/luz.md", "conteudo": "x"}, papel="front")
            conferir("o FRONT não escreve na cópia que a esteira criou pelo caminho da raiz: recusa, e o arquivo não nasce",
                     erro and "não escreve em `.claude/`" in texto and not (q / ".claude/worktrees/cand-do-servidor/.delta-11/luz.md").exists(), texto)
            for nome_do_lugar, caminho_no_lugar, frase_do_lugar in (("`.delta-11/`", ".delta-11/luz.md", "não escreve em `.delta-11/"), ("`.claude/`", ".claude/settings.json", "não escreve em `.claude/`"),
                                                                 ("`.git`", ".git", "não escreve em `.git/`")):
                erro, texto = servidor_do_cronos.chamar("escrever", {"caminho": caminho_no_lugar, "conteudo": "gitdir: /outro", "pasta": ".claude/worktrees/cand-do-servidor"}, papel="front")
                conferir(f"o FRONT que trabalha com `pasta` = a cópia que a esteira criou não escreve em {nome_do_lugar} dela (a frase é a da trava)", erro and frase_do_lugar in texto and "TRAVA DO DELTA-11" in texto, texto)
            conferir("e o arquivo que liga a cópia ao histórico (`.git`) continua como a esteira o deixou, e `.delta-11/` não nasceu na cópia",
                     (q / ".claude/worktrees/cand-do-servidor/.git").read_text(encoding="utf-8").startswith("gitdir: ") and not (q / ".claude/worktrees/cand-do-servidor/.delta-11/luz.md").exists()
                     and (q / ".claude/worktrees/cand-do-servidor/.claude/settings.json").read_text(encoding="utf-8") == "{}\n", "")
            erro, texto = servidor_do_cronos.chamar("escrever", {"caminho": "src/telas/da-candidata-2.js", "conteudo": "export const c = 2;\n", "pasta": ".claude/worktrees/cand-do-servidor"}, papel="front")
            conferir("o FRONT que trabalha com `pasta` = a cópia que a esteira criou escreve o código dele nela, e a pasta principal não muda",
                     not erro and (q / ".claude/worktrees/cand-do-servidor/src/telas/da-candidata-2.js").is_file() and not (q / "src/telas/da-candidata-2.js").exists(), texto)
        finally:
            servidor_do_cronos.encerrar()

    # Junção do Windows: a esteira sem `sh`. O servidor do Windows a roda pelo Python direto, com a mesma regra do `esteira` da raiz: o programa do ÚLTIMO COMMIT (copiado para
    # `esteira-programa-*`, que ele mesmo apaga na partida), senão o da pasta, senão recusa. O método é puro: roda aqui também.
    with tempfile.TemporaryDirectory() as tmp_esteira:
        servidor_da_esteira = carregar("servidor_da_esteira_do_pulso", GANCHOS / "servidor-mcp.py")
        conferir("o argumento que tenta emendar outro comando entra na linha do terminal entre aspas, como uma palavra só (vale em todo sistema)",
                 servidor_da_esteira.argumento_do_terminal("a.js; echo EMENDADO") == "'a.js; echo EMENDADO'", servidor_da_esteira.argumento_do_terminal("a.js; echo EMENDADO"))
        sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        e = Path(tmp_esteira).resolve() / "produto da esteira"
        ganchos_e = e / ".claude" / "hooks" / "delta-11"
        ganchos_e.mkdir(parents=True)
        shutil.copy2(MOTOR / "esteira" / "esteira.py", ganchos_e / "esteira.py")
        shutil.copy2(MOTOR / "ganchos" / "segredos.py", ganchos_e / "segredos.py")  # a procura de segredos (19/12)
        shutil.copytree(MOTOR / "sistemas", ganchos_e / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))
        for args in (("init", "-q", "-b", "main"), ("config", "user.name", "pulso"), ("config", "user.email", "p@x"), ("add", "-A"), ("commit", "-q", "-m", "esteira")):
            subprocess.run(["git", "-C", str(e), *args], capture_output=True, env=sem_git, check=True)
        versao_do_commit = (ganchos_e / "esteira.py").read_bytes()
        (ganchos_e / "esteira.py").write_text("raise SystemExit(7)  # trocado na pasta depois do commit: a esteira não pode rodar isto\n", encoding="utf-8")
        argv, ambiente_da_esteira = servidor_da_esteira.Servidor.esteira_pelo_python(["--help"], e, sem_git)
        copia = Path(argv[3])
        conferir("(Junção) a esteira sem `sh`: o servidor roda o programa do ÚLTIMO COMMIT (copiado para `esteira-programa-*.py`, isolado `-I -B`), não o da pasta",
                 argv[:3] == [sys.executable, "-I", "-B"] and copia.name.startswith("esteira-programa-") and copia.read_bytes() == versao_do_commit
                 and ambiente_da_esteira["DELTA11_ESTEIRA_COPIA"] == str(copia) and argv[4:] == ["--help"], argv)
        rodou = subprocess.run(argv, cwd=e, env=ambiente_da_esteira, capture_output=True, text=True, encoding="utf-8", errors="replace")
        conferir("(Junção) ... a esteira roda (o uso é dito, saída 1, não o `SystemExit(7)` da pasta) e a cópia temporária some sozinha", rodou.returncode == 1 and "RECUSOU: uso:" in rodou.stdout and not copia.exists(),
                 (rodou.returncode, rodou.stdout[-200:], rodou.stderr[-200:]))
        sem_commit = Path(tmp_esteira).resolve() / "produto sem commit do programa"
        (sem_commit / ".claude" / "hooks" / "delta-11").mkdir(parents=True)
        for args in (("init", "-q", "-b", "main"), ("config", "user.name", "pulso"), ("config", "user.email", "p@x"), ("commit", "-q", "--allow-empty", "-m", "vazio")):
            subprocess.run(["git", "-C", str(sem_commit), *args], capture_output=True, env=sem_git, check=True)
        (sem_commit / ".claude" / "hooks" / "delta-11" / "esteira.py").write_text("print('DA-PASTA')\n", encoding="utf-8")
        argv, ambiente_da_esteira = servidor_da_esteira.Servidor.esteira_pelo_python(["back", "a.txt"], sem_commit, sem_git)
        da_pasta = subprocess.run(argv, cwd=sem_commit, env=ambiente_da_esteira, capture_output=True, text=True, encoding="utf-8", errors="replace")
        conferir("(Junção) sem o programa no último commit, roda o da pasta (isolado, com os argumentos)", argv[:3] == [sys.executable, "-I", "-B"] and argv[3].endswith("esteira.py") and "DELTA11_ESTEIRA_COPIA" not in ambiente_da_esteira
                 and da_pasta.stdout.strip() == "DA-PASTA", (argv, da_pasta.stdout))
        (sem_commit / ".claude" / "hooks" / "delta-11" / "esteira.py").unlink()
        try:
            servidor_da_esteira.Servidor.esteira_pelo_python(["back", "a.txt"], sem_commit, sem_git)
            recusou_sem_programa = ""
        except servidor_da_esteira.Recusado as recusa:
            recusou_sem_programa = str(recusa)
        conferir("(Junção) sem o programa nem no commit nem na pasta, recusa dizendo o que falta (nunca roda outra coisa)", "não achei o programa da esteira" in recusou_sem_programa, recusou_sem_programa)

        # Defeito #1 (14/12): a esteira de um produto grande passava de 600 s e o servidor a matava sem recibo. O teto dela e o da caixa do produto
        # é o do conector (3600 s), o do terminal comum continua 600 s; e, ao passar do tempo, vem primeiro o aviso de encerrar (a esteira escreve o
        # recibo) e só depois da folga, a morte.
        conferir("a esteira e a caixa do produto têm o teto do conector (3600 s); o terminal comum continua com 600 s",
                 servidor_da_esteira.TEMPO_DA_ESTEIRA == 3600 and servidor_da_esteira.TEMPO_MAXIMO == 600
                 and (GANCHOS / "servidor-mcp.py").read_text(encoding="utf-8").count("TEMPO_DA_ESTEIRA, 1, TEMPO_DA_ESTEIRA") == 3,  # a esteira (pela ferramenta e pelo terminal) e a caixa
                 (servidor_da_esteira.TEMPO_DA_ESTEIRA, servidor_da_esteira.TEMPO_MAXIMO))
        conferir("as portas do ATLAS pelo terminal têm o mesmo teto longo (a faxina do disco e a atualização não são cortadas no meio)",
                 "or trava.CHAMA_AS_PORTAS.search(cru):" in (GANCHOS / "servidor-mcp.py").read_text(encoding="utf-8"), "a condição do terminal não cita as portas")
        recibo = Path(tmp_esteira) / "recebe-o-aviso.py"
        recibo.write_text("import signal, sys, time\n"
                          "def avisado(numero, quadro):\n    print('RECIBO: encerrada de fora', flush=True)\n    sys.exit(3)\n"
                          "for nome in ('SIGTERM', 'SIGBREAK'):\n    if hasattr(signal, nome):\n        signal.signal(getattr(signal, nome), avisado)\n"
                          "print('comecou', flush=True)\ntime.sleep(60)\n", encoding="utf-8")
        comeco = time.time()
        try:
            servidor_da_esteira.Servidor.executar([sys.executable, "-I", str(recibo)], Path(tmp_esteira), sem_git, 2)
            cortado = ""
        except servidor_da_esteira.Recusado as recusa:
            cortado = str(recusa)
        demorou = time.time() - comeco
        if os.name == "nt":  # o aviso no Windows é o CTRL_BREAK, que só chega quando há console: sem ele, a folga e o taskkill encerram do mesmo jeito
            conferir("passou do tempo: o comando é encerrado com o aviso do tempo limite (no Windows, com o CTRL_BREAK quando há console)",
                     "tempo limite de 2 s" in cortado and demorou < 2 + servidor_da_esteira.FOLGA_PARA_O_RECIBO + 15, (cortado[-300:], demorou))
            print("  (aviso: no Windows o recibo " + ("chegou" if "RECIBO" in cortado else "não chegou (sem console)") + ")")
        else:
            conferir("passou do tempo: primeiro o aviso de encerrar, e o comando ainda escreve o recibo antes de sair (a esteira diz onde parou)",
                     "RECIBO: encerrada de fora" in cortado and "tempo limite de 2 s" in cortado and demorou < 15, (cortado[-300:], demorou))

    if falhas:
        print(f"PULSO DO SERVIDOR FALHOU — {len(falhas)} caso(s): " + "; ".join(falhas))
        return 1
    print("PULSO DO SERVIDOR OK — sem papel nada passa; o carimbo vale uma vez; cada recusa traz a frase da trava; o terminal roda na caixa; a busca não vaza o que a trava fecha.")
    return 0


if __name__ == "__main__":
    try:
        codigo = main()
    finally:
        for processo in TRAVA_DO_PULSO.PROCESSOS:
            processo.kill()
    sys.exit(codigo)
