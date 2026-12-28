#!/usr/bin/env python3
"""O pulso de rodar-pulsos.py: numa raiz de mentira, com pulsos de mentira no lugar dos de verdade, confere que ele

- roda os pulsos ao mesmo tempo (dois pulsos de 2 s acabam bem antes de 4 s);
- não roda de novo o pulso que já passou com os mesmos arquivos, e roda quando muda uma letra em v7/ ou um arquivo de fora que o pulso lê;
- nunca anota uma falha como aprovada, e diz qual pulso falhou e a linha onde quebrou;
- tira dos pulsos as variáveis GIT_* de quem grava;
- acusa o pulso cujo programa sumiu (não o pula calado);
- recusa as linhas novas com o formato de um segredo, sem mostrar o segredo.

Uso: python3 -I -B testar-rodar-pulsos.py
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ_DAS_REGRAS = Path(__file__).resolve().parents[1]  # v7/02-regras
RODADOR = RAIZ_DAS_REGRAS / "ferramentas" / "rodar-pulsos.py"
ESTEIRA = RAIZ_DAS_REGRAS.parent / "03-motor" / "esteira" / "esteira.py"

# O pulso de mentira: anota quem rodou e as variáveis GIT_* que recebeu, espera 2 s e falha se houver a quebra plantada ao lado dele.
# Cada pulso anota num arquivo só dele (nome = o instante + o pulso): dois pulsos acrescentando no mesmo arquivo ao mesmo tempo perdiam
# uma linha no Windows, onde o "acrescentar no fim" não é garantido entre programas (rodada 1 da v7.1.14, 15/12).
PULSO_DE_MENTIRA = """import os, sys, time
from pathlib import Path
pasta = Path(os.environ["PULSO_DE_MENTIRA_ANOTA"])
pasta.mkdir(exist_ok=True)
(pasta / f"{time.time_ns():024d}-{os.getpid()}-{Path(__file__).stem}.txt").write_text(
    Path(__file__).stem + " " + " ".join(sorted(k for k in os.environ if k.startswith("GIT_"))) + "|", encoding="utf-8")
time.sleep(2)
if (Path(__file__).parent / "quebra-plantada.txt").is_file():
    print("ERRADO: a quebra plantada")
    sys.exit(1)
print("ok")
"""


def montar_raiz(pasta: Path) -> Path:
    ferramentas = pasta / "v7" / "02-regras" / "ferramentas"
    ferramentas.mkdir(parents=True)
    shutil.copy2(RODADOR, ferramentas / "rodar-pulsos.py")
    for nome in ("conferir-regras.py", "testar-vigia.py"):
        (ferramentas / nome).write_text(PULSO_DE_MENTIRA, encoding="utf-8")
    (pasta / "v7" / "02-regras" / "uma-fonte.md").write_text("um\n", encoding="utf-8")
    return pasta


def rodar(raiz: Path, ambiente: dict[str, str], *extras: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", "-B", str(raiz / "v7" / "02-regras" / "ferramentas" / "rodar-pulsos.py"), "--raiz", str(raiz),
                           "--pular", "testar-rodar-pulsos", *extras], capture_output=True, text=True, env=ambiente, encoding="utf-8", errors="replace")


def anotados(pasta: Path) -> list[str]:
    """As anotações dos pulsos, na ordem em que rodaram (o nome de cada arquivo começa pelo instante)."""
    return [a.read_text(encoding="utf-8") for a in sorted(pasta.iterdir())] if pasta.is_dir() else []


def carregar_o_rodador():
    especificacao = importlib.util.spec_from_file_location("rodar_pulsos", RODADOR)
    modulo = importlib.util.module_from_spec(especificacao)
    sys.modules["rodar_pulsos"] = modulo  # a classe Pulso (dataclass) procura o próprio módulo aqui
    especificacao.loader.exec_module(modulo)
    return modulo


def pulso_completo(nome):
    quadro = [p for p in carregar_o_rodador().PULSOS if p.script == f"v7/03-motor/ferramentas/{nome}.py"]
    return len(quadro) == 1 and not quadro[0].argumentos and not quadro[0].so_no and not quadro[0].fora_de, repr(quadro)


def main() -> int:
    falhas: list[str] = []

    def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
        print(f"  {'ok' if certo else 'FALHOU'} — {nome}")
        if not certo:
            falhas.append(nome)
            if detalhe:
                print("    " + detalhe.strip().replace("\n", "\n    ")[:3000])

    for nome in ("testar-quadro-do-painel", "testar-testes-remotos", "testar-provedores-remotos"):
        conferir(f"a bateria padrão inclui {nome} nos três sistemas", *pulso_completo(nome))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        raiz = montar_raiz(tmp / "raiz")
        anota, memoria, registro = tmp / "anotados", tmp / "memoria.json", tmp / "registro.json"
        registro.write_text('{"projects": []}\n', encoding="utf-8")
        (tmp / "casa").mkdir()
        limpo = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        ambiente = {**limpo, "PULSO_DE_MENTIRA_ANOTA": str(anota), "DELTA11_REGISTRY": str(registro),
                    "HOME": str(tmp / "casa"), "USERPROFILE": str(tmp / "casa")}
        com_memoria = ("--memoria", str(memoria), "--saidas", str(tmp / "saidas"))

        inicio = time.monotonic()
        primeira = rodar(raiz, ambiente, *com_memoria)
        segundos = time.monotonic() - inicio
        conferir("os dois pulsos passam e rodam ao mesmo tempo (menos de 3,5 s para dois de 2 s)",
                 primeira.returncode == 0 and len(anotados(anota)) == 2 and segundos < 3.5, primeira.stdout + primeira.stderr + f"\n{segundos:.1f} s")

        repetida = rodar(raiz, ambiente, *com_memoria)
        conferir("com os mesmos arquivos, nenhum pulso roda de novo",
                 repetida.returncode == 0 and " 0 rodam agora" in repetida.stdout and len(anotados(anota)) == 2, repetida.stdout + repetida.stderr)

        (raiz / "v7" / "02-regras" / "uma-fonte.md").write_text("uma letra mudada\n", encoding="utf-8")
        mudada = rodar(raiz, ambiente, *com_memoria)
        conferir("uma letra mudada em v7/ faz os pulsos rodarem", mudada.returncode == 0 and len(anotados(anota)) == 4, mudada.stdout + mudada.stderr)

        registro.write_text('{"projects": ["/outro/nome"]}\n', encoding="utf-8")
        de_fora = rodar(raiz, ambiente, *com_memoria)
        conferir("o arquivo de fora que o vigia das regras lê (os nomes de projeto) faz ele rodar de novo, e só ele",
                 de_fora.returncode == 0 and anotados(anota)[4:] == ["conferir-regras |"], de_fora.stdout + "\n".join(anotados(anota)))

        quebra = raiz / "v7" / "02-regras" / "ferramentas" / "quebra-plantada.txt"
        quebra.write_text("quebra\n", encoding="utf-8")
        resumo = tmp / "resumo.md"
        quebrada = rodar(raiz, ambiente, *com_memoria, "--resumo", str(resumo))
        texto_do_resumo = resumo.read_text(encoding="utf-8") if resumo.is_file() else ""
        conferir("a falha é dita: qual pulso falhou e a linha onde quebrou",
                 quebrada.returncode == 1 and "FALHARAM no " in quebrada.stdout and "conferir-regras" in quebrada.stdout
                 and "### conferir-regras" in texto_do_resumo and "ERRADO: a quebra plantada" in texto_do_resumo, quebrada.stdout + texto_do_resumo)
        antes = len(anotados(anota))
        de_novo = rodar(raiz, ambiente, *com_memoria)
        conferir("a falha não vira aprovação: com os mesmos arquivos, o pulso que falhou roda de novo e falha",
                 de_novo.returncode == 1 and len(anotados(anota)) == antes + 2, de_novo.stdout)
        quebra.unlink()

        com_git = {**ambiente, "GIT_DIR": str(tmp / "outro.git"), "GIT_INDEX_FILE": str(tmp / "outro-index"), "GIT_CONFIG_COUNT": "1"}
        antes = len(anotados(anota))
        sem_git = rodar(raiz, com_git, "--sem-memoria", "--saidas", str(tmp / "saidas"))
        recebidos = anotados(anota)[antes:]
        conferir("os pulsos não recebem nenhuma variável GIT_* de quem grava",
                 sem_git.returncode == 0 and sorted(recebidos) == ["conferir-regras |", "testar-vigia |"], "\n".join(recebidos))

        (raiz / "v7" / "02-regras" / "ferramentas" / "testar-vigia.py").unlink()
        sumido = rodar(raiz, ambiente, "--sem-memoria", "--saidas", str(tmp / "saidas"))
        conferir("o pulso cujo programa sumiu é falha, não um pulo calado",
                 sumido.returncode == 1 and "FALHARAM no " in sumido.stdout and "testar-vigia" in sumido.stdout, sumido.stdout)

        if ESTEIRA.is_file():
            chave_falsa = "AK" + "IA" + "Q7" * 8  # em pedaços: inteira, a varredura deste mesmo repositório a tomaria por chave de verdade
            diferenca = tmp / "linhas-novas.diff"
            diferenca.write_text(f"+++ b/produto/config.py\n@@ -0,0 +3 @@\n+ACESSO = {chave_falsa!r}\n", encoding="utf-8")
            com_esteira = montar_raiz(tmp / "com-esteira")
            (com_esteira / "v7" / "03-motor" / "esteira").mkdir(parents=True)
            shutil.copy2(ESTEIRA, com_esteira / "v7" / "03-motor" / "esteira" / "esteira.py")
            if (ESTEIRA.parents[1] / "ganchos" / "segredos.py").is_file():  # desde 19/12 a lista mora no segredos.py; a esteira só aponta
                (com_esteira / "v7" / "03-motor" / "ganchos").mkdir(parents=True)
                shutil.copy2(ESTEIRA.parents[1] / "ganchos" / "segredos.py", com_esteira / "v7" / "03-motor" / "ganchos" / "segredos.py")
            segredo = rodar(com_esteira, ambiente, "--sem-memoria", "--saidas", str(tmp / "saidas"), "--linhas-novas", str(diferenca))
            saida = segredo.stdout + segredo.stderr
            conferir("a linha nova com o formato de um segredo é recusada, com o arquivo e a linha, sem mostrar o segredo",
                     segredo.returncode == 1 and "RECUSOU" in saida and "produto/config.py, linha 3: chave da AWS" in saida and chave_falsa not in saida, saida)
            rodador = carregar_o_rodador()
            formatos = rodador.formatos_de_segredo(RAIZ_DAS_REGRAS.parents[1])
            linha_apagada = rodador.segredos_nas_linhas_novas(f"+++ b/a.py\n@@ -1 +0,0 @@\n-ACESSO = {chave_falsa!r}\n", formatos)
            conferir("a linha apagada (a que sai do arquivo) não é tomada por segredo novo", formatos != [] and linha_apagada == [])
        else:
            print("  PULADO — segredo nas linhas novas: esta cópia não tem a esteira (os formatos de segredo moram nela)")

    if falhas:
        print(f"PULSO FALHOU — rodar-pulsos.py errou em {len(falhas)} caso(s): {', '.join(falhas)}")
        return 1
    print("PULSO OK — rodar-pulsos.py roda ao mesmo tempo, lembra só do que passou, diz onde quebrou e recusa segredo nas linhas novas.")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
