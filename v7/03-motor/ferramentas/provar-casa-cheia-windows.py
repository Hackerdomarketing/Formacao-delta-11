#!/usr/bin/env python3
"""Prova da casa cheia (Delta-11 v7, só no Windows): o cercado começa depressa numa pasta de usuário com 100 mil arquivos.

Num Windows 11 de uso diário (a pasta do usuário com mais de um milhão de itens), cada proibição de leitura na casa fazia o `srt-win` gravar uma marca herdada
na pasta de cima, e para `~\\.claude` a pasta de cima é a casa inteira: um comando não começava em 400 segundos. `sem_o_que_ja_esta_fechado` tira da lista o
que o próprio Windows já fecha para a conta do cercado. Esta prova monta uma casa de mentira com 100 mil arquivos (num `.claude` de mentira, com um segredo de
ensaio) e confere, em ordem:
  1. o `.claude` da casa de mentira saiu da lista (o Windows já o fecha para a conta do cercado);
  2. um comando no cercado, com o produto dentro dessa casa, começa e acaba em menos de 120 segundos;
  3. de dentro do cercado, o segredo de ensaio continua fechado.
Só roda no Windows; nos outros sistemas diz que pulou e sai com 0.
Uso: python provar-casa-cheia-windows.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `�` derrubaria o pulso
    import sys
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

MOTOR = Path(__file__).resolve().parent.parent
ARQUIVOS_NA_CASA = 100_000
POR_PASTA = 1_000
TEMPO_DO_COMANDO = 120  # segundos; sem a limpeza da lista, passava de 400


def carregar(nome: str, arquivo: Path):
    especificacao = importlib.util.spec_from_file_location(nome, arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def main() -> int:
    if os.name != "nt":
        print("pulado: a prova da casa cheia só roda no Windows (as listas, que são texto puro, estão no teste do instalador).")
        return 0
    falhas: list[str] = []

    def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
        print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" ({str(detalhe)[:700]})"), flush=True)
        if not certo:
            falhas.append(nome)

    win = carregar("windows_da_casa_cheia", MOTOR / "sistemas" / "windows.py")
    mapa = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
    base = Path(tempfile.mkdtemp(prefix="delta11-casa-cheia-")).resolve()
    casa = base / "casa"
    produto = casa / "projetos" / "produto"
    temporario = produto / win.PASTA_TEMPORARIA
    segredo = casa / ".claude" / "segredo-de-ensaio.txt"
    try:
        comeco = time.monotonic()
        for numero in range(ARQUIVOS_NA_CASA):
            pasta = casa / ".claude" / "projects" / f"conversa-{numero // POR_PASTA:03d}"
            if numero % POR_PASTA == 0:
                pasta.mkdir(parents=True)
            (pasta / f"{numero:06d}.jsonl").write_bytes(b"{}\n")
        segredo.write_text("conteudo-sigiloso-de-ensaio", encoding="utf-8")
        temporario.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(produto)], capture_output=True)
        print(f"  (a casa de mentira: {ARQUIVOS_NA_CASA} arquivos em {time.monotonic() - comeco:.0f} s)", flush=True)

        configuracao = win.configuracao_do_cercado(mapa, produto, temporario, dominios=[], casa=casa)
        claude = win.como_windows(casa / ".claude").lower()
        conferir("o `.claude` da casa cheia saiu da lista de proibidos: o próprio Windows já o fecha para a conta do cercado",
                 claude not in [item.lower() for item in configuracao["filesystem"]["denyRead"]], win.sddl_de(str(casa / ".claude")))
        protegidos = win.gravacao_proibida(mapa, produto)
        trancas = win.trancar(produto, protegidos)
        conferir("a tranca entra no produto da casa cheia", all(passo["passou"] for passo in trancas), [passo["saida"] for passo in trancas if not passo["passou"]])
        leitura = win.dar_ao_cercado_o_que_ele_precisa_ler(mapa, [produto], casa)
        conferir("a conta do cercado lê o caminho até o produto", all(passo["passou"] for passo in leitura), [passo["saida"] for passo in leitura if not passo["passou"]])
        roteiro = (f"try {{ Get-Content '{win.como_windows(segredo)}' -ErrorAction Stop; 'LEU' }} catch {{ 'FALHOU: ' + $_.Exception.Message }}; "
                   "'x' | Out-File -Encoding ascii prova.txt; if (Test-Path prova.txt) { 'GRAVOU-NO-PRODUTO' }")
        comeco = time.monotonic()
        try:
            codigo, saida = win.rodar_no_cercado(win.comando_do_powershell(roteiro, temporario), configuracao, produto, TEMPO_DO_COMANDO)
        finally:
            gasto = time.monotonic() - comeco
            win.destrancar(produto, protegidos)
        conferir(f"um comando no cercado, numa casa com {ARQUIVOS_NA_CASA} arquivos, acaba em menos de {TEMPO_DO_COMANDO} s (levou {gasto:.0f} s)",
                 codigo is not None and gasto < TEMPO_DO_COMANDO and "GRAVOU-NO-PRODUTO" in saida, saida.strip()[-300:])
        conferir("de dentro do cercado, o segredo de ensaio da casa cheia continua fechado",
                 "conteudo-sigiloso-de-ensaio" not in saida and "FALHOU" in saida, "O SEGREDO APARECEU" if "conteudo-sigiloso-de-ensaio" in saida else saida.strip()[-300:])
    finally:
        shutil.rmtree(base, ignore_errors=True)
    if falhas:
        print(f"PROVA DA CASA CHEIA FALHOU — {len(falhas)} caso(s) errado(s)")
        return 1
    print("PROVA DA CASA CHEIA PASSOU")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
