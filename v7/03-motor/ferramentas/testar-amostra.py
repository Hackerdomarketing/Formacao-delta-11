#!/usr/bin/env python3
"""Pulso da cópia para as amostras (ganchos/amostra.py, issue #6 da Formacao-delta-11, 16/12): num produto de mentira, prova que
imagens e arquivos grandes chegam idênticos a `.delta-11/luz/amostras/<direção>/`, vindos do produto, do temporário ou de um
commit; que nada sai do segredo nem do motor (`.env`, `.delta-11/` fora das amostras, `.git/`, `.claude/`), nem de fora do produto
e do temporário; que nada é gravado fora da pasta da direção (`..`, atalho no destino); e que a caixa do produto a chama.

Uso: python3 -I -B 03-motor/ferramentas/testar-amostra.py
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MOTOR = Path(__file__).resolve().parent.parent
especificacao = importlib.util.spec_from_file_location("amostra", MOTOR / "ganchos" / "amostra.py")
amostra = importlib.util.module_from_spec(especificacao)
especificacao.loader.exec_module(amostra)

FALHAS: list[str] = []
SEM_GIT_DE_FORA = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def caso(nome: str, condicao: bool, detalhe: object = "") -> None:
    if not condicao:
        FALHAS.append(f"{nome}: {detalhe}")


def git(pasta: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(pasta), "-c", "user.email=teste@delta-11", "-c", "user.name=teste", *args], check=True,
                   capture_output=True, env=SEM_GIT_DE_FORA)


def montar(base: Path) -> tuple[Path, Path, bytes]:
    """O produto (com git, o visual do dono em `referencias/`, um segredo e o cofre) e uma pasta de montagem no temporário."""
    produto, montagem = base / "produto", base / "montagem"
    imagem = os.urandom(700_000)  # um arquivo grande e binário, como a foto e o HTML de 626 KB da issue
    (produto / "referencias" / "dono").mkdir(parents=True)
    (produto / "referencias" / "dono" / "inicio.html").write_text("<h1>oi</h1>\n", encoding="utf-8")
    (produto / "referencias" / "dono" / "foto.png").write_bytes(imagem)
    (produto / ".env").write_text("CHAVE=segredo\n", encoding="utf-8")
    (produto / ".delta-11" / "cofre").mkdir(parents=True)
    (produto / ".delta-11" / "cofre" / "chave").write_text("segredo\n", encoding="utf-8")
    git(produto, "init", "-q")
    git(produto, "add", "referencias", ".env")
    git(produto, "commit", "-q", "-m", "o visual do dono")
    (montagem / "node_modules").mkdir(parents=True)
    (montagem / "node_modules" / "peca.js").write_text("x\n", encoding="utf-8")
    (montagem / "captura.png").write_bytes(os.urandom(5_000))
    (montagem / ".env.local").write_text("CHAVE=segredo\n", encoding="utf-8")
    (montagem / "outro-produto" / ".delta-11" / "cofre").mkdir(parents=True)  # a cópia de outro produto no temporário: o cofre dela também não passa
    (montagem / "outro-produto" / ".delta-11" / "cofre" / "chave").write_text("segredo\n", encoding="utf-8")
    if os.name != "nt":  # no Windows, criar atalho pede permissão de administrador
        (montagem / "atalho").symlink_to(produto / ".env")
    return produto, montagem, imagem


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="testar-amostra-") as pasta:
        produto, montagem, imagem = montar(Path(pasta).resolve())
        direcao = produto / ".delta-11" / "luz" / "amostras" / "dono"
        antes = os.getcwd()
        os.chdir(produto)
        try:
            copiar = lambda *args: amostra.copiar(produto, *args)

            codigo, texto = copiar("dono", "HEAD:referencias/dono")
            caso("do commit, a pasta inteira vai para a raiz da direção", codigo == 0 and (direcao / "inicio.html").is_file(), texto)
            caso("do commit, a imagem chega idêntica", (direcao / "foto.png").read_bytes() == imagem if (direcao / "foto.png").exists() else False)
            caso("a resposta diz que conferiu byte a byte", "byte a byte" in texto, texto)

            codigo, texto = copiar("dono", "referencias/dono/foto.png", "public/fotos/")
            caso("um arquivo do produto, para uma pasta da direção, com o mesmo nome", codigo == 0 and
                 (direcao / "public" / "fotos" / "foto.png").read_bytes() == imagem, texto)

            codigo, texto = copiar("dono", "HEAD:referencias/dono/inicio.html", "pagina.html")
            caso("um arquivo do commit, com outro nome", codigo == 0 and (direcao / "pagina.html").read_text(encoding="utf-8") == "<h1>oi</h1>\n", texto)

            codigo, texto = copiar("dono", str(montagem), "referencias")
            caso("a pasta do temporário entra, sem dependências, segredo e atalho", codigo == 0 and (direcao / "referencias" / "captura.png").is_file()
                 and not (direcao / "referencias" / "node_modules").exists() and not (direcao / "referencias" / ".env.local").exists()
                 and not (direcao / "referencias" / "atalho").exists(), texto)
            caso("e diz o que pulou", "node_modules/" in texto and ".env.local" in texto, texto)
            caso("o cofre de outro produto no temporário não passa", not (direcao / "referencias" / "outro-produto" / ".delta-11").exists(), texto)
            codigo, texto = copiar("dono", str(montagem / ".env.local"))
            caso("um `.env` do temporário, sozinho, não sai", codigo == 2 and "segredo" in texto and not (direcao / ".env.local").exists(), texto)
            codigo, texto = copiar("dono", str(montagem / "outro-produto" / ".delta-11" / "cofre" / "chave"))
            caso("o cofre de outro produto no temporário, sozinho, não sai", codigo == 2 and "segredo" in texto, texto)

            codigo, texto = copiar("mistura", ".delta-11/luz/amostras/dono")
            caso("uma direção nasce de outra (a mistura que o dono pede)", codigo == 0 and
                 (produto / ".delta-11/luz/amostras/mistura/foto.png").read_bytes() == imagem, texto)

            for origem, motivo in ((".env", "segredo"), ("HEAD:.env", "segredo"), (".delta-11/cofre/chave", "do motor"),
                                   (".delta-11/cofre", "do motor"), (".git/config", "do motor"), ("HEAD:", None)):
                codigo, texto = copiar("cofre", origem)
                if motivo:
                    caso(f"`{origem}` não sai: {motivo}", codigo == 2 and motivo in texto, texto)
            caso("o commit inteiro entra sem o `.env` que estava nele", not (produto / ".delta-11/luz/amostras/cofre/.env").exists()
                 and (produto / ".delta-11/luz/amostras/cofre/referencias/dono/foto.png").is_file())

            # De fora: um arquivo numa pasta vizinha, com o temporário aceito reduzido à pasta deste teste. Um arquivo de verdade fora do
            # temporário não serve: no gancho de commit, até este teste roda de uma cópia no temporário (16/12).
            with tempfile.TemporaryDirectory(prefix="testar-amostra-fora-") as vizinha:
                fora = Path(vizinha).resolve() / "fora.txt"
                fora.write_text("de fora\n", encoding="utf-8")
                temporarios_de_verdade = amostra._temporarios
                amostra._temporarios = lambda: [Path(pasta).resolve()]
                try:
                    codigo, texto = copiar("dono", str(fora))
                finally:
                    amostra._temporarios = temporarios_de_verdade
            caso("de fora do produto e do temporário, não", codigo == 2 and "fora da pasta do produto e do temporário" in texto, texto)
            codigo, texto = copiar("dono", "referencias/dono/inicio.html", "../../../fora.html")
            caso("o destino não sai da pasta da direção", codigo == 2 and not (produto / ".delta-11" / "fora.html").exists(), texto)
            codigo, texto = copiar("Dono Novo", "referencias/dono/inicio.html")
            caso("o nome da direção é conferido", codigo == 2 and "minúsculas" in texto, texto)
            codigo, texto = copiar("dono", "naoexiste:x")
            caso("commit que não existe, recusado com o motivo", codigo == 2 and "não existe" in texto, texto)
            if os.name != "nt":
                (direcao / "saida").symlink_to(produto / "referencias")
                codigo, texto = copiar("dono", "referencias/dono/inicio.html", "saida/novo.html")
                caso("atalho no destino, recusado", codigo == 2 and not (produto / "referencias" / "novo.html").exists(), texto)
                (produto / ".delta-11" / "luz" / "amostras" / "torta").symlink_to(produto / "referencias")
                codigo, texto = copiar("torta", "referencias/dono/inicio.html")
                caso("a pasta da direção que é atalho, recusada", codigo == 2 and "atalho" in texto, texto)

            # Pela caixa do produto instalada (como o instalador põe: a pasta ganchos inteira e a gaveta do sistema), do jeito que o PIXEL chama.
            instalada = produto / ".claude" / "hooks" / "delta-11"
            shutil.copytree(MOTOR / "ganchos", instalada, ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(MOTOR / "sistemas", instalada / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))
            pela_caixa = lambda *args: subprocess.run([sys.executable, "-I", "-B", str(instalada / "caixa-do-produto.py"), *args], cwd=produto,
                                                      capture_output=True, text=True, encoding="utf-8", env={**SEM_GIT_DE_FORA, "DELTA11_DENTRO_DA_CAIXA_DO_PRODUTO": ""})
            feito = pela_caixa("amostra", "pela-caixa", "HEAD:referencias/dono/foto.png", "fotos/")
            caso("pela caixa instalada, a foto do commit chega idêntica", feito.returncode == 0 and
                 (produto / ".delta-11/luz/amostras/pela-caixa/fotos/foto.png").read_bytes() == imagem, feito.stdout + feito.stderr)
            for origem in (".env", str(montagem / ".env.local")):
                feito = pela_caixa("amostra", "pela-caixa", origem)
                caso(f"pela caixa instalada, `{Path(origem).name}` é recusado", feito.returncode == 2 and "segredo" in feito.stderr, feito.stdout + feito.stderr)
            caso("pela caixa instalada, nada de segredo na pasta da direção",
                 not any(p.name.startswith(".env") for p in (produto / ".delta-11/luz/amostras/pela-caixa").rglob("*")))
        finally:
            os.chdir(antes)

    caixa = (MOTOR / "ganchos" / "caixa-do-produto.py").read_text(encoding="utf-8")
    caso("a caixa do produto chama a cópia pelo nome `amostra`", 'args[:1] == ["amostra"]' in caixa and '"amostra.py"' in caixa)

    if FALHAS:
        print("FALHOU — a cópia para as amostras:")
        for falha in FALHAS:
            print(f"  - {falha}")
        return 1
    print("OK — a cópia para as amostras passou em todos os casos (a imagem chega idêntica; segredo, motor e fora não passam).")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
