#!/usr/bin/env python3
"""As medidas do produto, feitas por programa (Camada 4, ritmo): o tempo de trabalho do time por camada, quem trabalhou, o
peso do processo (palavras do quadro, dos estados, das regras e da Luz) contra o do produto, e os tokens de cada agente,
com a carga ao nascer (o tamanho do primeiro pedido dele) e uma estimativa do gasto pelo preço de tabela.

Os tokens vêm só dos números de uso que o programa de agentes grava nas conversas: cada linha é varrida só até achar esses
números, e o texto da conversa nunca é interpretado nem copiado. O motor lê as conversas do Claude Code (`~/.claude/projects/`) e as
do Codex (`~/.codex/sessions/`); o Codex roda pela assinatura e sai em tokens, "sem preço". Quem usa: o vigia de fora (vigia-de-fora.py), que leva as medidas ao painel, e, à mão, quem mantém o Delta-11:

    python3 -I -B .claude/hooks/delta-11/medidas.py <pasta do produto>      (imprime as medidas em JSON)
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DE_PROCESSO = ("quadro", "estado", "regras")
FORA_DO_PRODUTO = (".delta-11/", ".claude/", ".codex/", "referencias/")
ARQUIVOS_DO_MOTOR = {"AGENTS.md", "CLAUDE.md", "esteira", "esteira.cmd", ".worktreeinclude", ".gitignore", ".gitattributes", ".mcp.json"}
TEXTO = {".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".css", ".html", ".md", ".txt", ".json", ".toml", ".yml", ".yaml", ".sh", ".sql", ".swift", ".kt"}

# Preço de tabela por milhão de tokens (US$), conferido em 2026-11-28. É estimativa: o plano do dono pode ser assinatura.
# entrada, escrita no cache (5 min), escrita no cache (1 h), leitura do cache, saída
# Pelo começo do nome exato do modelo: outro modelo (outra versão, o Haiku, o Fable) sai "sem preço", nunca com o preço de outro.
PRECOS = {
    "claude-opus-5-5": (4.0, 5.0, 8.0, 0.20, 20.0),
    "claude-sonnet-5-5": (2.0, 2.5, 4.0, 0.10, 10.0),
}
# O git do produto roda sem nada que execute programa do produto (o vigia roda fora da caixa de areia, com os direitos do dono).
GIT_SEGURO = ["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "core.untrackedCache=false", "-c", "core.quotePath=false"]  # o nome com acento vem como é


def palavras(texto: str) -> int:
    return len(re.findall(r"\S+", texto))


def ler(arquivo: Path) -> str:
    try:
        return arquivo.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def peso(raiz: Path) -> dict:
    """Palavras de processo (o que o time escreve para se coordenar) e palavras do produto (o que o git guarda fora do motor)."""
    delta = raiz / ".delta-11"
    processo = sum(palavras(ler(a)) for pasta in DE_PROCESSO for a in (delta / pasta).rglob("*.md")) + palavras(ler(delta / "luz.md"))
    feito = subprocess.run([*GIT_SEGURO, "-C", str(raiz), "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    nomes = feito.stdout.splitlines() if feito.returncode == 0 else []  # o guardado e o que ainda não foi guardado (o trabalho em andamento)
    produto = sum(palavras(ler(raiz / n)) for n in nomes
                  if not n.startswith(FORA_DO_PRODUTO) and n not in ARQUIVOS_DO_MOTOR and Path(n).suffix in TEXTO
                  and (raiz / n).is_file() and (raiz / n).stat().st_size < 1_000_000)
    return {"processo": processo, "produto": produto}


def camadas(raiz: Path) -> list[dict]:
    """Cada quadro de camada: a situação da primeira linha, o trabalho do time (relógio do motor) e quem trabalhou (as linhas)."""
    sys.path.insert(0, str(AQUI))
    try:
        import registro_de_cronos as reg
        trabalho = reg.trabalho
    except Exception:
        trabalho = None
    achadas = []
    quadro = raiz / ".delta-11" / "quadro"
    for pasta in sorted((p for p in quadro.glob("camada-*") if p.is_dir()), key=lambda p: (p.name.split("-")[1], p.name)) if quadro.is_dir() else []:
        primeira = next((l for l in ler(pasta / "quadro.md").splitlines() if l.strip() and not l.startswith("#")), "")
        situacao = re.sub(r"^\W*situa[cç][aã]o\W*:\s*", "", primeira, flags=re.I).strip(" *_") if "itua" in primeira.lower() else ""
        linhas = sorted(l.name for l in (pasta / "linhas").glob("*.md"))
        segundos = 0
        if trabalho:
            try:
                segundos = int(trabalho(pasta.name))
            except Exception:
                segundos = 0
        achadas.append({"camada": pasta.name, "situacao": situacao, "selada": (pasta / "selo.md").is_file() and "SELADO" in ler(pasta / "selo.md"),
                        "aberta": (pasta / "abertura.md").is_file(), "minutos_de_trabalho": round(segundos / 60),
                        "agentes": len(linhas), "papeis": sorted({re.sub(r"-\d+\.md$", "", l) for l in linhas})})
    return achadas


def pasta_das_conversas(raiz: Path) -> Path | None:
    """Onde o Claude Code guarda as conversas desta pasta: o caminho dela com cada letra que não é letra nem número trocada por '-'."""
    casa = Path.home() / ".claude" / "projects"
    for caminho in dict.fromkeys([str(raiz), str(raiz.resolve()), str(raiz).replace("/private/var/", "/var/", 1)]):
        pasta = casa / re.sub(r"[^A-Za-z0-9]", "-", caminho)
        if pasta.is_dir():
            return pasta
    return None


def gasto(uso: dict, modelo: str) -> float | None:
    precos = next((v for k, v in PRECOS.items() if (modelo or "").lower().startswith(k)), None)
    if not precos:
        return None
    entrada, cache_5m, cache_1h, leitura, saida = precos
    criacao = uso.get("cache_creation") or {}
    uma_hora = int(criacao.get("ephemeral_1h_input_tokens") or 0)
    cinco = int(criacao.get("ephemeral_5m_input_tokens") or 0)
    sem_detalhe = max(int(uso.get("cache_creation_input_tokens") or 0) - uma_hora - cinco, 0)
    return (int(uso.get("input_tokens") or 0) * entrada + (cinco + sem_detalhe) * cache_5m + uma_hora * cache_1h
            + int(uso.get("cache_read_input_tokens") or 0) * leitura + int(uso.get("output_tokens") or 0) * saida) / 1_000_000


USO = re.compile(r'"usage"\s*:\s*\{')
ID = re.compile(r'"id"\s*:\s*"(msg_[A-Za-z0-9_-]+)"')
MODELO = re.compile(r'"model"\s*:\s*"([A-Za-z0-9._:-]+)"')


def uso_da_linha(linha: str) -> tuple[dict, str, str] | None:
    """Só os números de uso, o número da resposta e o modelo; o resto da linha (o texto da conversa) nunca é interpretado."""
    achado = USO.search(linha)
    if not achado:
        return None
    try:
        uso, _ = json.JSONDecoder().raw_decode(linha, achado.end() - 1)
    except ValueError:
        return None
    ident, modelo = ID.search(linha), MODELO.search(linha)
    return (uso if isinstance(uso, dict) else {}), (ident.group(1) if ident else ""), (modelo.group(1) if modelo else "")


def uso_da_conversa(arquivo: Path, vistos: set | None = None) -> dict:
    """Soma os números de uso de cada resposta, uma vez por resposta em todas as conversas do produto (o programa grava a mesma
    resposta em várias linhas, e um agente que nasce de uma cópia da conversa repete as respostas dela). A carga ao nascer é o
    primeiro pedido próprio do agente: todo o contexto com que ele começa."""
    vistos = set() if vistos is None else vistos
    total = {"entrada": 0, "saida": 0, "cache_lido": 0, "cache_escrito": 0, "gasto": 0.0, "carga_ao_nascer": None, "modelo": "", "respostas": 0, "sem_preco": False}
    try:
        linhas = arquivo.open(encoding="utf-8", errors="replace")
    except OSError:
        return total
    with linhas:
        for linha in linhas:
            achado = uso_da_linha(linha) if '"usage"' in linha else None
            if not achado:
                continue
            uso, ident, modelo = achado
            if ident and ident in vistos:
                continue
            vistos.add(ident)
            if total["carga_ao_nascer"] is None:
                total["carga_ao_nascer"] = int(uso.get("input_tokens") or 0) + int(uso.get("cache_creation_input_tokens") or 0) + int(uso.get("cache_read_input_tokens") or 0)
                total["modelo"] = modelo
            total["entrada"] += int(uso.get("input_tokens") or 0)
            total["saida"] += int(uso.get("output_tokens") or 0)
            total["cache_lido"] += int(uso.get("cache_read_input_tokens") or 0)
            total["cache_escrito"] += int(uso.get("cache_creation_input_tokens") or 0)
            total["respostas"] += 1
            valor = gasto(uso, modelo)
            if valor is None:
                total["sem_preco"] = True
            else:
                total["gasto"] += valor
    total["gasto"] = round(total["gasto"], 2)
    return total


def caminhos_da_pasta(raiz: Path) -> set[str]:
    return {str(raiz), str(raiz.resolve()), str(raiz).replace("/private/var/", "/var/", 1), str(raiz.resolve()).replace("/private/var/", "/var/", 1)}


CWD = re.compile(r'"cwd"\s*:\s*"((?:[^"\\]|\\.)*)"')
PAPEL = re.compile(r'"agent_role"\s*:\s*"([^"]*)"')
# A origem da conversa, na primeira linha (`session_meta`): `source` = {"subagent": ...} e/ou `thread_source` = "subagent" dizem que um agente a chamou.
# Aspas soltas só existem nas chaves do JSON: o mesmo texto dentro de uma mensagem vem com `\"` e não casa.
ORIGEM_DE_AGENTE = re.compile(r'"source"\s*:\s*\{\s*"subagent"')
FONTE_DA_CONVERSA = re.compile(r'"thread_source"\s*:\s*"([^"]*)"')
SEM_PAPEL = "sem papel"
# Muda quando o jeito de ler a conversa muda: o que ficou guardado pelo jeito antigo não vale (o arquivo não mudou, mas o resultado sim).
FORMATO_DO_CACHE_DO_CODEX = 2
APELIDO = re.compile(r'"agent_nickname"\s*:\s*"([^"]*)"')
INICIO_PROPRIO = re.compile(r'"subagent_history_start_ordinal"\s*:\s*(\d+)')
ORDINAL = re.compile(r'"ordinal"\s*:\s*(\d+)')
USO_TOTAL = re.compile(r'"total_token_usage"\s*:\s*\{')
USO_ULTIMO = re.compile(r'"last_token_usage"\s*:\s*\{')
CACHE_DO_CODEX = AQUI / "vivos" / "vigia" / "medidas-codex.json"


def objeto_em(linha: str, padrao: re.Pattern) -> dict:
    achado = padrao.search(linha)
    if not achado:
        return {}
    try:
        valor, _ = json.JSONDecoder().raw_decode(linha, achado.end() - 1)
    except ValueError:
        return {}
    return valor if isinstance(valor, dict) else {}


def ler_conversa_do_codex(arquivo: Path, caminhos: set[str]) -> dict | None:
    """Uma conversa do Codex, lida só pelos campos de uso e de cabeçalho (achados por padrão, sem interpretar o resto da linha).
    Uma linha estragada (a última, ainda sendo escrita) é pulada; a conversa não se perde."""
    with arquivo.open(encoding="utf-8", errors="replace") as linhas:
        cabeca = linhas.readline()
        cwd = CWD.search(cabeca)
        if not cwd or json.loads(f'"{cwd.group(1)}"') not in caminhos:
            return None
        papel, apelido, inicio = PAPEL.search(cabeca), APELIDO.search(cabeca), INICIO_PROPRIO.search(cabeca)
        fonte = FONTE_DA_CONVERSA.search(cabeca)
        # Chamada por um agente: pela origem, ou pelo papel, ou pelo `thread_source`. Um agente chamado sem papel (`default`) vem sem `agent_role`
        # e NÃO é o ATLAS: só a conversa sem origem de agente é a principal.
        chamada = bool(ORIGEM_DE_AGENTE.search(cabeca) or (fonte and fonte.group(1) == "subagent") or (papel and papel.group(1)))
        proprio = int(inicio.group(1)) if inicio else 0  # num agente que nasceu de cópia, as linhas antes disto são da conversa de quem chamou
        total, primeiro, modelo = None, None, ""
        for linha in linhas:
            ordem = ORDINAL.search(linha[:200])
            if ordem and int(ordem.group(1)) < proprio:
                continue
            if '"token_count"' in linha:
                uso = objeto_em(linha, USO_TOTAL)
                if uso:
                    total = uso
                    primeiro = primeiro or objeto_em(linha, USO_ULTIMO)
            elif '"turn_context"' in linha:
                achado = MODELO.search(linha)
                modelo = achado.group(1) if achado else modelo  # o último: o modelo pode mudar no meio
    if not total:
        return None
    return {"papel": papel.group(1) if papel and papel.group(1) else (SEM_PAPEL if chamada else "atlas"),
            "descricao": apelido.group(1) if apelido else ("agente sem apelido" if chamada else "conversa principal"),
            "entrada": int(total.get("input_tokens") or 0) - int(total.get("cached_input_tokens") or 0),
            "saida": int(total.get("output_tokens") or 0), "cache_lido": int(total.get("cached_input_tokens") or 0),
            "cache_escrito": int(total.get("cache_write_input_tokens") or 0), "gasto": 0.0,
            "carga_ao_nascer": int((primeiro or {}).get("input_tokens") or 0), "modelo": modelo,
            "respostas": 0, "sem_preco": True, "programa": "codex", "principal": not chamada}


def instalado_desde(raiz: Path) -> float:
    """A primeira instalação do Delta-11 nesta pasta (o primeiro registro do git, que a atualização não reescreve)."""
    feito = subprocess.run([*GIT_SEGURO, "-C", str(raiz), "log", "--reverse", "--format=%ct", "--max-parents=0"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    try:
        return float(feito.stdout.split()[0]) - 60
    except (IndexError, ValueError):
        try:
            return (raiz / ".delta-11" / "motor" / "VERSAO").stat().st_mtime - 60
        except OSError:
            return 0.0


def conversas_do_codex(raiz: Path) -> list[dict]:
    """As conversas do Codex nesta pasta (`~/.codex/sessions/AAAA/MM/DD/rollout-*.jsonl`), desde a primeira instalação. O que já foi
    lido fica guardado por arquivo, tamanho e data (`vivos/vigia/medidas-codex.json`): o vigia roda a cada poucos minutos e só relê
    a conversa que cresceu."""
    casa = Path.home() / ".codex" / "sessions"
    if not casa.is_dir():
        return []
    desde, caminhos = instalado_desde(raiz), caminhos_da_pasta(raiz)
    try:
        guardado = json.loads(CACHE_DO_CODEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        guardado = {}
    if guardado.get("raiz") != str(raiz) or guardado.get("formato") != FORMATO_DO_CACHE_DO_CODEX:
        guardado = {"raiz": str(raiz), "formato": FORMATO_DO_CACHE_DO_CODEX, "arquivos": {}}
    novos, achadas = {}, []
    # `rollout-<hora>-<id>.jsonl`; depois de voltar a conversa atrás, `rollout-<hora>-<id da conversa>_<id do rollout>.jsonl`; parada há 7 dias,
    # `.jsonl.zst` (comprimida). O `*` depois de `.jsonl` pega os três.
    for arquivo in casa.glob("*/*/*/rollout-*.jsonl*"):
        comprimida = arquivo.name.endswith(".jsonl.zst")
        if not (comprimida or arquivo.name.endswith(".jsonl")):
            continue
        try:
            info = arquivo.stat()
        except OSError:
            continue
        if info.st_mtime < desde:
            continue
        marca = f"{info.st_size}:{int(info.st_mtime)}"
        antes = guardado["arquivos"].get(str(arquivo))
        if comprimida:
            dado = None  # sem biblioteca de fora não se abre: dela só vale a data do arquivo (o `mudou` abaixo)
        elif antes and antes.get("marca") == marca:
            dado = antes.get("dado")
        else:
            try:
                dado = ler_conversa_do_codex(arquivo, caminhos)
            except (OSError, ValueError):
                dado = None
        novos[str(arquivo)] = {"marca": marca, "dado": dado, "mudou": info.st_mtime}
        if dado:
            achadas.append(dado)
    try:
        CACHE_DO_CODEX.parent.mkdir(parents=True, exist_ok=True)
        CACHE_DO_CODEX.write_text(json.dumps({"raiz": str(raiz), "formato": FORMATO_DO_CACHE_DO_CODEX, "arquivos": novos}), encoding="utf-8")
    except OSError:
        pass
    return achadas


def conversa_do_codex_mudou_em(raiz: Path) -> float:
    """A última vez que uma conversa principal (o ATLAS) do Codex desta pasta mudou, pelo que as medidas já guardaram; 0 se nenhuma."""
    conversas_do_codex(raiz)
    try:
        guardado = json.loads(CACHE_DO_CODEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0.0
    return max((a["mudou"] for a in guardado.get("arquivos", {}).values() if a.get("dado") and a["dado"].get("principal")), default=0.0)


def agentes(raiz: Path, programa: str = "") -> dict:
    """Os tokens e o gasto de cada agente e da conversa principal (o ATLAS), das duas portas: o Claude Code e o Codex (o mesmo produto
    pode ser trabalhado por uma e por outra). O Codex roda pela assinatura e não tem preço de tabela aqui: sai em tokens, "sem preço"."""
    lista, vistos, principais = [], set(), 0
    pasta = pasta_das_conversas(raiz)
    for principal in sorted(pasta.glob("*.jsonl")) if pasta else []:
        principais += 1
        lista.append({"papel": "atlas", "descricao": "conversa principal", "programa": "claude-code", **uso_da_conversa(principal, vistos)})
        for conversa in sorted((pasta / principal.stem / "subagents").glob("*.jsonl")):
            meta = {}
            try:
                meta = json.loads(conversa.with_suffix(".meta.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
            lista.append({"papel": str(meta.get("agentType") or "?"), "descricao": str(meta.get("description") or "")[:80], "programa": "claude-code", **uso_da_conversa(conversa, vistos)})
    do_codex = conversas_do_codex(raiz)
    principais += sum(1 for c in do_codex if c["principal"])
    lista += do_codex
    if not lista:
        return {"informado": False, "motivo": "nenhuma conversa desta pasta ainda, no Claude Code nem no Codex"}
    por_papel: dict[str, dict] = {}
    for item in lista:
        soma = por_papel.setdefault(item["papel"], {"vezes": 0, "saida": 0, "gasto": 0.0, "maior_carga_ao_nascer": 0, "sem_preco": False})
        soma["sem_preco"] = soma["sem_preco"] or item["sem_preco"]
        soma["vezes"] += 1
        soma["saida"] += item["saida"]
        soma["gasto"] = round(soma["gasto"] + (item["gasto"] or 0), 2)
        soma["maior_carga_ao_nascer"] = max(soma["maior_carga_ao_nascer"], item["carga_ao_nascer"] or 0)
    return {"informado": True, "agentes": lista, "por_papel": por_papel,
            "gasto_total": round(sum(i["gasto"] or 0 for i in lista), 2), "partidas": len(lista) - principais,
            "programas": sorted({i["programa"] for i in lista}), "tokens_de_saida": sum(i["saida"] for i in lista)}


def programa_da_instalacao(raiz: Path) -> str:
    try:
        return str(json.loads((raiz / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("motor") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def medir(raiz: Path) -> dict:
    programa = programa_da_instalacao(raiz)
    return {"programa": programa, "camadas": camadas(raiz), "peso": peso(raiz), "gasto": agentes(raiz, programa)}


def main(args: list[str]) -> int:
    if len(args) != 1:
        print(__doc__)
        return 2
    print(json.dumps(medir(Path(args[0])), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema (o Windows escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
