#!/usr/bin/env python3
"""A preparação das peças prontas de um produto: um programa, não um agente.

Roda pela caixa do produto, pelo CRONOS: `python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py olhar pecas <base> [peça ...]`.
<base> é uma das bases do cardápio (`.delta-11/motor/cardapio.json`); as peças a mais são as de `quando_precisar` que a Luz pede,
ou peças de fora, escritas `<território>:<nome>` ou `<território>:<nome>@<versão>` (decisão do dono, 2026-11-29: o cardápio é a
lista mínima, não o limite). A peça de fora entra sem perguntar ao dono se passa na porta de fora: existe na loja oficial, versão
final publicada há `espera_dias` ou mais, licença da lista, `baixadas_por_semana_min` ou mais, versão nova nos últimos
`sem_versao_nova_dias_max`, nenhuma falha alta, crítica ou maliciosa conhecida naquela versão (OSV; média e baixa só avisam) e
fora da lista `fora` do cardápio. Os
números ficam em `porta_de_fora` no cardápio. Sem internet, a peça de fora não entra.

Para cada peça: confere na loja oficial se a versão fixada existe, é final, não foi retirada e tem a licença do cardápio; busca o
manual daquela versão no Context7 (uma consulta por peça; com o identificador vazio no cardápio, duas, e o identificador fica
guardado); grava o manual em `.delta-11/pecas/manuais/` e a lista em `.delta-11/pecas/preparadas.json`, que a esteira usa para
recusar peça fora da lista. O manual que já existe não é buscado de novo. Sem internet ou sem cota, a peça fica sem manual e a linha
diz por quê. Cada linha começa por `OK`, `FALTA` ou `INFORMA`. Só biblioteca padrão.

Para os testes: `DELTA11_NPM` e `DELTA11_CTX7` trocam os comandos; `DELTA11_PYPI` troca o endereço da loja do Python;
`DELTA11_BAIXADAS_NPM`, `DELTA11_BAIXADAS_PYPI` e `DELTA11_OSV` trocam os endereços da contagem de uso e das falhas conhecidas.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CTX7_FIXO = "ctx7@0.13.1"  # a versão da linha de comando do Context7 é fixa: um pacote novo não muda o que o motor faz
PRE_LANCAMENTO = re.compile(r"-|[\d.](a|b|rc|dev|pre)\d*$", re.IGNORECASE)  # 1.0b2, 2.0rc1 e 1.0.dev6 são de teste


def comando(variavel: str, padrao: list[str]) -> list[str]:
    valor = os.environ.get(variavel)
    return shlex.split(valor, posix=os.name != "nt") if valor else padrao  # no Windows, as barras do caminho ficam (12/12)


def programa_achado(nome: str) -> str:
    """O programa pelo caminho inteiro que o sistema acha: no Windows `npm` e `npx` são `npm.cmd` e `npx.cmd`, e o subprocess sem shell não os
    acha só pelo nome. O que o sistema não acha fica como veio (o erro de não achar aparece na própria chamada)."""
    return shutil.which(nome) or nome


def caminho_no_produto(arquivo: Path, raiz: Path) -> str:
    """O caminho do arquivo a partir da raiz do produto, sempre com `/`: é o que vai para o arquivo de dados (`preparadas.json`), que o
    Mac, o Linux e o Windows leem do mesmo jeito."""
    return arquivo.relative_to(raiz).as_posix()


def rodar(partes: list[str], espera: int = 120) -> tuple[int, str]:
    partes = [programa_achado(partes[0]), *partes[1:]] if partes else partes
    try:
        feito = subprocess.run(partes, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=espera, stdin=subprocess.DEVNULL,
                               env={**os.environ, "CTX7_TELEMETRY_DISABLED": "1"})
    except (OSError, subprocess.TimeoutExpired) as erro:
        return 1, str(erro)
    return feito.returncode, feito.stdout if feito.returncode == 0 else (feito.stderr or feito.stdout)


def licenca_igual(achada: str, esperada: str) -> bool:
    limpa = lambda t: re.sub(r"[\s()]", "", t or "").lower()
    return bool(achada) and limpa(achada) == limpa(esperada)


def conferir_npm(peca: dict) -> list[str]:
    nome, versao = peca["nome"], peca["versao"]
    codigo, saida = rodar([*comando("DELTA11_NPM", ["npm"]), "view", f"{nome}@{versao}", "version", "license", "deprecated", "dependencies", "--json"])
    if codigo != 0 or not saida.strip():
        return [f"FALTA {nome}@{versao}: a loja (npm) não confirmou a versão ({saida.strip()[:120] or 'sem resposta'})."]
    try:
        dados = json.loads(saida)
    except ValueError:
        return [f"FALTA {nome}@{versao}: a loja respondeu algo que não é a ficha da peça."]
    if isinstance(dados, list):  # npm view de um intervalo devolve uma lista; a versão é exata, então vale a última
        dados = dados[-1] if dados else {}
    falhas = []
    if dados.get("version") != versao:
        falhas.append(f"FALTA {nome}@{versao}: a loja não tem esta versão exata (achou {dados.get('version') or 'nenhuma'}).")
    if PRE_LANCAMENTO.search(versao):
        falhas.append(f"FALTA {nome}@{versao}: é uma versão de teste, não final.")
    if dados.get("deprecated"):
        falhas.append(f"FALTA {nome}@{versao}: a loja marca como abandonada ({str(dados['deprecated'])[:80]}).")
    if not licenca_igual(str(dados.get("license", "")), peca.get("licenca", "")):
        falhas.append(f"FALTA {nome}@{versao}: a licença na loja é {dados.get('license') or 'nenhuma'}, e o cardápio diz {peca.get('licenca')}.")
    if falhas:
        return falhas
    return [f"OK {nome}@{versao}: versão final na loja, licença {dados.get('license')}, puxa {len(dados.get('dependencies') or {})} outras peças."]


def conferir_pypi(peca: dict) -> list[str]:
    nome, versao = peca["nome"], peca["versao"]
    base = os.environ.get("DELTA11_PYPI", "https://pypi.org/pypi")
    try:
        with urllib.request.urlopen(f"{base}/{nome}/{versao}/json", timeout=30) as resposta:
            dados = json.load(resposta)
    except (urllib.error.URLError, OSError, ValueError) as erro:
        return [f"FALTA {nome}=={versao}: a loja (PyPI) não confirmou a versão ({str(erro)[:120]})."]
    info = dados.get("info") or {}
    falhas = []
    if info.get("version") != versao:
        falhas.append(f"FALTA {nome}=={versao}: a loja não tem esta versão exata.")
    if PRE_LANCAMENTO.search(versao):
        falhas.append(f"FALTA {nome}=={versao}: é uma versão de teste, não final.")
    if any(arquivo.get("yanked") for arquivo in dados.get("urls") or []):
        falhas.append(f"FALTA {nome}=={versao}: a loja marca esta versão como retirada.")
    achada = info.get("license_expression") or info.get("license") or ""
    classificadores = " ".join(info.get("classifiers") or [])
    esperada = peca.get("licenca", "")
    if not (licenca_igual(achada, esperada) or esperada.replace("-Clause", "").replace("-", " ").lower() in classificadores.lower()):
        falhas.append(f"FALTA {nome}=={versao}: a licença na loja é {achada[:40] or 'nenhuma'}, e o cardápio diz {esperada}.")
    if falhas:
        return falhas
    return [f"OK {nome}=={versao}: versão final na loja, licença {achada[:40] or esperada}, puxa {len(info.get('requires_dist') or [])} outras peças."]


def nome_do_arquivo(peca: dict) -> str:
    return re.sub(r"[^a-z0-9.-]+", "-", peca["nome"].lower()).strip("-") + "@" + peca["versao"] + ".md"


def identificador(peca: dict, guardados: dict) -> tuple[str, list[str]]:
    if peca.get("context7"):
        return peca["context7"], []
    if guardados.get(peca["nome"]):
        return guardados[peca["nome"]], []
    codigo, saida = rodar([*comando("DELTA11_CTX7", ["npx", "-y", CTX7_FIXO]), "library", peca["nome"], peca.get("pergunta", ""), "--json"])
    try:
        achados = json.loads(saida) if codigo == 0 else []
    except ValueError:
        achados = []
    if not achados or not isinstance(achados, list) or not achados[0].get("id"):
        return "", [f"FALTA manual de {peca['nome']}: o Context7 não achou a peça ({saida.strip()[:100] or 'sem resposta'})."]
    guardados[peca["nome"]] = achados[0]["id"]
    return achados[0]["id"], [f"INFORMA {peca['nome']}: identificador do Context7 achado e guardado: {achados[0]['id']}."]


def versao_entregue(peca: dict, dados: dict) -> tuple[str, bool]:
    """(a versão que o Context7 entregou, se ela é a pedida). Ele responde `version` como texto ou como
    {"requested", "served", "status"}; um `libraryId` terminado em `@<versão>` também confirma."""
    if str(dados.get("libraryId", "")).endswith("@" + peca["versao"]):
        return peca["versao"], True
    versao = dados.get("version")
    if isinstance(versao, dict):
        servida = str(versao.get("served") or "")
        return (servida or "não confirmada"), servida == peca["versao"]
    return (str(versao) if versao else "não confirmada"), str(versao or "") == peca["versao"]


def escrever_manual(peca: dict, dados: dict) -> str:
    entregue, certa = versao_entregue(peca, dados)
    aviso = "a mesma da peça" if certa else f"{entregue} (confira a chamada na peça instalada)"
    partes = [f"# Manual de {peca['nome']} {peca['versao']}", "",
              f"Para: {peca.get('para', '')}. Buscado no Context7 pelo programa de preparação; versão do manual: {aviso}.", ""]
    for trecho in dados.get("codeSnippets") or []:
        partes.append(f"## {trecho.get('codeTitle', 'Exemplo')}")
        if trecho.get("codeDescription"):
            partes.append(trecho["codeDescription"])
        for codigo in trecho.get("codeList") or []:
            partes += [f"```{(codigo.get('language') or '').lower()}", codigo.get("code", ""), "```"]
        partes.append("")
    for trecho in dados.get("infoSnippets") or []:
        texto = trecho.get("content") or trecho.get("text") or ""
        if texto:
            partes += [f"## {trecho.get('pageTitle') or trecho.get('breadcrumb') or 'Nota'}", texto, ""]
    return "\n".join(partes)


def buscar_manual(peca: dict, pasta: Path, guardados: dict) -> tuple[str, list[str]]:
    arquivo = pasta / nome_do_arquivo(peca)
    if arquivo.is_file():
        return str(arquivo), [f"OK manual de {peca['nome']}@{peca['versao']}: já estava guardado (nenhuma consulta)."]
    ident, linhas = identificador(peca, guardados)
    if not ident:
        return "", linhas
    codigo, saida = rodar([*comando("DELTA11_CTX7", ["npx", "-y", CTX7_FIXO]), "docs", ident, peca.get("pergunta", peca["nome"]), "--tag", peca["versao"], "--json"])
    try:
        dados = json.loads(saida) if codigo == 0 else None
    except ValueError:
        dados = None
    if not isinstance(dados, dict) or not (dados.get("codeSnippets") or dados.get("infoSnippets")):
        return "", linhas + [f"FALTA manual de {peca['nome']}: o Context7 não respondeu ({saida.strip()[:120] or 'sem resposta'}); o Construtor segue sem ele e o Inspetor confere a chamada na peça instalada."]
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(escrever_manual(peca, dados), encoding="utf-8")
    entregue, certa = versao_entregue(peca, dados)
    if not certa:
        linhas.append(f"INFORMA manual de {peca['nome']}: o Context7 não confirmou a versão {peca['versao']} (entregou: {entregue}); confira a chamada na peça instalada.")
    return str(arquivo), linhas + [f"OK manual de {peca['nome']}@{peca['versao']}: guardado em {arquivo.name}."]


PORTA_PADRAO = {
    "espera_dias": 7,
    "baixadas_por_semana_min": 5000,
    "sem_versao_nova_dias_max": 730,
    "licencas": ["MIT", "ISC", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "0BSD", "MPL-2.0", "Unlicense", "CC0-1.0",
                 "BlueOak-1.0.0", "Python-2.0", "PSF-2.0", "Zlib"],
}

VERSOES_TENTADAS = 5  # sem versão pedida, quantas das mais novas maduras a porta tenta até achar uma sem falha conhecida


def buscar_json(endereco: str, corpo: dict | None = None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(endereco, data=dados, headers={"Content-Type": "application/json", "User-Agent": "delta-11-pecas"})
    with urllib.request.urlopen(pedido, timeout=30) as resposta:
        return json.load(resposta)


def licenca_permitida(achada: str, permitidas: list[str]) -> bool:
    """Expressão SPDX: com OR, basta uma permitida; com AND (ou sozinha), todas."""
    limpa = lambda t: re.sub(r"[\s()]", "", t).lower()
    aceitas = {limpa(l) for l in permitidas}
    texto = (achada or "").strip()
    if not texto:
        return False
    if re.search(r"\bOR\b", texto, re.IGNORECASE):
        return any(limpa(parte) in aceitas for parte in re.split(r"\bOR\b", texto, flags=re.IGNORECASE))
    return all(limpa(parte) in aceitas for parte in re.split(r"\bAND\b", texto, flags=re.IGNORECASE))


def data(texto: str) -> datetime | None:
    try:
        return datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    except ValueError:
        return None


def ficha_da_loja(loja: str, nome: str) -> tuple[dict[str, datetime], str, str]:
    """(versão → data de publicação, licença, erro). npm: `npm view <nome> time license --json`; PyPI: a ficha JSON da peça."""
    if loja == "npm":
        codigo, saida = rodar([*comando("DELTA11_NPM", ["npm"]), "view", nome, "time", "license", "--json"])
        if codigo != 0 or not saida.strip():
            return {}, "", f"a loja (npm) não achou a peça ({saida.strip()[:120] or 'sem resposta'})"
        try:
            dados = json.loads(saida)
        except ValueError:
            return {}, "", "a loja respondeu algo que não é a ficha da peça"
        tempos = {v: d for v, t in (dados.get("time") or {}).items() if v not in ("created", "modified") and (d := data(t))}
        return tempos, str(dados.get("license") or ""), ""
    base = os.environ.get("DELTA11_PYPI", "https://pypi.org/pypi")
    try:
        dados = buscar_json(f"{base}/{nome}/json")
    except (urllib.error.URLError, OSError, ValueError) as erro:
        return {}, "", f"a loja (PyPI) não achou a peça ({str(erro)[:120]})"
    tempos = {}
    for versao, arquivos in (dados.get("releases") or {}).items():
        validos = [a for a in arquivos or [] if not a.get("yanked")]
        datas = [d for a in validos if (d := data(a.get("upload_time_iso_8601") or a.get("upload_time") or ""))]
        if datas:
            tempos[versao] = min(d if d.tzinfo else d.replace(tzinfo=timezone.utc) for d in datas)
    info = dados.get("info") or {}
    return tempos, str(info.get("license_expression") or info.get("license") or ""), ""


def baixadas_por_semana(loja: str, nome: str) -> int | None:
    try:
        if loja == "npm":
            base = os.environ.get("DELTA11_BAIXADAS_NPM", "https://api.npmjs.org/downloads/point/last-week")
            return int(buscar_json(f"{base}/{nome}").get("downloads") or 0)
        base = os.environ.get("DELTA11_BAIXADAS_PYPI", "https://pypistats.org/api/packages")
        return int((buscar_json(f"{base}/{nome.lower()}/recent").get("data") or {}).get("last_week") or 0)
    except (urllib.error.URLError, OSError, ValueError, TypeError):
        return None


def falhas_conhecidas(loja: str, nome: str, versao: str) -> list[str] | None:
    endereco = os.environ.get("DELTA11_OSV", "https://api.osv.dev/v1/query")
    try:
        dados = buscar_json(endereco, {"package": {"name": nome, "ecosystem": "npm" if loja == "npm" else "PyPI"}, "version": versao})
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return [(v.get("id", "?"), str((v.get("database_specific") or {}).get("severity") or "").upper()) for v in dados.get("vulns") or []]


def graves(falhas: list[tuple[str, str]]) -> list[str]:
    """Barra (estudo de segurança de 2026-11-27): gravidade alta ou crítica, e peça marcada como maliciosa (MAL-); média e baixa só avisam."""
    return [f"{i} ({g.lower() or 'maliciosa'})" for i, g in falhas if g in ("HIGH", "CRITICAL") or i.startswith("MAL-")]


def porta_de_fora(pedido: str, loja: str, cardapio: dict, agora: datetime | None = None) -> tuple[dict | None, list[str]]:
    """A peça de fora (`território:nome[@versão]`): devolve a peça pronta para a lista, ou None com a linha FALTA que diz por quê."""
    agora = agora or datetime.now(timezone.utc)
    regras = {**PORTA_PADRAO, **(cardapio.get("porta_de_fora") or {})}
    territorio, _, resto = pedido.partition(":")
    nome, _, versao = resto.rpartition("@") if resto.count("@") > (1 if resto.startswith("@") else 0) else (resto, "", "")
    territorio, nome, versao = territorio.strip().lower(), nome.strip(), versao.strip()
    if not territorio or not nome:
        return None, [f"FALTA peça de fora {pedido!r}: escreva <território>:<nome> (ou <território>:<nome>@<versão>), por exemplo front:grapesjs."]
    barrada = next((f for f in cardapio.get("fora", []) if f.get("nome", "").lower() == nome.lower()), None)
    if barrada:
        return None, [f"FALTA peça de fora {nome}: está na lista 'fora' do cardápio ({barrada.get('motivo', 'sem motivo')})."]
    tempos, licenca, erro = ficha_da_loja(loja, nome)
    if erro or not tempos:
        return None, [f"FALTA peça de fora {nome}: {erro or 'a loja não tem nenhuma versão publicada'} (a IA pode ter inventado o nome)."]
    maduras = {v: d for v, d in tempos.items() if not PRE_LANCAMENTO.search(v) and (agora - d).days >= regras["espera_dias"]}
    if versao:
        if versao not in tempos:
            return None, [f"FALTA peça de fora {nome}@{versao}: a loja não tem esta versão."]
        if versao not in maduras:
            return None, [f"FALTA peça de fora {nome}@{versao}: versão de teste ou publicada há menos de {regras['espera_dias']} dias (espera contra peça contaminada)."]
    elif not maduras:
        return None, [f"FALTA peça de fora {nome}: nenhuma versão final publicada há {regras['espera_dias']} dias ou mais."]
    ultima = max(tempos.values())
    if (agora - ultima).days > regras["sem_versao_nova_dias_max"]:
        return None, [f"FALTA peça de fora {nome}: nenhuma versão nova há {(agora - ultima).days} dias (limite {regras['sem_versao_nova_dias_max']}): parece abandonada."]
    if not licenca_permitida(licenca, regras["licencas"]):
        return None, [f"FALTA peça de fora {nome}: a licença {licenca or 'nenhuma'} não está na lista da porta de fora ({', '.join(regras['licencas'])})."]
    baixadas = baixadas_por_semana(loja, nome)
    if baixadas is None:
        return None, [f"FALTA peça de fora {nome}: não consegui contar o uso dela (sem internet?); sem a conta, ela não entra."]
    if baixadas < regras["baixadas_por_semana_min"]:
        return None, [f"FALTA peça de fora {nome}: {baixadas} baixadas por semana, abaixo do mínimo {regras['baixadas_por_semana_min']}."]
    candidatas = [versao] if versao else sorted(maduras, key=lambda v: maduras[v], reverse=True)[:VERSOES_TENTADAS]
    puladas = []
    for versao in candidatas:  # sem versão pedida: a mais nova madura sem falha conhecida
        falhas = falhas_conhecidas(loja, nome, versao)
        if falhas is None:
            return None, [f"FALTA peça de fora {nome}@{versao}: não consegui consultar as falhas conhecidas (OSV); sem a consulta, ela não entra."]
        if not graves(falhas):
            break
        puladas.append(f"{versao}: {', '.join(graves(falhas)[:3])}")
    else:
        return None, [f"FALTA peça de fora {nome}: falha grave conhecida em {'; '.join(puladas)}; nenhuma versão sem falha grave entre as {len(candidatas)} mais novas."]
    leves = [f"{i} ({g.lower() or 'sem gravidade'})" for i, g in falhas]
    peca = {"nome": nome, "versao": versao, "licenca": licenca, "territorio": territorio, "context7": "", "pergunta": nome,
            "para": f"peça de fora, conferida pela porta de fora em {agora.date().isoformat()}", "de_fora": True}
    pulou = f" Puladas por falha grave: {'; '.join(puladas)}." if puladas else ""
    sobre_falhas = f"falhas não graves conhecidas, que o SHIELD confere: {', '.join(leves[:5])}" if leves else "nenhuma falha conhecida"
    return peca, [f"OK peça de fora {nome}@{versao}: publicada em {tempos[versao].date().isoformat()}, licença {licenca}, {baixadas} baixadas por semana, {sobre_falhas}.{pulou}"]


def preparar(raiz: Path, base: str, extras: list[str], com_manual: bool = True) -> tuple[int, list[str]]:
    cardapio_arquivo = raiz / ".delta-11" / "motor" / "cardapio.json"
    if not cardapio_arquivo.is_file():
        return 2, ["FALTA o cardápio: .delta-11/motor/cardapio.json não existe (o instalador o põe)."]
    cardapio = json.loads(cardapio_arquivo.read_text(encoding="utf-8"))
    bases = cardapio.get("bases", {})
    if base not in bases:
        return 2, [f"FALTA a base {base!r} no cardápio; as que existem: {', '.join(bases)}."]
    tipo = bases[base]
    por_nome = {p["nome"]: p for p in tipo.get("quando_precisar", [])}
    de_fora = [e for e in extras if ":" in e]
    desconhecidas = [e for e in extras if ":" not in e and e not in por_nome]
    if desconhecidas:
        return 2, [f"FALTA no cardápio da base {base}: {', '.join(desconhecidas)}. Peça de fora entra pela porta de fora: escreva <território>:<nome>, por exemplo front:{desconhecidas[0]}."]
    linhas_de_fora, pecas_de_fora = [], []
    for pedido in de_fora:
        peca, sobre = porta_de_fora(pedido, tipo.get("loja", "npm"), cardapio)
        linhas_de_fora += sobre
        if peca:
            pecas_de_fora.append(peca)
    if len(pecas_de_fora) < len(de_fora):
        return 1, linhas_de_fora + ["FALTA a lista não foi gravada: tire ou troque a peça de fora barrada e rode de novo."]
    pecas = [*tipo.get("base", []), *(por_nome[e] for e in extras if ":" not in e), *pecas_de_fora]
    pasta = raiz / ".delta-11" / "pecas"
    guardados_arquivo = pasta / "identificadores.json"
    guardados = json.loads(guardados_arquivo.read_text(encoding="utf-8")) if guardados_arquivo.is_file() else {}
    linhas, lista, falhou = list(linhas_de_fora), [], False
    for peca in pecas:
        if peca.get("ja_vem"):
            linhas.append(f"OK {peca['nome']}: já vem com a linguagem; não se instala.")
            lista.append({"nome": peca["nome"], "ja_vem": True, "territorio": peca["territorio"], "para": peca.get("para", "")})
            continue
        conferencia = conferir_npm(peca) if tipo.get("loja") == "npm" else conferir_pypi(peca)
        linhas += conferencia
        if any(l.startswith("FALTA") for l in conferencia):
            falhou = True
            continue
        manual, sobre_o_manual = buscar_manual(peca, pasta / "manuais", guardados) if com_manual else ("", [])
        linhas += sobre_o_manual
        lista.append({"nome": peca["nome"], "versao": peca["versao"], "territorio": peca["territorio"], "para": peca.get("para", ""),
                      "manual": caminho_no_produto(Path(manual), raiz) if manual else "", **({"de_fora": True} if peca.get("de_fora") else {})})
    if falhou:
        return 1, linhas + ["FALTA a lista não foi gravada: corrija o cardápio (a peça que a loja não confirmou) e rode de novo."]
    pasta.mkdir(parents=True, exist_ok=True)
    anteriores = {}
    lista_arquivo = pasta / "preparadas.json"
    if lista_arquivo.is_file():
        anteriores = {p["nome"]: p for p in json.loads(lista_arquivo.read_text(encoding="utf-8")).get("pecas", [])}
    for peca in lista:
        anteriores[peca["nome"]] = peca
    lista_arquivo.write_text(json.dumps({"loja": tipo.get("loja"), "base": base, "pecas": list(anteriores.values()),
                                         "cuidados": tipo.get("cuidados", []), "padrao": tipo.get("padrao", {})}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    padrao = tipo.get("padrao", {})
    for comando in padrao.get("padronizar", []):
        linhas.append(f"PADRÃO para o BACK pôr em esteira-comandos.txt: padronizar: {comando}")
    if padrao.get("conferir-tipos"):
        linhas.append(f"PADRÃO para o BACK pôr em esteira-comandos.txt: conferir-tipos: {padrao['conferir-tipos']}")
    guardados_arquivo.write_text(json.dumps(guardados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0, linhas + [f"OK lista gravada em .delta-11/pecas/preparadas.json ({len(anteriores)} peças); a esteira recusa dependência fora dela."]


def main(argumentos: list[str], raiz: Path) -> int:
    com_manual = "--sem-manual" not in argumentos
    argumentos = [a for a in argumentos if a != "--sem-manual"]
    if not argumentos:
        print("uso: pecas <base> [peça a mais | território:peça-de-fora[@versão] ...] [--sem-manual]")
        return 2
    codigo, linhas = preparar(raiz, argumentos[0], argumentos[1:], com_manual)
    print("\n".join(linhas))
    return codigo


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema (o Windows escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:], Path.cwd()))
