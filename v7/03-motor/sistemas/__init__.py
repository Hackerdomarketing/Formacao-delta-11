"""A gaveta do sistema do Delta-11 v7: o que muda de um computador para outro (o Mac e o Windows; o Linux e o WSL só são detectados, para o instalador recusá-los).

Um arquivo por sistema, com as mesmas funções:
  mac.py      o `sandbox-exec` (a caixa do produto), o Chaveiro, os processos pelo `ps`
  linux.py    os processos pelo `ps`, só para a máquina Linux da automação do GitHub (o Delta-11 v7 não roda no Linux nem no WSL; o resto recusa)
  windows.py  o cercado (`srt`), a tranca das pastas protegidas, o Gerenciador de Credenciais, os processos e a trava de arquivo (o Windows direto)

`qual()` diz o sistema e é detectado a cada chamada (nunca guardado): o que a pasta diz de si (`sistema:` em
`.delta-11/motor/VERSAO`) serve só para comparar com ele. `gaveta()` devolve o arquivo do sistema de agora.

Quem usa: os ganchos, a esteira, o instalador e os pulsos carregam este arquivo pelo caminho (o motor roda isolado,
`python3 -I`, onde importar pelo nome não acha), com o `carregar_sistemas` que cada um tem.
"""
from __future__ import annotations

import importlib.util
import os
import platform
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SISTEMAS = ("mac", "linux", "wsl2", "wsl1", "windows")
# O arquivo de cada sistema: o WSL é Linux por dentro.
ARQUIVO_DO = {"mac": "mac", "linux": "linux", "wsl2": "linux", "wsl1": "linux", "windows": "windows"}
# O que cada arquivo de sistema tem de ter (o pulso confere): a mesma porta nos três.
FUNCOES = ("perfil_do_sandbox_exec", "preso_em_outra_caixa", "tem_sandbox_exec", "processo_existe",
           "nome_do_processo", "ancestral_chamado", "inicio_do_processo", "comando_do_python")


def qual(sistema_do_python: str | None = None, versao_do_kernel: str | None = None, ambiente: dict | None = None) -> str:
    """O sistema deste computador: `mac`, `linux`, `wsl2`, `wsl1` ou `windows`. Os três argumentos só existem para o pulso
    provar cada caso sem estar naquele sistema."""
    sistema = sistema_do_python if sistema_do_python is not None else platform.system()
    if sistema == "Darwin":
        return "mac"
    if sistema != "Linux":
        return "windows"
    ambiente = os.environ if ambiente is None else ambiente
    if versao_do_kernel is None:
        try:
            versao_do_kernel = Path("/proc/version").read_text(encoding="utf-8", errors="replace")
        except OSError:
            versao_do_kernel = ""
    texto = versao_do_kernel.lower()
    if not (ambiente.get("WSL_DISTRO_NAME") or "microsoft" in texto):
        return "linux"
    # O WSL2 tem o núcleo da Microsoft ("5.15.x-microsoft-standard-WSL2"); o WSL1 diz só "Microsoft" ("4.4.0-19041-Microsoft").
    # A provar num Windows de verdade (plano, etapa 0): a fonte não confirma a marca exata.
    return "wsl1" if "microsoft" in texto and "wsl2" not in texto and "microsoft-standard" not in texto else "wsl2"


def carregar(nome: str):
    """O arquivo de um sistema (`mac`, `linux`, `windows`), carregado pelo caminho."""
    especificacao = importlib.util.spec_from_file_location(f"sistemas_{nome}", AQUI / f"{nome}.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def gaveta():
    """O arquivo do sistema de agora."""
    return carregar(ARQUIVO_DO[qual()])


def comando_do_python() -> str:
    """O programa que roda os `.py` do motor neste sistema (no Mac e na máquina Linux da automação: `python3`)."""
    return gaveta().comando_do_python()
