#!/usr/bin/env python3
"""A conferência por programa de uma camada: o que se verifica sem juízo, em segundos, para o Selador não refazer à mão.

Roda pela caixa do produto: `python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py olhar conferencia <pasta do quadro>`.
Com `--rascunho-do-estado`, monta o rascunho do arquivo de estado com os fatos da camada (o Documentador escreve o resto e assina).
Com `--antes-de-distribuir`, mostra o que falta no plano de tarefas e nos briefs antes do primeiro brief (só avisa).
Também confere o arquivo de estado contra o quadro e avisa PESOU MAIS quando o texto de processo da camada passou o da anterior.
Só lê: o quadro, as regras, os endereços, os relatos da esteira, o arquivo de estado e o git do produto. Cada linha começa
por `OK`, `FALTA` ou `INFORMA`. O que precisa de juízo (se a prova de uso funciona, se um relato quebra o critério) continua
com o Selador. Só biblioteca padrão.
"""
from __future__ import annotations

import errno
import fnmatch
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
from datetime import date
import unicodedata
from pathlib import Path
from urllib.parse import unquote

DE_FORA_DO_PRODUTO = (".delta-11/", ".claude/", ".codex/", ".agents/", "referencias/")  # `referencias/`: o que o dono solta e os estudos do ATLAS, que a trava
# manda gravar lá (08/12: a conferência contava os estudos como produto fora da esteira, e o ATLAS teve de tirá-los da pasta)


def palavras(texto: str) -> int:
    return len(re.findall(r"\S+", texto))


def git(raiz: Path, *args: str) -> str:
    try:
        feito = subprocess.run(["git", "-c", "core.quotePath=false", "-C", str(raiz), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError as erro:
        erro.filename = "git"  # no Windows, o erro de quem não acha o programa vem sem o nome
        raise
    return feito.stdout if feito.returncode == 0 else ""


def tamanho(abertura: str) -> str:
    m = re.search(r"tamanho\W*:?\W*(pequeno|m[eé]dio|grande)", abertura, re.IGNORECASE)
    return m.group(1).lower().replace("é", "e") if m else ""


def limite_das_regras(raiz: Path) -> int | None:
    modelo = raiz / ".delta-11" / "motor" / "modelos" / "tamanho.md"
    m = re.search(r"regras_pequeno_max`\s*\((\d+)\s*palavras", ler_o_registro(modelo))
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- o registro que não se deixa abrir (25/12)
# Um arquivo ou uma pasta sem leitura não derruba a conferência nem passa calado: `registros_fechados` diz cada um do quadro que se confere, em
# FALTA, e as contas seguem sem ele. `is_file()` e `is_dir()` não servem para isto: sem permissão, o Python antigo cai e o novo responde "não há".
def nao_abriu(raiz: Path, erro: OSError) -> str:
    if erro.filename == "git":
        return f"não consegui rodar o programa git ({type(erro).__name__}): confira se ele está instalado neste computador."
    onde = Path(os.path.relpath(erro.filename, raiz)).as_posix() if erro.filename else "um arquivo"
    return f"não consegui abrir {onde} ({type(erro).__name__}): {o_que_houve(erro)}"


def o_que_houve(erro: OSError) -> str:
    """O conselho da permissão só cabe no erro de permissão; nos outros, vai o que o sistema disse."""
    return "confira se o programa tem permissão de ler ali." if isinstance(erro, PermissionError) else f"{str(erro.strerror or erro).rstrip('.')}."


def com_o_nome(erro: OSError, caminho: Path) -> OSError:
    """O mesmo erro, com o caminho que se tentou abrir: o disco que falha no meio da leitura não diz qual era."""
    erro.filename = erro.filename or str(caminho)
    return erro


def ler(arquivo: Path) -> str:
    """O texto do arquivo. O que não se abre levanta OSError, sempre com o nome."""
    try:
        return arquivo.read_text(encoding="utf-8", errors="replace")
    except OSError as erro:
        raise com_o_nome(erro, arquivo)


def da_pasta_fechada(erro: OSError, caminho: Path) -> OSError:
    """O mesmo erro, com a pasta que não se deixou olhar no lugar do que se procurava dentro dela, que talvez nem exista. No nome
    comprido demais, nenhuma pasta está fechada: fica o caminho como está escrito."""
    while erro.errno != errno.ENAMETOOLONG and not os.path.lexists(caminho) and caminho != caminho.parent:
        caminho = caminho.parent
    erro.filename = str(caminho)
    return erro


def tem_byte_nulo(programa: Path) -> bool:
    try:
        return b"\0" in programa.read_bytes()
    except OSError:  # o que não se abre não é o que se procura aqui
        return False


def motor_pela_metade(erro: Exception) -> str:
    """O que dizer da peça do motor que falta ou não carrega. O defeito de outra natureza sobe: esta rede não o esconde."""
    com_nulo = "source code string cannot contain null bytes" in str(erro)  # do programa; o do caminho com byte nulo é outro texto
    if isinstance(erro, ValueError) and not com_nulo:  # o Python antigo diz o programa com byte nulo por ValueError
        raise erro
    nula = next((p.name for p in sorted(Path(__file__).resolve().parent.glob("*.py")) if com_nulo and tem_byte_nulo(p)), "")
    peca = nula or Path(getattr(erro, "filename", None) or "").name or (f"{erro.name}.py" if getattr(erro, "name", None) else "")
    return (f"FALTA: {f'a peça {peca}' if peca else 'uma peça'} do motor do Delta-11 não carregou ({type(erro).__name__}: {getattr(erro, 'msg', None) or erro}): "
            "rode o instalador com --atualizar (quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`).")


def etapa(raiz: Path, funcao, *args) -> list[str]:
    """As linhas de uma etapa. O arquivo que não se abre e a peça do motor que não carrega viram FALTA e não levam embora as linhas das outras."""
    try:
        return funcao(*args)
    except OSError as erro:
        return [f"FALTA: {nao_abriu(raiz, erro)}"]
    except (ImportError, SyntaxError, ValueError) as erro:
        return [motor_pela_metade(erro)]


def ler_o_registro(arquivo: Path) -> str:
    """O texto de um registro do time, ou vazio quando ele não há ou não se abre."""
    try:
        return arquivo.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def se_abre(arquivo: Path) -> bool:
    """O arquivo existe e se deixa ler. Quem mede o que ele diz pula o que não se abre: `fechados_fora_do_quadro` já o disse em FALTA."""
    try:
        arquivo.read_text(encoding="utf-8", errors="replace")
        return True
    except OSError:
        return False


def registros(pasta: Path, molde: str) -> list[Path]:
    """Os arquivos da pasta com esse nome, em ordem; nenhum quando ela não há ou não se abre (no Python antigo, o `glob` cai aí)."""
    try:
        return [pasta / nome for nome in sorted(fnmatch.filter(os.listdir(pasta), molde))]
    except OSError:
        return []


def ha_arquivo(caminho: Path) -> bool:
    """Há um arquivo ali? Não conseguir olhar levanta OSError: nunca vale como "não há"."""
    try:
        return stat.S_ISREG(caminho.stat().st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False


def ler_a_pasta(pasta: Path) -> tuple[dict[Path, str], list[OSError]]:
    """(o texto de cada `.md` da pasta e das de dentro, o erro de cada arquivo ou pasta que não se abriu)."""
    textos: dict[Path, str] = {}
    fechados: list[OSError] = []
    for onde, pastas, arquivos in os.walk(pasta, onerror=lambda erro: fechados.append(com_o_nome(erro, pasta))):
        pastas.sort()
        for nome in sorted(fnmatch.filter([*pastas, *arquivos], "*.md")):
            caminho = Path(onde) / nome
            try:
                textos[caminho] = ler(caminho)
            except OSError as erro:
                fechados.append(erro)
    return textos, fechados


def registros_fechados(raiz: Path, pasta: Path, relatos: list[Path]) -> list[str]:
    """Uma FALTA para cada registro do quadro, e cada relato da esteira desta camada, que não se abre."""
    _, fechados = ler_a_pasta(pasta)
    esteira = raiz / ".delta-11" / "esteira"
    for abrir, caminho in ((os.listdir, esteira), *((ler, r) for r in relatos)):
        try:
            abrir(caminho)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as erro:
            fechados.append(com_o_nome(erro, caminho))
    return [f"FALTA: {nao_abriu(raiz, erro)}" for erro in fechados]


def fechados_fora_do_quadro(raiz: Path, quadro: str) -> tuple[list[OSError], bool, set[str] | None]:
    """(o erro de cada arquivo que a conferência lê fora da pasta do quadro e que existe sem se abrir, se algum deles é do visual, as páginas que
    o produto serve, ou None quando aqui não se olhou): a Luz, as
    lições, o estado, as regras, os modelos e os valores do motor; as pastas das outras camadas; e, do produto, só o que está no git: os manifestos
    das funcionalidades, `tests/telas.json` e, da Camada 2 em diante no produto com tela, as telas, os estilos e o que diz quais páginas ele serve."""
    delta = raiz / ".delta-11"
    fechados: list[OSError] = []
    do_visual: list[OSError] = []
    def tentar(caminho: Path, abrir=ler, lista=fechados):
        try:
            return abrir(caminho)
        except (FileNotFoundError, NotADirectoryError):
            return None
        except OSError as erro:
            lista.append(com_o_nome(erro, caminho))
            return None
    luz = tentar(delta / "luz.md")
    regras = [n for n in sorted(tentar(delta / "regras", os.listdir) or []) if n == "enderecos.txt" or fnmatch.fnmatch(n, "*.md")]
    for nome in ("licoes.md", f"estado/{sem_a_reabertura(quadro)}.md", "motor/valores.json", "motor/modelos/tamanho.md", "motor/modelos/linha.md",
                 *(f"regras/{n}" for n in regras)):
        tentar(delta / nome)
    camadas_do_quadro(raiz, fechados)
    com_visual = re.match(r"camada-[2-7]", quadro) and luz and produto_com_tela(luz)
    arquivos = [c for c in git(raiz, "ls-files", "-z").split("\0") if c]
    for caminho in arquivos:
        pastas = caminho.split("/")[:-1]
        ficha = caminho.split("/")[-1] == NOME_DO_MANIFESTO and not any(p.startswith(".") or p in PASTAS_FORA_DO_CODIGO_DO_PRODUTO for p in pastas)
        visual = com_visual and caminho.lower().endswith((*ARQUIVOS_DE_TELA, ".htm", *ARQUIVOS_DE_ESTILO)) and _arquivo_do_produto(caminho)
        if (ficha or visual or caminho == "tests/telas.json") and not os.path.isdir(raiz / caminho):
            tentar(raiz / caminho, lista=do_visual if visual else fechados)
    servidas = paginas_servidas(raiz, [c for c in arquivos if _arquivo_do_produto(c)], do_visual) if com_visual else None
    return fechados + do_visual, bool(do_visual), servidas


DATA_DA_ABERTURA = re.compile(r"abert[ao]\W*(?:em\W*)?(\d{4}-\d{2}-\d{2})[ T](\d{2}):(\d{2})", re.IGNORECASE)


def data_fechada(raiz: Path, quadro: str) -> OSError | None:
    """O erro do registro de onde `aberta_em` tiraria a data desta camada, quando ele existe e não se abre: a abertura ou, sem data nela, o
    `quadro.md`. Sem a data, os relatos de uma camada se misturam com os da outra. Camada que não existe não tem erro."""
    pasta = raiz / ".delta-11" / "quadro" / quadro
    try:
        if not DATA_DA_ABERTURA.search(ler(pasta / "abertura.md")[:2000]):
            ler(pasta / "quadro.md")
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as erro:
        return erro
    return None


def aberta_em(raiz: Path, quadro: str) -> str:
    """O carimbo (AAAA-MM-DD-HHMMSS) da abertura: a data que o CRONOS escreve nela ("Aberta: 2026-11-27 15:04"), ou o primeiro
    registro dela no git; vazio se a camada não abriu."""
    arquivo = raiz / ".delta-11" / "quadro" / quadro / "abertura.md"
    texto = ler_o_registro(arquivo)[:2000]
    m = DATA_DA_ABERTURA.search(texto)
    if m:
        return f"{m.group(1)}-{m.group(2)}{m.group(3)}00"
    if not os.path.isfile(arquivo):
        return ""
    tabela = arquivo.parent / "quadro.md"  # sem data na abertura: o primeiro "Começou" das linhas do quadro
    datas = re.findall(r"\|\s*(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})\s*\|", ler_o_registro(tabela))
    if datas:
        return min(f"{d}-{h}{mi}00" for d, h, mi in datas)
    linhas = git(raiz, "log", "--diff-filter=A", "--format=%cd", "--date=format-local:%Y-%m-%d-%H%M%S", "--",
                 f".delta-11/quadro/{quadro}/abertura.md").split()
    return linhas[-1] if linhas else ""


def proxima(quadro: str) -> str:
    m = re.fullmatch(r"camada-([1-6])", quadro)
    return f"camada-{int(m.group(1)) + 1}" if m else ""


def relatos_da_camada(raiz: Path, desde: str, ate: str) -> list[Path]:
    """Os relatos da esteira entre a abertura desta camada e a da seguinte (os carimbos estão no nome de cada relato)."""
    pasta = raiz / ".delta-11" / "esteira"
    relatos = registros(pasta, "*.log")
    def carimbo(r: Path) -> str:
        m = re.search(r"(\d{4}-\d{2}-\d{2})-(\d{6})", r.name)
        return f"{m.group(1)}-{m.group(2)}" if m else ""
    return [r for r in relatos if (not desde or carimbo(r) >= desde) and (not ate or carimbo(r) < ate)]


def o_que_falhou_depois_do_commit(motivo: str) -> str:
    """27/12 (e): do motivo de um ENTROU, a etapa que falhou depois do commit e por quê (ou o encerramento de fora); "" quando nada falhou."""
    achado = re.match(r"commit [0-9a-f]+; (depois do commit falhou a etapa .*?|a esteira foi encerrada de fora .*?)(?:; o que vinha depois| Não entregue|: o que vinha|$)", motivo)
    return achado.group(1).rstrip(" .;") if achado else ""


def veredito_do_relato(nome: str, conteudo: str) -> tuple[str, str]:
    """(ENTROU, RECUSOU ou AGUARDANDO REVISÃO; o motivo), ou ("", "") quando o relato não é de entrega ou foi cortado. Só vale a última linha
    não vazia: a esteira escreve o veredito por último e numa linha só, e o que vem antes traz a saída inteira dos comandos do produto, que
    pode ter linha igual (26/12). A entrega que só esperou o Inspetor não é recusa; antes de 26/12 ela dizia "RECUSOU: falta a revisão do Inspetor".
    Não é entrega o que a esteira diz na segunda linha (`modo: ... (não é entrega)`), a publicação e a conferência do GitHub (pelo nome do relato),
    nem o ENTROU sem commit: antes de 26/12, criar ou retomar uma cópia terminava assim, sem a linha do modo."""
    linhas = [l for l in conteudo.splitlines() if l.strip()]
    achado = re.match(r"(ENTROU|RECUSOU|AGUARDANDO REVISÃO)\b:?\s*(.*)", linhas[-1]) if linhas else None
    if not achado or re.match(r"(publicar|automacao)-\d{4}-", nome) or re.fullmatch(r"modo: --[a-z-]+ \(não é entrega\)", "".join(linhas[1:2])):
        return "", ""
    palavra, motivo = achado.groups()
    if palavra == "ENTROU" and not motivo.startswith("commit ") and not re.search(r"^commit [0-9a-f]+ \(Esteira: entrou\)$", conteudo, re.M):
        return "", ""
    return ("AGUARDANDO REVISÃO" if palavra == "RECUSOU" and motivo.startswith("falta a revisão do Inspetor") else palavra), motivo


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
    for linha in ler_o_registro(tabela).splitlines():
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
    devolucoes = sum(arquivos_de_uma_devolucao(resto) for l in registros(pasta / "linhas", "inspetor-*.md")
                     for resto in re.findall(r"(?im)^\W*Devolver para corre[cç][aã]o[\s*_]*:(.*)$", ler_o_registro(l)))
    bloqueios = sum(1 for l in registros(pasta / "linhas", "selador-*.md") if re.search(r"BLOQUEADO", ler_o_registro(l)))
    vereditos = [(r, *veredito_do_relato(r.name, ler_o_registro(r))) for r in relatos]
    recusas = [r for r, palavra, motivo in vereditos if palavra == "RECUSOU" and not motivo.startswith("teste vermelho")]
    saida.append(f"INFORMA: retrabalho da camada: {len(recusas)} recusa(s) da esteira (sem contar o teste vermelho plantado e o pedido de "
                 f"revisão), {devolucoes} devolução(ões) do Inspetor, {bloqueios} bloqueio(s) do Selador.")
    saida.extend(repetidos_da_camada(pasta, recusas))
    return saida


def carregar_as_medidas():
    especificacao = importlib.util.spec_from_file_location("medidas_do_delta11", Path(__file__).resolve().parent / "medidas.py")
    medidas = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(medidas)
    return medidas


def as_cinco_contas(raiz: Path, quadro: str) -> list[str]:
    """As cinco contas do quadro, que o programa de medidas faz, para o Selador somar no selo."""
    medidas = carregar_as_medidas()
    try:
        texto = medidas.texto_das_contas(medidas.contas(raiz, quadro), medidas.para_rever(raiz))
    except OSError as erro:  # o que não se deixa ler já sai como FALTA nas outras conferências; aqui só não há conta
        return [f"INFORMA: as cinco contas não saíram: não consegui ler {erro.filename or 'um arquivo do quadro'} ({type(erro).__name__})."]
    return [f"INFORMA: {l}" for l in texto.splitlines()]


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
        _, motivo = veredito_do_relato(relato.name, ler_o_registro(relato))
        varios = re.match(r"\d+ problemas nesta entrega, todos de uma vez: (.*)$", motivo)
        partes = re.split(r"\s*\|\s*\(\d+\)\s*|^\(\d+\)\s*", varios.group(1)) if varios else [motivo]
        for parte in {molde_do_motivo(p) for p in partes if p.strip()}:
            vezes[("esteira", parte)].append(relato.name)
    linhas = pasta / "linhas"
    for linha in registros(linhas, "inspetor-*.md"):
        for resto in re.findall(r"(?im)^\W*Devolver para corre[cç][aã]o[\s*_]*:(.*)$", ler_o_registro(linha)):
            vezes[("Inspetor", molde_do_motivo(resto))].append(linha.name)
    for linha in registros(linhas, "selador-*.md"):
        for bloqueio in re.findall(r"^.*\bBLOQUEADO\b.*$", ler_o_registro(linha), re.M):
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


QUADRO_DE_EQUIPE = re.compile(r"funcionalidade-[a-z0-9]+(?:-[a-z0-9]+)*")


def camada_das_equipes(quadro: str) -> bool:
    """A Camada 5 e as reaberturas válidas que a incluem, inclusive as antigas que juntam camadas."""
    return bool(re.fullmatch(r"camada-5(?:-r[1-9][0-9]*)?", quadro)
                or (re.match(r"camada-\d-\d-", quadro) and carregar_os_segredos().tipo_do_quadro(quadro)[0] == "camadas-juntas"))


def conferir_as_equipes(raiz: Path, quadro: str) -> list[str]:
    """O selo da Camada 5 (ou da reaberta, `camada-5-r1`) espera todas as equipes de funcionalidade
    fecharem. Equipe aberta: quadro `funcionalidade-<nome>` com abertura ou quadro escrito, e situação que não é selada,
    encerrada, feita nem parada (a mesma conta da trava e da esteira). Sem quadro de equipe nenhum, não diz nada. O quadro que não se abre é
    FALTA: não dá para dizer que a equipe fechou."""
    if not re.fullmatch(r"camada-5(?:-r[1-9][0-9]*)?", quadro):
        return []
    quadros = raiz / ".delta-11" / "quadro"
    try:
        equipes = sorted(q for q in quadros.iterdir() if QUADRO_DE_EQUIPE.fullmatch(q.name) and q.is_dir() and not q.is_symlink())
    except OSError as erro:
        return [f"FALTA: {nao_abriu(raiz, erro)}"]
    abertas = []
    fechadas = []
    contadas = 0
    for equipe in equipes:
        tabela = equipe / "quadro.md"
        try:
            if not ha_arquivo(equipe / "abertura.md") and not ha_arquivo(tabela):
                continue  # pasta vazia: a equipe nunca abriu, não entra na conta
            texto = ler(tabela) if ha_arquivo(tabela) and not tabela.is_symlink() else ""
        except OSError as erro:
            fechadas.append(f"FALTA: {nao_abriu(raiz, erro)}")
            continue
        contadas += 1
        if not equipe_fechou(texto):
            abertas.append(equipe.name)
    if abertas:
        return [*fechadas, f"FALTA: {len(abertas)} equipe(s) de funcionalidade ainda aberta(s): {', '.join(abertas[:8])}. "
                "Cada uma fecha o próprio quadro com `situação: feita` antes do selo da camada."]
    if fechadas:
        return fechadas
    return [f"OK: as {contadas} equipe(s) de funcionalidade fecharam."] if contadas else []


# ---------------------------------------------------------------- o laudo de segurança (25/12)
# O selo da Camada 6 e o da 7 esperam o laudo em ordem; depois do lançamento (a 7 selada), também o da 5 reaberta, e as de 1 a 4 só avisam.
# Só `conferir` chama isto. Em `camadas_que_devem`, viraria tranca de toda entrega: a regra segura o próximo selo, nunca o trabalho em curso.
PORTA_DO_LAUDO = "python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py laudo"
VERSAO_DO_INSPETOR = re.compile(r"^\W*versão aprovada\s*:(.*)$", re.IGNORECASE)  # a forma que a esteira aceita na linha do Inspetor (`listados`)
# O valor que aprova começa por um código de versão, com ou sem crase, de 7 até as 64 letras do git em SHA-256; o que vem depois dele (a segunda
# parte, um ponto, uma ressalva) não muda a aprovação. `nenhuma`, `não` e `<versão>` não aprovam nada.
CODIGO_DE_VERSAO = re.compile(r"`?[0-9a-f]{7,64}(?!\w)")


def carregar_os_segredos():
    """O `segredos.py` da mesma pasta: a lista única dos nomes de quadro (`tipo_do_quadro`), a mesma da trava e da esteira (27/12)."""
    especificacao = importlib.util.spec_from_file_location("segredos_da_conferencia", Path(__file__).resolve().parent / "segredos.py")
    segredos = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(segredos)
    return segredos


def carregar_o_laudo():
    """O `laudo.py` da mesma pasta. Só se carrega na hora de usar: ele também carrega esta conferência."""
    especificacao = importlib.util.spec_from_file_location("laudo", Path(__file__).resolve().parent / "laudo.py")
    laudo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(laudo)
    return laudo


def setima_selada(raiz: Path) -> bool:
    """O produto já foi lançado: alguma pasta da Camada 7 (a original ou uma reaberta) tem o `selo.md` com SELADO. O selo que não se deixa abrir
    levanta OSError, a não ser que outro já diga SELADO. Conta o selo, com a abertura ou sem ela, como na esteira."""
    quadro = raiz / ".delta-11" / "quadro"
    try:
        nomes = sorted(os.listdir(quadro))
    except (FileNotFoundError, NotADirectoryError):
        return False
    primeiro_erro = None
    for nome in nomes:
        if not re.fullmatch(r"camada-7(-r[1-9][0-9]*)?", nome):
            continue
        try:
            selo = ler(quadro / nome / "selo.md")
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as erro:
            primeiro_erro = primeiro_erro or erro
            continue
        if re.search(r"\bSELADO\b", selo):
            return True
    if primeiro_erro:
        raise primeiro_erro
    return False


def ler_o_json_do_laudo(laudo, raiz: Path, nome: str):
    """(existe, o conteúdo). O conteúdo é None quando não se lê como JSON. O que não se deixa abrir levanta OSError."""
    try:
        return True, json.loads((raiz / laudo.PASTA_DO_LAUDO / nome).read_text(encoding="utf-8"))
    except OSError as erro:
        if laudo.nao_ha(erro):
            return False, None
        raise
    except (ValueError, RecursionError):
        return True, None


def laudo_na_forma(laudo, gravado) -> bool:
    """O `laudo.json` tem os campos que o `montar` grava? Só o número e a gravidade dos achados saem daqui para a tela."""
    if not isinstance(gravado, dict) or not isinstance(gravado.get("versao"), str) or not re.fullmatch(r"[0-9a-f]{40}", gravado["versao"]):
        return False
    achados, arquivos = gravado.get("achados"), gravado.get("arquivos_da_auditoria")
    return (isinstance(achados, list) and isinstance(arquivos, list) and isinstance(gravado.get("nao_testado"), list)
            and all(isinstance(a, dict) and re.fullmatch(r"(inspetor|destruidor)-[0-9]+-[0-9]+", str(a.get("numero")))
                    and a.get("gravidade") in list(laudo.GRAVIDADES.values()) for a in achados)
            and all(isinstance(a, str) for a in arquivos))


def sem_a_reabertura(quadro: str) -> str:
    """O nome da camada sem o `-r<n>` da reaberta. `pedido-<nome>` não tem reabertura: o nome dele fica inteiro, mesmo com `-r` no meio."""
    return re.sub(r"^(camada-[1-7](?:-[1-7])*)-r[1-9][0-9]*$", r"\1", quadro)


def ordem_da_reabertura(nome: str) -> int:
    """`camada-<N>` é 0 e `camada-<N>-r<n>` é <n>: a ordem das reabertas é a do número (a de texto põe `-r9` depois de `-r10`)."""
    return int(nome.split("-r")[1]) if "-r" in nome else 0


def alcanca_a_quinta(quadro: str) -> bool:
    """O quadro é da Camada 5, de uma equipe dela, ou uma pasta antiga que junta camadas e passa pela 5 (`camada-4-5-r1`, `camada-3-6`)?"""
    if quadro.startswith(("camada-5", "funcionalidade-")):
        return True
    junta = re.fullmatch(r"camada-([1-7](?:-[1-7])+)(?:-r[1-9][0-9]*)?", quadro)
    numeros = [int(n) for n in junta.group(1).split("-")] if junta else []
    return bool(numeros) and min(numeros) <= 5 <= max(numeros)


def aprovacoes_na_quinta(raiz: Path, numeros: set[int]) -> list[tuple[int, str]]:
    """[(número, arquivo)] de cada `Versão aprovada:` que um INSPETOR destes números escreveu num quadro que alcança a Camada 5. As linhas
    das cópias, que a esteira guarda em `candidatas/<cópia>-inspetor-<n>.md`, contam igual. A pasta que não se abre levanta OSError: a
    aprovação que pode estar lá não passa calada."""
    def o_que_tem(pasta: Path) -> list[Path]:
        try:
            return sorted(pasta.iterdir())
        except (FileNotFoundError, NotADirectoryError):
            return []

    achadas = []
    for quadro in o_que_tem(raiz / ".delta-11" / "quadro"):
        if not alcanca_a_quinta(quadro.name):
            continue
        for pasta, forma in ((quadro / "linhas", r"inspetor-(\d+)\.md"), (quadro / "candidatas", r".+-inspetor-(\d+)\.md")):
            for arquivo in o_que_tem(pasta):
                achado = re.fullmatch(forma, arquivo.name)
                if not achado or int(achado.group(1)) not in numeros:
                    continue
                ditas = [VERSAO_DO_INSPETOR.match(l.strip()) for l in ler(arquivo).splitlines()]
                if any(d and CODIGO_DE_VERSAO.match(d.group(1).strip()) for d in ditas):
                    achadas.append((int(achado.group(1)), arquivo.relative_to(raiz).as_posix()))
    return achadas


def olhar_o_laudo(laudo, raiz: Path, versao: str, faltas: list[str], avisos: list[str]) -> None:
    """Põe em `faltas` o que nega o selo e em `avisos` as linhas que só informam. Do achado sai o número e a gravidade, nunca o resumo nem o lugar."""
    if not versao:
        faltas.append("não há versão entregue para conferir com o laudo de segurança (sem git, sem commit, ou com mudança do produto fora da "
                      "esteira): entregue o que mudou e confira de novo.")
    achados, tortas = laudo.ler_os_achados(raiz)
    decisoes, _ = laudo.ler_as_decisoes(raiz)  # as recusas são as mesmas
    existe, gravado = ler_o_json_do_laudo(laudo, raiz, "laudo.json")
    if not existe:
        faltas.append("não há laudo de segurança desta versão: o CRONOS pede a auditoria com `sh esteira auditoria` e, com os achados escritos, "
                      f"o ATLAS roda `{PORTA_DO_LAUDO} montar`.")
    elif not laudo_na_forma(laudo, gravado):
        faltas.append(f"o laudo.json do laudo de segurança não se lê como deve: o ATLAS roda `{PORTA_DO_LAUDO} montar` de novo.")
    else:
        if versao and versao not in laudo.versoes_validas(raiz):
            faltas.append(f"o laudo é da versão {gravado['versao'][:12]} e o produto mudou sem ser correção de achado (agora é a {versao[:12]}): peça "
                          "a auditoria desta versão com `sh esteira auditoria` e, com os achados escritos, o ATLAS roda "
                          f"`{PORTA_DO_LAUDO} montar`.")
        de_agora = {a["numero"]: a for a in achados}
        mudaram = [a for a in gravado["achados"]
                   if any(de_agora.get(a["numero"], {}).get(campo) != a.get(campo) for campo in ("gravidade", "assunto", "onde", "resumo"))]
        if mudaram:
            faltas.append(f"{len(mudaram)} achado(s) mudaram ou sumiram desde o laudo: {numero_e_gravidade(mudaram)}: o ATLAS roda "
                          f"`{PORTA_DO_LAUDO} montar` de novo.")
        auditores = {int(m.group(1)) for a in gravado["arquivos_da_auditoria"] if (m := re.fullmatch(r"achados/(?:.+-)?inspetor-([0-9]+)\.md", a))}
        # Quem escreveu achado depois do `montar` também audita esta versão. O achado que o laudo já tem pode ser de uma auditoria antiga: o autor
        # dele pode ter aprovado depois, numa Camada 5 reaberta, e não é acusado por isso.
        do_laudo = {a["numero"] for a in gravado["achados"]}
        auditores |= {int(m.group(1)) for a in achados if a["numero"] not in do_laudo and (m := re.fullmatch(r"(?:.+-)?inspetor-([0-9]+)-[0-9]+", a["numero"]))}
        for numero, onde in aprovacoes_na_quinta(raiz, auditores):
            faltas.append(f"quem audita não pode ter aprovado versão na Camada 5: o inspetor-{numero} auditou e aprovou em {onde}. "
                          "A auditoria é de um INSPETOR com número que nunca aprovou nela.")
        if gravado["nao_testado"]:
            avisos.append(f"INFORMA: {len(gravado['nao_testado'])} item(ns) não testado(s) na auditoria de segurança: estão em "
                          f"{laudo.PASTA_DO_LAUDO}/laudo.json.")
    faltas.extend(f"linha recusada no laudo de segurança: {torta}." for torta in tortas)
    hoje = date.today()
    abertos = [a for a in achados if laudo.situacao(a, decisoes, hoje) == "aberto"]
    if abertos:
        faltas.append(f"{len(abertos)} achado(s) de segurança em aberto: {numero_e_gravidade(abertos)}. Cada um se corrige e se reconfere, ou "
                      "recebe a decisão dele no laudo.")
    if not faltas:
        avisos.insert(0, f"OK: o laudo de segurança vale para a versão {versao[:12]}, sem achado em aberto.")


def numero_e_gravidade(achados: list[dict]) -> str:
    return ", ".join(f"{a['numero']} ({a['gravidade']})" for a in achados)


def olhar_a_versao_final(laudo, raiz: Path, versao: str, faltas: list[str], avisos: list[str]) -> None:
    _, gravada = ler_o_json_do_laudo(laudo, raiz, "versao-final.json")
    if not versao:
        faltas.append(f"a versão final não foi conferida: o ATLAS roda `{PORTA_DO_LAUDO} versao-final` depois da entrega.")
    elif not isinstance(gravada, dict) or gravada.get("versao") != versao:
        faltas.append(f"a versão final não foi conferida na versão {versao[:12]}: o ATLAS roda `{PORTA_DO_LAUDO} versao-final`.")
    else:
        bibliotecas = gravada.get("bibliotecas")
        de_biblioteca = bibliotecas.get("avisos") if isinstance(bibliotecas, dict) else None
        if not isinstance(de_biblioteca, list):
            faltas.append(f"o versao-final.json do laudo de segurança não se lê como deve: o ATLAS roda `{PORTA_DO_LAUDO} versao-final` de novo.")
            return
        avisos.append(f"OK: a versão final foi conferida na versão {versao[:12]}.")
        if de_biblioteca:
            avisos.append(f"INFORMA: {len(de_biblioteca)} aviso(s) de biblioteca na versão final: estão em {laudo.PASTA_DO_LAUDO}/versao-final.json.")


def conferir_o_laudo(raiz: Path, quadro: str) -> list[str]:
    """O laudo de segurança e a versão final, nos quadros que os pedem. Só lê: quem monta o laudo é o ATLAS."""
    nome = re.fullmatch(r"camada-([1-7])(?:-r[1-9][0-9]*)?", quadro)
    if not nome:
        return []
    numero = int(nome.group(1))
    marca = "INFORMA" if numero <= 4 else "FALTA"
    sem_o_selo: list[str] = []
    try:
        lancado = setima_selada(raiz)
    except OSError as erro:
        lancado = False
        sem_o_selo = [f"{marca}: não sei se a Camada 7 está selada: {nao_abriu(raiz, erro)}"]
    if numero < 6 and not lancado:
        return sem_o_selo
    faltas: list[str] = []
    avisos: list[str] = []
    try:
        laudo = carregar_o_laudo()
    except FileNotFoundError:  # dito como o `import laudo` de outra etapa o diz: a mesma peça sai uma vez só
        faltas.append(motor_pela_metade(ModuleNotFoundError("No module named 'laudo'", name="laudo")).removeprefix("FALTA: "))
    except OSError as erro:
        faltas.append(nao_abriu(raiz, erro))
    except (ImportError, SyntaxError, ValueError) as erro:
        faltas.append(motor_pela_metade(erro).removeprefix("FALTA: "))
    else:
        try:
            versao = laudo.versao_entregue(raiz)  # nunca a `versao_do_codigo` daqui: a do laudo não conta o motor nem as instruções
            olhar_o_laudo(laudo, raiz, versao, faltas, avisos)
            if numero == 7 or lancado:
                olhar_a_versao_final(laudo, raiz, versao, faltas, avisos)
        except OSError as erro:
            faltas.append(f"não consegui abrir {laudo.onde_nao_abriu(erro, raiz)} ({type(erro).__name__}): {o_que_houve(erro)}")
    return sem_o_selo + [f"{marca}: {falta}" for falta in faltas] + avisos


# ---------------------------------------------------------------- o uso com pessoas próximas e o lançamento
# F1: o selo da 6 espera o "sim" do dono ao uso com pessoas próximas, gravado pelo ATLAS depois do laudo. F2: a mudança pedida no uso vira
# pedido próprio, nunca brief novo na 5 selada. F3: a 7 só sela com as camadas de 1 a 6 seladas. Só lê.
SIM_DO_USO = "Uso com pessoas próximas: aprovado pelo dono"


PAINEL = Path(__file__).resolve().parent / "painel.py"


class PainelComErro(Exception):
    """O painel.py não carregou ou errou ao contar as seladas: vira FALTA, nunca derruba a conferência."""


def camadas_seladas(raiz: Path) -> list[int]:
    """As camadas seladas pela mesma regra do painel (`painel.camadas_seladas`): de cada camada vale a pasta mais nova, e a reabertura
    aberta tira o selo dela e das de cima. Carregado na hora, como o laudo."""
    return do_painel(lambda painel: painel.camadas_seladas(raiz))


def do_painel(uso):
    try:
        especificacao = importlib.util.spec_from_file_location("painel", PAINEL)
        painel = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(painel)
        return uso(painel)
    except OSError as erro:
        if erro.filename is None:
            erro.filename = str(PAINEL)
        raise
    except Exception as erro:  # qualquer outro erro do painel: dito, sem quebrar
        raise PainelComErro(f"FALTA: o painel.py errou ao contar as camadas seladas ({type(erro).__name__}: "
                            f"{' '.join(str(erro).split())[:200]}); o ATLAS reinstala o Delta-11 neste produto.") from erro


def quando_entrou(raiz: Path, caminho: Path) -> str:
    """O minuto (AAAA-MM-DD-HHMM, hora local) em que o brief entrou: o do primeiro commit, se está no git; senão, a hora de gravação. O motor
    nunca grava os briefs no git, e um clone só traz o que está no git: o brief de fora do histórico só existe na pasta onde foi gravado."""
    from datetime import datetime
    linhas = git(raiz, "log", "--diff-filter=A", "--format=%cd", "--date=format-local:%Y-%m-%d-%H%M", "--",
                 caminho.relative_to(raiz).as_posix()).split()
    if linhas:
        return linhas[-1]
    return datetime.fromtimestamp(os.stat(caminho).st_mtime).strftime("%Y-%m-%d-%H%M")


def brief_novo_no_uso(pasta_selada: bool, entrou: str, primeira_abertura_da_6: str, commit_do_brief: str, commit_do_selo: str,
                      selo_antes_do_brief: bool, gravacao_do_brief: int, gravacao_do_selo: int) -> bool:
    """O brief é novo no uso (FALTA) só se entrou depois da primeira abertura da 6 e depois do selo da própria pasta. A pasta sem selo
    (reabertura aberta) não acusa. Brief no git: o selo no git e o commit dele antes do do brief; o selo fora do git, não se sabe e não acusa.
    Brief fora do git: a hora de gravação dele maior que a do selo."""
    if not pasta_selada or not primeira_abertura_da_6 or entrou <= primeira_abertura_da_6:
        return False
    if commit_do_brief:
        return bool(commit_do_selo) and commit_do_brief != commit_do_selo and selo_antes_do_brief
    return gravacao_do_brief > gravacao_do_selo


def commit_do_selo(raiz: Path, selo: Path, selado) -> str:
    """O primeiro commit em que o `selo.md` passou a dizer SELADO; vazio se o git não tem."""
    rel = selo.relative_to(raiz).as_posix()
    return next((c for c in git(raiz, "log", "--reverse", "--format=%H", "--", rel).split() if selado.search(git(raiz, "show", f"{c}:{rel}"))), "")


def montado_em(raiz: Path, laudo: Path) -> str:
    """O minuto do laudo (AAAA-MM-DD-HHMM): o `montado_em` escrito nele pelo `laudo.py`; no laudo de antes desse campo, o commit da versão
    auditada (o laudo vem depois dele). O laudo fica fora do git do produto: não há histórico dele."""
    try:
        gravado = json.loads(ler(laudo) or "{}")
    except ValueError:  # o laudo quebrado, o `conferir_o_laudo` acusa
        gravado = {}
    gravado = gravado if isinstance(gravado, dict) else {}
    m = re.match(r"(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})", str(gravado.get("montado_em") or ""))
    if m:
        return f"{m.group(1)}-{m.group(2)}{m.group(3)}"
    versao = str(gravado.get("versao") or "")
    return git(raiz, "show", "-s", "--format=%cd", "--date=format-local:%Y-%m-%d-%H%M", versao).strip() if re.fullmatch(r"[0-9a-f]{7,64}", versao) else ""


def conferir_o_uso(raiz: Path, quadro: str) -> list[str]:
    nome = re.fullmatch(r"camada-([567])(?:-r[1-9][0-9]*)?", quadro)
    if not nome:
        return []
    numero, saida = int(nome.group(1)), []
    try:
        seladas = camadas_seladas(raiz)
        if numero == 7:
            sem_selo = [f"Camada {n}" for n in range(1, 7) if n not in seladas]
            saida.append(f"FALTA: a Camada 7 só liga as chaves para todos e publica com as de 1 a 6 seladas; sem selo: {', '.join(sem_selo)}."
                         if sem_selo else "OK: as Camadas 1 a 6 estão seladas.")
            return saida
        pastas = registros(raiz / ".delta-11" / "quadro", "camada-*")
        aberturas = [a[:15] for a in (aberta_em(raiz, p.name) for p in pastas if re.fullmatch(r"camada-6(-r[1-9][0-9]*)?", p.name)) if a]
        novos = []
        selado = do_painel(lambda painel: painel.SELADO) if aberturas else None
        for p in (p for p in pastas if aberturas and re.fullmatch(r"camada-5(-r[1-9][0-9]*)?", p.name)):
            selo = p / "selo.md"
            if not selado.search(ler_o_registro(selo)):
                continue  # a reabertura aberta: o brief dela é o trabalho da reabertura
            s = commit_do_selo(raiz, selo, selado)
            for b in registros(p / "briefs", "*.md"):
                linhas = git(raiz, "log", "--diff-filter=A", "--no-renames", "--format=%H", "--", b.relative_to(raiz).as_posix()).split()
                c = linhas[-1] if linhas else ""
                if brief_novo_no_uso(True, quando_entrou(raiz, b), min(aberturas), c, s,
                                     bool(c and s) and git(raiz, "merge-base", s, c).strip() == s,
                                     os.stat(b).st_mtime_ns, os.stat(selo).st_mtime_ns):
                    novos.append(b.name)
        if novos:
            saida.append(f"FALTA: mudança pedida no uso vira pedido próprio (.delta-11/quadro/pedido-<nome>/), não brief novo na Camada 5 "
                         f"selada: {', '.join(novos[:8])}.")
        if numero == 6:
            tabela = raiz / ".delta-11" / "quadro" / quadro / "quadro.md"
            texto = ler(tabela) if ha_arquivo(tabela) else ""
            linha = next((l for l in texto.splitlines() if "ATLAS" in l and SIM_DO_USO in l), "")
            data = re.search(r"(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})", linha)
            laudo = raiz / ".delta-11" / "laudo-de-seguranca" / "laudo.json"
            do_laudo = montado_em(raiz, laudo) if ha_arquivo(laudo) else ""
            if not data:
                saida.append(f"FALTA: a linha do ATLAS `{SIM_DO_USO}`, com a data, no quadro.md da Camada 6: o dono convida as pessoas próximas "
                             "depois do laudo e diz o sim dele.")
            elif not ha_arquivo(laudo):
                saida.append("FALTA: sem o laudo.json, o sim do dono não tem com o que comparar: o uso com pessoas próximas vem depois do laudo.")
            elif not do_laudo:
                saida.append("FALTA: o laudo.json não diz quando foi montado: o ATLAS roda o laudo de novo, e o sim do dono vem depois dele.")
            elif f"{data.group(1)}-{data.group(2)}{data.group(3)}" < do_laudo:  # por minuto: o mesmo minuto não é antes
                saida.append("FALTA: o convite veio antes do laudo: o uso com pessoas próximas recomeça depois do laudo, e o ATLAS grava o sim de novo.")
            else:
                saida.append("OK: o dono aprovou o uso com pessoas próximas.")
    except OSError as erro:
        saida.append(f"FALTA: {nao_abriu(raiz, erro)}")
    except PainelComErro as erro:
        saida.append(str(erro))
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


def de_cima_sem_selo(raiz: Path, quadro: str) -> list[str]:
    """As pastas das camadas de cima da reaberta que ainda não têm selo. Sem conseguir ler um selo, nenhuma: o lado seguro, em que o arquivo
    fora da esteira continua FALTA."""
    reaberta = re.fullmatch(r"camada-([1-7])-r[1-9][0-9]*", quadro)
    if not reaberta:
        return []
    quadros = raiz / ".delta-11" / "quadro"
    try:
        return [nome for numero, nomes in camadas_do_quadro(raiz).items() if numero > int(reaberta.group(1)) for nome in nomes
                if not (ha_arquivo(quadros / nome / "selo.md")
                        and re.search(r"SELAD", (quadros / nome / "selo.md").read_text(encoding="utf-8", errors="replace")))]
    except OSError:
        return []


def conferir(raiz: Path, quadro: str) -> list[str]:
    saida: list[str] = []
    def acrescentar(linhas: list[str]) -> None:  # o mesmo arquivo sem leitura, ou a mesma peça do motor, se diz uma vez só
        saida.extend(l for l in linhas if not (l.startswith("FALTA: ") and l in saida))
    pasta = raiz / ".delta-11" / "quadro" / quadro
    junta = re.fullmatch(r"camada-[1-7](-[1-7])+(-r[1-9][0-9]*)?", quadro)
    if not junta and not re.fullmatch(r"camada-[1-7](-r[1-9][0-9]*)?|pedido-[a-z0-9-]+", quadro):
        return [f"FALTA: o quadro {quadro} não existe em .delta-11/quadro/."]
    try:
        existe = stat.S_ISDIR(pasta.stat().st_mode)
    except (FileNotFoundError, NotADirectoryError):
        existe = False
    except OSError as erro:
        return [f"FALTA: {nao_abriu(raiz, erro)}"]
    if not existe:
        return [f"FALTA: o quadro {quadro} não existe em .delta-11/quadro/."]
    if junta:
        return [f"FALTA: a pasta {quadro} junta camadas, e cada camada tem a pasta e o selo dela: reabra cada uma pelo nome dela "
                "(por exemplo `camada-5-r1`)."]
    relatos = relatos_da_camada(raiz, aberta_em(raiz, quadro), aberta_em(raiz, proxima(quadro)) if proxima(quadro) else "")
    saida.extend(registros_fechados(raiz, pasta, relatos))
    sem_data = [erro for erro in (data_fechada(raiz, quadro), data_fechada(raiz, proxima(quadro))) if erro]
    fora_do_quadro, visual_incompleto, servidas = fechados_fora_do_quadro(raiz, quadro)
    for erro in (*sem_data, *fora_do_quadro):
        acrescentar([f"FALTA: {nao_abriu(raiz, erro)}"])
    fechados = {Path(os.path.relpath(erro.filename, raiz)).as_posix() for erro in fora_do_quadro}
    try:
        abertura = (pasta / "abertura.md").read_text(encoding="utf-8", errors="replace")
        saida.append("OK: a abertura existe." if abertura else "FALTA: a abertura da camada.")
    except (FileNotFoundError, NotADirectoryError):
        abertura = ""
        saida.append("FALTA: a abertura da camada.")
    except OSError:
        abertura = ""  # `registros_fechados` já disse que ela não se abre
    porte = tamanho(abertura)
    saida.append(f"INFORMA: tamanho na abertura: {porte or 'não achei'}.")
    if abertura:
        acrescentar(etapa(raiz, conferir_os_sinais, raiz, quadro, abertura))

    regras = raiz / ".delta-11" / "regras"
    textos = sorted(regras.glob("*.md")) if regras.is_dir() else []
    if textos and all(se_abre(t) for t in textos):
        total = sum(palavras(t.read_text(encoding="utf-8", errors="replace")) for t in textos)
        limite = limite_das_regras(raiz) if porte == "pequeno" else None
        if limite is None:
            saida.append(f"INFORMA: regras do produto com {total} palavras.")
        else:
            saida.append(f"{'OK' if total <= limite else 'FALTA'}: regras do produto com {total} palavras (limite do pequeno: {limite}).")
    if re.match(r"camada-[2-7]", quadro):
        acrescentar(conferir_os_rotulos(raiz, com_o_ataque=False))

    enderecos = regras / "enderecos.txt"
    if se_abre(enderecos):
        linhas = [l.split() for l in enderecos.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip() and not l.lstrip().startswith("#")]
        vazias, sem_olhar = [], []
        for territorio in (l for l in linhas if len(l) >= 2):
            try:
                (raiz / territorio[1]).stat()
            except (FileNotFoundError, NotADirectoryError, ValueError):
                vazias.append(" ".join(territorio[:2]))
            except OSError as erro:
                if getattr(erro, "winerror", None) == 123:  # no Windows, o nome que não pode existir (`src/*`)
                    vazias.append(" ".join(territorio[:2]))
                    continue
                sem_olhar.append(" ".join(territorio[:2]))
                acrescentar([f"FALTA: {nao_abriu(raiz, da_pasta_fechada(erro, raiz / territorio[1]))}"])
        saida.append(f"INFORMA: {len(linhas)} territórios declarados em enderecos.txt"
                     + (f"; ainda sem arquivo: {', '.join(vazias)}" if vazias else "")
                     + (f"; não deu para olhar: {', '.join(sem_olhar)}" if sem_olhar else "")
                     + ("." if vazias or sem_olhar else "; todos com arquivo."))
    elif quadro.startswith("camada-") and quadro[7:8] not in ("1",) and not fechados & {".delta-11/regras", ".delta-11/regras/enderecos.txt"}:
        saida.append("FALTA: .delta-11/regras/enderecos.txt (os territórios do time).")

    vereditos = [(r, *veredito_do_relato(r.name, ler_o_registro(r))) for r in relatos]
    entrou, recusou, esperou = ([v for v in vereditos if v[1] == palavra] for palavra in ("ENTROU", "RECUSOU", "AGUARDANDO REVISÃO"))
    saida.append(f"INFORMA: esteira nesta camada: {len(entrou)} ENTROU, {len(recusou)} RECUSOU, {len(esperou)} AGUARDANDO REVISÃO "
                 "(toda entrada passou pela aprovação do Inspetor: a esteira só aceita assim).")
    for r, _, motivo in entrou:  # 27/12 (e): o que falhou depois do commit fica à vista, não só no relato
        if o_que_falhou_depois_do_commit(motivo):
            saida.append(f"INFORMA: {r.name} entrou e depois falhou: {o_que_falhou_depois_do_commit(motivo)}.")
    vermelho = [r for r, _, motivo in recusou if motivo.startswith("teste vermelho")]
    if quadro.startswith("camada-2") and not (vermelho and sem_data):  # sem a data de uma das duas, o relato pode ser da outra camada
        saida.append(f"OK: a esteira recusou o teste vermelho plantado ({vermelho[0].name})." if vermelho
                     else "FALTA: nenhum relato desta camada mostra a esteira recusando o teste vermelho plantado.")

    sujos = [l[3:] for l in git(raiz, "status", "--porcelain", "--untracked-files=all").splitlines()
             if l[3:] and not l[3:].startswith(DE_FORA_DO_PRODUTO)]
    # Uma camada reaberta (`camada-2-r2`) com uma camada de cima ainda aberta, parada: o que está na pasta sem entrar é, em geral, o trabalho
    # pausado da de cima, não da reaberta (08/12: a 2 reaberta foi acusada pelas entregas pausadas da 5). Vira INFORMA, com o nome dela.
    de_cima = de_cima_sem_selo(raiz, quadro)
    if sujos and de_cima:
        saida.append(f"INFORMA: na pasta, sem entrar pela esteira, {', '.join(sujos[:8])}: com {', '.join(de_cima)} ainda aberta, é trabalho dela "
                     "parado; não conta para esta camada reaberta.")
    else:
        saida.append(f"FALTA: produto na pasta sem entrar pela esteira: {', '.join(sujos[:8])}." if sujos
                     else "OK: nada do produto ficou na pasta sem entrar pela esteira.")

    if quadro.startswith("camada-3"):
        saida.extend(conferir_as_copias(raiz))

    tabela = pasta / "quadro.md"
    try:
        linhas_do_quadro = tabela.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        linhas_do_quadro = None  # não há, ou não se abre: sem ler, não dá para dizer que ninguém está trabalhando
    if linhas_do_quadro is not None:
        abertas = [l for l in linhas_do_quadro
                   if l.startswith("|") and re.search(r"\|\s*trabalhando\s*\|?\s*$", l)
                   and not re.search(r"linhas/selador-\d+\.md|^\|\s*\W*selo\b", l, re.IGNORECASE)]  # o próprio selo, que roda esta conferência (08/12)
        saida.append(f"FALTA: {len(abertas)} linha(s) do quadro ainda trabalhando." if abertas else "OK: nenhuma linha do quadro trabalhando.")

    saida.extend(conferir_as_equipes(raiz, quadro))
    acrescentar(etapa(raiz, ao_fechar, raiz, quadro))  # pedido e quebra do ataque sem destino
    acrescentar(conferir_o_laudo(raiz, quadro))
    acrescentar(conferir_o_uso(raiz, quadro))

    saida.extend(gargalo_e_retrabalho(pasta, relatos))
    saida.extend(as_cinco_contas(raiz, quadro))

    estado = raiz / ".delta-11" / "estado" / f"{sem_a_reabertura(quadro)}.md"
    if se_abre(estado):
        texto_do_estado = estado.read_text(encoding="utf-8", errors="replace")
        saida.append(f"INFORMA: arquivo de estado com {palavras(texto_do_estado)} palavras.")
        saida.extend(conferir_o_estado(texto_do_estado, relatos))
    saida.extend(comparar_o_peso(raiz, quadro))
    acrescentar(conferir_tamanhos_e_sem_depois(raiz, pasta, estado))
    acrescentar(etapa(raiz, check_amendments, raiz))
    das_telas: list[OSError] = []
    acrescentar(etapa(raiz, conferir_a_experiencia, raiz, quadro, das_telas))  # na Camada 1 reaberta, ela lê o selo das outras pastas da 1
    for erro in das_telas:
        acrescentar([f"FALTA: {nao_abriu(raiz, erro)}"])
    das_fichas = conferir_as_funcionalidades(raiz)
    if any(f.split("/")[-1] == NOME_DO_MANIFESTO for f in fechados):
        das_fichas = [l for l in das_fichas if not l.startswith("OK")]  # ela só viu parte das funcionalidades
    saida.extend(das_fichas)
    if re.match(r"camada-[2-7]", quadro):  # da Camada 2 em diante, onde as bibliotecas já foram escolhidas
        do_visual = etapa(raiz, conferir_as_pecas_do_visual, raiz, servidas)
        if visual_incompleto:  # "não achei" não vale sem ter lido tudo
            do_visual = [l for l in do_visual if not l.startswith(("OK: nenhuma peça crua", "FALTA: a barra de rolagem"))]
        acrescentar(do_visual)
    return saida


def ler_os_valores(raiz: Path) -> dict:
    arquivo = raiz / ".delta-11" / "motor" / "valores.json"
    try:
        import json
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def tokens(texto: str) -> int:
    """A conta do relógio (`relogio.py`): caracteres ÷ 4."""
    return round(len(texto) / 4)


COMECO_DE_AVISO = re.compile(r"\W{0,4}PARA\s+([^:<\n]{2,40}):")


def avisos_de(texto: str) -> list[tuple[str, int]]:
    """[(destinatário, linhas)] de cada aviso de um quadro ou de uma linha: o aviso começa em `PARA <PAPEL>:` e vai até a linha em
    branco, o título ou o aviso seguinte. O molde ainda sem preencher (`PARA <PAPEL>:`) não conta."""
    achados: list[tuple[str, int]] = []
    para, linhas = "", 0
    for linha in [*texto.splitlines(), ""]:
        comeco = COMECO_DE_AVISO.match(linha)
        if para and (comeco or not linha.strip() or linha.startswith("#")):
            achados.append((para, linhas))
            para, linhas = "", 0
        if comeco:
            para, linhas = comeco.group(1).split("(")[0].strip()[:24], 1
        elif para:
            linhas += 1
    return achados


def aviso_de_produto(texto: str, molde: set[str]) -> str:
    """O que o Construtor escreveu na seção `## Aviso de produto` da linha dele, sem as frases do molde que ficaram sem preencher."""
    dentro, corpo = False, []
    for linha in texto.splitlines():
        if linha.startswith("## "):
            dentro = linha[3:].strip().lower().startswith("aviso de produto")
        elif dentro and linha.strip() and linha.strip() not in molde:
            corpo.append(linha.strip())
    return "\n".join(corpo)


def conferir_os_avisos(raiz: Path, pasta: Path, aviso_max: int, produto_max: int) -> list[str]:
    """A lei Tamanhos nos recados: cada aviso (`PARA <PAPEL>:`, no quadro e nas linhas) contra `aviso_max`, e cada aviso de produto
    (a seção da linha do Construtor) contra `produto_max`. INFORMA, não FALTA: o recado comprido não é um dos seis casos que bloqueiam
    o selo; o CRONOS vê quem escreveu demais e a medida."""
    arquivos = [a for a in [pasta / "quadro.md", *registros(pasta / "linhas", "*.md")] if os.path.isfile(a)]
    modelo = raiz / ".delta-11" / "motor" / "modelos" / "linha.md"
    molde = {l.strip() for l in ler_o_registro(modelo).splitlines()}
    saida, compridos, pesados, avisos, produtos = [], [], [], 0, 0
    for arquivo in arquivos:
        texto = ler_o_registro(arquivo)
        for para, linhas in avisos_de(texto):
            avisos += 1
            if aviso_max and linhas > aviso_max:
                compridos.append(f"{arquivo.name} (PARA {para}, {linhas} linhas)")
        escrito = aviso_de_produto(texto, molde) if arquivo.name != "quadro.md" else ""
        if escrito:
            produtos += 1
            if produto_max and tokens(escrito) > produto_max:
                pesados.append(f"{arquivo.name} (cerca de {tokens(escrito)} tokens)")
    if aviso_max and avisos:
        saida.append(f"INFORMA: aviso acima de `aviso_max` ({aviso_max} linhas; o aviso diz o quê, onde e o que falta): {'; '.join(compridos[:8])}." if compridos
                     else f"OK: nenhum aviso do quadro e das linhas passa de `aviso_max` ({aviso_max} linhas; {avisos} lido(s)).")
    if produto_max and produtos:
        saida.append(f"INFORMA: aviso de produto acima de `produto_max` ({produto_max} tokens; ele diz o que fez, onde está e o que ficou sem fazer): "
                     f"{'; '.join(pesados[:8])}." if pesados
                     else f"OK: nenhum aviso de produto das linhas passa de `produto_max` ({produto_max} tokens; {produtos} lido(s)).")
    return saida


ORDEM_DOS_TAMANHOS = ["pequeno", "medio", "grande"]
NOME_DO_TAMANHO = {"pequeno": "pequeno", "medio": "médio", "grande": "grande"}


def sinais_do_modelo(raiz: Path) -> tuple[list[str], list[str]]:
    """Os nomes dos sinais (a tabela `| Sinal | Sim quando |` do modelo do tamanho instalado no produto) e os que sozinhos dão grande
    (os citados na frase `**Grande:**`). Um fato, um lugar: os nomes moram no modelo, não aqui."""
    modelo = raiz / ".delta-11" / "motor" / "modelos" / "tamanho.md"
    texto = ler(modelo) if modelo.is_file() else ""
    nomes, dentro = [], False
    for linha in texto.splitlines():
        colunas = [c.strip() for c in linha.strip().strip("|").split("|")]
        if linha.startswith("|") and colunas[0] == "Sinal":
            dentro = True
        elif dentro and not linha.startswith("|"):
            break
        elif dentro and colunas[0] and not set(colunas[0]) <= set("-: "):
            nomes.append(colunas[0])
    grande = re.search(r"\*\*Grande:\*\*([^\n]*)", texto)
    fortes = [n for n in nomes if grande and re.search(rf"\b{re.escape(n)}\b", grande.group(1))]
    return nomes, fortes


def respostas_dos_sinais(texto: str, nomes: list[str], a_primeira_vale: bool = False) -> dict[str, str]:
    """{sinal: "sim" | "não" | ""} das linhas que começam pelo nome de um sinal (item de lista ou linha de tabela) e trazem a resposta
    logo depois dos dois-pontos ou da barra. Sem "sim" nem "não" no começo ("a confirmar"), o sinal fica sem resposta. Na abertura vale
    a última medição; na Luz, a primeira depois do item do tamanho."""
    respostas: dict[str, str] = {}
    for linha in texto.splitlines():
        for nome in nomes:
            achado = re.match(rf"[\s|>*\-•\d.)]*[*_`]*{re.escape(nome)}[*_`]*\s*[:|]\s*(.*)", linha, re.IGNORECASE)
            if not achado or (a_primeira_vale and nome in respostas):
                continue
            resposta = re.match(r"[\s*_`(]*(sim|n[ãa]o)\b", achado.group(1), re.IGNORECASE)
            if resposta:
                respostas[nome] = "sim" if resposta.group(1).lower() == "sim" else "não"
            else:
                respostas.setdefault(nome, "")
    return respostas


def conferir_os_sinais(raiz: Path, quadro: str, abertura: str, com_a_luz: bool = True) -> list[str]:
    """A regra do modelo do tamanho, por programa: o tamanho que a abertura declara cobre o que os sinais com "sim" dão (na própria
    abertura e, com `com_a_luz`, no item do tamanho da Luz). Só o tamanho declarado MENOR que o dos sinais é FALTA: o produto seguiria
    pelo caminho errado (sem o ARQUITETO, sem as candidatas). Sinal sem resposta conta como "não" e sai como aviso. O texto com menos
    da metade dos sinais não traz a medição: nas outras camadas a abertura só copia o tamanho da Luz."""
    nomes, fortes = sinais_do_modelo(raiz)
    medio_max = ler_os_valores(raiz).get("valores", {}).get("sinais_medio_max", [0])[0]
    if not nomes or not medio_max:
        o_que_ha = []
        for arquivo, dado, tem in ((".delta-11/motor/modelos/tamanho.md", "a tabela dos sinais", nomes),
                                   (".delta-11/motor/valores.json", "`sinais_medio_max`", medio_max)):
            try:
                ler(raiz / arquivo)
            except (FileNotFoundError, NotADirectoryError):
                o_que_ha.append(f"sem {arquivo}")
            except OSError:
                return []  # `fechados_fora_do_quadro` já disse que ele não se abre
            else:
                o_que_ha.extend([] if tem else [f"{arquivo} não traz {dado}"])
        return [f"INFORMA: {' e '.join(o_que_ha)} (rode o instalador com --atualizar): os sinais do tamanho não foram conferidos."]
    fontes = [("na abertura", respostas_dos_sinais(abertura, nomes))]
    luz = raiz / ".delta-11" / "luz.md"
    if com_a_luz and se_abre(luz):
        texto = luz.read_text(encoding="utf-8", errors="replace")
        item = re.search(r"^.*\btamanho\b", texto, re.IGNORECASE | re.MULTILINE)  # o item "O tamanho" do modelo da Luz
        fontes.append(("na Luz", respostas_dos_sinais(texto[item.start():], nomes, a_primeira_vale=True) if item else {}))
    # o maior tamanho que a abertura declara: quem mediu de novo no meio da camada escreve o tamanho novo abaixo do antigo
    ditos = [("medio" if d.lower().startswith("m") else d.lower()) for d in re.findall(r"tamanho\W*:?\W*(pequeno|m[eé]dio|grande)", abertura, re.IGNORECASE)]
    declarado = max(ditos, key=ORDEM_DOS_TAMANHOS.index) if ditos else ""
    saida = []
    for onde, respostas in fontes:
        if len(respostas) * 2 <= len(nomes):  # menos da metade dos sinais: o texto não traz a medição (uma linha solta com o nome de um sinal não é ela)
            if onde == "na abertura" and quadro == "camada-1":
                saida.append("INFORMA: não achei na abertura as respostas dos sinais do tamanho (o modelo do tamanho pede cada sinal com sim ou não).")
            continue
        sem_resposta = [n for n in nomes if not respostas.get(n)]
        if sem_resposta:
            saida.append(f"INFORMA: sinal do tamanho sem \"sim\" ou \"não\" {onde}: {', '.join(sem_resposta)}.")
        acesos = [n for n in nomes if respostas.get(n) == "sim"]
        calculado = "grande" if any(n in fortes for n in acesos) or len(acesos) > medio_max else ("medio" if acesos else "pequeno")
        if not declarado:
            saida.append(f"INFORMA: os sinais {onde} dão {NOME_DO_TAMANHO[calculado]}, e a abertura não declara o tamanho.")
        elif ORDEM_DOS_TAMANHOS.index(declarado) < ORDEM_DOS_TAMANHOS.index(calculado):
            saida.append(f"FALTA: a abertura declara o tamanho {NOME_DO_TAMANHO[declarado]}, e os sinais com \"sim\" {onde} ({', '.join(acesos)}) dão "
                         f"{NOME_DO_TAMANHO[calculado]} pelo modelo do tamanho (`.delta-11/motor/modelos/tamanho.md`): o produto segue pelo caminho maior.")
        elif declarado != calculado and not sem_resposta:
            saida.append(f"INFORMA: a abertura declara o tamanho {NOME_DO_TAMANHO[declarado]}, maior que o que os sinais {onde} dão ({NOME_DO_TAMANHO[calculado]}).")
        else:
            saida.append(f"OK: o tamanho declarado ({NOME_DO_TAMANHO[declarado]}) cobre os sinais {onde} ({len(acesos)} com \"sim\").")
    return saida


def light_amendments(raiz: Path) -> list[dict]:
    """O caderno de emendas, pelo mesmo leitor da trava. A importação fica aqui: a esteira carrega este arquivo sozinho, e não chega a esta conta."""
    aqui = str(Path(__file__).resolve().parent)
    if aqui not in sys.path:
        sys.path.insert(0, aqui)
    import registro_de_cronos
    return registro_de_cronos.read_amendments(raiz)


def check_amendments(raiz: Path) -> list[str]:
    """O caderno de emendas da Luz: só tem emenda (arquivo comum com o nome dela); toda emenda diz a situação; a aberta e a feita têm o sim do dono, o texto novo (no `Acrescenta:`, ou no `Troca:` com o trecho trocado, nunca nos dois; antes do sim, o erro aqui só INFORMA) e a camada (a aberta com o sim vazio só
    espera por ele: INFORMA); a aberta de uma camada já selada tem um quadro aberto que a construa; e as linhas `Pedido novo:` antigas saem da
    Luz quando uma emenda a ajusta (FALTA com a emenda aberta; depois de feita a Luz está fechada: INFORMA). O trecho trocado que
    não está na Luz só INFORMA. A substituída e a recusada não são acusadas de nada."""
    notebook = light_amendments(raiz)
    saida = []
    not_amendments = [e["name"] for e in notebook if not e["is_amendment"]]
    if not_amendments:
        saida.append(f"FALTA: arquivo do caderno que não vale como emenda: {', '.join(not_amendments)}. "
                     "A emenda é um arquivo comum com o nome `<AAAA-MM-DD>-<nome-curto>.md`, direto na pasta `.delta-11/luz/emendas/`, "
                     "e `luz/` e `emendas/` são pastas comuns, que se conseguem abrir; nada disso pode ser ligação simbólica ou junção do Windows. O ATLAS o corrige.")
    amendments = [e for e in notebook if e["is_amendment"]]
    without_situation = [e["name"] for e in amendments if not e["situation"]]
    if without_situation:
        saida.append("FALTA: emenda sem `Situação:` válida (`aberta`, `feita`, `substituída` ou `recusada`): "
                     f"{', '.join(without_situation)}. Sem ela, numa linha só e fora de bloco de código, a emenda não vale; o ATLAS a corrige.")
    awaiting = [e["name"] for e in amendments if e["open"] and e["awaiting_approval"]]
    if awaiting:
        saida.append(f"INFORMA: emenda à espera do sim do dono: {', '.join(awaiting)}. Até o sim, nada se constrói nem se troca por ela.")
    without_approval = [e["name"] for e in amendments if (e["open"] or e["done"]) and not e["approved"] and e["name"] not in awaiting]
    if without_approval:
        saida.append(f"FALTA: emenda sem `Sim do dono: <AAAA-MM-DD HH:MM>`, com data que existe e já chegou, não vale: {', '.join(without_approval)}. "
                     "Mostre ao dono o trecho novo (e o velho, na troca) e espere a resposta.")
    without_text = [e["name"] for e in amendments if (e["open"] and e["approved"] or e["done"]) and not e["has_text"]]
    if without_text:
        saida.append(f"FALTA: emenda sem o texto novo na própria linha do `Acrescenta:` ou do `Troca:`: {', '.join(without_text)}. "
                     "O texto na linha de baixo não é lido nem contado; na que só tira um trecho da Luz, `Troca: retirado`. O ATLAS a corrige.")
    for contradiction, problem, remedy in (
            ("both_texts", "com `Acrescenta:` e `Troca:` preenchidos juntos",
             "deixe só um dos dois: `Troca:`, se ela muda um trecho da Luz; `Acrescenta:`, se só acrescenta"),
            ("text_in_wrong_field", "com `Trecho da Luz trocado:` e o texto novo no `Acrescenta:`",
             "passe o texto para o `Troca:`; se ela só acrescenta, tire a linha do trecho"),
            ("no_old_excerpt", "com `Troca:` e sem `Trecho da Luz trocado:`",
             "copie da Luz o trecho velho para essa linha; se ela só acrescenta, passe o texto para o `Acrescenta:`")):
        contradictory = [e for e in amendments if e["contradiction"] == contradiction]
        valid = [e["name"] for e in contradictory if e["open"] and e["approved"] or e["done"]]
        drafts = [e["name"] for e in contradictory if e["open"] and not e["approved"]]  # sem o sim é rascunho: avisa, e não trava ninguém
        if valid:
            saida.append(f"FALTA: emenda {problem}: {', '.join(valid)}. ATLAS, {remedy}. Até lá, ela não abre a Luz.")
        if drafts:
            saida.append(f"INFORMA: emenda {problem}: {', '.join(drafts)}. ATLAS, {remedy}, antes de a mostrar ao dono.")
    without_layer = [e["name"] for e in amendments if (e["open"] or e["done"]) and e["approved"] and not e["layer"]]
    if without_layer:
        saida.append(f"FALTA: emenda sem `Camada mais baixa atingida:` de 1 a 7: {', '.join(without_layer)}: "
                     "o CRONOS (no grande, o ARQUITETO) diz a camada, e o ATLAS a grava.")

    def is_sealed(nome: str) -> bool:
        seal = raiz / ".delta-11" / "quadro" / nome / "selo.md"
        return ha_arquivo(seal) and "SELAD" in ler(seal)

    import registro_de_cronos  # já no caminho: a leitura do caderno acabou de usá-lo
    waiting_layers = {e["layer"] for e in amendments if e["open"] and e["approved"] and e["layer"]}
    closed_folders: list[OSError] = []  # `fechados_fora_do_quadro` já disse cada uma; da camada dela não dá para saber se está selada
    layers = camadas_do_quadro(raiz, closed_folders) if waiting_layers else {}
    unknown_layers = {Path(erro.filename).name.split("-r")[0] for erro in closed_folders}
    sealed_layers = set()
    for numero in sorted(waiting_layers):  # só os selos das camadas que uma emenda aberta espera: o de outra, sem leitura, não é assunto do caderno
        nomes = layers.get(numero, []) if f"camada-{numero}" not in unknown_layers else []
        try:
            if any(map(is_sealed, nomes)) and not any(not is_sealed(nome) and registro_de_cronos.quadro_aberto(raiz, nome) for nome in nomes):
                sealed_layers.add(numero)
        except OSError as erro:
            saida.append(f"FALTA: {nao_abriu(raiz, erro)}")
    left_open = [f"{e['name']} (Camada {e['layer']})" for e in amendments if e["open"] and e["approved"] and e["layer"] in sealed_layers]
    if left_open:
        saida.append(f"FALTA: emenda aberta de camada já selada, sem quadro aberto para ela: {', '.join(left_open)}: "
                     "se só troca palavras, nada reabre: o ATLAS troca a Luz e a marca `Situação: feita`; se há o que construir, o CRONOS reabre a camada; "
                     "se já foi construída, o ATLAS a marca `Situação: feita`.")
    luz = raiz / ".delta-11" / "luz.md"
    light_text = unicodedata.normalize("NFC", ler_o_registro(luz))  # sem leitura, `fechados_fora_do_quadro` já a disse em FALTA

    def is_in_light(excerpt: str) -> bool:
        words = " ".join(excerpt.strip(" \"'`“”").split())
        return bool(words) and words in " ".join(light_text.split())

    def only_removes(new_excerpt: str) -> bool:
        return bool(re.fullmatch(r"retirado[.]?", new_excerpt.strip(" \"'`“”"), re.IGNORECASE))  # a palavra sozinha: o trecho sai da Luz e nada entra

    missing_excerpt = [e["name"] for e in amendments if e["open"] and e["approved"] and e["changes_light"] and not only_removes(e["new_excerpt"])
                       and not is_in_light(e["old_excerpt"]) and not is_in_light(e["new_excerpt"])]  # com o texto novo na Luz, a troca já foi feita
    if light_text and missing_excerpt:
        saida.append(f"INFORMA: emenda com um `Trecho da Luz trocado:` que não está na Luz: {', '.join(missing_excerpt)}. "
                     "O ATLAS copia da Luz o trecho certo e o mostra de novo ao dono.")
    old_requests = sum(l.startswith("Pedido novo:") for l in light_text.splitlines())
    changing_light = [e for e in amendments if e["changes_light"] and (e["open"] and e["approved"] or e["done"])]
    if old_requests and changing_light:
        saida.append(f"{'FALTA' if any(e['open'] for e in changing_light) else 'INFORMA'}: a Luz ainda tem {old_requests} linha(s) `Pedido novo:`; "
                     "o ATLAS as passa para `.delta-11/luz/emendas/` enquanto uma emenda aberta ajusta a Luz.")
    return saida


def conferir_tamanhos_e_sem_depois(raiz: Path, pasta: Path, estado: Path) -> list[str]:
    """As leis Tamanhos e Sem depois, por programa: a Luz, as regras do produto e cada brief dentro do limite de
    valores.md; nenhuma palavra proibida no arquivo de estado, no quadro, nas linhas nem no selo. O único jeito de deixar algo de fora
    é o "decidido não fazer"."""
    dados = ler_os_valores(raiz)
    valores, proibidas = dados.get("valores", {}), dados.get("palavras_proibidas", [])
    if not valores:
        try:
            ler(raiz / ".delta-11" / "motor" / "valores.json")
            o_que_ha = ".delta-11/motor/valores.json não traz os valores"
        except (FileNotFoundError, NotADirectoryError):
            o_que_ha = "sem .delta-11/motor/valores.json"
        except OSError:
            return []  # `fechados_fora_do_quadro` já disse que ele não se abre
        return [f"INFORMA: {o_que_ha} (rode o instalador com --atualizar): os tamanhos e o \"sem depois\" não foram conferidos."]
    por_pagina = valores.get("palavras_por_pagina", [500])[0]
    saida = []
    def limite(nome: str) -> int:
        numero, unidade = valores.get(nome, [0, ""])
        return numero * por_pagina if unidade.startswith("pág") else numero  # "páginas" vira palavras; "palavras" fica como está
    luz = raiz / ".delta-11" / "luz.md"
    def a_conta_da_luz() -> list[str]:
        # A Luz e as emendas feitas que só acrescentam contam juntas. Cobra onde a Luz ou o caderno é ajustado (a Camada 1 e a camada que uma
        # emenda aberta com o sim atinge, também reabertas); os outros quadros, e os das equipes, não esperam.
        amendments = light_amendments(raiz)
        done_texts = [e["text"] for e in amendments if e["counts_words"]]
        total = palavras(luz.read_text(encoding="utf-8", errors="replace")) + sum(palavras(text) for text in done_texts)
        board = re.fullmatch(r"camada-([1-7])(?:-r[1-9][0-9]*)?", pasta.name)
        light_is_open = board and any(int(board.group(1)) == layer
                                      for layer in (1, *(e["layer"] for e in amendments if e["open"] and e["approved"])))
        counted = f", contada{'s' if len(done_texts) > 1 else ''} {len(done_texts)} emenda{'s' if len(done_texts) > 1 else ''} feita{'s' if len(done_texts) > 1 else ''}" if done_texts else ""
        return [f"{'OK' if total <= limite('luz_max') else 'FALTA' if light_is_open else 'INFORMA'}: a Luz com {total} palavras{counted} (limite `luz_max`: {limite('luz_max')})."]
    if se_abre(luz) and limite("luz_max"):
        saida.extend(etapa(raiz, a_conta_da_luz))
    regras = raiz / ".delta-11" / "regras"
    abertura = pasta / "abertura.md"
    porte = tamanho(ler_o_registro(abertura))
    partes = sorted(regras.glob("*.md")) if regras.is_dir() else []
    if not all(se_abre(p) for p in partes):  # a conta pela metade não vale: a parte que não se abre já saiu em FALTA
        partes = []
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
    if se_abre(licoes) and limite("licoes_max"):  # o curador do produto (19/12): o Documentador apaga a lição velha e mantém o caderno curto
        # INFORMA, não FALTA: o Documentador escreve as lições depois do selo; o caderno grande não é um dos seis casos que bloqueiam o selo
        total = palavras(licoes.read_text(encoding="utf-8", errors="replace"))
        saida.append(f"{'OK' if total <= limite('licoes_max') else 'INFORMA'}: as lições do produto com {total} palavras (limite `licoes_max`: "
                     f"{limite('licoes_max')}{'' if total <= limite('licoes_max') else '; o Documentador apaga as velhas e junta as parecidas'}).")
    if se_abre(estado) and limite("estado_max"):
        # INFORMA, não FALTA: `estado_max` é referência de tamanho (valores.md), e o Documentador escreve o estado depois do selo
        total = tokens(estado.read_text(encoding="utf-8", errors="replace"))
        saida.append(f"{'OK' if total <= limite('estado_max') else 'INFORMA'}: o arquivo de estado com cerca de {total} tokens (referência `estado_max`: "
                     f"{limite('estado_max')}{'' if total <= limite('estado_max') else '; o Documentador encurta, preservando o sentido das decisões e o critério literal'}).")
    saida.extend(conferir_os_avisos(raiz, pasta, limite("aviso_max"), limite("produto_max")))
    grandes = [b.name for b in registros(pasta / "briefs", "*.md")
               if limite("brief_max") and palavras(ler_o_registro(b)) > limite("brief_max")]
    if grandes:
        saida.append(f"FALTA: brief acima de `brief_max` ({limite('brief_max')} palavras): {', '.join(grandes)}.")
    textos, fechados = ler_a_pasta(pasta)
    try:
        textos[estado] = estado.read_text(encoding="utf-8", errors="replace")
    except (FileNotFoundError, NotADirectoryError):
        pass
    except OSError as erro:
        fechados.append(erro)
    achadas = []
    for texto, conteudo in textos.items():
        minusculo = conteudo.lower()
        for palavra in proibidas:
            if re.search(rf"\b{re.escape(palavra.lower())}s?\b", minusculo):
                achadas.append(f"'{palavra}' em {texto.relative_to(raiz).as_posix()}")
    # INFORMA, não FALTA: a palavra solta não é um dos seis casos que bloqueiam o selo; o CRONOS a troca pelo decidido não fazer ou a tira.
    if achadas:
        saida.append(f"INFORMA: palavra de deixar para depois (a saída é o decidido não fazer; o CRONOS decide): {'; '.join(achadas[:8])}.")
    elif not fechados:  # com um registro sem leitura, "nenhuma" não vale
        saida.append("OK: nenhuma palavra de deixar para depois no quadro, nas linhas, no selo nem no arquivo de estado.")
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
ARQUIVOS_DE_ESTILO = (".css", ".scss", ".sass", ".less")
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


def anotar_o_fechado(erro: OSError, fechados: list[OSError] | None) -> None:
    """Põe o erro na lista de quem a pediu, menos o do arquivo que não há e o da pasta com nome de arquivo."""
    if fechados is not None and not isinstance(erro, (FileNotFoundError, NotADirectoryError)) and not os.path.isdir(erro.filename):
        fechados.append(erro)


def _ha_arquivo_na_tela(caminho: Path, fechados: list[OSError] | None) -> bool:
    """Há um arquivo ali? Com a lista `fechados`, o que não se deixa olhar entra nela, pelo nome da pasta que não se abriu. Sem ela, vale o
    `is_file()`: a tranca da esteira, que não a pede, responde como sempre."""
    if fechados is None:
        return caminho.is_file()
    try:
        return ha_arquivo(caminho)
    except ValueError:  # caminho com byte nulo: não há
        return False
    except OSError as erro:
        if erro.errno != errno.ENAMETOOLONG and getattr(erro, "winerror", None) != 123:  # o nome que o sistema não aceita também não há
            fechados.append(da_pasta_fechada(erro, caminho))
        return False


def _mesmo_arquivo(um: Path, outro: Path) -> bool:
    try:
        return os.path.samefile(um, outro)
    except OSError:
        return False


def paginas_servidas(raiz: Path, arquivos: list[str], fechados: list[OSError] | None = None) -> set[str]:
    """As páginas `.html` que o aplicativo serve: a de entrada e as que ela alcança por link, mais as que o código ou a configuração citam
    pelo caminho (o `vite.config` de várias páginas, um roteador), e as que essas alcançam. Uma página solta fora disso, mesmo na mesma
    pasta de uma servida, é cópia histórica (a issue #17). Em `fechados` entra o erro de cada arquivo que ela lê e que não se abre."""
    paginas = {c for c in arquivos if c.lower().endswith((".html", ".htm"))}
    if not paginas:
        return set()
    codigo = ""
    for c in arquivos:
        if c.lower().endswith(CODIGO + (".json", ".vue", ".svelte")) and not c.lower().endswith((".html", ".htm")):
            try:
                codigo += ler(raiz / c)[:200_000] + "\n"
            except OSError as erro:
                anotar_o_fechado(erro, fechados)
    entradas = entradas_da_tela(raiz, fechados) + sorted(c for c in paginas if re.search(r"(?<![\w./-])\.?/?" + re.escape(c) + r"(?![\w-])", codigo))
    textos, _ = tela_carregada(raiz, entradas, fechados)
    abertas = {c.relative_to(raiz).as_posix() for c in textos if c.suffix.lower() in (".html", ".htm")}
    # o link pode dizer a página por outro nome: outra caixa das letras, no Windows e no Mac, ou um atalho para ela
    return abertas & paginas | {p for p in paginas - abertas if any(_mesmo_arquivo(raiz / p, raiz / a) for a in abertas - paginas)}


def conferir_as_pecas_do_visual(raiz: Path, servidas: set[str] | None = None) -> list[str]:
    """No produto com tela: nenhuma peça crua do navegador no código do produto (cada achado com o arquivo e a linha, e a peça da base
    que a substitui) e a barra de rolagem com o estilo do produto em algum CSS. O campo de arquivo escondido (`hidden` ou `sr-only`),
    que a peça `Arquivo` aciona, é o único cru permitido. A peça criada por função (`h('select')`, `createElement('dialog')`, o
    `type` posto depois) conta como a escrita (a issue #18); escondido é `hidden`, `sr-only`, `visually-hidden` ou `display: none`. Produto de terminal, ou Luz sem o tipo, não confere nada aqui.
    `servidas` são as páginas que o produto serve, quando quem chama já as procurou."""
    luz = raiz / ".delta-11" / "luz.md"
    if not luz.is_file() or not produto_com_tela(ler(luz)):
        return []
    arquivos = [c for c in git(raiz, "ls-files", "-z").split("\0") if c and _arquivo_do_produto(c)]
    if servidas is None:
        servidas = paginas_servidas(raiz, arquivos)
    achados, tem_barra = [], False
    for caminho in arquivos:
        baixo = caminho.lower()
        if not baixo.endswith(ARQUIVOS_DE_TELA + ARQUIVOS_DE_ESTILO):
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
       "(todo o visual pelas peças da biblioteca); o rótulo das regras, em `.delta-11/motor/modelos/preparacao-da-camada.md` (o passo 3), e a linha do ataque, em `.delta-11/motor/modelos/linha.md` (Relato)",
}


def camadas_do_quadro(raiz: Path, fechadas: list[OSError] | None = None) -> dict[int, list[str]]:
    """Cada número de camada que existe no quadro, com as pastas dela (a original e as reabertas, `camada-1-r1`), em ordem. Com `fechadas`, a
    pasta que não se deixa olhar fica de fora e entra nela com o erro; sem ela, o Python antigo levanta e o novo responde que a camada não há."""
    quadro = raiz / ".delta-11" / "quadro"
    achadas: dict[int, list[str]] = {}
    try:
        nomes = sorted(os.listdir(quadro)) if quadro.is_dir() else []
    except OSError as erro:
        if fechadas is None:
            raise
        fechadas.append(com_o_nome(erro, quadro))
        nomes = []
    for nome in nomes:
        achado = re.fullmatch(r"camada-([1-7])(?:-r([1-9][0-9]*))?", nome)
        pasta = quadro / nome
        if achado and fechadas is not None:
            try:
                os.listdir(pasta)
                for registro in ("abertura.md", "quadro.md"):
                    ha_arquivo(pasta / registro)
            except (FileNotFoundError, NotADirectoryError):
                continue
            except OSError as erro:
                erro.filename = str(pasta)
                fechadas.append(erro)
                continue
        if achado and pasta.is_dir() and ((pasta / "abertura.md").is_file() or (pasta / "quadro.md").is_file()):
            achadas.setdefault(int(achado.group(1)), []).append(nome)
    for numero in achadas:
        achadas[numero].sort(key=ordem_da_reabertura)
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
            conferido += conferir_os_rotulos(raiz, com_o_ataque=True)  # 28/12: cada regra com rótulo e com a sua linha no ataque
        # 23/12: o tamanho declarado menor que os sinais da própria abertura (só ela: a Luz que cresceu depois não cobra o que já funciona)
        abertura = raiz / ".delta-11" / "quadro" / achadas[numero][-1] / "abertura.md"
        if abertura.is_file():
            conferido += conferir_os_sinais(raiz, achadas[numero][-1], abertura.read_text(encoding="utf-8", errors="replace"), com_a_luz=False)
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


def telas_marcadas(pasta: Path, fechados: list[OSError] | None = None) -> set[str]:
    """Os nomes das telas marcadas com `data-tela` no código de uma pasta (a marca que o teste das telas procura). Em `fechados` entra o erro
    de cada pasta que não se abre."""
    marcas: set[str] = set()
    if not pasta.is_dir():
        return marcas
    for onde, pastas, arquivos in os.walk(pasta, onerror=None if fechados is None else fechados.append):
        pastas[:] = [p for p in pastas if p != "node_modules"]  # as peças baixadas não têm tela do produto
        for arquivo in arquivos:
            if Path(arquivo).suffix in CODIGO_DE_TELA:
                marcas.update(MARCA_DA_TELA.findall(ler(Path(onde, arquivo))))
    return marcas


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


def _achar(pasta: Path, de: Path, endereco: str, raizes: tuple[Path, ...] = (), fechados: list[OSError] | None = None) -> Path | None:
    """O arquivo que um endereço local da tela aponta: relativo a quem aponta, ou à raiz (à `public/` e à pasta das páginas de entrada,
    em `raizes`) quando começa por `/`; nos programas, também sem a extensão e como pasta com `index`; `@/` é `src/`. O caminho
    sai sem `..`, como o git o escreve; o endereço que leva para fora da pasta não vale. Em `fechados` entra o que não se deixou olhar."""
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
        try:
            relativo = Path(os.path.relpath(base, pasta))
        except ValueError:  # no Windows, em outra unidade
            continue
        if relativo.parts[:1] == ("..",):
            continue
        base = pasta / relativo
        for candidato in [base] + [base.with_name(base.name + e) for e in CODIGO + (".css",)] + [base / ("index" + e) for e in CODIGO]:
            try:
                if _ha_arquivo_na_tela(candidato, fechados) and candidato.resolve().is_relative_to(pasta.resolve()):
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


def tela_carregada(pasta: Path, entradas: list[str], fechados: list[OSError] | None = None) -> tuple[dict[Path, str], set[Path]]:
    """Os arquivos de estilo e de código que a tela carrega a partir das páginas de entrada, seguindo cada link, estilo, programa e
    importação local; e as imagens que ela aponta. Em `fechados` entra o erro de cada arquivo ou pasta do caminho que não se abre."""
    textos: dict[Path, str] = {}
    imagens: set[Path] = set()
    fila = [pasta / e for e in entradas if _ha_arquivo_na_tela(pasta / e, fechados)]
    raizes = tuple(dict.fromkeys(e.parent for e in fila))  # a página de entrada numa subpasta (`site/index.html`): `/` é essa pasta
    while fila:
        atual = fila.pop()
        if atual in textos:
            continue
        try:
            texto = ler(atual)
        except OSError as erro:
            anotar_o_fechado(erro, fechados)
            continue
        textos[atual] = texto
        for endereco in _apontados(texto, atual.suffix.lower()):
            alvo = _achar(pasta, atual, endereco, raizes, fechados)
            if alvo is None:
                continue
            if alvo.suffix.lower() in IMAGEM:
                imagens.add(alvo)
            elif alvo.suffix.lower() in ESTILO + CODIGO + (".vue", ".svelte") and alvo not in textos:
                fila.append(alvo)
    return textos, imagens


PASTAS_DAS_PAGINAS = ("public", "src", "app", "pages", "site", "web", "www")


def entradas_da_tela(pasta: Path, fechados: list[OSError] | None = None) -> list[str]:
    """A primeira página, relativa à pasta: `inicio.html` (a das direções soltas), `index.html` (a das bases e dos produtos com programa
    de montar) ou, num produto que já existe sem nenhuma das duas, as páginas soltas. Procura na raiz e, sem nada nela, um nível abaixo,
    nas pastas onde as páginas costumam morar (a issue #8: num produto com as páginas em `src/` ou `site/`, a lista vinha vazia, as
    fontes e a logomarca passavam sem conferência e o produto que já existe era tratado como novo). Com a lista
    `fechados`, a pasta que não se deixa olhar entra nela e não se responde nada: a primeira página pode ser a de dentro dela."""
    if not pasta.is_dir():
        return []
    lugares = [(pasta, "")] + [(pasta / nome, nome + "/") for nome in PASTAS_DAS_PAGINAS if (pasta / nome).is_dir()]
    for lugar, prefixo in lugares:
        for nome in ("inicio.html", "index.html"):
            antes = len(fechados or ())
            try:
                if _ha_arquivo_na_tela(lugar / nome, fechados):
                    return [prefixo + nome]
            except OSError as erro:
                raise da_pasta_fechada(erro, lugar / nome)
            if len(fechados or ()) > antes:
                return []
    for lugar, prefixo in lugares:
        if fechados is not None:
            try:
                os.listdir(lugar)
            except OSError as erro:
                fechados.append(com_o_nome(erro, lugar))
                return []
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


def fontes_carregadas(pasta: Path, arquivos: dict[Path, str], fechados: list[OSError] | None = None) -> set[str]:
    """As fontes que chegam de verdade ao navegador: `@font-face` com o arquivo existente (ou um endereço da internet), o link de um serviço
    de fontes (`family=`), `@fontsource` e `next/font`."""
    carregadas = set()
    for caminho, texto in arquivos.items():
        for bloco in re.findall(r"@font-face\s*\{([^}]*)\}", texto, re.I):
            familia = re.search(r"font-family\s*:\s*([^;]+)", bloco, re.I)
            enderecos = re.findall(r"url\(\s*[\"']?([^\"')]+)", bloco, re.I)
            if familia and any(e.startswith(("http:", "https:", "//", "data:")) or _achar(pasta, caminho, e if e.startswith(("/", ".")) else "./" + e,
                                                                                                                     fechados=fechados)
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


def conferir_as_fontes(pasta: Path, nivel: str, quem: str, fechados: list[OSError] | None = None) -> list[str]:
    """Toda fonte que a tela pede está carregada; sem isso o navegador põe a reserva dele no lugar. O que não se abre entra em `fechados`, e aí
    não se acusa: a fonte pode estar nele."""
    antes = len(fechados or ())
    arquivos, _ = tela_carregada(pasta, entradas_da_tela(pasta, fechados), fechados)
    carregadas = fontes_carregadas(pasta, arquivos, fechados)
    if len(fechados or ()) > antes:
        return []
    soltas = sorted(nome for chave, nome in fontes_citadas(arquivos).items() if chave not in carregadas)
    if soltas:
        return [dizer_regra_nova(nivel, f"{quem} pede fontes que não carrega (o navegador põe outra no lugar e a cara quebra): {', '.join(soltas)}. "
                                        "Carregue cada uma pelo link do serviço de fontes ou pelo arquivo dela num `@font-face`.")]
    return []


def conferir_a_cara_do_produto(raiz: Path, direcao: Path, nivel: str, fechados: list[OSError] | None = None) -> list[str]:
    """No produto que já existe, a direção muda a disposição e guarda a cara: a tela original (as páginas da direção que o produto também
    tem, ou a primeira página dele) carrega fontes e logomarca; a direção carrega as mesmas. O que não se abre
    entra em `fechados`, e aí não se acusa."""
    antes = len(fechados or ())
    da_direcao, imagens_da_direcao = tela_carregada(direcao, entradas_da_tela(direcao, fechados), fechados)
    comuns = [c.relative_to(direcao).as_posix() for c in da_direcao if c.suffix.lower() in (".html", ".htm")
              and _ha_arquivo_na_tela(raiz / c.relative_to(direcao), fechados)]
    original, imagens_originais = tela_carregada(raiz, comuns or entradas_da_tela(raiz, fechados), fechados)
    carregadas_no_original = fontes_carregadas(raiz, original, fechados)
    carregadas_na_direcao = fontes_carregadas(direcao, da_direcao, fechados)
    if len(fechados or ()) > antes:
        return []
    pedidas = {chave: nome for chave, nome in fontes_citadas(original).items() if chave in carregadas_no_original}
    saida = []
    largadas = sorted(nome for chave, nome in pedidas.items() if chave not in carregadas_na_direcao)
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
    texto = ler(rodadas) if rodadas.is_file() else ""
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
    texto = ler(arquivo) if arquivo.is_file() else ""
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
    texto = ler(rodadas) if rodadas.is_file() else ""
    secao = re.search(r"^##\s+Notas\s*$(.*?)(?=^#|\Z)", texto, re.M | re.S | re.I)
    notas: dict[str, list[tuple[int, int]]] = {}
    for linha in secao.group(1).splitlines() if secao else []:
        m = re.match(r"\s*[-*]\s+([a-z0-9][a-z0-9-]*):.*?design\s+(\d+).*?originalidade\s+(\d+)", linha, re.I)
        if m:
            notas.setdefault(m.group(1), []).append((int(m.group(2)), int(m.group(3))))
    return notas


def conferir_o_sorteio_as_fotos_e_as_notas(raiz: Path, direcao: Path, nivel: str, sorteio: dict, notas: dict, produto_novo: bool,
                                          fechados: list[OSError] | None = None) -> list[str]:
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
        antes = len(fechados or ())
        carregadas = fontes_carregadas(direcao, tela_carregada(direcao, entradas_da_tela(direcao, fechados), fechados)[0], fechados)
        soltas = [partes[k] for k in ("titulo", "texto") if partes.get(k) and _nome_da_fonte(partes[k]) not in carregadas]
        if soltas and len(fechados or ()) == antes:  # sem ler tudo, não se sabe o que ela carrega
            saida.append(dizer_regra_nova(nivel, f"a direção {nome} não carrega as fontes que o sorteio deu a ela: {', '.join(soltas)}."))
    if (direcao / "package.json").is_file():
        fotos = direcao / "test-results" / "capturas"
        telas = sorted(telas_marcadas(direcao / "src", fechados))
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
        formato = re.fullmatch(r"camada-([1-7])(?:-[1-7])?(?:-r[1-9][0-9]*)?", pasta.name)
        if not formato:
            continue
        selo = pasta / "selo.md"
        if int(formato.group(1)) >= 2 or (selo.is_file() and re.search(r"\bSELADO\b", ler(selo))):
            return True
    return False


def mudada_depois(pasta: Path, momento: float) -> bool:
    return any(a.stat().st_mtime > momento for a in pasta.rglob("*") if a.is_file() and "node_modules" not in a.parts)


def separar_as_direcoes(raiz: Path, pasta: Path, quadro: str, texto_da_luz: str, fechados: list[OSError] | None = None) -> tuple[list[Path], list[Path]]:
    """(direções, história) em `.delta-11/luz/amostras/` (issue #5, 16/12). Na primeira vez da Camada 1, toda pasta com tela é direção.
    Depois que ela passou, a pasta das amostras é também a mesa de desenho das telas novas (Camada 3 em diante), e as coleções que
    nascem ali não são direções: direção é a escolhida pela Luz, a que tem linha no sorteio ou nota em `rodadas.md`, e, numa Camada 1
    reaberta, a que mudou depois que ela abriu. O resto é história. A escolhida conta sempre, também sem tela, para que falte a prova dela."""
    com_tela = sorted(d for d in pasta.iterdir() if d.is_dir() and d.name != "node_modules" and not d.name.startswith(".")
                      and ((d / "package.json").is_file() or entradas_da_tela(d, fechados))) if pasta.is_dir() else []
    escolhida = direcao_escolhida(raiz, texto_da_luz)
    if not a_camada_1_ja_passou(raiz):
        return sorted(set(com_tela) | ({escolhida} if escolhida else set())), []
    registradas = set(ler_o_sorteio(raiz)) | set(ler_as_notas(pasta)) | ({escolhida.name} if escolhida else set())
    abertura = raiz / ".delta-11" / "quadro" / quadro / "abertura.md"
    selo = raiz / ".delta-11" / "quadro" / quadro / "selo.md"
    reaberta_agora = (re.fullmatch(r"camada-1(?:-[1-7])?-r[1-9][0-9]*", quadro) and abertura.is_file()
                      and not (selo.is_file() and re.search(r"\bSELADO\b", ler(selo))))
    direcoes = {d for d in com_tela if d.name in registradas or (reaberta_agora and mudada_depois(d, abertura.stat().st_mtime))}
    if escolhida:
        direcoes.add(escolhida)
    return sorted(direcoes), [d for d in com_tela if d not in direcoes]


def conferir_as_direcoes(raiz: Path, nivel: str, texto_da_luz: str = "", quadro: str = "camada-1", fechados: list[OSError] | None = None) -> list[str]:
    """A Camada 1 com tela, só pelo resultado (decisões de 30/11: a Luz é livre, como o Claude Design, e a direção aprovada
    é o começo do produto, sem ser refeita): cada direção em `.delta-11/luz/amostras/<direção>/` é uma cópia da base pronta, com
    as telas marcadas com `data-tela` no código, ou, sem base pronta do tipo, páginas soltas que abrem por `inicio.html`, com todo
    link levando a uma tela que existe; e há pelo menos `direcoes_min` direções. Se ela monta e se os cliques funcionam, vê o
    dono, abrindo, e depois a esteira, na entrega da escolhida. O cartão e o que cada versão ensinou ficam no texto."""
    pasta = raiz / ".delta-11" / "luz" / "amostras"
    antes = len(fechados or ())
    direcoes, historia = separar_as_direcoes(raiz, pasta, quadro, texto_da_luz, fechados)
    saida = []
    if historia:
        saida.append(f"INFORMA: em `.delta-11/luz/amostras/`, {', '.join(d.name for d in historia)}: sem linha no sorteio nem nota, depois que a "
                     "Camada 1 passou: telas da mesa de desenho, contadas como história e não como direção. Se alguma foi direção da primeira "
                     "rodada, o ATLAS escreve a linha dela no sorteio (`- <direção>: feita antes do sorteio`).")
    minimo = ler_os_valores(raiz).get("valores", {}).get("direcoes_min", [3])[0]
    antes_do_produto = len(fechados or ())
    produto_que_ja_existe = bool(entradas_da_tela(raiz, fechados))  # antes da direção entrar, só o produto que já existe tem tela na raiz
    produto_novo = not produto_que_ja_existe and len(fechados or ()) == antes_do_produto  # sem ter olhado, não se sabe
    trazida = cara_trazida_pelo_dono(raiz, texto_da_luz)
    sorteio, notas = ler_o_sorteio(raiz), ler_as_notas(pasta)
    for direcao in direcoes:
        nome = direcao.name
        antes_dela = len(fechados or ())
        entradas = entradas_da_tela(direcao, fechados)
        if not (direcao / "package.json").is_file() and not entradas:
            if len(fechados or ()) > antes_dela:
                continue
            saida.append(dizer_regra_nova(nivel, f"a direção {nome}, a escolhida pela Luz, sem o protótipo: nem `package.json` (a cópia da base) nem "
                                                 "`inicio.html` (as páginas soltas). Fotos sozinhas não provam a tela: o PIXEL a monta de novo nessa pasta."))
            continue
        saida.extend(conferir_as_fontes(direcao, nivel, f"a direção {nome}", fechados))
        if not trazida:  # a cara trazida pelo dono não se sorteia nem se avalia: ele a confirmou na Luz
            saida.extend(conferir_o_sorteio_as_fotos_e_as_notas(raiz, direcao, nivel, sorteio, notas, produto_novo, fechados))
        if produto_que_ja_existe:
            saida.extend(conferir_a_cara_do_produto(raiz, direcao, nivel, fechados))
        if (direcao / "package.json").is_file():
            antes_das_telas = len(fechados or ())
            if not telas_marcadas(direcao / "src", fechados) and len(fechados or ()) == antes_das_telas:
                saida.append(dizer_regra_nova(nivel, f"a direção {nome} sem nenhuma tela marcada com `data-tela` em `src/` (a marca que o teste das telas procura)."))
            saida.extend(conferir_as_funcionalidades(direcao, nivel, f"na direção {nome}, "))
            continue
        casa = (direcao / entradas[0]).parent  # as páginas soltas na raiz da direção ou numa subpasta dela (`src/`, a issue #8)
        paginas = {p.name: ler(p) for p in casa.glob("*.html")}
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
    if direcoes and len(fechados or ()) == antes and not [s for s in saida if not s.startswith("INFORMA")]:
        saida.append(f"OK: {len(direcoes)} direção(ões) prontas para o dono abrir, cada uma com as telas marcadas ou abrindo por `inicio.html`, e a lista do que o produto faz"
                     + ("." if trazida else ", cada uma com o sorteio dela, as fotos e a nota da avaliação."))
    return saida


def conferir_a_experiencia(raiz: Path, quadro: str, fechados: list[OSError] | None = None) -> list[str]:
    """O design do produto, por programa (o protótipo escolhido já é o produto): produto com tela traz
    a cara na Luz e direções que se conferem (Camada 1); da Camada 2 em diante, tarefas e fluxo no formato fixo, e cada tela do
    fluxo marcada no código (desde a Camada 2 quando a direção escolhida é cópia da base, que entra nela; senão, desde a 3); da
    Camada 3 em diante, o `tests/telas.json` igual ao fluxo e às tarefas e as fotos da versão que entrou por último, com os cliques
    de cada tarefa. Se a foto mostra a mesma tela da direção escolhida, quem confere é o Selador. Em
    `fechados` entra o erro do que as telas carregam e não se abre; a tranca da esteira não passa a lista."""
    camada = re.match(r"camada-([1-7])", quadro)
    luz = raiz / ".delta-11" / "luz.md"
    if not camada or not luz.is_file():
        return []
    numero = int(camada.group(1))
    texto_da_luz = ler(luz)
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
        return saida + conferir_as_direcoes(raiz, nivel, texto_da_luz, quadro, fechados)
    experiencia = raiz / ".delta-11" / "experiencia"
    tarefas, fluxo = experiencia / "tarefas.md", experiencia / "fluxo.md"
    lista_de_tarefas = []
    if not tarefas.is_file():
        saida.append("FALTA: a Experiência sem .delta-11/experiencia/tarefas.md.")
    else:
        lista_de_tarefas, tortas = ler_as_tarefas(ler(tarefas))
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
        ligacoes, tortas = ler_o_fluxo(ler(fluxo))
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
        antes = len(fechados or ())
        sem_marca = sorted(nomes - telas_marcadas(raiz / "src", fechados))
        if not sem_marca:
            saida.append(f"OK: as {len(nomes)} tela(s) do fluxo estão marcadas no código do produto.")
        elif len(fechados or ()) == antes:  # sem ter olhado todas as pastas, não se sabe o que falta
            saida.append(dizer_regra_nova(nivel, f"telas do fluxo sem a marca `data-tela` no código do produto (`src/`): {', '.join(sem_marca)}."))
    if numero >= 2:
        saida.extend(conferir_as_fontes(raiz, nivel, "o produto", fechados))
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


NOME_DO_MANIFESTO = "manifesto-da-funcionalidade.json"
MARCA_DAS_SIMULADAS = "simuladas-fora-da-versao-publicada"
PASTAS_FORA_DO_CODIGO_DO_PRODUTO = {"node_modules", "dist", "build", "out", "coverage", "test-results", "playwright-report", "referencias",
                                    "target", "vendor", "venv", "__pycache__"}
PASTAS_DE_TESTE = {"tests", "test", "__tests__", "spec", "specs", "e2e"}
NOME_DE_TESTE = re.compile(r"(^test_|_test\.|\.test\.|\.spec\.|Tests?\.)")
MAIOR_ARQUIVO_LIDO = 512 * 1024


def andar_o_produto(pasta: Path):
    """Cada pasta do código do produto, com os nomes dos arquivos dela. Não entra nas pastas escondidas (as que começam por ponto:
    `.delta-11`, `.git`), nas das bibliotecas, nas do que é gerado nem em atalho."""
    for atual, pastas, arquivos in os.walk(pasta):
        pastas[:] = sorted(p for p in pastas if not p.startswith(".") and p not in PASTAS_FORA_DO_CODIGO_DO_PRODUTO
                           and not os.path.islink(os.path.join(atual, p)))
        yield Path(atual), arquivos


def ler_o_manifesto(arquivo: Path) -> dict | None:
    try:
        import json
        if arquivo.is_symlink() or arquivo.stat().st_size > MAIOR_ARQUIVO_LIDO:
            return None
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else None
    except (OSError, ValueError):
        return None


def data_do_manifesto(texto: str):
    """A data `AAAA-MM-DD` de um manifesto, ou None quando não é uma data."""
    from datetime import date
    try:
        return date.fromisoformat(texto) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto) else None
    except ValueError:
        return None


# Os únicos valores do campo `assuntos_de_seguranca` do manifesto da funcionalidade.
ASSUNTOS_DE_SEGURANCA = ("login-ou-permissao", "dado-pessoal", "dinheiro", "envio-de-arquivo", "chave-ou-segredo", "dado-de-fora")


def defeitos_do_manifesto(dados: dict) -> list[str]:
    """O que falta num manifesto: o nome, se a funcionalidade é simulada ou real, a chave (ou `null`) com o nome, o responsável e a
    data de retirada, as telas, cada uma com o nome e o endereço, e os assuntos de segurança que ela toca."""
    def texto(valor) -> bool:
        return isinstance(valor, str) and valor.strip() != ""
    defeitos = []
    if not texto(dados.get("nome")):
        defeitos.append('sem "nome"')
    if dados.get("implementacao") not in ("simulada", "real"):
        defeitos.append('"implementacao" tem de ser "simulada" ou "real"')
    if "chave" not in dados:
        defeitos.append('sem "chave" (é `null` na funcionalidade que não tem chave)')
    elif dados["chave"] is not None:
        chave = dados["chave"]
        if not isinstance(chave, dict) or not all(texto(chave.get(campo)) for campo in ("nome", "responsavel", "retirar_ate")):
            defeitos.append('a "chave" tem de ter "nome", "responsavel" e "retirar_ate"')
        elif data_do_manifesto(chave["retirar_ate"]) is None:
            defeitos.append('"retirar_ate" tem de ser uma data no formato AAAA-MM-DD')
    telas = dados.get("telas")
    if not isinstance(telas, list) or not all(isinstance(t, dict) and texto(t.get("nome")) and texto(t.get("endereco")) for t in telas):
        defeitos.append('"telas" tem de ser uma lista (vazia no que não tem tela), cada tela com "nome" e "endereco"')
    # Os assuntos de segurança que a funcionalidade toca
    assuntos = dados.get("assuntos_de_seguranca")
    if "assuntos_de_seguranca" not in dados:
        defeitos.append('sem "assuntos_de_seguranca" (é `[]` na funcionalidade que não toca nenhum)')
    elif not isinstance(assuntos, list) or not all(isinstance(a, str) and a in ASSUNTOS_DE_SEGURANCA for a in assuntos):
        defeitos.append('"assuntos_de_seguranca" tem de ser uma lista (vazia quando não toca nenhum) só com: ' + ", ".join(ASSUNTOS_DE_SEGURANCA))
    for campo in ("ligacoes", "tarefas"):
        if campo in dados and not (isinstance(dados[campo], list) and all(isinstance(item, dict) for item in dados[campo])):
            defeitos.append(f'"{campo}" tem de ser uma lista')
    return defeitos


def telas_dos_manifestos(manifestos: list[dict]) -> dict:
    """O `tests/telas.json` que os manifestos pedem: as telas de todos, as ligações, as tarefas e a entrada (a mesma conta que o
    gerador da base pronta faz)."""
    saida: dict = {"telas": [], "ligacoes": [], "tarefas": []}
    for dados in manifestos:
        saida["telas"].extend(dados["telas"])
        saida["ligacoes"].extend(dados.get("ligacoes") or [])
        saida["tarefas"].extend(dados.get("tarefas") or [])
        if dados.get("entrar"):
            saida["entrar"] = dados["entrar"]
    return saida


def telas_pelo_sentido(dados: dict) -> dict:
    """As mesmas informações, sem depender da ordem nem da forma do arquivo (estado ou texto ausente vale lista vazia)."""
    import json
    def forma(valor) -> str:
        return json.dumps(valor, sort_keys=True, ensure_ascii=False)
    def lista(nome: str) -> list:
        return [item for item in dados.get(nome) or [] if isinstance(item, dict)] if isinstance(dados.get(nome) or [], list) else []
    telas = sorted(forma({"nome": t.get("nome"), "endereco": t.get("endereco"), "estados": t.get("estados") or [],
                          "tem_de_aparecer": t.get("tem_de_aparecer") or []}) for t in lista("telas"))
    return {"telas": telas, "ligacoes": sorted(forma(l) for l in lista("ligacoes")), "tarefas": sorted(forma(t) for t in lista("tarefas")),
            "entrar": forma(dados.get("entrar") or None)}


def tem_a_prova_das_simuladas(pasta: Path) -> bool:
    """Algum teste do produto traz a marca da prova de que funcionalidade simulada não aparece na versão publicada."""
    for atual, arquivos in andar_o_produto(pasta):
        em_pasta_de_teste = bool(PASTAS_DE_TESTE & set(atual.relative_to(pasta).parts))
        for nome in arquivos:
            if not (em_pasta_de_teste or NOME_DE_TESTE.search(nome)):
                continue
            try:
                teste = atual / nome
                if teste.is_symlink() or teste.stat().st_size > MAIOR_ARQUIVO_LIDO:
                    continue
                if MARCA_DAS_SIMULADAS in teste.read_text(encoding="utf-8", errors="replace"):
                    return True
            except OSError:
                continue
    return False


def conferir_as_funcionalidades(pasta: Path, nivel: str = "FALTA", onde: str = "") -> list[str]:
    """Cada funcionalidade mora numa pasta com o seu manifesto (`manifesto-da-funcionalidade.json`), em qualquer tipo de software. A
    conferência acha os manifestos pelo nome do arquivo, sem ler caminho nenhum escrito pelo produto, e confere: cada manifesto
    completo; nenhuma tela em dois; `tests/telas.json` igual ao que os manifestos pedem; e, havendo funcionalidade simulada, a prova
    de que ela não aparece na versão publicada. Produto sem manifesto nenhum (o que selou a Camada 2 antes desta regra) não leva
    falta: ganha o manifesto na próxima funcionalidade nova."""
    arquivos = sorted(atual / NOME_DO_MANIFESTO for atual, nomes in andar_o_produto(pasta) if NOME_DO_MANIFESTO in nomes)
    if not arquivos:
        return []
    saida, bons = [], []
    for arquivo in arquivos:
        rel = arquivo.relative_to(pasta).as_posix()
        dados = ler_o_manifesto(arquivo)
        if dados is None:
            saida.append(dizer_regra_nova(nivel, f"{onde}{rel} ilegível (tem de ser um arquivo JSON de verdade, com um objeto dentro)."))
            continue
        defeitos = defeitos_do_manifesto(dados)
        if defeitos:
            saida.append(dizer_regra_nova(nivel, f"{onde}{rel}: {'; '.join(defeitos)}."))
            continue
        bons.append((rel, dados))
    dona_da_tela: dict[str, str] = {}
    dona_do_nome: dict[str, str] = {}
    for rel, dados in bons:
        if dados["nome"] in dona_do_nome:
            saida.append(dizer_regra_nova(nivel, f"{onde}a funcionalidade \"{dados['nome']}\" está em dois manifestos: {dona_do_nome[dados['nome']]} e {rel}."))
        dona_do_nome.setdefault(dados["nome"], rel)
        for tela in dados["telas"]:
            if dona_da_tela.get(tela["nome"], rel) != rel:
                saida.append(dizer_regra_nova(nivel, f"{onde}a tela \"{tela['nome']}\" está em dois manifestos: {dona_da_tela[tela['nome']]} e {rel}."))
            dona_da_tela.setdefault(tela["nome"], rel)
    if saida:
        return saida
    manifestos = [dados for _, dados in bons]
    if dona_da_tela:
        atual = ler_o_telas_json(pasta)
        if atual is None:
            saida.append(dizer_regra_nova(nivel, f"{onde}os manifestos declaram {len(dona_da_tela)} tela(s) e não há tests/telas.json legível: "
                                                 "ele é gerado dos manifestos (na base pronta, `npm run gerar-telas`)."))
        elif telas_pelo_sentido(atual) != telas_pelo_sentido(telas_dos_manifestos(manifestos)):
            saida.append(dizer_regra_nova(nivel, f"{onde}tests/telas.json diferente dos manifestos das funcionalidades (telas, ligações, tarefas ou "
                                                 "entrada): gere-o de novo dos manifestos (na base pronta, `npm run gerar-telas`) e entregue os dois juntos."))
        else:
            saida.append(f"OK: {onde}tests/telas.json igual aos manifestos das funcionalidades.")
    simuladas = sorted(dados["nome"] for dados in manifestos if dados["implementacao"] == "simulada")
    if simuladas:
        saida.append(f"INFORMA: {onde}funcionalidade(s) ainda simulada(s), fora da versão publicada: {', '.join(simuladas)}.")
        if not tem_a_prova_das_simuladas(pasta):
            saida.append(dizer_regra_nova(nivel, f"{onde}há funcionalidade simulada e nenhum teste do produto traz a marca `{MARCA_DAS_SIMULADAS}` "
                                                 "(a prova de que tela simulada não aparece na versão publicada)."))
    from datetime import date
    vencidas = sorted(f"{dados['chave']['nome']} ({dados['chave']['retirar_ate']}, {dados['chave']['responsavel']})" for dados in manifestos
                      if dados["chave"] is not None and data_do_manifesto(dados["chave"]["retirar_ate"]) < date.today())
    if vencidas:
        saida.append(f"INFORMA: {onde}chave(s) de funcionalidade com a data de retirada vencida: {'; '.join(vencidas)}.")
    if not any(linha.startswith(nivel + ":") for linha in saida):
        saida.append(f"OK: {onde}{len(manifestos)} funcionalidade(s) com o manifesto completo.")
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
        return [dizer("as fotos de .delta-11/esteira/capturas/ são de outra versão do código, não da que entrou por último: a próxima entrega com mudança de código as refaz (a mesma versão de novo não entra).")]  # 27/12 (b)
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


def peso_do_processo(pasta: Path) -> tuple[int, int]:
    """(as palavras de processo de uma camada, quantos registros não se abriram e ficaram fora da conta). O processo é o quadro, as linhas e a
    abertura (o texto que o time escreveu para trabalhar)."""
    if not os.path.isdir(pasta):
        return 0, 0
    textos, fechados = ler_a_pasta(pasta)
    return sum(palavras(texto) for texto in textos.values()), len(fechados)


def comparar_o_peso(raiz: Path, quadro: str) -> list[str]:
    """PESOU MAIS quando o texto de processo desta camada passou o da camada anterior (informa; não bloqueia)."""
    m = re.fullmatch(r"camada-([2-7])", quadro)
    if not m:
        return []
    quadros = raiz / ".delta-11" / "quadro"
    (agora, fora_agora), (antes, fora_antes) = peso_do_processo(quadros / quadro), peso_do_processo(quadros / f"camada-{int(m.group(1)) - 1}")
    de_fora = (f" Fora da conta, por não se abrirem: {fora_agora} registro(s) desta camada e {fora_antes} da anterior." if fora_agora or fora_antes else "")
    if antes and agora > antes:
        return [f"INFORMA: PESOU MAIS — o texto de processo desta camada tem {agora} palavras, contra {antes} na anterior; o CRONOS procura a rachadura."
                + de_fora]
    return [f"INFORMA: texto de processo desta camada: {agora} palavras (anterior: {antes}).{de_fora}"]


def conferir_o_estado(texto: str, relatos: list[Path]) -> list[str]:
    """A comparação por programa do arquivo de estado com o quadro (a leitura com palpites é do próximo CRONOS)."""
    saida = []
    minusculo = texto.lower()
    for parte, nome in (("decidido não fazer", "o decidido não fazer"), ("critério", "o critério da próxima camada"), ("documentador", "a assinatura do Documentador")):
        saida.append(f"OK: o arquivo de estado tem {nome}." if parte in minusculo else f"FALTA: o arquivo de estado sem {nome}.")
    entraram = set()
    for relato in relatos:
        conteudo = ler_o_registro(relato)
        if veredito_do_relato(relato.name, conteudo)[0] == "ENTROU":
            entraram.update(re.findall(r"^\s*-\s+([\w./-]+\.\w+)\s*$", conteudo, re.M))
    sem_citacao = sorted(a for a in entraram if a not in texto and Path(a).name not in texto)
    if sem_citacao:
        saida.append(f"INFORMA: arquivos que entraram nesta camada e o estado não cita: {', '.join(sem_citacao[:10])}.")
    return saida


def rascunho_do_estado(raiz: Path, quadro: str) -> str:
    """O rascunho do arquivo de estado, só com os fatos (o que existe, o que entrou, o retrabalho, o selo).
    O Documentador escreve o decidido, o decidido não fazer e o critério da próxima, e assina. Um registro que não se abre levanta
    OSError, e `main` diz qual: rascunho pela metade passaria por inteiro."""
    pasta = raiz / ".delta-11" / "quadro" / quadro
    for erro in (*ler_a_pasta(pasta)[1], data_fechada(raiz, proxima(quadro))):
        if erro and not isinstance(erro, (FileNotFoundError, NotADirectoryError)):
            raise erro
    try:
        os.listdir(raiz / ".delta-11" / "esteira")
    except (FileNotFoundError, NotADirectoryError):
        pass  # nada entrou ainda
    relatos = relatos_da_camada(raiz, aberta_em(raiz, quadro), aberta_em(raiz, proxima(quadro)) if proxima(quadro) else "")
    entraram = []
    for relato in relatos:
        conteudo = relato.read_text(encoding="utf-8", errors="replace")
        palavra, motivo = veredito_do_relato(relato.name, conteudo)
        if palavra == "ENTROU":
            falha = o_que_falhou_depois_do_commit(motivo)  # 27/12 (e)
            entraram.append(relato.name + (f" (entrou e depois falhou: {falha})" if falha else ""))
    enderecos = raiz / ".delta-11" / "regras" / "enderecos.txt"
    territorios = [l.strip() for l in enderecos.read_text(encoding="utf-8", errors="replace").splitlines()
                   if l.strip() and not l.lstrip().startswith("#")] if ha_arquivo(enderecos) else []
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


# ---------------------------------------------------------------- os avisos automáticos
# O relógio avisa o CRONOS na hora (brief com seção ausente ou em branco; `PARA CRONOS:` sem destino), e `--antes-de-distribuir <X>` mostra o
# que falta antes do primeiro brief. Os dois só avisam, sem impedir o CRONOS de mandar o brief.
SITUACAO_QUE_SOLTA = re.compile(r"(entrou|substituido)\b")  # só estas duas soltam o arquivo do brief; qualquer outra o prende
PALAVRAS_DE_DECISAO = re.compile(r"\b(definir|escolher|decidir|priorizar|selecionar)\b", re.IGNORECASE)
MARCA_DO_DECIDIDO = re.compile(r"[\W_]*(nunca|só nesta camada|é da camada \d+)\b", re.IGNORECASE)
DESTINO_DO_ATAQUE = re.compile(r"[\W_]*(consertado|pergunta ao dono|recusado)\b", re.IGNORECASE)
PEDIDO_AO_CRONOS = re.compile(r"^\W{0,4}PARA\s+CRONOS\s*:[ \t]*(.*)$", re.IGNORECASE | re.MULTILINE)
PEDIDO_NO_MEIO = re.compile(r"(?<![\w`])PARA\s+CRONOS\s*:[ \t]*(.*)$", re.IGNORECASE)  # depois de outro texto na linha ("Testes passaram; PARA CRONOS: ...")
ITEM_DE_LISTA = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*\S)")


def pedidos_do_texto(texto: str) -> list[str]:
    """Cada pedido `PARA CRONOS:` de uma linha do quadro: no começo da linha (só a primeira linha conta), no meio da linha (depois de outro
    texto; o citado entre crases não é pedido) e em lista (`PARA CRONOS:` sozinho e os itens logo embaixo, cada item um pedido). O vazio sem
    itens e o `<o que pede>` do modelo não são pedido."""
    linhas = texto.splitlines()
    pedidos = []
    for i, linha in enumerate(linhas):
        achado = PEDIDO_AO_CRONOS.match(linha) or PEDIDO_NO_MEIO.search(linha)
        if not achado:
            continue
        pedido = achado.group(1).strip()
        if not pedido:
            for seguinte in linhas[i + 1:]:
                item = ITEM_DE_LISTA.match(seguinte)
                if not item:
                    break
                pedidos.append(item.group(1).strip())
            continue
        if not pedido.startswith("<"):
            pedidos.append(pedido)
    return pedidos


SEM_DEPENDENCIA = {"", "nenhum", "nenhuma", "nada", "não se aplica", "nao se aplica"}


def sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)).lower().strip()


def secoes(texto: str) -> dict[str, str]:
    """{título: corpo} de cada `## ` do texto."""
    achadas: dict[str, str] = {}
    titulo = None
    for linha in texto.splitlines():
        if linha.startswith("## "):
            titulo = linha[3:].strip()
            achadas[titulo] = ""
        elif titulo is not None:
            achadas[titulo] += linha + "\n"
    return achadas


def titulos_do_modelo(raiz: Path, modelo: str) -> list[str]:
    """Os títulos `## ` do modelo instalado no produto, sem os de orientação que vêm depois das partes (o do plano para em "9.")."""
    titulos = list(secoes(ler_o_registro(raiz / ".delta-11" / "motor" / "modelos" / modelo)))
    numerados = [t for t in titulos if re.match(r"\d+\.", t)]
    return numerados or titulos


def e_molde(linha: str) -> bool:
    limpa = linha.strip()
    return (limpa.startswith("(") and limpa.endswith(")")) or bool(re.fullmatch(r"<[^>]*>", limpa))


def vazia(celula: str) -> bool:
    return bool(re.fullmatch(r"[\s\-—–_*`]*", celula)) or e_molde(celula)


def em_branco(corpo: str) -> str:
    """'' quando a seção está preenchida; senão, o que ela tem de errado. O molde entre parênteses conta como em branco; `não se aplica`
    sem o motivo também."""
    # Os dois rótulos fixos do brief acompanham a orientação entre parênteses mesmo antes do preenchimento.
    linhas = (re.sub(r"^(?:Ficha de segurança|Situações previsíveis)\s*:\s*", "", l.strip(), flags=re.I) for l in corpo.splitlines())
    texto = " ".join(l for l in linhas if l and not e_molde(l))
    if not texto:
        return "em branco"
    if re.fullmatch(r"[\W_]*n[aã]o se aplica[\W_]*", texto, re.IGNORECASE):
        return "com `não se aplica` sem o motivo"
    return ""


def faltas_do_brief(texto: str, titulos: list[str]) -> list[str]:
    tem = {sem_acento(t): corpo for t, corpo in secoes(texto).items()}
    faltas = []
    for titulo in titulos:
        corpo = tem.get(sem_acento(titulo))
        problema = "ausente" if corpo is None else em_branco(corpo)
        if problema:
            faltas.append(f"\"{titulo}\" {problema}")
    return faltas


def celulas(linha: str) -> list[str]:
    texto = linha.strip()
    texto = texto[1:] if texto.startswith("|") else texto
    texto = texto[:-1] if texto.endswith("|") else texto
    return [c.strip() for c in texto.split("|")]


def celulas_do_pedido(linha: str) -> list[str]:
    """Cada par de barras invertidas vale uma. Só a barra que sobra protege o | seguinte."""
    campos, atual = [], []
    for trecho in re.findall(r"\\[\\|]|.", linha.strip()[1:]):  # a tabela já conferiu o | inicial
        if trecho == "|":
            campos.append("".join(atual).strip())
            atual = []
        else:
            atual.append(trecho[-1])
    if atual or not campos:
        campos.append("".join(atual).strip())
    return campos


def tabela(texto: str, primeira: str, separar=celulas) -> tuple[list[str], list[list[str]]]:
    """(cabeçalho, linhas) da primeira tabela cujo cabeçalho começa pela coluna `primeira`."""
    linhas = texto.splitlines()
    for i, linha in enumerate(linhas):
        if linha.strip().startswith("|") and sem_acento(separar(linha)[0]).startswith(sem_acento(primeira)):
            corpo = []
            for outra in linhas[i + 1:]:
                if not outra.strip().startswith("|"):
                    break
                if not re.fullmatch(r"[\s|:\-]*", outra):
                    corpo.append(separar(outra))
            return separar(linha), corpo
    return [], []


def coluna(cabecalho: list[str], linha: list[str], nome: str) -> str:
    indice = next((i for i, c in enumerate(cabecalho) if sem_acento(c).startswith(sem_acento(nome))), None)
    return linha[indice] if indice is not None and indice < len(linha) else ""


def nomes_de(celula: str) -> set[str]:
    """Os nomes de uma célula de lista ("back-1, front-2", "`a` e `b`"), sem crase; o vazio e o "nenhum" não contam."""
    partes = re.split(r"\s*(?:,|;|\be\b)\s*", celula.replace("`", ""))
    return {sem_acento(p).strip(" .") for p in partes if not vazia(p) and sem_acento(p).strip(" .") not in SEM_DEPENDENCIA}


def sem_glosa(celula: str, briefs: set[str]) -> str:
    """Tira o nome entre parênteses que explica um código ("M3 (a fundação entra)" é "M3"). Parênteses que citam outro marco ou brief ficam."""
    def codigo(nome: str) -> bool:
        return bool(re.fullmatch(r"m\d+", nome)) or nome in briefs
    def trocar(achado: re.Match) -> str:
        dentro = [sem_acento(n) for n in re.findall(r"[\w-]+", achado[2])]
        return achado[1] if codigo(sem_acento(achado[1])) and not any(map(codigo, dentro)) else achado[0]
    return re.sub(r"(?<![\w-])([\w-]+)\s*\(([^()]*)\)", trocar, celula.replace("`", ""))


def caminhos_citados(texto: str) -> list[str]:
    """Só os caminhos relativos ao produto. Rotas e endereços de serviços não são arquivos locais."""
    return [c for c in re.findall(r"`([^`\s<>]+)`", texto)
            if not c.startswith("/") and "://" not in c and ("/" in c or re.search(r"\.\w{1,5}$", c))]


def comum(texto: str) -> str:
    return re.sub(r"(?:[^\w+#]|_)+", " ", sem_acento(texto)).strip()  # "+" e "#" contam: "C#" não é "C++"


def equipe_fechou(texto: str) -> bool:
    """O quadro diz que fechou: situação selada, encerrada, feita ou parada (a mesma conta da trava e da esteira)."""
    achado = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto, re.IGNORECASE)
    valor = achado.group(1).strip().strip("*_ ").lower() if achado else ""
    return valor.startswith(("selad", "encerrad", "feit")) or bool(re.match(r"parada\b", valor))


def destino_do_pedido(destino: str) -> bool:
    """Aceita o nome livre do brief ou agente, inclusive com explicação. Uma espera ainda não atende o pedido."""
    valor = comum(destino)
    if vazia(destino) or valor in {"", "pendente", "em aberto", "sem destino", "a definir", "a decidir", "aguardando", "nao se aplica"}:
        return False
    return valor != "decidido nao fazer"  # precisa do motivo


def pedidos_sem_destino(raiz: Path, quadro: str) -> list[tuple[str, str]]:
    """[(linha, pedido)] de cada `PARA CRONOS:` das linhas do quadro que a tabela "Pedidos dos agentes" não leva a um destino. Vale a
    tabela do próprio quadro e, numa equipe, a do quadro da Camada 5 (o pedido do que é comum fica lá). Linha da tabela com outro número de
    colunas não é destino. O "O que pediu" tem de ser o pedido inteiro (sem acento, maiúscula e pontuação): um pedaço não atende."""
    quadros = raiz / ".delta-11" / "quadro"
    onde = [quadros / quadro]
    if QUADRO_DE_EQUIPE.fullmatch(quadro):
        onde += [q for q in registros(quadros, "camada-*") if camada_das_equipes(q.name)]
    destinos = []
    for pasta in onde:
        cabecalho, linhas = tabela(ler_o_registro(pasta / "quadro.md"), "Linha de quem pediu", celulas_do_pedido)
        compartilhada = camada_das_equipes(pasta.name)
        for l in linhas:
            if len(l) != 4 or len(cabecalho) != 4 or not destino_do_pedido(coluna(cabecalho, l, "Destino")):
                continue
            origem = l[0].replace("\\", "/")
            indicada = re.search(r"(?<![\w-])((?:funcionalidade|camada|pedido)-[\w-]+)/", origem)
            if indicada and indicada[1] != quadro:
                continue
            destinos.append((origem, comum(l[1]) or l[1], pasta if compartilhada and not indicada else None))

    def ambiguo(arquivo: Path, procurado: str, camada: Path) -> bool:
        # No quadro comum o nome curto só serve quando não repete o mesmo pedido de outra equipe.
        for outra in [camada, *registros(quadros, "funcionalidade-*")]:
            if outra.name != quadro and (outra == camada or QUADRO_DE_EQUIPE.fullmatch(outra.name)):
                for texto in pedidos_do_texto(ler_o_registro(outra / "linhas" / arquivo.name)):
                    if (comum(texto) or texto) == procurado:
                        return True
        return False

    sem = []
    for arquivo in registros(quadros / quadro / "linhas", "*.md"):
        for pedido in pedidos_do_texto(ler_o_registro(arquivo)):
            procurado = comum(pedido) or pedido  # só sinais: compare literalmente, para não tratar "???" como "-"
            atendido = any(texto == procurado and re.search(rf"(?<![\w-]){re.escape(arquivo.stem)}(?![\w-])", origem)
                           and not (camada and ambiguo(arquivo, procurado, camada)) for origem, texto, camada in destinos)
            if not atendido:
                sem.append((arquivo.stem, pedido))
    return sem


def avisos_ao_cronos(raiz: Path, conduzidos: list[str], pedido: dict, guardado: Path, agora: float) -> list[str]:
    """O que o relógio diz ao CRONOS depois de cada ferramenta: o brief que ele acabou de gravar com seção ausente ou em branco, e o
    `PARA CRONOS:` sem destino, uma vez quando aparece e de novo a cada `pedido_parado_minutos`. `guardado`: quando cada pedido foi dito."""
    avisos = []
    if pedido.get("ferramenta") in ("Write", "Edit", "MultiEdit"):
        titulos = titulos_do_modelo(raiz, "brief.md")
        quadros = (raiz / ".delta-11" / "quadro").resolve()
        for escrito in pedido.get("arquivos") or []:
            caminho = Path(escrito) if Path(escrito).is_absolute() else raiz / escrito
            try:
                partes = caminho.resolve().relative_to(quadros).parts
            except ValueError:
                continue
            if len(partes) == 3 and partes[1] == "briefs" and partes[2].endswith(".md") and ha_arquivo(caminho):
                if not titulos:
                    avisos.append(f"as seções do brief {'/'.join(partes)} não foram conferidas: falta o modelo .delta-11/motor/modelos/brief.md")
                    continue
                faltas = faltas_do_brief(ler(caminho), titulos)
                if faltas:
                    avisos.append(f"o brief {'/'.join(partes)} tem seção {'; '.join(faltas)} (o aviso não impede o brief: complete antes de mandar)")
    minutos = ler_os_valores(raiz).get("valores", {}).get("pedido_parado_minutos", [0])[0]
    try:
        vistos = json.loads(guardado.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        vistos = {}
    vistos = vistos if isinstance(vistos, dict) else {}
    agora_vistos = {c: v for c, v in vistos.items() if c.split("|")[0] not in conduzidos}  # os pedidos dos quadros de outro CRONOS ficam
    for quadro in conduzidos:
        if not re.fullmatch(r"[a-z0-9-]+", quadro):
            continue
        fechou = equipe_fechou(ler_o_registro(raiz / ".delta-11" / "quadro" / quadro / "quadro.md"))
        for linha, texto in pedidos_sem_destino(raiz, quadro):
            chave = f"{quadro}|{linha}|{texto}"
            antes = vistos.get(chave)
            if isinstance(antes, (int, float)) and not (minutos and agora - antes >= minutos * 60):
                agora_vistos[chave] = antes
                continue
            agora_vistos[chave] = agora
            avisos.append(f"PARA CRONOS sem destino na tabela \"Pedidos dos agentes\": {quadro}/linhas/{linha}.md pediu \"{texto}\""
                          + (" (a equipe já fechou)" if fechou else "")
                          + ("" if minutos else " (este aviso não vai se repetir: falta `pedido_parado_minutos` em .delta-11/motor/valores.json)"))
    if agora_vistos != vistos:
        guardado.parent.mkdir(parents=True, exist_ok=True)
        guardado.write_text(json.dumps(agora_vistos, ensure_ascii=False), encoding="utf-8")
    return avisos


def linha_sem_quebra(linha: list[str]) -> bool:
    """A linha da tabela que só diz "não consegui quebrar": não é quebra e não pede destino. Com caso preenchido, é quebra."""
    diz = any(re.fullmatch(r"[\W_]*nao consegui quebrar[\W_]*(?:\([^)]*\)[\W_]*)?", sem_acento(c)) for c in linha[1:4])
    return diz and not re.match(r"[\W_]*(?:[1-6]\b|achado|fora dos seis)", sem_acento(linha[2]) if len(linha) > 2 else "")


LINHA_ATINGIDA = re.compile(r"^[^\w\n]*Linha atingida[ *`]*:[ *`]*(.+)$", re.M | re.I)
CONTAGEM_DO_RELATO = re.compile(r"Percorridos[ *`]*:[ *`]*(\d+)\s+de\s+(\d+)", re.I)


def relatos_do_ataque(pasta: Path) -> list[tuple[str, str]]:
    relatos = [(a.name, ler_o_registro(a)) for a in registros(pasta / "linhas", "destruidor-*.md")]
    return [(n, t) for n, t in relatos if ENDERECO_PERCORRIDO.search(t) or LINHA_ATINGIDA.search(t) or "não consegui quebrar" in t.lower()]


def mesma_quebra(nome: str, endereco: str, caso: str, linha: list[str]) -> bool:
    """O resumo da parte 8 pode abreviar o endereço e a descrição. Confira o autor, o caso e a linha atingida."""
    if len(linha) < 2:
        return False
    autor = re.search(r"\bdestruidor-\d+\b", linha[0].lower())
    if autor and autor[0] != Path(nome).stem.lower():
        return False
    numero = re.search(r"\b[1-6]\b", linha[2]) if len(linha) > 2 else None
    if caso and numero and caso != numero[0]:
        return False
    def local(texto: str) -> str:
        texto = re.sub(r"(?:\S*/)?(?:plano-de-tarefas|regras)\.md\b", "", sem_acento(texto))
        texto = re.sub(r"#?parte-(\d+)\b", r"parte \1", texto)
        # O mesmo brief ou rótulo continua identificando a linha quando o resumo omite o título ou a parte.
        identificador = re.search(r"(?<![\w-])(?:r[1-9]\d*|[a-z][\w-]*-\d+)(?![\w-])", texto)
        if identificador:
            return identificador[0]
        return re.sub(r"^(?:plano|regras)(?: d[eo] (?:tarefas|produto))? ", "", comum(texto))
    a, b = local(endereco), local(linha[1])
    return bool(a and b and (f" {a} " in f" {b} " or f" {b} " in f" {a} "))


def quebras_sem_destino(plano: str, relatos: list[tuple[str, str]] | None = None) -> list[str]:
    """Cada quebra ou achado do relato precisa de uma linha própria na tabela, e cada linha de um destino."""
    _, ataque = tabela(plano, "Quem atacou")
    linhas = [l for l in ataque if not linha_sem_quebra(l)]
    sem = [l[1] if len(l) > 1 else " | ".join(l) for l in linhas if not DESTINO_DO_ATAQUE.match(l[4] if len(l) > 4 else "")]
    for nome, texto in relatos or []:
        blocos = LINHA_ATINGIDA.split(texto)
        for endereco, corpo in zip(blocos[1::2], blocos[2::2]):
            caso = re.search(r"^[^\w\n]*Caso[ *`]*:[ *`]*([1-6])\b", corpo, re.I | re.M)
            for i, linha in enumerate(linhas):
                if mesma_quebra(nome, endereco, caso[1] if caso else "", linha):
                    linhas.pop(i)
                    break
            else:
                sem.append(f"{nome}, {endereco}")
    return sem


def ao_fechar(raiz: Path, quadro: str) -> list[str]:
    """No fechamento: pedido sem destino é FALTA; quebra do ataque sem destino também (na Camada 5, com as equipes)."""
    quadros = raiz / ".delta-11" / "quadro"
    equipes = sorted(n for n in os.listdir(quadros) if QUADRO_DE_EQUIPE.fullmatch(n)) if camada_das_equipes(quadro) else []
    saida = [f"FALTA: `PARA CRONOS:` sem destino na tabela \"Pedidos dos agentes\": {q}/linhas/{linha}.md pediu \"{texto}\"."
             for q in (quadro, *equipes) for linha, texto in pedidos_sem_destino(raiz, q)]
    pasta = quadros / quadro
    plano = ler_o_registro(pasta / "plano-de-tarefas.md")
    relatos = [(n, t) for n, t in relatos_do_ataque(pasta) if ENDERECO_PERCORRIDO.search(t)]
    saida += [f"FALTA: quebra do ataque sem destino na parte 8 do plano de tarefas: {q}." for q in quebras_sem_destino(plano, relatos)]
    return saida


def numeros_de(texto: str, depois: str) -> tuple[int, int] | None:
    achado = re.search(rf"{depois}\W*(\d+)\s+de\s+(\d+)", sem_acento(texto))
    return (int(achado.group(1)), int(achado.group(2))) if achado else None


def itens_do_plano(partes: dict[str, str]) -> int:
    """O que o programa conta sozinho no plano: as tarefas da parte 5 e as linhas das partes 1, 3, 6 e 7."""
    def parte(n: str) -> str:
        return next((c for t, c in partes.items() if t.startswith(n + ".")), "")
    total = sum(1 for l in parte("1").splitlines() if re.match(r"\s*[-*]\s", l))
    for n, primeira in (("3", "Combinado"), ("5", "Onda"), ("6", "Decisão"), ("7", "O que é")):
        total += len(tabela(parte(n), primeira)[1])
    return total


# Cada regra do produto leva um rótulo (`R5`), e a linha do ataque que a percorre o escreve no endereço (28/12).
ROTULO = re.compile(r"(?<![\w-])R[1-9]\d*(?![\w-])")
ROTULO_NO_COMECO = re.compile(r"\s*(?:\*\*|\|)?\s*(R[1-9]\d*)(?![\w-])")
ENDERECO_PERCORRIDO = re.compile(r"^[^\w\n]*Percorri[ *`]*:[ *`]*(.*?)(?:[ \t]+[—–-]+[ \t]+.*)?$", re.M | re.I)
ENDERECO_DO_PLANO = re.compile(r"\bparte\s*\d|\bplano(?:-de-tarefas|\s+de\s+tarefas|\s*[,.:])")


def unidades_das_regras(raiz: Path) -> list[tuple[str, str, str]]:
    """[(tipo, rótulo, começo)] de cada regra nos `.md` de `.delta-11/regras/`: item de lista, parágrafo que começa em negrito, título de
    seção sem lista e linha que começa por um rótulo (`R5.`, `| R5 |`). Sem rótulo, o segundo campo vem vazio."""
    achadas: list[tuple[str, str, str]] = []

    def guardar(tipo: str, resto: str) -> None:
        rotulo = ROTULO_NO_COMECO.match(resto)
        achadas.append((tipo, rotulo.group(1) if rotulo else "", resto.replace("**", "").strip()[:40]))

    for a in registros(raiz / ".delta-11" / "regras", "*.md"):
        texto = re.sub(r"^[ \t]*(```|~~~).*?^[ \t]*\1[^\n]*$", "", ler_o_registro(a), flags=re.M | re.S)  # exemplo em bloco não é regra
        for linha in texto.splitlines():
            marca = re.match(r"\s*(?:[-*]|\d+[.)])\s", linha)
            if re.fullmatch(r"\s*([-*_])(?:\s*\1){2,}\s*", linha):
                continue  # o traço que separa seções
            if marca:
                guardar("item", linha[marca.end():])
            elif re.match(r"(?:R[1-9]\d*[.):]?\s+)?\*\*.+?\*\*", linha):
                guardar("bloco", linha)
            elif re.match(r"(?:R[1-9]\d*\s*[.):—–]|\|\s*R[1-9]\d*\s*\|)", linha):
                guardar("linha", linha)
        for titulo, corpo in re.findall(r"^#{2,}[ \t]+([^\n]*)\n(.*?)(?=^#{2,}[ \t]|\Z)", texto, re.M | re.S):
            if corpo.strip() and not any(re.match(r"\s*(?:[-*]|\d+[.)])\s", l) for l in corpo.splitlines()):
                guardar("secao", titulo)
    return achadas


def rotulos_citados(raiz: Path) -> tuple[set[str], set[str]]:
    """Rótulos com linha própria e os citados só em grupo. Na Camada 2, o relato do ataque ao plano não vale."""
    citados: set[str] = set()
    juntos: set[str] = set()
    for pasta in registros(raiz / ".delta-11" / "quadro", "*"):
        if pasta.name.startswith("camada-1"):
            continue
        for a in registros(pasta / "linhas", "destruidor-*.md"):
            enderecos = ENDERECO_PERCORRIDO.findall(ler_o_registro(a))
            das_regras = [e for e in enderecos if not ENDERECO_DO_PLANO.search(sem_acento(e))]
            if pasta.name.startswith("camada-2") and len(das_regras) < len(enderecos):
                continue
            for endereco in das_regras:
                rotulos = set(ROTULO.findall(endereco))
                if len(rotulos) == 1:
                    citados.update(rotulos)
                else:
                    juntos.update(rotulos)
    return citados, juntos - citados


def conferir_os_rotulos(raiz: Path, com_o_ataque: bool) -> list[str]:
    regras = unidades_das_regras(raiz)
    rotulos = [r for _, r, _ in regras if r]
    numero = lambda r: int(r[1:])
    saida = []
    sem = [comeco for _, r, comeco in regras if not r]
    if sem:
        livre = max(map(numero, rotulos), default=0) + 1
        saida.append(f"FALTA: nas regras do produto, {len(sem)} regra(s) sem rótulo: {'; '.join(sem[:4])}{'; …' if len(sem) > 4 else ''} "
                     f"(escreva `R<número>` no começo de cada uma; o próximo livre é R{livre}).")
    repetidos = sorted({r for r in rotulos if rotulos.count(r) > 1}, key=numero)
    if repetidos:
        saida.append(f"FALTA: nas regras do produto, rótulo repetido: {', '.join(repetidos)}.")
    if not com_o_ataque:
        return saida
    citados, juntos = rotulos_citados(raiz)
    faltam = sorted(set(rotulos) - citados - juntos, key=numero)
    if faltam:
        saida.append(f"FALTA: no relato do ataque às regras, regra sem linha: {', '.join(faltam)} "
                     "(o rótulo vai no endereço da linha `Percorri:`).")
    agrupados = sorted(set(rotulos) & juntos, key=numero)
    if agrupados:
        saida.append(f"FALTA: no relato do ataque às regras, rótulos no mesmo endereço: {', '.join(agrupados)} "
                     "(escreva uma linha `Percorri:` para cada regra).")
    return saida


def endereco_existe(raiz: Path, pasta: Path, endereco: str) -> bool | None:
    """O arquivo do endereço do relato existe? None quando o endereço não cita arquivo (o programa não sabe conferir)."""
    primeiro = endereco.strip().split()[0].split("#")[0].strip("`,;:") if endereco.strip() else ""
    if "/" not in primeiro and not re.search(r"\.\w{1,5}$", primeiro):
        return None
    bases = [pasta, raiz, raiz / ".delta-11"]
    if "/" not in primeiro:  # só o nome: pode ser um dos documentos do produto
        bases += [raiz / ".delta-11" / d for d in ("regras", "estado", "luz", "luz/emendas")]
    return any(ha_arquivo(base / primeiro) for base in bases)


def tarefas_sem_linha(plano: str, enderecos: list[str]) -> list[str]:
    """Quando os endereços individualizam as tarefas pelo brief, uma repetida não cobre a que ficou de fora."""
    cabecalho, tarefas = tabela(plano, "Onda")
    nomes = {sem_acento(coluna(cabecalho, l, "Brief").replace("`", "")) for l in tarefas} - {""}
    citadas = set()
    sem_nome = 0
    for endereco in enderecos:
        texto = sem_acento(endereco)
        parte = re.search(r"\bparte\s*(\d+)", texto)
        if parte and parte[1] != "5":
            continue
        # Uma tarefa por linha, mesmo quando o endereço cita também a sua dependência.
        tarefa = next((p for p in re.findall(r"[\w-]+", texto) if p in nomes), None)
        if tarefa:
            citadas.add(tarefa)
        elif parte:
            sem_nome += 1  # a linha pode estar indicada pelo número ou pelo texto, sem o nome do brief
    return sorted(nomes - citadas) if citadas and not sem_nome else []


def conferir_o_ataque(raiz: Path, pasta: Path, quadro: str, plano: str, partes: dict[str, str]) -> list[str]:
    saida = []
    parte8 = next((c for t, c in partes.items() if t.startswith("8.")), "")
    _, ataque = tabela(parte8, "Quem atacou")
    relatos = relatos_do_ataque(pasta)
    if not ataque and "não consegui quebrar" not in parte8.lower():
        saida.append("FALTA: a parte 8 do plano sem as quebras do ataque nem \"não consegui quebrar\".")
    for quebra in quebras_sem_destino(parte8, relatos):
        saida.append(f"FALTA: quebra ou achado do ataque sem destino (`consertado`, `pergunta ao dono` ou `recusado`): {quebra}.")
    linha_da_conta = next((l for l in parte8.splitlines() if sem_acento(l).startswith("itens percorridos")), "")
    # A primeira contagem encerra o ataque. As reconferências seguintes só percorrem as linhas ligadas a um conserto.
    dois = bool(re.fullmatch(r"camada-2(?:-r[1-9][0-9]*)?", quadro))
    iniciais = {n: ENDERECO_PERCORRIDO.findall(CONTAGEM_DO_RELATO.split(t, maxsplit=1)[0]) for n, t in relatos}
    das_regras = {n for n, enderecos in iniciais.items() if dois and enderecos
                  and not any(ENDERECO_DO_PLANO.search(sem_acento(e)) for e in enderecos)}
    do_plano = {n for n, enderecos in iniciais.items() if enderecos and n not in das_regras}
    if not do_plano:
        saida.append("FALTA: o plano de tarefas sem o relato do ataque (falta a linha do Destruidor com os itens percorridos do plano).")
    # O cruzamento da parte 8 entra na conta quando o relato do plano o percorre.
    cruzou = any(re.search(r"cruzamento.*regra|toda regra do produto", sem_acento(e)) for n in do_plano for e in iniciais[n])
    regras = unidades_das_regras(raiz)
    itens, so_texto = (sum(1 for tipo, _, _ in regras if tipo == t) for t in ("item", "secao"))
    contas = {"plano de tarefas": (numeros_de(linha_da_conta, "no plano de tarefas,"), itens_do_plano(partes) + cruzou),
              "regras do produto": (numeros_de(linha_da_conta, "nas regras do produto,"), itens + so_texto)}
    ditas = contas["regras do produto"][0]
    exige_regras = quadro == "camada-2" or (dois and ditas and ditas[1])
    if dois and ((exige_regras and not das_regras) or (not ditas and not any("regra" in sem_acento(l[1]) for l in ataque if len(l) > 1))):
        saida.append("FALTA: na Camada 2, as regras do produto sem o ataque delas (\"Itens percorridos: nas regras do produto, _ de _\").")
    for nome, (dito, esperado) in contas.items():
        if dito and dito[0] < dito[1]:
            saida.append(f"FALTA: no relato do ataque, item ausente: {nome}, {dito[0]} de {dito[1]}.")
        minimo = any(tipo != "item" for tipo, _, _ in regras) and nome == "regras do produto"  # regra em texto corrido: o programa só sabe o mínimo
        if dito and (dito[1] < esperado if minimo else dito[1] != esperado):
            saida.append(f"FALTA: no relato do ataque, a contagem não fecha: {nome}, {dito[1]} itens, e o programa conta "
                         f"{'pelo menos ' if minimo else ''}{esperado}.")
    for nome, texto in relatos:
        percorri = ENDERECO_PERCORRIDO.findall(texto)
        if not percorri:
            # O Destruidor do fim da camada não preenche o roteiro da preparação.
            if (not do_plano or (exige_regras and not das_regras)) and "não consegui quebrar" in texto.lower():
                saida.append(f"FALTA: no relato do ataque ({nome}), \"não consegui quebrar\" sem os itens percorridos (nenhuma linha `Percorri:`).")
            continue
        for endereco in percorri:
            if endereco_existe(raiz, pasta, endereco) is False:
                saida.append(f"FALTA: no relato do ataque ({nome}), endereço que não existe: {endereco}.")
        if nome in do_plano:
            for tarefa in tarefas_sem_linha(plano, iniciais[nome]):
                saida.append(f"FALTA: no relato do ataque ({nome}), item ausente na parte 5: {tarefa}.")
        contagens = CONTAGEM_DO_RELATO.findall(texto)
        if not contagens:
            saida.append(f"FALTA: no relato do ataque ({nome}), falta a contagem `Percorridos: <quantos> de <quantos>`.")
            continue
        for ordem, (feitos, total) in enumerate(contagens):
            if int(feitos) < int(total):
                saida.append(f"FALTA: no relato do ataque ({nome}), item ausente: {feitos} de {total}.")
            if int(feitos) > int(total):
                saida.append(f"FALTA: no relato do ataque ({nome}), a contagem não fecha: {feitos} de {total}.")
            # Nas regras, a cobertura é conferida pelos rótulos, inclusive quando só parte delas mudou.
            if not ordem and nome in do_plano and int(total) != contas["plano de tarefas"][1]:
                saida.append(f"FALTA: no relato do ataque ({nome}), a contagem não fecha: {total} itens, e o programa conta "
                             f"{contas['plano de tarefas'][1]} no plano.")
        contados = sum(int(f) for f, _ in contagens)
        if contados != len(percorri):
            saida.append(f"FALTA: no relato do ataque ({nome}), a contagem não fecha: {len(percorri)} linha(s) `Percorri:` para {contados} percorridos.")
    if dois:
        saida += conferir_os_rotulos(raiz, com_o_ataque=True)
    return saida


def conferir_os_estados(raiz: Path, quadro: str, parte8: str) -> list[str]:
    saida = []
    numero = re.match(r"camada-(\d)", quadro)
    for estado in registros(raiz / ".delta-11" / "estado", "camada-*.md"):
        anterior = re.fullmatch(r"camada-(\d)\.md", estado.name)
        if not anterior or (numero and int(anterior.group(1)) >= int(numero.group(1))):
            continue
        if not re.search(rf"(?<![\w-]){re.escape(estado.stem)}(?![\w-])", parte8):
            saida.append(f"FALTA: a parte 8 do plano não cita o estado anterior {estado.name}.")
        decidido = next((c for t, c in secoes(ler_o_registro(estado)).items() if sem_acento(t).startswith("decidido nao fazer")), "")
        for item in (l.strip() for l in decidido.splitlines()):
            if item and not e_molde(item) and not MARCA_DO_DECIDIDO.match(re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", item)):
                saida.append(f"FALTA: item do \"Decidido não fazer\" de {estado.name} sem a marca `nunca`, `só nesta camada` ou `é da Camada N`: {item[:80]}.")
    return saida


def arquivos_mexidos(raiz: Path) -> dict[str, set[str]]:
    """{nome da entrega: arquivos} dos commits da esteira (`Esteira: entrou`): o que cada entrega mexeu de verdade."""
    mexidos: dict[str, set[str]] = {}
    try:
        log = git(raiz, "log", "--format=%x00%s%x01%B", "--name-only")
    except OSError:
        return mexidos
    for bloco in log.split("\x00")[1:]:
        assunto, _, resto = bloco.partition("\x01")
        mensagem, _, arquivos = resto.rpartition("Esteira: entrou")
        if not _ or ":" not in assunto:
            continue
        for nome in assunto.split(":")[0].split(","):
            mexidos.setdefault(nome.strip(), set()).update(a.strip() for a in arquivos.splitlines() if a.strip())
    return mexidos


def antes_de_distribuir(raiz: Path, quadro: str) -> list[str]:
    """O que falta antes de distribuir: o plano de tarefas e os briefs do quadro (na Camada 5, com os das equipes). Só avisa."""
    if carregar_os_segredos().tipo_do_quadro(quadro)[0] not in ("camada", "camadas-juntas", "funcionalidade", "pedido"):
        return [f"FALTA: {quadro} não é um quadro de brief (valem camada-<N>, a reaberta, a reaberta que junta camadas, "
                "funcionalidade-<nome> e pedido-<nome>)."]
    quadros = raiz / ".delta-11" / "quadro"
    if not (quadros / quadro).is_dir():
        return [f"FALTA: o quadro {quadro} não existe em .delta-11/quadro/."]
    principal = quadro
    if QUADRO_DE_EQUIPE.fullmatch(quadro):
        principal = max((n for n in os.listdir(quadros) if camada_das_equipes(n)), key=ordem_da_reabertura, default=quadro)
    grupo = [principal] + (sorted(n for n in os.listdir(quadros) if QUADRO_DE_EQUIPE.fullmatch(n)) if camada_das_equipes(principal) else [])
    saida: list[str] = []
    pasta = quadros / principal
    plano = ler_o_registro(pasta / "plano-de-tarefas.md")
    partes = secoes(plano)
    if not plano:
        saida.append(f"FALTA: {principal} sem o plano de tarefas (plano-de-tarefas.md).")
    else:
        tem = {sem_acento(t) for t in partes}
        do_modelo = titulos_do_modelo(raiz, "plano-de-tarefas.md")
        ausentes = [t for t in do_modelo if sem_acento(t) not in tem]
        saida.append("FALTA: as partes do plano de tarefas não foram conferidas: falta o modelo .delta-11/motor/modelos/plano-de-tarefas.md." if not do_modelo else
                     f"FALTA: o modelo do plano de tarefas está incompleto ({len(do_modelo)} de 9 partes): as partes não foram conferidas." if len(do_modelo) < 9 else
                     f"FALTA: no plano de tarefas, a(s) parte(s) ausente(s): {'; '.join(ausentes)}." if ausentes else "OK: o plano de tarefas com as nove partes.")
    def parte(n: str) -> str:
        return next((c for t, c in partes.items() if t.startswith(n + ".")), "")
    def sem(n: str, primeira: str, coluna_: str, o_que: str) -> None:
        cabecalho, linhas = tabela(parte(n), primeira)
        for l in linhas:
            if vazia(coluna(cabecalho, l, coluna_)):
                saida.append(f"FALTA: {o_que} sem \"{coluna_}\": {l[0] if l else ''}.")
    if plano:
        sem("2", "Marco", "Quem faz", "marco"); sem("2", "Marco", "Até quando", "marco")
        sem("3", "Combinado", "Dono", "combinado"); sem("5", "Onda", "Como se prova", "tarefa")
        sem("7", "O que é", "Quem testou", "peça ou acesso")
        cabecalho, decisoes = tabela(parte("6"), "Decisão")
        for l in decisoes:
            if "à espera do dono" in " ".join(l).lower() or vazia(coluna(cabecalho, l, "O que ficou decidido")):
                saida.append(f"FALTA: decisão em aberto: {l[0]}.")
    for n, primeira in (("2", "Marco"), ("3", "Combinado"), ("5", "Onda"), ("6", "Decisão"), ("7", "O que é")):
        if parte(n).strip() and not tabela(parte(n), primeira)[0] and "nao se aplica" not in sem_acento(parte(n)):
            saida.append(f"FALTA: a parte {n} do plano sem a tabela que começa por \"{primeira}\": as linhas dela não foram conferidas.")
    cab5, tarefas = tabela(parte("5"), "Onda")
    # O número de uma linha é local ao quadro. Duas equipes podem ter um front-1 com prazos e arquivos diferentes.
    briefs: dict[tuple[str, str], Path] = {}
    no_quadro: dict[tuple[str, str], tuple[list[str], list[str]]] = {}
    def nome_do_brief(celula: str) -> str:
        return sem_acento(celula.replace("`", "")).split("/")[-1].removesuffix(".md")
    for q in grupo:
        for b in registros(quadros / q / "briefs", "*.md"):
            briefs[q, sem_acento(b.stem)] = b
        cabecalho, linhas = tabela(ler_o_registro(quadros / q / "quadro.md"), "Brief")
        for l in linhas:
            no_quadro[q, nome_do_brief(coluna(cabecalho, l, "Brief"))] = (cabecalho, l)
    candidatos = set(briefs) | set(no_quadro)
    medidas = carregar_as_medidas() if len(grupo) > 1 and ha_arquivo(Path(__file__).with_name("medidas.py")) else None
    tarefas_por_brief = {}
    for l in tarefas:
        nome = nome_do_brief(coluna(cab5, l, "Brief"))
        origem = ""
        if medidas:
            tarefa = {campo: coluna(cab5, l, campo) for campo in ("brief", "arquivos", "marco")}
            origem, _ = medidas.origem_da_tarefa(tarefa, candidatos, grupo, raiz)
        if not origem:
            # Sem pista de equipe, um único brief com este nome basta, mesmo que o quadro da camada também o cite.
            opcoes = [q for q, n in briefs if n == nome] or [q for q, n in candidatos if n == nome]
            if len(opcoes) == 1:
                origem = opcoes[0]
            elif len(opcoes) > 1:
                saida.append(f"FALTA: não foi possível identificar a equipe da tarefa {nome} no plano.")
                continue
        chave = (origem or principal, nome)
        if chave in tarefas_por_brief:
            saida.append(f"FALTA: duas tarefas no plano para o mesmo brief: {chave[0]}/{nome}.")
        tarefas_por_brief[chave] = l
    rotulos = {}
    for q, nome in set(tarefas_por_brief) | set(briefs):
        rotulos[nome] = rotulos.get(nome, 0) + 1
    def rotulo(chave: tuple[str, str]) -> str:
        q, nome = chave
        return f"{q}/{nome}" if rotulos.get(nome, 0) > 1 else nome
    if plano:
        for chave in sorted(set(tarefas_por_brief) - set(briefs)):
            saida.append(f"FALTA: tarefa sem brief: {rotulo(chave)}.")
        for chave in sorted(set(briefs) - set(tarefas_por_brief)):
            saida.append(f"FALTA: brief sem tarefa no plano: {rotulo(chave)}.")
    titulos = titulos_do_modelo(raiz, "brief.md")
    if briefs and not titulos:
        saida.append("FALTA: as seções dos briefs não foram conferidas: falta o modelo .delta-11/motor/modelos/brief.md.")
    valores = ler_os_valores(raiz).get("valores", {})
    numero, unidade = valores.get("brief_max", [0, ""])
    teto = numero * valores.get("palavras_por_pagina", [500])[0] if str(unidade).startswith("pág") else numero
    if briefs and not teto:
        saida.append("FALTA: o tamanho dos briefs não foi conferido: falta `brief_max` em .delta-11/motor/valores.json.")
    arquivos_do: dict[tuple[str, str], set[str]] = {}
    decisao = []
    for chave, b in sorted(briefs.items()):
        q = chave[0]
        texto = ler_o_registro(b)
        faltas = faltas_do_brief(texto, titulos) if titulos else []
        if faltas:
            saida.append(f"FALTA: o brief {q}/briefs/{b.name} tem seção {'; '.join(faltas)}.")
        if teto and palavras(texto) > teto:
            saida.append(f"FALTA: o brief {q}/briefs/{b.name} com {palavras(texto)} palavras, acima de `brief_max` ({teto}).")
        por_secao = {sem_acento(t): c for t, c in secoes(texto).items()}
        materiais = "\n".join(l for t in ("anexos", "pecas prontas", "dependencias")
                              for l in por_secao.get(t, "").splitlines() if not e_molde(l))
        for citado in caminhos_citados(materiais):
            if not ha_arquivo(raiz / citado) and not (raiz / citado).is_dir():
                saida.append(f"FALTA: o brief {q}/briefs/{b.name} cita material que não existe: {citado}.")
        if PALAVRAS_DE_DECISAO.search(texto):
            decisao.append(f"{b.name} (\"{PALAVRAS_DE_DECISAO.search(texto).group(1)}\")")
        listados = [c for l in texto.splitlines() if sem_acento(l.strip("-* ")).startswith("arquivos") for c in caminhos_citados(l)]
        arquivos_do[chave] = {c.lstrip("./") for c in listados + caminhos_citados(coluna(cab5, tarefas_por_brief.get(chave, []), "Arquivos"))}
    if plano:
        ja_existe = next((l for l in parte("1").splitlines() if "já existe" in l.lower()), "")
        cab7, pecas = tabela(parte("7"), "O que é")
        for citado in caminhos_citados(ja_existe) + [c for l in pecas for c in caminhos_citados(coluna(cab7, l, "Onde está"))]:
            if not ha_arquivo(raiz / citado) and not (raiz / citado).is_dir():
                saida.append(f"FALTA: o plano de tarefas cita material que não existe: {citado}.")
        for l in tarefas:
            if PALAVRAS_DE_DECISAO.search(" ".join(l)):
                decisao.append(f"tarefa {l[1] if len(l) > 1 else l[0]} (\"{PALAVRAS_DE_DECISAO.search(' '.join(l)).group(1)}\")")
    if decisao:
        saida.append(f"INFORMA: palavra de decisão para o CRONOS reler (\"definir\", \"escolher\", \"decidir\", \"priorizar\", \"selecionar\"): {'; '.join(decisao)}.")
    def situacao(chave: tuple[str, str]) -> str:
        cabecalho, l = no_quadro.get(chave, ([], []))
        return comum(coluna(cabecalho, l, "Situação")) or "a fazer"
    presos: dict[str, list[tuple[str, str]]] = {}
    for chave, arquivos in arquivos_do.items():
        if not SITUACAO_QUE_SOLTA.match(situacao(chave)):
            for a in arquivos:
                presos.setdefault(a, []).append(chave)
    for arquivo, donos in sorted(presos.items()):
        if len(donos) > 1:
            quem = ", ".join(f"{q}/{nome}" for q, nome in donos)
            saida.append(f"FALTA: o arquivo {arquivo} em dois briefs ainda presos (a fazer, trabalhando ou bloqueado): {quem}.")
    depende: dict[tuple[str, str], set[str]] = {}
    conhecidos = set(tarefas_por_brief) | set(no_quadro)
    nomes = {nome for _, nome in conhecidos}
    for chave in sorted(conhecidos):
        do_plano = nomes_de(sem_glosa(coluna(cab5, tarefas_por_brief[chave], "Depende de"), nomes)) if chave in tarefas_por_brief else None
        cabecalho, l = no_quadro.get(chave, ([], []))
        do_quadro = nomes_de(sem_glosa(coluna(cabecalho, l, "Depende de"), nomes)) if chave in no_quadro else None
        if do_plano is not None and do_quadro is not None and do_plano != do_quadro:
            saida.append(f"FALTA: \"Depende de\" de {rotulo(chave)} diferente no plano ({', '.join(sorted(do_plano)) or 'nada'}) e no quadro ({', '.join(sorted(do_quadro)) or 'nada'}).")
        depende[chave] = (do_plano if do_plano is not None else do_quadro or set())
    if briefs:
        dividem = {chave for donos in presos.values() if len(donos) > 1 for chave in donos}
        fila = [f"{rotulo(k)} (espera {', '.join(sorted(depende[k]))})" if depende.get(k) else f"{rotulo(k)} (divide arquivo)"
                for k in sorted(briefs, key=rotulo) if depende.get(k) or k in dividem]
        livres = sorted(rotulo(k) for k in briefs if not depende.get(k) and k not in dividem)
        saida.append(f"INFORMA: em fila: {', '.join(fila) or 'nenhuma'}; independentes: {', '.join(livres) or 'nenhuma'}.")
    mexidos = arquivos_mexidos(raiz)
    for chave, arquivos in sorted(arquivos_do.items()):
        cabecalho, l = no_quadro.get(chave, ([], []))
        nome = rotulo(chave)
        linha = re.sub(r"^.*/|\.md$", "", coluna(cabecalho, l, "Quem faz").replace("`", "")) or chave[1]
        # Com nomes repetidos, atribuir toda entrega da camada à mesma linha misturaria as duas equipes.
        feitos = mexidos.get(f"{chave[0]}/{linha}") or mexidos.get(nome)
        if nome == chave[1]:
            feitos = mexidos.get(linha) or feitos
        if feitos is not None and feitos != arquivos:
            saida.append(f"INFORMA: {nome}: a entrega mexeu em {', '.join(sorted(feitos - arquivos)) or 'nada fora do brief'}"
                         f"{'; o brief tinha também ' + ', '.join(sorted(arquivos - feitos)) if arquivos - feitos else ''}.")
    if plano:
        saida += conferir_o_ataque(raiz, pasta, principal, plano, partes)
        saida += conferir_os_estados(raiz, principal, parte("8"))
    return saida


def main(argumentos: list[str], raiz: Path) -> int:
    if len(argumentos) != 1 and not (len(argumentos) == 2 and argumentos[0] in ("--rascunho-do-estado", "--antes-de-distribuir")):
        print("uso: conferencia [--rascunho-do-estado | --antes-de-distribuir] <pasta do quadro> (por exemplo camada-2)")
        return 2
    rascunho = ""
    try:
        if argumentos[0] == "--antes-de-distribuir":
            linhas = antes_de_distribuir(raiz, argumentos[1])
        elif len(argumentos) == 2:
            rascunho, linhas = rascunho_do_estado(raiz, argumentos[1]), []
        else:
            linhas = conferir(raiz, argumentos[0])
    except OSError as erro:  # a última rede: o que nenhuma etapa previu nega o selo com o nome do arquivo, sem traceback
        linhas = [f"FALTA: {nao_abriu(raiz, erro)}"]
    print("\n".join(linhas) if linhas else rascunho, end="\n" if linhas else "")
    return 1 if any(l.startswith("FALTA") for l in linhas) else 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema (o Windows escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:], Path.cwd()))
