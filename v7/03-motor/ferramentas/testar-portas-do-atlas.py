#!/usr/bin/env python3
"""Pulso das portas do ATLAS (ganchos/portas-do-atlas.py): o disco e o GitHub, que a caixa de areia não alcança.

Numa casa de mentira (DELTA11_PULSO_CASA, com a marca `.pulso-de-mentira`: a casa de verdade não é tocada) e com um `gh` de mentira (DELTA11_PULSO_GH):
`disco` mostra o espaço livre e só as sobras que existem; `liberar-disco` apaga só as pedidas, recusa nome que não conhece e não segue atalho;
`repositorio` cria PRIVADO com o login da conta dita (o `gh auth token --user`, sem trocar a conta ativa) e nunca imprime a chave; sem o `gh`,
ensina o site; com a conta fora do `gh`, ensina o `gh auth login`; o que já existe não é erro.
Uso: python3 testar-portas-do-atlas.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

if os.name == "nt":
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

PORTAS = Path(__file__).resolve().parent.parent / "ganchos" / "portas-do-atlas.py"
CHAVE_DE_MENTIRA = "gho_chave-de-mentira-do-pulso-123456"


def main() -> int:
    falhas: list[str] = []
    contados = [0]

    def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
        contados[0] += 1
        print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" ({str(detalhe)[:400]})"))
        if not certo:
            falhas.append(nome)

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp).resolve()
        casa = raiz / "casa"
        casa.mkdir()
        (casa / ".pulso-de-mentira").write_text("", encoding="utf-8")
        produto = raiz / "produto"
        produto.mkdir()
        ambiente = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN", "DELTA11_PULSO_GH")}
        ambiente["DELTA11_PULSO_CASA"] = str(casa)
        if os.name == "nt":
            ambiente.pop("LOCALAPPDATA", None)
        no_windows = os.name == "nt"
        pip = casa / ("AppData/Local/pip/Cache" if no_windows else "Library/Caches/pip")
        npm = casa / ("AppData/Local/npm-cache/_cacache" if no_windows else ".npm/_cacache")
        for pasta, tamanho in ((pip, 3_000_000), (npm, 1_000_000)):
            pasta.mkdir(parents=True)
            (pasta / "pacote.bin").write_bytes(b"0" * tamanho)
        fora = raiz / "fora-da-casa"
        fora.mkdir()
        (fora / "importante.txt").write_text("não pode sumir\n", encoding="utf-8")

        def portas(*argumentos: str, extra: dict | None = None) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, "-I", "-B", str(PORTAS), *argumentos], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=produto,
                                  env={**ambiente, **(extra or {})})

        # ---------- o disco ----------
        feito = portas("disco")
        conferir("`disco` diz o espaço livre e as sobras que existem, com o tamanho, e não fala das que não existem",
                 feito.returncode == 0 and "Espaço livre" in feito.stdout and "- pip:" in feito.stdout and "- npm:" in feito.stdout
                 and "yarn" not in feito.stdout and "cache-do-chrome" not in feito.stdout, feito.stdout + feito.stderr)
        feito = portas("liberar-disco", "pip", "rm")
        conferir("`liberar-disco` com um nome que não conhece não apaga nada", feito.returncode == 2 and pip.is_dir() and "não conheço rm" in feito.stdout, feito.stdout)
        feito = portas("liberar-disco")
        conferir("`liberar-disco` sem nome não apaga nada", feito.returncode == 2 and pip.is_dir() and npm.is_dir(), feito.stdout)
        feito = portas("liberar-disco", "pip")
        conferir("`liberar-disco pip` apaga só a sobra do pip, deixa a do npm e diz o espaço de agora",
                 feito.returncode == 0 and not pip.exists() and npm.is_dir() and "pip: apagada" in feito.stdout and "Espaço livre agora" in feito.stdout, feito.stdout)
        feito = portas("liberar-disco", "pip")
        conferir("pedir de novo a que já sumiu não é erro", feito.returncode == 0 and "não existe neste computador" in feito.stdout, feito.stdout)
        if not no_windows:
            yarn = casa / "Library/Caches/Yarn"
            yarn.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(fora, yarn)
            feito = portas("liberar-disco", "yarn")
            conferir("uma sobra que é atalho para outra pasta não é seguida: o que está fora fica", (fora / "importante.txt").is_file() and yarn.is_symlink(), feito.stdout)

        # ---------- o GitHub ----------
        registro = raiz / "o-que-o-gh-recebeu.txt"
        gh = raiz / ("gh.cmd" if no_windows else "gh")
        roteiro = raiz / "gh-de-mentira.py"
        roteiro.write_text(
            "import os, sys\nfrom pathlib import Path\nargs = sys.argv[1:]\nregistro = Path(os.environ['REGISTRO_DO_GH'])\n"
            "if args[:2] == ['auth', 'token']:\n"
            "    if args[3:4] == ['Conta-Ligada']:\n        print(os.environ['CHAVE_DO_GH']); sys.exit(0)\n"
            "    print('no oauth token found', file=sys.stderr); sys.exit(1)\n"
            "if args[:2] == ['repo', 'create']:\n"
            "    registro.write_text(' '.join(args) + ' token=' + os.environ.get('GH_TOKEN', ''), encoding='utf-8')\n"
            "    if args[2].endswith('/ja-existe'):\n        print('GraphQL: Name already exists on this account', file=sys.stderr); sys.exit(1)\n"
            "    print('https://github.com/' + args[2]); sys.exit(0)\n"
            "sys.exit(2)\n", encoding="utf-8")
        if no_windows:
            gh.write_text(f'@"{sys.executable}" "{roteiro}" %*\r\n', encoding="utf-8", newline="")
        else:
            gh.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{roteiro}" "$@"\n', encoding="utf-8")
            gh.chmod(0o755)
        com_gh = {"DELTA11_PULSO_GH": str(gh), "REGISTRO_DO_GH": str(registro), "CHAVE_DO_GH": CHAVE_DE_MENTIRA}
        feito = portas("repositorio", "Conta-Ligada/meu-produto", extra=com_gh)
        recebido = registro.read_text(encoding="utf-8") if registro.is_file() else ""
        conferir("`repositorio` cria PRIVADO, com a chave da conta dita (pelo `gh auth token --user`), e diz o endereço",
                 feito.returncode == 0 and "repo create Conta-Ligada/meu-produto --private" in recebido and f"token={CHAVE_DE_MENTIRA}" in recebido
                 and "https://github.com/Conta-Ligada/meu-produto" in feito.stdout, feito.stdout + feito.stderr + recebido)
        conferir("a chave nunca sai na tela", CHAVE_DE_MENTIRA not in feito.stdout + feito.stderr)
        registro.unlink(missing_ok=True)
        feito = portas("repositorio", "Conta-Fora/meu-produto", extra=com_gh)
        conferir("a conta que não está ligada ao `gh`: não cria e ensina o `gh auth login`", feito.returncode == 3 and "gh auth login" in feito.stdout and not registro.exists(), feito.stdout)
        feito = portas("repositorio", "Conta-Ligada/ja-existe", extra=com_gh)
        conferir("o repositório que já existe não é erro", feito.returncode == 0 and "já existe" in feito.stdout and CHAVE_DE_MENTIRA not in feito.stdout, feito.stdout)
        feito = portas("repositorio", "Conta-Ligada/nome com espaço", extra=com_gh)
        conferir("nome fora do formato `<conta>/<nome>`: não chama o `gh`", feito.returncode == 2 and "<conta>/<nome>" in feito.stdout, feito.stdout)
        sem_gh = {**com_gh, "DELTA11_PULSO_GH": "", "PATH": str(raiz / "sem-programas")}
        feito = portas("repositorio", "Conta-Ligada/meu-produto", extra=sem_gh)
        conferir("sem o `gh` no computador: ensina a criar pelo site, privado", feito.returncode == 3 and "github.com/new" in feito.stdout and "Private" in feito.stdout, feito.stdout)

        feito = portas("qualquer-coisa")
        conferir("ação que não existe: diz as que existem", feito.returncode == 2 and "disco" in feito.stdout and "repositorio" in feito.stdout, feito.stdout)
    if falhas:
        print(f"PULSO DAS PORTAS DO ATLAS FALHOU — {len(falhas)} de {contados[0]}: " + "; ".join(falhas))
        return 1
    print(f"PULSO DAS PORTAS DO ATLAS OK — {contados[0]} casos: o disco mostra e apaga só o que se refaz sozinho e o dono escolheu; o repositório nasce privado, na conta dita, sem mostrar a chave.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
