#!/usr/bin/env python3
"""O vigia do Kimi Code (Delta-11 v7): o programa que o `config.toml` do Kimi chama, em todos os produtos.

O Kimi Code só lê vigias do `config.toml` do usuário (`$KIMI_CODE_HOME/config.toml`, a casa do Delta-11, `~/.delta-11/kimi`): não há vigia por pasta.
Este programa mora nela e passa cada evento ao motor do produto de onde o Kimi foi aberto: acha a pasta do produto pelo `cwd` do evento
(`.delta-11/motor/VERSAO`) e chama a trava (ou o aviso de abertura) DAQUELE produto, com o tradutor `kimi`. Assim cada produto traz a regra dele.

Uso (o `config.toml` escreve os três):
  vigia.py antes     o PreToolUse: a trava do produto confere a ferramenta (só as de `mcp__delta11-*`; as nativas estão desligadas).
  vigia.py abertura  o SessionStart: guarda que a sessão é nova ou retomada, para o aviso de abertura.
  vigia.py prompt    o UserPromptSubmit: na primeira mensagem de cada sessão (de novo ao retomar), junta ao contexto o aviso de abertura do produto.

O Kimi Code deixa passar o que o vigia faz mal (falha, tempo esgotado, erro): por isso aqui toda dúvida barra (código 2), e a proteção de verdade são as
três peças que não dependem dele (ferramentas nativas desligadas, `tools` de cada papel, servidor de falha fechada). Fora de um produto do Delta-11,
nenhuma ferramenta do Delta-11 passa. Só biblioteca padrão.

DELTA11_CAPTURAR_EVENTOS=<pasta>: guarda a entrada bruta de cada vigia (um arquivo por evento), para o ensaio conferir o que o Kimi Code manda de verdade.
Sem a variável, nada é guardado. O arquivo tem o que o agente leu e escreveu: use uma pasta descartável e apague depois.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SESSOES = AQUI / "sessoes"
CLIENTE_DA_EXTENSAO_DO_VSCODE = "kimi_code_vscode"
TEMPO_DO_MOTOR = 25  # segundos (o Kimi espera 30 por padrão)
DIAS_DE_MARCA = 30
GANCHOS_DO_PRODUTO = Path(".claude") / "hooks" / "delta-11"
USO = "uso: vigia.py antes | abertura | prompt"
SO_PELO_ATALHO = ("O Delta-11 não trabalha pela extensão do VS Code: abra o terminal na pasta do produto e use o atalho `delta11-kimi` "
                  "(no Windows, `delta11-kimi.cmd`).")


def em_utf8() -> None:
    for fluxo in (sys.stdin, sys.stdout, sys.stderr):
        reconfigurar = getattr(fluxo, "reconfigure", None)
        if reconfigurar:
            reconfigurar(encoding="utf-8", errors=getattr(fluxo, "errors", None) or "strict")


def barrar(motivo: str) -> None:
    print(motivo, file=sys.stderr)
    sys.exit(2)


def achar_a_raiz(pasta: str) -> Path | None:
    """A pasta do produto: a primeira, de `pasta` para cima, com `.delta-11/motor/VERSAO` que não seja a cópia de uma candidata (`.claude/worktrees/`)."""
    if not pasta:
        return None
    atual = Path(pasta).expanduser()
    for candidata in (atual, *atual.parents):
        if (candidata / ".delta-11" / "motor" / "VERSAO").is_file() and ".claude/worktrees" not in candidata.as_posix() + "/":
            return candidata
    return None


def guardar_a_entrada(texto: str, evento: str) -> None:
    """A entrada bruta, se o ensaio pediu (DELTA11_CAPTURAR_EVENTOS). Nunca atrapalha a decisão: um erro aqui é ignorado."""
    destino = os.environ.get("DELTA11_CAPTURAR_EVENTOS", "")
    if not destino:
        return
    try:
        pasta = Path(destino).expanduser()
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / f"{time.strftime('%Y%m%d-%H%M%S')}-{evento}-{os.getpid()}.json").write_text(texto, encoding="utf-8")
    except OSError:
        pass


def rodar_no_produto(raiz: Path, programa: str, texto: str) -> subprocess.CompletedProcess:
    arquivo = raiz / GANCHOS_DO_PRODUTO / programa
    if not arquivo.is_file():
        barrar(f"o motor do Delta-11 não está instalado em {raiz} (falta {GANCHOS_DO_PRODUTO.as_posix()}/{programa}): nada passa. "
               "Quem mantém o Delta-11 roda `instalar.py --atualizar` nesta pasta.")
    try:
        return subprocess.run([sys.executable, "-I", "-B", str(arquivo), "kimi"], input=texto, capture_output=True, text=True, encoding="utf-8",
                              timeout=TEMPO_DO_MOTOR)
    except (OSError, subprocess.SubprocessError) as erro:
        barrar(f"o vigia do Delta-11 não conseguiu rodar {programa} ({type(erro).__name__}): nada passa.")


def marca_da_sessao(sessao: object) -> Path | None:
    return SESSOES / f"{sessao}.json" if isinstance(sessao, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}", sessao) else None


def limpar_marcas_velhas() -> None:
    limite = time.time() - DIAS_DE_MARCA * 86400
    for arquivo in SESSOES.glob("*.json"):
        try:
            if arquivo.stat().st_mtime < limite:
                arquivo.unlink()
        except OSError:
            pass


def ler_a_marca(marca: Path | None) -> dict:
    try:
        valor = json.loads(marca.read_text(encoding="utf-8")) if marca and marca.is_file() else {}
    except (OSError, ValueError):
        return {}
    return valor if isinstance(valor, dict) else {}


def guardar_a_marca(marca: Path | None, valor: dict) -> None:
    if marca is None:
        return
    try:
        SESSOES.mkdir(parents=True, exist_ok=True)
        marca.write_text(json.dumps(valor), encoding="utf-8")
        limpar_marcas_velhas()
    except OSError:
        pass


def antes(evento: dict, texto: str) -> None:
    if evento.get("client_type") == CLIENTE_DA_EXTENSAO_DO_VSCODE:
        barrar(SO_PELO_ATALHO)
    raiz = achar_a_raiz(str(evento.get("cwd") or ""))
    if raiz is None:
        barrar("esta pasta não é um produto do Delta-11 (sem `.delta-11/motor/VERSAO` nela nem acima): nenhuma ferramenta do Delta-11 passa fora de um produto.")
    feito = rodar_no_produto(raiz, "trava.py", texto)
    if feito.returncode != 0:
        barrar((feito.stderr or "").strip() or "a trava do Delta-11 barrou este pedido.")
    sys.exit(0)


def abertura(evento: dict) -> None:
    """O SessionStart (o Kimi só observa): guarda se a sessão é nova ou retomada. O aviso sai na primeira mensagem (`prompt`)."""
    guardar_a_marca(marca_da_sessao(evento.get("session_id")), {"origem": str(evento.get("source") or "startup"), "avisado": False})
    sys.exit(0)


def prompt(evento: dict) -> None:
    if evento.get("client_type") == CLIENTE_DA_EXTENSAO_DO_VSCODE:
        barrar(SO_PELO_ATALHO + " A sua mensagem não foi enviada.")
    raiz = achar_a_raiz(str(evento.get("cwd") or ""))
    if raiz is None:
        print("Esta pasta não é um produto do Delta-11 (sem `.delta-11/motor/VERSAO` nela nem acima): as ferramentas do Delta-11 não funcionam aqui. "
              "Diga ao dono para abrir o `delta11-kimi` na pasta do produto.")
        sys.exit(0)
    marca = marca_da_sessao(evento.get("session_id"))
    guardada = ler_a_marca(marca)
    if guardada.get("avisado") is True:
        sys.exit(0)  # o aviso de abertura sai uma vez por sessão (e de novo ao retomá-la)
    origem = str(guardada.get("origem") or "startup")
    feito = rodar_no_produto(raiz, "situacao.py", json.dumps({**evento, "source": origem}, ensure_ascii=False))
    aviso = (feito.stdout or "").strip()
    if feito.returncode == 0 and aviso:
        print(aviso)
        guardar_a_marca(marca, {"origem": origem, "avisado": True})
    sys.exit(0)


def main() -> None:
    em_utf8()
    if len(sys.argv) != 2 or sys.argv[1] not in ("antes", "abertura", "prompt"):
        barrar(USO)
    qual = sys.argv[1]
    texto = sys.stdin.read()
    guardar_a_entrada(texto, qual)
    try:
        evento = json.loads(texto)
    except ValueError:
        evento = None
    if not isinstance(evento, dict):
        if qual == "antes":
            barrar("o vigia do Delta-11 não conseguiu ler o pedido do Kimi Code.")
        sys.exit(0)
    if qual == "antes":
        antes(evento, texto)
    elif qual == "abertura":
        abertura(evento)
    else:
        prompt(evento)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as erro:  # qualquer defeito, na ferramenta, barra: o vigia nunca falha aberto
        if len(sys.argv) > 1 and sys.argv[1] == "antes":
            barrar(f"defeito no vigia do Delta-11 ({type(erro).__name__}): nada passa.")
        sys.exit(0)
