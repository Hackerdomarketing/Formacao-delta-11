"""A junção do `config.toml` da casa do Delta-11 para o Kimi Code (`~/.delta-11/kimi/config.toml`), usada pelo instalador.

A casa guarda o login e as conversas do Kimi; o arquivo pode ter o que o dono já pôs (modelo, tema, chaves): a junção NUNCA o apaga nem o lê além do que precisa,
e nunca o reescreve se não consegue prová-lo válido depois. O que o Delta-11 acrescenta fica num bloco com marcas (`# >>> delta-11 ... <<<`), que a próxima
junção troca por inteiro; só duas coisas se juntam dentro de tabelas que o arquivo já tenha: `[tools] disabled` (une as listas) e `[subagent] timeout_ms`.

Sem biblioteca de escrita de TOML na biblioteca padrão: a junção é de texto, e o resultado é conferido com `tomllib` (no Python 3.9 e 3.10, o `tomli` de `bibliotecas-de-terceiros/`, a mesma biblioteca) antes de valer.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.9 e 3.10 (o python3 que vem no Mac é o 3.9): o tomli, a mesma biblioteca antes de virar o tomllib (bibliotecas-de-terceiros/LEIA-ME.md)
    sys.path.insert(0, str(Path(__file__).resolve().parent / "bibliotecas-de-terceiros"))
    import tomli as tomllib

INICIO = "# >>> delta-11 (bloco do instalador: ele o reescreve a cada atualização; o que for escrito aqui dentro se perde) >>>"
FIM = "# <<< delta-11 <<<"
BLOCO = re.compile(r"^# >>> delta-11 .*?^# <<< delta-11 <<<[ \t]*\n?", re.DOTALL | re.MULTILINE)


class ConfigRecusada(Exception):
    """O arquivo existente não deixa a junção fazer-se com segurança (o texto diz por quê); nada foi mudado."""


def comando_em_toml(comando: str) -> str:
    """O comando, pronto para ir dentro de uma string entre aspas do TOML (barras e aspas escapadas)."""
    return json.dumps(comando, ensure_ascii=False)[1:-1]


def fim_do_valor(texto: str, inicio: int) -> int:
    """O índice logo depois do valor que começa em `inicio` (uma lista, que pode ocupar várias linhas, ou um valor de uma linha só)."""
    i, profundidade, comecou_lista = inicio, 0, False
    while i < len(texto):
        c = texto[i]
        if c in "\"'":
            triplo = texto.startswith(c * 3, i)
            marca = c * 3 if triplo else c
            i += len(marca)
            while i < len(texto) and not texto.startswith(marca, i):
                i += 2 if (c == '"' and texto[i] == "\\") else 1
            i += len(marca)
            continue
        if c == "[":
            profundidade += 1
            comecou_lista = True
        elif c == "]":
            profundidade -= 1
            if comecou_lista and profundidade == 0:
                return i + 1
        elif c == "#" and not comecou_lista:
            return i
        elif c == "\n" and not comecou_lista:
            return i
        i += 1
    return i


def trocar_ou_acrescentar(texto: str, tabela: str, chave: str, valor: str) -> str:
    """Põe `chave = valor` na tabela `[tabela]` que o arquivo já tem: troca a chave se existe (o valor inteiro, ainda que de várias linhas), ou a acrescenta logo abaixo do cabeçalho."""
    linhas = texto.split("\n")
    cabecalho = next((i for i, l in enumerate(linhas) if re.fullmatch(rf"\s*\[{re.escape(tabela)}\]\s*(#.*)?", l)), None)
    if cabecalho is None:
        raise ConfigRecusada(f"o config.toml tem `{tabela}` de um jeito que a junção não sabe editar (sem o cabeçalho `[{tabela}]`): ponha `{chave}` nele à mão, ou apague a tabela e rode de novo.")
    fim_da_tabela = next((i for i in range(cabecalho + 1, len(linhas)) if re.match(r"\s*\[", linhas[i])), len(linhas))
    for i in range(cabecalho + 1, fim_da_tabela):
        achado = re.match(rf"(\s*){re.escape(chave)}\s*=\s*", linhas[i])
        if achado:
            antes = "\n".join(linhas[:i]) + ("\n" if i else "")
            resto = "\n".join(linhas[i:])
            inicio = achado.end()
            fim = fim_do_valor(resto, inicio)
            return antes + f"{achado.group(1)}{chave} = {valor}" + resto[fim:]
    linhas.insert(cabecalho + 1, f"{chave} = {valor}")
    return "\n".join(linhas)


def acrescentar_na_lista(texto: str, tabela: str, chave: str, itens: list[str]) -> str:
    """Põe `itens` no começo da lista `chave` da tabela `[tabela]` que o arquivo já tem, sem tocar no resto dela (os comentários e a ordem do dono ficam)."""
    linhas = texto.split("\n")
    cabecalho = next((i for i, l in enumerate(linhas) if re.fullmatch(rf"\s*\[{re.escape(tabela)}\]\s*(#.*)?", l)), None)
    if cabecalho is None:
        raise ConfigRecusada(f"o config.toml tem `{tabela}` de um jeito que a junção não sabe editar (sem o cabeçalho `[{tabela}]`): ponha `{chave}` nele à mão, ou apague a tabela e rode de novo.")
    fim_da_tabela = next((i for i in range(cabecalho + 1, len(linhas)) if re.match(r"\s*\[", linhas[i])), len(linhas))
    for i in range(cabecalho + 1, fim_da_tabela):
        achado = re.match(rf"(\s*{re.escape(chave)}\s*=\s*)\[", linhas[i])
        if achado:
            posicao = len("\n".join(linhas[:i])) + (1 if i else 0) + achado.end()
            return texto[:posicao] + "".join(json.dumps(item, ensure_ascii=False) + ", " for item in itens) + texto[posicao:]
    raise ConfigRecusada(f"a chave `{chave}` de `[{tabela}]` não é uma lista escrita com `[`: conserte à mão.")


def juntar(existente: str, modelo: str, comando_do_vigia: str) -> str:
    """O `config.toml` novo: o que já havia, mais o do Delta-11. `modelo` é o config-modelo.toml (porta_do_kimi.py); `comando_do_vigia` o texto que vai no lugar de `@VIGIA@`."""
    quebra = "\r\n" if "\r\n" in existente else "\n"
    texto = BLOCO.sub("", existente.replace("\r\n", "\n"))
    try:
        atual = tomllib.loads(texto)
    except tomllib.TOMLDecodeError as erro:
        raise ConfigRecusada(f"o config.toml da casa do Kimi não é um TOML válido ({erro}): conserte-o, ou guarde-o em outro nome, e rode de novo. Nada foi mudado.")
    pedido = tomllib.loads(modelo.replace("@VIGIA@", comando_em_toml(comando_do_vigia)))
    do_bloco: list[str] = []
    desligadas = list(atual["tools"].get("disabled", [])) if isinstance(atual.get("tools"), dict) else []
    faltam = [f for f in pedido["tools"]["disabled"] if f not in desligadas]
    for tabela, chave, valor in (("tools", "disabled", json.dumps(desligadas + faltam, ensure_ascii=False)), ("subagent", "timeout_ms", str(pedido["subagent"]["timeout_ms"]))):
        if tabela in atual:
            if not isinstance(atual[tabela], dict):
                raise ConfigRecusada(f"o config.toml tem `{tabela}` que não é uma tabela: conserte à mão.")
            if chave == "disabled" and "disabled" in atual[tabela]:
                texto = acrescentar_na_lista(texto, tabela, chave, faltam) if faltam else texto
            else:
                texto = trocar_ou_acrescentar(texto, tabela, chave, valor)
        else:
            do_bloco += [f"[{tabela}]", f"{chave} = {valor}", ""]
    resto = modelo[modelo.index("[[hooks]]"):].replace("@VIGIA@", comando_em_toml(comando_do_vigia))
    bloco = "\n".join([INICIO, *do_bloco, resto.rstrip("\n"), FIM]) + "\n"
    novo = (texto.rstrip("\n") + "\n\n" if texto.strip() else "") + bloco
    conferido = tomllib.loads(novo)  # se a junção estragou o arquivo, levanta aqui e nada é gravado
    ok = (set(pedido["tools"]["disabled"]) <= set(conferido.get("tools", {}).get("disabled", [])) and conferido.get("subagent", {}).get("timeout_ms") == pedido["subagent"]["timeout_ms"]
          and all(h in conferido.get("hooks", []) for h in pedido["hooks"]) and all(r in conferido.get("permission", {}).get("rules", []) for r in pedido["permission"]["rules"]))
    if not ok:
        raise ConfigRecusada("a junção não deu o config.toml que o Delta-11 precisa (o do arquivo existente tem algo que a atrapalha): nada foi mudado; mande o arquivo a quem mantém o Delta-11.")
    # O que o dono tinha continua igual: as chaves de antes, fora as duas que a junção une.
    for chave, valor in atual.items():
        if chave not in ("tools", "subagent", "hooks", "permission") and conferido.get(chave) != valor:
            raise ConfigRecusada(f"a junção mudaria `{chave}` do config.toml: nada foi mudado.")
    return novo.replace("\n", quebra)
