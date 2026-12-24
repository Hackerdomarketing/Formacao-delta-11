#!/usr/bin/env python3
"""A conferência por programa de uma camada: o que se verifica sem juízo, em segundos, para o Selador não refazer à mão.

Roda pela caixa do produto: `python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py olhar conferencia <pasta do quadro>`.
Com `--rascunho-do-estado`, monta o rascunho do arquivo de estado com os fatos da camada (o Documentador escreve o resto e assina).
Também confere o arquivo de estado contra o quadro e avisa PESOU MAIS quando o texto de processo da camada passou o da anterior.
Só lê: o quadro, as regras, os endereços, os relatos da esteira, o arquivo de estado e o git do produto. Cada linha começa
por `OK`, `FALTA` ou `INFORMA`. O que precisa de juízo (se a prova de uso funciona, se um relato quebra o critério) continua
com o Selador. Só biblioteca padrão.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

DE_FORA_DO_PRODUTO = (".delta-11/", ".claude/", ".codex/", ".agents/", "referencias/")  # `referencias/`: o que o dono solta e os estudos do ATLAS, que a trava
# manda gravar lá (08/12: a conferência contava os estudos como produto fora da esteira, e o ATLAS teve de tirá-los da pasta)


def palavras(texto: str) -> int:
    return len(re.findall(r"\S+", texto))


def git(raiz: Path, *args: str) -> str:
    feito = subprocess.run(["git", "-c", "core.quotePath=false", "-C", str(raiz), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return feito.stdout if feito.returncode == 0 else ""


def tamanho(abertura: str) -> str:
    m = re.search(r"tamanho\W*:?\W*(pequeno|m[eé]dio|grande)", abertura, re.IGNORECASE)
    return m.group(1).lower().replace("é", "e") if m else ""


def limite_das_regras(raiz: Path) -> int | None:
    modelo = raiz / ".delta-11" / "motor" / "modelos" / "tamanho.md"
    texto = modelo.read_text(encoding="utf-8", errors="replace") if modelo.is_file() else ""
    m = re.search(r"regras_pequeno_max`\s*\((\d+)\s*palavras", texto)
    return int(m.group(1)) if m else None


def aberta_em(raiz: Path, quadro: str) -> str:
    """O carimbo (AAAA-MM-DD-HHMMSS) da abertura: a data que o CRONOS escreve nela ("Aberta: 2026-11-27 15:04"), ou o primeiro
    registro dela no git; vazio se a camada não abriu."""
    arquivo = raiz / ".delta-11" / "quadro" / quadro / "abertura.md"
    texto = arquivo.read_text(encoding="utf-8", errors="replace")[:2000] if arquivo.is_file() else ""
    m = re.search(r"abert[ao]\W*(?:em\W*)?(\d{4}-\d{2}-\d{2})[ T](\d{2}):(\d{2})", texto, re.IGNORECASE)
    if m:
        return f"{m.group(1)}-{m.group(2)}{m.group(3)}00"
    if not arquivo.is_file():
        return ""
    tabela = arquivo.parent / "quadro.md"  # sem data na abertura: o primeiro "Começou" das linhas do quadro
    datas = re.findall(r"\|\s*(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})\s*\|", tabela.read_text(encoding="utf-8", errors="replace")) if tabela.is_file() else []
    if datas:
        return min(f"{d}-{h}{mi}00" for d, h, mi in datas)
    linhas = git(raiz, "log", "--diff-filter=A", "--format=%cd", "--date=format:%Y-%m-%d-%H%M%S", "--",
                 f".delta-11/quadro/{quadro}/abertura.md").split()
    return linhas[-1] if linhas else ""


def proxima(quadro: str) -> str:
    m = re.fullmatch(r"camada-([1-6])", quadro)
    return f"camada-{int(m.group(1)) + 1}" if m else ""


def relatos_da_camada(raiz: Path, desde: str, ate: str) -> list[Path]:
    """Os relatos da esteira entre a abertura desta camada e a da seguinte (os carimbos estão no nome de cada relato)."""
    pasta = raiz / ".delta-11" / "esteira"
    relatos = sorted(pasta.glob("*.log")) if pasta.is_dir() else []
    def carimbo(r: Path) -> str:
        m = re.search(r"(\d{4}-\d{2}-\d{2})-(\d{6})", r.name)
        return f"{m.group(1)}-{m.group(2)}" if m else ""
    return [r for r in relatos if (not desde or carimbo(r) >= desde) and (not ate or carimbo(r) < ate)]


def arquivos_de_uma_devolucao(resto: str) -> int:
    """Quantas devoluções uma linha `Devolver para correção:` traz: uma por arquivo citado, como a esteira barra (12/12: `src/a.js, src/b.js` são duas).
    `resto` é o que vem depois dos dois-pontos. A conferência não tem a lista dos arquivos da entrega, então conta os trechos que têm cara de
    caminho (barra, ou ponto com extensão), separados por vírgula, ponto e vírgula ou espaço, com ou sem crases, sem o motivo entre parênteses nem
    o que vem depois de um travessão. Um nome que é só o fim de outro (`a.js` junto de `src/a.js`) não conta de novo. Sem nenhum caminho: 1."""
    texto = re.sub(r"\([^)]*\)", " ", resto).replace("`", "").replace("'", "").replace('"', "")
    texto = re.split(r"\s[—–-]\s", texto, maxsplit=1)[0]
    caminhos = []
    for parte in re.split(r"[\s,;]+", texto):
        parte = parte.strip("*_").rstrip(".:;,!?")
        if parte and (("/" in parte or "\\" in parte) or re.search(r"\w\.[A-Za-z][A-Za-z0-9]{0,7}$", parte)):
            caminhos.append(parte)
    distintos = []
    for caminho in sorted(set(caminhos), key=len, reverse=True):
        if not any(caminho in maior for maior in distintos):
            distintos.append(caminho)
    return len(distintos) or 1


def gargalo_e_retrabalho(pasta: Path, relatos: list[Path]) -> list[str]:
    """A métrica do ciclo: os passos mais longos do quadro (o gargalo, pelo Começou e o Acabou de cada linha) e o retrabalho da
    camada (recusas da esteira, devoluções do Inspetor, bloqueios do Selador)."""
    from datetime import datetime
    saida: list[str] = []
    tabela = pasta / "quadro.md"
    passos = []
    if tabela.is_file():
        for linha in tabela.read_text(encoding="utf-8", errors="replace").splitlines():
            datas = re.findall(r"\|\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\s*(?=\|)", linha)
            if linha.startswith("|") and len(datas) >= 2:
                inicio, fim = (datetime.strptime(d, "%Y-%m-%d %H:%M") for d in datas[:2])
                nome = linha.strip("|").split("|")[0].strip()[:60]
                passos.append((int((fim - inicio).total_seconds() // 60), nome, inicio, fim))
    if passos:
        maiores = sorted(passos, key=lambda p: -p[0])[:3]
        saida.append("INFORMA: passos mais longos (o gargalo): " + "; ".join(f"{p[1]} ({p[0]} min)" for p in maiores) + ".")
        ocupado, fim_atual, inicio_atual = 0, None, None
        for _, _, inicio, fim in sorted(passos, key=lambda p: p[2]):  # a soma dos intervalos com alguém trabalhando
            if fim_atual is None or inicio > fim_atual:
                if fim_atual is not None:
                    ocupado += int((fim_atual - inicio_atual).total_seconds() // 60)
                inicio_atual, fim_atual = inicio, fim
            else:
                fim_atual = max(fim_atual, fim)
        ocupado += int((fim_atual - inicio_atual).total_seconds() // 60)
        total = int((max(p[3] for p in passos) - min(p[2] for p in passos)).total_seconds() // 60)
        saida.append(f"INFORMA: do primeiro passo ao último, {total} min; com algum passo do quadro em andamento, {ocupado} min; "
                     f"entre passos (passagem, espera, leitura de quem chega), {total - ocupado} min.")
    devolucoes = sum(arquivos_de_uma_devolucao(resto) for l in (pasta / "linhas").glob("inspetor-*.md")
                     for resto in re.findall(r"(?im)^\W*Devolver para corre[cç][aã]o[\s*_]*:(.*)$", l.read_text(encoding="utf-8", errors="replace"))
                     ) if (pasta / "linhas").is_dir() else 0
    bloqueios = sum(1 for l in (pasta / "linhas").glob("selador-*.md")
                    if re.search(r"BLOQUEADO", l.read_text(encoding="utf-8", errors="replace"))) if (pasta / "linhas").is_dir() else 0
    recusas = [r for r in relatos if re.search(r"^RECUSOU", r.read_text(encoding="utf-8", errors="replace"), re.M)
               and not re.search(r"RECUSOU: (teste vermelho|falta a revisão do Inspetor)", r.read_text(encoding="utf-8", errors="replace"))]
    saida.append(f"INFORMA: retrabalho da camada: {len(recusas)} recusa(s) da esteira (sem contar o teste vermelho plantado e o pedido de "
                 f"revisão), {devolucoes} devolução(ões) do Inspetor, {bloqueios} bloqueio(s) do Selador.")
    saida.extend(repetidos_da_camada(pasta, recusas))
    return saida


REPETIDOS_MAX = 5  # as linhas `repetido N vezes` que a conferência mostra (as maiores); o Documentador lê cada uma


def molde_do_motivo(motivo: str) -> str:
    """O motivo sem o que muda de uma vez para outra (caminhos, números, versões, o que vem entre crases ou aspas), para juntar os iguais.
    Corta em 120 letras: o começo diz o tipo da recusa; o fim costuma trazer o detalhe de cada entrega."""
    texto = re.sub(r"`[^`]*`|'[^']*'|\"[^\"]*\"", "…", motivo.strip())
    texto = re.sub(r"\S*[/\\]\S*|\b[\w-]+\.[A-Za-z][A-Za-z0-9]{0,7}\b", "<arquivo>", texto)
    texto = re.sub(r"\b[0-9a-f]{7,64}\b", "<versão>", texto)
    texto = re.sub(r"\d+(?:[.,:]\d+)*", "N", texto)
    texto = re.sub(r"\s+", " ", texto).strip(" .;:")
    return texto[:120].rstrip() + ("…" if len(texto) > 120 else "")


def repetidos_da_camada(pasta: Path, recusas: list[Path]) -> list[str]:
    """O curador do produto (19/12): os motivos de recusa da esteira, de devolução do Inspetor e de bloqueio do Selador que se repetiram
    na camada, juntos pelo molde. Só o que apareceu 2 vezes ou mais, no máximo REPETIDOS_MAX linhas, as maiores primeiro. O Documentador
    separa: lição do produto ou defeito do Delta-11; o ATLAS conta ao dono no fim da camada."""
    from collections import defaultdict
    vezes: dict[tuple[str, str], list[str]] = defaultdict(list)
    for relato in recusas:
        achado = re.search(r"^RECUSOU: (.*)$", relato.read_text(encoding="utf-8", errors="replace"), re.M)
        if not achado:
            continue
        motivo = achado.group(1)
        varios = re.match(r"\d+ problemas nesta entrega, todos de uma vez: (.*)$", motivo)
        partes = re.split(r"\s*\|\s*\(\d+\)\s*|^\(\d+\)\s*", varios.group(1)) if varios else [motivo]
        for parte in {molde_do_motivo(p) for p in partes if p.strip()}:
            vezes[("esteira", parte)].append(relato.name)
    linhas = pasta / "linhas"
    for linha in sorted(linhas.glob("inspetor-*.md")) if linhas.is_dir() else []:
        for resto in re.findall(r"(?im)^\W*Devolver para corre[cç][aã]o[\s*_]*:(.*)$", linha.read_text(encoding="utf-8", errors="replace")):
            vezes[("Inspetor", molde_do_motivo(resto))].append(linha.name)
    for linha in sorted(linhas.glob("selador-*.md")) if linhas.is_dir() else []:
        for bloqueio in re.findall(r"^.*\bBLOQUEADO\b.*$", linha.read_text(encoding="utf-8", errors="replace"), re.M):
            vezes[("Selador", molde_do_motivo(bloqueio.replace("BLOQUEADO", "").strip(" *:—-")))].append(linha.name)
    repetidos = sorted(((len(onde), quem, molde, onde) for (quem, molde), onde in vezes.items() if len(onde) >= 2 and molde),
                       key=lambda r: (-r[0], r[1], r[2]))
    saida = []
    for numero, quem, molde, onde in repetidos[:REPETIDOS_MAX]:
        nomes = sorted(set(onde))
        saida.append(f"INFORMA: repetido {numero} vezes ({quem}): {molde} (em: {', '.join(nomes[:4])}{', …' if len(nomes) > 4 else ''}).")
    if len(repetidos) > REPETIDOS_MAX:
        saida.append(f"INFORMA: mais {len(repetidos) - REPETIDOS_MAX} motivo(s) repetido(s), menores, fora desta lista.")
    return saida


def conferir_as_copias(raiz: Path) -> list[str]:
    """A Camada 3 só sela com a rodada das candidatas fechada (23/12): trabalho numa cópia, ou num ramo guardado, é FALTA. Quem sabe o que já
    entrou é a esteira (ela compara o conteúdo, não o histórico): a conferência pergunta a ela, que só olha."""
    aqui = Path(__file__).resolve().parent
    esteira = next((c for c in (aqui / "esteira.py", aqui.parent / "esteira" / "esteira.py") if c.is_file()), None)
    if esteira is None:
        return ["FALTA: a esteira do Delta-11 não está instalada neste produto: não deu para conferir as cópias de candidata."]
    try:
        feito = subprocess.run([sys.executable, "-I", "-B", str(esteira), "--copias-por-fechar"], cwd=raiz, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError, ValueError) as erro:
        return [f"FALTA: a conferência das cópias de candidata não rodou ({type(erro).__name__}: {' '.join(str(erro).split())[:200]})."]
    linhas = [l for l in feito.stdout.splitlines() if l.startswith(("OK: ", "FALTA: ", "INFORMA: "))]
    if feito.returncode != 0 and not any(l.startswith("FALTA: ") for l in linhas):
        motivo = [l.strip() for l in (feito.stderr or feito.stdout or "").splitlines() if l.strip()]
        linhas.append(f"FALTA: a conferência das cópias de candidata não terminou ({motivo[-1][:200] if motivo else 'a esteira não disse o motivo'}).")
    return linhas or ["FALTA: a conferência das cópias de candidata não disse nada."]


def conferir(raiz: Path, quadro: str) -> list[str]:
    saida: list[str] = []
    pasta = raiz / ".delta-11" / "quadro" / quadro
    if not re.fullmatch(r"(camada-[1-7]|pedido-[a-z0-9-]+)(-r\d+)?", quadro) or not pasta.is_dir():
        return [f"FALTA: o quadro {quadro} não existe em .delta-11/quadro/."]
    abertura_arquivo = pasta / "abertura.md"
    abertura = abertura_arquivo.read_text(encoding="utf-8", errors="replace") if abertura_arquivo.is_file() else ""
    saida.append("OK: a abertura existe." if abertura else "FALTA: a abertura da camada.")
    porte = tamanho(abertura)
    saida.append(f"INFORMA: tamanho na abertura: {porte or 'não achei'}.")

    regras = raiz / ".delta-11" / "regras"
    textos = sorted(regras.glob("*.md")) if regras.is_dir() else []
    if textos:
        total = sum(palavras(t.read_text(encoding="utf-8", errors="replace")) for t in textos)
        limite = limite_das_regras(raiz) if porte == "pequeno" else None
        if limite is None:
            saida.append(f"INFORMA: regras do produto com {total} palavras.")
        else:
            saida.append(f"{'OK' if total <= limite else 'FALTA'}: regras do produto com {total} palavras (limite do pequeno: {limite}).")

    enderecos = regras / "enderecos.txt"
    if enderecos.is_file():
        linhas = [l.split() for l in enderecos.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        vazias = [f"{l[0]} {l[1]}" for l in linhas if len(l) >= 2 and not (raiz / l[1]).exists()]
        saida.append(f"INFORMA: {len(linhas)} territórios declarados em enderecos.txt"
                     + (f"; ainda sem arquivo: {', '.join(vazias)}." if vazias else "; todos com arquivo."))
    elif quadro.startswith("camada-") and quadro[7:8] not in ("1",):
        saida.append("FALTA: .delta-11/regras/enderecos.txt (os territórios do time).")

    relatos = relatos_da_camada(raiz, aberta_em(raiz, quadro), aberta_em(raiz, proxima(quadro)) if proxima(quadro) else "")
    entrou = [r for r in relatos if re.search(r"^ENTROU", r.read_text(encoding="utf-8", errors="replace"), re.M)]
    recusou = [r for r in relatos if re.search(r"^RECUSOU", r.read_text(encoding="utf-8", errors="replace"), re.M)]
    saida.append(f"INFORMA: esteira nesta camada: {len(entrou)} ENTROU, {len(recusou)} RECUSOU "
                 "(toda entrada passou pela aprovação do Inspetor: a esteira só aceita assim).")
    vermelho = [r for r in recusou if re.search(r"RECUSOU: teste vermelho", r.read_text(encoding="utf-8", errors="replace"))]
    if quadro.startswith("camada-2"):
        saida.append(f"OK: a esteira recusou o teste vermelho plantado ({vermelho[0].name})." if vermelho
                     else "FALTA: nenhum relato desta camada mostra a esteira recusando o teste vermelho plantado.")

    sujos = [l[3:] for l in git(raiz, "status", "--porcelain", "--untracked-files=all").splitlines()
             if l[3:] and not l[3:].startswith(DE_FORA_DO_PRODUTO)]
    # Uma camada reaberta (`camada-2-r2`) com uma camada de cima ainda aberta, parada: o que está na pasta sem entrar é, em geral, o trabalho
    # pausado da de cima, não da reaberta (08/12: a 2 reaberta foi acusada pelas entregas pausadas da 5). Vira INFORMA, com o nome dela.
    reaberta = re.fullmatch(r"camada-([1-7])-r\d+", quadro)
    de_cima = [nome for numero, nomes in camadas_do_quadro(raiz).items() if reaberta and numero > int(reaberta.group(1)) for nome in nomes
               if not re.search(r"SELAD", (raiz / ".delta-11" / "quadro" / nome / "selo.md").read_text(encoding="utf-8", errors="replace")
                                if (raiz / ".delta-11" / "quadro" / nome / "selo.md").is_file() else "")]
    if sujos and de_cima:
        saida.append(f"INFORMA: na pasta, sem entrar pela esteira, {', '.join(sujos[:8])}: com {', '.join(de_cima)} ainda aberta, é trabalho dela "
                     "parado; não conta para esta camada reaberta.")
    else:
        saida.append(f"FALTA: produto na pasta sem entrar pela esteira: {', '.join(sujos[:8])}." if sujos
                     else "OK: nada do produto ficou na pasta sem entrar pela esteira.")

    if quadro.startswith("camada-3"):
        saida.extend(conferir_as_copias(raiz))

    tabela = pasta / "quadro.md"
    if tabela.is_file():
        abertas = [l for l in tabela.read_text(encoding="utf-8", errors="replace").splitlines()
                   if l.startswith("|") and re.search(r"\|\s*trabalhando\s*\|?\s*$", l)
                   and not re.search(r"linhas/selador-\d+\.md|^\|\s*\W*selo\b", l, re.IGNORECASE)]  # o próprio selo, que roda esta conferência (08/12)
        saida.append(f"FALTA: {len(abertas)} linha(s) do quadro ainda trabalhando." if abertas else "OK: nenhuma linha do quadro trabalhando.")

    saida.extend(gargalo_e_retrabalho(pasta, relatos))

    estado = raiz / ".delta-11" / "estado" / f"{quadro.split('-r')[0]}.md"
    if estado.is_file():
        texto_do_estado = estado.read_text(encoding="utf-8", errors="replace")
        saida.append(f"INFORMA: arquivo de estado com {palavras(texto_do_estado)} palavras.")
        saida.extend(conferir_o_estado(texto_do_estado, relatos))
    saida.extend(comparar_o_peso(raiz, quadro))
    saida.extend(conferir_tamanhos_e_sem_depois(raiz, pasta, estado))
    saida.extend(conferir_a_experiencia(raiz, quadro))
    if re.match(r"camada-[2-7]", quadro):  # da Camada 2 em diante, onde as bibliotecas já foram escolhidas
        saida.extend(conferir_as_pecas_do_visual(raiz))
    return saida


def ler_os_valores(raiz: Path) -> dict:
    arquivo = raiz / ".delta-11" / "motor" / "valores.json"
    try:
        import json
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def conferir_tamanhos_e_sem_depois(raiz: Path, pasta: Path, estado: Path) -> list[str]:
    """As leis Tamanhos e Sem depois, por programa: a Luz, as regras do produto e cada brief dentro do limite de
    valores.md; nenhuma palavra proibida no arquivo de estado, no quadro, nas linhas nem no selo. O único jeito de deixar algo de fora
    é o "decidido não fazer"."""
    dados = ler_os_valores(raiz)
    valores, proibidas = dados.get("valores", {}), dados.get("palavras_proibidas", [])
    if not valores:
        return ["INFORMA: sem .delta-11/motor/valores.json (rode o instalador com --atualizar): os tamanhos e o \"sem depois\" não foram conferidos."]
    por_pagina = valores.get("palavras_por_pagina", [500])[0]
    saida = []
    def limite(nome: str) -> int:
        numero, unidade = valores.get(nome, [0, ""])
        return numero * por_pagina if unidade.startswith("pág") else numero  # "páginas" vira palavras; "palavras" fica como está
    luz = raiz / ".delta-11" / "luz.md"
    if luz.is_file() and limite("luz_max"):
        total = palavras(luz.read_text(encoding="utf-8", errors="replace"))
        saida.append(f"{'OK' if total <= limite('luz_max') else 'FALTA'}: a Luz com {total} palavras (limite `luz_max`: {limite('luz_max')}).")
    regras = raiz / ".delta-11" / "regras"
    abertura = pasta / "abertura.md"
    porte = tamanho(abertura.read_text(encoding="utf-8", errors="replace")) if abertura.is_file() else ""
    partes = sorted(regras.glob("*.md")) if regras.is_dir() else []
    if partes and porte == "grande" and limite("brief_max"):  # modelo do tamanho: no grande, até `brief_max` por parte do desenho (relato do Linux, 22/12)
        for parte in partes:
            total = palavras(parte.read_text(encoding="utf-8", errors="replace"))
            saida.append(f"{'OK' if total <= limite('brief_max') else 'FALTA'}: a parte {parte.name} das regras do produto grande com {total} palavras "
                         f"(limite `brief_max` por parte: {limite('brief_max')}).")
    elif partes and porte == "medio" and limite("brief_max"):  # no médio, até `brief_max` no todo
        total = sum(palavras(t.read_text(encoding="utf-8", errors="replace")) for t in partes)
        saida.append(f"{'OK' if total <= limite('brief_max') else 'FALTA'}: as regras do produto médio com {total} palavras (limite `brief_max`: {limite('brief_max')}).")
    elif partes and limite("regras_produto_max"):  # no pequeno (que também tem o `regras_pequeno_max`, conferido acima) e sem tamanho na abertura
        total = sum(palavras(t.read_text(encoding="utf-8", errors="replace")) for t in partes)
        saida.append(f"{'OK' if total <= limite('regras_produto_max') else 'FALTA'}: as regras do produto com {total} palavras (limite `regras_produto_max`: {limite('regras_produto_max')}).")
    licoes = raiz / ".delta-11" / "licoes.md"
    if licoes.is_file() and limite("licoes_max"):  # o curador do produto (19/12): o Documentador apaga a lição velha e mantém o caderno curto
        # INFORMA, não FALTA: o Documentador escreve as lições depois do selo; o caderno grande não é um dos seis casos que bloqueiam o selo
        total = palavras(licoes.read_text(encoding="utf-8", errors="replace"))
        saida.append(f"{'OK' if total <= limite('licoes_max') else 'INFORMA'}: as lições do produto com {total} palavras (limite `licoes_max`: "
                     f"{limite('licoes_max')}{'' if total <= limite('licoes_max') else '; o Documentador apaga as velhas e junta as parecidas'}).")
    grandes = [b.name for b in sorted((pasta / "briefs").glob("*.md"))
               if limite("brief_max") and palavras(b.read_text(encoding="utf-8", errors="replace")) > limite("brief_max")] if (pasta / "briefs").is_dir() else []
    if grandes:
        saida.append(f"FALTA: brief acima de `brief_max` ({limite('brief_max')} palavras): {', '.join(grandes)}.")
    textos = [*(pasta.rglob("*.md") if pasta.is_dir() else []), *([estado] if estado.is_file() else [])]
    achadas = []
    for texto in textos:
        minusculo = texto.read_text(encoding="utf-8", errors="replace").lower()
        for palavra in proibidas:
            if re.search(rf"\b{re.escape(palavra.lower())}s?\b", minusculo):
                achadas.append(f"'{palavra}' em {texto.relative_to(raiz).as_posix()}")
    # INFORMA, não FALTA: a palavra solta não é um dos seis casos que bloqueiam o selo; o CRONOS a troca pelo decidido não fazer ou a tira.
    saida.append(f"INFORMA: palavra de deixar para depois (a saída é o decidido não fazer; o CRONOS decide): {'; '.join(achadas[:8])}." if achadas
                 else "OK: nenhuma palavra de deixar para depois no quadro, nas linhas, no selo nem no arquivo de estado.")
    return saida


TIPOS_COM_TELA = re.compile(r"\bsite\b|aplicativo|\bapp\b|programa de computador|extens[aã]o de navegador", re.IGNORECASE)
COMECO_DE_ITEM = re.compile(r"\s*(?:#+\s*|[-*]\s*)?(?:\*\*)?\d+\s*[.)]")


def produto_com_tela(luz: str) -> bool | None:
    """Pelo tipo escrito no item 6 da Luz ("O tipo e o prazo": site, aplicativo, app, programa de computador, extensão de navegador);
    None quando a Luz não diz o tipo. O item é achado pelo nome dele, e o tipo pode estar na mesma linha ou nas de baixo, até o item
    seguinte (08/12: uma Luz com o título "## 6. O tipo e o prazo" e o tipo na linha de baixo fazia a conferência pular as telas, e uma
    outra lista da Luz com um "6." era tomada pelo item 6)."""
    linhas = luz.splitlines()
    for i, linha in enumerate(linhas):
        if re.search(r"o tipo e o prazo", linha, re.IGNORECASE) or (COMECO_DE_ITEM.match(linha) and re.match(r"\W*6\W", linha.lstrip("#*- "))
                                                                     and re.search(r"\btipo\b", linha, re.IGNORECASE)):
            bloco = [linha]
            for seguinte in linhas[i + 1:]:
                if seguinte.lstrip().startswith("#") or (COMECO_DE_ITEM.match(seguinte) and not seguinte.startswith((" ", "\t"))):
                    break
                bloco.append(seguinte)
            return bool(TIPOS_COM_TELA.search("\n".join(bloco)))
    return None


# Todo o visual pelas bibliotecas (15/12, palavras do dono: "definidas as bibliotecas, principalmente as de design, todas as partes do
# produto usam essas bibliotecas"). A peça crua do navegador aparece com o desenho do sistema (a caixa de seleção meio transparente do
# Mac, o calendário de cada sistema) e destoa da tela. Cada uma tem a peça da base que a substitui, em `src/components/`.
SUBSTITUTA = {
    "select": "`Selecao`", "datalist": "`Selecao`", "dialog": "`Janela` (o Dialog do Radix)",
    "checkbox": "`CaixaDeMarcar`", "radio": "`EscolhaUnica`", "range": "o `Slider` do Radix",
    "date": "`Data`", "datetime-local": "`Data`", "time": "`Data`", "month": "`Data`", "week": "`Data`",
    "color": "uma peça montada com a biblioteca escolhida", "file": "`Arquivo`",
    "alert": "`AvisoFlutuante` ou `Janela`", "confirm": "`Janela` (a pergunta de confirmação)", "prompt": "`Janela` com um `Campo`",
}
# Em minúsculas de propósito: no JSX, `<Dialog.Root>` ou `<Select.Trigger>` (maiúscula) é a peça da biblioteca, e `<dialog>` ou
# `<select>` (minúscula) é a peça crua do navegador.
MARCA_CRUA = re.compile(r"<(select|datalist|dialog)\b")
MARCA_DE_ENTRADA = re.compile(r"<input\b(?:=>|[^>])*>")  # a seta `=>` de uma função dentro da marca não a fecha
TIPO_CRU = re.compile(r"\btype[\"']?\s*[:=]\s*\{?\s*[\"'`](checkbox|radio|date|datetime-local|time|month|week|range|color|file)[\"'`]", re.IGNORECASE)
# A issue #18: a peça crua criada por função (`h('select')`, `createElement('dialog')`, `jsx('input', { type: 'checkbox' })`), não só pela
# marca escrita. `h` e `jsx` soltos (não `algo.h(`); `createElement` com qualquer dono (`React.`, `document.`, `this.$`).
FUNCAO_CRUA = re.compile(r"(?:(?<![\w$.])(?:h|_?jsxs?|_?jsxDEV)|(?<![\w$])(?:[\w$]+\.)*\$?createElement)\s*\(\s*[\"'`](select|datalist|dialog|input)[\"'`]")
# O campo auxiliar escondido de verdade (o de arquivo que a peça `Arquivo` aciona): `hidden` (o atributo, a classe ou `hidden: true`),
# `sr-only`, `visually-hidden` ou `display: none`. `aria-hidden` só tira do leitor de tela e `overflow-hidden` não esconde o campo: não valem.
ESCONDIDO = re.compile(r"(?<![\w-])hidden(?![\w-])(?![\"']?\s*[:=]\s*\{?\s*false)|(?<![\w-])(?:sr-only|visually-hidden)(?![\w-])"
                       r"|display[\"']?\s*[:=]\s*[\"']?none", re.IGNORECASE)


# O tipo posto depois, na peça já criada (`campo.type = 'checkbox'`, `campo.setAttribute('type', 'date')`): a forma do DOM sem framework.
TIPO_POSTO_DEPOIS = re.compile(r"\.type\s*=\s*[\"'`](checkbox|radio|date|datetime-local|time|month|week|range|color|file)[\"'`]"
                               r"|setAttribute\(\s*[\"']type[\"']\s*,\s*[\"'`](checkbox|radio|date|datetime-local|time|month|week|range|color|file)[\"'`]",
                               re.IGNORECASE)


def _argumentos(texto: str, inicio: int) -> str:
    """O texto dos argumentos de uma chamada, de `inicio` (logo depois do nome da marca) até o `)` que a fecha."""
    profundidade, fim = 0, min(len(texto), inicio + 3000)
    for i in range(inicio, fim):
        if texto[i] in "([{":
            profundidade += 1
        elif texto[i] in ")]}":
            if profundidade == 0:
                return texto[inicio:i]
            profundidade -= 1
    return texto[inicio:fim]
JANELA_DO_NAVEGADOR = re.compile(r"(?<![\w.$])(?:window\.)?(alert|confirm|prompt)\s*\(")
ARQUIVOS_DE_TELA = (".tsx", ".jsx", ".ts", ".js", ".vue", ".svelte", ".html")
BARRA_DE_ROLAGEM = re.compile(r"scrollbar-color|::-webkit-scrollbar")


def _em_comentario(texto: str, inicio: int) -> bool:
    """Se o achado está num comentário (`//`, `/*`, `*`, `{/*`, `<!--`): o comentário que explica a regra não é peça crua."""
    linha = texto[texto.rfind("\n", 0, inicio) + 1:inicio].lstrip()
    return linha.startswith(("//", "/*", "*", "{/*", "<!--")) or bool(re.search(r"(?<![:\w])//", linha))


ANTES_DE_UM_TEXTO = re.compile(r"(?:^|[=(,:\[{?|&+!;]|=>|\b(?:return|case|of|in|from|import|typeof|throw|default|await))\s*$")
DEPOIS_DE_UM_TEXTO = re.compile(r"\s*(?:$|[,;:)\]}?+.&|=!<>/]|(?:as|satisfies|in|instanceof)\b)")


def _em_texto(texto: str, inicio: int) -> bool:
    """Se o achado está dentro de um texto entre aspas do TypeScript ou do JavaScript (24/12: a prova que manda `"javascript:alert(1)"` como
    entrada maliciosa contava como janela do navegador). Só olha a linha do achado, e só aceita como texto as aspas que abrem e fecham onde um
    texto cabe: o apóstrofo de uma frase da tela e as aspas de uma expressão regular não escondem uma chamada de verdade. Na dúvida, conta."""
    comeco = texto.rfind("\n", 0, inicio) + 1
    fim = texto.find("\n", inicio)
    linha, alvo = texto[comeco:fim if fim >= 0 else len(texto)], inicio - comeco
    i = 0
    while i < alvo:
        if linha[i] in "\"'`" and ANTES_DE_UM_TEXTO.search(("x" if i > 40 else "") + linha[max(0, i - 40):i]):  # 40 letras bastam: a linha pode ser enorme
            fecha = i + 1
            while fecha < len(linha) and linha[fecha] != linha[i]:
                fecha += 2 if linha[fecha] == "\\" else 1
            if fecha < len(linha) and DEPOIS_DE_UM_TEXTO.match(linha, fecha + 1):
                if fecha > alvo:
                    return not (linha[i] == "`" and "${" in linha[i:alvo])  # dentro de `${...}` é código, não texto
                i = fecha
        i += 1
    return False


# Pastas que guardam história e não o aplicativo (a issue #17: uma página de evidência arquivada em `uploads/` dava FALTA e induzia a
# editar um documento original para aprovar a interface).
PASTAS_DE_HISTORIA = {"node_modules", "tests", "test", "e2e", "__tests__", "dist", "build", "coverage", "uploads", "upload", "evidencias",
                      "evidencia", "evidence", "evidences", "arquivo-morto", "archive", "archived", "arquivados", "historico", "historicos",
                      "backup", "backups"}


def _arquivo_do_produto(caminho: str) -> bool:
    baixo = caminho.lower()
    partes = baixo.split("/")
    return (not baixo.startswith(DE_FORA_DO_PRODUTO) and not PASTAS_DE_HISTORIA & set(partes[:-1])
            and not re.search(r"\.(spec|test|stories)\.[a-z]+$", baixo))


def paginas_servidas(raiz: Path, arquivos: list[str]) -> set[str]:
    """As páginas `.html` que o aplicativo serve: a de entrada e as que ela alcança por link, mais as que o código ou a configuração citam
    pelo caminho (o `vite.config` de várias páginas, um roteador), e as que essas alcançam. Uma página solta fora disso, mesmo na mesma
    pasta de uma servida, é cópia histórica (a issue #17)."""
    paginas = {c for c in arquivos if c.lower().endswith((".html", ".htm"))}
    if not paginas:
        return set()
    codigo = ""
    for c in arquivos:
        if c.lower().endswith(CODIGO + (".json", ".vue", ".svelte")) and not c.lower().endswith((".html", ".htm")):
            try:
                codigo += (raiz / c).read_text(encoding="utf-8", errors="replace")[:200_000] + "\n"
            except OSError:
                continue
    entradas = entradas_da_tela(raiz) + sorted(c for c in paginas if re.search(r"(?<![\w./-])\.?/?" + re.escape(c) + r"(?![\w-])", codigo))
    textos, _ = tela_carregada(raiz, entradas)
    return {c.relative_to(raiz).as_posix() for c in textos if c.suffix.lower() in (".html", ".htm")} & paginas


def conferir_as_pecas_do_visual(raiz: Path) -> list[str]:
    """No produto com tela: nenhuma peça crua do navegador no código do produto (cada achado com o arquivo e a linha, e a peça da base
    que a substitui) e a barra de rolagem com o estilo do produto em algum CSS. O campo de arquivo escondido (`hidden` ou `sr-only`),
    que a peça `Arquivo` aciona, é o único cru permitido. A peça criada por função (`h('select')`, `createElement('dialog')`, o
    `type` posto depois) conta como a escrita (a issue #18); escondido é `hidden`, `sr-only`, `visually-hidden` ou `display: none`. Produto de terminal, ou Luz sem o tipo, não confere nada aqui."""
    luz = raiz / ".delta-11" / "luz.md"
    if not luz.is_file() or not produto_com_tela(luz.read_text(encoding="utf-8", errors="replace")):
        return []
    arquivos = [c for c in git(raiz, "ls-files", "-z").split("\0") if c and _arquivo_do_produto(c)]
    servidas = paginas_servidas(raiz, arquivos)
    achados, tem_barra = [], False
    for caminho in arquivos:
        baixo = caminho.lower()
        if not baixo.endswith(ARQUIVOS_DE_TELA + (".css", ".scss", ".sass", ".less")):
            continue
        if baixo.endswith((".html", ".htm")) and caminho not in servidas:
            continue
        try:
            texto = (raiz / caminho).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if BARRA_DE_ROLAGEM.search(texto):
            tem_barra = True
        if not baixo.endswith(ARQUIVOS_DE_TELA):
            continue
        pecas = [(m.start(), m.group(1).lower(), f"<{m.group(1).lower()}") for m in MARCA_CRUA.finditer(texto)]
        entradas = [(m.start(), m.group(0), "<input") for m in MARCA_DE_ENTRADA.finditer(texto)]
        for m in FUNCAO_CRUA.finditer(texto):
            marca = m.group(1).lower()
            if marca == "input":
                entradas.append((m.start(), _argumentos(texto, m.end()), "input"))
            else:
                pecas.append((m.start(), marca, f"{m.group(0).split('(')[0].strip()}('{marca}')"))
        if any(m.group(1).lower() == "input" for m in FUNCAO_CRUA.finditer(texto)):  # só no arquivo que cria o campo por função
            entradas += [(m.start(), m.group(0) + texto[m.end():m.end() + 400], "posto") for m in TIPO_POSTO_DEPOIS.finditer(texto)]
        for inicio, corpo, forma in entradas:
            tipo = TIPO_CRU.search(corpo)
            if tipo and not (tipo.group(1).lower() == "file" and ESCONDIDO.search(corpo)):
                cru = tipo.group(1).lower()
                pecas.append((inicio, cru, f'<input type="{cru}"' if forma == "<input" else f"input de type '{cru}' criado por função"))
        if baixo.endswith((".tsx", ".jsx", ".vue", ".svelte", ".html")) or "/src/" in f"/{baixo}":
            pecas += [(m.start(), m.group(1), f"{m.group(1)}(") for m in JANELA_DO_NAVEGADOR.finditer(texto)
                      if not re.search(r"(function|const|let|var)\s+$", texto[max(0, m.start() - 20):m.start()])
                      and not (baixo.endswith((".ts", ".tsx", ".js", ".jsx")) and _em_texto(texto, m.start()))]
        for inicio, nome, mostrado in sorted(pecas):
            if not _em_comentario(texto, inicio):
                achados.append(f"{caminho}:{texto.count(chr(10), 0, inicio) + 1} (`{mostrado}`): use {SUBSTITUTA[nome]} de src/components/")
    saida = []
    if achados:
        saida.append(f"FALTA: peça crua do navegador no produto ({len(achados)}, a lista inteira): " + "; ".join(achados)
                     + ". Definidas as bibliotecas, todas as partes do produto usam essas bibliotecas: a peça que a base não tem se monta "
                       "com a biblioteca escolhida, em src/components/, no estilo do produto.")
    else:
        saida.append("OK: nenhuma peça crua do navegador no produto (todo o visual pelas peças da biblioteca).")
    saida.append("OK: a barra de rolagem tem o estilo do produto." if tem_barra else
                 "FALTA: a barra de rolagem com o desenho do sistema: nenhum CSS do produto tem `scrollbar-color` ou `::-webkit-scrollbar` "
                 "(a base traz as duas em src/aparencia/tema.css).")
    return saida


def dizer_regra_nova(nivel: str, texto: str) -> str:
    return f"{nivel}: {texto}"


# As camadas que já passaram, pelas regras de agora (05/12). Um projeto que veio de uma versão anterior do Delta-11 (o v6, um v7 antigo)
# ou que pulou uma camada pode estar adiante sem o fruto de uma camada de antes, como os protótipos da Camada 1. A conferência olha cada
# camada abaixo da mais alta do quadro: ela existe, e o fruto dela (a Luz com a cara do produto e as direções, na 1; as tarefas e o fluxo,
# na 2; e, desde 15/12, nenhuma peça crua do navegador, porque a 2 escolhe as bibliotecas) não tem falta. O aviso de abertura leva a lista ao ATLAS, que conta ao dono e reabre a primeira; a esteira só aceita entrega
# nessa camada até ela não dever mais.
ONDE_ESTA_A_REGRA = {
    1: "`.delta-11/motor/modelos/luz-do-produto.md` (Amostras) e `.delta-11/motor/modelos/experiencia-do-produto.md` (As direções)",
    2: "`.delta-11/motor/modelos/experiencia-do-produto.md` (tarefas.md e o fluxo) e `.delta-11/motor/modelos/design-de-interface.md` "
       "(todo o visual pelas peças da biblioteca)",
}


def camadas_do_quadro(raiz: Path) -> dict[int, list[str]]:
    """Cada número de camada que existe no quadro, com as pastas dela (a original e as reabertas, `camada-1-r1`), em ordem."""
    quadro = raiz / ".delta-11" / "quadro"
    achadas: dict[int, list[str]] = {}
    for nome in sorted(os.listdir(quadro)) if quadro.is_dir() else []:
        achado = re.fullmatch(r"camada-([1-7])(?:-r(\d+))?", nome)
        pasta = quadro / nome
        if achado and pasta.is_dir() and ((pasta / "abertura.md").is_file() or (pasta / "quadro.md").is_file()):
            achadas.setdefault(int(achado.group(1)), []).append(nome)
    for numero in achadas:
        achadas[numero].sort(key=lambda n: int(n.split("-r")[1]) if "-r" in n else 0)
    return achadas


def camadas_que_devem(raiz: Path) -> list[tuple[int, list[str]]]:
    """[(número, o que falta)] das camadas abaixo da mais alta do quadro que, pelas regras de agora, não existem ou devem o fruto."""
    achadas = camadas_do_quadro(raiz)
    if not achadas:
        return []
    devendo = []
    for numero in range(1, max(achadas)):
        if numero not in achadas:
            devendo.append((numero, [f"a Camada {numero} nunca foi feita nesta versão do Delta-11 (o projeto veio de uma versão anterior ou pulou a camada)"]))
            continue
        conferido = conferir_a_experiencia(raiz, achadas[numero][-1]) if numero in (1, 2) else []
        if numero == 2:  # 15/12: a Camada 2 escolhe as bibliotecas; o produto que passou dela com peça crua a deve
            conferido += conferir_as_pecas_do_visual(raiz)
        faltas = [l.removeprefix("FALTA: ") for l in conferido if l.startswith("FALTA")]
        if faltas:
            devendo.append((numero, faltas))
    return devendo


def dizer_o_que_devem(devendo: list[tuple[int, list[str]]]) -> str:
    """O texto para o ATLAS (o aviso de abertura) e para a recusa da esteira: cada camada, o que falta e onde está a regra."""
    partes = []
    for numero, faltas in devendo:
        regra = f" A regra: {ONDE_ESTA_A_REGRA[numero]}." if numero in ONDE_ESTA_A_REGRA else " A regra: `.delta-11/motor/modelos/camadas.md`."
        partes.append(f"Camada {numero}: " + "; ".join(f.rstrip(". ") for f in faltas[:4]) + "." + regra)
    return " ".join(partes)


def versao_do_codigo(raiz: Path, arvore: str) -> str:
    """A versão do código de um commit ou árvore, sem contar `.delta-11/` (o registro do time não muda a versão). A esteira grava a
    mesma conta ao lado das fotos (`esteira.py`, `versao_do_codigo`): as duas têm de ficar iguais."""
    import hashlib
    feito = subprocess.run(["git", "-C", str(raiz), "ls-tree", "-r", "-z", "--full-tree", arvore], capture_output=True)
    if feito.returncode != 0:
        return ""
    linhas = [l for l in feito.stdout.split(b"\0") if l and not l.split(b"\t", 1)[-1].startswith(b".delta-11/")]
    return hashlib.sha1(b"\n".join(linhas)).hexdigest()


def ultimo_que_entrou(raiz: Path) -> str:
    return git(raiz, "log", "-1", "--format=%H", "-F", "--grep", "Esteira: entrou").strip()


LINHA_DO_FLUXO = re.compile(r"^\s*(?:[-*]\s*)?`([\w-]+)`\s*[—–-]+\s*\"([^\"]+)\"\s*→\s*(?:`([\w-]+)`|fora:\s*(\S.*?))\s*\.?\s*$")
LINHA_DA_TAREFA = re.compile(r"^\s*[-*]\s*(.+?):\s*de\s+`([\w-]+)`\s+at[ée]\s+`([\w-]+)`.*?(\d+)\s+cliques?\b", re.IGNORECASE)


def ler_o_fluxo(texto: str) -> tuple[list[tuple[str, str, str]], list[str]]:
    """As ligações de `fluxo.md`: (tela, texto do botão, tela de destino ou `fora:<onde>`), e as linhas que começam como ligação e
    fogem do formato fixo (`` `tela` — "texto do botão" → `tela-destino` ``, ou `→ fora: <onde>`)."""
    ligacoes, tortas = [], []
    for linha in texto.splitlines():
        m = LINHA_DO_FLUXO.match(linha)
        if m:
            ligacoes.append((m.group(1), m.group(2), m.group(3) or "fora:" + m.group(4).strip()))
        elif re.match(r"^\s*(?:[-*]\s*)?`[\w-]+`\s*[—–-]", linha):
            tortas.append(linha.strip()[:80])
    return ligacoes, tortas


def ler_as_tarefas(texto: str) -> tuple[list[tuple[str, str, str, int]], list[str]]:
    """As tarefas de `tarefas.md`, uma por item de lista: (tarefa, tela de começo, tela de chegada, cliques máximos), e os itens sem
    esse formato (`- <tarefa>: de `tela` até `tela`, no máximo <N> cliques.`)."""
    tarefas, tortas = [], []
    for linha in texto.splitlines():
        if not re.match(r"^\s*[-*]\s+\S", linha):
            continue
        m = LINHA_DA_TAREFA.match(linha)
        if m:
            tarefas.append((m.group(1).strip(), m.group(2), m.group(3), int(m.group(4))))
        else:
            tortas.append(linha.strip()[:80])
    return tarefas, tortas


# A marca no HTML ou no JSX (`data-tela="x"`, `data-tela={'x'}`) e nas propriedades de um elemento montado por função (`{ 'data-tela': 'x' }`,
# o jeito do `createElement`/`h`): 08/12, um produto marcado do segundo jeito tinha 7 telas acusadas sem marca, com as fotos tiradas por ela.
MARCA_DA_TELA = re.compile(r"data-tela[\"']?\s*[=:]\s*\{?\s*[\"'`]([\w-]+)[\"'`]")
CODIGO_DE_TELA = {".tsx", ".ts", ".jsx", ".js", ".html", ".vue", ".svelte"}


def telas_marcadas(pasta: Path) -> set[str]:
    """Os nomes das telas marcadas com `data-tela` no código de uma pasta (a marca que o teste das telas procura)."""
    if not pasta.is_dir():
        return set()
    return {nome for arquivo in pasta.rglob("*") if arquivo.suffix in CODIGO_DE_TELA and "node_modules" not in arquivo.parts
            for nome in MARCA_DA_TELA.findall(arquivo.read_text(encoding="utf-8", errors="replace"))}


def direcao_escolhida(raiz: Path, texto_da_luz: str) -> Path | None:
    """A pasta da direção que a Luz cita (item 11), se existe: `.delta-11/luz/amostras/<direção>/`."""
    for citada in re.findall(r"luz/amostras/([\w.-]+)", texto_da_luz):
        pasta = raiz / ".delta-11" / "luz" / "amostras" / citada
        if pasta.is_dir():
            return pasta
    return None


def ler_o_telas_json(raiz: Path) -> dict | None:
    try:
        import json
        dados = json.loads((raiz / "tests" / "telas.json").read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else None
    except (OSError, ValueError):
        return None


def cara_trazida_pelo_dono(raiz: Path, texto_da_luz: str) -> str:
    """O dono chegou com o visual decidido (12/12): a Luz diz onde está o material dele (`Cara trazida pelo dono: <caminho>`: um arquivo ou
    uma pasta com arquivo dentro de `referencias/`, onde o dono solta o que traz) e o que ele disse ao ver a amostra montada (`Confirmada pelo
    dono: "<palavras dele>"`). Os dois juntos: uma direção basta. Devolve o caminho, ou vazio. Não vale a pasta das amostras, que é o time
    quem monta (a exceção viraria um jeito de pular os protótipos), nem `referencias/` inteira (o instalador põe um arquivo nela), nem um
    caminho que sai dela com `..`."""
    trazida = re.search(r"^[\W_]*cara trazida pelo dono[\s*_]*:[\s*_]*`?([^`\n]+?)`?\s*$", texto_da_luz, re.I | re.M)
    confirmada = re.search(r"^[\W_]*confirmada pelo dono[\s*_]*:[\s*_]*[\"“]([^\"”\n<]*)[\"”]", texto_da_luz, re.I | re.M)
    if not (trazida and confirmada) or len(re.sub(r"\W", "", confirmada.group(1))) < 3:
        return ""
    caminho = trazida.group(1).strip()
    partes = [p for p in caminho.replace("\\", "/").removeprefix("./").split("/") if p]
    if len(partes) < 2 or partes[0] != "referencias" or ".." in partes or partes[1:] == ["COMO-USAR.md"]:
        return ""
    alvo = raiz.joinpath(*partes)
    if not alvo.exists() or (alvo.is_dir() and not any(a.is_file() for a in alvo.rglob("*"))):
        return ""
    return caminho


# As fontes e a logomarca, pelo fruto (13/12): uma direção que cita uma fonte sem carregá-la (tirou o link das fontes "para abrir sem
# internet") aparece com a fonte reserva do navegador, e a cara quebra sem ninguém dizer; no produto que já existe, a direção que larga
# as fontes dele ou a logomarca já não é o produto dele. Confere-se o que a tela carrega de fato, a partir da primeira página. A regra:
# `.delta-11/motor/modelos/design-de-interface.md`.
FONTES_DO_SISTEMA = {
    "serif", "sansserif", "monospace", "cursive", "fantasy", "systemui", "uisansserif", "uiserif", "uimonospace", "uirounded", "emoji",
    "math", "fangsong", "inherit", "initial", "unset", "revert", "revertlayer", "applesystem", "blinkmacsystemfont", "segoeui",
    "segoeuiemoji", "segoeuisymbol", "applecoloremoji", "notocoloremoji", "arial", "arialblack", "helvetica", "helveticaneue", "times",
    "timesnewroman", "georgia", "courier", "couriernew", "verdana", "tahoma", "trebuchetms", "menlo", "monaco", "consolas", "sfmono",
    "sfmonoregular", "liberationmono", "lucidagrande", "lucidaconsole", "ubuntu", "cantarell", "oxygen", "notosans", "droidsans", "impact",
}
ESTILO = (".css", ".scss", ".sass", ".less", ".html", ".htm", ".vue", ".svelte")
CODIGO = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts")
IMAGEM = (".svg", ".png", ".webp", ".jpg", ".jpeg", ".gif", ".avif", ".ico")
LOCAL = r"(?!https?:|//|data:|#|mailto:|tel:|javascript:)"


def _nome_da_fonte(nome: str) -> str:
    return re.sub(r"[^a-z0-9]", "", nome.lower())


def _achar(pasta: Path, de: Path, endereco: str, raizes: tuple[Path, ...] = ()) -> Path | None:
    """O arquivo que um endereço local da tela aponta: relativo a quem aponta, ou à raiz (à `public/` e à pasta das páginas de entrada,
    em `raizes`) quando começa por `/`; nos programas, também sem a extensão e como pasta com `index`; `@/` é `src/`."""
    endereco = unquote(endereco.split("?")[0].split("#")[0]).strip()
    if not endereco:
        return None
    if endereco.startswith("@/"):
        bases = [pasta / "src" / endereco[2:]]
    elif endereco.startswith("/"):
        bases = [r / endereco.lstrip("/") for r in dict.fromkeys((pasta, pasta / "public", *raizes))]
    elif endereco.startswith("."):
        bases = [de.parent / endereco]
    else:
        bases = [de.parent / endereco] if de.suffix in ESTILO else []  # num programa, o nome solto é uma peça instalada
    for base in bases:
        for candidato in [base] + [base.with_name(base.name + e) for e in CODIGO + (".css",)] + [base / ("index" + e) for e in CODIGO]:
            try:
                if candidato.is_file() and candidato.resolve().is_relative_to(pasta.resolve()):
                    return candidato
            except OSError:
                continue
    return None


def _apontados(texto: str, sufixo: str) -> list[str]:
    if sufixo in (".html", ".htm"):
        achados = re.findall(rf"(?:href|src)\s*=\s*[\"']{LOCAL}([^\"']+)[\"']", texto, re.I)
        achados += re.findall(rf"http-equiv\s*=\s*[\"']refresh[\"'][^>]*url\s*=\s*{LOCAL}([^\"'>;]+)", texto, re.I)
    else:
        achados = []
    achados += re.findall(rf"@import\s+(?:url\()?\s*[\"']?{LOCAL}([^\"')\s;]+)", texto, re.I)
    achados += re.findall(rf"url\(\s*[\"']?{LOCAL}([^\"')]+)", texto, re.I)
    if sufixo in CODIGO or sufixo in (".vue", ".svelte", ".html", ".htm"):
        achados += re.findall(r"(?:import|export)\s[^;]*?from\s*[\"']([^\"']+)[\"']|import\s*\(?\s*[\"']([^\"']+)[\"']", texto)
    return [a if isinstance(a, str) else next((x for x in a if x), "") for a in achados]


def tela_carregada(pasta: Path, entradas: list[str]) -> tuple[dict[Path, str], set[Path]]:
    """Os arquivos de estilo e de código que a tela carrega a partir das páginas de entrada, seguindo cada link, estilo, programa e
    importação local; e as imagens que ela aponta."""
    textos: dict[Path, str] = {}
    imagens: set[Path] = set()
    fila = [pasta / e for e in entradas if (pasta / e).is_file()]
    raizes = tuple(dict.fromkeys(e.parent for e in fila))  # a página de entrada numa subpasta (`site/index.html`): `/` é essa pasta
    while fila:
        atual = fila.pop()
        if atual in textos:
            continue
        try:
            texto = atual.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        textos[atual] = texto
        for endereco in _apontados(texto, atual.suffix.lower()):
            alvo = _achar(pasta, atual, endereco, raizes)
            if alvo is None:
                continue
            if alvo.suffix.lower() in IMAGEM:
                imagens.add(alvo)
            elif alvo.suffix.lower() in ESTILO + CODIGO + (".vue", ".svelte") and alvo not in textos:
                fila.append(alvo)
    return textos, imagens


PASTAS_DAS_PAGINAS = ("public", "src", "app", "pages", "site", "web", "www")


def entradas_da_tela(pasta: Path) -> list[str]:
    """A primeira página, relativa à pasta: `inicio.html` (a das direções soltas), `index.html` (a das bases e dos produtos com programa
    de montar) ou, num produto que já existe sem nenhuma das duas, as páginas soltas. Procura na raiz e, sem nada nela, um nível abaixo,
    nas pastas onde as páginas costumam morar (a issue #8: num produto com as páginas em `src/` ou `site/`, a lista vinha vazia, as
    fontes e a logomarca passavam sem conferência e o produto que já existe era tratado como novo)."""
    if not pasta.is_dir():
        return []
    lugares = [(pasta, "")] + [(pasta / nome, nome + "/") for nome in PASTAS_DAS_PAGINAS if (pasta / nome).is_dir()]
    for lugar, prefixo in lugares:
        for nome in ("inicio.html", "index.html"):
            if (lugar / nome).is_file():
                return [prefixo + nome]
    for lugar, prefixo in lugares:
        soltas = sorted(prefixo + f.name for f in lugar.glob("*.html") if f.is_file())
        if soltas:
            return soltas
    return []


def _primeira_da_lista(valor: str) -> str | None:
    """A fonte que a lista pede de verdade (a primeira); None quando ela é do sistema, uma variável ou um número."""
    achada = re.match(r"\s*(?:\"([^\"]+)\"|'([^']+)'|([^,\"';{}<>!]+))", valor)
    primeira = next((g for g in achada.groups() if g), "").strip() if achada else ""
    if not re.match(r"[A-Za-z]", primeira) or "(" in primeira or _nome_da_fonte(primeira) in FONTES_DO_SISTEMA:
        return None
    return primeira


def fontes_citadas(arquivos: dict[Path, str]) -> dict[str, str]:
    """{nome normalizado: como está escrito} de cada fonte que o estilo pede (a primeira de cada `font-family` e de cada variável de fonte)."""
    citadas = {}
    for caminho, texto in arquivos.items():
        if not caminho.suffix.lower() in ESTILO:
            continue
        sem_font_face = re.sub(r"@font-face\s*\{[^}]*\}", "", texto, flags=re.I)
        valores = re.findall(r"(?<![\w-])font-family\s*:\s*([^;{}<>]+)", sem_font_face, re.I)
        valores += [v for nome, v in re.findall(r"(--[\w-]*(?:font|fonte|family|tipo|letra)[\w-]*)\s*:\s*([^;{}]+)", sem_font_face, re.I)
                    if not re.search(r"size|weight|height|spacing|style|tamanho|peso|altura|espaco|estilo|line", nome, re.I)]
        for valor in valores:
            primeira = _primeira_da_lista(valor)
            if primeira:
                citadas.setdefault(_nome_da_fonte(primeira), primeira)
    return citadas


def fontes_carregadas(pasta: Path, arquivos: dict[Path, str]) -> set[str]:
    """As fontes que chegam de verdade ao navegador: `@font-face` com o arquivo existente (ou um endereço da internet), o link de um serviço
    de fontes (`family=`), `@fontsource` e `next/font`."""
    carregadas = set()
    for caminho, texto in arquivos.items():
        for bloco in re.findall(r"@font-face\s*\{([^}]*)\}", texto, re.I):
            familia = re.search(r"font-family\s*:\s*([^;]+)", bloco, re.I)
            enderecos = re.findall(r"url\(\s*[\"']?([^\"')]+)", bloco, re.I)
            if familia and any(e.startswith(("http:", "https:", "//", "data:")) or _achar(pasta, caminho, e if e.startswith(("/", ".")) else "./" + e)
                               for e in enderecos):
                carregadas.add(_nome_da_fonte(familia.group(1).strip().strip("\"'")))
        for familias in re.findall(r"[?&]family=([^&\"')\s]+)", texto):
            for familia in familias.split("|"):
                carregadas.add(_nome_da_fonte(unquote(familia.split(":")[0].replace("+", " "))))
        for pacote in re.findall(r"@fontsource(?:-variable)?/([\w-]+)", texto):
            carregadas.add(_nome_da_fonte(pacote))
        for nomes in re.findall(r"import\s*\{([^}]*)\}\s*from\s*[\"']next/font/google[\"']", texto):
            carregadas.update(_nome_da_fonte(n.split(" as ")[0]) for n in nomes.split(",") if n.strip())
    return carregadas


def conferir_as_fontes(pasta: Path, nivel: str, quem: str) -> list[str]:
    """Toda fonte que a tela pede está carregada; sem isso o navegador põe a reserva dele no lugar."""
    arquivos, _ = tela_carregada(pasta, entradas_da_tela(pasta))
    carregadas = fontes_carregadas(pasta, arquivos)
    soltas = sorted(nome for chave, nome in fontes_citadas(arquivos).items() if chave not in carregadas)
    if soltas:
        return [dizer_regra_nova(nivel, f"{quem} pede fontes que não carrega (o navegador põe outra no lugar e a cara quebra): {', '.join(soltas)}. "
                                        "Carregue cada uma pelo link do serviço de fontes ou pelo arquivo dela num `@font-face`.")]
    return []


def conferir_a_cara_do_produto(raiz: Path, direcao: Path, nivel: str) -> list[str]:
    """No produto que já existe, a direção muda a disposição e guarda a cara: a tela original (as páginas da direção que o produto também
    tem, ou a primeira página dele) carrega fontes e logomarca; a direção carrega as mesmas."""
    da_direcao, imagens_da_direcao = tela_carregada(direcao, entradas_da_tela(direcao))
    comuns = [c.relative_to(direcao).as_posix() for c in da_direcao if c.suffix.lower() in (".html", ".htm") and (raiz / c.relative_to(direcao)).is_file()]
    original, imagens_originais = tela_carregada(raiz, comuns or entradas_da_tela(raiz))
    carregadas_no_original = fontes_carregadas(raiz, original)
    pedidas = {chave: nome for chave, nome in fontes_citadas(original).items() if chave in carregadas_no_original}
    saida = []
    largadas = sorted(nome for chave, nome in pedidas.items() if chave not in fontes_carregadas(direcao, da_direcao))
    if largadas:
        saida.append(dizer_regra_nova(nivel, f"a direção {direcao.name} largou fontes do produto que já existe: {', '.join(largadas)} "
                                             "(a cara do produto é intocável; muda só a disposição)."))
    marcas = sorted(i.name for i in imagens_originais if re.search(r"logo|marca|brand", i.name, re.I))
    if marcas and not {i.name for i in imagens_da_direcao} & set(marcas):
        saida.append(dizer_regra_nova(nivel, f"a direção {direcao.name} não mostra a logomarca do produto ({marcas[0]}): a tela dela não a carrega."))
    return saida


def conferir_o_que_o_produto_faz(pasta: Path, nivel: str) -> list[str]:
    """O conteúdo das amostras (13/12): toda direção mostra o produto inteiro, com o mesmo conteúdo, e muda só a cara e a
    disposição. O que é "o produto inteiro" está escrito em `rodadas.md`, na seção `## O que o produto faz`: uma linha por coisa
    que a pessoa faz, e a da prova de uso marcada `(coração)`. Sem a lista, o pedido ao PIXEL fica livre para encolher."""
    rodadas = pasta / "rodadas.md"
    texto = rodadas.read_text(encoding="utf-8", errors="replace") if rodadas.is_file() else ""
    secao = re.search(r"^##\s+O que o produto faz\s*$(.*?)(?=^#|\Z)", texto, re.M | re.S | re.I)
    if not secao:
        return [dizer_regra_nova(nivel, "`.delta-11/luz/amostras/rodadas.md` sem a seção `## O que o produto faz` (uma linha por "
                                 "coisa que a pessoa faz no produto): toda direção mostra o produto inteiro, e é essa lista que diz o que é.")]
    linhas = [l for l in secao.group(1).splitlines() if re.match(r"\s*[-*]\s+\S", l)]
    if not linhas:
        return [dizer_regra_nova(nivel, "a seção `## O que o produto faz` de `rodadas.md` está vazia: uma linha por coisa que a pessoa faz no produto.")]
    if not any("(coração)" in l.lower() for l in linhas):
        return [dizer_regra_nova(nivel, "na seção `## O que o produto faz` de `rodadas.md`, nenhuma linha marcada `(coração)` (a da prova de uso).")]
    return []


def ler_o_sorteio(raiz: Path) -> dict[str, str]:
    """O sorteio de cada direção (13/12), em `.delta-11/luz/amostras/sorteio.md`: {direção: o que saiu para ela}. Quem grava é o
    programa `sorteio` da caixa do produto; o sorteio e a conferência leem pela mesma função."""
    arquivo = raiz / ".delta-11" / "luz" / "amostras" / "sorteio.md"
    texto = arquivo.read_text(encoding="utf-8", errors="replace") if arquivo.is_file() else ""
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^\s*[-*]\s+([a-z0-9][a-z0-9-]*):\s*(.+)$", texto, re.M)}


def partes_do_sorteio(sorteado: str) -> dict[str, str]:
    """As partes de uma linha do sorteio: estilo, paleta (o nome), fontes (`Título + Texto`, e cada uma em `titulo` e `texto`) e disposição."""
    partes = {}
    for pedaco in sorteado.split(" · "):
        chave, _, valor = pedaco.strip().partition(" ")
        if chave in ("estilo", "paleta", "fontes", "disposição"):
            partes[chave] = re.sub(r"\s*\(.*\)\s*$", "", valor).strip()
    if " + " in partes.get("fontes", ""):
        partes["titulo"], partes["texto"] = (f.strip() for f in partes["fontes"].split(" + ", 1))
    return partes


def ler_as_notas(pasta: Path) -> dict[str, list[tuple[int, int]]]:
    """As avaliações de cada direção em `rodadas.md`, seção `## Notas` (13/12): uma linha por avaliação,
    `- <direção>: design N, originalidade N, acabamento N, funcionamento N — o que pesou`. {direção: [(design, originalidade), ...]} em ordem."""
    rodadas = pasta / "rodadas.md"
    texto = rodadas.read_text(encoding="utf-8", errors="replace") if rodadas.is_file() else ""
    secao = re.search(r"^##\s+Notas\s*$(.*?)(?=^#|\Z)", texto, re.M | re.S | re.I)
    notas: dict[str, list[tuple[int, int]]] = {}
    for linha in secao.group(1).splitlines() if secao else []:
        m = re.match(r"\s*[-*]\s+([a-z0-9][a-z0-9-]*):.*?design\s+(\d+).*?originalidade\s+(\d+)", linha, re.I)
        if m:
            notas.setdefault(m.group(1), []).append((int(m.group(2)), int(m.group(3))))
    return notas


def conferir_o_sorteio_as_fotos_e_as_notas(raiz: Path, direcao: Path, nivel: str, sorteio: dict, notas: dict, produto_novo: bool) -> list[str]:
    """A criatividade de cada direção (13/12): ela nasce do sorteio dela (no produto novo, com as fontes sorteadas carregadas),
    tem as fotos de cada tela, tiradas depois da última mudança, e passou pela avaliação de outra conversa do PIXEL olhando as
    fotos, com design e originalidade de pelo menos `nota_min`; até `avaliacoes_max` avaliações, a nota baixa volta ao PIXEL."""
    def dizer(texto: str) -> str:  # no Windows, o navegador das fotos ainda não tem prova: a foto, e a nota que depende dela, só informam
        return f"INFORMA: {texto} (no Windows a foto ainda só informa: o navegador das fotos não tem prova lá)" if os.name == "nt" else dizer_regra_nova(nivel, texto)
    nome, saida = direcao.name, []
    if nome not in sorteio:
        saida.append(dizer_regra_nova(nivel, f"a direção {nome} sem a linha dela em `.delta-11/luz/amostras/sorteio.md`: antes de desenhar, o ATLAS tira o "
                                             f"sorteio (`caixa-do-produto.py olhar sorteio {nome}`) e o PIXEL parte dele."))
    elif produto_novo:
        partes = partes_do_sorteio(sorteio[nome])
        carregadas = fontes_carregadas(direcao, tela_carregada(direcao, entradas_da_tela(direcao))[0])
        soltas = [partes[k] for k in ("titulo", "texto") if partes.get(k) and _nome_da_fonte(partes[k]) not in carregadas]
        if soltas:
            saida.append(dizer_regra_nova(nivel, f"a direção {nome} não carrega as fontes que o sorteio deu a ela: {', '.join(soltas)}."))
    if (direcao / "package.json").is_file():
        fotos = direcao / "test-results" / "capturas"
        telas = sorted(telas_marcadas(direcao / "src"))
        sem_foto = [f"{t}-{onde}.png" for t in telas for onde in ("computador", "celular") if not (fotos / f"{t}-{onde}.png").is_file()]
        codigo = [a.stat().st_mtime for a in (direcao / "src").rglob("*") if a.is_file()] if (direcao / "src").is_dir() else []
        tiradas = [(fotos / f"{t}-{onde}.png").stat().st_mtime for t in telas for onde in ("computador", "celular") if (fotos / f"{t}-{onde}.png").is_file()]
        if sem_foto:
            saida.append(dizer(f"a direção {nome} sem as fotos {', '.join(sem_foto[:6])} em `test-results/capturas/` (o ATLAS roda "
                               "`npm run capturas` na pasta da direção, com `tests/telas.json` que o PIXEL escreveu)."))
        elif codigo and tiradas and min(tiradas) < max(codigo):
            saida.append(dizer(f"as fotos da direção {nome} são de antes da última mudança no código dela: tire de novo (`npm run capturas`) e avalie de novo."))
    valores = ler_os_valores(raiz).get("valores", {})
    minima, teto = valores.get("nota_min", [7])[0], valores.get("avaliacoes_max", [3])[0]
    avaliacoes = notas.get(nome, [])
    if not avaliacoes:
        saida.append(dizer(f"a direção {nome} sem nota na seção `## Notas` de `rodadas.md`: uma conversa nova do PIXEL a avalia olhando as fotos "
                           "(design, originalidade, acabamento e funcionamento, de 0 a 10)."))
    elif min(avaliacoes[-1]) < minima:
        design, originalidade = avaliacoes[-1]
        if len(avaliacoes) < teto:
            saida.append(dizer_regra_nova(nivel, f"a direção {nome} tirou design {design} e originalidade {originalidade}, abaixo de {minima} (`nota_min`): "
                                                 "volta ao PIXEL que a fez, com o que a avaliação apontou, e passa por nova avaliação."))
        else:
            saida.append(f"INFORMA: a direção {nome} ficou com design {design} e originalidade {originalidade} depois de {len(avaliacoes)} avaliações "
                         f"(`avaliacoes_max`): o dono decide vendo.")
    return saida


def a_camada_1_ja_passou(raiz: Path) -> bool:
    """A Camada 1 já foi selada uma vez: uma versão dela tem o selo SELADO, ou o quadro já tem camada de cima."""
    quadros = raiz / ".delta-11" / "quadro"
    for pasta in quadros.iterdir() if quadros.is_dir() else []:
        formato = re.fullmatch(r"camada-([1-7])(?:-[1-7])?(?:-r\d+)?", pasta.name)
        if not formato:
            continue
        selo = pasta / "selo.md"
        if int(formato.group(1)) >= 2 or (selo.is_file() and re.search(r"\bSELADO\b", selo.read_text(encoding="utf-8", errors="replace"))):
            return True
    return False


def mudada_depois(pasta: Path, momento: float) -> bool:
    return any(a.stat().st_mtime > momento for a in pasta.rglob("*") if a.is_file() and "node_modules" not in a.parts)


def separar_as_direcoes(raiz: Path, pasta: Path, quadro: str, texto_da_luz: str) -> tuple[list[Path], list[Path]]:
    """(direções, história) em `.delta-11/luz/amostras/` (issue #5, 16/12). Na primeira vez da Camada 1, toda pasta com tela é direção.
    Depois que ela passou, a pasta das amostras é também a mesa de desenho das telas novas (Camada 3 em diante), e as coleções que
    nascem ali não são direções: direção é a escolhida pela Luz, a que tem linha no sorteio ou nota em `rodadas.md`, e, numa Camada 1
    reaberta, a que mudou depois que ela abriu. O resto é história. A escolhida conta sempre, também sem tela, para que falte a prova dela."""
    com_tela = sorted(d for d in pasta.iterdir() if d.is_dir() and d.name != "node_modules" and not d.name.startswith(".")
                      and ((d / "package.json").is_file() or entradas_da_tela(d))) if pasta.is_dir() else []
    escolhida = direcao_escolhida(raiz, texto_da_luz)
    if not a_camada_1_ja_passou(raiz):
        return sorted(set(com_tela) | ({escolhida} if escolhida else set())), []
    registradas = set(ler_o_sorteio(raiz)) | set(ler_as_notas(pasta)) | ({escolhida.name} if escolhida else set())
    abertura = raiz / ".delta-11" / "quadro" / quadro / "abertura.md"
    selo = raiz / ".delta-11" / "quadro" / quadro / "selo.md"
    reaberta_agora = (re.fullmatch(r"camada-1(?:-[1-7])?-r\d+", quadro) and abertura.is_file()
                      and not (selo.is_file() and re.search(r"\bSELADO\b", selo.read_text(encoding="utf-8", errors="replace"))))
    direcoes = {d for d in com_tela if d.name in registradas or (reaberta_agora and mudada_depois(d, abertura.stat().st_mtime))}
    if escolhida:
        direcoes.add(escolhida)
    return sorted(direcoes), [d for d in com_tela if d not in direcoes]


def conferir_as_direcoes(raiz: Path, nivel: str, texto_da_luz: str = "", quadro: str = "camada-1") -> list[str]:
    """A Camada 1 com tela, só pelo resultado (decisões de 30/11: a Luz é livre, como o Claude Design, e a direção aprovada
    é o começo do produto, sem ser refeita): cada direção em `.delta-11/luz/amostras/<direção>/` é uma cópia da base pronta, com
    as telas marcadas com `data-tela` no código, ou, sem base pronta do tipo, páginas soltas que abrem por `inicio.html`, com todo
    link levando a uma tela que existe; e há pelo menos `direcoes_min` direções. Se ela monta e se os cliques funcionam, vê o
    dono, abrindo, e depois a esteira, na entrega da escolhida. O cartão e o que cada versão ensinou ficam no texto."""
    pasta = raiz / ".delta-11" / "luz" / "amostras"
    direcoes, historia = separar_as_direcoes(raiz, pasta, quadro, texto_da_luz)
    saida = []
    if historia:
        saida.append(f"INFORMA: em `.delta-11/luz/amostras/`, {', '.join(d.name for d in historia)}: sem linha no sorteio nem nota, depois que a "
                     "Camada 1 passou: telas da mesa de desenho, contadas como história e não como direção. Se alguma foi direção da primeira "
                     "rodada, o ATLAS escreve a linha dela no sorteio (`- <direção>: feita antes do sorteio`).")
    minimo = ler_os_valores(raiz).get("valores", {}).get("direcoes_min", [3])[0]
    produto_que_ja_existe = bool(entradas_da_tela(raiz))  # antes da direção entrar, só o produto que já existe tem tela na raiz
    trazida = cara_trazida_pelo_dono(raiz, texto_da_luz)
    sorteio, notas = ler_o_sorteio(raiz), ler_as_notas(pasta)
    for direcao in direcoes:
        nome = direcao.name
        entradas = entradas_da_tela(direcao)
        if not (direcao / "package.json").is_file() and not entradas:
            saida.append(dizer_regra_nova(nivel, f"a direção {nome}, a escolhida pela Luz, sem o protótipo: nem `package.json` (a cópia da base) nem "
                                                 "`inicio.html` (as páginas soltas). Fotos sozinhas não provam a tela: o PIXEL a monta de novo nessa pasta."))
            continue
        saida.extend(conferir_as_fontes(direcao, nivel, f"a direção {nome}"))
        if not trazida:  # a cara trazida pelo dono não se sorteia nem se avalia: ele a confirmou na Luz
            saida.extend(conferir_o_sorteio_as_fotos_e_as_notas(raiz, direcao, nivel, sorteio, notas, not produto_que_ja_existe))
        if produto_que_ja_existe:
            saida.extend(conferir_a_cara_do_produto(raiz, direcao, nivel))
        if (direcao / "package.json").is_file():
            if not telas_marcadas(direcao / "src"):
                saida.append(dizer_regra_nova(nivel, f"a direção {nome} sem nenhuma tela marcada com `data-tela` em `src/` (a marca que o teste das telas procura)."))
            continue
        casa = (direcao / entradas[0]).parent  # as páginas soltas na raiz da direção ou numa subpasta dela (`src/`, a issue #8)
        paginas = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in casa.glob("*.html")}
        if "inicio.html" not in paginas:
            saida.append(dizer_regra_nova(nivel, f"a direção {nome} sem `inicio.html` (a primeira tela, a que o dono abre)."))
            continue
        vistas, fila, quebrados = {"inicio.html"}, ["inicio.html"], set()
        while fila:
            atual = fila.pop()
            for alvo in re.findall(r"href\s*=\s*[\"'](?!https?:|//|#|mailto:|tel:|javascript:)([^\"'#?]+\.html)", paginas[atual], re.I):
                alvo = Path(alvo).name
                if alvo not in paginas:
                    quebrados.add(f"{atual} → {alvo}")
                elif alvo not in vistas:
                    vistas.add(alvo)
                    fila.append(alvo)
        if quebrados:
            saida.append(dizer_regra_nova(nivel, f"na direção {nome}, links que levam a tela que não existe: {', '.join(sorted(quebrados))}."))
        fora = sorted(set(paginas) - vistas)
        if fora:
            saida.append(dizer_regra_nova(nivel, f"na direção {nome}, telas que nenhum link alcança a partir de `inicio.html`: {', '.join(fora)}."))
    if direcoes:
        saida.extend(conferir_o_que_o_produto_faz(pasta, nivel))
    if trazida and direcoes:
        minimo = 1  # a cara que o dono trouxe, montada e confirmada por ele; sem ela, vale o mínimo de sempre
        saida.append(f"INFORMA: uma direção basta: a cara trazida pelo dono ({trazida}), montada e confirmada por ele na Luz.")
    if len(direcoes) < minimo:  # nenhuma também falta (05/12: um projeto atualizado chegou à Camada 4 sem nenhum protótipo)
        saida.append(dizer_regra_nova(nivel, f"{len(direcoes)} direção(ões) na amostra; o dono escolhe entre pelo menos {minimo} protótipos (`direcoes_min`)."))
    if direcoes and not [s for s in saida if not s.startswith("INFORMA")]:
        saida.append(f"OK: {len(direcoes)} direção(ões) prontas para o dono abrir, cada uma com as telas marcadas ou abrindo por `inicio.html`, e a lista do que o produto faz"
                     + ("." if trazida else ", cada uma com o sorteio dela, as fotos e a nota da avaliação."))
    return saida


def conferir_a_experiencia(raiz: Path, quadro: str) -> list[str]:
    """O design do produto, por programa (o protótipo escolhido já é o produto): produto com tela traz
    a cara na Luz e direções que se conferem (Camada 1); da Camada 2 em diante, tarefas e fluxo no formato fixo, e cada tela do
    fluxo marcada no código (desde a Camada 2 quando a direção escolhida é cópia da base, que entra nela; senão, desde a 3); da
    Camada 3 em diante, o `tests/telas.json` igual ao fluxo e às tarefas e as fotos da versão que entrou por último, com os cliques
    de cada tarefa. Se a foto mostra a mesma tela da direção escolhida, quem confere é o Selador."""
    camada = re.match(r"camada-([1-7])", quadro)
    luz = raiz / ".delta-11" / "luz.md"
    if not camada or not luz.is_file():
        return []
    numero = int(camada.group(1))
    texto_da_luz = luz.read_text(encoding="utf-8", errors="replace")
    com_tela = produto_com_tela(texto_da_luz)
    if com_tela is None:
        return ["INFORMA: a Luz não diz o tipo no item 6: a Experiência não foi conferida."]
    if not com_tela:
        return []
    nivel = "FALTA"  # toda regra vale inteira, também para o produto que estava no meio quando ela chegou (decisão de 05/12)
    saida = []
    if numero == 1:
        tem_a_cara = re.search(r"a cara do produto", texto_da_luz, re.IGNORECASE)
        citadas = re.findall(r"(?:\.delta-11/)?luz/amostras/[^\s`)\]>\"']+", texto_da_luz)
        existentes = [c for c in citadas if (raiz / ".delta-11" / c.removeprefix(".delta-11/")).exists()]
        if not tem_a_cara:
            saida.append("FALTA: a Luz de um produto com tela sem a seção \"A cara do produto\".")
        elif not existentes:
            saida.append("FALTA: a Luz não cita um caminho que existe em .delta-11/luz/amostras/ (a direção escolhida).")
        else:
            saida.append(f"OK: a Luz traz a cara do produto e cita a amostra {existentes[0]}.")
        return saida + conferir_as_direcoes(raiz, nivel, texto_da_luz, quadro)
    experiencia = raiz / ".delta-11" / "experiencia"
    tarefas, fluxo = experiencia / "tarefas.md", experiencia / "fluxo.md"
    lista_de_tarefas = []
    if not tarefas.is_file():
        saida.append("FALTA: a Experiência sem .delta-11/experiencia/tarefas.md.")
    else:
        lista_de_tarefas, tortas = ler_as_tarefas(tarefas.read_text(encoding="utf-8", errors="replace"))
        if tortas or not lista_de_tarefas:
            saida.append(dizer_regra_nova(nivel, "tarefas.md com item fora do formato (`- <tarefa>: de `tela` até `tela`, no máximo <N> cliques.`): "
                                          + ("; ".join(tortas[:4]) if tortas else "nenhuma tarefa") + "."))
        else:
            saida.append(f"OK: as tarefas existem, cada uma com o número máximo de cliques ({len(lista_de_tarefas)}).")
    nomes: set[str] = set()
    ligacoes = []
    if not fluxo.is_file():
        saida.append(dizer_regra_nova(nivel, "a Experiência sem .delta-11/experiencia/fluxo.md (o mapa das telas e dos cliques)."))
    else:
        ligacoes, tortas = ler_o_fluxo(fluxo.read_text(encoding="utf-8", errors="replace"))
        nomes = {o for o, _, _ in ligacoes} | {d for _, _, d in ligacoes if not d.startswith("fora:")}
        if tortas:
            saida.append(dizer_regra_nova(nivel, f"fluxo.md com linha fora do formato fixo: {'; '.join(tortas[:4])}."))
        elif not ligacoes:
            saida.append(dizer_regra_nova(nivel, "fluxo.md sem nenhuma ligação (uma linha por clique, entre as telas da direção escolhida)."))
        else:
            saida.append(f"OK: o fluxo liga {len(nomes)} tela(s) por {len(ligacoes)} ligação(ões).")
        perdidas = sorted({t for _, de, ate, _ in lista_de_tarefas for t in (de, ate)} - nomes)
        if perdidas:
            saida.append(dizer_regra_nova(nivel, f"tarefas.md cita telas que não estão no fluxo: {', '.join(perdidas)}."))
    escolhida = direcao_escolhida(raiz, texto_da_luz)
    if nomes and numero >= (2 if escolhida and (escolhida / "package.json").is_file() else 3):
        sem_marca = sorted(nomes - telas_marcadas(raiz / "src"))
        saida.append(dizer_regra_nova(nivel, f"telas do fluxo sem a marca `data-tela` no código do produto (`src/`): {', '.join(sem_marca)}.") if sem_marca
                     else f"OK: as {len(nomes)} tela(s) do fluxo estão marcadas no código do produto.")
    if numero >= 2:
        saida.extend(conferir_as_fontes(raiz, nivel, "o produto"))
    if numero >= 3 and nomes:
        saida.extend(conferir_o_teste_das_telas(raiz, nivel, nomes, ligacoes, lista_de_tarefas))
        saida.extend(conferir_as_fotos(raiz, nivel, sorted(nomes), lista_de_tarefas))
    return saida


def conferir_o_teste_das_telas(raiz: Path, nivel: str, nomes: set[str], ligacoes: list, tarefas: list) -> list[str]:
    """`tests/telas.json` é a cópia que o teste usa da Experiência: as mesmas telas e ligações de `fluxo.md`, as mesmas tarefas de
    `tarefas.md` e, em cada tela, ao menos um texto que tem de continuar aparecendo (tirado da direção escolhida)."""
    dados = ler_o_telas_json(raiz)
    if dados is None:
        return [dizer_regra_nova(nivel, "sem tests/telas.json legível (as telas, as ligações e as tarefas que o teste clica).")]
    saida = []
    telas = {t.get("nome"): t for t in dados.get("telas", []) if isinstance(t, dict)}
    if set(telas) != nomes:
        saida.append(dizer_regra_nova(nivel, f"tests/telas.json com telas diferentes das do fluxo: sobram {sorted(set(telas) - nomes) or 'nenhuma'}, faltam {sorted(nomes - set(telas)) or 'nenhuma'}."))
    def ligacao(l: dict) -> tuple:
        return (l.get("origem"), l.get("texto"), l.get("destino") if l.get("destino") else "fora" if l.get("fora") else None)
    no_json = {ligacao(l) for l in dados.get("ligacoes", []) if isinstance(l, dict)}
    if no_json != {(o, t, "fora" if d.startswith("fora:") else d) for o, t, d in ligacoes}:
        saida.append(dizer_regra_nova(nivel, "as ligações de tests/telas.json diferentes das de fluxo.md (o teste tem de clicar o mesmo mapa)."))
    caladas = sorted(n for n in nomes & set(telas) if not telas[n].get("tem_de_aparecer"))
    if caladas:
        saida.append(dizer_regra_nova(nivel, f"telas de tests/telas.json sem nenhum texto em \"tem_de_aparecer\" (o teste o procura na tela): {', '.join(caladas)}."))
    no_teste = {(t.get("tarefa"), t.get("de"), t.get("ate")) for t in dados.get("tarefas", []) if isinstance(t, dict)}
    if no_teste != {(n, de, ate) for n, de, ate, _ in tarefas}:
        saida.append(dizer_regra_nova(nivel, "as tarefas de tests/telas.json diferentes das de tarefas.md."))
    if not saida:
        saida.append("OK: tests/telas.json igual à Experiência (telas, ligações e tarefas), com os textos que têm de aparecer.")
    return saida


def fotos_de_estado_declaradas(dados: dict | None) -> list[str]:
    """Os nomes das fotos de estado que o teste das telas tira (`capturas.spec.ts`): para cada estado de cada tela de `tests/telas.json`
    (`telas[].estados[].nome`), `<tela>-<estado>-computador.png` e `<tela>-<estado>-celular.png`. Vazio sem estados declarados."""
    nomes = []
    telas = dados.get("telas") if isinstance(dados, dict) else None
    for tela in telas if isinstance(telas, list) else []:
        estados = tela.get("estados") if isinstance(tela, dict) else None
        for estado in estados if isinstance(estados, list) else []:
            if isinstance(tela.get("nome"), str) and isinstance(estado, dict) and isinstance(estado.get("nome"), str) and estado["nome"]:
                nomes += [f"{tela['nome']}-{estado['nome']}-{onde}.png" for onde in ("computador", "celular")]
    return nomes


def conferir_as_fotos(raiz: Path, nivel: str, nomes: list[str], tarefas: list) -> list[str]:
    """As fotos que provam cada tela e os cliques de cada tarefa: a esteira as tira na cópia e as guarda em
    `.delta-11/esteira/capturas/` com a versão do código; vale só a da versão do último "Esteira: entrou" (sem contar `.delta-11/`).
    No Windows, enquanto o navegador das fotos não tem prova lá, a foto ausente só informa."""
    import json

    def dizer(texto: str) -> str:  # no Windows, o motivo de só informar é o navegador sem prova lá, não a idade da camada
        return f"INFORMA: {texto} (no Windows a foto ainda só informa: o navegador das fotos não tem prova lá)" if os.name == "nt" else dizer_regra_nova(nivel, texto)
    pasta = raiz / ".delta-11" / "esteira" / "capturas"
    marcada = (pasta / "versao.txt").read_text(encoding="utf-8").strip() if (pasta / "versao.txt").is_file() else ""
    ultimo = ultimo_que_entrou(raiz)
    atual = versao_do_codigo(raiz, ultimo) if ultimo else ""
    if not marcada:
        return [dizer("sem as fotos da esteira em .delta-11/esteira/capturas/: elas vêm só do teste das telas (a linha `capturas:` de "
                      "esteira-comandos.txt), que as grava em `test-results/capturas/` da cópia; foto tirada à mão ou guardada em outro lugar não conta.")]
    if marcada != atual:
        return [dizer("as fotos de .delta-11/esteira/capturas/ são de outra versão do código, não da que entrou por último: entregue de novo pela esteira.")]
    sem_foto = [f"{n}-{onde}.png" for n in nomes for onde in ("computador", "celular") if not (pasta / f"{n}-{onde}.png").is_file()]
    saida = [dizer(f"foto ausente em .delta-11/esteira/capturas/: {', '.join(sem_foto[:8])} (o teste das telas grava `<tela>-computador.png` e "
                   "`<tela>-celular.png` em `test-results/capturas/`, numa subpasta ou não).") if sem_foto
             else "OK: cada tela tem a foto no computador e no celular, da versão que entrou por último."]
    # 12/12: o teste das telas tira também a foto de cada ESTADO que `tests/telas.json` declara para uma tela (`<tela>-<estado>-computador.png` e
    # `<tela>-<estado>-celular.png`, o nome do estado como está em `estados[].nome`). Sem estados declarados, nada muda.
    declarados = fotos_de_estado_declaradas(ler_o_telas_json(raiz))
    if declarados:
        sem_foto_de_estado = [arquivo for arquivo in declarados if not (pasta / arquivo).is_file()]
        saida.append(dizer(f"foto de estado ausente em .delta-11/esteira/capturas/: {', '.join(sem_foto_de_estado[:8])} (cada estado que tests/telas.json "
                           "declara numa tela tem a foto `<tela>-<estado>-computador.png` e `<tela>-<estado>-celular.png`, tiradas pelo teste das telas).")
                     if sem_foto_de_estado else "OK: cada estado de tela declarado em tests/telas.json tem a foto no computador e no celular.")
    def cliques(onde: Path) -> dict:
        contados = {}
        for arquivo in sorted(onde.glob("cliques-*.json")) if onde.is_dir() else []:
            try:
                dado = json.loads(arquivo.read_text(encoding="utf-8"))
                contados[dado["tarefa"]] = int(dado["cliques"])
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return contados
    agora, antes = cliques(pasta), cliques(pasta / "anterior")
    for nome, _, _, maximo in tarefas:
        if nome not in agora:
            saida.append(dizer_regra_nova(nivel, f"a tarefa \"{nome}\" sem a contagem de cliques do teste."))
        elif agora[nome] > maximo:
            saida.append(f"INFORMA: ACHADO — a tarefa \"{nome}\" levou {agora[nome]} cliques, acima do máximo de tarefas.md ({maximo}).")
        elif nome in antes and agora[nome] > antes[nome]:
            saida.append(f"INFORMA: ACHADO — a tarefa \"{nome}\" subiu de {antes[nome]} para {agora[nome]} cliques em relação à entrega anterior.")
    return saida


def peso_do_processo(pasta: Path) -> int:
    """As palavras de processo de uma camada: o quadro, as linhas e a abertura (o texto que o time escreveu para trabalhar)."""
    if not pasta.is_dir():
        return 0
    return sum(palavras(arquivo.read_text(encoding="utf-8", errors="replace")) for arquivo in pasta.rglob("*.md"))


def comparar_o_peso(raiz: Path, quadro: str) -> list[str]:
    """PESOU MAIS quando o texto de processo desta camada passou o da camada anterior (informa; não bloqueia)."""
    m = re.fullmatch(r"camada-([2-7])", quadro)
    if not m:
        return []
    quadros = raiz / ".delta-11" / "quadro"
    agora, antes = peso_do_processo(quadros / quadro), peso_do_processo(quadros / f"camada-{int(m.group(1)) - 1}")
    if antes and agora > antes:
        return [f"INFORMA: PESOU MAIS — o texto de processo desta camada tem {agora} palavras, contra {antes} na anterior; o CRONOS procura a rachadura."]
    return [f"INFORMA: texto de processo desta camada: {agora} palavras (anterior: {antes})."]


def conferir_o_estado(texto: str, relatos: list[Path]) -> list[str]:
    """A comparação por programa do arquivo de estado com o quadro (a leitura com palpites é do próximo CRONOS)."""
    saida = []
    minusculo = texto.lower()
    for parte, nome in (("decidido não fazer", "o decidido não fazer"), ("critério", "o critério da próxima camada"), ("documentador", "a assinatura do Documentador")):
        saida.append(f"OK: o arquivo de estado tem {nome}." if parte in minusculo else f"FALTA: o arquivo de estado sem {nome}.")
    entraram = set()
    for relato in relatos:
        conteudo = relato.read_text(encoding="utf-8", errors="replace")
        if re.search(r"^ENTROU", conteudo, re.M):
            entraram.update(re.findall(r"^\s*-\s+([\w./-]+\.\w+)\s*$", conteudo, re.M))
    sem_citacao = sorted(a for a in entraram if a not in texto and Path(a).name not in texto)
    if sem_citacao:
        saida.append(f"INFORMA: arquivos que entraram nesta camada e o estado não cita: {', '.join(sem_citacao[:10])}.")
    return saida


def rascunho_do_estado(raiz: Path, quadro: str) -> str:
    """O rascunho do arquivo de estado, só com os fatos (o que existe, o que entrou, o retrabalho, o selo).
    O Documentador escreve o decidido, o decidido não fazer e o critério da próxima, e assina."""
    pasta = raiz / ".delta-11" / "quadro" / quadro
    relatos = relatos_da_camada(raiz, aberta_em(raiz, quadro), aberta_em(raiz, proxima(quadro)) if proxima(quadro) else "")
    entraram = []
    for relato in relatos:
        conteudo = relato.read_text(encoding="utf-8", errors="replace")
        if re.search(r"^ENTROU", conteudo, re.M):
            entraram.append(relato.name)
    enderecos = raiz / ".delta-11" / "regras" / "enderecos.txt"
    territorios = [l.strip() for l in enderecos.read_text(encoding="utf-8", errors="replace").splitlines()
                   if l.strip() and not l.lstrip().startswith("#")] if enderecos.is_file() else []
    selo = ""
    for linha in sorted((pasta / "linhas").glob("selador-*.md")) if (pasta / "linhas").is_dir() else []:
        achado = re.search(r"^.*\b(SELADO|BLOQUEADO)\b.*$", linha.read_text(encoding="utf-8", errors="replace"), re.M)
        if achado:
            selo = achado.group(0).strip()
    partes = [f"# Estado da {quadro} (rascunho montado por programa; o Documentador completa e assina)", "",
              "## O que existe (fatos)", *(f"- {t}" for t in territorios), "",
              "## O que entrou nesta camada (relatos da esteira)", *(f"- {r}" for r in entraram), "",
              "## Retrabalho e tempo", *(f"- {l}" for l in gargalo_e_retrabalho(pasta, relatos)), "",
              "## Selo", f"- {selo or 'ainda sem selo no quadro'}", "",
              "## Decidido", "(o Documentador escreve)", "",
              "## Decidido não fazer", "(o Documentador escreve, com o motivo tirado da Luz)", "",
              "## Critério da próxima camada", "(o Documentador copia palavra por palavra da Luz)", "",
              "Assinado: (Documentador)"]
    return "\n".join(partes) + "\n"


def main(argumentos: list[str], raiz: Path) -> int:
    if len(argumentos) == 2 and argumentos[0] == "--rascunho-do-estado":
        print(rascunho_do_estado(raiz, argumentos[1]), end="")
        return 0
    if len(argumentos) != 1:
        print("uso: conferencia <pasta do quadro> (por exemplo camada-2)")
        return 2
    linhas = conferir(raiz, argumentos[0])
    print("\n".join(linhas))
    return 1 if any(l.startswith("FALTA") for l in linhas) else 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema (o Windows escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:], Path.cwd()))
