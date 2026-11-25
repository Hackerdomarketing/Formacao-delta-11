"""A junção do `config.toml` da casa do Delta-11 para o Codex com o MiniMax (`~/.delta-11/codex-minimax/config.toml`), usada pelo instalador.

A casa é o `CODEX_HOME` do atalho `delta11-minimax`. O Codex grava nela o que é dele (a confiança nas pastas, `[projects."<pasta>"] trust_level`, e outras escolhas):
a junção NUNCA apaga isso e nunca reescreve o arquivo se não consegue prová-lo válido depois. O que o Delta-11 acrescenta fica num bloco com marcas
(`# >>> delta-11 ... <<<`), que a próxima junção troca por inteiro, em DUAS partes:
  1. no ALTO do arquivo, as chaves soltas (`model_provider`, `model`, `model_context_window` e `forced_login_method`): em TOML, uma chave solta escrita depois de qualquer `[tabela]` passa a pertencer a ela,
     então estas precisam vir antes de todas as tabelas, inclusive das que o Codex já gravou;
  2. no FIM do arquivo, a tabela do fornecedor, `[model_providers.minimax]` (uma tabela escrita no alto engoliria as chaves soltas do dono que vêm depois dela).
A chave do MiniMax nunca está aqui: o fornecedor só diz o NOME da variável (`env_key`), e o atalho entrega o valor ao processo do `codex`.

Sem biblioteca de escrita de TOML na biblioteca padrão: a junção é de texto, e o resultado é conferido com `tomllib` (no Python 3.9 e 3.10, o `tomli` de `bibliotecas-de-terceiros/`, a mesma biblioteca) antes de valer.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.9 e 3.10 (o python3 que vem no Mac é o 3.9): o tomli, a mesma biblioteca antes de virar o tomllib (bibliotecas-de-terceiros/LEIA-ME.md)
    sys.path.insert(0, str(Path(__file__).resolve().parent / "bibliotecas-de-terceiros"))
    import tomli as tomllib

MODELO = "MiniMax-M3.1-Flash"  # o mesmo `modelo_forte` dos perfis minimax-assinatura e minimax-api (agentes/perfis-de-ia.json)
VARIAVEL_DA_CHAVE = "MINIMAX_API_KEY"
# As chaves soltas que a página da MiniMax para o Codex pede (https://platform.minimax.io/docs/m-plan/codex.md, lida em 2026-11-20), menos a `preferred_auth_method`,
# que a referência de configuração do Codex de hoje não traz mais (https://learn.chatgpt.com/docs/config-file/config-reference, lida em 2026-11-20):
#   `model_context_window`: o Codex não conhece o MiniMax, e sem o tamanho da janela ele não sabe quando resumir a conversa (a MiniMax recomenda 512K);
#   `forced_login_method = "api"`: o Codex entra pela chave, nunca pelo login do ChatGPT.
CHAVES_SOLTAS = {"model_provider": "minimax", "model": MODELO, "model_context_window": 524288, "forced_login_method": "api"}
FORNECEDOR = {"name": "MiniMax", "base_url": "https://api.minimax.io/v1", "wire_api": "responses", "env_key": VARIAVEL_DA_CHAVE}

def valor_em_toml(valor: str | int) -> str:
    """Um valor das chaves soltas escrito em TOML: número como está, texto entre aspas (os textos daqui não têm aspas nem barras)."""
    return str(valor) if isinstance(valor, int) else f'"{valor}"'


INICIO = "# >>> delta-11 (bloco do instalador: ele o reescreve a cada atualização; o que for escrito aqui dentro se perde) >>>"
FIM = "# <<< delta-11 <<<"
BLOCO = re.compile(r"^# >>> delta-11 .*?^# <<< delta-11 <<<[ \t]*\n?", re.DOTALL | re.MULTILINE)

PARTE_DE_CIMA = "\n".join([
    INICIO,
    "# A porta `minimax` do Delta-11: o Codex com o MiniMax como cérebro. Parte 1 de 2: as chaves soltas, no alto do arquivo, antes de qualquer [tabela].",
    *[f"{chave} = {valor_em_toml(valor)}" for chave, valor in CHAVES_SOLTAS.items()],
    FIM,
])
PARTE_DE_BAIXO = "\n".join([
    INICIO,
    f"# Parte 2 de 2: o fornecedor MiniMax. A chave não fica aqui: o atalho `delta11-minimax` a entrega ao `codex` na variável {VARIAVEL_DA_CHAVE}.",
    "[model_providers.minimax]",
    f'name = "{FORNECEDOR["name"]}"',
    f'base_url = "{FORNECEDOR["base_url"]}"',
    f'wire_api = "{FORNECEDOR["wire_api"]}"',
    f'env_key = "{FORNECEDOR["env_key"]}"',
    FIM,
])


class ConfigRecusada(Exception):
    """O arquivo existente não deixa a junção fazer-se com segurança (o texto diz por quê); nada foi mudado."""


def juntar(existente: str) -> str:
    """O `config.toml` novo: o que já havia (fora do bloco do Delta-11, que é trocado por inteiro), as chaves soltas no alto e a tabela do fornecedor no fim."""
    quebra = "\r\n" if "\r\n" in existente else "\n"
    texto = BLOCO.sub("", existente.replace("\r\n", "\n"))
    try:
        atual = tomllib.loads(texto)
    except tomllib.TOMLDecodeError as erro:
        raise ConfigRecusada(f"o config.toml da casa do MiniMax não é um TOML válido ({erro}): conserte-o, ou guarde-o em outro nome, e rode de novo. Nada foi mudado.")
    em_conflito = [chave for chave in CHAVES_SOLTAS if chave in atual]
    if isinstance(atual.get("model_providers"), dict) and "minimax" in atual["model_providers"]:
        em_conflito.append("[model_providers.minimax]")
    if em_conflito:
        raise ConfigRecusada(f"o config.toml da casa do MiniMax já tem {', '.join(f'`{c}`' for c in em_conflito)} fora do bloco do Delta-11, e o TOML não aceita a mesma chave duas vezes: "
                             "apague essas linhas do arquivo (o Delta-11 põe as dele) e rode de novo. Nada foi mudado.")
    corpo = texto.strip("\n")
    novo = "\n".join([PARTE_DE_CIMA, "", *([corpo, ""] if corpo else []), PARTE_DE_BAIXO]) + "\n"
    conferido = tomllib.loads(novo)  # se a junção estragou o arquivo, levanta aqui e nada é gravado
    certo = (all(conferido.get(chave) == valor for chave, valor in CHAVES_SOLTAS.items())  # no nível de cima, não dentro de uma tabela do dono
             and conferido.get("model_providers", {}).get("minimax") == FORNECEDOR)
    if not certo:
        raise ConfigRecusada("a junção não deu o config.toml que o Delta-11 precisa (o do arquivo existente tem algo que a atrapalha): nada foi mudado; mande o arquivo a quem mantém o Delta-11.")
    # O que o dono (ou o Codex) tinha continua igual: tudo, menos as três coisas que a junção pôs.
    sem_o_nosso = {chave: valor for chave, valor in conferido.items() if chave not in CHAVES_SOLTAS and chave != "model_providers"}
    do_dono = {chave: valor for chave, valor in atual.items() if chave != "model_providers"}
    outros_fornecedores = {nome: v for nome, v in conferido.get("model_providers", {}).items() if nome != "minimax"}
    if sem_o_nosso != do_dono or outros_fornecedores != atual.get("model_providers", {}):
        raise ConfigRecusada("a junção mudaria algo do config.toml que o dono tinha: nada foi mudado.")
    return novo.replace("\n", quebra)
