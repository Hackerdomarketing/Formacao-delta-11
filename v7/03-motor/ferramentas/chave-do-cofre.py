#!/usr/bin/env python3
"""Entrega a chave de uma IA na hora de usar: é o comando que o `apiKeyHelper` do Claude Code roda (perfis de IA: agentes/perfis-de-ia.json).

Onde a chave mora, nesta ordem (a primeira que tiver a entrada vale):
  1. O arquivo de chaves do Delta-11, `~/.delta-11/chaves-das-ias.env`, igual no Mac e no Windows: uma linha por chave, `NOME=chave`
     (como um `.env`), fora de qualquer produto. A pasta `~/.delta-11` está em "o terminal não lê" (agentes/lugares.json): a caixa do Mac
     e o cercado do Windows não deixam o terminal dos agentes lê-la, como já fazem com as chaves do carimbo (`~/.delta-11/chaves/`).
     O aluno põe a chave abrindo o arquivo e colando a linha, ou com `--guardar`.
  2. No Windows, o Gerenciador de Credenciais (o nome `delta-11-<ENTRADA>`), que vem com o Windows, para quem já guardou a chave lá.
Nada além disso: o Delta-11 não depende de programa de senhas nenhum do computador (decisão do Rafa, 2026-11-22: tem de servir a qualquer aluno).

Uso: python3 chave-do-cofre.py <ENTRADA>            imprime SÓ a chave (nada mais) e sai com 0; se não der, não imprime nada na saída e sai com erro
     python3 chave-do-cofre.py --existe <ENTRADA>   não imprime nada; sai com 0 (a entrada existe), 1 (não existe) ou 3 (o Gerenciador de Credenciais do Windows não abriu)
     python3 chave-do-cofre.py --listar             imprime só os NOMES das entradas (nunca valores)
     python3 chave-do-cofre.py --guardar <ENTRADA>  pergunta a chave SEM mostrar o que se digita (`getpass`) e a grava no arquivo de chaves (permissão 600)

A chave só passa pela saída deste programa, direto para o Claude Code; nunca vai para arquivo de produto nem para a linha de comando.
Para os pulsos: com DELTA11_PULSO_CASA (e a marca `.pulso-de-mentira`), o arquivo de chaves é o da casa de mentira.
"""
from __future__ import annotations

import getpass
import importlib.util
import os
import re
import sys
from pathlib import Path

SAIDA_NAO_EXISTE, SAIDA_COFRE_FECHADO = 1, 3
NOME_DO_ARQUIVO_DE_CHAVES = "chaves-das-ias.env"
MARCA_DA_CASA_DE_MENTIRA = ".pulso-de-mentira"  # a mesma de ganchos/carimbo.py
NOME_DE_ENTRADA = re.compile(r"[A-Za-z0-9_.\-]+")
CABECALHO_DO_ARQUIVO = ("# As chaves das IAs do Delta-11, uma por linha: NOME=chave (por exemplo, ASSINATURA_MINIMAX=sk-cp-...).\n"
                        "# Este arquivo fica fora dos produtos, na pasta do Delta-11 deste computador: o terminal dos agentes não lê esta pasta.\n"
                        "# Nunca mande este arquivo a ninguém nem o ponha num repositório.\n")


def falhar(motivo: str, codigo: int = SAIDA_COFRE_FECHADO) -> None:
    print(f"chave-do-cofre: {motivo}", file=sys.stderr)
    sys.exit(codigo)


def casa() -> Path:
    """A pasta pessoal onde fica `.delta-11/` (a de mentira dos pulsos só vale com a marca, como em ganchos/carimbo.py)."""
    falsa = os.environ.get("DELTA11_PULSO_CASA")
    if falsa and (Path(falsa) / MARCA_DA_CASA_DE_MENTIRA).is_file():
        return Path(falsa)
    return Path.home()


def arquivo_de_chaves() -> Path:
    return casa() / ".delta-11" / NOME_DO_ARQUIVO_DE_CHAVES


def linha_da_entrada(linha: str) -> tuple[str, str]:
    """(nome, valor) de uma linha `NOME=valor` do arquivo (aceita `export ` na frente e o valor entre aspas); ("", "") para o resto."""
    crua = linha.strip()
    if not crua or crua.startswith("#") or "=" not in crua:
        return "", ""
    if crua.startswith("export "):
        crua = crua[len("export "):].lstrip()
    nome, valor = (parte.strip() for parte in crua.split("=", 1))
    if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
        valor = valor[1:-1]
    return (nome, valor) if NOME_DE_ENTRADA.fullmatch(nome) else ("", "")


def chaves_do_arquivo() -> dict[str, str]:
    """As entradas do arquivo de chaves (vazio se ele não existe). O valor só sai daqui para a saída, nunca para outro arquivo."""
    arquivo = arquivo_de_chaves()
    try:
        texto = arquivo.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    except OSError as erro:
        falhar(f"não consegui ler o arquivo de chaves {arquivo} ({erro})")
    return {nome: valor for nome, valor in map(linha_da_entrada, texto.splitlines()) if nome and valor}


def guardar_no_arquivo(entrada: str, chave: str) -> Path:
    """Grava `ENTRADA=chave` no arquivo de chaves (troca a linha se a entrada já existe), com permissão 600 e troca atômica."""
    arquivo = arquivo_de_chaves()
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    linhas = arquivo.read_text(encoding="utf-8-sig").splitlines() if arquivo.is_file() else CABECALHO_DO_ARQUIVO.splitlines()
    saida, trocou = [], False
    for linha in linhas:
        if linha_da_entrada(linha)[0] == entrada:
            if not trocou:
                saida.append(f"{entrada}={chave}")
                trocou = True
            continue
        saida.append(linha)
    if not trocou:
        saida.append(f"{entrada}={chave}")
    provisorio = arquivo.with_name(f".{arquivo.name}.{os.getpid()}.tmp")
    descritor = os.open(provisorio, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descritor, "w", encoding="utf-8", newline="\n") as escrita:
        escrita.write("\n".join(saida) + "\n")
    os.replace(provisorio, arquivo)
    try:
        os.chmod(arquivo, 0o600)
    except OSError:
        pass
    return arquivo


def so_no_gerenciador_de_credenciais() -> bool:
    """No Windows, a chave que não está no arquivo pode estar no Gerenciador de Credenciais."""
    return os.name == "nt"


def chave_do_gerenciador(gaveta, entrada: str) -> str:
    """A chave da entrada, no Gerenciador de Credenciais (vazio se não está lá). `gaveta` é a do sistema (os pulsos passam uma de mentira)."""
    try:
        return gaveta.ler_chave_da_ia(entrada).strip()
    except OSError as erro:
        falhar(f"o Gerenciador de Credenciais não abriu ({erro})")
    return ""


def guardar_no_gerenciador(gaveta, entrada: str, chave: str) -> None:
    try:
        gaveta.guardar_chave_da_ia(entrada, chave)
    except (OSError, ValueError) as erro:
        falhar(f"não consegui guardar a chave no Gerenciador de Credenciais ({erro})")


def guardar_a_chave(entrada: str, gaveta=None, perguntar=getpass.getpass) -> int:
    """`--guardar`: pergunta a chave sem mostrar o que se digita e a grava no arquivo de chaves do Delta-11 (igual no Mac e no Windows).
    Com uma `gaveta` dita (a prova do Windows), grava no Gerenciador de Credenciais dela, que continua valendo como lugar de leitura.
    Nada vai para a linha de comando, para arquivo de produto nem para a saída."""
    if not NOME_DE_ENTRADA.fullmatch(entrada):
        print("chave-do-cofre: o nome da entrada tem só letras, números, ponto, hífen e sublinhado.", file=sys.stderr)
        return 2
    chave = perguntar(f"Cole a chave da entrada {entrada} (nada aparece enquanto você digita) e aperte Enter: ").strip()
    if not chave or "\n" in chave:
        print("chave-do-cofre: a chave veio vazia; nada foi guardado.", file=sys.stderr)
        return 2
    if gaveta is not None:
        guardar_no_gerenciador(gaveta, entrada, chave)
        print(f"A chave da entrada {entrada} foi guardada no Gerenciador de Credenciais do Windows (nome delta-11-{entrada}).")
        return 0
    arquivo = guardar_no_arquivo(entrada, chave)
    print(f"A chave da entrada {entrada} foi guardada em {arquivo} (fora dos produtos; o terminal dos agentes não lê essa pasta).")
    return 0


def main() -> int:
    argumentos = sys.argv[1:]
    if len(argumentos) == 2 and argumentos[0] == "--guardar":
        return guardar_a_chave(argumentos[1])
    do_arquivo = chaves_do_arquivo()
    no_windows = so_no_gerenciador_de_credenciais()
    if argumentos == ["--listar"]:  # o Gerenciador de Credenciais não lista: só os nomes do arquivo
        print("\n".join(sorted(do_arquivo)))
        return 0
    if len(argumentos) == 2 and argumentos[0] == "--existe":
        entrada = argumentos[1]
        if entrada in do_arquivo:
            return 0
        if no_windows:
            return 0 if chave_do_gerenciador(sistema_de_agora(), entrada) else SAIDA_NAO_EXISTE
        return SAIDA_NAO_EXISTE
    if len(argumentos) != 1 or argumentos[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    entrada = argumentos[0]
    if entrada in do_arquivo:
        print(do_arquivo[entrada])
        return 0
    if no_windows:
        chave = chave_do_gerenciador(sistema_de_agora(), entrada)
        if not chave or "\n" in chave:
            falhar(f"não achei a chave da entrada {entrada} em {arquivo_de_chaves()} nem no Gerenciador de Credenciais (guarde-a com --guardar {entrada})", SAIDA_NAO_EXISTE)
        print(chave)
        return 0
    falhar(f"não achei a chave da entrada {entrada} em {arquivo_de_chaves()} (guarde-a com --guardar {entrada})", SAIDA_NAO_EXISTE)
    return 1


if __name__ == "__main__":
    sys.exit(main())
