#!/usr/bin/env python3
"""O programa do laudo de segurança: junta o que os INSPETORES e o DESTRUIDOR escreveram, diz a situação de cada achado e confere a
versão final. Quem roda é o ATLAS, pela porta dele, na raiz do produto:

  montar         lê `.delta-11/laudo-de-seguranca/achados/*.md` e `decisoes.md` e grava `laudo.json`
  versao-final   procura chave no que vai ao ar e falha grave conhecida nas bibliotecas; passando, grava `versao-final.json`

As formas de linha (campos separados por ` | `):
  Achado: <crítico|alto|médio|baixo> | <assunto> | <arquivo:linha> | <resumo>     só em achados/
  Não testado: <o quê> | <motivo>                                                 só em achados/
  Reconferido: <número do achado> | <versão>                                      só em achados/
  Risco aceito: <número> | <motivo> | <AAAA-MM-DD>                                só em decisoes.md, de crítico ou alto
  Decidido não fazer: <número> | <motivo>                                         só em decisoes.md, de médio ou baixo
  Alarme falso: <número> | <prova>                 de crítico ou alto em decisoes.md; de médio ou baixo, por outro INSPETOR
O número do achado é `<nome do arquivo sem .md>-<ordem no arquivo>`; o autor se sabe pelo nome do arquivo.
A <versão> do `Reconferido:` se copia do `Versão: <base>/<arvore>` do pedido de revisão da correção (ou é um commit, ou uma árvore).

A linha com a palavra escondida (`**Achado:**`, `__Achado__:`, `~~Achado~~:`, `<b>Achado</b>:`, `## Achado:`, `1. Achado:`, `| Achado:`,
`- [ ] Achado:`, `**A**chado:`, caractere invisível, espaço a mais), com a palavra no plural ou depois de outra coluna de tabela é recusada,
nunca ignorada. Em achados/, também a linha de tabela com gravidade e arquivo:linha (juntos, ou em duas células seguidas) sem a palavra.
A versão de que o laudo fala é a do produto (`versao_do_produto`): o motor, as instruções e `referencias/` não a mudam. A do laudo é a
AUDITADA, fixada em `versao-auditada.json` pelo pedido de auditoria (`gravar_a_versao_auditada`), junto com a foto dos arquivos de achados
que já existiam: o `montar` nunca a recalcula, e só grava o laudo com um arquivo novo ou mudado de um INSPETOR e um do DESTRUIDOR.

A saída nunca mostra um segredo nem o resumo de um achado: só contagens, número do achado e arquivo:linha.
"""
from __future__ import annotations

import contextlib
import errno
import hashlib
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path, PurePosixPath

if os.name == "nt":
    for _fluxo in (sys.stdout, sys.stderr):
        try:
            _fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass

PASTA_DO_LAUDO = ".delta-11/laudo-de-seguranca"
# `<pasta do quadro>-<papel>-<n>.md`: a auditoria de cada quadro tem o arquivo dela (a reaberta não escreve por cima do achado antigo);
# o nome antigo, sem a pasta, continua lido.
NOME_DE_ARQUIVO_DE_ACHADOS = re.compile(r"(?:[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*-)?(inspetor|destruidor)-[0-9]+\.md")
CRIADOS_PELO_SISTEMA = {"thumbs.db", "desktop.ini"}  # e os que começam com ponto (.DS_Store)
GRAVIDADES = {"critico": "crítico", "alto": "alto", "medio": "médio", "baixo": "baixo"}
GRAVES = ("crítico", "alto")
CAMPOS = {"achado": 4, "nao testado": 2, "reconferido": 2, "risco aceito": 3, "alarme falso": 2, "decidido nao fazer": 2}
COMECO_DE_LINHA = re.compile("(%s)\\b" % "|".join(CAMPOS))
ENFEITE = re.compile(r"^(?:[#>\-*+_`|\s]|\d+[.)]|\[[ xX]\])+")  # o que o markdown põe antes da palavra
# O esqueleto de uma linha: só letras, números, `:` e `|`. Negrito, sublinhado, riscado, etiqueta, crase e caractere invisível somem.
# Cada um vira espaço; para o que foi posto NO MEIO da palavra há a segunda leitura (`leituras`).
MARCAS_DE_ENFASE = "*_~`"
ETIQUETA = re.compile(r"<[^<>]*>")
FORA_DO_ESQUELETO = re.compile(r"[^a-z0-9:|]+")
PALAVRA_COM_ENFEITE = re.compile("(%s) ?:" % "|".join(CAMPOS))
COM_ENFEITE = ("escreva a palavra do laudo sem nada antes nem no meio dela (negrito, itálico, riscado, etiqueta de HTML, título, citação, número "
               "de lista, crase, tabela, caixa de marcar, caractere invisível ou espaço a mais): a linha começa pela palavra, sozinha ou depois "
               'de "- " ou "* "')
# A linha que parece um registro e não começa pela palavra no singular: plural, ou uma coluna de tabela antes. O `|` depois dela se procura
# à parte, sem `.*` no padrão: numa linha enorme, o `.*\|` não termina.
PALAVRA_NO_MEIO = re.compile(r"(?<![a-z0-9])(achados?|nao testados?|reconferidos?|riscos? aceitos?|alarmes? falsos?|decididos? nao fazer) ?:")
NO_PLURAL_OU_NO_MEIO = ("palavra do laudo no plural ou fora do começo da linha: cada achado vai numa linha só, começando pela palavra no "
                        "singular, como `Achado: <gravidade> | <assunto> | <arquivo:linha> | <resumo>`")
# O achado escrito como linha de tabela, sem a palavra do laudo: uma célula é a gravidade e outra tem arquivo:linha (`10:30` não é arquivo).
GRAVIDADES_EM_TABELA = {"critico", "critica", "alto", "alta", "medio", "media", "baixo", "baixa", "critical", "high", "medium", "low"}
ARQUIVO_E_LINHA = re.compile(r"(?<![^\s|:])([^\s:|]+):[0-9]+")
LETRA_DE_CAMINHO = re.compile(r"[a-z_./]")
PONTO_E_LETRA = re.compile(r"\.[a-z]")  # `login.ts`
ACHADO_SEM_PALAVRA = ("linha com gravidade e arquivo:linha entre `|`, sem a palavra do laudo: se é um achado, escreva "
                      "`Achado: <gravidade> | <assunto> | <arquivo:linha> | <resumo>`; se não é, escreva a linha sem `|`")
VERSAO_ESCRITA = re.compile(r"(?:(?:[0-9a-f]{64}|[0-9a-f]{40})/)?(?:[0-9a-f]{64}|[0-9a-f]{40})")  # `<base>/<arvore>`, commit ou árvore
VERSAO_TORTA = ("a versão do Reconferido tem de ser a do pedido de revisão (`Versão: <base>/<arvore>`) ou um commit inteiro (40 letras)")
VERSAO_DESCONHECIDA = ("a versão do Reconferido não existe no git deste produto: copie o `Versão:` do pedido de revisão da correção")
SO_EM_ACHADOS = ("achado", "nao testado", "reconferido")
SO_EM_DECISOES = ("risco aceito", "decidido nao fazer")
# A mesma conta de `do_motor` da esteira; o caso "a cópia de CONTROLE e de do_motor é igual à da esteira", do testar-laudo.py, prende as duas.
CONTROLE = {"esteira", "claude.md", "claude.local.md", "agents.md", ".mcp.json", ".worktreeinclude"}
SEM_VERSAO = "não há versão entregue para auditar"  # só a versão final pede a pasta entregue
SEM_VERSAO_AUDITADA = "não há versão auditada: a auditoria da camada começa por `sh esteira auditoria`."
QUEM_NADA_ACHOU = "quem não achou nada escreve o arquivo mesmo assim, dizendo o que atacou ou leu"
PECAS_PREPARADAS = ".delta-11/pecas/preparadas.json"
PASTA_NAO_DECLARADA = "pasta publicada não declarada"
NOME_DA_GRAVIDADE = {"CRITICAL": "crítica", "HIGH": "alta", "MODERATE": "média", "MEDIUM": "média", "LOW": "baixa"}
USO = "uso, na raiz do produto: laudo.py montar | laudo.py versao-final"


CARREGADOS: dict = {}


def ao_lado(nome: str):
    """Um programa do motor que mora na mesma pasta deste (o `python -I` não procura nela sozinho), carregado uma vez só."""
    if nome not in CARREGADOS:
        especificacao = importlib.util.spec_from_file_location(nome, Path(__file__).resolve().parent / f"{nome}.py")
        modulo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)
        CARREGADOS[nome] = modulo
    return CARREGADOS[nome]


# ---------------------------------------------------------------- as linhas do laudo
def sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)).lower()


def esqueleto(texto: str, tirar_etiquetas: bool = True) -> str:
    texto = sem_acento(texto)
    if tirar_etiquetas:
        texto = ETIQUETA.sub(" ", texto)
    return " ".join(FORA_DO_ESQUELETO.sub(" ", texto).split())


def sem_marcas(texto: str) -> str:
    """Sem as marcas de ênfase e os caracteres invisíveis (categoria `Cf`), sem espaço no lugar."""
    return "".join(c for c in texto if c not in MARCAS_DE_ENFASE and unicodedata.category(c) != "Cf")


def leituras(linha: str) -> list[str]:
    """A linha como veio e, no que mudar, sem marcas e sem etiquetas, e sem marcas com as etiquetas (tirá-las leva junto o que há dentro)."""
    return list(dict.fromkeys((linha, sem_marcas(ETIQUETA.sub("", linha)), sem_marcas(linha))))


def tem_arquivo_e_linha(celula: str) -> bool:
    return any(LETRA_DE_CAMINHO.search(m.group(1)) for m in ARQUIVO_E_LINHA.finditer(celula))


def e_gravidade(celula: str) -> bool:
    if not celula.strip():
        return False
    return esqueleto(celula) in GRAVIDADES_EM_TABELA or ("<" in celula and esqueleto(celula, tirar_etiquetas=False) in GRAVIDADES_EM_TABELA)


def miolo(celula: str) -> str:
    """O que a célula diz, sem etiqueta nem ênfase; a que é só `<algo>` diz `algo`."""
    return (ETIQUETA.sub("", celula).strip() or celula.strip().strip("<>")).strip(MARCAS_DE_ENFASE + " ")


def arquivo_e_linha_em_duas_celulas(celulas: list[str]) -> bool:
    """Uma célula que é só um caminho de arquivo e, logo depois, uma célula só com número."""
    for caminho, numero in zip(celulas, celulas[1:]):
        if not miolo(numero).isdigit():
            continue
        dito = miolo(caminho)
        if len(dito.split()) == 1 and ("/" in dito or PONTO_E_LETRA.search(dito)):
            return True
    return False


def recusa_de_linha_sem_a_palavra(linha: str, de_achados: bool) -> str:
    """O motivo para recusar a linha que não começa pela palavra mas é, ao que parece, um registro; vazio quando é texto livre."""
    lidas = leituras(linha)
    if any(PALAVRA_COM_ENFEITE.match(esqueleto(ENFEITE.sub("", lida.strip()))) for lida in lidas):
        return COM_ENFEITE
    for lida in lidas:
        # com as etiquetas também: `<!-- Achado: a | b -->` perde os `|` quando elas saem
        for tirar_etiquetas in ((True, False) if "<" in lida else (True,)):
            tudo = esqueleto(lida, tirar_etiquetas)
            achou = PALAVRA_NO_MEIO.search(tudo)
            if achou and tudo.find("|", achou.end()) != -1:
                return NO_PLURAL_OU_NO_MEIO
    if de_achados and "|" in linha:
        for lida in lidas:
            celulas = sem_acento(lida).split("|")
            if any(map(e_gravidade, celulas)) and (any(map(tem_arquivo_e_linha, celulas)) or arquivo_e_linha_em_duas_celulas(celulas)):
                return ACHADO_SEM_PALAVRA
    return ""


# ---------------------------------------------------------------- o que há no disco
def nao_ha(erro: OSError) -> bool:
    """O erro que quer dizer "não há nada ali": não achou, ou o nome não pode existir (123 no Windows, nome longo demais nos outros).
    Os outros (permissão, laço de atalhos) continuam erro."""
    return (isinstance(erro, (FileNotFoundError, NotADirectoryError)) or getattr(erro, "winerror", None) == 123
            or erro.errno == errno.ENAMETOOLONG)


def olhar(caminho: Path, seguir: bool = False) -> os.stat_result | None:
    """O que há em `caminho`, ou None quando não há nada. Não conseguir olhar (permissão) levanta OSError: nunca vale como "não existe"."""
    try:
        return os.stat(caminho) if seguir else os.lstat(caminho)
    except OSError as erro:
        if nao_ha(erro):
            return None
        raise


def como_o_disco_compara(nome: str) -> str:
    """No Mac e no Windows a caixa e a forma do acento não separam dois nomes; no Linux separam."""
    return nome if sys.platform == "linux" else unicodedata.normalize("NFC", nome).casefold()


def falta_mesmo(raiz: Path, nome: str) -> bool:
    """O nome que o índice do git lista está mesmo fora do disco? Só a listagem da pasta de cima prova isso: o tipo do erro não basta (no
    Windows, um caminho longo demais chega igual ao de um arquivo que não existe). Não conseguir listar levanta OSError."""
    pasta = raiz
    for pedaco in PurePosixPath(nome).parts:
        try:
            with os.scandir(pasta) as itens:
                la_dentro = {como_o_disco_compara(item.name) for item in itens}
        except NotADirectoryError:
            return True
        if como_o_disco_compara(pedaco) not in la_dentro:
            return True
        pasta = pasta / pedaco
    return False


def e_ponto_de_atalho(st) -> bool:
    """Atalho, ou junção de pasta do Windows (o `is_symlink` não a vê). As outras marcas do Windows (a do OneDrive) não contam."""
    marcas = (getattr(stat, "IO_REPARSE_TAG_SYMLINK", 0xA000000C), getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003))
    return stat.S_ISLNK(st.st_mode) or getattr(st, "st_reparse_tag", 0) in marcas


def ler_tudo(raiz: Path) -> dict:
    """Os achados, as decisões do ATLAS e do CRONOS, o que não foi testado, as linhas recusadas e as que não contam (avisos)."""
    pasta = Path(raiz) / PASTA_DO_LAUDO
    lido = {"achados": [], "decisoes": [], "nao_testado": [], "tortas": [], "avisos": []}
    referencias: list[dict] = []  # as linhas que apontam um achado: só se julgam depois de todos os achados lidos
    arquivos: list[tuple[Path, str]] = []
    conteudos: dict[str, str] = {}  # o que cada versão escrita num `Reconferido:` vale, para não chamar o git duas vezes

    def de_verdade(caminho: Path, onde: str):
        """O stat do arquivo ou da pasta que se vai ler; None se não há. O atalho e o que não se consegue olhar viram recusa."""
        try:
            st = olhar(caminho)
        except OSError as erro:
            lido["tortas"].append(f"{onde}: não consegui olhar o arquivo ({type(erro).__name__})")
            return None
        if st is not None and e_ponto_de_atalho(st):
            lido["tortas"].append(f"{onde}: é um atalho; escreva o arquivo de verdade no lugar dele")
            return None
        return st

    dentro: list[Path] = []
    try:
        st = olhar(pasta / "achados")
        if st is not None and e_ponto_de_atalho(st):
            lido["tortas"].append("achados: é um atalho; escreva os arquivos numa pasta de verdade")
        elif st is not None and stat.S_ISDIR(st.st_mode):
            dentro = sorted((pasta / "achados").iterdir())
    except OSError as erro:
        lido["tortas"].append(f"achados: não consegui listar a pasta ({type(erro).__name__})")
    for caminho in dentro:
        nome = caminho.name
        if nome.startswith(".") or nome.lower() in CRIADOS_PELO_SISTEMA:
            continue
        fora_do_nome = f"achados/{nome}: nome fora de `<pasta do quadro>-inspetor-<n>.md` e `<pasta do quadro>-destruidor-<n>.md`"
        do_nome = NOME_DE_ARQUIVO_DE_ACHADOS.fullmatch(nome)
        if not do_nome:
            lido["tortas"].append(fora_do_nome)
            continue
        st = de_verdade(caminho, f"achados/{nome}")
        if st is None:
            continue
        if stat.S_ISREG(st.st_mode):
            arquivos.append((caminho, do_nome.group(1)))
        else:
            lido["tortas"].append(fora_do_nome)
    if de_verdade(pasta / "decisoes.md", "decisoes.md") is not None:
        arquivos.append((pasta / "decisoes.md", "decisoes"))

    for caminho, papel in arquivos:
        onde_do_arquivo = caminho.relative_to(pasta).as_posix()
        try:
            texto = caminho.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            lido["tortas"].append(f"{onde_do_arquivo}: não consegui ler como texto UTF-8")
            continue
        ordem = 0
        for numero_da_linha, linha in enumerate(texto.splitlines(), 1):
            limpa = re.sub(r"^[-*]\s+", "", linha.strip())
            comparavel = sem_acento(limpa)
            comeco = COMECO_DE_LINHA.match(comparavel)
            if not comeco:
                motivo = recusa_de_linha_sem_a_palavra(linha, papel != "decisoes")
                if motivo:
                    lido["tortas"].append(f"{onde_do_arquivo}:{numero_da_linha}: {motivo}")
                continue  # texto livre
            tipo = comeco.group(1)
            onde = f"{onde_do_arquivo}:{numero_da_linha}"
            recusar = lambda motivo, onde=onde: lido["tortas"].append(f"{onde}: {motivo}")
            if tipo == "achado":
                ordem += 1
            if papel == "decisoes" and tipo in SO_EM_ACHADOS:
                recusar("esta linha só vai nos arquivos de achados/")
                continue
            if papel != "decisoes" and tipo in SO_EM_DECISOES:
                recusar("esta linha só vai em decisoes.md")
                continue
            if papel == "destruidor" and tipo == "alarme falso":
                recusar("o DESTRUIDOR não diz alarme falso")
                continue
            com_dois_pontos = ":" in limpa and comparavel[comeco.end():].lstrip().startswith(":")  # logo depois da palavra
            campos = [c.strip() for c in limpa.split(":", 1)[1].split("|")] if com_dois_pontos else []
            if len(campos) != CAMPOS[tipo] or not all(campos):
                recusar(f"fora da forma: são {CAMPOS[tipo]} campos preenchidos, separados por ` | `, depois dos dois-pontos")
                continue
            if tipo == "achado":
                gravidade = GRAVIDADES.get(sem_acento(campos[0]))
                if not gravidade:
                    recusar("a gravidade é crítico, alto, médio ou baixo")
                    continue
                lido["achados"].append({"numero": f"{caminho.stem}-{ordem}", "gravidade": gravidade, "assunto": campos[1], "onde": campos[2],
                                        "resumo": campos[3], "autor": papel, "arquivo": caminho.stem, "reconferidos": [], "alarmes": []})
            elif tipo == "nao testado":
                lido["nao_testado"].append({"o_que": campos[0], "motivo": campos[1], "onde": onde})
            else:
                referencia = {"tipo": tipo, "numero": campos[0], "campos": campos, "papel": papel, "arquivo": caminho.stem, "onde": onde}
                if tipo == "risco aceito":
                    try:
                        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", campos[2]):
                            raise ValueError
                        referencia["prazo"] = date.fromisoformat(campos[2])
                    except ValueError:
                        recusar("a data do prazo é AAAA-MM-DD e tem de existir")
                        continue
                elif tipo == "reconferido":
                    escrita = campos[1].lower()
                    if not VERSAO_ESCRITA.fullmatch(escrita):  # a forma se confere antes: nada que não seja hexadecimal vai ao git
                        recusar(VERSAO_TORTA)
                        continue
                    ref = escrita.split("/")[-1]
                    if ref not in conteudos:
                        conteudos[ref] = versao_do_produto(raiz, ref)
                    if not conteudos[ref]:
                        recusar(VERSAO_DESCONHECIDA)
                        continue
                    referencia["versao"] = conteudos[ref]
                referencias.append(referencia)

    achados = {a["numero"]: a for a in lido["achados"]}
    for r in referencias:
        achado = achados.get(r["numero"])
        grave = achado is not None and achado["gravidade"] in GRAVES
        if achado is None:
            lido["tortas"].append(f"{r['onde']}: não existe achado com esse número")
        elif r["tipo"] == "reconferido":
            achado["reconferidos"].append((r["papel"], r["versao"]))
        elif r["tipo"] == "risco aceito" and not grave:
            lido["tortas"].append(f"{r['onde']}: risco aceito é só de achado crítico ou alto (médio e baixo: `Decidido não fazer:`)")
        elif r["tipo"] == "decidido nao fazer" and grave:
            lido["tortas"].append(f"{r['onde']}: achado crítico ou alto não aceita `Decidido não fazer:`")
        elif r["tipo"] == "alarme falso" and r["papel"] == "decisoes" and not grave:
            lido["tortas"].append(f"{r['onde']}: o alarme falso de achado médio ou baixo é de um INSPETOR que não seja o autor, no arquivo dele")
        elif r["tipo"] == "alarme falso" and r["papel"] == "inspetor" and grave:
            lido["avisos"].append(f"{r['onde']}: não conta: o alarme falso de achado crítico ou alto é em decisoes.md")
        elif r["tipo"] == "alarme falso" and r["papel"] == "inspetor" and r["arquivo"] == achado["arquivo"]:
            lido["avisos"].append(f"{r['onde']}: não conta: quem levantou o achado não diz que ele é alarme falso")
        elif r["tipo"] == "alarme falso" and r["papel"] == "inspetor":
            achado["alarmes"].append(r["arquivo"])
        else:
            lido["decisoes"].append(r)
    return lido


def ler_os_achados(raiz: Path) -> tuple[list[dict], list[str]]:
    """(os achados, as linhas e os arquivos recusados, cada um como `arquivo:linha: motivo`)."""
    lido = ler_tudo(raiz)
    return lido["achados"], lido["tortas"]


def ler_as_decisoes(raiz: Path) -> tuple[list[dict], list[str]]:
    """(as decisões de decisoes.md, as mesmas recusas de `ler_os_achados`): o que `situacao` pede como `decisoes`."""
    lido = ler_tudo(raiz)
    return lido["decisoes"], lido["tortas"]


def versoes_da_correcao(achado: dict) -> set[str]:
    """As versões em que o DESTRUIDOR e um INSPETOR reconferiram o achado."""
    por_papel = lambda papel: {v for p, v in achado["reconferidos"] if p == papel}
    return por_papel("destruidor") & por_papel("inspetor")


def situacao(achado: dict, decisoes: list[dict], hoje: date) -> str:
    if versoes_da_correcao(achado):
        return "corrigido"
    do_achado = [d for d in decisoes if d["numero"] == achado["numero"]]
    grave = achado["gravidade"] in GRAVES
    if (grave and any(d["tipo"] == "alarme falso" for d in do_achado)) or (not grave and achado["alarmes"]):
        return "alarme falso"
    if grave and any(d["tipo"] == "risco aceito" and hoje <= d["prazo"] for d in do_achado):
        return "risco aceito"
    if not grave and any(d["tipo"] == "decidido nao fazer" for d in do_achado):
        return "decidido não fazer"
    return "aberto"


def versoes_validas(raiz: Path) -> set[str]:
    """A versão do laudo gravado e cada versão em que um achado ficou corrigido."""
    validas = {v for a in ler_tudo(raiz)["achados"] for v in versoes_da_correcao(a)}
    try:
        validas.add(json.loads((Path(raiz) / PASTA_DO_LAUDO / "laudo.json").read_text(encoding="utf-8"))["versao"])
    except (OSError, ValueError, KeyError, TypeError):
        pass  # ainda sem laudo
    return validas


# ---------------------------------------------------------------- a versão entregue
def do_motor(arquivo: str) -> bool:
    a = arquivo.lower()
    partes = PurePosixPath(a).parts
    return (partes[:1] in ((".delta-11",), (".claude",)) or a in CONTROLE
            or ".claude" in partes or (partes[-1:] or ("",))[0] in ("claude.md", "claude.local.md", "agents.md", ".mcp.json"))


def git(raiz: Path, *args: str) -> bytes | None:
    try:
        feito = subprocess.run(["git", "-C", str(raiz), *args], capture_output=True, timeout=600)
    except (OSError, subprocess.SubprocessError):
        return None
    return feito.stdout if feito.returncode == 0 else None


def do_produto(caminho: str) -> bool:
    """O que o DESTRUIDOR e o INSPETOR auditam: não é o motor, nem rascunho, nem o que o instalador vai acrescentando."""
    baixo = caminho.lower()
    fora = (".rascunho/", *ao_lado("conferencia").DE_FORA_DO_PRODUTO)
    return not (do_motor(caminho) or baixo.startswith(fora) or baixo in (".gitignore", ".gitattributes"))


def versao_do_produto(raiz: Path, arvore: str = "HEAD") -> str:
    """A conta de `conferencia.versao_do_codigo`, só com os arquivos do produto. Vazio sem git ou sem commit."""
    lista = git(raiz, "ls-tree", "-r", "-z", "--full-tree", arvore)
    if lista is None:
        return ""
    entradas = [e for e in lista.split(b"\0") if e and do_produto(e.split(b"\t", 1)[-1].decode("utf-8", "surrogateescape"))]
    return hashlib.sha1(b"\n".join(entradas)).hexdigest()


def versao_entregue(raiz: Path) -> str:
    """A versão do último commit, só quando o que está na pasta é ela: vazio sem git, sem commit ou com mudança do produto não entregue."""
    situacao_do_git = git(raiz, "status", "--porcelain", "-z", "--untracked-files=all")
    if situacao_do_git is None:
        return ""
    itens = iter(situacao_do_git.decode("utf-8", "surrogateescape").split("\0"))
    for item in itens:
        if not item:
            continue
        caminhos = [item[3:]]
        if set(item[:2]) & {"R", "C"}:
            caminhos.append(next(itens, ""))  # o nome antigo
        if any(c and do_produto(c) for c in caminhos):
            return ""
    return versao_do_produto(raiz, "HEAD")


@contextlib.contextmanager
def dizendo_o_nome(caminho: Path):
    """O disco que falha no meio da leitura ou da gravação não diz qual era o arquivo: o erro sai daqui com o nome."""
    try:
        yield
    except OSError as erro:
        erro.filename = erro.filename or str(caminho)
        raise


def gravar(raiz: Path, nome: str, conteudo: dict) -> None:
    pasta = Path(raiz) / PASTA_DO_LAUDO
    pasta.mkdir(parents=True, exist_ok=True)
    with dizendo_o_nome(pasta / nome), open(pasta / nome, "w", encoding="utf-8", newline="") as arquivo:  # o `newline` do `write_text` não existe no 3.9
        arquivo.write(json.dumps(conteudo, ensure_ascii=False, indent=2) + "\n")


# ---------------------------------------------------------------- a versão auditada
def fotografar_os_achados(raiz: Path) -> dict[str, str]:
    """`achados/<nome>.md` -> a impressão do conteúdo, de cada arquivo de achados de verdade (atalho não entra). O que não se consegue
    abrir levanta OSError: quem chama diz o motivo (o `main` daqui; o `sh esteira auditoria`, o dela)."""
    pasta = Path(raiz) / PASTA_DO_LAUDO / "achados"
    st = olhar(pasta)
    if st is None or e_ponto_de_atalho(st) or not stat.S_ISDIR(st.st_mode):
        return {}
    foto = {}
    for c in sorted(pasta.iterdir()):
        if not NOME_DE_ARQUIVO_DE_ACHADOS.fullmatch(c.name):
            continue
        st = olhar(c)
        if st is not None and stat.S_ISREG(st.st_mode):
            with dizendo_o_nome(c):
                foto[f"achados/{c.name}"] = hashlib.sha1(c.read_bytes()).hexdigest()
    return foto


def ler_a_versao_auditada(raiz: Path) -> tuple[str, dict[str, str]]:
    """(a versão auditada, a foto dos achados no pedido). `("", {})` sem o arquivo ou com ele torto."""
    try:
        dado = json.loads((Path(raiz) / PASTA_DO_LAUDO / "versao-auditada.json").read_text(encoding="utf-8"))
        versao, foto = dado["versao"], dado["achados_no_pedido"]
        if re.fullmatch(r"[0-9a-f]{40}", versao) and isinstance(foto, dict) and all(isinstance(v, str) for v in foto.values()):
            return versao, foto
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return "", {}


def gravar_a_versao_auditada(raiz: Path, versao: str) -> Path:
    """O pedido de auditoria fixa aqui a versão (a de `versao_do_produto`). Na mesma versão, a foto do primeiro pedido fica."""
    versao = versao.lower()
    if not re.fullmatch(r"[0-9a-f]{40}", versao):
        raise ValueError("a versão auditada são 40 letras hexadecimais")
    if ler_a_versao_auditada(raiz)[0] != versao:
        gravar(raiz, "versao-auditada.json", {"versao": versao, "achados_no_pedido": fotografar_os_achados(raiz)})
    return Path(raiz) / PASTA_DO_LAUDO / "versao-auditada.json"


def montar(raiz: Path) -> int:
    raiz = Path(raiz)
    try:
        (raiz / PASTA_DO_LAUDO / "laudo.json").unlink()  # um `montar` recusado nunca deixa o laudo velho no lugar
    except FileNotFoundError:
        pass
    versao, foto = ler_a_versao_auditada(raiz)
    if not versao:
        print(f"LAUDO: {SEM_VERSAO_AUDITADA}")
        return 1
    lido = ler_tudo(raiz)
    novos = sorted(nome for nome, marca in fotografar_os_achados(raiz).items() if foto.get(nome) != marca)
    problemas = list(lido["tortas"])
    faltam = [papel.upper() for papel in ("inspetor", "destruidor") if not any(NOME_DE_ARQUIVO_DE_ACHADOS.fullmatch(n[len("achados/"):])[1] == papel for n in novos)]
    if faltam:
        problemas.append(f"falta arquivo do {' e do '.join(faltam)} em achados/, novo ou mudado desde o pedido de auditoria: {QUEM_NADA_ACHOU}")
    if problemas:
        print(f"LAUDO: não gravei: {len(problemas)} problema(s). Quem escreveu corrige (ou escreve o que falta) e o ATLAS roda de novo.")
        for problema in problemas:
            print(f"  {problema}")
        return 1
    hoje = date.today()
    achados = [{**{c: a[c] for c in ("numero", "gravidade", "assunto", "onde", "resumo")}, "situacao": situacao(a, lido["decisoes"], hoje)}
               for a in lido["achados"]]
    corrigidas = sorted({v for a in lido["achados"] for v in versoes_da_correcao(a)})
    gravar(raiz, "laudo.json", {"versao": versao, "versoes_corrigidas": corrigidas, "achados": achados, "nao_testado": lido["nao_testado"],
                                "arquivos_da_auditoria": novos, "montado_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S")})  # hora local: o sim do uso vem depois (Tarefa 10)
    contagem = lambda campo, ordem: ", ".join(f"{n} {v}" for v in ordem if (n := sum(a[campo] == v for a in achados))) or "nenhum"
    abertos = [a["numero"] for a in achados if a["situacao"] == "aberto"]
    print(f"LAUDO gravado em {PASTA_DO_LAUDO}/laudo.json: {len(achados)} achado(s) e {len(lido['nao_testado'])} não testado(s).")
    print(f"  por gravidade: {contagem('gravidade', GRAVIDADES.values())}")
    print(f"  por situação: {contagem('situacao', ('aberto', 'corrigido', 'risco aceito', 'alarme falso', 'decidido não fazer'))}")
    if abertos:
        print(f"  abertos: {', '.join(abertos)}")
    for aviso in lido["avisos"]:
        print(f"  aviso: {aviso}")
    return 0


# ---------------------------------------------------------------- a versão final
def linha_publicado(raiz: Path) -> str | None:
    """O valor da linha `publicado:` de esteira-comandos.txt, lida como a esteira lê; None sem a linha."""
    comandos = Path(raiz) / "esteira-comandos.txt"
    try:
        with dizendo_o_nome(comandos), open(comandos, encoding="utf-8", errors="replace") as arquivo:
            texto = arquivo.read()
    except FileNotFoundError:
        return None
    return next((m.group(1).strip() for l in texto.splitlines() if (m := re.match(r"publicado\s*:(.*)$", l.strip()))), None)


def ha_atalho(nome: str) -> str:
    return f"há um atalho no que vai ao ar ({nome}): troque o atalho pelo arquivo"


def atalho_no_caminho(raiz: Path, caminho: str) -> str:
    """O primeiro pedaço de `caminho` (a partir da raiz) que é um atalho, ou vazio."""
    atual, andado = raiz, []
    for parte in Path(caminho).parts:  # `Path`: no Windows o `\` também separa
        atual, andado = atual / parte, [*andado, parte]
        if parte == "..":
            continue
        st = olhar(atual)
        if st is None:
            return ""
        if e_ponto_de_atalho(st):
            return "/".join(andado)
    return ""


def arquivos_do_git(raiz: Path) -> tuple[list[Path], str]:
    """(os arquivos que o git acompanha e que existem, o problema). Atalho se recusa, nunca se segue."""
    lista = git(raiz, "ls-files", "-s", "-z")
    if lista is None:
        return [], "o git não listou os arquivos do produto"
    arquivos: dict[str, Path] = {}
    for entrada in lista.decode("utf-8", "surrogateescape").split("\0"):
        if not entrada:
            continue
        dados, nome = entrada.split("\t", 1)
        # o modo 120000 é o atalho também onde ele chega ao disco como arquivo comum (Windows sem a permissão)
        atalho = nome if dados.startswith("120000 ") else atalho_no_caminho(raiz, nome)
        if atalho:
            return [], ha_atalho(atalho)
        try:
            st = os.lstat(raiz / nome)
        except OSError:
            if falta_mesmo(raiz, nome):
                continue  # apagado do disco: não há o que olhar
            raise  # está lá e não se deixa olhar: nunca se pula
        if stat.S_ISREG(st.st_mode):
            arquivos[nome] = raiz / nome
    return list(arquivos.values()), ""


def arquivos_publicados(raiz: Path) -> tuple[str, list[Path], str]:
    """(a pasta publicada ou `pasta publicada não declarada`, os arquivos dela, o problema). A pasta vem da linha `publicado: <pasta>` de
    esteira-comandos.txt; sem a linha, ou sendo ela a raiz do produto, valem os arquivos que o git acompanha."""
    nome = linha_publicado(raiz)
    if nome is None:
        return (PASTA_NAO_DECLARADA, *arquivos_do_git(raiz))
    fora = "a linha `publicado:` de esteira-comandos.txt tem de dizer uma pasta de dentro do produto"
    if not nome or Path(nome).is_absolute():
        return nome, [], fora
    atalho = atalho_no_caminho(raiz, nome)
    if atalho:
        return nome, [], ha_atalho(atalho)
    pasta = raiz / nome
    vazia = f"a pasta da linha `publicado:` ({nome}) não existe ou está vazia: monte o produto antes"
    try:
        raiz_de_fato, pasta_de_fato = raiz.resolve(), pasta.resolve()
    except OSError as erro:  # o Python antigo do Windows levanta aqui o nome que não pode existir
        if nao_ha(erro):
            return nome, [], vazia
        raise
    if raiz_de_fato == pasta_de_fato:
        return (".", *arquivos_do_git(raiz))
    if raiz_de_fato not in pasta_de_fato.parents:
        return nome, [], fora
    topo = olhar(pasta, seguir=True)  # "não há" só vale para o que o dono escreveu; dali para dentro, todo erro levanta
    if topo is None or not stat.S_ISDIR(topo.st_mode):
        return nome, [], vazia
    arquivos = []

    def parar(erro: OSError) -> None:  # o `os.walk` cala a pasta que não consegue listar
        raise erro

    for atual, pastas, nomes in os.walk(pasta, onerror=parar, followlinks=False):
        pastas.sort()
        for dentro in [*pastas, *sorted(nomes)]:
            caminho = Path(atual) / dentro
            st = os.lstat(caminho)  # a listagem acabou de devolver o nome: ele existe
            if e_ponto_de_atalho(st):  # antes de o `os.walk` descer: ele atravessa a junção do Windows
                return nome, [], ha_atalho(caminho.relative_to(raiz).as_posix())
            if dentro in nomes and stat.S_ISREG(st.st_mode):
                arquivos.append(caminho)
    if not arquivos:
        return nome, [], vazia
    return Path(nome).as_posix(), sorted(arquivos), ""  # no Windows, `a\dist` se grava `a/dist`


def conferir_as_bibliotecas(raiz: Path) -> tuple[int, list[dict], list[str]]:
    """(quantas foram consultadas, as falhas que só avisam, o que trava), pelas peças de `.delta-11/pecas/preparadas.json`."""
    caminho = raiz / PECAS_PREPARADAS
    if olhar(caminho, seguir=True) is None:
        return 0, [], []
    try:
        preparadas = json.loads(caminho.read_text(encoding="utf-8-sig"))
        lista = [p for p in preparadas["pecas"] if not p.get("ja_vem")]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return 0, [], [f"não consegui ler {PECAS_PREPARADAS}"]
    pecas = ao_lado("pecas")
    consultadas, avisos, travas = 0, [], []
    for peca in lista:
        nome, versao = str(peca.get("nome") or "?"), str(peca.get("versao") or "")
        loja = str(peca.get("registro") or preparadas.get("loja") or "")
        if not versao:
            travas.append(f"{nome}: peça sem versão em {PECAS_PREPARADAS}")
            continue
        if loja not in pecas.REGISTROS:
            travas.append(f"{nome}@{versao}: registro desconhecido ({loja or 'nenhum'})")
            continue
        falhas = pecas.falhas_conhecidas(loja, nome, versao)
        if falhas is None:
            travas.append(f"{nome}@{versao}: a consulta de falhas conhecidas não respondeu")
            continue
        consultadas += 1
        for codigo, gravidade, _ in falhas:
            rotulo = "maliciosa" if codigo.startswith("MAL-") else NOME_DA_GRAVIDADE.get(gravidade, "não informada")
            if pecas.e_grave(codigo, gravidade):
                travas.append(f"{nome}@{versao}: falha conhecida de gravidade {rotulo} ({codigo})")
            else:
                avisos.append({"nome": nome, "versao": versao, "gravidade": rotulo, "falha": codigo})
    return consultadas, avisos, travas


def avisos_que_ficam(raiz: Path, arquivos, segredos) -> list[tuple[str, int, str]]:
    """O aviso nunca barra a versão final (28/12): a suspeita no que vai ao ar e os avisos da entrega ainda sem `Aval:`, para o dono
    decidir. Arquivo, linha e tipo; nunca o valor."""
    liberacoes = segredos.ler_liberacoes(raiz)
    achados = set(segredos.avisos_sem_resposta(raiz))
    for caminho in map(Path, arquivos):
        dados = caminho.read_bytes()
        if b"\0" in dados[:8000] and not segredos._jeito_utf16(dados):
            continue
        relativo = caminho.relative_to(raiz).as_posix()
        achados |= {(relativo, n, tipo) for n, tipo in segredos.possiveis_segredos(segredos._texto_de(dados), arquivo=relativo, liberacoes=liberacoes)}
    return sorted(achados)


def conferir_a_versao_final(raiz: Path) -> int:
    raiz = Path(raiz)
    resultado = raiz / PASTA_DO_LAUDO / "versao-final.json"
    try:
        resultado.unlink()  # o resultado de uma rodada anterior nunca vale para esta
    except FileNotFoundError:
        pass
    versao = versao_entregue(raiz)
    if not versao:
        print(f"VERSÃO FINAL: {SEM_VERSAO}. Entregue o que mudou pela esteira e rode de novo.")
        return 1
    pasta, arquivos, problema = arquivos_publicados(raiz)
    if problema:
        print(f"VERSÃO FINAL: {problema}.")
        return 1
    segredos = ao_lado("segredos")
    try:
        com_segredo = segredos.nos_arquivos(raiz, arquivos, segredos.valores_do_produto(raiz, sem_os_publicos=True),
                                            segredos.avais_de_todos_os_quadros(raiz))
    except OSError as erro:
        print(f"VERSÃO FINAL: não consegui ler um arquivo do que vai ao ar ({type(erro).__name__}).")
        return 1
    consultadas, avisos, travas = conferir_as_bibliotecas(raiz)
    bibliotecas = {"consultadas": consultadas, "avisos": avisos}
    print(f"VERSÃO FINAL: {len(arquivos)} arquivo(s) olhados ({pasta}), {consultadas} biblioteca(s) consultada(s).")
    if olhar(raiz / PECAS_PREPARADAS, seguir=True) is None:
        bibliotecas["nenhuma_consultada"] = f"nenhuma biblioteca foi consultada: não há {PECAS_PREPARADAS}"
        print(f"  aviso: nenhuma biblioteca foi consultada (não há {PECAS_PREPARADAS})")
    for aviso in avisos:
        print(f"  aviso: {aviso['nome']}@{aviso['versao']}: falha conhecida de gravidade {aviso['gravidade']} ({aviso['falha']})")
    for arquivo, linha, tipo, _ in com_segredo:
        print(f"  segredo no que vai ao ar: {arquivo}:{linha} ({tipo})")
    for trava in travas:
        print(f"  {trava}")
    if com_segredo or travas:
        print("VERSÃO FINAL NÃO PASSOU.")
        return 1
    pendentes = avisos_que_ficam(raiz, arquivos, segredos)
    for arquivo, linha, tipo in pendentes:
        print(f"  aviso sem resposta: {arquivo}, linha {linha}: {tipo}")
    final = {"versao": versao, "segredos": 0, "pasta_publicada": pasta, "arquivos": len(arquivos), "bibliotecas": bibliotecas}
    if pendentes:
        final["avisos_sem_resposta"] = [{"arquivo": a, "linha": n, "tipo": tipo} for a, n, tipo in pendentes]
    segredos.gravar_avisos_sem_resposta(raiz, pendentes)
    gravar(raiz, "versao-final.json", final)
    print(f"VERSÃO FINAL passou: gravada em {PASTA_DO_LAUDO}/versao-final.json.")
    if pendentes:
        print(f"  {len(pendentes)} aviso(s) sem resposta em {segredos.AVISOS_SEM_RESPOSTA}: o ATLAS pergunta ao dono se tira ou troca.")
    return 0


def onde_nao_abriu(erro: OSError, raiz: Path) -> str:
    """O caminho do erro, a partir da raiz; de fora dela, só o nome."""
    if not erro.filename:
        return "um arquivo"
    caminho = Path(os.fsdecode(erro.filename))
    try:
        return caminho.relative_to(raiz).as_posix()
    except ValueError:
        return caminho.name


def main(argumentos: list[str], raiz: Path | None = None) -> int:
    acoes = {"montar": montar, "versao-final": conferir_a_versao_final}
    if len(argumentos) != 1 or argumentos[0] not in acoes:
        print(USO)
        return 2
    raiz = Path(raiz) if raiz else Path.cwd()
    try:
        return acoes[argumentos[0]](raiz)
    except OSError as erro:
        rotulo = "LAUDO" if argumentos[0] == "montar" else "VERSÃO FINAL"
        o_que_houve = ("confira se o programa tem permissão de ler e gravar ali" if isinstance(erro, PermissionError)
                       else str(erro.strerror or erro).rstrip("."))
        print(f"{rotulo}: não consegui abrir {onde_nao_abriu(erro, raiz)} ({type(erro).__name__}); {o_que_houve}.")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
