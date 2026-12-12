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

DE_FORA_DO_PRODUTO = (".delta-11/", ".claude/", ".codex/", "referencias/")  # `referencias/`: o que o dono solta e os estudos do ATLAS, que a trava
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
    return saida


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
    if regras.is_dir() and limite("regras_produto_max"):
        total = sum(palavras(t.read_text(encoding="utf-8", errors="replace")) for t in regras.glob("*.md"))
        saida.append(f"{'OK' if total <= limite('regras_produto_max') else 'FALTA'}: as regras do produto com {total} palavras (limite `regras_produto_max`: {limite('regras_produto_max')}).")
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


def dizer_regra_nova(nivel: str, texto: str) -> str:
    return f"{nivel}: {texto}"


# As camadas que já passaram, pelas regras de agora (05/12). Um projeto que veio de uma versão anterior do Delta-11 (o v6, um v7 antigo)
# ou que pulou uma camada pode estar adiante sem o fruto de uma camada de antes, como os protótipos da Camada 1. A conferência olha cada
# camada abaixo da mais alta do quadro: ela existe, e o fruto dela (a Luz com a cara do produto e as direções, na 1; as tarefas e o fluxo,
# na 2) não tem falta. O aviso de abertura leva a lista ao ATLAS, que conta ao dono e reabre a primeira; a esteira só aceita entrega
# nessa camada até ela não dever mais.
ONDE_ESTA_A_REGRA = {
    1: "`.delta-11/motor/modelos/luz-do-produto.md` (Amostras) e `.delta-11/motor/modelos/experiencia-do-produto.md` (As direções)",
    2: "`.delta-11/motor/modelos/experiencia-do-produto.md` (tarefas.md e o fluxo)",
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
        faltas = [l.removeprefix("FALTA: ") for l in conferir_a_experiencia(raiz, achadas[numero][-1]) if l.startswith("FALTA")] if numero in (1, 2) else []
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


def conferir_as_direcoes(raiz: Path, nivel: str, texto_da_luz: str = "") -> list[str]:
    """A Camada 1 com tela, só pelo resultado (decisões de 30/11: a Luz é livre, como o Claude Design, e a direção aprovada
    é o começo do produto, sem ser refeita): cada direção em `.delta-11/luz/amostras/<direção>/` é uma cópia da base pronta, com
    as telas marcadas com `data-tela` no código, ou, sem base pronta do tipo, páginas soltas que abrem por `inicio.html`, com todo
    link levando a uma tela que existe; e há pelo menos `direcoes_min` direções. Se ela monta e se os cliques funcionam, vê o
    dono, abrindo, e depois a esteira, na entrega da escolhida. O cartão e o que cada versão ensinou ficam no texto."""
    pasta = raiz / ".delta-11" / "luz" / "amostras"
    direcoes = sorted(d for d in pasta.iterdir() if d.is_dir() and d.name != "node_modules" and not d.name.startswith(".")
                      and ((d / "package.json").is_file() or any(d.glob("*.html")))) if pasta.is_dir() else []
    saida = []
    minimo = ler_os_valores(raiz).get("valores", {}).get("direcoes_min", [3])[0]
    for direcao in direcoes:
        nome = direcao.name
        if (direcao / "package.json").is_file():
            if not telas_marcadas(direcao / "src"):
                saida.append(dizer_regra_nova(nivel, f"a direção {nome} sem nenhuma tela marcada com `data-tela` em `src/` (a marca que o teste das telas procura)."))
            continue
        paginas = {p.name: p.read_text(encoding="utf-8", errors="replace") for p in direcao.glob("*.html")}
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
    trazida = cara_trazida_pelo_dono(raiz, texto_da_luz)
    if trazida and direcoes:
        minimo = 1  # a cara que o dono trouxe, montada e confirmada por ele; sem ela, vale o mínimo de sempre
        saida.append(f"INFORMA: uma direção basta: a cara trazida pelo dono ({trazida}), montada e confirmada por ele na Luz.")
    if len(direcoes) < minimo:  # nenhuma também falta (05/12: um projeto atualizado chegou à Camada 4 sem nenhum protótipo)
        saida.append(dizer_regra_nova(nivel, f"{len(direcoes)} direção(ões) na amostra; o dono escolhe entre pelo menos {minimo} protótipos (`direcoes_min`)."))
    if direcoes and not [s for s in saida if not s.startswith("INFORMA")]:
        saida.append(f"OK: {len(direcoes)} direção(ões) prontas para o dono abrir, cada uma com as telas marcadas ou abrindo por `inicio.html`.")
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
        return saida + conferir_as_direcoes(raiz, nivel, texto_da_luz)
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
