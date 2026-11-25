"""As marcas de "já provado" que os pulsos do instalador, dos perfis de IA e da junção do Windows deixam para as instalações deles.

No Mac cada instalação do pulso repete a trava, a tela do app e os agentes (segundos). No Windows ela repetiria também o teste de verdade do cercado,
e o `srt` de cada teste custa minutos de máquina no GitHub. Então o pulso faz cada prova UMA vez, de verdade, e só se passa deixa a marca com a
impressão digital do que provou (`instalar.py` só aceita a marca cuja digital bate: a variável sozinha não pula nada).

Fora do Windows nada disto roda: devolve vazio e as instalações seguem como sempre.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

FERRAMENTAS = Path(__file__).resolve().parent


def carregar_o_instalador():
    especificacao = importlib.util.spec_from_file_location("instalar_das_marcas", FERRAMENTAS / "instalar.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def preparar(pasta: Path, ambiente: dict, dizer=print) -> tuple[dict[str, str], list[str]]:
    """Faz as provas do motor e do cercado uma vez, no Windows. Devolve (as variáveis de ambiente das marcas que passaram, o que não passou).
    `dizer` recebe cada frase de resultado (os pulsos passam o `conferir` deles)."""
    if os.name != "nt":
        return {}, []
    instalador = carregar_o_instalador()
    marcas: dict[str, str] = {}
    falhou: list[str] = []
    for script, opcao in (("montar-agentes.py", ["--conferir"]), ("testar-trava.py", []), ("testar-tela-do-app.py", ["--sem-janela"])):
        feito = subprocess.run([sys.executable, "-B", str(FERRAMENTAS / script), *opcao], capture_output=True, text=True, env=ambiente, encoding="utf-8", errors="replace")
        if feito.returncode != 0:
            falhou.append(f"{script}: {(feito.stdout + feito.stderr).strip()[-400:]}")
        dizer(f"(Windows) o pulso {script} passa uma vez, para a marca das instalações", feito.returncode == 0)
    if not falhou:
        marca = pasta / instalador.MARCA_DO_PULSO_DO_MOTOR
        marca.write_text(instalador.digital_do_motor(), encoding="utf-8")
        marcas["DELTA11_PULSO_DO_MOTOR_FEITO"] = str(marca)
    marca_do_cercado = instalador.provar_o_cercado_e_deixar_a_marca(pasta)
    dizer("(Windows) o teste de verdade do cercado passa uma vez, para a marca das instalações", marca_do_cercado is not None)
    if marca_do_cercado is None:
        falhou.append("o teste de verdade do cercado")
    else:
        marcas["DELTA11_PULSO_DO_CERCADO_FEITO"] = str(marca_do_cercado)
    return marcas, falhou
