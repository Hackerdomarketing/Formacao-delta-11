#!/usr/bin/env python3
"""Prova do teste do GitHub do produto (a automação do repositório) na máquina onde roda: Linux, Mac ou Windows (05/12).

Monta um produto de mentira com o motor (a esteira, a caixa do produto, a gaveta dos sistemas), com `sistemas: linux, mac, windows`,
e confere, como o fluxo do GitHub faz:
  1. `sh esteira --maquinas` dá as três máquinas do GitHub, na ordem da linha;
  2. `sh esteira --automacao` aceita o commit que passou pela esteira e roda os testes do produto (pelo Python, nos três sistemas);
  3. recusa o commit com teste vermelho e o commit sem `Esteira: entrou`;
  4. a pasta instalada em OUTRO sistema: no GitHub (GITHUB_ACTIONS=true) passa, porque é a máquina do teste; fora dele, a caixa do produto
     a recusa (no Windows não há caixa do produto: o comando roda no PowerShell, e a conferência do sistema é a do servidor).
Uso: python3 provar-automacao.py   (sai com 1 se algo não sair como deve; o fluxo .github/workflows/prova-da-automacao.yml a roda nas três máquinas)
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if os.name == "nt":
    for _fluxo in (sys.stdout, sys.stderr):
        try:
            _fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass

MOTOR = Path(__file__).resolve().parent.parent
NO_GITHUB = os.environ.get("GITHUB_ACTIONS") == "true"
AQUI = {"Darwin": "mac", "Windows": "windows"}.get(platform.system(), "linux")
OUTRO = {"mac": "windows", "windows": "linux", "linux": "mac"}[AQUI]
AMBIENTE = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
AMBIENTE["PYTHONUTF8"] = "1"
ERROS: list[str] = []


def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
    print(("  ok — " if certo else "  ERRADO — ") + nome, flush=True)
    if not certo:
        ERROS.append(nome)
        if detalhe:
            print("    " + detalhe.strip().replace("\n", "\n    ")[-1500:], flush=True)


def git(p: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace", check=True).stdout


def escrever(p: Path, arquivo: str, texto: str) -> None:
    (p / arquivo).parent.mkdir(parents=True, exist_ok=True)
    with open(p / arquivo, "w", encoding="utf-8", newline="\n") as saida:  # o `newline` do write_text só existe do Python 3.10 em diante
        saida.write(texto)


def esteira(p: Path, *args: str) -> tuple[int, str]:
    sh = shutil.which("sh") or shutil.which("bash")
    feito = subprocess.run([sh, "esteira", *args], cwd=p, capture_output=True, text=True, env=AMBIENTE, timeout=600, encoding="utf-8", errors="replace")
    return feito.returncode, feito.stdout + feito.stderr


def ultima(saida: str) -> str:
    linhas = [l for l in saida.splitlines() if l.strip()]
    return linhas[-1] if linhas else ""


def commit(p: Path, arquivos: dict[str, str], mensagem: str) -> None:
    for arquivo, texto in arquivos.items():
        escrever(p, arquivo, texto)
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", mensagem)


def produto(base: Path, sistema_gravado: str) -> Path:
    p = base / f"produto-{sistema_gravado}"
    ganchos = p / ".claude/hooks/delta-11"
    ganchos.mkdir(parents=True)
    shutil.copy2(MOTOR / "ganchos" / "caixa-do-produto.py", ganchos)
    shutil.copy2(MOTOR / "agentes" / "lugares.json", ganchos)
    shutil.copytree(MOTOR / "sistemas", ganchos / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(MOTOR / "esteira" / "esteira.py", ganchos / "esteira.py")
    shutil.copy2(MOTOR / "ganchos" / "segredos.py", ganchos / "segredos.py")  # a procura de segredos, que a esteira carrega (19/12)
    shutil.copy2(MOTOR / "esteira" / "esteira", p / "esteira")
    escrever(p, ".gitignore", ".delta-11/esteira/\n")
    escrever(p, ".delta-11/motor/VERSAO", json.dumps({"delta11": "v7", "sistema": sistema_gravado}, indent=1) + "\n")
    python = "python" if AQUI == "windows" else "python3"  # o nome do Python em cada máquina (o comando é do produto, como o `npm test` de um site)
    escrever(p, "esteira-comandos.txt", f"testar: {python} testes/rodar.py\ntestes: testes/\nsistemas: linux, mac, windows\n")
    escrever(p, "testes/rodar.py", "import pathlib, sys\nsys.exit(0 if pathlib.Path('src/app.txt').read_text().startswith('BOM') else 1)\n")
    escrever(p, "src/app.txt", "BOM 1\n")
    git(p, "init", "-q", "-b", "main")
    git(p, "config", "user.name", "prova")
    git(p, "config", "user.email", "prova@exemplo.invalid")
    git(p, "config", "core.autocrlf", "false")
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", "Delta-11 v7 instalado\n\nDelta-11: instalado")
    return p


def main() -> int:
    print(f"Prova do teste do GitHub do produto, nesta máquina ({AQUI}{', no GitHub' if NO_GITHUB else ', fora do GitHub'}):", flush=True)
    if not (shutil.which("sh") or shutil.which("bash")):
        print("  ERRADO — sem `sh` nesta máquina: o fluxo do GitHub roda `sh esteira` (no Windows, o bash do Git)")
        return 1
    with tempfile.TemporaryDirectory(prefix="prova-automacao-") as pasta:
        base = Path(pasta)
        p = produto(base, AQUI)
        codigo, saida = esteira(p, "--maquinas")
        conferir("`sh esteira --maquinas` dá as três máquinas do GitHub, na ordem da linha `sistemas:`",
                 codigo == 0 and ultima(saida) == '["ubuntu-latest", "macos-latest", "windows-latest"]', saida)
        commit(p, {"src/app.txt": "BOM 2\n"}, "front: src/app.txt\n\nEsteira: entrou")
        r = esteira(p, "--automacao", "HEAD~1..HEAD")
        conferir("a automação aceita o commit da esteira e roda os testes do produto", r[0] == 0 and ultima(r[1]) == "ENTROU", r[1])
        commit(p, {"src/app.txt": "RUIM\n"}, "front: src/app.txt\n\nEsteira: entrou")
        r = esteira(p, "--automacao", "HEAD~1..HEAD")
        conferir("a automação recusa o commit com teste vermelho", r[0] == 1 and ultima(r[1]).startswith("RECUSOU:") and "teste vermelho" in ultima(r[1]), r[1])
        commit(p, {"src/app.txt": "BOM 3\n"}, "front: commit direto")
        r = esteira(p, "--automacao", "HEAD~1..HEAD")
        conferir("a automação recusa o commit que não passou pela esteira", r[0] == 1 and "sem `Esteira: entrou`" in ultima(r[1]), r[1])

        outro = produto(base, OUTRO)
        commit(outro, {"src/app.txt": "BOM 4\n"}, "front: src/app.txt\n\nEsteira: entrou")
        r = esteira(outro, "--automacao", "HEAD~1..HEAD")
        if NO_GITHUB:
            conferir(f"no GitHub, a pasta instalada em outro sistema ({OUTRO}) passa pela automação", r[0] == 0 and ultima(r[1]) == "ENTROU", r[1])
        elif AQUI == "windows":
            print("  pulado — fora do GitHub no Windows: não há caixa do produto (a conferência do sistema da pasta é a do servidor)")
        else:
            conferir(f"fora do GitHub, a pasta instalada em outro sistema ({OUTRO}) é recusada pela caixa do produto",
                     r[0] == 1 and "instalada em outro sistema" in r[1], r[1])
    if ERROS:
        print(f"PROVA DA AUTOMAÇÃO FALHOU — {len(ERROS)} caso(s)")
        return 1
    print("PROVA DA AUTOMAÇÃO OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
