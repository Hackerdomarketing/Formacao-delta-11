"""A gaveta do Linux (e do WSL, que é Linux por dentro). O Delta-11 v7 NÃO roda no Linux: o instalador o recusa (Etapa 3-nova do plano). Esta gaveta existe só
para a máquina Linux da automação do repositório (o GitHub), que roda `sh esteira --automacao` num produto que o dono instalou no Mac: lá a esteira precisa dos
processos, pelo `ps` e pelo sinal 0, igual ao Mac (o código está em `_posix.py`), e do `python3`. Todo o resto recusa com uma frase clara."""
from __future__ import annotations

import importlib.util
from pathlib import Path

NOME = "linux"
NAO_EXISTE = "o Delta-11 v7 não roda no Linux (esta gaveta serve só aos processos da automação do repositório)"

_especificacao = importlib.util.spec_from_file_location("sistemas__posix", Path(__file__).with_name("_posix.py"))
_posix = importlib.util.module_from_spec(_especificacao)
_especificacao.loader.exec_module(_posix)
comando_do_python = _posix.comando_do_python
processo_existe = _posix.processo_existe
nome_do_processo = _posix.nome_do_processo
ancestral_chamado = _posix.ancestral_chamado
inicio_do_processo = _posix.inicio_do_processo
travar_arquivo = _posix.travar_arquivo  # Etapa 3W
destravar_arquivo = _posix.destravar_arquivo
sinais_de_encerramento = _posix.sinais_de_encerramento
substituir_processo = _posix.substituir_processo


def tem_sandbox_exec() -> bool:
    return False  # o sandbox-exec é do Mac


def perfil_do_sandbox_exec(*args, **opcoes) -> str:
    raise NotImplementedError(f"{NAO_EXISTE}: a caixa do produto")


def preso_em_outra_caixa() -> bool:
    raise NotImplementedError(f"{NAO_EXISTE}: a conferência da caixa")
