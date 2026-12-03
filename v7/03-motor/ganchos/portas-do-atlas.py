#!/usr/bin/env python3
"""As portas do ATLAS: o que a caixa de areia não deixa terminal nenhum fazer (fora da pasta do produto, o login guardado no sistema), feito
pelo motor. Roda FORA da caixa (o Claude Code a põe em `excludedCommands`; no Codex, o servidor do Delta-11 a roda fora do cercado),
e a trava só a deixa ao ATLAS, sozinha na linha, na raiz do produto, e só esta cópia, igual à do motor (decisão do Rafa, 2026-11-22: o time não
pede ao dono o que ele mesmo pode fazer). Neutra: vale em qualquer Mac ou Windows, com o que existir nele; nada de programa só de um computador.

Uso, na raiz do produto:
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py disco
      o espaço livre do disco e, de cada sobra que se refaz sozinha e EXISTE neste computador, o nome e o tamanho
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py liberar-disco <sobra> [<sobra> ...]
      apaga só essas sobras (o ATLAS roda depois de o dono dizer "pode"); diz quanto ficou livre
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py repositorio <conta>/<nome>
      cria no GitHub o repositório PRIVADO, com o login dessa conta no `gh` deste computador (sem trocar a conta ativa)
Nunca imprime senha nem chave. Para os pulsos: com DELTA11_PULSO_CASA (e a marca `.pulso-de-mentira`), a casa é a de mentira, e
DELTA11_PULSO_GH aponta um `gh` de mentira."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MARCA_DA_CASA_DE_MENTIRA = ".pulso-de-mentira"  # a mesma de ganchos/carimbo.py
REPOSITORIO = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}")
LIMITE_DO_GH = 120

# As sobras que se refazem sozinhas: (nome, o que é, onde no Mac, onde no Windows, a partir da casa ou de %LOCALAPPDATA%).
SOBRAS = (
    ("pip", "os pacotes do Python já baixados (o pip baixa de novo quando precisa)", "Library/Caches/pip", "pip/Cache"),
    ("npm", "os pacotes do Node já baixados (o npm baixa de novo quando precisa)", ".npm/_cacache", "npm-cache/_cacache"),
    ("yarn", "os pacotes do yarn já baixados", "Library/Caches/Yarn", "Yarn/Cache"),
    ("navegadores-de-teste", "os navegadores dos testes automáticos (o teste baixa de novo; demora uns minutos)", "Library/Caches/ms-playwright", "ms-playwright"),
    ("homebrew", "os instaladores que o Homebrew já usou", "Library/Caches/Homebrew", ""),
    ("cache-do-chrome", "as páginas que o Chrome guardou para abrir mais rápido (o login continua)", "Library/Caches/Google/Chrome", "Google/Chrome/User Data/Default/Cache"),
    ("atualizacao-do-vscode", "a atualização do VS Code já baixada", "Library/Caches/com.microsoft.VSCode.ShipIt", ""),
)


def casa() -> Path:
    falsa = os.environ.get("DELTA11_PULSO_CASA")
    if falsa and (Path(falsa) / MARCA_DA_CASA_DE_MENTIRA).is_file():
        return Path(falsa)
    return Path.home()


def onde_fica(sobra: tuple) -> Path | None:
    _nome, _o_que_e, no_mac, no_windows = sobra
    if os.name == "nt":
        if not no_windows:
            return None
        base = Path(os.environ["LOCALAPPDATA"]) if os.environ.get("LOCALAPPDATA") and casa() == Path.home() else casa() / "AppData" / "Local"
        return base / no_windows
    return casa() / no_mac


def tamanho(pasta: Path) -> int:
    total = 0
    for atual, pastas, arquivos in os.walk(pasta, followlinks=False):
        for nome in arquivos:
            try:
                total += os.lstat(os.path.join(atual, nome)).st_size
            except OSError:
                pass
    return total


def em_gb(bytes_: int) -> str:
    return f"{bytes_ / 1024 ** 3:.1f} GB"


def existentes() -> list[tuple[tuple, Path]]:
    achadas = []
    for sobra in SOBRAS:
        pasta = onde_fica(sobra)
        if pasta is not None and pasta.is_dir() and not pasta.is_symlink():
            achadas.append((sobra, pasta))
    return achadas


def disco(raiz: Path) -> int:
    print(f"Espaço livre no disco do produto: {em_gb(shutil.disk_usage(raiz).free)}.")
    achadas = existentes()
    if not achadas:
        print("Nenhuma sobra que se refaz sozinha neste computador.")
        return 0
    print("Sobras que se refazem sozinhas (o dono escolhe quais apagar; depois do \"pode\", rode `liberar-disco <nome>`):")
    for (nome, o_que_e, _m, _w), pasta in achadas:
        print(f"- {nome}: {em_gb(tamanho(pasta))} — {o_que_e}")
    return 0


def liberar_disco(raiz: Path, pedidas: list[str]) -> int:
    conhecidas = {s[0]: s for s in SOBRAS}
    desconhecidas = [n for n in pedidas if n not in conhecidas]
    if not pedidas or desconhecidas:
        print("Não apaguei nada: " + (f"não conheço {', '.join(desconhecidas)}. " if desconhecidas else "diga quais sobras. ")
              + "As que existem saem em `disco`: " + ", ".join(s[0] for s, _ in existentes()) + ".")
        return 2
    antes = shutil.disk_usage(raiz).free
    for nome in pedidas:
        pasta = onde_fica(conhecidas[nome])
        if pasta is None or not pasta.is_dir() or pasta.is_symlink():
            print(f"- {nome}: não existe neste computador, nada a apagar.")
            continue
        shutil.rmtree(pasta, ignore_errors=True)
        print(f"- {nome}: apagada." if not pasta.exists() else f"- {nome}: apaguei o que deu (um programa aberto segura parte dela).")
    print(f"Espaço livre agora: {em_gb(shutil.disk_usage(raiz).free)} (eram {em_gb(antes)}).")
    return 0


def gh() -> str | None:
    return os.environ.get("DELTA11_PULSO_GH") or shutil.which("gh")


def repositorio(nome_inteiro: str) -> int:
    if not REPOSITORIO.fullmatch(nome_inteiro):
        print("Não criei: o repositório se escreve `<conta>/<nome>`, só com letras, números, ponto, hífen e sublinhado.")
        return 2
    conta = nome_inteiro.split("/", 1)[0]
    programa = gh()
    if not programa:
        print(f"Este computador não tem o `gh` (o programa do GitHub). O dono cria o repositório no site: github.com/new, com o nome "
              f"{nome_inteiro.split('/', 1)[1]}, na conta {conta}, marcado como Private.")
        return 3
    ambiente = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
    try:
        token = subprocess.run([programa, "auth", "token", "--user", conta], capture_output=True, text=True, encoding="utf-8", timeout=LIMITE_DO_GH, env=ambiente)
    except (OSError, subprocess.SubprocessError) as erro:
        print(f"Não criei: o `gh` não respondeu ({type(erro).__name__}).")
        return 3
    if token.returncode != 0 or not token.stdout.strip():
        print(f"Não criei: a conta {conta} não está ligada ao `gh` deste computador. O dono a liga uma vez, no Terminal: `gh auth login` (e escolhe a conta {conta}).")
        return 3
    try:
        feito = subprocess.run([programa, "repo", "create", nome_inteiro, "--private"], capture_output=True, text=True, encoding="utf-8", timeout=LIMITE_DO_GH,
                               env={**ambiente, "GH_TOKEN": token.stdout.strip()})
    except (OSError, subprocess.SubprocessError) as erro:
        print(f"Não criei: o `gh` não respondeu ({type(erro).__name__}).")
        return 3
    texto = (feito.stdout + feito.stderr).replace(token.stdout.strip(), "<chave>")
    if feito.returncode == 0:
        print(f"Repositório privado criado: https://github.com/{nome_inteiro}")
        return 0
    if "already exists" in texto.lower() or "name already exists" in texto.lower():
        print(f"O repositório {nome_inteiro} já existe: nada a criar.")
        return 0
    print(f"Não criei: o GitHub respondeu: {texto.strip()[-300:]}")
    return 3


def main(argumentos: list[str]) -> int:
    raiz = Path.cwd()
    if not argumentos:
        print(__doc__)
        return 2
    acao, resto = argumentos[0], argumentos[1:]
    if acao == "disco" and not resto:
        return disco(raiz)
    if acao == "liberar-disco":
        return liberar_disco(raiz, resto)
    if acao == "repositorio" and len(resto) == 1:
        return repositorio(resto[0])
    print("Ação que não existe. " + __doc__.split("Uso, na raiz do produto:", 1)[1].split("Nunca imprime", 1)[0])
    return 2


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema (o Windows escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
