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
    processo = sum(palavras(ler(a)) for pasta in DE_PROCESSO for a in achados(delta / pasta, "**/*.md")) + palavras(ler(delta / "luz.md"))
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
    for pasta in sorted((p for p in achados(quadro, "camada-*") if p.is_dir()), key=lambda p: (p.name.split("-")[1], int((re.search(r"-r([1-9][0-9]*)$", p.name) or [0, 0])[1]), p.name)) if quadro.is_dir() else []:
        primeira = next((l for l in ler(pasta / "quadro.md").splitlines() if l.strip() and not l.startswith("#")), "")
        situacao = re.sub(r"^\W*situa[cç][aã]o\W*:\s*", "", primeira, flags=re.I).strip(" *_") if "itua" in primeira.lower() else ""
        linhas = [l.name for l in achados(pasta / "linhas", "*.md")]
        segundos = 0
        if trabalho:
            try:
                segundos = int(trabalho(pasta.name))
            except Exception:
                segundos = 0
        achadas.append({"camada": pasta.name, "situacao": situacao, "selada": "SELADO" in ler(pasta / "selo.md"),
                        "aberta": existe(pasta / "abertura.md"), "minutos_de_trabalho": round(segundos / 60),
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
    for arquivo in achados(casa, "*/*/*/rollout-*.jsonl*"):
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
    for principal in achados(pasta, "*.jsonl") if pasta else []:
        principais += 1
        lista.append({"papel": "atlas", "descricao": "conversa principal", "programa": "claude-code", **uso_da_conversa(principal, vistos)})
        for conversa in achados(pasta / principal.stem / "subagents", "*.jsonl"):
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


# As cinco contas por quadro, somadas no selo. O programa lê sozinho as horas (a linha da preparação e o
# Começou e o Acabou de cada brief), os marcos do plano de tarefas, os relatos da esteira, as devoluções do Inspetor e o destino de cada quebra
# do ataque. O resto é marca do CRONOS no quadro: as dúvidas da leitura, as descobertas e a falha de cada devolução; sem a marca, a conta sai
# sem número (None), nunca zero.
HORA = r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}"


def minutos(de: str, ate: str) -> int | None:
    from datetime import datetime
    try:
        return int((datetime.strptime(ate, "%Y-%m-%d %H:%M") - datetime.strptime(de, "%Y-%m-%d %H:%M")).total_seconds() // 60)
    except (TypeError, ValueError):
        return None


def tabela(texto: str, *comecos: str) -> list[dict] | None:
    """A primeira tabela cujo cabeçalho tem colunas começando por cada um destes nomes (em minúsculas); None se ela não existe."""
    cabeca, achadas = None, []
    for linha in texto.splitlines() + [""]:
        if not linha.lstrip().startswith("|"):
            if cabeca is not None:
                return achadas
            continue
        campos = [c.strip() for c in linha.strip().strip("|").split("|")]
        if cabeca is None:
            nomes = [c.lower() for c in campos]
            if all(any(n.startswith(c) for n in nomes) for c in comecos):
                cabeca = nomes
        elif not all(re.fullmatch(r":?-{3,}:?", c) for c in campos if c):
            achadas.append({nome: (campos[i] if i < len(campos) else "") for i, nome in enumerate(cabeca)})
    return None


def campo(linha: dict, comeco: str) -> str:
    return next((v for k, v in linha.items() if k.startswith(comeco)), "")


def secao(texto: str, titulo: str) -> str:
    """O texto de uma seção `## <titulo>` até a próxima seção."""
    m = re.search(r"(?ms)^##\s+" + re.escape(titulo) + r"[^\n]*\n(.*?)(?=^##\s|\Z)", texto)
    return m.group(1) if m else ""


def existe(arquivo: Path) -> bool:
    """O arquivo existe; não, quando a pasta não se deixa ler (o Python 3.9 levanta o erro em vez de dizer não)."""
    try:
        return arquivo.is_file()
    except OSError:
        return False


def achados(pasta: Path, padrao: str) -> list[Path]:
    """Os arquivos da pasta pelo padrão, em ordem; nenhum quando a pasta não se deixa ler (a conferência é quem diz a FALTA)."""
    try:
        return sorted(pasta.glob(padrao))
    except OSError:
        return []


def conferencia():
    sys.path.insert(0, str(AQUI))
    import conferencia as modulo  # a mesma leitura dos relatos e das devoluções que a conferência por programa usa
    return modulo


def resultado_do_ataque(plano: str) -> tuple[int, int] | None:
    """Só um dos seis casos pode ser quebra confirmada. As recusas registradas incluem também os achados recusados."""
    linhas = tabela(secao(plano, "8."), "quem atacou", "destino")
    if linhas is None:
        return None
    confirmadas = recusadas = 0
    for linha in linhas:
        tipo = campo(linha, "caso").strip("`* ").lower()
        destino = campo(linha, "destino").strip("`* ").lower()
        if destino.startswith("recusad"):
            recusadas += 1
        elif re.fullmatch(r"(?:caso\s+)?[1-6]", tipo) and destino.startswith(("consertado", "pergunta ao dono")):
            confirmadas += 1
    return confirmadas, recusadas


def pasta_das_funcionalidades(raiz: Path) -> str:
    """Usada para comparar nomes de arquivos no plano, sem abrir os caminhos citados."""
    for linha in ler(raiz / ".delta-11/regras/enderecos.txt").splitlines():
        partes = linha.split()
        if len(partes) == 2 and partes[0] == "funcionalidades" and partes[1].endswith("/"):
            return partes[1]
    return "src/features/"


def origem_da_tarefa(tarefa: dict, acabou: dict, quadros: dict, raiz: Path) -> tuple[str, str]:
    """O nome do brief pode se repetir entre equipes. Nesse caso, confira a equipe indicada pelo caminho ou pelo marco."""
    indicado = campo(tarefa, "brief").strip("` ").lower()
    nome = indicado.split("/")[-1].removesuffix(".md")
    equipe = re.search(r"(?:^|/)(funcionalidade-[a-z0-9-]+)/", indicado)
    if equipe:
        return equipe.group(1), nome
    prefixo = re.escape(pasta_das_funcionalidades(raiz))
    caminho = re.search(r"(?<![\w./-])" + prefixo + r"([a-z0-9-]+)/", campo(tarefa, "arquivos"))
    marco = campo(tarefa, "marco").strip("` ").lower().removeprefix("funcionalidade-")
    pasta = "funcionalidade-" + (caminho.group(1) if caminho else marco)
    if pasta in quadros:
        return pasta, nome
    candidatos = [q for q, b in acabou if b == nome]
    return (candidatos[0] if len(candidatos) == 1 else ""), nome


def falhas_de_execucao(devolvidos: list[dict], ocorrencias: list[tuple[str, str, int]], arquivos: dict) -> int:
    """A marca do quadro classifica a ocorrência citada. Uma substituição pode nem chegar ao Inspetor ou à esteira."""
    restantes = list(ocorrencias)
    total = 0
    for linha in devolvidos:
        tipo = campo(linha, "falha").strip("`* ").lower()
        if not tipo.startswith(("brief com falta", "brief ruim", "de execução", "do computador")):
            continue
        total += tipo.startswith("de execução")
        brief = campo(linha, "brief").strip("` ").lower()
        if not brief:
            continue
        enderecos = arquivos.get((linha["_quadro"], brief), set())
        for i, (origem, motivo, _) in enumerate(restantes):
            if origem and origem != linha["_quadro"]:
                continue
            citado = re.search(r"(?<![\w-])" + re.escape(brief) + r"(?![\w-])", motivo.lower())
            if citado or enderecos.intersection(re.split(r"[`\s,;]+", motivo)):
                restantes.pop(i)
                break
    # Sem referência ao brief, mantém-se a conta automática dos registros antigos.
    return total + sum(n for _, _, n in restantes)


def contas(raiz: Path, quadro: str, *, somar_equipes: bool = True) -> dict:
    pasta = raiz / ".delta-11" / "quadro" / quadro
    texto, plano = ler(pasta / "quadro.md"), ler(pasta / "plano-de-tarefas.md")
    conf = conferencia()
    quadros = {quadro: texto}
    if somar_equipes and conf.camada_das_equipes(quadro):
        for equipe in achados(pasta.parent, "funcionalidade-*"):
            if conf.QUADRO_DE_EQUIPE.fullmatch(equipe.name) and not equipe.is_symlink() and existe(equipe / "quadro.md"):
                quadros[equipe.name] = ler(equipe / "quadro.md")

    def juntar(titulo: str, *colunas: str) -> list[dict] | None:
        tabelas = []
        for nome, conteudo in quadros.items():
            linhas = tabela(secao(conteudo, titulo) if titulo else conteudo, *colunas)
            if linhas is not None:
                tabelas.append([dict(l, _quadro=nome) for l in linhas])
        return [l for linhas in tabelas for l in linhas] if tabelas else None

    preparacao = re.search(r"(?im)^\W*prepara[cç][aã]o\W*:(.*)$", texto)
    preparacao = preparacao.group(1) if preparacao else ""
    comecou = re.search(r"come[cç]ou\s+(" + HORA + ")", preparacao)
    saiu = re.search(r"primeiro brief saiu\s+(" + HORA + ")", preparacao)
    ataque = re.search(r"ataque de\s+(" + HORA + r")\s+a\s+(" + HORA + ")", preparacao)
    briefs = juntar("", "brief", "começou", "acabou") or []
    inicios = sorted(h for b in briefs for h in re.findall(HORA, campo(b, "começou")))
    fins = sorted(h for b in briefs for h in re.findall(HORA, campo(b, "acabou")))
    prazo = re.search(r"(?i)funcionar até\s*(" + HORA + ")", plano)
    prazo = prazo.group(1) if prazo else ""
    tempo = {"preparacao_min": minutos(comecou.group(1), saiu.group(1)) if comecou and saiu else None,
             "ataque_min": minutos(*ataque.groups()) if ataque else None,
             "execucao_min": minutos(inicios[0], fins[-1]) if inicios and fins else None,
             "prazo": prazo, "folga_min": minutos(fins[-1], prazo) if fins and prazo else None}

    acabou = {}
    for b in briefs:
        nome = campo(b, "brief").strip("` ").lower().split("/")[-1].removesuffix(".md")
        acabou[b["_quadro"], nome] = (re.findall(HORA, campo(b, "acabou")) or [""])[0]
    tarefas = tabela(plano, "onda", "brief", "marco") or []
    arquivos, por_marco = {}, {}
    for tarefa in tarefas:
        origem = origem_da_tarefa(tarefa, acabou, quadros, raiz)
        arquivos[origem] = {a for a in re.split(r"[`\s,;]+", campo(tarefa, "arquivos")) if "/" in a or "." in a}
        por_marco.setdefault(campo(tarefa, "marco").lower(), []).append(acabou.get(origem, ""))
    feitos, atrasados, total = 0, [], 0
    for marco in tabela(plano, "marco", "até quando") or []:
        nome, ate = campo(marco, "marco"), (re.findall(HORA, campo(marco, "até quando")) or [""])[0]
        dele = por_marco.get(nome.lower())
        if not nome or not ate or not dele:
            continue
        total += 1
        if all(dele) and max(dele) <= ate:
            feitos += 1
        else:
            atrasados.append(nome)
    marcos = {"no_prazo": feitos, "total": total, "atrasados": atrasados}

    lidas = juntar("Dúvidas da leitura", "linha", "dúvida", "marca")
    duvidas = None
    if lidas is not None:
        marca = [(re.sub(r"-\d+$", "", campo(d, "linha").strip("` ").lower()), campo(d, "marca").lower()) for d in lidas]
        desnecessarias = [p for p, m in marca if m.startswith("desnecess")]
        duvidas = {"de_preparacao": sum(m.startswith("de prepara") for _, m in marca), "desnecessarias": len(desnecessarias),
                   "conserto_na_pagina": sorted({p for p in desnecessarias if desnecessarias.count(p) > 1})}

    achadas = juntar("Descobertas", "linha", "o que se descobriu", "faltava")
    descobertas = None
    if achadas is not None:
        faltou = [campo(d, "faltava").lower() for d in achadas]
        descobertas = {"total": len(achadas), "decisao": sum(f.startswith("decis") for f in faltou), "insumo": sum(f.startswith("insumo") for f in faltou)}

    # Os relatos da esteira são comuns à camada. Nunca repita a mesma recusa em cada equipe.
    relatos = [] if conf.QUADRO_DE_EQUIPE.fullmatch(quadro) else conf.relatos_da_camada(
        raiz, conf.aberta_em(raiz, quadro), conf.aberta_em(raiz, conf.proxima(quadro)) if conf.proxima(quadro) else "")
    ocorrencias = []
    for relato in relatos:
        palavra, motivo = conf.veredito_do_relato(relato.name, ler(relato))
        if palavra == "RECUSOU" and not motivo.startswith("teste vermelho"):
            ocorrencias.append(("", motivo, 1))
    recusas = len(ocorrencias)
    devolucoes = 0
    for nome in quadros:
        for linha in achados(pasta.parent / nome / "linhas", "inspetor-*.md"):
            for resto in re.findall(r"(?im)^\W*Devolver para corre[cç][aã]o[\s*_]*:(.*)$", ler(linha)):
                n = conf.arquivos_de_uma_devolucao(resto)
                devolucoes += n
                ocorrencias.append((nome, resto, n))
    devolvidos = juntar("Briefs devolvidos", "brief", "o que aconteceu", "falha")
    confirmadas, recusadas = resultado_do_ataque(plano) or (0, 0)
    falhas = {"recusas_da_esteira": recusas, "devolucoes_do_inspetor": devolucoes,
              "ataque_confirmadas": confirmadas, "ataque_recusadas": recusadas,
              "brief_com_falta": None, "brief_ruim": None, "de_preparacao": None, "de_execucao": falhas_de_execucao(devolvidos or [], ocorrencias, arquivos)}
    if devolvidos is not None:
        tipo = [campo(d, "falha").strip("`* ").lower() for d in devolvidos]
        falhas.update(brief_com_falta=sum(t.startswith("brief com falta") for t in tipo), brief_ruim=sum(t.startswith("brief ruim") for t in tipo))
        falhas["de_preparacao"] = falhas["brief_com_falta"] + falhas["brief_ruim"]

    def referencia(d: dict, coluna: str) -> str:
        nome = campo(d, coluna)
        return nome if d["_quadro"] == quadro else f"{d['_quadro']}/{nome}"

    faltou = [f"dúvida de preparação ({referencia(d, 'linha')}): {campo(d, 'dúvida')}" for d in lidas or [] if campo(d, "marca").lower().startswith("de prepara")]
    faltou += [f"{campo(d, 'faltava').lower()} ({referencia(d, 'linha')}): {campo(d, 'o que se descobriu')}" for d in achadas or []
               if campo(d, "faltava").lower().startswith(("decis", "insumo"))]
    faltou += [f"{campo(d, 'falha').lower()} ({referencia(d, 'brief')}): {campo(d, 'o que aconteceu')}" for d in devolvidos or []
               if campo(d, "falha").strip("`* ").lower().startswith(("brief com falta", "brief ruim"))]
    return {"quadro": quadro, "tempo": tempo, "marcos": marcos, "duvidas": duvidas, "descobertas": descobertas, "falhas": falhas, "faltou_nas_ordens": faltou}


def para_rever(raiz: Path) -> list[str]:
    """O que o selo anota para o dono rever: três camadas seguidas sem quebra verdadeira do ataque e a parte
    do plano de tarefas que nenhum brief usou em três camadas seguidas (pela linha que o Selador escreve no selo)."""
    pastas = sorted((p for p in achados(raiz / ".delta-11" / "quadro", "camada-*") if re.fullmatch(r"camada-\d+", p.name)), key=lambda p: int(p.name.split("-")[1]))
    notas, seguidas, sem_brief = [], [], {}
    for pasta in pastas:
        ataque = resultado_do_ataque(ler(pasta / "plano-de-tarefas.md"))
        seguidas = [] if ataque is None or ataque[0] else seguidas + [pasta.name]
        if len(seguidas) == 3:
            notas.append(f"o ataque não achou quebra verdadeira em três camadas seguidas ({', '.join(seguidas)}): rever o ataque")
        linha = re.search(r"(?im)^\W*partes do plano de tarefas que nenhum brief usou[^:]*:(.*)$", ler(pasta / "selo.md"))
        partes = set(re.findall(r"\b([1-9])\b", linha.group(1))) if linha else set()
        sem_brief = {p: sem_brief.get(p, []) + [pasta.name] for p in partes}
        notas += [f"a parte {p} do plano de tarefas ficou sem brief em três camadas seguidas ({', '.join(c)}): rever a parte" for p, c in sorted(sem_brief.items()) if len(c) == 3]
    return notas


def texto_das_contas(c: dict, rever: list[str]) -> str:
    """As cinco contas em frases, para o Selador copiar no selo."""
    sem = "não marcado no quadro"
    t, m, d, s, f = c["tempo"], c["marcos"], c["duvidas"], c["descobertas"], c["falhas"]
    def mins(n):
        return "sem hora no quadro" if n is None else f"{n} min"
    linhas = [f"1. Tempo: preparação {mins(t['preparacao_min'])} (o ataque, {mins(t['ataque_min'])}, dentro dela); execução {mins(t['execucao_min'])}; "
              f"prazo {t['prazo'] or 'sem hora no plano'}, folga {mins(t['folga_min'])}.",
              f"2. Marcos no prazo: {m['no_prazo']} de {m['total']}" + (f" (atrasados: {', '.join(m['atrasados'])})." if m["atrasados"] else "."),
              "3. Dúvidas da leitura: " + (f"{d['de_preparacao']} de preparação, {d['desnecessarias']} desnecessária(s)"
                                          + (f"; conserto na página de: {', '.join(d['conserto_na_pagina'])}." if d["conserto_na_pagina"] else ".") if d else sem + "."),
              "4. Descobertas no meio: " + (f"{s['total']}, das quais {s['decisao']} decisão e {s['insumo']} insumo que deviam estar na ordem." if s else sem + "."),
              "5. Falhas: de preparação " + (f"{f['de_preparacao']} ({f['brief_com_falta']} brief mandado com falta, {f['brief_ruim']} devolvido por brief ruim)"
                                               if f["de_preparacao"] is not None else sem)
              + f"; do ataque, {f['ataque_confirmadas']} quebra(s) confirmada(s) e {f['ataque_recusadas']} recusada(s); de execução {f['de_execucao']} "
              f"({f['recusas_da_esteira']} recusa(s) da esteira, {f['devolucoes_do_inspetor']} devolução(ões) do Inspetor; a espera do Inspetor não conta).",
              "O que faltou nas ordens: " + ("; ".join(c["faltou_nas_ordens"]) or "nada") + "."]
    if rever:
        linhas.append("Para o dono rever: " + "; ".join(rever) + ".")
    return "\n".join(linhas)


def medir(raiz: Path) -> dict:
    programa = programa_da_instalacao(raiz)
    quadros = [p.name for p in achados(raiz / ".delta-11" / "quadro", "*") if p.is_dir()]
    return {"programa": programa, "camadas": camadas(raiz), "peso": peso(raiz), "gasto": agentes(raiz, programa),
            "contas": {q: contas(raiz, q, somar_equipes=False) for q in quadros}, "para_rever": para_rever(raiz)}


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
