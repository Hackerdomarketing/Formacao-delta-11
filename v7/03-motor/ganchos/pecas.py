#!/usr/bin/env python3
"""A preparação das peças prontas de um produto: um programa, não um agente.

Roda pela caixa do produto, pelo CRONOS: `python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py olhar pecas <base> [peça ...]`.
<base> é uma das bases do cardápio (`.delta-11/motor/cardapio.json`); as peças a mais são as de `quando_precisar` que a Luz pede,
ou peças de fora, escritas `<território>:<nome>` ou `<território>:<nome>@<versão>` (o cardápio é a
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

Outras linguagens (24/12): no lugar da base, o CRONOS escreve o registro de pacotes (`cargo`, `go`, `maven`, `nuget`, `rubygems`,
`packagist` ou `pub`) e as peças de fora: `pecas cargo back:serde`. A porta de fora é a mesma; muda só de onde vem cada dado.
Rust, Ruby, PHP e Dart: o registro oficial. Go, Java e .NET: a base aberta deps.dev (datas e licença) e, no .NET, a busca do NuGet
(uso). O que um registro não publica, a linha OK diz em letras claras e fica em `nao_verificado` na peça: o Go e o Maven não
publicam quantas vezes a peça é baixada; o Ruby e o .NET só publicam o total (compara-se com 52 semanas do mínimo); o Dart só
publica a licença da versão mais nova. Onde o registro publica e a consulta falha, a peça não entra. Falha sem rótulo de gravidade
na OSV: a gravidade sai da nota do vetor CVSS 3 dela; sem vetor, a linha diz "gravidade não informada".
`DELTA11_CRATES`, `DELTA11_RUBYGEMS`, `DELTA11_PACKAGIST`, `DELTA11_PUB`, `DELTA11_DEPSDEV` e `DELTA11_BAIXADAS_NUGET` trocam os
endereços nos testes.
"""
from __future__ import annotations

import gzip
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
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

# No Maven o traço também marca versão final (33.0.0-jre): lá, só as palavras de versão de teste contam.
PRE_LANCAMENTO_NO_MAVEN = re.compile(r"(?:^|[-.])(?:alpha|beta|rc|cr|m|ea|pre|preview|dev|snapshot|milestone)[-.]?\d*(?=$|[-.])"
                                     r"|[\d.](a|b|rc|dev|pre)\d*$", re.IGNORECASE)
VERSOES_TENTADAS = 5  # sem versão pedida, quantas das mais novas maduras a porta tenta até achar uma sem falha conhecida


def buscar_json(endereco: str, corpo: dict | None = None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(endereco, data=dados, headers={"Content-Type": "application/json", "User-Agent": "delta-11-pecas"})
    with urllib.request.urlopen(pedido, timeout=30) as resposta:
        bruto = resposta.read()
    return json.loads(gzip.decompress(bruto) if bruto[:2] == b"\x1f\x8b" else bruto)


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


def nota_cvss3(vetor: str) -> float | None:
    """A nota base de um vetor CVSS 3.x (a conta da norma), ou None se o vetor não é desta versão ou está incompleto."""
    partes = dict(p.split(":", 1) for p in vetor.split("/") if ":" in p)
    try:
        mudou = {"U": False, "C": True}[partes["S"]]
        av = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}[partes["AV"]]
        ac = {"L": 0.77, "H": 0.44}[partes["AC"]]
        pr = {"N": 0.85, "L": 0.68 if mudou else 0.62, "H": 0.5 if mudou else 0.27}[partes["PR"]]
        ui = {"N": 0.85, "R": 0.62}[partes["UI"]]
        c, i, a = ({"H": 0.56, "L": 0.22, "N": 0.0}[partes[k]] for k in "CIA")
    except KeyError:
        return None
    iss = 1 - (1 - c) * (1 - i) * (1 - a)
    impacto = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if mudou else 6.42 * iss
    if impacto <= 0:
        return 0.0
    inteiro = round(min((impacto + 8.22 * av * ac * pr * ui) * (1.08 if mudou else 1), 10) * 100000)
    return inteiro / 100000 if inteiro % 10000 == 0 else (inteiro // 10000 + 1) / 10  # arredonda para cima, uma casa


def gravidade_da_falha(falha: dict) -> str:
    """O rótulo da base; sem rótulo, o da nota do vetor CVSS 3; sem os dois, vazio (a linha diz "gravidade não informada")."""
    rotulo = re.sub(r"[^A-Z]", "", str((falha.get("database_specific") or {}).get("severity") or "").upper())[:12]
    if rotulo in ("LOW", "MODERATE", "MEDIUM", "HIGH", "CRITICAL"):  # rótulo fora desta lista não vale: decide a nota do vetor
        return rotulo
    notas = [nota_cvss3(str(s.get("score") or "")) for s in falha.get("severity") or [] if str(s.get("type") or "").startswith("CVSS_V3")]
    notas = [n for n in notas if n is not None]
    if not notas:
        return ""
    return "CRITICAL" if max(notas) >= 9 else "HIGH" if max(notas) >= 7 else "MODERATE" if max(notas) >= 4 else "LOW"


def versoes_que_corrigem(falha: dict, loja: str, nome: str) -> tuple[str, ...]:
    """As versões em que a base de falhas diz que a correção entrou. Só informa: a versão corrigida passa pela mesma conferência quando for pedida."""
    igual = lambda texto: re.sub(r"[-_.]+", "-", str(texto or "")).lower()
    achadas: list[str] = []
    for afetado in falha.get("affected") or []:
        pacote = afetado.get("package") if isinstance(afetado, dict) else None
        if not isinstance(pacote, dict) or igual(pacote.get("name")) != igual(nome) or str(pacote.get("ecosystem") or "").split(":")[0] != REGISTROS[loja]:
            continue
        for faixa in afetado.get("ranges") or []:
            if not isinstance(faixa, dict) or faixa.get("type") not in ("SEMVER", "ECOSYSTEM"):
                continue  # faixa do tipo GIT aponta um ponto do histórico, não uma versão que se pede
            for evento in faixa.get("events") or []:
                corrigida = sem_v(re.sub(r"[^A-Za-z0-9._+-]", "", str(evento.get("fixed") or ""))[:40]) if isinstance(evento, dict) else ""
                if corrigida and corrigida not in achadas:
                    achadas.append(corrigida)
    return tuple(achadas)


def onde_esta_a_correcao(corrigidas: list[str], tempos: dict, maduras: dict, agora, espera_dias: int) -> str:
    """Escreve, para cada versão corrigida (no máximo três), se ela já pode ser pedida, se ainda está na espera ou se o registro não a lista."""
    partes = []
    for corrigida in corrigidas[:3]:
        if corrigida in maduras:
            partes.append(f"{corrigida} (já pode ser pedida)")
        elif corrigida not in tempos:
            partes.append(f"{corrigida} (o registro não lista esta versão)")
        elif (agora - tempos[corrigida]).days < espera_dias:
            partes.append(f"{corrigida} (saiu há {(agora - tempos[corrigida]).days} dias; pode ser pedida depois da espera de {espera_dias} dias)")
        else:
            partes.append(f"{corrigida} (é versão de teste, que não entra)")
    return "; ".join(partes)


def falhas_conhecidas(loja: str, nome: str, versao: str) -> list[tuple[str, str, tuple[str, ...]]] | None:
    endereco = os.environ.get("DELTA11_OSV", "https://api.osv.dev/v1/query")
    try:
        dados = buscar_json(endereco, {"package": {"name": nome, "ecosystem": REGISTROS[loja]}, "version": versao})
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return [(re.sub(r"[^A-Za-z0-9._:-]", "", str(v.get("id") or ""))[:40] or "?", gravidade_da_falha(v), versoes_que_corrigem(v, loja, nome))
            for v in dados.get("vulns") or [] if isinstance(v, dict)]


def e_grave(codigo: str, gravidade: str) -> bool:
    return gravidade in ("HIGH", "CRITICAL") or codigo.startswith("MAL-")


def graves(falhas: list[tuple[str, str, tuple[str, ...]]]) -> list[str]:
    """Barra (estudo de segurança de 2026-11-27): gravidade alta ou crítica, e peça marcada como maliciosa (MAL-); média e baixa só avisam."""
    return [f"{i} ({g.lower() or 'maliciosa'})" for i, g, _ in falhas if e_grave(i, g)]


# registro de pacotes → o nome dele na base pública de falhas conhecidas (OSV)
REGISTROS = {"npm": "npm", "pypi": "PyPI", "cargo": "crates.io", "go": "Go", "maven": "Maven", "nuget": "NuGet",
             "rubygems": "RubyGems", "packagist": "Packagist", "pub": "Pub"}
ERROS_DE_CONSULTA = (urllib.error.URLError, OSError, ValueError, TypeError, KeyError, AttributeError)
SEM_CONTA_DE_USO = "uso NÃO CONFERIDO (o registro não publica quantas vezes a peça é baixada)"


VERSAO_LEGIVEL = re.compile(r"[0-9A-Za-z][0-9A-Za-z.+_~-]{0,63}")


class NomeForaDoFormato(ValueError):
    """O nome pedido não tem a forma que o registro usa: a frase é do motor, não do registro."""


def motivo_da_falha(erro: Exception) -> str:
    """O texto que o servidor do registro manda nunca vai para a tela do agente: só o número da resposta."""
    if isinstance(erro, NomeForaDoFormato):
        return str(erro)
    if isinstance(erro, urllib.error.HTTPError):
        return f"resposta {erro.code}"
    return "sem resposta que desse para ler"


def parte(texto: str) -> str:
    """Um pedaço de endereço: o nome da peça nunca vira caminho nem pergunta do endereço."""
    return urllib.parse.quote(str(texto), safe="")


def sem_v(versao: str) -> str:
    return versao[1:] if re.match(r"v\d", versao or "") else (versao or "")


def data_com_fuso(texto) -> datetime | None:
    quando = data(re.sub(r"\.\d+", "", str(texto or "")))
    return quando.replace(tzinfo=timezone.utc) if quando and quando.tzinfo is None else quando


def ficha_cargo(nome: str, ficha: dict) -> None:
    dados = buscar_json(f"{os.environ.get('DELTA11_CRATES', 'https://crates.io/api/v1/crates')}/{parte(nome)}")
    licencas = {}
    for v in dados.get("versions") or []:
        quando = data_com_fuso(v.get("created_at"))
        if v.get("yanked") or not v.get("num") or not quando:  # versão retirada pelo autor não entra
            continue
        ficha["tempos"][str(v["num"])] = quando
        licencas[str(v["num"])] = str(v.get("license") or "").replace("/", " OR ")  # a barra é a forma antiga do "ou"
    recentes = (dados.get("crate") or {}).get("recent_downloads")
    ficha["licenca"] = lambda versao: ([licencas[versao]], False) if versao in licencas else None
    ficha["uso"] = lambda: (int(recentes) // 13, False) if recentes is not None else None  # o registro conta os últimos 90 dias


def ficha_rubygems(nome: str, ficha: dict) -> None:
    base = os.environ.get("DELTA11_RUBYGEMS", "https://rubygems.org/api/v1")
    licencas = {}
    for v in buscar_json(f"{base}/versions/{parte(nome)}.json"):
        quando, numero = data_com_fuso(v.get("created_at")), str(v.get("number") or "")
        if v.get("prerelease") or not numero or not quando:
            continue
        if numero not in ficha["tempos"] or quando < ficha["tempos"][numero]:  # a mesma versão sai para várias plataformas
            ficha["tempos"][numero] = quando
        licencas[numero] = [str(l) for l in v.get("licenses") or []]

    def uso():
        try:
            return int(buscar_json(f"{base}/gems/{parte(nome)}.json").get("downloads") or 0), True
        except ERROS_DE_CONSULTA:
            return None
    ficha["licenca"] = lambda versao: (licencas[versao], False) if versao in licencas else None
    ficha["uso"] = uso


def ficha_packagist(nome: str, ficha: dict) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", nome):
        raise NomeForaDoFormato("no Packagist o nome é <fornecedor>/<pacote>")
    fornecedor, pacote = nome.split("/")
    base = os.environ.get("DELTA11_PACKAGIST", "https://packagist.org/packages")
    dados = buscar_json(f"{base}/{parte(fornecedor)}/{parte(pacote)}.json").get("package") or {}
    if dados.get("abandoned"):
        ficha["recusa"] = "o registro (Packagist) marca a peça como abandonada"
    licencas = {}
    for v in (dados.get("versions") or {}).values():
        quando, numero = data_com_fuso(v.get("time")), sem_v(str(v.get("version") or ""))
        if not numero or not quando:
            continue
        ficha["tempos"][numero] = quando
        licencas[numero] = [str(l) for l in v.get("license") or []]
    por_mes = (dados.get("downloads") or {}).get("monthly")
    ficha["licenca"] = lambda versao: (licencas[versao], True) if versao in licencas else None  # no Composer, a lista é uma escolha
    ficha["uso"] = lambda: (int(por_mes) * 7 // 30, False) if por_mes is not None else None


def ficha_pub(nome: str, ficha: dict) -> None:
    base = os.environ.get("DELTA11_PUB", "https://pub.dev/api/packages")
    dados = buscar_json(f"{base}/{parte(nome)}")
    if dados.get("isDiscontinued"):
        ficha["recusa"] = "o registro (pub.dev) marca a peça como descontinuada"
    for v in dados.get("versions") or []:
        quando = data_com_fuso(v.get("published"))
        if v.get("retracted") or not v.get("version") or not quando:
            continue
        ficha["tempos"][str(v["version"])] = quando
    guardada = []

    def nota() -> dict | None:
        if not guardada:
            try:
                guardada.append(buscar_json(f"{base}/{parte(nome)}/score"))
            except ERROS_DE_CONSULTA:
                guardada.append(None)
        return guardada[0]

    def licenca(versao):
        if not isinstance(nota(), dict):
            return None
        marcas = [str(m) for m in nota().get("tags") or [] if str(m).startswith("license:")]
        return [m.split(":", 1)[1] for m in marcas if m not in ("license:fsf-libre", "license:osi-approved")], False

    def uso():
        conta = nota().get("downloadCount30Days") if isinstance(nota(), dict) else None
        return (int(conta) * 7 // 30, False) if conta is not None else None
    ficha["licenca"], ficha["uso"] = licenca, uso
    ficha["limites"].append("licença conferida só na versão mais nova (o registro não publica a de cada versão)")


def ficha_deps_dev(loja: str, nome: str, ficha: dict) -> None:
    """Go, Java e .NET: as datas e a licença de cada versão vêm da base aberta deps.dev."""
    if loja == "maven" and not re.fullmatch(r"[^:\s]+:[^:\s]+", nome):
        raise NomeForaDoFormato("no Maven o nome é <grupo>:<artefato>")
    base = f"{os.environ.get('DELTA11_DEPSDEV', 'https://api.deps.dev/v3/systems')}/{loja}/packages/{parte(nome)}"
    como_no_registro = {}
    for v in buscar_json(base).get("versions") or []:
        numero, quando = str((v.get("versionKey") or {}).get("version") or ""), data_com_fuso(v.get("publishedAt"))
        if v.get("isDeprecated") or not numero or not quando:
            continue
        curta = sem_v(numero) if loja == "go" else numero
        ficha["tempos"][curta] = quando
        como_no_registro[curta] = numero

    def licenca(versao):
        try:
            return [str(l) for l in buscar_json(f"{base}/versions/{parte(como_no_registro[versao])}").get("licenses") or []], False
        except ERROS_DE_CONSULTA:
            return None

    def uso_no_nuget():
        endereco = os.environ.get("DELTA11_BAIXADAS_NUGET", "https://azuresearch-usnc.nuget.org/query")
        try:
            achadas = buscar_json(f"{endereco}?q=packageid:{parte(nome)}&prerelease=false&take=1").get("data") or []
            mesma = [a for a in achadas if str(a.get("id", "")).lower() == nome.lower()]
            return (int(mesma[0]["totalDownloads"]), True) if mesma else None
        except ERROS_DE_CONSULTA:
            return None
    ficha["licenca"] = licenca
    if loja == "nuget":
        ficha["uso"] = uso_no_nuget
    else:
        ficha["limites"].append(SEM_CONTA_DE_USO)


def ficha_do_registro(loja: str, nome: str) -> dict:
    """O que a porta de fora precisa saber de uma peça, igual para todo registro: `tempos` (versão → data), `licenca` (versão →
    (textos, basta uma) ou None se a consulta falhou), `uso` (→ (conta, é o total) ou None se falhou; sem a função, o registro
    não publica a conta), `erro` (o registro não achou), `recusa` (o registro marca como abandonada) e `limites` (o que não dá
    para conferir neste registro)."""
    ficha = {"tempos": {}, "licenca": lambda versao: None, "uso": None, "erro": "", "recusa": "", "limites": []}
    if loja in ("npm", "pypi"):
        tempos, licenca, erro = ficha_da_loja(loja, nome)
        conta = lambda: (lambda n: None if n is None else (n, False))(baixadas_por_semana(loja, nome))
        ficha.update(tempos={v: d for v, d in tempos.items() if VERSAO_LEGIVEL.fullmatch(v)}, erro=erro,
                     licenca=lambda versao: ([licenca], False), uso=conta)
        return ficha
    leitor = {"cargo": ficha_cargo, "rubygems": ficha_rubygems, "packagist": ficha_packagist, "pub": ficha_pub}.get(loja)
    try:
        leitor(nome, ficha) if leitor else ficha_deps_dev(loja, nome, ficha)
    except ERROS_DE_CONSULTA as erro:
        ficha["erro"] = f"o registro ({REGISTROS[loja]}) não achou a peça ({motivo_da_falha(erro)})"
    ficha["tempos"] = {v: d for v, d in ficha["tempos"].items() if VERSAO_LEGIVEL.fullmatch(v)}  # versão é texto do registro
    return ficha


def licenca_passa(licencas: tuple[list[str], bool], permitidas: list[str]) -> bool:
    textos, basta_uma = licencas
    passam = [licenca_permitida(t, permitidas) for t in textos]
    return bool(passam) and (any(passam) if basta_uma else all(passam))


def licenca_escrita(licencas: tuple[list[str], bool]) -> str:
    limpas = [re.sub(r"[^A-Za-z0-9 .+()/_-]", "", t)[:60] for t in licencas[0]]  # a licença é texto do registro
    return (" ou " if licencas[1] else " e ").join(t for t in limpas if t)


def porta_de_fora(pedido: str, loja: str, cardapio: dict, agora: datetime | None = None) -> tuple[dict | None, list[str]]:
    """A peça de fora (`território:nome[@versão]`): devolve a peça pronta para a lista, ou None com a linha FALTA que diz por quê."""
    agora = agora or datetime.now(timezone.utc)
    regras = {**PORTA_PADRAO, **(cardapio.get("porta_de_fora") or {})}
    territorio, _, resto = pedido.partition(":")
    nome, _, versao = resto.rpartition("@") if resto.count("@") > (1 if resto.startswith("@") else 0) else (resto, "", "")
    territorio, nome, versao = territorio.strip().lower(), nome.strip(), versao.strip()
    if loja in ("go", "packagist"):  # nestes dois a versão se escreve com ou sem o "v"; a lista guarda sem
        versao = sem_v(versao)
    if not territorio or not nome:
        return None, [f"FALTA peça de fora {pedido!r}: escreva <território>:<nome> (ou <território>:<nome>@<versão>), por exemplo front:grapesjs."]
    barrada = next((f for f in cardapio.get("fora", []) if f.get("nome", "").lower() == nome.lower()), None)
    if barrada:
        return None, [f"FALTA peça de fora {nome}: está na lista 'fora' do cardápio ({barrada.get('motivo', 'sem motivo')})."]
    ficha = ficha_do_registro(loja, nome)
    tempos = ficha["tempos"]
    if ficha["erro"] or (not tempos and not ficha["recusa"]):
        return None, [f"FALTA peça de fora {nome}: {ficha['erro'] or 'a loja não tem nenhuma versão publicada'} (a IA pode ter inventado o nome)."]
    if ficha["recusa"]:
        return None, [f"FALTA peça de fora {nome}: {ficha['recusa']}."]
    maduras = {v: d for v, d in tempos.items() if not (PRE_LANCAMENTO_NO_MAVEN if loja == "maven" else PRE_LANCAMENTO).search(v)
               and (agora - d).days >= regras["espera_dias"]}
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
    candidatas = [versao] if versao else sorted(maduras, key=lambda v: maduras[v], reverse=True)[:VERSOES_TENTADAS]
    licencas = ficha["licenca"](candidatas[0])
    if licencas is None:
        return None, [f"FALTA peça de fora {nome}@{candidatas[0]}: não consegui consultar a licença dela; sem a consulta, ela não entra."]
    if not licenca_passa(licencas, regras["licencas"]):
        return None, [f"FALTA peça de fora {nome}: a licença {licenca_escrita(licencas) or 'nenhuma'} não está na lista da porta de fora ({', '.join(regras['licencas'])})."]
    if ficha["uso"] is None:
        sobre_o_uso = SEM_CONTA_DE_USO
    else:
        conta = ficha["uso"]()
        if conta is None:
            return None, [f"FALTA peça de fora {nome}: não consegui contar o uso dela (sem internet?); sem a conta, ela não entra."]
        baixadas, e_o_total = conta
        if e_o_total and baixadas < regras["baixadas_por_semana_min"] * 52:
            return None, [f"FALTA peça de fora {nome}: {baixadas} baixadas no total (o registro não publica a conta por semana), abaixo de {regras['baixadas_por_semana_min'] * 52} (52 semanas do mínimo {regras['baixadas_por_semana_min']} por semana)."]
        if not e_o_total and baixadas < regras["baixadas_por_semana_min"]:
            return None, [f"FALTA peça de fora {nome}: {baixadas} baixadas por semana, abaixo do mínimo {regras['baixadas_por_semana_min']}."]
        sobre_o_uso = f"{baixadas} baixadas no total (o registro não publica a conta por semana)" if e_o_total else f"{baixadas} baixadas por semana"
    puladas, de_outra_licenca, corrigidas = [], [], []
    for versao in candidatas:  # sem versão pedida: a mais nova madura sem falha conhecida
        if versao != candidatas[0]:  # a licença pode mudar de uma versão para outra
            licencas = ficha["licenca"](versao)
            if licencas is None or not licenca_passa(licencas, regras["licencas"]):
                de_outra_licenca.append(f"{versao}: licença {licenca_escrita(licencas) if licencas else 'não consultada'} fora da lista")
                continue
        falhas = falhas_conhecidas(loja, nome, versao)
        if falhas is None:
            return None, [f"FALTA peça de fora {nome}@{versao}: não consegui consultar as falhas conhecidas (OSV); sem a consulta, ela não entra."]
        if not graves(falhas):
            break
        puladas.append(f"{versao}: {', '.join(graves(falhas)[:3])}")
        corrigidas += [c for i, g, cs in falhas if e_grave(i, g) for c in cs if c not in corrigidas]
    else:
        onde = onde_esta_a_correcao(corrigidas, tempos, maduras, agora, regras["espera_dias"])
        correcao = "" if not puladas else f" A base de falhas aponta a correção em: {onde}." if onde else " A base de falhas não aponta versão corrigida."
        if de_outra_licenca:
            return None, [f"FALTA peça de fora {nome}: nenhuma versão serve entre as {len(candidatas)} mais novas ({'; '.join(puladas + de_outra_licenca)}).{correcao}"]
        return None, [f"FALTA peça de fora {nome}: falha grave conhecida em {'; '.join(puladas)}; nenhuma versão sem falha grave entre as {len(candidatas)} mais novas.{correcao}"]
    leves = [f"{i} ({g.lower() or 'gravidade não informada'})" for i, g, _ in falhas]
    onde = onde_esta_a_correcao([c for _, _, cs in falhas for c in cs], tempos, maduras, agora, regras["espera_dias"])
    correcao_das_leves = f" A base de falhas aponta a correção delas em: {onde}." if onde else ""
    licenca = licenca_escrita(licencas)
    peca = {"nome": nome, "versao": versao, "licenca": licenca, "territorio": territorio, "context7": "", "pergunta": nome,
            "para": f"peça de fora, conferida pela porta de fora em {agora.date().isoformat()}", "de_fora": True,
            **({"nao_verificado": list(ficha["limites"])} if ficha["limites"] else {})}
    pulou = f" Puladas por falha grave: {'; '.join(puladas)}." if puladas else ""
    limites = "".join(f" NÃO CONFERIDO: {l}." for l in ficha["limites"] if l != SEM_CONTA_DE_USO)
    sobre_falhas = f"falhas não graves conhecidas, que o SHIELD confere: {', '.join(leves[:5])}" if leves else "nenhuma falha conhecida"
    return peca, [f"OK peça de fora {nome}@{versao}: publicada em {tempos[versao].date().isoformat()}, licença {licenca}, {sobre_o_uso}, {sobre_falhas}.{pulou}{limites}{correcao_das_leves}"]


def preparar(raiz: Path, base: str, extras: list[str], com_manual: bool = True) -> tuple[int, list[str]]:
    cardapio_arquivo = raiz / ".delta-11" / "motor" / "cardapio.json"
    if not cardapio_arquivo.is_file():
        return 2, ["FALTA o cardápio: .delta-11/motor/cardapio.json não existe (o instalador o põe)."]
    cardapio = json.loads(cardapio_arquivo.read_text(encoding="utf-8"))
    bases = cardapio.get("bases", {})
    so_o_registro = base not in bases and base.lower() in REGISTROS  # produto de outra linguagem: só peças de fora
    if base not in bases and not so_o_registro:
        return 2, [f"FALTA a base {base!r} no cardápio; as que existem: {', '.join(bases)}. Produto de outra linguagem: no lugar da base, "
                   f"escreva o registro de pacotes ({', '.join(REGISTROS)}) e as peças de fora, por exemplo: pecas cargo back:serde."]
    tipo = {"loja": base.lower(), "base": [], "quando_precisar": []} if so_o_registro else bases[base]
    registro = tipo.get("loja", "npm")
    if so_o_registro and not any(":" in e for e in extras):
        return 2, [f"FALTA a peça: com o registro {registro} no lugar da base, escreva as peças de fora (<território>:<nome>), por exemplo: pecas {registro} back:<nome>."]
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
        if registro in ("npm", "pypi"):
            conferencia = conferir_npm(peca) if registro == "npm" else conferir_pypi(peca)
        elif peca.get("de_fora"):
            conferencia = []  # a porta de fora já conferiu a versão e a licença no registro
        else:
            conferencia = [f"FALTA {peca['nome']}: a conferência das peças do cardápio só existe para npm e PyPI; no registro {registro}, a peça entra pela porta de fora (<território>:<nome>)."]
        linhas += conferencia
        if any(l.startswith("FALTA") for l in conferencia):
            falhou = True
            continue
        manual, sobre_o_manual = buscar_manual(peca, pasta / "manuais", guardados) if com_manual else ("", [])
        linhas += sobre_o_manual
        lista.append({"nome": peca["nome"], "versao": peca["versao"], "territorio": peca["territorio"], "para": peca.get("para", ""),
                      "manual": caminho_no_produto(Path(manual), raiz) if manual else "", "registro": registro,
                      **({"de_fora": True} if peca.get("de_fora") else {}),
                      **({"nao_verificado": peca["nao_verificado"]} if peca.get("nao_verificado") else {})})
    if falhou:
        return 1, linhas + ["FALTA a lista não foi gravada: corrija o cardápio (a peça que a loja não confirmou) e rode de novo."]
    pasta.mkdir(parents=True, exist_ok=True)
    anteriores, topo = {}, {"loja": registro, "base": "" if so_o_registro else base, "cuidados": tipo.get("cuidados", []), "padrao": tipo.get("padrao", {})}
    lista_arquivo = pasta / "preparadas.json"
    if lista_arquivo.is_file():
        gravado = json.loads(lista_arquivo.read_text(encoding="utf-8"))
        for peca in gravado.get("pecas", []):  # a peça gravada antes desta regra ganha o registro da lista em que nasceu
            if not peca.get("ja_vem") and not peca.get("registro") and gravado.get("loja"):
                peca["registro"] = gravado["loja"]
            anteriores[(peca.get("registro") or gravado.get("loja") or "", peca["nome"])] = peca
        if so_o_registro:  # a peça de outra linguagem entra sem apagar o padrão e os cuidados da base do produto
            topo = {chave: gravado.get(chave, valor) for chave, valor in topo.items()}
    for peca in lista:
        anteriores[(registro, peca["nome"])] = peca
    lista_arquivo.write_text(json.dumps({"loja": topo["loja"], "base": topo["base"], "pecas": list(anteriores.values()),
                                         "cuidados": topo["cuidados"], "padrao": topo["padrao"]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    padrao = tipo.get("padrao", {})
    for comando in padrao.get("padronizar", []):
        linhas.append(f"PADRÃO para o BACK pôr em esteira-comandos.txt: padronizar: {comando}")
    if padrao.get("conferir-tipos"):
        linhas.append(f"PADRÃO para o BACK pôr em esteira-comandos.txt: conferir-tipos: {padrao['conferir-tipos']}")
    if padrao.get("testar-pasta"):  # 24/12: o comando que roda só os testes de uma pasta (o `sh esteira <nome> --testar-quadro <quadro>` o usa na pasta mexida)
        linhas.append(f"PADRÃO para o BACK pôr em esteira-comandos.txt: testar-pasta: {padrao['testar-pasta']}")
    guardados_arquivo.write_text(json.dumps(guardados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0, linhas + [f"OK lista gravada em .delta-11/pecas/preparadas.json ({len(anteriores)} peças); a esteira recusa dependência fora dela."]


def main(argumentos: list[str], raiz: Path) -> int:
    com_manual = "--sem-manual" not in argumentos
    argumentos = [a for a in argumentos if a != "--sem-manual"]
    if not argumentos:
        print("uso: pecas <base | registro de pacotes> [peça a mais | território:peça-de-fora[@versão] ...] [--sem-manual]")
        return 2
    codigo, linhas = preparar(raiz, argumentos[0], argumentos[1:], com_manual)
    print("\n".join(linhas))
    return codigo


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema (o Windows escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:], Path.cwd()))
