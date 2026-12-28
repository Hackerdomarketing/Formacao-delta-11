#!/usr/bin/env python3
# A esteira do Delta-11 v7: o programa do MOTOR (o instalador o põe ao lado da trava, em .claude/hooks/delta-11/esteira.py;
# o `esteira` da raiz do produto é um sh curto que o chama).
"""A esteira do Delta-11 v7 (do motor): junta uma mudança por vez, só depois de montar e testar uma cópia limpa do que
já entrou mais só ela, pela caixa do produto. Genérica: o que é montar, testar e publicar vem de esteira-comandos.txt."""
import base64
import contextlib
import datetime
import difflib
import hashlib
import importlib.util
import json
import os
import posixpath
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path, PurePosixPath

try:
    import fcntl  # Mac e Linux: a trava de arquivo das cópias isoladas; no Windows não existe e as funções de trava usam o msvcrt (Etapa 3W)
except ImportError:
    fcntl = None

if os.name == "nt":  # Windows: o `python -I` ignora o PYTHONUTF8, e a saída iria na página de códigos do Windows (o `já existe` chegaria com `�`); a esteira fala UTF-8
    for _fluxo in (sys.stdout, sys.stderr):
        try:
            _fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass

# O `esteira` da raiz roda a versão do último commit: copia este programa do commit para um arquivo temporário e o roda ali;
# o arquivo some aqui, logo na partida (o Python já leu tudo).
PROGRAMA_DESTA_ESTEIRA = open(__file__, "rb").read()  # o publicador que espera o GitHub nasce com este mesmo programa (o arquivo some logo abaixo)
_COPIA = os.environ.pop("DELTA11_ESTEIRA_COPIA", "")
if _COPIA and os.path.basename(_COPIA).startswith("esteira-programa-") and os.path.abspath(_COPIA) == os.path.abspath(__file__):
    try:
        os.remove(_COPIA)
    except OSError:
        pass

MARCA = "Esteira: entrou"
MARCA_DO_INSTALADOR = "Delta-11: instalado"
CAIXA = ".claude/hooks/delta-11/caixa-do-produto.py"
MAPA = ".claude/hooks/delta-11/lugares.json"
COMANDOS = "esteira-comandos.txt"
CHAVES = ("instalar", "montar", "testar", "testes", "vermelho", "publicar", "fluxo-principal", "ambiente", "app", "atalho", "padronizar", "conferir-tipos", "capturas", "sistemas", "testar-pasta", "publicado", "chave-de-publicar", "repositorio-publico")
REPETIVEIS = ("ambiente", "padronizar", "conferir-tipos")  # uma linha por lugar; uma linha por padronizador; uma por conferidor de tipos (12/12: a
# parte de cobrança em Deno tem o conferidor dela, e juntar dois com `&&` não roda igual no PowerShell)
# Mudar um destes (ou tirar um padrão de `testes:`) pode apagar ou desligar testes na cópia: pede o aval.
COMANDOS_QUE_PEDEM_AVAL = ("instalar", "montar", "testar", "vermelho", "fluxo-principal", "conferir-tipos", "capturas")
FORMATO = ("o formato de esteira-comandos.txt (na raiz, do BACK; uma linha por comando): `instalar: <comando>` e "
           "`montar: <comando>` (opcionais), `testar: <comando que roda todos os testes>`, `testar-pasta: <comando que roda só os testes de uma pasta ou de um arquivo; a esteira põe o caminho no fim>`, `testes: <padrões dos arquivos de teste, ex.: tests/ *.test.js>`, "
           "e opcionais `vermelho: <comando que roda os testes com o sentinela, o teste que só falha com $DELTA11_VERMELHO, dizendo-a>`, "
           "`publicar: <comando>`, `publicado: <pasta que vai ao ar>` (a conferência da versão final do laudo de segurança procura chave nela), `fluxo-principal: <comando>`, `ambiente: <onde o app grava no Mac do dono>` (uma por lugar), "
           "`app: <nome do app de Mac>` e `atalho: <a combinação global dele>`, `padronizar: <o padronizador da base, no modo que conserta sozinho; a esteira põe os arquivos entregues no fim>` (um por linha) e `conferir-tipos: <um conferidor de tipos por linha: o da base e o de cada outra parte de código, como a de Deno>` (os dois vêm do cardápio, campo `padrao`), e `capturas: <o teste que clica o fluxo e tira as fotos das telas em test-results/capturas/>` (numa porta livre que a esteira dá em $PORTA_DAS_CAPTURAS), e `sistemas: <para quais sistemas é o produto: linux, mac, windows, um ou mais>` (obrigatória), e `repositorio-publico: <endereço>` (opcional: a cópia limpa, o repositório público que recebe só o código a cada entrega); `#` começa um comentário")
# `sistemas:` (05/12): para quais sistemas o produto é feito; o teste do GitHub roda uma máquina de cada. Obrigatória: sem ela, a esteira
# recusa (não fica como anotação que se esquece). Tirar um sistema pede o aval; pôr um, não.
MAQUINAS_DO_GITHUB = {"linux": "ubuntu-latest", "mac": "macos-latest", "windows": "windows-latest"}
CONTROLE = {"esteira", "claude.md", "claude.local.md", "agents.md", ".mcp.json", ".worktreeinclude"}
# Uma linha que confere (assert, expect, XCTAssert, #expect e parecidos; nos roteiros sh, test, [ e grep -q): mudá-la ou tirá-la
# num teste que já existe pede o aval; comentá-la, ou abrir um bloco que desliga o que vem embaixo, também.
CONFERE = re.compile(r"assert|#?expect|XCT(?:Assert|Fail|Unwrap)|#require|\bshould\b|\.to(?:Be|Equal|Have|Match|Throw|Contain)\w*\s*\("
                     r"|\bt\.(?:Error|Fatal|Fail)\w*\s*\(|\bself\.fail\b|pytest\.raises|\brequire\.\w+\s*\(|\bverify\w*\s*\("
                     r"|(?:^|[;&|!]\s*)(?:test\s+-\w|\[\s|grep\s+-\w*q)", re.IGNORECASE)
COMENTARIO = re.compile(r"#|//|--|/\*|<!--|\bREM\b")
DESLIGA_O_QUE_VEM = re.compile(r"/\*(?!\*)|^\s*#if\s+(?:0|false|FALSE)\b|^\s*#if\s+!\s*(?:DEBUG|true)\b|\bif\s*\(?\s*(?:false|False|0)\s*\)?\s*[:{]|^=begin|^\s*[rRbBuU]?(?:\"{3}|'{3})\s*$"
                               r"|^\s*(?:exit\s+0|return)\s*;?\s*$")
# Marcas de pular ou de rodar só um teste: num arquivo de teste, acrescentá-las afrouxa o teste.
# Pela forma de quem chama, nunca pela palavra solta: `Ideia.find().skip(10)` e `api.todo('x')` são do produto e entram.
PULAR = re.compile(r"\b(?:it|test|describe|context|suite|bench|specify|QUnit)(?:\.\w+)*\.(?:skip|only|todo|fails|failing|fixme)\b"
                   r"|^\s*f(?:it|describe)\s*\(\s*['\"`]|\b(?:this|t|ctx)\.skip\s*\("
                   r"|\bskip\s*\(\s*(?:\)|['\"`])|\bx(?:it|describe|test|context)\s*\(|@pytest\.mark\.(?:skip|xfail)|pytest\.skip\s*\("
                   r"|XCTExpectFailure|withKnownIssue|@unittest\.expectedFailure|expectFailure"
                   r"|\.disabled\s*\(\s*(?:\)|\"|if\s*:)|\.enabled\s*\(\s*if\s*:"
                   r"|\bskip(?:If|Unless)\b|\bskip\.if\b|\brunIf\b|@pytest\.mark\.skipif"
                   r"|@unittest\.skip|\bt\.Skip(?:Now|f)?\s*\(|@Disabled\b|@Ignore\b|XCTSkip|#\[ignore\]")
# O que faz um teste existir e rodar (a classe base, a marca, o nome): tirar ou mudar uma linha assim pede o aval.
ESTRUTURA_DE_TESTE = re.compile(r"XCTestCase|\bTestCase\b|@Test\b|@Suite\b|\bdescribe\s*\(|\b(?:it|test)\s*\(|\bdef\s+test|\bfunc\s+test|\bfn\s+test"
                                r"|#\[test\]|@Test\b|\bTest[A-Z]\w*\s*\(\s*t\s+\*testing")
# A ferramenta que roda os testes, importada (19/12): trocá-la por outra entra; tirá-la, ou pôr no lugar um `test`, `it` ou `expect`
# feito à mão (`const test = () => {}`), faz o teste rodar vazio e pede o aval.
FERRAMENTA_DE_TESTE = re.compile(r"\bfrom\s+[\"'](?:node:test|bun:test|vitest|@jest/globals|mocha|chai|uvu|ava|tap|@playwright/test"
                                 r"|jsr:@std/(?:assert|testing)\S*|@std/(?:assert|testing)\S*|[^\"']*deno\.land/std[^\"']*/(?:assert|testing)[^\"']*)[\"']"
                                 r"|\brequire\s*\(\s*[\"'](?:node:test|vitest|@jest/globals|mocha|chai|uvu|ava|tap|@playwright/test|assert|node:assert)[\"']"
                                 r"|\bimport\s+(?:pytest|unittest|XCTest|Testing)\b|@testable\s+import\b|\bfrom\s+(?:pytest|unittest)\s+import\b"
                                 r"|(?:^|\s)\"testing\"\s*$")
TESTE_FEITO_A_MAO = re.compile(r"(?:^|[\s'\"(;{])(?:(?:const|let|var)\s+|(?:globalThis|global|window)\.)?(?:test|it|describe|expect|assert|suite)\s*=\s*"
                               r"(?:async\s*)?(?:\([^)]*\)\s*=>|\w+\s*=>|function\b|\{|\(\s*\)|null\b|undefined\b|false\b|true\b|0\b)"
                               r"|(?:^|[\s'\"(;{])(?:async\s+)?function\*?\s+(?:test|it|describe|expect|assert|suite)\s*\(")
# O teste de navegador: o `testar-pasta:` pode deixá-lo de fora (a base de site deixa), e contá-lo como rodado era mentira (28/12).
TESTE_DE_NAVEGADOR = re.compile(r"(?:\bfrom\s+|\brequire\s*\(\s*)[\"']@playwright/test[\"']")
SEM_GIT = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
SEM_GIT["GIT_TERMINAL_PROMPT"] = "0"


def raiz_do_repositorio():
    feito = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, encoding="utf-8", env=SEM_GIT)
    return os.path.realpath(feito.stdout.strip()) if feito.returncode == 0 and feito.stdout.strip() else os.path.realpath(os.getcwd())


PARTIU_DE = os.path.realpath(os.getcwd())  # Cópias pela esteira (Codex): de onde a esteira foi chamada, antes de ir para a raiz
RAIZ = raiz_do_repositorio()
os.chdir(RAIZ)


def carregar_sistemas():
    """A gaveta do sistema (sistemas/__init__.py, ao lado da trava), pelo caminho: o arquivo do sistema onde a esteira roda."""
    arquivo = os.path.join(RAIZ, ".claude/hooks/delta-11/sistemas/__init__.py")
    if not os.path.isfile(arquivo):
        print("RECUSOU: falta a gaveta do sistema (.claude/hooks/delta-11/sistemas/): o motor do Delta-11 não está instalado por inteiro "
              "(quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`)", flush=True)
        sys.exit(1)
    especificacao = importlib.util.spec_from_file_location("sistemas", arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo.gaveta()


SISTEMA = carregar_sistemas()


def carregar_segredos():
    """A procura de segredos (segredos.py, ao lado da trava): um lugar só para a esteira, o guardador do registro e a caixa (19/12). Sem ela,
    nada entra nem sai: um segredo passaria sem ninguém olhar."""
    arquivo = os.path.join(RAIZ, ".claude/hooks/delta-11/segredos.py")
    if not os.path.isfile(arquivo):
        print("RECUSOU: falta a procura de segredos (.claude/hooks/delta-11/segredos.py): o motor do Delta-11 não está instalado por inteiro "
              "(quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`)", flush=True)
        sys.exit(1)
    especificacao = importlib.util.spec_from_file_location("segredos_do_delta11", arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


SEGREDOS = carregar_segredos()
# A chave de transporte só pode sair do cofre para o provedor, nem mesmo no Windows.
SEM_GIT = {k: v for k, v in SEM_GIT.items() if k.upper() not in SEGREDOS.NOMES_DOS_TESTES_REMOTOS}
# A cópia de ataque do Destruidor (no temporário, `delta11-ataque-<marca do produto>-<nome>`) é sempre ensaio: nunca envia nem publica.
COPIA_DE_ATAQUE = os.path.basename(RAIZ).startswith("delta11-ataque-") and RAIZ.startswith(os.path.realpath(tempfile.gettempdir()) + os.sep)
ENSAIO = COPIA_DE_ATAQUE or os.path.exists(os.path.join(RAIZ, ".delta-11/esteira/ensaio"))
TEMPO_DO_REMOTO = 120  # segundos: consultar ou trazer o remoto (sem rede, o git pode ficar parado esperando; a issue #15)
TEMPO_DO_ENVIO = 600  # segundos: enviar ao remoto (um envio grande demora mais que uma consulta)
TEMPORARIO = os.path.realpath(tempfile.gettempdir())


def vivo(pid):
    return SISTEMA.processo_existe(pid)


def apagar_sobras():
    """As cópias de esteiras cujo processo morreu (um fim forçado que não limpou): apagadas no começo, só elas."""
    for nome in os.listdir(TEMPORARIO):
        achado = re.fullmatch(r"esteira-(\d+)-\w+", nome)
        if achado and int(achado.group(1)) != os.getpid() and not vivo(int(achado.group(1))):
            shutil.rmtree(os.path.join(TEMPORARIO, nome), ignore_errors=True)


apagar_sobras()
RODADA = tempfile.mkdtemp(prefix="esteira-%d-" % os.getpid(), dir=TEMPORARIO)
RODANDO = None  # o sinal de que esta esteira roda (.delta-11/esteira/rodando/<nome>-<pid>), que o relógio do motor lê
R = None
PASSO = "o começo"  # o último comando que a esteira mandou rodar: o recibo de quem a encerra por fora diz onde ela parou
NO_COMMIT = False  # o commit é curto e não para pela metade: um aviso de encerrar que chega nele espera ele acabar
SINAL_ADIADO = None
ENTREGUE = None  # o commit desta entrega, quando já entrou
COMMIT_PUBLICANDO = None  # 27/12: o commit da publicação que espera o GitHub (--publicar-depois), outro processo, onde ENTREGUE fica vazio
O_RESTO_RODOU = False  # 27/12 (b): a etapa que falhou depois do commit não parou o resto (as fotos)
FALHA_DAS_FOTOS = ""  # 27/12 (b): o erro das fotos guardado; se outra etapa quebra depois, o veredito cita os dois
ETAPA = ""  # depois do commit, a etapa em que a entrega está: a falha que vem ali diz qual foi (o PASSO só conhece os comandos, e nem toda etapa roda um)


class Recusa(Exception):
    pass


class AguardandoRevisao(Recusa):
    """A entrega passou em tudo e só espera o Inspetor (26/12): nada entrou, como em toda recusa (por isso é filha dela), mas a resposta não é
    RECUSOU."""


class Pronto(Exception):
    pass


class SoMostrou(Exception):
    """Um comando que só mostra (o `--impressao`): nada entrou, e o relato dele não conta como entrega."""


class TestesDaPastaPassaram(Exception):
    """O `--testar-quadro` passou: nada entrou, e o relato dele não conta como entrega."""


class TestesDaPastaReprovaram(Exception):
    """O `--testar-quadro` reprovou (ou alguém chamou o `--testar-pasta`, que saiu): nada entrou, e o relato dele não conta como entrega recusada (a conferência conta o retrabalho pelos
    relatos que começam por RECUSOU)."""


JUNTANDO = None  # enquanto é uma lista, as conferências que não dependem umas das outras anotam aqui em vez de recusar (12/12)


def anotar(motivo):
    """Uma recusa que não impede as outras conferências: durante a juntada, vai para a lista; fora dela, recusa já."""
    if JUNTANDO is None:
        recusar(motivo)
    JUNTANDO.append(" ".join(str(motivo).split())[:600])


def juntar(*conferencias):
    """Roda conferências que não dependem umas das outras e devolve todos os problemas, não só o primeiro (12/12: uma entrega levou 3 recusas
    em 2 minutos, cada uma mostrando só o problema seguinte). Uma que não consegue seguir (recusa direto) conta como um problema."""
    global JUNTANDO
    JUNTANDO = []
    try:
        for conferencia in conferencias:
            try:
                conferencia()
            except Recusa as recusa:
                JUNTANDO.append(str(recusa))
        return [m for i, m in enumerate(JUNTANDO) if m not in JUNTANDO[:i]]
    finally:
        JUNTANDO = None


def recusar_todos(problemas):
    if len(problemas) == 1:
        recusar(problemas[0], 1600)
    # As linhas do aval vão inteiras (o agente as copia): o limite cresce com a quantidade de problemas, sem cortar o último
    recusar("%d problemas nesta entrega, todos de uma vez: %s" % (len(problemas), " | ".join("(%d) %s" % (i, m) for i, m in enumerate(problemas, 1))),
            max(4000, sum(len(m) for m in problemas) + 60 * len(problemas)))


def recusar(motivo, limite=400):
    """A recusa, curta na tela. As que levam o que o agente precisa copiar (as devoluções, as linhas do aval) têm mais espaço (08/12: o corte
    em 400 letras levava a versão e as linhas do aval)."""
    raise Recusa(" ".join(str(motivo).split())[:limite])


# ---------------------------------------------------------------- relato (inteiro no arquivo; na tela, só o curto)
RESERVADOS = set()


def chaves_de_transporte(valores):
    return {valor for nome, valor in valores.items() if nome.upper() in SEGREDOS.NOMES_DOS_TESTES_REMOTOS and valor}


def sem_as_chaves(texto):
    if not RESERVADOS:
        return texto
    return SEGREDOS.mascarar(texto.encode("utf-8", "replace"), RESERVADOS).decode("utf-8", "replace")


class Relato:
    def __init__(self, nome, automacao=False):
        if not automacao and not COPIA_DE_ATAQUE:
            try:
                RESERVADOS.update(chaves_de_transporte(SEGREDOS.cofre(RAIZ)))
            except OSError:
                pass  # o gancho recusa antes do envio se o cofre não se deixar ler
        pasta = os.path.join(RAIZ, ".delta-11/esteira")
        os.makedirs(pasta, exist_ok=True)
        agora = datetime.datetime.now()
        carimbo = agora.strftime("%Y-%m-%d-%H%M%S-") + "%03d" % (agora.microsecond // 1000)
        self.caminho = os.path.join(pasta, "%s-%s.log" % (re.sub(r"[^a-z0-9,_-]", "_", nome.lower()) or "esteira", carimbo))
        self.arquivo = open(self.caminho, "a", encoding="utf-8")
        self.escrever("esteira do Delta-11 v7, %s, em %s%s" % (agora.isoformat(timespec="seconds"), RAIZ, " (ensaio)" if ENSAIO else ""))
        global RODANDO
        rodando = os.path.join(pasta, "rodando")
        os.makedirs(rodando, exist_ok=True)
        RODANDO = os.path.join(rodando, "%s-%d" % (re.sub(r"[^a-z0-9,_-]", "_", nome.lower()) or "esteira", os.getpid()))
        andando = [c for c in camadas_abertas() if not situacao(os.path.join(RAIZ, ".delta-11/quadro", c)).startswith("parad")]
        try:
            comeco = SISTEMA.inicio_do_processo(os.getpid())
        except OSError:
            comeco = ""  # dentro de uma caixa (a cópia de ataque), sem o ps: o sinal não vale como esteira viva
        open(RODANDO, "w", encoding="utf-8").write(" ".join(andando) + "\n" + comeco + "\n")  # a hora de início: um número de processo reaproveitado não engana

    def escrever(self, texto):
        texto = sem_as_chaves(texto)
        self.arquivo.write(texto if texto.endswith("\n") else texto + "\n")
        self.arquivo.flush()

    def dizer(self, texto):
        self.escrever(texto)
        print(sem_as_chaves(texto), flush=True)


def dizer(texto):
    R.dizer(texto)


def rodar(comando, cwd=None, env=None, entrada=None, ver=None, tempo=None):
    """Roda e guarda no relato o comando e a saída inteira. Devolve (código, saída). Com `tempo` (segundos), o que passa dele para e devolve 124."""
    global PASSO
    PASSO = sem_as_chaves(ver or " ".join(comando))
    R.escrever("$ " + PASSO)
    try:
        feito = subprocess.run(comando, cwd=cwd or RAIZ, env=env if env is not None else SEM_GIT, input=entrada,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=tempo)
    except subprocess.TimeoutExpired:
        R.escrever("parou: passou de %d segundos" % tempo)
        return 124, "passou de %d segundos" % tempo
    except OSError as erro:
        R.escrever("não rodou: %s" % erro)
        return 127, sem_as_chaves(str(erro))
    saida = sem_as_chaves((feito.stdout or "") + (feito.stderr or ""))
    if saida.strip():
        R.escrever(saida.rstrip("\n"))
    R.escrever("(código %d)" % feito.returncode)
    return feito.returncode, saida


def git(*args, cwd=None, env=None, entrada=None):
    """O git, sem sujar o relato. Devolve (código, saída)."""
    feito = subprocess.run(["git", *args], cwd=cwd or RAIZ, env=env if env is not None else SEM_GIT, input=entrada,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    return feito.returncode, feito.stdout or ""


def git_bytes(*args, cwd=None):
    feito = subprocess.run(["git", *args], cwd=cwd or RAIZ, env=SEM_GIT, capture_output=True)
    return feito.returncode, feito.stdout


def identidade():
    env = dict(SEM_GIT)
    if not git("config", "user.name")[1].strip() or not git("config", "user.email")[1].strip():
        env.update({"GIT_AUTHOR_NAME": "Esteira do Delta-11", "GIT_AUTHOR_EMAIL": "esteira@delta-11.invalid",
                    "GIT_COMMITTER_NAME": "Esteira do Delta-11", "GIT_COMMITTER_EMAIL": "esteira@delta-11.invalid"})
    return env


def com_credencial():
    """Para falar com o GitHub: o login do gh deste computador, só para o github.com (nada vai ao cofre nem à cópia)."""
    env = dict(SEM_GIT)
    if shutil.which("gh"):
        env.update({"GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "credential.https://github.com.helper", "GIT_CONFIG_VALUE_0": "",
                    "GIT_CONFIG_KEY_1": "credential.https://github.com.helper", "GIT_CONFIG_VALUE_1": "!gh auth git-credential"})
    return env


FALHA_FORTE = re.compile(r"(?:^|\s)(?:error|erro|fatal error)\s*:|\bFAIL(?:ED|URE)?\b|\bfailed\b|^not ok\b|\bAssertionError\b|\bpanic(?:ked)?\b"
                         r"|\bTraceback\b|\bFALHOU\b", re.IGNORECASE)
FALHA_FRACA = re.compile(r"fail|falh|error|erro|not ok|assert|denied|negad|not permitted|não permitid|cannot|can't|"
                         r"não consegu|fatal|panic|exception|traceback|no such|not found|não encontr", re.IGNORECASE)
CAMINHO = re.compile(r"(?:[\w.~-]*/)+[\w.-]+")


def ultima_linha(saida):
    """A linha da falha, para o resumo curto: a primeira com marca forte de erro (`error:`, `FAIL`, `failed`, `not ok`) que
    cita um arquivo com número de linha; senão a última com marca forte; senão a última com uma palavra de erro fora dos
    caminhos (`erros/LEIAME.md` não é erro); senão a última linha. Com a dica, se a causa é conhecida."""
    linhas = [l.strip() for l in saida.splitlines() if l.strip()]
    fortes = [l for l in linhas if FALHA_FORTE.search(CAMINHO.sub(" ", l))]
    com_lugar = ([l for l in fortes if re.search(r"[\w.-]+\.\w+:\d+(?::\d+)?:\s*(?:error|erro|fatal error)\b", l, re.IGNORECASE)]
                 or [l for l in fortes if re.search(r"\bFatal error\b.*\bline \d+|[\w.-]+\.\w+:\d+", l)])
    fracas = [l for l in linhas if FALHA_FRACA.search(CAMINHO.sub(" ", l))]
    linha = ((com_lugar[:1] or fortes[-1:] or fracas[-1:] or linhas[-1:] or ["sem saída"])[0])[:300]
    if re.search(r"sandbox[-_ ]?(?:exec|apply)?\W.*(?:not permitted|denied)", saida, re.IGNORECASE):
        linha += " (dentro da caixa do produto, a caixa do próprio programa não abre: desligue-a no comando, como `--disable-sandbox` no SwiftPM)"
    return linha


# ---------------------------------------------------------------- os comandos do produto
def ler_comandos(texto, tolerante=False):
    comandos = {}
    for n, linha in enumerate(texto.splitlines(), 1):
        limpa = linha.strip()
        if not limpa or limpa.startswith("#"):
            continue
        achado = re.match(r"([a-z-]+)\s*:\s*(.*)$", limpa)
        if not achado or achado.group(1) not in CHAVES or (achado.group(1) in comandos and achado.group(1) not in REPETIVEIS):
            if tolerante:
                continue
            recusar("%s fora do formato na linha %d ('%s'). Este é %s" % (COMANDOS, n, limpa[:60], FORMATO))
        if achado.group(1) in REPETIVEIS:
            comandos.setdefault(achado.group(1), []).append(achado.group(2).strip())
        else:
            comandos[achado.group(1)] = achado.group(2).strip()
    return comandos


def comandos_de(pasta, *, sem_ligacao=False):
    caminho = os.path.join(pasta, COMANDOS)
    if not os.path.isfile(caminho):
        recusar("falta %s na raiz: a esteira é do motor, e os comandos do produto, do BACK. Este é %s" % (COMANDOS, FORMATO))
    if sem_ligacao:
        try:
            texto = SEGREDOS.ler_sem_ligacao(Path(caminho)).decode("utf-8", errors="replace")
        except OSError:
            recusar("não consegui conferir %s sem passar por uma ligação. Nada foi enviado" % COMANDOS)
    else:
        texto = Path(caminho).read_text(encoding="utf-8", errors="replace")
    comandos = ler_comandos(texto)
    for chave in ("testar", "testes"):
        if not comandos.get(chave):
            recusar("%s sem a linha `%s:`. Este é %s" % (COMANDOS, chave, FORMATO))
    return comandos


def lista_de_sistemas(comandos):
    return [s for s in re.split(r"[\s,]+", (comandos or {}).get("sistemas", "").lower()) if s]


def sistemas_do_produto(comandos):
    """A tranca da linha `sistemas:`: sem ela, ou com um sistema que não existe, nada entra."""
    lista = lista_de_sistemas(comandos)
    errados = [s for s in lista if s not in MAQUINAS_DO_GITHUB]
    if not lista:
        recusar("falta dizer para quais sistemas é o produto: a linha `sistemas:` de %s (linux, mac, windows; um ou mais). O ATLAS a decide pelo "
                "tipo do produto (site, loja ou serviço na internet: linux; app de Mac: mac; a tabela de tipos-de-software.md) e, num programa de "
                "computador ou na dúvida, pergunta ao dono; o BACK põe a linha" % COMANDOS)
    if errados or len(set(lista)) != len(lista):
        recusar("a linha `sistemas:` de %s aceita só linux, mac e windows, cada um uma vez (veio: %s)" % (COMANDOS, ", ".join(lista)))
    return lista


def padroes_de_teste(comandos):
    return [p for p in (comandos or {}).get("testes", "").split() if p]


def em_regex(padrao):
    corpo = ""
    i = 0
    while i < len(padrao):
        if padrao.startswith("**/", i):
            corpo, i = corpo + "(?:.*/)?", i + 3
        elif padrao.startswith("**", i):
            corpo, i = corpo + ".*", i + 2
        elif padrao[i] == "*":
            corpo, i = corpo + "[^/]*", i + 1
        elif padrao[i] == "?":
            corpo, i = corpo + "[^/]", i + 1
        else:
            corpo, i = corpo + re.escape(padrao[i]), i + 1
    return corpo


def e_teste(arquivo, padroes):
    """Um padrão com barra no fim é uma pasta; com barra no meio, vale da raiz; sem barra, o nome em qualquer pasta."""
    for padrao in padroes:
        limpo = padrao.lstrip("/")
        if limpo.endswith("/"):
            if arquivo.startswith(limpo) or ("/" not in limpo.rstrip("/") and ("/" + limpo) in ("/" + arquivo)):
                return True
        elif "/" in limpo:
            if re.fullmatch(em_regex(limpo), arquivo):
                return True
        elif re.fullmatch(em_regex(limpo), arquivo.rsplit("/", 1)[-1]):
            return True
    return False


# ---------------------------------------------------------------- territórios, camadas, linhas
def construtores():
    caminho = os.path.join(RAIZ, MAPA)
    if not os.path.isfile(caminho):
        recusar("o motor do Delta-11 não está instalado nesta pasta (falta %s)" % MAPA)
    return set(json.load(open(caminho, encoding="utf-8"))["construtores"])


def espaco_livre_min():
    """`espaco_livre_min` (valores.md, pelo mapa da trava): abaixo disso, a montagem pode parar no meio por falta de disco."""
    if os.environ.get("DELTA11_ESPACO_LIVRE_MIN"):  # o pulso da esteira
        return int(os.environ["DELTA11_ESPACO_LIVRE_MIN"])
    caminho = os.path.join(RAIZ, MAPA)
    gb = json.load(open(caminho, encoding="utf-8")).get("espaco_livre_min_gb", 5) if os.path.isfile(caminho) else 5
    return int(float(gb) * 1024 ** 3)


def enderecos():
    """A tabela de territórios (`.delta-11/regras/enderecos.txt`, do ARQUITETO). Sem ela, None: todo o código é de qualquer Construtor."""
    caminho = os.path.join(RAIZ, ".delta-11/regras/enderecos.txt")
    if not os.path.isfile(caminho):
        return None
    tabela = []
    so_a_reservada = False
    for n, linha in enumerate(open(caminho, encoding="utf-8").read().splitlines(), 1):
        partes = linha.split()
        if not partes or linha.lstrip().startswith("#"):
            continue
        if not re.fullmatch(r"[a-z]+", partes[0].lower()) or len(partes) < 2:
            recusar(".delta-11/regras/enderecos.txt fora do formato na linha %d: `<nome> <pasta>/ [<outra pasta>/]` (o ARQUITETO a corrige)" % n)
        if partes[0].lower() == "funcionalidades":
            so_a_reservada = True  # nome reservado: a pasta das funcionalidades (`pasta_das_funcionalidades`), não um território
            continue
        for pasta in partes[1:]:
            arquivo = not pasta.endswith("/") and "." in pasta.rsplit("/", 1)[-1]
            tabela.append((pasta.lower() if arquivo else pasta.strip("/").lower() + "/", partes[0].lower()))
    if not tabela and so_a_reservada:
        return None  # só a linha reservada: nenhum território declarado, como na trava
    return tabela


def dono_de(arquivo, tabela):
    """O território mais específico declarado para o arquivo."""
    a = arquivo.lower()
    donos = sorted(((len(p), dono) for p, dono in tabela if (a.startswith(p) if p.endswith("/") else a == p)), reverse=True)
    return donos[0][1] if donos else None


def situacao(pasta):
    texto = open(os.path.join(pasta, "quadro.md"), encoding="utf-8", errors="replace").read() if os.path.isfile(os.path.join(pasta, "quadro.md")) else ""
    achado = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto, re.IGNORECASE)
    return achado.group(1).strip().strip("*_ ").lower() if achado else ""


def camada_aberta(nome):
    pasta = os.path.join(RAIZ, ".delta-11/quadro", nome)
    if not os.path.isfile(os.path.join(pasta, "abertura.md")) and not os.path.isfile(os.path.join(pasta, "quadro.md")):
        return False
    valor = situacao(pasta)
    return not (valor.startswith(("selad", "encerrad", "feit")) or re.match(r"parada\b", valor))


def camadas_abertas():
    quadro = os.path.join(RAIZ, ".delta-11/quadro")
    return sorted(n for n in (os.listdir(quadro) if os.path.isdir(quadro) else []) if os.path.isdir(os.path.join(quadro, n)) and camada_aberta(n))


NUNCA_E_PASTA_DE_FUNCIONALIDADE = {".", "..", ".delta-11", ".claude", ".git", "node_modules"}
QUADRO_DE_EQUIPE = SEGREDOS.QUADRO_DE_FUNCIONALIDADE  # da lista única dos nomes de quadro (segredos.py)


def pasta_das_funcionalidades():
    """A pasta onde mora cada funcionalidade: a linha reservada `funcionalidades <pasta>/` de `.delta-11/regras/enderecos.txt`.
    Uma pasta só, sem `.`, `..`, pasta do motor nem das bibliotecas no caminho; fora disso, vazio (vale como não declarada).
    A pasta de cada equipe sai daqui e do nome do quadro dela, nunca de texto livre escrito por um agente."""
    caminho = os.path.join(RAIZ, ".delta-11/regras/enderecos.txt")
    if not os.path.isfile(caminho):
        return ""
    pastas = []
    for linha in open(caminho, encoding="utf-8").read().splitlines():
        partes = linha.split()
        if partes and not linha.lstrip().startswith("#") and partes[0].lower() == "funcionalidades":
            pastas += partes[1:]
    if len(pastas) != 1 or not re.fullmatch(r"[\w.@()$\[\]-]+(?:/[\w.@()$\[\]-]+)*/?", pastas[0]):
        return ""
    if not pastas[0].endswith("/") and "." in pastas[0].rsplit("/", 1)[-1]:
        return ""  # um arquivo, não uma pasta
    pasta = pastas[0].strip("/").lower() + "/"
    if any(parte in NUNCA_E_PASTA_DE_FUNCIONALIDADE for parte in pasta.strip("/").split("/")):
        return ""
    return pasta


def equipes_abertas():
    """Os quadros de equipe (`funcionalidade-<nome>`) ainda abertos."""
    return [n for n in camadas_abertas() if QUADRO_DE_EQUIPE.fullmatch(n)]


def sinal_so_de_uma_equipe(quadro: str) -> None:
    """No sinal desta esteira fica, das equipes, só a que ela está atendendo (`""`: nenhuma). O vigia usa isso para não tomar a
    entrega de uma equipe como sinal do agente de outra."""
    if not RODANDO:
        return
    try:
        with open(RODANDO, encoding="utf-8") as f:
            abertos, comeco = f.read().split("\n")[:2]
        ficam = [c for c in abertos.split() if not QUADRO_DE_EQUIPE.fullmatch(c) or c == quadro]
        with open(RODANDO + ".novo", "w", encoding="utf-8") as f:
            f.write(" ".join(ficam) + "\n" + comeco + "\n")
        os.replace(RODANDO + ".novo", RODANDO)  # de uma vez: quem lê um sinal pela metade o apaga
    except (OSError, ValueError):
        pass


def parede_das_equipes(arquivos):
    """A parede na entrega: a que toca a pasta de uma equipe aberta só leva arquivos dessa pasta, e de uma equipe só.
    Devolve a pasta da equipe desta entrega (ou vazio) e os arquivos que já ganharam o motivo da recusa aqui."""
    abertas = equipes_abertas()
    if not abertas:
        return "", set()
    pasta = pasta_das_funcionalidades()
    if not pasta:
        anotar("há equipe de funcionalidade aberta (%s) e falta em .delta-11/regras/enderecos.txt a linha `funcionalidades <pasta>/`, "
               "com uma pasta só: o ARQUITETO a repõe antes de qualquer entrega" % ", ".join(abertas))
        return "", set(arquivos)
    das_equipes = {pasta + q[len("funcionalidade-"):] + "/": q for q in abertas}
    tocadas = sorted({p for a in arquivos for p in das_equipes if a.lower().startswith(p)})
    if not tocadas:
        sinal_so_de_uma_equipe("")
        return "", set()
    if len(tocadas) > 1:
        anotar("a entrega mistura as pastas de %d equipes abertas (%s): cada equipe entrega só a pasta dela" % (len(tocadas), ", ".join(tocadas)))
        return "", set(arquivos)
    sinal_so_de_uma_equipe(das_equipes[tocadas[0]])
    de_fora = [a for a in arquivos if not a.lower().startswith(tocadas[0])]
    for a in de_fora:
        anotar("%s fica fora de %s, a pasta da equipe de %s, que está aberta: a entrega de uma equipe só leva arquivos da pasta dela; "
               "o que é comum entra em outra entrega, pelo dono do comum" % (a, tocadas[0], das_equipes[tocadas[0]]))
    return tocadas[0], set(de_fora)


def listados(nome, marca, caminho_inteiro=False):
    """Os arquivos que `nome` escreveu depois de `<marca>:` na própria linha, numa camada aberta."""
    achados = set()
    for camada in camadas_abertas():
        pasta = os.path.join(RAIZ, ".delta-11/quadro", camada, "linhas")
        for linha_do_agente in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []:
            if not re.fullmatch(re.escape(nome) + r"-\d+\.md", linha_do_agente):
                continue
            for linha in open(os.path.join(pasta, linha_do_agente), encoding="utf-8", errors="replace"):
                achado = re.match(r"^\W*" + marca + r"\s*:(.*)$", linha.strip(), re.IGNORECASE)
                if achado:
                    if caminho_inteiro:
                        achados.add(achado.group(1).strip().strip("`"))
                        continue
                    # 19/12: o nome entre crases ou aspas é um nome só, mesmo com espaço (`src/telas/Tela Inicial.tsx`); o resto se parte por espaço.
                    texto = achado.group(1)
                    for citado in re.findall(r"`([^`]+)`|\"([^\"]+)\"|(?<![\w])'([^']+)'(?![\w])", texto):
                        parte = next(x for x in citado if x).strip().rstrip(".:;,!?")
                        if parte and not parte.startswith("<"):
                            achados.add(posixpath.normpath(parte))
                    texto = re.sub(r"`[^`]+`|\"[^\"]+\"|(?<![\w])'[^']+'(?![\w])", " ", texto)
                    texto = re.sub(r"\([^)]*\)", " ", texto.replace("`", "").replace("'", "").replace('"', ""))
                    for parte in re.split(r"[\s,;]+", texto):  # a nota entre parênteses e a pontuação do fim não são do nome
                        parte = parte.rstrip(".:;,!?")
                        if parte and not parte.startswith("<"):
                            achados.add(posixpath.normpath(parte))
    return achados


# Quem revisa o código: um papel só, o Inspetor. A aprovação ou a devolução de qualquer outro papel não vale aqui.
REVISOR_DO_CODIGO = "inspetor"
PEDIDOS_DE_REVISAO = ".delta-11/esteira/revisao"


def o_inspetor_roda_os_testes(abertas_agora):
    """O que a regra do Inspetor manda (INSPETOR.md, 24/12): até a Camada 4, rodar os testes; no pedido pequeno e da Camada 5 em diante, só o
    caso de um defeito. A pasta antiga que junta camadas vale pela mais alta. Com quadros dos dois tipos abertos, a esteira não sabe de qual é
    a entrega: o pedido dá a condição, e o Inspetor, que leu a ordem, sabe."""
    rode = "rode os testes na pasta do produto, sempre pela caixa (`olhar <comando>`)"
    nao_rode = "não rode a bateria de novo; pela caixa (`olhar <comando>`), só o caso de um defeito"
    da_base = [nome for nome in abertas_agora if re.fullmatch(r"camada-[1-4](?:-[1-4])*(?:-r[1-9][0-9]*)?", nome)]
    if not da_base:
        return nao_rode
    if len(da_base) == len(abertas_agora):
        return rode
    return "se a entrega é de %s, %s; se é de outro quadro, %s" % (" ou ".join(da_base), rode, nao_rode)


def pedir_revisao(nomes, arquivos, versao, abertas=(), bateria=""):
    """Deixa o pedido de revisão da versão exata (o fato que o CRONOS leva ao Inspetor) e devolve o caminho dele, relativo à raiz. Com
    devoluções de pé sobre estes arquivos, o pedido as lista, para o Inspetor conferir a correção de cada uma. `bateria`: quando a bateria
    completa passou na cópia limpa desta versão. A linha diz também se ele roda os testes."""
    base, arvore = versao.split("/")
    relativo = "%s/%s-%s.md" % (PEDIDOS_DE_REVISAO, base[:12], arvore[:12])
    os.makedirs(os.path.join(RAIZ, PEDIDOS_DE_REVISAO), exist_ok=True)
    de_pe = ("\nDevoluções de pé sobre estes arquivos (confira a correção de cada uma; aprovando, escreva para cada uma `Correção conferida: "
             "<linha> %s <arquivo>`):\n%s\n" % (versao, "\n".join("- %s, da linha %s" % (a, o) for o, a in abertas))) if abertas else ""
    abertas_agora = camadas_abertas()
    with open(os.path.join(RAIZ, relativo), "w", encoding="utf-8") as pedido:
        pedido.write("# Pedido de revisão do código\n\nVersão: %s\nAutor: %s\nCamada: %s\nBateria completa: %s\nArquivos:\n%s\n%s\n"
                     "Confira com `git diff %s %s`. Aprove com `Versão aprovada: %s` ou devolva com `Devolver para correção: <arquivo>`, na linha do Inspetor.\n"
                     % (versao, ", ".join(nomes), ", ".join(abertas_agora) or "nenhuma aberta",
                        ("passou nesta versão, na cópia limpa da esteira (%s): %s" % (bateria, o_inspetor_roda_os_testes(abertas_agora))) if bateria
                        else "não rodou (a entrega só apaga arquivos): " + o_inspetor_roda_os_testes(["camada-2"]),  # só no Parar do dono, que é da Camada 2
                        "\n".join("- " + a for a in arquivos), de_pe, base, arvore, versao))
    return relativo


MARCA_DE_DEVOLUCAO = re.compile(r"^\W*devolver para corre[cç][aã]o[\s*_]*:(.*)$", re.I)  # a mesma forma que a conferência conta


def arquivos_devolvidos(resto, arquivos):
    """Os arquivos que uma linha `Devolver para correção:` cita, um ou vários (`src/a.ts, src/b.ts`), também com o motivo depois do nome
    (`src/a.ts (achado 1: ...)`) ou entre crases (08/12: com o motivo depois do nome, a devolução não contava; 12/12: com dois nomes na
    linha, só o primeiro barrava)."""
    citados = []
    for arquivo in sorted(arquivos, key=len, reverse=True):
        if re.search(r"(?:^|[\s,;(*_`])" + re.escape(arquivo) + r"`?(?=$|[\s,;:.)(*_`—–-])", resto.strip()):
            if not any(arquivo in maior for maior in citados):  # `a.ts` dentro de `src/a.ts` não é outro arquivo
                citados.append(arquivo)
    return citados


def versoes_que_entraram():
    """As versões (`<base>/<árvore>`) que viraram commit neste ramo: o commit da esteira tem a árvore da versão e a base como pai."""
    entraram = set()
    for linha in git("log", "--format=%P %T", "-n", "5000")[1].splitlines():
        partes = linha.split()
        if len(partes) == 2:
            entraram.add(partes[0] + "/" + partes[1])
    return entraram


def devolucoes_de_pe(arquivos, versao):
    """As devoluções do Inspetor sobre estes arquivos que ninguém conferiu: (linha de origem, arquivo), da mais nova para a mais antiga (a
    recusa cita primeiro a de quem devolveu por último). Fecha a devolução a baixa desta versão, ou uma baixa de uma versão anterior que
    entrou, uma por devolução (19/12: a devolução já conferida, cuja correção entrou, barrava de novo cada entrega seguinte do arquivo)."""
    abertas, entraram = [], None
    for camada in camadas_abertas():
        pasta = Path(RAIZ, ".delta-11/quadro", camada, "linhas")
        devolucoes, agora, antes = [], set(), {}
        for ficha in sorted(pasta.glob(REVISOR_DO_CODIGO + "-*.md"), key=lambda f: f.stat().st_mtime, reverse=True):
            if not re.fullmatch(re.escape(REVISOR_DO_CODIGO) + r"-\d+\.md", ficha.name):
                continue
            texto = ficha.read_text(encoding="utf-8", errors="replace")
            for linha in texto.splitlines():
                marca = MARCA_DE_DEVOLUCAO.match(linha.strip())
                for arquivo in arquivos_devolvidos(marca[1], arquivos) if marca else []:
                    devolucoes.append((ficha.name, arquivo))
            aprovadas = {v.strip("`") for v in re.findall(r"^\W*versão aprovada:[ \t]*(\S+)[ \t]*$", texto, re.I | re.M)}
            # 12/12: com um texto depois do nome (`... src/a.ts (era o achado 2)`), a devolução nunca fechava; o nome pode ter espaço
            for linha, dela, resto in re.findall(r"^\W*Corre[cç][aã]o conferida:\s*(\S+)\s+(\S+)\s+(.+?)\s*$", texto, re.M | re.I):
                dela = dela.strip("`")
                if dela not in aprovadas:
                    continue
                if dela != versao:
                    entraram = versoes_que_entraram() if entraram is None else entraram
                    if dela not in entraram:
                        continue
                for arquivo in arquivos_devolvidos(resto, arquivos):
                    chave = (linha.strip("`"), arquivo)
                    agora.add(chave) if dela == versao else antes.setdefault(chave, set()).add(dela)
        abertas += [d for d in devolucoes if d not in agora and len(antes.get(d, ())) < devolucoes.count(d) and d not in abertas]
    return abertas


GUARDADA_QUE_RODA = os.environ.pop("DELTA11_GUARDADA", "")  # a entrega guardada que o `--entrar-aprovadas` roda: a trava dela fica com esta entrega até o fim
TRAVA_DA_GUARDADA = None
CONTEUDO_DA_GUARDADA = None  # a guardada como estava quando esta entrega pegou a trava: só essa sai na recusa (revisão 3)
# A entrega órfã que ainda roda (a chamada que a começou morreu) segura a trava da guardada: a chamada nova tenta pegá-la por pouco tempo, bem
# abaixo do teto que o servidor dá a uma esteira (TEMPO_DA_ESTEIRA, servidor-mcp.py), e, sem ela, pula essa guardada e segue com as outras
# (revisão 4, 27/12: antes, esperava até o teto, era encerrada no meio e as guardadas seguintes nunca rodavam). A trava presa há mais de 60
# minutos (a hora em que a entrega a pegou) dá o ALERTA de entrega parada.
ESPERA_PELA_TRAVA_DA_ORFA = 5
ALERTA_DA_ENTREGA_PARADA = 3600
ARGS_DA_ENTREGA = None  # o pedido do Construtor, como ele o fez: a entrega que espera o Inspetor fica guardada com ele (o item 4, 26/12)


def devolucoes_escritas(arquivos):
    """Quantas linhas `Devolver para correção:` do Inspetor citam estes arquivos, conferidas ou não: a que nasce depois de a entrega ficar
    guardada é a devolução dela."""
    total = 0
    for camada in camadas_abertas():
        for ficha in Path(RAIZ, ".delta-11/quadro", camada, "linhas").glob(REVISOR_DO_CODIGO + "-*.md"):
            if re.fullmatch(re.escape(REVISOR_DO_CODIGO) + r"-\d+\.md", ficha.name):
                for linha in ficha.read_text(encoding="utf-8", errors="replace").splitlines():
                    marca = MARCA_DE_DEVOLUCAO.match(linha.strip())
                    total += len(arquivos_devolvidos(marca[1], arquivos)) if marca else 0
    return total


def guardadas_do_mesmo_pedido():
    pasta = Path(RAIZ, PEDIDOS_DE_REVISAO)
    for guardada in pasta.glob("*.entrega.json"):
        try:
            if json.loads(guardada.read_text(encoding="utf-8")).get("args") == ARGS_DA_ENTREGA:
                yield guardada
        except (OSError, ValueError, AttributeError):
            pass


def guardar_a_entrega(pedido, versao, nomes, arquivos):
    """Guarda, ao lado do pedido de revisão, a entrega que espera o Inspetor (também a correção depois de uma devolução); a guardada antes do
    mesmo pedido (a versão velha) sai."""
    if not ARGS_DA_ENTREGA:
        return
    for velha in guardadas_do_mesmo_pedido():
        velha.unlink(missing_ok=True)
    with open(os.path.join(RAIZ, pedido[:-3] + ".entrega.json"), "w", encoding="utf-8") as arquivo:
        json.dump({"versao": versao, "nomes": nomes, "arquivos": arquivos, "args": ARGS_DA_ENTREGA,
                   "devolucoes": devolucoes_escritas(arquivos)}, arquivo, ensure_ascii=False)


def ja_esta_no_ramo(versao, arquivos):
    """A entrega guardada que já entrou (reentregue à mão, ou o comando morto depois do commit): cada arquivo dela está no ramo como ela o traz.
    Sem arquivo nenhum, nada prova que entrou: não conta."""
    arvore = versao.split("/")[-1]
    return bool(arquivos) and all(git("rev-parse", "-q", "--verify", "%s:%s" % (arvore, nome))[1].strip() == git("rev-parse", "-q", "--verify", "HEAD:" + nome)[1].strip()
               for nome in arquivos)


def trava_da_guardada(guardada):
    """A trava de uma entrega guardada (revisão 2, 26/12): a entrega que roda a segura até o fim, mesmo se o `--entrar-aprovadas` que a chamou
    morrer sem passar o sinal (o normal no Windows); a chamada nova espera por ela e nunca roda a mesma entrega em dobro."""
    return open(trava_da_guardada_caminho(guardada), "a", encoding="utf-8")  # "a": abrir não esvazia nem muda a hora do arquivo, que é a de
    # quando a entrega que roda pegou a trava (revisão 4); ninguém escreve nele, e a trava fica sempre no primeiro byte


def trava_da_guardada_caminho(guardada):
    pasta_do_git = git("rev-parse", "--git-common-dir")[1].strip()
    return os.path.join(RAIZ, pasta_do_git, "delta-11-entrega-%s.lock" % os.path.basename(str(guardada)))


def pegar_a_trava_da_guardada(guardada, ate=None):
    """Pega a trava de uma entrega guardada (sem `ate`, esperando o quanto for; com `ate`, até essa hora, e então None). A trava pode ter sido
    apagada por quem a segurava (revisão 3: a limpeza das travas): pegou a de um arquivo que já não está no caminho, abre a do caminho e tenta
    de novo, e duas entregas nunca seguram travas diferentes da mesma guardada."""
    while True:
        arquivo = trava_da_guardada(guardada)
        if ate is None:
            travar_esperando(arquivo)
        else:
            while not travar_sem_esperar(arquivo):
                if time.time() >= ate:
                    arquivo.close()
                    return None
                time.sleep(0.1)
        try:  # no Windows, o arquivo aberto não sai do caminho: é sempre o mesmo
            mesmo = os.name == "nt" or os.path.samestat(os.fstat(arquivo.fileno()), os.stat(arquivo.name))
        except OSError:
            mesmo = False
        if mesmo:
            return arquivo
        arquivo.close()


def apagar_as_travas_sem_guardada():
    """No fim do `--entrar-aprovadas` (revisão 3): apaga a trava das guardadas que já saíram. Só a que ninguém segura e só com ela na mão (no Mac
    e no Linux); no Windows, depois de soltar, e o sistema não apaga o arquivo que outro abriu. Quem pegar a trava apagada abre a nova."""
    pasta_do_git = os.path.join(RAIZ, git("rev-parse", "--git-common-dir")[1].strip())
    for trava in Path(pasta_do_git).glob("delta-11-entrega-*.lock"):
        guardada = Path(RAIZ, PEDIDOS_DE_REVISAO, trava.name[len("delta-11-entrega-"):-len(".lock")])
        if guardada.exists():
            continue
        arquivo = pegar_a_trava_da_guardada(guardada, time.time())
        if arquivo is None:  # uma entrega ainda a segura
            continue
        try:
            if os.name != "nt" and not guardada.exists():
                os.unlink(arquivo.name)
        except OSError:
            pass
        arquivo.close()
        if os.name == "nt" and not guardada.exists():
            try:
                os.unlink(arquivo.name)
            except OSError:  # outro a abriu: fica para a próxima
                pass


def segurar_a_trava_da_guardada():
    """Na entrega que o `--entrar-aprovadas` roda: pega a trava dela (esperando a de antes que ainda rode) e confere que a guardada continua lá;
    se outra chamada já a tratou, nada roda."""
    global TRAVA_DA_GUARDADA, CONTEUDO_DA_GUARDADA
    if not GUARDADA_QUE_RODA:
        return
    TRAVA_DA_GUARDADA = pegar_a_trava_da_guardada(GUARDADA_QUE_RODA)  # fica com este processo até ele terminar; o sistema a solta quando ele morre
    try:
        os.utime(TRAVA_DA_GUARDADA.name)  # a hora em que a pegou: a do ALERTA
    except OSError:
        pass
    try:
        CONTEUDO_DA_GUARDADA = Path(GUARDADA_QUE_RODA).read_bytes()
    except OSError:
        raise SoMostrou("outra chamada do `--entrar-aprovadas` já tratou esta entrega guardada")


def apagar_a_guardada_recusada():
    """1 da revisão 3 (27/12): a entrega que o `--entrar-aprovadas` roda e é recusada sem sinal apaga a guardada ela mesma, ainda com a trava.
    Antes, só o pai a apagava, depois de a trava soltar: a entrega de uma chamada morta que esperava a trava acordava antes e rodava de novo o
    que acabara de ser recusado. A guardada que esta entrega gravou de novo (uma correção) fica."""
    try:
        if GUARDADA_QUE_RODA and TRAVA_DA_GUARDADA and Path(GUARDADA_QUE_RODA).read_bytes() == CONTEUDO_DA_GUARDADA:
            os.remove(GUARDADA_QUE_RODA)
    except OSError:
        pass


SEM_VEREDITO = "RECUSOU: a esteira terminou sem dizer se entrou"


def rodar_a_entrega_guardada(args, guardada=None):
    """Roda a entrega de novo, pelo caminho de sempre. Encerrado de fora no meio, passa o sinal à entrega (que deixa o recibo dela) e espera o
    veredito dela; devolve (veredito, sinal ou None)."""
    programa = tempfile.NamedTemporaryFile(prefix="esteira-programa-", suffix=".py", dir=TEMPORARIO, delete=False)
    programa.write(PROGRAMA_DESTA_ESTEIRA)
    programa.close()
    filho, sinal = subprocess.Popen([sys.executable, "-I", "-B", programa.name, *args], cwd=RAIZ, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, encoding="utf-8", errors="replace",
                                    env=dict(SEM_GIT, DELTA11_ESTEIRA_COPIA=programa.name, DELTA11_GUARDADA=str(guardada or ""))), None
    try:
        while guardada and filho.poll() is None:  # só segue quando a entrega já segura a trava dela
            with trava_da_guardada(guardada) as livre:
                if not travar_sem_esperar(livre):
                    break
            time.sleep(0.05)
        while True:
            try:
                saida = filho.communicate()[0]
                break
            except (Encerrada, SystemExit, KeyboardInterrupt) as encerrada:  # sem relato, o sinal chega aqui como SystemExit(128 + sinal)
                codigo = getattr(encerrada, "code", None)
                sinal = (encerrada.numero if isinstance(encerrada, Encerrada) else codigo - 128 if isinstance(codigo, int) and codigo > 128
                         else int(signal.SIGINT) if isinstance(encerrada, KeyboardInterrupt) else int(signal.SIGTERM))
                if os.name != "nt" and filho.poll() is None:  # no Windows, a entrega termina sozinha: matar o filho seria cortá-lo no meio
                    filho.send_signal(signal.SIGTERM)
    finally:
        if os.path.exists(programa.name):
            os.remove(programa.name)
    linhas = [l.strip() for l in saida.splitlines() if l.strip()]
    return (linhas[-1] if linhas else SEM_VEREDITO), sinal


def comando_entrar_aprovadas():
    """`sh esteira cronos --entrar-aprovadas` (o item 4, 26/12): cada entrega guardada que o Inspetor aprovou entra pelo caminho de sempre,
    com o nome e o pedido do Construtor (os testes de sempre na entrada); a recusa volta a ele. A devolvida sai da espera e volta a ele.
    Aprovada e devolvida ao mesmo tempo, ou sem decisão: fica guardada. A que já está no ramo sai calada. A guardada só sai depois do veredito
    (encerrado no meio, ela fica). Uma chamada por vez (a segunda espera a primeira). Devolve se alguma entrega foi recusada."""
    pasta_do_git = git("rev-parse", "--git-common-dir")[1].strip()
    with open(os.path.join(RAIZ, pasta_do_git, "delta-11-aprovadas.lock"), "w", encoding="utf-8") as trava:
        travar_esperando(trava)  # fechar solta a trava, nos dois sistemas
        guardadas = sorted(Path(RAIZ, PEDIDOS_DE_REVISAO).glob("*.entrega.json"), key=lambda f: f.stat().st_mtime)
        contas, recusou_alguma = {"entraram": 0, "voltaram": 0, "esperam": 0}, False
        for guardada in guardadas:
            try:
                entrega = json.loads(guardada.read_text(encoding="utf-8"))
                versao, nomes, arquivos, args = entrega["versao"], entrega["nomes"], entrega["arquivos"], entrega["args"]
            except (OSError, ValueError, KeyError, TypeError):
                guardada.unlink(missing_ok=True)
                continue
            autor = ", ".join(nomes)
            trava_dela = pegar_a_trava_da_guardada(guardada, time.time() + ESPERA_PELA_TRAVA_DA_ORFA)  # a entrega de uma chamada morta ainda roda
            if trava_dela is None:  # revisão 4: não espera por ela; fica guardada e a chamada segue com as outras
                contas["esperam"] += 1
                try:
                    minutos = (time.time() - os.stat(trava_da_guardada_caminho(guardada)).st_mtime) // 60
                except OSError:
                    minutos = 0
                if minutos * 60 >= ALERTA_DA_ENTREGA_PARADA:
                    print("- %s, de %s: ALERTA: a entrega desta guardada que uma chamada anterior começou ainda roda depois de %d minutos (parada?). "
                          "Fica guardada e não roda agora; rode de novo mais tarde. Se repetir, conte ao dono: um teste do produto pode estar parado"
                          % (versao, autor, minutos), flush=True)
                else:
                    print("- %s, de %s: a entrega desta guardada que uma chamada anterior começou ainda roda (há %d minutos); fica guardada e não roda "
                          "agora; rode de novo mais tarde" % (versao, autor, minutos), flush=True)
                continue
            trava_dela.close()
            if not guardada.exists():  # a entrega de antes terminou e já a tratou
                continue
            if ja_esta_no_ramo(versao, arquivos):
                guardada.unlink(missing_ok=True)
                print("- %s, de %s: já entrou; sai da espera" % (versao, autor), flush=True)
                continue
            aprovada = versao_aprovada_que_vale(versao)
            devolucoes = devolucoes_de_pe(arquivos, aprovada or versao)
            if aprovada and devolucoes:  # um Inspetor aprovou e outro devolveu: a esteira barra como sempre, e a entrega espera a baixa
                contas["esperam"] += 1
                print("- %s: aprovada, mas com devolução de pé (%s): não entra; espera o Inspetor conferir a correção" % (versao, "; ".join(a for _, a in devolucoes)), flush=True)
                continue
            if not aprovada:
                if devolucoes and devolucoes_escritas(arquivos) > entrega.get("devolucoes", 0):  # devolvida depois de guardada
                    guardada.unlink(missing_ok=True)
                    contas["voltaram"] += 1
                    print("- %s: DEVOLVIDA pelo Inspetor (%s): não entra; volta a %s, pelo CRONOS" % (versao, "; ".join(a for _, a in devolucoes), autor), flush=True)
                else:  # sem decisão, ou a correção de uma devolução antiga, que espera o Inspetor conferir
                    contas["esperam"] += 1
                    print("- %s: espera o Inspetor%s" % (versao, " conferir a correção" if devolucoes else ""), flush=True)
                continue
            final, sinal = rodar_a_entrega_guardada(args, guardada)
            if final.startswith("MOSTROU"):  # outra chamada já a tratou: sai calada
                guardada.unlink(missing_ok=True)
                print("- %s, de %s: já tratada por outra chamada; sai da espera" % (versao, autor), flush=True)
            elif final.startswith("ENTROU"):
                guardada.unlink(missing_ok=True)
                contas["entraram"] += 1
                print("- %s, de %s: %s" % (versao, autor, final), flush=True)
            elif final.startswith("AGUARDANDO REVISÃO"):  # a base mudou: a própria entrega se guardou de novo, com a versão nova
                contas["esperam"] += 1
                print("- %s, de %s: a base mudou desde a aprovação; %s" % (versao, autor, final), flush=True)
            elif sinal is not None:
                print("- %s, de %s: %s" % (versao, autor, final), flush=True)
            elif not final.startswith("RECUSOU") or final == SEM_VEREDITO:  # revisão 5: a entrega morreu sem veredito; nada voltou ao autor
                recusou_alguma = True
                contas["esperam"] += 1
                print("- %s, de %s: a entrega parou sem dizer se entrou (última linha: %s); a entrega fica guardada e roda de novo na próxima chamada"
                      % (versao, autor, final), flush=True)
            else:  # a guardada recusada, a própria entrega a apagou (revisão 3); a que foi gravada de novo (uma correção) fica (revisão 4)
                recusou_alguma = True
                contas["voltaram"] += 1
                print("- %s, de %s: %s (volta a %s, pelo CRONOS)" % (versao, autor, final, autor), flush=True)
            if sinal is not None:  # encerrado de fora: o que não entrou continua guardado para a próxima chamada
                print("RECUSOU: o `--entrar-aprovadas` foi encerrado de fora (sinal %d) no meio; %d entraram; as entregas que não entraram continuam "
                      "guardadas: rode de novo" % (sinal, contas["entraram"]), flush=True)
                return 128 + sinal
        apagar_as_travas_sem_guardada()  # 3 da revisão 3: as travas das guardadas que saíram não sobram
    print("%s: %d entraram, %d voltaram ao autor, %d esperam" % ("RECUSOU" if recusou_alguma else "PRONTO", contas["entraram"], contas["voltaram"],
                                                                   contas["esperam"]), flush=True)
    return 1 if recusou_alguma else 0


def conferir_devolucoes(nomes, arquivos, versao, pedida=None, bateria=""):
    """Uma devolução de pé barra a entrega até o Inspetor conferir a correção. A recusa deixa o pedido de revisão da versão entregue, com as
    devoluções listadas (08/12: sem o pedido, o Inspetor não sabia que tinha de olhar, e a versão corrigida ficava barrada para sempre)."""
    abertas = devolucoes_de_pe(arquivos, versao)
    if abertas:
        pedido = pedir_revisao(nomes, arquivos, pedida or versao, abertas, bateria)
        guardar_a_entrega(pedido, pedida or versao, nomes, arquivos)  # a correção fica guardada: conferida e aprovada, entra sem reentregar
        recusar("o Inspetor devolveu para correção, e a correção ainda não foi conferida. Versão para conferir: %s. Pedido de revisão: %s (o CRONOS o "
                "entrega ao Inspetor, que confere cada devolução, aprova a versão e escreve `Correção conferida:` por devolução). As devoluções: %s"
                % (pedida or versao, pedido, "; ".join("%s (linha %s)" % (a, o) for o, a in abertas)), 1600)


def parar_do_dono():
    """O Parar do dono: `Parar do dono: <data>` na abertura da Camada 2 aberta (ou da reaberta)."""
    quadro = os.path.join(RAIZ, ".delta-11/quadro")
    for nome in os.listdir(quadro) if os.path.isdir(quadro) else []:
        abertura = os.path.join(quadro, nome, "abertura.md")
        if re.fullmatch(r"camada-2(?:-r\d+)?", nome) and camada_aberta(nome) and os.path.isfile(abertura):
            if re.search(r"^\W*Parar do dono\s*:\s*\S", open(abertura, encoding="utf-8", errors="replace").read(), re.MULTILINE | re.IGNORECASE):
                return True
    return False


# ---------------------------------------------------------------- os arquivos entregues
def do_motor(arquivo):
    """O que é do motor: `.delta-11/`, `.claude/` e os arquivos de controle da raiz; e, em qualquer pasta, as instruções que um
    agente carrega sozinho (`CLAUDE.md`, `AGENTS.md`, `.mcp.json`) e outra `.claude/`."""
    a = arquivo.lower()
    partes = PurePosixPath(a).parts
    return (partes[:1] in ((".delta-11",), (".claude",)) or a in CONTROLE
            or ".claude" in partes or (partes[-1:] or ("",))[0] in ("claude.md", "claude.local.md", "agents.md", ".mcp.json"))


def caminho_limpo(caminho):
    dado = PurePosixPath(caminho)
    if dado.is_absolute() or caminho.startswith("-") or ".." in dado.parts:
        recusar("%s sai da pasta do produto: entregue o caminho a partir da raiz" % caminho)
    # As partes do caminho (sem `.`, `//` nem `/` no fim), não o texto: igual em qualquer sistema, sem depender de os.path.normpath.
    a = "/".join(dado.parts)
    baixo = a.lower()
    if not dado.parts or dado.parts[0].lower() == ".git" or baixo.startswith(".delta-11/cofre"):
        recusar("a esteira não leva %s (o histórico do git e o cofre ficam fora do git)" % a)
    if arquivo_de_segredo(dado.parts[-1]):
        recusar("a esteira não leva %s: o .env e os arquivos de chave (`.env.*`, `*.pem`, `*.key`, `credentials.json`) ficam fora do git, em "
                "qualquer pasta (o `.env.example`, só com os nomes das variáveis, entra)" % a)
    return a


def arquivo_de_segredo(nome):
    """19/12: pelo nome do arquivo, em qualquer pasta: o `.env` e os `.env.*` (menos o `.env.example`, que só tem os nomes), a chave em
    arquivo (`*.pem`, `*.key`) e as credenciais de um serviço (`credentials.json`). Antes, só o `.env` da raiz, e o `.env.example` era barrado.
    Quem decide é a função única do segredos.py; o que ela não sabe dizer (NÃO SEI) também não passa."""
    return SEGREDOS.o_que_e(nome).resposta != SEGREDOS.LIVRE


def expandir(arquivos, fonte):
    """Uma pasta entregue vira os arquivos dela (os da pasta e os do último commit, para levar também os apagados)."""
    todos = []
    for a in arquivos:
        if os.path.isdir(os.path.join(fonte, a)) and not os.path.islink(os.path.join(fonte, a)):
            de_la = git("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", a, cwd=fonte)[1].split("\0")
            do_commit = git("ls-tree", "-r", "-z", "--name-only", "HEAD", "--", a)[1].split("\0")
            todos += sorted({x for x in de_la + do_commit if x})
        else:
            todos.append(a)
    vistos = []
    for a in todos:
        if a not in vistos:
            vistos.append(a)
    return vistos


def conferir_arquivos(arquivos, fonte, head):
    existentes = {}
    for caminho in git("ls-tree", "-r", "-z", "--name-only", head)[1].split("\0"):
        partes = caminho.split("/")
        for k in range(1, len(partes) + 1):
            existentes.setdefault("/".join(partes[:k]).lower(), "/".join(partes[:k]))
    for a in arquivos:
        na_pasta = os.path.lexists(os.path.join(fonte, a))
        if not na_pasta and git("cat-file", "-e", "%s:%s" % (head, a))[0] != 0:
            anotar("%s não existe na pasta nem no último commit (para apagar, entregue um arquivo que já entrou)" % a)
        partes = a.split("/")
        for k in range(1, len(partes) + 1):
            trecho = "/".join(partes[:k])
            real = existentes.get(trecho.lower())
            if real is not None and real != trecho:
                anotar("%s tem a grafia de %s com outras maiúsculas (há disco que não as diferencia, como o do Mac e o do Windows): use %s" % (a, real, real))
        if na_pasta and git("check-ignore", "-q", "--", a, cwd=fonte)[0] == 0:
            anotar("%s fica fora do git pelo .gitignore: o que a montagem gera não se entrega" % a)


def conferir_donos(nomes, arquivos, fonte, parar, dependencias=()):
    """1 do contrato: cada arquivo é do território de quem entrega, ou de um nome da entrega conjunta que o listou em `Entrego junto:`."""
    validos = construtores()
    if len(set(nomes)) != len(nomes) or not all(n in validos | {"scout"} for n in nomes):
        recusar("quem entrega é um Construtor (%s) ou o SCOUT, cada nome uma vez: recebi %s" % (", ".join(sorted(validos)), ",".join(nomes)))
    scout = nomes == ["scout"]
    if "scout" in nomes and not scout:
        recusar("o SCOUT entrega sozinho, nunca numa entrega conjunta")
    ja_recusados = set()  # na juntada, o arquivo recusado aqui não ganha um segundo motivo (o do território) mais abaixo
    for a in arquivos:
        baixo = a.lower()
        if baixo.startswith(".delta-11/alarmes/"):
            if not scout:
                anotar("só o SCOUT entrega em .delta-11/alarmes/ (%s)" % a)
                ja_recusados.add(a)
            continue
        if do_motor(a):
            anotar("%s é do motor do Delta-11 (o instalador o põe e o troca): nenhuma entrega o muda" % a)
            ja_recusados.add(a)
        if baixo == ".gitignore" and not set(nomes) & {"back", "scout"} and enderecos() is not None:
            anotar(".gitignore é do BACK (e do SCOUT); sem enderecos.txt, de qualquer Construtor")
    tabela = enderecos()
    if tabela is None:
        lista = Path(RAIZ, ".delta-11/regras/estrutura.txt")
        caminhos = lista.read_text(encoding="utf-8").splitlines() if lista.is_file() else []
        declarados = [c.strip() for c in caminhos if c.strip() and not c.lstrip().startswith("#")]
        for a in arquivos:
            if a in {".gitignore", "esteira-comandos.txt"} or a.lower().startswith(".delta-11/alarmes/") or a in ja_recusados:
                continue
            if git("cat-file", "-e", "HEAD:" + a)[0] == 0:
                continue
            if not any(a.startswith(c) if c.endswith("/") else a == c for c in declarados):
                anotar("%s sem endereço declarado: peça ao CRONOS para registrar o caminho em estrutura.txt" % a)
    if scout:
        return
    da_equipe, recusados_na_parede = parede_das_equipes(arquivos)
    ja_recusados |= recusados_na_parede
    apaga_no_parar = parar and "back" in nomes
    por_dono = {}
    for a in arquivos:
        if a in dependencias or a in ja_recusados or (apaga_no_parar and not os.path.lexists(os.path.join(fonte, a))):
            continue  # a dependência da candidata; no Parar, o BACK apaga em qualquer território
        if tabela is None:
            continue
        dono = dono_de(a, tabela)
        if da_equipe and a.lower().startswith(da_equipe) and dono not in nomes:
            dono = nomes[0]  # na pasta da equipe aberta, o arquivo é de quem a equipe manda entregar
        if dono is None:
            if a not in {".gitignore", "esteira-comandos.txt"} and git("cat-file", "-e", "HEAD:" + a)[0] != 0:
                anotar("%s sem endereço declarado: peça ao CRONOS a definição do território antes de entregar" % a)
                continue
            dono = "back"  # compatibilidade com arquivos já gravados antes da declaração de territórios
        if dono not in nomes:
            anotar("%s é do território de %s, não de %s (.delta-11/regras/enderecos.txt): só entra o arquivo de quem entrega, "
                   "ou de um nome da entrega conjunta que o listou em `Entrego junto:`" % (a, dono, ",".join(nomes)))
            continue
        por_dono.setdefault(dono, []).append(a)
    if len(nomes) > 1:
        entregues = set(arquivos)
        for n in nomes:
            lista = listados(n, "entrego junto")
            faltam = [a for a in por_dono.get(n, []) if a not in lista]
            if faltam or not lista & entregues:
                anotar("entrega conjunta: falta, na linha de %s numa camada aberta, `Entrego junto:` com %s (o nome com espaço vai "
                       "entre crases: `Entrego junto: `src/Tela Inicial.tsx``)" % (n, ", ".join(faltam) if faltam else "os arquivos dele nesta entrega"))


def embrulha_em_documentacao(postas, linhas_novas):
    """Um `/**` posto que não é documentação: no arquivo novo, a linha seguinte não continua o comentário com `*` (só o `*/`
    que fecha não conta), então ele embrulha código."""
    for j, linha in enumerate(linhas_novas):
        if linha in postas and re.search(r"/\*\*(?!.*\*/)", linha) and not re.match(r"\s*(?:#|//)", linha):
            seguinte = linhas_novas[j + 1].lstrip() if j + 1 < len(linhas_novas) else ""
            if seguinte.startswith("*") and not seguinte.startswith("*/"):
                continue  # documentação com asteriscos
            dentro = []
            for outra in linhas_novas[j + 1:]:
                if "*/" in outra:
                    break
                dentro.append(outra)
            codigo = lambda l: bool(CONFERE.search(l)) and ("(" in l or bool(re.match(r"\s*(?:!\s*)?(?:test\s+-\w|\[\s|grep\s+-\w*q)", l)))
            if any(codigo(l) or ESTRUTURA_DE_TESTE.search(l) for l in dentro):  # código (com parênteses, ou a conferência do sh), não prosa
                return True  # o que ficou dentro tem cara de teste: o comentário o desliga
    return False


def comentada(linha):
    """Uma conferência atrás de uma marca de comentário (`pass  # self.assertEqual(...)`, `// expect(...)`)."""
    achada = CONFERE.search(linha)
    return bool(achada and COMENTARIO.search(linha[:achada.start()]))


def conteudo_no(commit, arquivo):
    codigo, dados = git_bytes("show", "%s:%s" % (commit, arquivo))
    return dados if codigo == 0 else None


def palavras(linhas):
    return sum(len(l.split()) for l in linhas)


def reposto(arquivo, dados):
    """Na volta atrás do SCOUT: o conteúdo é o de uma versão que já entrou."""
    feito = subprocess.run(["git", "hash-object", "--stdin"], input=dados, capture_output=True, cwd=RAIZ, env=SEM_GIT)
    alvo = feito.stdout.decode().strip()
    for commit in git("log", "--format=%H", "-n", "300", "--", arquivo)[1].split():
        if git("rev-parse", "-q", "--verify", "%s:%s" % (commit, arquivo))[1].strip() == alvo:
            return True
    return False


def impressao(dados):
    """A impressão do conteúdo exato de um arquivo entregue (ou `apagado`): o aval vale só para ela."""
    return "apagado" if dados is None else hashlib.sha256(dados).hexdigest()[:12]


def avais(nomes=()):
    """Os `Aval: <arquivo> <impressão>` de quem pode dar o aval numa camada aberta, como pares (arquivo, impressão): o SHIELD; para um
    teste que o próprio SHIELD entrega (ninguém autoriza a mudança do próprio teste), só o Revisor; sem enderecos.txt (produto antigo, sem
    territórios), também o Revisor. Quem chama passa `nomes` só para os testes: o aval dos comandos da esteira (que são do BACK) segue sendo
    do SHIELD mesmo numa entrega com ele. O aval vale só para o conteúdo exato que a impressão diz (08/12: um `Aval: <teste>` sem a versão
    aceitava qualquer mudança feita depois no mesmo teste, sem ninguém olhar)."""
    quem = ["revisor"] if "shield" in nomes else ["shield"] + (["revisor"] if enderecos() is None else [])
    pares = set()
    for nome in quem:
        for texto in listados(nome, "aval", caminho_inteiro=True):
            partes = re.sub(r"\([^)]*\)", " ", texto.replace("`", "")).split()
            if len(partes) >= 2:
                pares.add((posixpath.normpath(partes[0]), partes[1].rstrip(".,;:")))
    return pares


def comando_impressao(arquivos):
    """`sh esteira <seu-nome> --impressao <teste>`: a linha do aval de um teste mudado, antes de entregar, e a diferença em `.rascunho/` para
    quem dá o aval (12/12: a impressão só aparecia na recusa, e toda mudança num teste levava uma recusa de propósito)."""
    if not arquivos:
        recusar("uso: sh esteira <seu-nome> --impressao <os testes que você mudou>")
    head, mostradas = head_atual(), 0
    arquivos = [caminho_limpo(a) for a in arquivos]
    padronizar(RAIZ, arquivos)  # como na entrega: o padronizador mexe no arquivo, e o aval vale só para o conteúdo exato que entra
    for arquivo in arquivos:
        caminho = os.path.join(RAIZ, arquivo)
        if os.path.isdir(caminho) and not os.path.islink(caminho):
            dizer("%s é uma pasta: diga os arquivos de teste, um por um" % arquivo)
            continue
        novo = open(caminho, "rb").read() if os.path.isfile(caminho) and not os.path.islink(caminho) else None
        velho = conteudo_no(head, arquivo) if git("cat-file", "-t", "%s:%s" % (head, arquivo))[1].strip() == "blob" else None
        if novo is None and velho is None:
            dizer("%s não existe na pasta nem no último commit: confira o nome" % arquivo)
        elif novo == velho:
            dizer("%s: igual ao último commit, não pede aval" % arquivo)
        else:
            mostradas += 1
            dizer("Aval: %s %s   (a diferença: %s)" % (arquivo, impressao(novo), diferenca_para_o_aval(arquivo, velho, novo)))
    raise SoMostrou("a linha do aval está acima" if mostradas else "nenhum destes arquivos pede aval")


# ---------------------------------------------------------------- o pedido de auditoria da camada (`sh esteira auditoria`, 25/12)
LAUDO_CARREGADO: dict = {}  # o laudo.py, uma vez só por comando (no molde do `ao_lado` do próprio laudo)


def carregar_laudo():
    """O programa do laudo (laudo.py, ao lado da trava), carregado só pelo comando de auditoria: sem ele o resto da esteira funciona. Achado pela
    RAIZ, nunca por `__file__`: a esteira roda de uma cópia temporária."""
    if "laudo" not in LAUDO_CARREGADO:
        arquivo = os.path.join(RAIZ, ".claude/hooks/delta-11/laudo.py")
        if not os.path.isfile(arquivo):
            recusar("falta o programa do laudo (.claude/hooks/delta-11/laudo.py): o motor do Delta-11 não está instalado por inteiro "
                    "(quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`)")
        especificacao = importlib.util.spec_from_file_location("laudo_do_delta11", arquivo)
        modulo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)
        LAUDO_CARREGADO["laudo"] = modulo
    return LAUDO_CARREGADO["laudo"]


def commit_da_ultima_auditoria(versao: str) -> str:
    """Depois do lançamento, o commit que a última auditoria leu, para o pedido listar só o que mudou. Vazio se faltar qualquer peça (a Camada 7
    selada, o laudo de outra versão, o pedido dela com o commit, o commit no git) ou se ela estiver torta: aí o pedido é o inteiro."""
    if not camada_ja_selada(7):
        return ""
    try:
        with open(os.path.join(RAIZ, ".delta-11/laudo-de-seguranca/laudo.json"), encoding="utf-8") as laudo:
            dado = json.load(laudo)
        auditada = dado.get("versao") if isinstance(dado, dict) else None
        if not isinstance(auditada, str) or not re.fullmatch(r"[0-9a-f]{40}", auditada) or auditada == versao:
            return ""
        with open(os.path.join(RAIZ, PEDIDOS_DE_REVISAO, "auditoria-%s.md" % auditada[:12]), encoding="utf-8", errors="replace") as pedido:
            achado = re.search(r"^Versão: ([0-9a-f]{40})$", pedido.read(), re.MULTILINE)
    except (OSError, ValueError, RecursionError):
        return ""
    if not achado or git("cat-file", "-e", achado.group(1) + "^{commit}")[0] != 0:
        return ""
    return achado.group(1)


def pedir_auditoria(versao: str) -> str:
    """Grava o pedido de auditoria da versão do produto (um por versão) e devolve o caminho dele, relativo à raiz. Antes do lançamento, lista
    todos os arquivos do produto; depois dele, só o que mudou desde a última auditoria."""
    laudo = carregar_laudo()
    commit = head_atual()  # lido uma vez: a conta, a lista, o `diff` e a linha `Versão:` são deste commit
    if laudo.versao_do_produto(Path(RAIZ), commit) != versao:
        recusar("uma entrega entrou no meio do pedido de auditoria (a versão do produto mudou enquanto a esteira conferia): o CRONOS "
                "rode `sh esteira auditoria` de novo")
    relativo = "%s/auditoria-%s.md" % (PEDIDOS_DE_REVISAO, versao[:12])
    codigo, saida = git("ls-tree", "-r", "-z", "--name-only", "--full-tree", commit)
    if codigo != 0:
        recusar("o git não listou os arquivos do último commit")
    arquivos = [a for a in saida.split("\0") if a and laudo.do_produto(a)]
    desde = commit_da_ultima_auditoria(versao)
    mudados = []
    if desde:
        codigo, saida = git("diff", "--name-only", "-z", "--no-renames", desde, commit)
        no_head = set(arquivos)  # o apagado não se lê
        mudados = [a for a in saida.split("\0") if a in no_head] if codigo == 0 else []
    if mudados:
        arquivos = mudados
        frase = "Leia inteiro o código que mudou desde a última auditoria (git diff %s %s), em passadas por assunto" % (desde, commit)
    else:
        frase = "Leia o código inteiro em passadas por assunto"
    frase += (" (.delta-11/motor/seguranca/indice.md). Escreva cada achado em .delta-11/laudo-de-seguranca/achados/<pasta do quadro>-<sua linha>.md (a camada-5-r1 e o inspetor-1: camada-5-r1-inspetor-1.md). "
              "Quem audita nunca corrige.")
    os.makedirs(os.path.join(RAIZ, PEDIDOS_DE_REVISAO), exist_ok=True)
    with open(os.path.join(RAIZ, relativo), "w", encoding="utf-8") as pedido:
        pedido.write("# Pedido de auditoria da camada\n\nVersão: %s\n%sArquivos:\n%s\n\n%s\n"
                     % (commit, "Desde: %s\n" % desde if mudados else "", "\n".join("- " + a for a in arquivos), frase))
    return relativo


def comando_auditoria() -> str:
    """`sh esteira auditoria`: confere a camada, o programa do laudo e a mesa, fixa a versão auditada e grava o pedido. Nada entra no git."""
    abertas = camadas_abertas()
    if not (any(numero_da_camada(c) in (6, 7) for c in abertas)
            or (any(0 < numero_da_camada(c) < 6 and "-r" in c for c in abertas) and camada_ja_selada(6))
            or any(SEGREDOS.QUADRO_DE_AUDITORIA.fullmatch(c) for c in abertas)):  # a auditoria avulsa (a forma da lista única do segredos.py), pela habilidade do dono (25/12)
        recusar("o pedido de auditoria da camada só vale com a Camada 6 ou a 7 aberta, ou numa camada reaberta depois que a Camada 6 selou "
                "(uma camada por pasta: camada-<N> ou camada-<N>-r<n>), ou com um quadro de auditoria avulsa aberto (auditoria-<n>)")
    laudo = carregar_laudo()
    versao = laudo.versao_do_produto(Path(RAIZ), "HEAD")
    if not versao:
        recusar(laudo.SEM_VERSAO)
    por_dono, sem_dono, na_foto = pendente_na_mesa()[:3]
    nao_entregues = [a for a in [*(a for lista in por_dono.values() for a in lista), *sem_dono, *na_foto] if laudo.do_produto(a)]
    if nao_entregues:
        recusar("há mudança do produto ainda não entregue (%d arquivo(s)); veja com `sh esteira cronos --na-mesa` e entregue antes de "
                "pedir a auditoria" % len(nao_entregues))
    laudo.gravar_a_versao_auditada(Path(RAIZ), versao)
    return pedir_auditoria(versao)


def pendente_na_mesa():
    """O trabalho parado na mesa (issue #22, 22/12): o que mudou na pasta principal e não entrou pela esteira (o `git status`), por território.
    Devolve (por_dono {nome: [arquivos]}, sem_dono, na_foto {arquivo: reaberta}, do_motor, apagados). Só lê: nada muda. Se o `git status` falha,
    recusa com o motivo do git: uma mesa que não se vê nunca passa por limpa."""
    codigo, saida = git("status", "--porcelain", "-z", "--untracked-files=all")
    if codigo != 0:
        recusar("a esteira não conseguiu ver a mesa: o `git status` falhou (%s)" % git_e_o_motivo("status", "--porcelain")[1])
    partes = saida.split("\0")
    mudados, apagados, i = [], set(), 0
    while i < len(partes):
        item = partes[i]
        i += 1
        if len(item) < 4:
            continue
        estado, caminho = item[:2], item[3:]
        if "R" in estado or "C" in estado:
            i += 1  # o nome antigo vem depois, no -z: o antigo some (apagado) e o novo entra; os dois são do mesmo território
            antigo = partes[i - 1]
            if antigo and "R" in estado:
                mudados.append(antigo)
                apagados.add(antigo)
        if "D" in estado:
            apagados.add(caminho)
        mudados.append(caminho)
    tabela = enderecos()
    foto = {}
    for camada, _, lista in fotos_do_pendente():
        for a in lista:
            foto.setdefault(a, camada)
    por_dono, sem_dono, na_foto, motor = {}, [], {}, []
    for a in sorted(set(mudados)):
        if do_motor(a) or a.lower().startswith(".rascunho/"):
            motor.append(a)
        elif a in foto:
            na_foto[a] = foto[a]
        else:
            dono = dono_de(a, tabela) if tabela is not None else None
            if dono is None and tabela is not None and git("cat-file", "-e", "HEAD:" + a)[0] == 0:
                dono = "back"  # como na entrega: o arquivo já gravado antes da declaração dos territórios
            if dono is None:
                sem_dono.append(a)
            else:
                por_dono.setdefault(dono, []).append(a)
    return por_dono, sem_dono, na_foto, motor, apagados


def no_comando(arquivo):
    return arquivo if re.fullmatch(r"[\w./@+-]+", arquivo) else '"%s"' % arquivo


def na_linha(arquivo):
    return "`%s`" % arquivo if re.search(r"\s", arquivo) else arquivo


def comando_pendente(mostrar):
    """`sh esteira cronos --na-mesa` (issue #22, 22/12): o CRONOS vê o trabalho que ficou na mesa sem entrar (uma reabertura, um tempo
    esgotado) e recebe pronta a entrega pela raiz, num brief só. Só mostra: sem relato, sem a marca de esteira rodando, nada muda."""
    por_dono, sem_dono, na_foto, motor, apagados = pendente_na_mesa()
    marca = lambda a: a + (" (apagado)" if a in apagados else "")
    if not por_dono and not sem_dono and not na_foto:
        mostrar("Nada parado na mesa: tudo o que é do produto já entrou pela esteira.")
    if por_dono:
        mostrar("Na mesa, sem entrar pela esteira (a pasta principal), por território (.delta-11/regras/enderecos.txt):")
        for dono in sorted(por_dono):
            mostrar("- %s: %s" % (dono, ", ".join(marca(a) for a in por_dono[dono])))
    if sem_dono:
        mostrar("Sem território (enderecos.txt não diz de quem é): %s. Decida com o dono do produto: o ensaio fica fora (o dono dele o apaga); "
                "o que é do produto ganha o território antes de entrar." % ", ".join(marca(a) for a in sem_dono))
    if na_foto:
        por_reaberta = {}
        for a, camada in na_foto.items():
            por_reaberta.setdefault(camada, []).append(a)
        for camada in sorted(por_reaberta):
            mostrar("Parado pela reabertura %s, ainda aberta (a foto dela): %s. Não entra agora: volta quando ela selar." % (camada, ", ".join(sorted(por_reaberta[camada]))))
    if motor:
        mostrar("Mudado no motor do Delta-11 (%d arquivo(s), como %s): não se entrega; a atualização do Delta-11 o troca." % (len(motor), motor[0]))
    if por_dono:
        nomes = sorted(por_dono)
        arquivos = [a for n in nomes for a in por_dono[n]]
        mostrar("Para entregar num brief só, antes de qualquer brief novo, na raiz:")
        if len(nomes) > 1:
            for n in nomes:
                mostrar("- na linha de %s, numa camada aberta: Entrego junto: %s" % (n, " ".join(na_linha(a) for a in por_dono[n])))
        mostrar("- sh esteira %s %s" % (",".join(nomes), " ".join(no_comando(a) for a in arquivos)))
        mostrar("MOSTROU: nada entrou; %d arquivo(s) esperando a entrega" % len(arquivos))
    else:
        mostrar("MOSTROU: nada entrou; nada a entregar agora")


def contar_pendente():
    """O aviso de abertura (situacao.py, sem CRONOS trabalhando): uma linha quando há trabalho do produto parado na mesa."""
    por_dono, sem_dono, _, _, _ = pendente_na_mesa()
    total = sum(len(v) for v in por_dono.values()) + len(sem_dono)
    if total:
        print("- Há %d arquivo(s) do produto mudados na pasta principal sem entrar pela esteira, e nenhum CRONOS trabalhando: antes de qualquer "
              "brief novo, o CRONOS roda `sh esteira cronos --na-mesa` e entrega pela raiz." % total, flush=True)


def com_o_aval(avalizados, arquivo, dados):
    return (arquivo, impressao(dados)) in avalizados


def diferenca_para_o_aval(arquivo, velho, novo):
    """A diferença de um arquivo que pede aval, em `.rascunho/`, que quem dá o aval lê (o Revisor não lê o git nem as linhas: é quem nunca
    viu; 08/12, o CRONOS copiava as diferenças para ele à mão). Devolve o caminho."""
    nome = ".rascunho/aval-%s-%s.diff" % (re.sub(r"[^\w.-]+", "_", arquivo)[-60:], impressao(novo))
    linhas = difflib.unified_diff((velho or b"").decode("utf-8", "replace").splitlines(True), (novo or b"").decode("utf-8", "replace").splitlines(True),
                                  "antes/" + arquivo, "depois/" + arquivo)
    try:
        os.makedirs(os.path.join(RAIZ, ".rascunho"), exist_ok=True)
        with open(os.path.join(RAIZ, nome), "w", encoding="utf-8") as saida:
            saida.writelines(linhas)
    except OSError:
        return "(não consegui gravar a diferença: `git diff` do arquivo)"
    return nome


def conferir_testes(nomes, arquivos, fonte, head, parar):
    """4 do contrato: nenhum teste some nem afrouxa sem `Aval: <teste>` na linha do SHIELD (sem enderecos.txt, do Revisor). Some: o
    arquivo de teste é apagado. Afrouxa: a mudança num arquivo de teste tira mais palavras do que põe, acrescenta uma marca de pular,
    muda ou tira uma linha que confere, comenta uma conferência ou abre um bloco que desliga o que vem embaixo, tira a ferramenta de teste
    importada ou põe um `test`, `it` ou `expect` feito à mão. Mudar o `testar:`,
    o `montar:`, o `instalar:` ou o `fluxo-principal:`, ou tirar um padrão do `testes:` de esteira-comandos.txt, também pede o
    aval (de esteira-comandos.txt)."""
    if parar and "back" in nomes:
        return  # no Parar, a abertura é o aval
    antes = ler_comandos((conteudo_no(head, COMANDOS) or b"").decode("utf-8", "replace"), tolerante=True)
    caminho_novo = os.path.join(fonte, COMANDOS)
    depois = ler_comandos(open(caminho_novo, encoding="utf-8", errors="replace").read(), tolerante=True) if os.path.isfile(caminho_novo) else {}
    padroes = set(padroes_de_teste(antes)) | set(padroes_de_teste(depois))
    com_aval = avais(nomes)  # para os testes que o próprio SHIELD entrega, só o Revisor
    aval_dos_comandos = avais()  # os comandos são do BACK: o aval do SHIELD vale também numa entrega conjunta com ele
    faltas = []
    mudados = [c for c in COMANDOS_QUE_PEDEM_AVAL if depois.get(c) != antes.get(c)]
    sistemas_tirados = set(lista_de_sistemas(antes)) - set(lista_de_sistemas(depois))
    novos_comandos = open(caminho_novo, "rb").read() if os.path.isfile(caminho_novo) else None
    if COMANDOS in arquivos and antes.get("testar") and (mudados or sistemas_tirados or set(padroes_de_teste(antes)) - set(padroes_de_teste(depois))):
        if not com_o_aval(aval_dos_comandos, COMANDOS, novos_comandos):
            faltas.append((COMANDOS, conteudo_no(head, COMANDOS), novos_comandos,
                           "muda %s" % (" ".join("o `%s:`" % c for c in mudados) if mudados
                                        else "o `sistemas:`, tirando %s" % ", ".join(sorted(sistemas_tirados)) if sistemas_tirados
                                        else "o `testes:`, tirando um padrão")))
    for a in arquivos:
        caminho_dele = os.path.join(fonte, a)
        dados_dele = open(caminho_dele, "rb").read() if os.path.isfile(caminho_dele) and not os.path.islink(caminho_dele) else b""
        if b"DELTA11_VERMELHO" in dados_dele and a != COMANDOS and conteudo_no(head, a) != dados_dele:
            if not e_teste(a, padroes):
                recusar("%s lê a marca do sentinela (DELTA11_VERMELHO): só o sentinela, um teste, a lê, nunca o código do produto" % a)
            if not com_o_aval(com_aval, a, dados_dele):
                faltas.append((a, conteudo_no(head, a), dados_dele, "lê a marca do sentinela"))
                continue
        if not e_teste(a, padroes):
            continue
        velho = conteudo_no(head, a)
        if velho is None:  # teste novo: só não entra marcado para pular ou para falhar de propósito
            novo_texto = dados_dele.decode("utf-8", "replace").splitlines()
            if any(PULAR.search(l) and not comentada(l) for l in novo_texto) and not com_o_aval(com_aval, a, dados_dele):
                faltas.append((a, None, dados_dele, "teste novo marcado para pular ou para falhar de propósito"))
            continue
        caminho = os.path.join(fonte, a)
        novo = open(caminho, "rb").read() if os.path.isfile(caminho) else None
        if novo is None:
            motivo = "apagado"
        else:
            linhas_velhas = velho.decode("utf-8", "replace").splitlines()
            linhas_novas = novo.decode("utf-8", "replace").splitlines()
            tiradas, postas = [], []
            for etiqueta, i1, i2, j1, j2 in difflib.SequenceMatcher(None, linhas_velhas, linhas_novas, autojunk=False).get_opcodes():
                if etiqueta in ("replace", "delete"):
                    tiradas += linhas_velhas[i1:i2]
                if etiqueta in ("replace", "insert"):
                    postas += linhas_novas[j1:j2]
            if palavras(tiradas) > palavras(postas):
                motivo = "afrouxado: a mudança tira mais do que põe"
            elif any(PULAR.search(l) for l in postas):
                motivo = "marcado para pular"
            elif any(CONFERE.search(l) for l in tiradas):
                motivo = "muda ou tira uma linha que confere"
            elif sum(len(ESTRUTURA_DE_TESTE.findall(l)) + len(FERRAMENTA_DE_TESTE.findall(l)) for l in tiradas) > \
                    sum(len(ESTRUTURA_DE_TESTE.findall(l)) + len(FERRAMENTA_DE_TESTE.findall(l)) for l in postas):
                motivo = "muda o que faz o teste existir e rodar (a classe base, a marca, o nome, a ferramenta de teste importada)"
            elif any(TESTE_FEITO_A_MAO.search(l) and not comentada(l) for l in postas):
                motivo = "põe um `test`, `it` ou `expect` feito à mão no lugar da ferramenta de teste: o teste rodaria vazio"
            elif any(DESLIGA_O_QUE_VEM.search(l) or comentada(l) for l in postas) or embrulha_em_documentacao(postas, linhas_novas):
                motivo = "comenta uma conferência ou desliga o que vem embaixo"
            else:
                continue
        if com_o_aval(com_aval, a, novo) or ("scout" in nomes and novo is not None and reposto(a, novo)):
            continue
        faltas.append((a, velho, novo, motivo))
    if faltas:
        recusar("teste que some ou afrouxa sem o aval do SHIELD: %s. O SHIELD (o Revisor, quando quem entrega é o SHIELD) lê a diferença e, se "
                "o critério continua de pé, escreve na linha dele, numa camada aberta, a linha do aval de cada um, exatamente como acima: ela vale "
                "só para este conteúdo; mudou de novo, pede aval novo"
                % "; ".join("%s (%s; o aval: `Aval: %s %s`; diferença em %s)" % (a, motivo, a, impressao(novo), diferenca_para_o_aval(a, velho, novo))
                            for a, velho, novo, motivo in faltas), 1600)


# ---------------------------------------------------------------- a cópia limpa, a montagem e os testes
def cofre():
    """Só as chaves do produto. Nem o contrato da montagem nem a hospedagem podem pedir as dos testes remotos."""
    todos = SEGREDOS.cofre(RAIZ)
    reservados = chaves_de_transporte(todos)
    return {nome: valor for nome, valor in todos.items()
            if nome.upper() not in SEGREDOS.NOMES_DOS_TESTES_REMOTOS and valor not in reservados}


def montar_copia(arvore, destino):
    """3 do contrato: numa pasta nova do temporário, o último commit mais só esses arquivos, e o .env daqui."""
    shutil.rmtree(destino, ignore_errors=True)
    os.makedirs(destino)
    env = dict(SEM_GIT, GIT_INDEX_FILE=os.path.join(RODADA, "indice-da-copia"))
    if subprocess.run(["git", "read-tree", arvore], cwd=RAIZ, env=env, capture_output=True).returncode != 0 or \
            subprocess.run(["git", "checkout-index", "-a", "-f", "--prefix=" + destino.rstrip("/") + "/"], cwd=RAIZ, env=env, capture_output=True).returncode != 0:
        recusar("não consegui montar a cópia limpa do último commit")
    os.remove(env["GIT_INDEX_FILE"])
    for segredo in SEGREDOS.arquivos_de_ambiente(RAIZ):  # o .env e todo .env.* (19/12: antes, só o .env e o .env.local)
        shutil.copy2(str(segredo), os.path.join(destino, segredo.name))
    return destino


ARMAZEM_PRONTO = []  # o armazém das bibliotecas, achado e preparado uma vez por chamada da esteira
MEMORIA_DO_PNPM = {}  # o nome da variável e a pasta das fichas das bibliotecas (dentro do armazém), ditos pelo carimbo


def armazem_de_bibliotecas():
    """O armazém único das bibliotecas (23/12): uma pasta só, na fábrica (a casa do dono), onde o pnpm guarda cada biblioteca uma vez e de
    onde a liga em cada produto e em cada cópia. Nasce vazio e enche por demanda; o que for apagado dali o pnpm baixa de novo. O endereço
    sai do carimbo.py (o único lugar que o diz). No Windows a pasta ganha, antes de receber arquivos, a permissão da conta do cercado: o
    terminal do agente grava nela como outra conta. Sem carimbo, sem pasta ou sem permissão, `None`: o pnpm guarda onde guardava antes."""
    if ARMAZEM_PRONTO:
        return ARMAZEM_PRONTO[0]
    ARMAZEM_PRONTO.append(None)
    arquivo = os.path.join(RAIZ, ".claude/hooks/delta-11/carimbo.py")
    if not os.path.isfile(arquivo):
        return None
    try:
        especificacao = importlib.util.spec_from_file_location("carimbo_da_esteira", arquivo)
        modulo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)
        pasta = os.path.realpath(modulo.armazem_de_bibliotecas())
        os.makedirs(pasta, exist_ok=True)
        if os.name == "nt" and not SISTEMA.preparar_o_armazem(pasta)["passou"]:
            return None
        memoria = {modulo.VARIAVEL_DA_MEMORIA_DO_PNPM: str(modulo.memoria_do_pnpm(Path(pasta)))}
    except (OSError, AttributeError, RuntimeError):
        return None
    MEMORIA_DO_PNPM.update(memoria)
    ARMAZEM_PRONTO[0] = pasta
    return pasta


def ambiente_do_produto(com_cofre=False):
    env = dict(SEM_GIT)
    armazem = armazem_de_bibliotecas()
    if armazem:
        env["PNPM_CONFIG_STORE_DIR"] = armazem
        env.update(MEMORIA_DO_PNPM)  # as fichas das bibliotecas, dentro do armazém: sem elas guardadas, instalar sem internet não anda
    if com_cofre:
        env.update(cofre())
    return env


# O que o pnpm e o npm dizem quando a biblioteca não está no computador e a internet não respondeu
SEM_INTERNET = re.compile(r"ERR_PNPM_NO_OFFLINE_TARBALL|ERR_PNPM_META_FETCH_FAIL|ERR_PNPM_FETCH_\w+|ERR_SOCKET_TIMEOUT|ENOTFOUND|EAI_AGAIN|ECONNREFUSED|"
                          r"ECONNRESET|ETIMEDOUT|ENETUNREACH|getaddrinfo|network (?:request|timeout|error)", re.I)
ENDERECO_DA_BIBLIOTECA = re.compile(r"https?://[^/\s]+/((?:@[^/\s]+(?:/|%2[fF]))?[^/\s:,]+)")


def sem_internet_para_as_bibliotecas(saida):
    """A instalação das dependências falhou por falta de internet? Devolve a frase clara (qual biblioteca falta e por quê) ou `None`.
    As bibliotecas chegam por demanda (23/12): a que não está no armazém do computador é baixada na hora, e sem internet não há como."""
    if not SEM_INTERNET.search(saida):
        return None
    achado = ENDERECO_DA_BIBLIOTECA.search(saida)
    nome = re.sub(r"%2[fF]", "/", achado.group(1)).rstrip(".") if achado else ""
    qual = "a biblioteca `%s`" % nome[:80] if nome else "uma biblioteca que o produto pede"
    return ("%s não está guardada neste computador e não deu para baixar: a internet não respondeu (ou o endereço de onde as bibliotecas vêm "
            "está fora do ar). Nada entrou e nada se perdeu. Entregue de novo: com a internet de volta, ela é baixada sozinha. Se repetir, "
            "escreva na sua linha `PARA CRONOS:` sem internet para baixar as bibliotecas (é a chamada 2: só o dono resolve)" % qual)


PROGRAMA_QUE_NAO_EXISTE = re.compile(r"pnpm(?:\.cmd|\.exe)?['\"`]?:? (?:command )?not found|command not found: pnpm|pnpm: No such file or directory|"
                                     r"['\"`]pnpm(?:\.cmd|\.exe)?['\"`] (?:n.{1,2}o .{1,2} reconhecido|is not recognized)", re.I)


def sem_o_pnpm_no_computador(codigo, saida, comando):
    """A instalação das dependências pede o pnpm e ele não está neste computador? Devolve a frase clara ou `None`.
    O instalador do Delta-11 põe o pnpm (23/12); se ele não conseguiu, ou o dono o tirou depois, a recusa diz o que falta e quem resolve."""
    palavras = comando.split()
    if not palavras or os.path.basename(palavras[0]).lower() not in ("pnpm", "pnpm.cmd", "pnpm.exe"):
        return None
    if "ERR_PNPM" in saida or (codigo != 127 and not PROGRAMA_QUE_NAO_EXISTE.search(saida)):
        return None  # o pnpm rodou e falhou por outro motivo (ou quem faltou foi outro programa, de uma biblioteca): a saída inteira segue para o agente
    return ("o pnpm (o programa que instala as bibliotecas do produto e guarda cada uma uma vez só no computador) não está instalado aqui. "
            "Nada entrou e nada se perdeu. Escreva na sua linha `PARA CRONOS:` falta o pnpm neste computador: o ATLAS instala (`npm install -g pnpm`) "
            "e a entrega seguinte anda sozinha")


PROGRAMA_DE_BIBLIOTECA_NAO_AUTORIZADO = re.compile(r"ERR_PNPM_IGNORED_BUILDS[^\n]*?:\s*([^\n]+)")
NOME_DE_BIBLIOTECA = re.compile(r"^(?:@[a-z0-9][a-z0-9._~-]*/)?[a-z0-9][a-z0-9._~-]*$", re.I)


def biblioteca_que_pede_para_rodar_programa(saida):
    """A instalação parou porque uma biblioteca traz um programa próprio que roda ao ser instalada (o banco de dados embutido, o tratador de
    imagens) e o produto ainda não a autorizou? Devolve a frase clara, com os nomes, ou `None`. O pnpm só roda programa de biblioteca que o
    produto autorizou pelo nome (o npm rodava o de todas, calado): a cerca é dele, e a esteira só diz o que ela pede (23/12)."""
    achado = PROGRAMA_DE_BIBLIOTECA_NAO_AUTORIZADO.search(saida)
    if not achado:
        return None
    nomes = []
    for pedaco in achado.group(1).split(","):  # `nome@versão`, ou `@grupo/nome@versão`: o nome é o que vem antes da última arroba
        nome = pedaco.strip().rstrip(".")
        nome = nome[:nome.rindex("@")] if "@" in nome[1:] else nome
        if NOME_DE_BIBLIOTECA.match(nome) and nome not in nomes:  # só nome com cara de biblioteca entra no comando que a frase ensina
            nomes.append(nome)
    if not nomes:
        return None
    quais = " e ".join("`%s`" % n for n in nomes[:8])
    return ("%s %s rodar um programa próprio ao ser instalada, e o pnpm só roda programa de biblioteca que o produto autorizou pelo nome. "
            "Nada entrou e nada se perdeu. Se o produto precisa dela e ela é conhecida, quem a pôs autoriza na raiz do produto com "
            "`pnpm approve-builds %s` (grava a autorização em `pnpm-workspace.yaml`, que entra na entrega junto) e entrega de novo; "
            "se não é conhecida, troque por outra. Nunca autorize todas de uma vez"
            % (quais, "precisa" if len(nomes) == 1 else "precisam", " ".join(nomes[:8])))


def no_terminal_do_windows(copia, comando, env):
    """Windows: não há caixa do produto (ela é do Mac); o comando do produto roda no PowerShell, dentro da cópia limpa, com a esteira fora do cercado como no Mac
    (a esteira é do motor; o que cerca o agente é o terminal dele). O roteiro vai em base64 pelo `-EncodedCommand` (sem aspas para errar), sem barra de progresso, e a
    saída do último comando é o código de saída (`$?` e `$LASTEXITCODE`)."""
    programa = shutil.which("powershell") or shutil.which("pwsh")
    if not programa:
        recusar("não achei o PowerShell para rodar o comando do produto")
    roteiro = ("try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch { }\n$OutputEncoding = [Text.UTF8Encoding]::new($false)\n$ProgressPreference='SilentlyContinue'\n" + comando + "\nif (-not $?) { if ($LASTEXITCODE) { exit $LASTEXITCODE } else { exit 1 } }\n"
               "if ($LASTEXITCODE) { exit $LASTEXITCODE }")
    codificado = base64.b64encode(roteiro.encode("utf-16-le")).decode("ascii")
    return rodar([programa, "-NoProfile", "-NonInteractive", "-OutputFormat", "Text", "-EncodedCommand", codificado], cwd=copia, env=env,
                 ver="powershell -NoProfile -NonInteractive -Command '%s' (em %s)" % (comando, copia))


def na_caixa(copia, comando, env, no_ambiente_do_dono=False):
    """Todo comando do produto roda pela caixa do produto, dentro da cópia. Só o publicar grava no ambiente do dono; o resto
    (os testes, o fluxo principal) nunca toca os dados reais do app."""
    if os.name == "nt":
        return no_terminal_do_windows(copia, comando, env)
    if not os.path.isfile(os.path.join(RAIZ, CAIXA)):
        recusar("falta a caixa do produto (%s): o motor do Delta-11 não está instalado" % CAIXA)
    # Na pasta principal (o padronizar sobre os arquivos de quem entregou dali), a caixa roda onde está: o `--raiz` dela só aceita uma cópia
    # (08/12: com `--raiz <pasta principal>`, a caixa recusava, e o padronizar nunca rodou num produto inteiro).
    na_principal = os.path.realpath(copia) == os.path.realpath(RAIZ)
    opcoes = ([] if na_principal else ["--raiz", copia]) + (["--com-ambiente"] if no_ambiente_do_dono else [])
    env = dict(env, DELTA11_PELA_ESTEIRA="1")  # a esteira já deixa o sinal de vida dela: a caixa não deixa outro
    # A caixa deixa entrar só a lista curta do sistema; o que a esteira pôs de propósito (o valor do cofre, o armazém) vai pelo nome. O que veio
    # igual do terminal do dono (a chave dele, MEU_TOKEN) não é da esteira e fica de fora.
    env["DELTA11_NOMES_QUE_ENTRAM"] = ",".join(sorted(k for k, v in env.items() if os.environ.get(k) != v))
    return rodar(["python3", "-I", "-B", CAIXA, *opcoes, "sh", "-c", comando], cwd=RAIZ, env=env,
                 ver="python3 -I -B %s %s sh -c '%s'" % (CAIXA, " ".join(opcoes), comando))


def ambiente_da_montagem(copia, comandos, chave):
    """A montagem: a lista curta do sistema (o caminho, a casa, o proxy e o
    certificado do computador), o armazém, NODE_ENV=production e os nomes do `.env.example` com o valor do cofre, nunca uma `_DE_TESTE`
    nem a chave de publicar. A instalação das dependências recebe só o sistema e o armazém: nenhum segredo e nenhum NODE_ENV."""
    env = {k: os.environ[k] for k in SISTEMA_DO_PUBLICAR if k in os.environ}
    for k, v in os.environ.items():
        if k.startswith(("LC_", "XDG_", "npm_config_", "PNPM_HOME", "COREPACK_")) and not re.search(r"(?i)token|auth|secret|senha|password|key", k):
            env[k] = v
    if "DELTA11_DENTRO_DA_CAIXA_DO_PRODUTO" in os.environ:
        env["DELTA11_DENTRO_DA_CAIXA_DO_PRODUTO"] = os.environ["DELTA11_DENTRO_DA_CAIXA_DO_PRODUTO"]
    armazem = armazem_de_bibliotecas()
    if armazem:
        env["PNPM_CONFIG_STORE_DIR"] = armazem
        env.update(MEMORIA_DO_PNPM)
    if chave == "instalar":
        return env
    env["NODE_ENV"] = "production"
    guardados = cofre()
    de_publicar = set(re.split(r"[\s,]+", (comandos or {}).get("chave-de-publicar", "")))
    for nome in SEGREDOS.contrato_do_exemplo(copia):
        if nome in guardados and not SEGREDOS.e_de_teste(nome) and nome not in de_publicar:
            env[nome] = guardados[nome]
    return env


@contextlib.contextmanager
def sem_os_arquivos_de_ambiente(copia):
    """Tira da cópia, durante a montagem, os arquivos de ambiente (o `.env` e cada `.env.*`, menos o exemplo) e os devolve no fim: o que vai
    ao ar é montado só com o contrato, nunca com o `.env` do dono."""
    guarda = tempfile.mkdtemp(prefix="delta11-ambiente-")
    os.chmod(guarda, 0o700)
    tirados = []
    try:
        for caminho in SEGREDOS.arquivos_de_ambiente(copia):
            if caminho.name == ".env.example":
                continue
            shutil.move(str(caminho), os.path.join(guarda, caminho.name))
            tirados.append(caminho.name)
        yield
    finally:
        for nome in tirados:
            shutil.move(os.path.join(guarda, nome), os.path.join(copia, nome))
        shutil.rmtree(guarda, ignore_errors=True)


@contextlib.contextmanager
def gancho_dos_testes(esperada=None):
    """A esteira roda de um temporário, com o Python isolado."""
    pasta = os.path.join(RAIZ, ".claude/hooks/delta-11")
    if not os.path.isfile(os.path.join(pasta, "testes_remotos.py")):
        # Uma instalação sem o gancho só serve para o modo local.
        try:
            os.lstat(os.path.join(RAIZ, ".delta-11/cofre/.testes-remotos.json"))
        except FileNotFoundError:
            if not esperada:
                yield None
                return
        except OSError:
            pass
        recusar("a opção de testar em outro computador não está instalada por inteiro. O ATLAS precisa conferir a instalação")
    sys.path.insert(0, pasta)
    try:
        try:
            import testes_remotos
        except ImportError:
            recusar("o ATLAS precisa conferir a instalação dos testes em outro computador")
        try:
            yield testes_remotos
        except testes_remotos.RecusaRemota as erro:
            recusar(str(erro))
    finally:
        sys.path.remove(pasta)


def testes_em_outro_computador(copia=None, comandos=None, esperada=None, *, mesa=None):
    """Sem cópia, só dá a chave do destino. Com a mesa, testa a versão em trabalho do quadro."""
    with gancho_dos_testes(esperada) as remoto:
        if remoto is None:
            return "" if copia is None else False
        if copia is None:
            return remoto.chave(RAIZ)
        if ENSAIO and remoto.chave(RAIZ):
            recusar("a cópia de ensaio nunca envia o produto para outro computador")
        return remoto.executar(RAIZ, copia, comandos, esperada, mesa=mesa)


def arquivos_do_quadro_remoto(destino):
    """Os arquivos de trabalho, até os novos, menos os ignorados (mesmo se já estavam no histórico)."""
    def listar(opcao):
        try:
            codigo, nomes = git("ls-files", "-z", "--cached", opcao, "--exclude-standard")
        except OSError:
            recusar("não consegui chamar o Git para conferir os arquivos da mesa")
        if codigo or "\ufffd" in nomes:
            recusar("não consegui conferir com o Git quais arquivos da mesa podem ir para os testes")
        return set(nomes.split("\0")) - {""}

    selecionados = listar("--others") - listar("--ignored")
    with gancho_dos_testes(destino) as remoto:
        return remoto.arquivos_do_quadro(RAIZ, selecionados)


def montar_e_testar(copia, comandos, so_montar=False, *, automacao=False, destino=None):
    """4 do contrato: instala as dependências que a cópia declara, monta e roda todos os testes, pela caixa do produto. Sem
    `publicar:`, o teste do fluxo principal roda aqui também, como mais um teste (com `publicar:`, roda no publicado). `so_montar`: os testes
    desta mesma versão do código já passaram; só instala e monta (a publicação precisa do que a montagem gera)."""
    # Enviar a cópia limpa, antes que a instalação acrescente bibliotecas ou a montagem leia as chaves de produção.
    # A automação que vem depois do envio ao GitHub já está no destino dela. Não consulta nem aciona outro serviço.
    if not automacao and not so_montar and testes_em_outro_computador(copia, comandos, destino):
        dizer("O outro computador aprovou os testes desta cópia.")
        so_montar = True
    if so_montar and not comandos.get("publicar"):
        return
    livre, minimo = shutil.disk_usage(copia).free, espaco_livre_min()
    if livre < minimo:
        recusar("o computador está sem espaço para montar (%.1f GB livres; o mínimo, `espaco_livre_min`, é %g GB): nada entrou. Escreva na sua linha "
                "`PARA CRONOS:` falta espaço no computador (é a chamada 2: só o dono libera) e encerre com o aviso de produto"
                % (livre / 1024 ** 3, minimo / 1024 ** 3))
    etapas = [("instalar", "a instalação das dependências falhou"), ("montar", "não monta"),
              ("conferir-tipos", "o conferidor de tipos achou erro: volta ao autor"), ("testar", "teste vermelho"),
              ("capturas", "o teste das telas falhou (o clique, a marca data-tela, um erro da página, um texto que tem de aparecer, o toque ou o Tab)")]
    if not comandos.get("publicar"):
        etapas.append(("fluxo-principal", "o teste do fluxo principal falhou"))
    if so_montar:
        etapas = [e for e in etapas if e[0] in ("instalar", "montar")]
    etapas = [(chave, falha, um) for chave, falha in etapas
              for um in (comandos.get(chave) if isinstance(comandos.get(chave), list) else [comandos.get(chave)])]
    for chave, falha, comando in etapas:
        if not comando:
            continue
        dizer("%s, na cópia limpa e pela caixa do produto: %s" % (chave, comando))
        env = dict(ambiente_do_produto(), PORTA_DAS_CAPTURAS=str(porta_livre())) if chave == "capturas" else ambiente_do_produto()
        if chave == "capturas":
            shutil.rmtree(os.path.join(copia, "test-results", "capturas"), ignore_errors=True)
        if chave in ("instalar", "montar") and comandos.get("publicar"):
            with sem_os_arquivos_de_ambiente(copia):
                codigo, saida = na_caixa(copia, comando, ambiente_da_montagem(copia, comandos, chave))
        else:
            codigo, saida = na_caixa(copia, comando, env)
        if codigo != 0 and chave in REPETE_SE_ESTOUROU_O_TEMPO and ESTOUROU_O_TEMPO.search(saida):
            # A falha só por tempo estourado ganha uma segunda tentativa. Com vários agentes na mesma máquina, o teste
            # demora e estoura o prazo sem defeito nenhum (9 das 12 falhas de um dia); o defeito de verdade falha de novo e recusa como sempre.
            primeira = ESTOUROU_O_TEMPO.search(saida).group(0)
            dizer("%s estourou o tempo (%s): rodo mais uma vez antes de recusar" % (chave, " ".join(primeira.split())[:80]))
            if chave == "capturas":
                shutil.rmtree(os.path.join(copia, "test-results", "capturas"), ignore_errors=True)
                env = dict(env, PORTA_DAS_CAPTURAS=str(porta_livre()))
            codigo, saida = na_caixa(copia, comando, env)
            if codigo == 0:
                dizer("ALERTA: teste instável: `%s` estourou o tempo na primeira vez e passou na segunda, sem o código mudar. A entrega segue; avise o "
                      "CRONOS na sua linha (`PARA CRONOS:`) para o SHIELD firmar esse teste: esperar pelo estado, não pelo relógio" % chave)
        if codigo != 0:  # a causa antes do comando: o resumo curto corta o fim
            achado = re.search(r"^\s*Error:\s*(\S.*)$", saida, re.M) if chave == "capturas" else None  # o teste das telas diz a causa no primeiro `Error:`
            if chave == "capturas" and os.name == "nt":  # o navegador das fotos ainda sem prova num Windows: lá, só avisa (a conferência dá INFORMA)
                dizer("ALERTA: o teste das telas falhou no Windows, onde ainda não tem prova; a entrega segue sem fotos novas: %s"
                      % (achado.group(1)[:300] if achado else ultima_linha(saida)))
                shutil.rmtree(os.path.join(copia, "test-results", "capturas"), ignore_errors=True)
                continue
            sem_internet = sem_internet_para_as_bibliotecas(saida) if chave == "instalar" else None
            if sem_internet:  # a frase clara no lugar da última linha do programa, que não diz nada a quem não é programador
                recusar("%s: %s (%s: %s)" % (falha, sem_internet, chave, comando[:80]), limite=900)
            sem_autorizacao = biblioteca_que_pede_para_rodar_programa(saida) if chave == "instalar" else None
            if sem_autorizacao:
                recusar("%s: %s (%s: %s)" % (falha, sem_autorizacao, chave, comando[:80]), limite=1100)
            sem_o_pnpm = sem_o_pnpm_no_computador(codigo, saida, comando) if chave == "instalar" else None
            if sem_o_pnpm:
                recusar("%s: %s (%s: %s)" % (falha, sem_o_pnpm, chave, comando[:80]), limite=900)
            recusar("%s: %s (%s: %s)" % (falha, achado.group(1)[:300] if achado else ultima_linha(saida), chave, comando[:80]))
        if chave == "testar" and comandos.get("vermelho"):
            conferir_o_vermelho(copia, comandos["vermelho"])
        if chave == "montar":
            conferir_antes_de_entrar(copia, comandos)
    if not any(e[0] == "montar" and e[2] for e in etapas):
        conferir_antes_de_entrar(copia, comandos)


# O que os programas de teste dizem quando o prazo estoura (Playwright, Vitest, Jest, pytest e parecidos, em inglês e em português)
ESTOUROU_O_TEMPO = re.compile(r"timed?[ -]?out\b|timeout\b.{0,40}\b(?:exceeded|of \d+ ?ms)|exceeded.{0,40}\btimeout|tempo[ -]limite|tempo esgotado|estourou o tempo", re.I)
REPETE_SE_ESTOUROU_O_TEMPO = ("testar", "capturas", "fluxo-principal")  # só os que rodam testes; instalar, montar e tipos não dependem do relógio


TESTES_QUE_PASSARAM = os.path.join(".delta-11", "esteira", "testes-que-passaram")
TESTES_GUARDADOS_MAX = 6  # as últimas versões que passaram; as mais velhas saem


def chave_dos_testes(arvore, copia, destino=None):
    """O que decide o resultado dos testes: a versão do código sem `.delta-11/` (os comandos da esteira estão nela), o `.env` da cópia e os
    programas da esteira e da caixa. Igual, os testes já passaram para ela (12/12: a entrega que volta da revisão do Inspetor rodava tudo de
    novo, 15 a 20 minutos a mais; e uma anotação do time gravada no meio da conferência a fazia recomeçar do zero)."""
    partes = [versao_do_codigo(arvore).encode(), hashlib.sha256(PROGRAMA_DESTA_ESTEIRA).hexdigest().encode()]
    destino = testes_em_outro_computador() if destino is None else destino
    if destino:
        partes.append(destino.encode())
    ambientes = SEGREDOS.arquivos_de_ambiente(copia)  # o .env e todo .env.* da cópia (19/12: antes, só o .env e o .env.local)
    for caminho in ambientes:
        partes.append(caminho.name.encode() + b" " + hashlib.sha256(caminho.read_bytes()).hexdigest().encode())
    partes.append(b"-" if not ambientes else b"")
    caixa = os.path.join(RAIZ, CAIXA)
    partes.append(hashlib.sha256(open(caixa, "rb").read()).hexdigest().encode() if os.path.isfile(caixa) else b"-")
    return hashlib.sha256(b"\n".join(partes)).hexdigest()[:24] if partes[0] else ""


def testes_ja_passaram(chave, copia):
    """Os testes desta chave já passaram: avisa, e põe de volta na cópia as fotos das telas daquela rodada (a conferência as quer da versão que
    entra)."""
    pasta = os.path.join(RAIZ, TESTES_QUE_PASSARAM, chave)
    if not chave or not os.path.isfile(os.path.join(pasta, "passou.txt")):
        return False
    quando = open(os.path.join(pasta, "passou.txt"), encoding="utf-8").read().strip()
    fotos = os.path.join(pasta, "capturas")
    if os.path.isdir(fotos):
        destino = os.path.join(copia, "test-results", "capturas")
        shutil.rmtree(destino, ignore_errors=True)
        shutil.copytree(fotos, destino)
    dizer("os testes desta mesma versão do código já passaram (%s): não rodo de novo; segue para a revisão e o commit" % quando)
    return True


def quando_os_testes_passaram(chave):
    """A data em que a bateria completa desta versão passou na cópia limpa (o que o pedido de revisão conta ao Inspetor)."""
    marca = os.path.join(RAIZ, TESTES_QUE_PASSARAM, chave, "passou.txt") if chave else ""
    if marca and os.path.isfile(marca):
        return open(marca, encoding="utf-8").read().strip()
    return datetime.datetime.now().strftime("%d/%m %H:%M")


def guardar_os_testes_que_passaram(chave, copia):
    if not chave:
        return
    pasta = os.path.join(RAIZ, TESTES_QUE_PASSARAM, chave)
    shutil.rmtree(pasta, ignore_errors=True)
    os.makedirs(pasta)
    fotos = os.path.join(copia, "test-results", "capturas")
    if os.path.isdir(fotos):
        shutil.copytree(fotos, os.path.join(pasta, "capturas"))
    with open(os.path.join(pasta, "passou.txt"), "w", encoding="utf-8") as arquivo:
        arquivo.write(datetime.datetime.now().strftime("%d/%m %H:%M") + "\n")
    guardadas = sorted((os.path.join(RAIZ, TESTES_QUE_PASSARAM, n) for n in os.listdir(os.path.join(RAIZ, TESTES_QUE_PASSARAM))),
                       key=os.path.getmtime, reverse=True)
    for velha in guardadas[TESTES_GUARDADOS_MAX:]:
        shutil.rmtree(velha, ignore_errors=True)


def porta_livre():
    """Uma porta livre a cada rodada, para o servidor das fotos: nunca a de outro servidor que já roda neste computador."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tomada:
        tomada.bind(("127.0.0.1", 0))
        return tomada.getsockname()[1]


def versao_do_codigo(arvore):
    """A versão do código de uma árvore, sem contar `.delta-11/` (o registro do time não muda a versão). A conferência faz a mesma
    conta (`conferencia.py`, `versao_do_codigo`) para saber se as fotos são da versão que entrou por último: as duas ficam iguais."""
    feito = subprocess.run(["git", "ls-tree", "-r", "-z", "--full-tree", arvore], cwd=RAIZ, env=SEM_GIT, capture_output=True)
    linhas = [l for l in feito.stdout.split(b"\0") if l and not l.split(b"\t", 1)[-1].startswith(b".delta-11/")]
    return hashlib.sha1(b"\n".join(linhas)).hexdigest() if feito.returncode == 0 else ""


def guardar_as_capturas(copia, arvore):
    """As fotos que provam: a cópia é apagada no fim e a caixa não deixa o teste gravar em `.delta-11/`;
    por isso a esteira, fora da caixa, guarda em `.delta-11/esteira/capturas/` as fotos e os cliques de cada tarefa que o teste
    deixou em `test-results/capturas/`, com a versão do código que entrou (`versao.txt`). Os cliques da entrega anterior vão para
    `anterior/`, para a conferência comparar."""
    origem = os.path.join(copia, "test-results", "capturas")
    if not os.path.isdir(origem):
        return
    destino = os.path.join(RAIZ, ".delta-11", "esteira", "capturas")
    if os.path.isdir(destino):
        velhos = [n for n in os.listdir(destino) if n.startswith("cliques-") and n.endswith(".json")]
        if velhos:
            shutil.rmtree(os.path.join(destino, "anterior"), ignore_errors=True)
            os.makedirs(os.path.join(destino, "anterior"))
            for nome in velhos:
                shutil.move(os.path.join(destino, nome), os.path.join(destino, "anterior", nome))
        for nome in os.listdir(destino):
            if os.path.isfile(os.path.join(destino, nome)):
                os.remove(os.path.join(destino, nome))
    os.makedirs(destino, exist_ok=True)
    guardadas, deixadas = 0, []
    for pasta, _, nomes in sorted(os.walk(origem)):  # 12/12: também as subpastas; `<tela>/computador.png` vira `<tela>-computador.png`
        for nome in sorted(nomes):
            caminho = os.path.join(pasta, nome)
            relativo = os.path.relpath(caminho, origem).replace(os.sep, "-")
            if not nome.endswith((".png", ".json")) or os.path.islink(caminho):
                deixadas.append(relativo)
                continue
            shutil.copy2(caminho, os.path.join(destino, relativo))
            guardadas += 1
    if deixadas:
        dizer("fotos das telas: deixei de fora o que não é .png nem .json: %s" % ", ".join(deixadas[:6]))
    versao = versao_do_codigo(arvore)
    with open(os.path.join(destino, "versao.txt"), "w", encoding="utf-8") as arquivo:
        arquivo.write(versao + "\n")
    dizer("fotos das telas: %d arquivo(s) guardado(s) em .delta-11/esteira/capturas/ (versão %s)" % (guardadas, versao[:12]))


def padronizar(fonte, arquivos):
    """O padronizador da base roda no modo que conserta sozinho, sobre os arquivos entregues, ANTES de a versão ir ao
    Inspetor (a aprovação dele vale só para o par exato de versões que ele viu). O que ele não conserta, a conferência de tipos e o
    Inspetor pegam depois; um padronizador que falha não recusa a entrega: só avisa."""
    caminho = os.path.join(fonte, COMANDOS)
    if not os.path.isfile(caminho):
        return
    comandos = ler_comandos(open(caminho, encoding="utf-8", errors="replace").read(), tolerante=True)
    existentes = [a for a in arquivos if os.path.isfile(os.path.join(fonte, a))]
    if not existentes:
        return
    for comando in comandos.get("padronizar", []):
        linha = comando + " " + " ".join(shlex.quote(a) for a in existentes)
        dizer("padronizar, na pasta de quem entregou, pela caixa do produto: %s" % comando)
        codigo, saida = na_caixa(fonte, linha, ambiente_do_produto())
        if codigo != 0:
            dizer("o padronizador não consertou tudo (%s): segue para a conferência de tipos e para o Inspetor" % ultima_linha(saida))


def conferir_o_vermelho(copia, comando):
    """`vermelho:`: os testes rodam de verdade. Com uma marca nova, que ninguém sabe antes (DELTA11_VERMELHO), o comando roda os
    testes com o sentinela (o teste que só falha com a variável), que falha dizendo a marca: tem de sair diferente de 0 e mostrar a marca. Sair com 0, ou
    falhar sem a marca, é um jeito de rodar os testes que não mostra a falha (ou a falha de outra coisa): recusa."""
    marca = "vermelho-" + os.urandom(8).hex()
    dizer("vermelho, na cópia limpa e pela caixa do produto: %s" % comando)
    codigo, saida = na_caixa(copia, comando, dict(ambiente_do_produto(), DELTA11_VERMELHO=marca))
    if codigo == 0 or marca not in saida:
        recusar("os testes não rodam de verdade: o sentinela %s (vermelho: %s)"
                % ("passou" if codigo == 0 else "não falhou com a marca da esteira (%s)" % ultima_linha(saida), comando[:80]))


# ---------------------------------------------------------------- a pasta de envio da publicação (27/12, pacote do .env, parte D)
# O que vai à hospedagem é uma pasta nova, fora do produto e só do dono: o `publicado` (o site), as funções, a configuração da hospedagem e as
# bibliotecas de que as funções precisam; nunca `.env*`, o código-fonte, o estado de outra publicação nem a chave de outro destino.
PASTAS_DE_ESTADO_DA_HOSPEDAGEM = (".vercel", ".netlify", ".wrangler")
TEMPO_DO_PUBLICAR = 900  # segundos: a CLI da hospedagem que passa disso para (a que pergunta algo esperaria para sempre)
PUBLICACOES = ".delta-11/esteira/publicacoes.md"  # uma linha por publicação boa: o commit, a hospedagem, o deploy e a impressão do que foi
CHAVES_DO_DESTINO = {"netlify": ("NETLIFY_AUTH_TOKEN", "NETLIFY_SITE_ID"), "vercel": ("VERCEL_TOKEN", "VERCEL_ORG_ID", "VERCEL_PROJECT_ID"),
                     "cloudflare": ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")}
CHAVE_QUE_PRECISA = {"netlify": "NETLIFY_AUTH_TOKEN", "vercel": "VERCEL_TOKEN", "cloudflare": "CLOUDFLARE_API_TOKEN"}
SISTEMA_DO_PUBLICAR = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "TMPDIR", "TMP", "TEMP", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "TERM",
                       "SSL_CERT_FILE", "SSL_CERT_DIR", "NODE_EXTRA_CA_CERTS", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy",
                       "no_proxy", "SYSTEMROOT", "SystemRoot", "WINDIR", "COMSPEC", "PATHEXT", "APPDATA", "LOCALAPPDATA", "USERPROFILE",
                       "PROGRAMDATA", "PROGRAMFILES", "SYSTEMDRIVE")
CONFIGURACAO_DA_HOSPEDAGEM = ("package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb", "bun.lock", "netlify.toml",
                              "vercel.json", "_headers", "_redirects", "node_modules", "functions", "netlify/functions")
_NOMES_FORA_DO_ENVIO = re.compile(r"(?i)^(?:\.env(?:\..*)?|.*\.env|\.envrc|\.dev\.vars|credentials\.json|.*\.pem|.*\.key|.*\.map)$")


def o_que_fica_fora_do_envio(pasta):
    """Os caminhos relativos (em qualquer nível) que nunca vão à hospedagem: os arquivos de ambiente e de chave, os `.map` e as pastas de
    estado da hospedagem. O resto (o site, `.well-known/`, `functions/`, `_headers`) vai."""
    fora = []
    for de_onde, pastas, nomes in os.walk(pasta):
        relativo_da_pasta = os.path.relpath(de_onde, pasta).replace(os.sep, "/")
        for nome in list(pastas):
            if nome in PASTAS_DE_ESTADO_DA_HOSPEDAGEM:
                fora.append(nome if relativo_da_pasta == "." else relativo_da_pasta + "/" + nome)
                pastas.remove(nome)
        for nome in nomes:
            if _NOMES_FORA_DO_ENVIO.match(nome):
                fora.append(nome if relativo_da_pasta == "." else relativo_da_pasta + "/" + nome)
    return sorted(fora)


def _pasta_publicada(comandos):
    publicado = (comandos or {}).get("publicado")
    if publicado is None:
        return None
    limpo = publicado.strip().replace("\\", "/")
    partes = [p for p in limpo.split("/") if p not in ("", ".")]
    if not limpo or limpo.startswith("/") or re.match(r"^[A-Za-z]:", limpo) or ".." in limpo.split("/") or not partes:
        recusar("a linha `publicado: %s` de %s não serve: tem de ser a pasta que a montagem gera (por exemplo `publicado: dist`), dentro do "
                "produto; `publicado: .` mandaria o repositório inteiro ao ar, e um caminho de fora ou absoluto não é do produto" % (publicado[:60], COMANDOS))
    return "/".join(partes)


def _copiar_sem_o_que_fica_fora(origem, destino):
    fora = set(o_que_fica_fora_do_envio(origem))
    for de_onde, pastas, nomes in os.walk(origem):
        relativo = os.path.relpath(de_onde, origem).replace(os.sep, "/")
        relativo = "" if relativo == "." else relativo + "/"
        pastas[:] = [p for p in pastas if relativo + p not in fora and not os.path.islink(os.path.join(de_onde, p))]
        os.makedirs(os.path.join(destino, relativo), exist_ok=True)
        for nome in nomes:
            caminho = os.path.join(de_onde, nome)
            if relativo + nome in fora:
                continue
            if os.path.islink(caminho):
                alvo = os.path.realpath(caminho)
                if not alvo.startswith(os.path.realpath(origem) + os.sep) or not os.path.isfile(alvo):
                    continue  # o atalho que sai do site não vai (e o site não leva o que ele aponta)
            shutil.copy2(caminho, os.path.join(destino, relativo, nome), follow_symlinks=True)


def pasta_de_envio(copia, comandos):
    """A pasta nova (fora da cópia, nome sorteado, só do dono) com o que vai à hospedagem. Quem chama apaga no fim."""
    publicado = _pasta_publicada(comandos)
    if publicado is None:
        recusar("falta a linha `publicado: <pasta que vai ao ar>` em %s: sem ela, a esteira não sabe o que mandar à hospedagem" % COMANDOS)
    site = os.path.join(copia, publicado)
    if not os.path.isdir(site) or not os.listdir(site):
        recusar("a pasta `publicado: %s` não existe ou está vazia depois da montagem: nada foi ao ar" % publicado)
    envio = tempfile.mkdtemp(prefix="delta11-envio-")
    os.chmod(envio, 0o700)
    try:
        _copiar_sem_o_que_fica_fora(site, os.path.join(envio, publicado))
        for item in CONFIGURACAO_DA_HOSPEDAGEM + tuple(n for n in os.listdir(copia) if n.startswith("wrangler.")):
            caminho = os.path.join(copia, item)
            if item == publicado or not os.path.lexists(caminho):
                continue
            if os.path.isdir(caminho):
                if item == "node_modules":
                    shutil.copytree(caminho, os.path.join(envio, item), symlinks=True, dirs_exist_ok=True)
                else:
                    _copiar_sem_o_que_fica_fora(caminho, os.path.join(envio, item))
            elif not _NOMES_FORA_DO_ENVIO.match(os.path.basename(item)):
                os.makedirs(os.path.dirname(os.path.join(envio, item)), exist_ok=True)
                shutil.copy2(caminho, os.path.join(envio, item))
        for de_onde in (os.path.join(RAIZ, ".vercel", "project.json"), os.path.join(copia, ".vercel", "project.json")):
            if os.path.isfile(de_onde):  # a ligação da Vercel fica no disco do dono, fora do git: só ela vai (nunca `.vercel/.env*` nem `output/`)
                os.makedirs(os.path.join(envio, ".vercel"), exist_ok=True)
                shutil.copy2(de_onde, os.path.join(envio, ".vercel", "project.json"))
                break
    except BaseException:
        shutil.rmtree(envio, ignore_errors=True)
        raise
    return envio


def problemas_da_pasta_de_envio(pasta, hospedagem, valores=()):
    """Frases (para quem não é programador, nunca com o valor) do que a hospedagem recusaria ou não pode ir ao ar."""
    problemas = []
    real = os.path.realpath(pasta)
    procurados = SEGREDOS.procurados_de(valores)
    for de_onde, pastas, nomes in os.walk(pasta):
        pastas[:] = [p for p in pastas if p not in PASTAS_DE_ESTADO_DA_HOSPEDAGEM and p != "node_modules"]
        for nome in nomes + [p for p in pastas if os.path.islink(os.path.join(de_onde, p))]:
            caminho = os.path.join(de_onde, nome)
            relativo = os.path.relpath(caminho, pasta).replace(os.sep, "/")
            if "#" in nome or "?" in nome:
                problemas.append("o arquivo `%s` tem `#` ou `?` no nome: o navegador não o pede inteiro; troque o nome" % relativo)
            if os.path.islink(caminho):
                alvo = os.path.realpath(caminho)
                if alvo != real and not alvo.startswith(real + os.sep):
                    problemas.append("o atalho `%s` aponta para fora da pasta de envio: a hospedagem levaria o que ele aponta" % relativo)
                continue
            try:
                tamanho = os.path.getsize(caminho)
            except OSError:
                continue
            if hospedagem == "cloudflare" and tamanho > 25 * 1024 * 1024:
                problemas.append("o arquivo `%s` passa de 25 MiB, o limite da Cloudflare Pages por arquivo: ponha-o em outro lugar" % relativo)
            if procurados and tamanho <= 50 * 1024 * 1024:
                with open(caminho, "rb") as arquivo:
                    dados = arquivo.read()
                if any(v.encode("utf-8", "ignore") in dados for v in procurados):
                    problemas.append("o arquivo `%s` tem um valor do cofre: ele iria ao ar" % relativo)
    return problemas


_HOSPEDAGEM_DO_TEXTO = (("netlify", re.compile(r"\bnetlify\b")), ("vercel", re.compile(r"\bvercel\b")), ("cloudflare", re.compile(r"\bwrangler\b")))


def hospedagem_do_publicar(texto):
    for nome, padrao in _HOSPEDAGEM_DO_TEXTO:
        if padrao.search(texto or ""):
            return nome
    return None


def conferir_o_publicar(texto):
    """Recusa o `publicar:` que manda o site a um lugar sem dono, monta de novo na hospedagem, baixa outra CLI ou mostra o ambiente."""
    texto = texto or ""
    regras = [
        (r"--allow-anonymous\b", "`--allow-anonymous` publica num site sem dono (qualquer um o reivindica): use `--site=<id do site>`"),
        (r"--temporary\b", "`--temporary` publica num endereço temporário sem dono: ligue o projeto com `vercel link` e use `--prebuilt --prod`"),
        (r"\bnpx\s+(?:[^|;&]*\s)?(?:-y|--yes)\b", "`npx -y`/`--yes` baixa e roda a CLI sem perguntar: instale a CLI no projeto e use `npx --no-install`"),
        (r"@latest\b", "`@latest` roda a versão do dia, não a testada: fixe a CLI no package.json"),
        (r"(?:^|[\s;&|(])(?:curl|wget)\b", "`curl`/`wget` no `publicar:` manda dados a outro lugar: o publicar só chama a CLI da hospedagem"),
        (r"(?:^|[\s;&|(])printenv\b", "`printenv` mostra o ambiente (e a chave de publicar) na saída"),
        (r"(?:^|[;&|(]\s*)env\s*(?:$|[;&|)])", "`env` sozinho mostra o ambiente (e a chave de publicar) na saída"),
        (r"(?:^|[\s;&|(])echo\b[^;&|]*\$", "`echo` de uma variável mostraria a chave de publicar na saída"),
    ]
    for padrao, motivo in regras:
        if re.search(padrao, texto):
            recusar("o `publicar:` de %s não serve: %s. Nada foi ao ar" % (COMANDOS, motivo))
    if re.search(r"\bnetlify\b[^;&|]*\bdeploy\b", texto) and "--no-build" not in texto:
        recusar("o `publicar:` da Netlify sem `--no-build` monta o site de novo lá, com outro ambiente: use "
                "`netlify deploy --no-build --dir=<pasta> --prod --site=<id>`. Nada foi ao ar")
    if re.search(r"\bvercel\b(?:[^;&|]*\bdeploy\b)?", texto) and re.search(r"\bvercel\b", texto) and "--prebuilt" not in texto \
            and not re.search(r"\bvercel\s+(?:link|pull|build)\b", texto):
        recusar("o `publicar:` da Vercel sem `--prebuilt` monta o site de novo lá, com outro ambiente: use `vercel deploy --prebuilt --prod`. Nada foi ao ar")


def comando_de_publicar(hospedagem, pasta, projeto):
    """O comando certo de cada hospedagem, em lista (sem shell)."""
    if not projeto:
        recusar("falta o projeto (o site) da hospedagem para publicar: sem ele, a CLI criaria um site novo sem dono")
    if hospedagem == "netlify":
        return ["netlify", "deploy", "--no-build", "--dir=%s" % pasta, "--prod", "--site=%s" % projeto]
    if hospedagem == "vercel":
        return ["vercel", "deploy", "--prebuilt", "--prod"]
    if hospedagem == "cloudflare":
        return ["wrangler", "pages", "deploy", pasta, "--project-name=%s" % projeto]
    recusar("a hospedagem `%s` não é uma das que a esteira publica (netlify, vercel, cloudflare)" % str(hospedagem)[:40])


def ambiente_do_publicar(comandos):
    """A lista curta do sistema mais só as chaves do destino, lidas do cofre pelo nome exato (e a de `chave-de-publicar:`). Nada mais do cofre,
    nunca o ambiente do computador, nem DELTA11_*, nem uma `_DE_TESTE`."""
    env = {k: os.environ[k] for k in SISTEMA_DO_PUBLICAR if k in os.environ}
    guardados = cofre()
    hospedagem = hospedagem_do_publicar((comandos or {}).get("publicar", ""))
    if hospedagem:
        precisa = CHAVE_QUE_PRECISA[hospedagem]
        if not guardados.get(precisa):
            recusar("falta a chave `%s` no cofre (.delta-11/cofre/%s) para publicar na %s: sem ela, nada vai ao ar. Uma chave `_DE_TESTE` "
                    "nunca publica" % (precisa, precisa, hospedagem.capitalize()))
        for nome in CHAVES_DO_DESTINO[hospedagem]:
            if guardados.get(nome):
                env[nome] = guardados[nome]
    for nome in re.split(r"[\s,]+", (comandos or {}).get("chave-de-publicar", "")):
        if nome and not SEGREDOS.e_de_teste(nome) and guardados.get(nome):
            env[nome] = guardados[nome]
    return env


def impressao_da_pasta(pasta):
    """{caminho relativo: sha256} de cada arquivo (também os ocultos), sem as pastas de estado da hospedagem."""
    impressoes = {}
    for de_onde, pastas, nomes in os.walk(pasta):
        pastas[:] = [p for p in pastas if p not in PASTAS_DE_ESTADO_DA_HOSPEDAGEM]
        for nome in nomes:
            caminho = os.path.join(de_onde, nome)
            relativo = os.path.relpath(caminho, pasta).replace(os.sep, "/")
            try:
                with open(caminho, "rb") as arquivo:
                    impressoes[relativo] = hashlib.sha256(arquivo.read()).hexdigest()
            except OSError:
                impressoes[relativo] = "0" * 64
    return impressoes


def conferir_no_ar(endereco, canarios, funcoes=()):
    """Pede ao site no ar os arquivos que nunca podem estar lá e cada função; devolve os problemas (lista vazia: tudo certo)."""
    problemas = []
    base = endereco.rstrip("/")
    for caminho in ("/.env", "/.env.production", "/.vercel/anonymous.json", "/.netlify/state.json", "/credentials.json", "/index.js.map", "/app.js.map"):
        try:
            _, corpo = SEGREDOS.pedir_sem_vazar(base + caminho, {}, 10)
        except Exception:
            continue
        texto = corpo.decode("utf-8", "replace")
        if any(c and c in texto for c in canarios):
            problemas.append("%s: o site no ar devolve um segredo" % caminho)
    for caminho, esperado in funcoes:
        try:
            _, corpo = SEGREDOS.pedir_sem_vazar(base + caminho, {}, 10)
            texto = corpo.decode("utf-8", "replace")
        except Exception as erro:
            texto = "(%s)" % type(erro).__name__
        if esperado not in texto:
            problemas.append("%s: a função no ar não respondeu o esperado" % caminho)
    return problemas


def _barra_antes_de_entrar(site, achado, procurados=(), sem_publicado=False):
    """O que barra a entrada (o desenho de 27/12, parte 4: barra pelo valor e pelo formato; o nome só classifica): o valor de segredo, o
    formato de chave e o atalho para fora que não é de um arquivo de ambiente. O arquivo que só pelo nome nunca vai ao ar (o `.env` copiado
    para o site, o `.map`) não barra: a pasta de envio o deixa de fora."""
    if "nunca vai ao ar" in achado[2]:  # fica fora pelo nome; só barra se guarda um valor de segredo (a montagem o pôs lá: a chave vazou nela)
        caminho = os.path.join(site, achado[0])
        if not os.path.basename(caminho).lower().endswith(".map"):
            # com `publicado:`, o arquivo de ambiente copiado para o site sai pelo nome e a publicação segue (L03);
            # sem `publicado:`, o que a montagem copiou para dentro de uma pasta da cópia (`public/.env.production` em `dist/`) barra (R7)
            return sem_publicado and "/" in achado[0]
        try:
            dados = open(caminho, "rb").read() if procurados and os.path.isfile(caminho) and not os.path.islink(caminho) else b""
        except OSError:
            dados = b""
        return any(v.encode("utf-8", "ignore") in dados for v in procurados)
    caminho = os.path.join(site, achado[0])
    if os.path.islink(caminho) and _NOMES_FORA_DO_ENVIO.match(os.path.basename(os.path.realpath(caminho))):
        return False
    return True


def conferir_antes_de_entrar(copia, comandos):
    """Antes de a mudança entrar: o `publicar:` serve, o `publicado:` é uma pasta do produto, a Vercel está ligada e o site montado não leva
    segredo (pelo nome ou pelo valor do contrato, do cofre e das credenciais do computador)."""
    if not comandos.get("publicar"):
        return
    conferir_o_publicar(comandos["publicar"])
    publicado = _pasta_publicada(comandos)
    if hospedagem_do_publicar(comandos["publicar"]) == "vercel" and not any(
            os.path.isfile(os.path.join(p, ".vercel", "project.json")) for p in (RAIZ, copia)):
        recusar("o produto não está ligado a um projeto da Vercel (falta .vercel/project.json): o dono roda `vercel link` uma vez na pasta do "
                "produto e entrega de novo. Nada foi ao ar")
    # Sem `publicado:`, vai ao ar a cópia inteira (menos o que nunca vai): a varredura olha a cópia, sem o git, o estado do Delta-11 e as dependências.
    site = os.path.join(copia, publicado) if publicado else copia
    fora = () if publicado else (".git", ".delta-11", ".claude", ".rascunho", "node_modules")
    if not os.path.isdir(site):
        return
    valores = set(SEGREDOS.valores_do_produto(RAIZ, sem_os_publicos=True)) | set(SEGREDOS.valores_do_produto(copia, sem_os_publicos=True))  # o público (`VITE_URL`) vai ao ar
    valores |= {v for k, v in os.environ.items()  # `PWD` e `OLDPWD` são as pastas do terminal, não senha (o `pwd` do nome enganava)
                if k not in ("PWD", "OLDPWD") and SEGREDOS.nome_de_credencial(k) and len(v) >= SEGREDOS.VALOR_MIN}
    procurados = SEGREDOS.procurados_de([v for v in valores if v])
    try:
        achados = SEGREDOS.varrer_a_pasta(site, [v for v in valores if v], fora=fora, liberacoes=SEGREDOS.ler_liberacoes(RAIZ),
                                          prefixo=publicado.strip("/") + "/" if publicado else "")
    except OSError:
        return
    achados = [a for a in achados if not any(p in PASTAS_DE_ESTADO_DA_HOSPEDAGEM for p in a[0].split("/")) and _barra_antes_de_entrar(site, a, procurados, not publicado)
               and not (not publicado and "/" not in a[0] and "nunca vai ao ar" in a[2])]  # sem `publicado:`, o `.env` da raiz da cópia sai antes do publicar
    if achados:
        partes = ["`%s` (%s)" % ("/".join(p for p in (publicado, a[0]) if p), a[2]) for a in achados[:6]]
        recusar("o site montado (%s) tem o que nunca vai ao ar: %s%s. Tire da montagem (o arquivo de ambiente, a chave, o `.map`) "
                "e entregue de novo; se um valor do cofre foi parar no site, a chave conta como vazada e tem de ser trocada" % (
                    "`publicado: %s`" % publicado if publicado else "a cópia inteira, porque falta a linha `publicado:`", "; ".join(partes), " e mais %d" % (len(achados) - 6) if len(achados) > 6 else ""), limite=900)


def _rodar_o_publicar(envio, comando, env, valores, copia):
    R.escrever("$ (publicar, na pasta de envio) " + comando)
    try:
        if os.name == "nt":
            feito = subprocess.run(comando, cwd=envio, env=env, shell=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=TEMPO_DO_PUBLICAR)
        else:  # Mac e Linux: pela caixa do produto, montada na cópia (é dela o `ambiente:`), com o comando rodando na pasta de envio
            presa = dict(env, DELTA11_PELA_ESTEIRA="1", DELTA11_NOMES_QUE_ENTRAM=",".join(sorted(env)))
            presa.update({k: os.environ[k] for k in ("DELTA11_DENTRO_DA_CAIXA_DO_PRODUTO",) if k in os.environ})
            processo = subprocess.Popen(["python3", "-I", "-B", CAIXA, "--raiz", copia, "--com-ambiente", "sh", "-c",
                                         "cd %s || exit 1\n%s" % (shlex.quote(envio), comando)], cwd=RAIZ, env=presa,
                                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
            try:
                normal, avisos = processo.communicate(timeout=TEMPO_DO_PUBLICAR)
            except BaseException:  # passou do tempo ou a esteira foi encerrada: cai a família inteira, não só a caixa
                try:
                    os.killpg(processo.pid, signal.SIGKILL)
                except OSError:
                    pass
                processo.communicate()
                raise
            feito = subprocess.CompletedProcess(processo.args, processo.returncode, normal, avisos)
        codigo, dados = feito.returncode, (feito.stdout or b"") + (feito.stderr or b"")
    except subprocess.TimeoutExpired:
        codigo, dados = 124, ("o publicar passou de %d segundos e parou" % TEMPO_DO_PUBLICAR).encode()
    except OSError as erro:
        codigo, dados = 127, str(erro).encode()
    saida = SEGREDOS.mascarar(dados, valores).decode("utf-8", "replace")
    if saida.strip():
        R.escrever(saida.rstrip("\n"))
    return codigo, saida


def commit_da_publicacao():
    return ENTREGUE or COMMIT_PUBLICANDO or "?"


def _anotar_a_publicacao_boa(hospedagem, saida, impressoes):
    conjunto = hashlib.sha256("\n".join("%s %s" % par for par in sorted(impressoes.items())).encode()).hexdigest()
    deploy = re.search(r"(?i)(?:deploy(?:ment)?[ _-]?id|deploy)[\s:=]+([A-Za-z0-9_-]{6,})", saida)
    caminho = os.path.join(RAIZ, PUBLICACOES)
    try:
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, "a", encoding="utf-8") as arquivo:
            arquivo.write("%s commit %s | hospedagem %s | deploy %s | impressão %s\n" % (
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), commit_da_publicacao()[:12], hospedagem or "outra",
                deploy.group(1) if deploy else "-", conjunto))
    except OSError as erro:
        dizer("não consegui anotar a publicação em %s (%s)" % (PUBLICACOES, " ".join(str(erro).split())[:200]))


def publicar(copia, comandos):
    """27/12 (f): o ALERTA da publicação imediata também vai para `publicacao.md`, que o ATLAS lê ao abrir a conversa (antes ia só ao agente);
    a publicação que vai ao ar tira o ALERTA velho."""
    try:
        publicada = publicar_e_conferir(copia, comandos)
    except Exception as erro:
        anotar_a_publicacao("ALERTA: a publicação do commit %s quebrou (a mudança já entrou): %s: %s." % (
            commit_da_publicacao()[:10], type(erro).__name__, " ".join(str(erro).split())[:200]))
        raise
    if publicada is False:
        anotar_a_publicacao(None)


def anotar_a_publicacao(alerta):
    caminho = os.path.join(RAIZ, RESULTADO_DA_PUBLICACAO)
    try:
        if alerta:
            os.makedirs(os.path.dirname(caminho), exist_ok=True)
            with open(caminho, "w", encoding="utf-8") as arquivo:
                arquivo.write("%s\n\n(%s)\n" % (alerta, datetime.datetime.now().strftime("%Y-%m-%d %H:%M")))
        elif os.path.isfile(caminho):
            with open(caminho, encoding="utf-8", errors="replace") as arquivo:
                velho = arquivo.read().startswith("ALERTA")
            if velho:
                os.remove(caminho)
    except OSError as erro:  # o aviso que não se grava não esconde o veredito: o agente o recebe de qualquer jeito
        dizer("não consegui anotar a publicação em %s (%s)" % (RESULTADO_DA_PUBLICACAO, " ".join(str(erro).split())[:200]))


def publicar_e_conferir(copia, comandos):
    """5 do contrato: publica no ambiente do dono, pela caixa e com a credencial do cofre, só o que a montagem gera, e roda ali o
    teste do fluxo principal (mesmo se a publicação falhou: ele diz como está o publicado). A mudança já entrou: uma falha
    aqui é ALERTA, não volta atrás."""
    if not comandos.get("publicar"):
        return
    if ENSAIO:
        dizer("ensaio: não publica nem roda o fluxo principal no publicado")
        return
    for fora in (".delta-11", ".claude", ".git", ".rascunho"):
        shutil.rmtree(os.path.join(copia, fora), ignore_errors=True)
    for nome in os.listdir(copia):
        if SEGREDOS.o_que_e(nome, padrao=SEGREDOS.e_ambiente, nomes_verdadeiros=True).resposta != SEGREDOS.LIVRE:
            os.remove(os.path.join(copia, nome))
    hospedagem = hospedagem_do_publicar(comandos["publicar"])
    conferir_o_publicar(comandos["publicar"])
    env = ambiente_do_publicar(comandos)
    valores = [v for v in set(cofre().values()) | set(env.values()) - {os.environ.get(k) for k in SISTEMA_DO_PUBLICAR} if v and len(v) >= 4]
    chaves = {k: v for k, v in env.items() if k not in SISTEMA_DO_PUBLICAR}
    if comandos.get("publicado") is not None:
        envio = pasta_de_envio(copia, comandos)
    else:  # sem `publicado:`: a cópia inteira, sem o que nunca vai ao ar
        envio = tempfile.mkdtemp(prefix="delta11-envio-")
        os.chmod(envio, 0o700)
        _copiar_sem_o_que_fica_fora(copia, envio)
        for de_onde in (os.path.join(RAIZ, ".vercel", "project.json"), os.path.join(copia, ".vercel", "project.json")):
            if os.path.isfile(de_onde):  # a ligação da Vercel, como na pasta de envio com `publicado:` (só ela; nunca `.vercel/.env*`)
                os.makedirs(os.path.join(envio, ".vercel"), exist_ok=True)
                shutil.copy2(de_onde, os.path.join(envio, ".vercel", "project.json"))
                break
    try:
        problemas = problemas_da_pasta_de_envio(envio, hospedagem, sorted(SEGREDOS.valores_do_produto(RAIZ, sem_os_publicos=True)))  # o valor público (`VITE_URL`) vai ao ar de propósito
        if problemas:
            recusar("não publiquei: a pasta de envio tem problema: %s" % "; ".join(problemas[:4]), limite=900)
        antes = impressao_da_pasta(envio)
        dizer("publica no ambiente do dono, pela pasta de envio (só o site, as funções e a configuração da hospedagem): %s" % comandos["publicar"])
        codigo, saida = _rodar_o_publicar(envio, comandos["publicar"], env, valores, copia)
        depois = impressao_da_pasta(envio)
        if depois != antes:
            achadas = []
            for nome, valor in chaves.items():
                formas = SEGREDOS.procurados_de([valor])
                for relativo in depois:
                    try:
                        with open(os.path.join(envio, relativo), "rb") as arquivo:
                            dados = arquivo.read().decode("utf-8", "replace")
                    except OSError:
                        continue
                    if any(f in dados for f in formas):
                        achadas.append(nome)
                        break
            mudados = sorted(r for r in set(antes) | set(depois) if antes.get(r) != depois.get(r))
            if achadas:
                alerta = ("ALERTA: o publicar mudou a pasta de envio (%s) e escreveu a chave %s num arquivo que foi ao ar: revogue e faça a troca dessa "
                          "chave no serviço (a velha conta como vazada) e ponha a nova no cofre; o commit %s já entrou" % (
                              ", ".join(mudados[:4]), ", ".join(sorted(set(achadas))), commit_da_publicacao()[:10]))
                dizer(alerta)
                anotar_a_publicacao(alerta + ".")
                return True
            dizer("o publicar mudou a pasta de envio (%s), sem chave nos arquivos" % ", ".join(mudados[:4]))
        if codigo != 0:
            dizer("ALERTA: a publicação falhou (a mudança já entrou): " + ultima_linha(saida))
            anotar_a_publicacao("ALERTA: a publicação do commit %s falhou (a mudança já entrou): %s." % (commit_da_publicacao()[:10], ultima_linha(saida).rstrip(" .")))
        else:
            _anotar_a_publicacao_boa(hospedagem, saida, antes)
    finally:
        shutil.rmtree(envio, ignore_errors=True)
    if comandos.get("fluxo-principal"):
        codigo_do_fluxo, saida = na_caixa(copia, comandos["fluxo-principal"], ambiente_do_produto(com_cofre=True))
        dizer("fluxo principal: passou" if codigo_do_fluxo == 0 else "ALERTA: o teste do fluxo principal falhou no publicado: " + ultima_linha(saida))
    return codigo != 0


# ---------------------------------------------------------------- a publicação espera o GitHub aprovar (opção C, 04/12/2026)
# Com a automação do repositório ligada (o commit tem .github/workflows/esteira.yml e o remoto é o GitHub), a entrega grava, envia e devolve na hora;
# quem espera o teste do GitHub é o publicador, um processo à parte (o terminal do agente desiste de um comando em até 10 minutos, e a fila de entregas
# não pode ficar parada). Aprovou: publica a mesma montagem que foi testada aqui. Reprovou: roda o teste de novo uma vez (falha da máquina do GitHub
# ou defeito?); reprovou de novo: não publica agora, e o ponto que falhou (o sistema e o passo) volta ao time, que corrige e entrega de novo; a
# próxima entrega aprovada testa nos sistemas outra vez e publica tudo junto.
# Na rodada `publicacao_rodadas_max` seguida
# sem passar, o dono é avisado. Sem relógio próprio: o limite é o do próprio teste (timeout-minutes do fluxo).
FLUXO_DO_GITHUB = ".github/workflows/esteira.yml"
LIBERADO_SEM_GITHUB = ".delta-11/publicar-sem-github.md"  # só o ATLAS escreve, quando o dono insiste em publicar sem o teste do GitHub
PUBLICACOES_ESPERANDO = ".delta-11/esteira/publicar"
RESULTADO_DA_PUBLICACAO = ".delta-11/esteira/publicacao.md"
ULTIMA_PUBLICADA = ".delta-11/esteira/publicado"
RODADAS_REPROVADAS = ".delta-11/esteira/rodadas-reprovadas"  # quantas rodadas seguidas o teste do GitHub reprovou; zera quando publica
APARECER_MAX = float(os.environ.get("DELTA11_PULSO_APARECER_MAX") or 180)  # segundos para o teste do GitHub aparecer depois do envio (aparece em segundos,
# seja qual for o tamanho do código); as duas variáveis só encurtam a espera no pulso, com o `gh` de mentira
INTERVALO_DO_GITHUB = float(os.environ.get("DELTA11_PULSO_INTERVALO_DO_GITHUB") or 20)
FILA_DO_GITHUB_MAX = 24 * 3600  # rede de segurança: o GitHub mesmo desiste de uma rodada que espera na fila mais de um dia


def gh(*args):
    feito = subprocess.run(["gh", *args], cwd=RAIZ, env=SEM_GIT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return feito.returncode, feito.stdout or ""


def falta_para_o_github(commit):
    """O que falta para o GitHub conferir este commit ('' quando nada falta). Sem a conferência, a publicação espera (decisão de 05/12),
    a não ser que o dono tenha liberado publicar sem ela (LIBERADO_SEM_GITHUB); com tudo no lugar, a conferência volta sozinha."""
    if "github.com" not in (remoto() or ""):
        return ("o produto não está ligado ao GitHub (sem conta, o ATLAS pede ao dono que crie uma, grátis, e faça o login com `gh auth login`; "
                "depois o BACK liga o remoto)")
    if git("cat-file", "-e", "%s:%s" % (commit, FLUXO_DO_GITHUB))[0] != 0:
        return "falta o teste do GitHub, %s (o BACK copia .delta-11/motor/modelos/esteira-automacao.yml)" % FLUXO_DO_GITHUB
    if not shutil.which("gh") or gh("auth", "status")[0] != 0:
        return "falta o login do GitHub neste computador (o dono roda `gh auth login`)"
    return ""


def liberado_sem_github():
    return os.path.isfile(os.path.join(RAIZ, LIBERADO_SEM_GITHUB))


def conferir_o_fluxo_do_github(copia):
    """O teste do GitHub do produto escolhe as máquinas pela linha `sistemas:` (`sh esteira --maquinas`); o modelo antigo, de uma máquina
    só, testaria um programa de Windows numa máquina Linux."""
    caminho = os.path.join(copia, FLUXO_DO_GITHUB)
    if os.path.isfile(caminho) and "esteira --maquinas" not in open(caminho, encoding="utf-8", errors="replace").read():
        recusar("o teste do GitHub (%s) é do modelo antigo, de uma máquina só: o BACK copia de novo .delta-11/motor/modelos/esteira-automacao.yml, "
                "mantendo os passos das ferramentas do produto, e o entrega (o modelo novo testa numa máquina de cada sistema da linha `sistemas:`)" % FLUXO_DO_GITHUB)


def sistemas_que_reprovaram(rodada):
    """O ponto que falhou, para o time corrigir: cada sistema cuja máquina reprovou, com os passos que falharam nela."""
    codigo, saida = gh("run", "view", rodada, "--json", "jobs")
    trabalhos = (json.loads(saida) if codigo == 0 and saida.strip().startswith("{") else {}).get("jobs") or []
    nomes = {"ubuntu": "Linux", "macos": "Mac", "windows": "Windows"}
    pontos = {}
    for trabalho in trabalhos:
        if trabalho.get("conclusion") in ("success", "skipped", None):
            continue
        for chave, nome in nomes.items():
            if chave in (trabalho.get("name") or "").lower():
                passos = [s.get("name") for s in trabalho.get("steps") or [] if s.get("conclusion") == "failure" and s.get("name")]
                pontos[nome] = nome + (" (no passo %s)" % ", ".join("\"%s\"" % p for p in passos) if passos else "")
    return [pontos[n] for n in sorted(pontos)]


# O texto que o GitHub põe no trabalho que ele nem começou por causa da conta (visto em 14/12/2026): o pagamento falhou ou o limite de gastos acabou.
SINAIS_DE_COBRANCA = ("recent account payments have failed", "spending limit", "billing & plans")


def travado_pela_cobranca(rodada):
    """O GitHub reprovou sem rodar nada porque a conta tem pagamento pendente ou o limite de gastos acabou: nenhum código está errado, e rodar
    de novo não adianta. Lê o aviso que o GitHub deixa em cada máquina que falhou."""
    codigo, saida = gh("run", "view", rodada, "--json", "jobs")
    trabalhos = (json.loads(saida) if codigo == 0 and saida.strip().startswith("{") else {}).get("jobs") or []
    for trabalho in trabalhos:
        if trabalho.get("conclusion") in ("success", "skipped", None) or not trabalho.get("databaseId"):
            continue
        codigo, saida = gh("api", "repos/{owner}/{repo}/check-runs/%s/annotations" % trabalho["databaseId"])
        avisos = json.loads(saida) if codigo == 0 and saida.strip().startswith("[") else []
        if any(sinal in (aviso.get("message") or "").lower() for aviso in avisos for sinal in SINAIS_DE_COBRANCA):
            return True
    return False


def publicacao_rodadas_max():
    """`publicacao_rodadas_max` (valores.md, pelo mapa da trava): na rodada seguida que chega a ele sem passar, o dono é avisado."""
    caminho = os.path.join(RAIZ, MAPA)
    return int(json.load(open(caminho, encoding="utf-8")).get("publicacao_rodadas_max", 3)) if os.path.isfile(caminho) else 3


def rodadas_reprovadas(somar=False, zerar=False):
    caminho = os.path.join(RAIZ, RODADAS_REPROVADAS)
    try:
        feitas = int(open(caminho, encoding="utf-8").read().strip() or 0)
    except (OSError, ValueError):
        feitas = 0
    feitas = 0 if zerar else feitas + (1 if somar else 0)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write("%d\n" % feitas)
    return feitas


def soltar(argumentos):
    """Um processo à parte, que continua depois que esta esteira termina e o terminal do agente fecha."""
    opcoes = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "cwd": RAIZ, "env": SEM_GIT, "close_fds": True}
    if os.name == "nt":
        opcoes["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        opcoes["start_new_session"] = True
    subprocess.Popen([sys.executable, "-I", "-B", *argumentos], **opcoes)


def deixar_a_publicacao_esperando(copia, comandos, commit):
    """A montagem testada sai da pasta desta rodada (que se apaga no fim) e fica esperando; o publicador nasce com o programa desta esteira."""
    # o nome leva o produto: dois produtos deste computador podem chegar ao mesmo commit (mesmo conteúdo, mesmo segundo)
    guardada = os.path.join(TEMPORARIO, "delta11-publicar-%s-%s" % (hashlib.sha256(RAIZ.encode("utf-8")).hexdigest()[:8], commit[:12]))
    shutil.rmtree(guardada, ignore_errors=True)
    os.makedirs(guardada)
    shutil.move(copia, os.path.join(guardada, "copia"))
    programa = os.path.join(guardada, "esteira.py")
    with open(programa, "wb") as arquivo:
        arquivo.write(PROGRAMA_DESTA_ESTEIRA)
    os.makedirs(os.path.join(RAIZ, PUBLICACOES_ESPERANDO), exist_ok=True)
    with open(os.path.join(RAIZ, PUBLICACOES_ESPERANDO, commit + ".json"), "w", encoding="utf-8") as arquivo:
        json.dump({"commit": commit, "pasta": guardada, "comandos": comandos, "desde": datetime.datetime.now().isoformat(timespec="seconds")}, arquivo, ensure_ascii=False)
    soltar([programa, "--publicar-depois", commit])
    dizer("a publicação espera o teste do GitHub aprovar o commit %s e sai sozinha; o resultado fica em %s" % (commit[:10], RESULTADO_DA_PUBLICACAO))


def contar_o_resultado(texto):
    os.makedirs(os.path.dirname(os.path.join(RAIZ, RESULTADO_DA_PUBLICACAO)), exist_ok=True)
    with open(os.path.join(RAIZ, RESULTADO_DA_PUBLICACAO), "w", encoding="utf-8") as arquivo:
        arquivo.write("%s\n\n(%s)\n" % (texto, datetime.datetime.now().strftime("%Y-%m-%d %H:%M")))
    dizer(texto)


def esperar_o_github(commit):
    """('aprovou' | 'reprovou' (duas vezes) | 'cobranca' | 'nao-comecou' | 'sem-resposta', a rodada)."""
    inicio, rodada, de_novo = time.time(), None, False
    while True:
        if rodada is None:
            codigo, saida = gh("run", "list", "--commit", commit, "--workflow", os.path.basename(FLUXO_DO_GITHUB), "--json", "databaseId", "--limit", "1")
            achadas = json.loads(saida) if codigo == 0 and saida.strip().startswith("[") else []
            if achadas:
                rodada = str(achadas[0]["databaseId"])
            elif time.time() - inicio > APARECER_MAX:
                return "nao-comecou", None
        if rodada is not None:
            # Pela API, e não por `gh run view --json attempt`: um `gh` antigo não conhece o campo `attempt` e responde erro a cada pergunta,
            # e a espera ficaria cega até o fim (aconteceu na publicação do Delta-11 em 05/12). `{owner}/{repo}` o `gh` tira do remoto da pasta.
            codigo, saida = gh("api", "repos/{owner}/{repo}/actions/runs/%s" % rodada)
            estado = json.loads(saida) if codigo == 0 and saida.strip().startswith("{") else {}
            if estado.get("status") == "completed" and (not de_novo or estado.get("run_attempt", 1) >= 2):
                if estado.get("conclusion") == "success":
                    return "aprovou", rodada
                if de_novo:
                    return "reprovou", rodada
                if travado_pela_cobranca(rodada):
                    return "cobranca", rodada  # rodar de novo não adianta: o GitHub nem começa enquanto a conta não for resolvida
                gh("run", "rerun", rodada, "--failed")
                de_novo = True
        if time.time() - inicio > FILA_DO_GITHUB_MAX:
            return "sem-resposta", rodada
        time.sleep(INTERVALO_DO_GITHUB)


def ja_tem_uma_mais_nova(commit):
    """Só o mais novo publica: um commit que veio depois deste já espera a vez dele, ou já foi publicado."""
    pasta = os.path.join(RAIZ, PUBLICACOES_ESPERANDO)
    for arquivo in os.listdir(pasta) if os.path.isdir(pasta) else []:
        outro = arquivo[:-5]
        if arquivo.endswith(".json") and outro != commit and git("merge-base", "--is-ancestor", commit, outro)[0] == 0:
            return True
    try:
        publicado = open(os.path.join(RAIZ, ULTIMA_PUBLICADA), encoding="utf-8").read().strip()
    except OSError:
        return False
    return bool(publicado) and publicado != commit and git("merge-base", "--is-ancestor", commit, publicado)[0] == 0


def comando_publicar_depois(commit):
    sinal = os.path.join(RAIZ, PUBLICACOES_ESPERANDO, commit + ".json")
    try:
        pedido = json.load(open(sinal, encoding="utf-8"))
    except (OSError, ValueError):
        recusar("não achei o pedido de publicação do commit %s" % commit[:10])
    global COMMIT_PUBLICANDO
    COMMIT_PUBLICANDO = commit
    try:
        veredito, rodada = esperar_o_github(commit)
        if veredito == "aprovou" and ja_tem_uma_mais_nova(commit):
            contar_o_resultado("O GitHub aprovou o commit %s, mas um mais novo já veio depois: quem publica é o dele." % commit[:10])
        elif veredito == "aprovou":
            pasta_do_git = git("rev-parse", "--git-common-dir")[1].strip()
            with open(os.path.join(RAIZ, pasta_do_git, "delta-11-publicacao.lock"), "w", encoding="utf-8") as trava:
                travar_esperando(trava)  # uma publicação por vez
                if ja_tem_uma_mais_nova(commit):
                    contar_o_resultado("O GitHub aprovou o commit %s, mas um mais novo já foi publicado." % commit[:10])
                else:
                    publicar(os.path.join(pedido["pasta"], "copia"), pedido["comandos"])
                    with open(os.path.join(RAIZ, ULTIMA_PUBLICADA), "w", encoding="utf-8") as arquivo:
                        arquivo.write(commit + "\n")
                    rodadas_reprovadas(zerar=True)
                    contar_o_resultado("Publicado: o GitHub aprovou o commit %s, e a mesma montagem testada aqui foi ao ar." % commit[:10])
        elif veredito == "reprovou":
            quebrados = sistemas_que_reprovaram(rodada)
            feitas, maximo = rodadas_reprovadas(somar=True), publicacao_rodadas_max()
            ponto = ("ALERTA: não publiquei o commit %s: o teste do GitHub reprovou duas vezes%s (rodou de novo uma vez, para separar falha da máquina "
                     "do GitHub de defeito); rodada %d de %d sem passar." % (commit[:10], " no " + " e no ".join(quebrados) if quebrados else "", feitas, maximo))
            if feitas < maximo:
                contar_o_resultado(ponto + " Volta ao time: o construtor do que falhou corrige esse ponto e entrega pela esteira; a próxima entrega aprovada "
                                   "testa de novo nos sistemas e publica tudo junto. Sem chamar o dono. O que falhou, inteiro: `gh run view %s --log-failed`." % rodada)
            else:
                contar_o_resultado(ponto + " Avise o dono agora, em uma linha, com o ponto que falhou e o que o time já tentou; o time segue corrigindo. "
                                   "O que falhou, inteiro: `gh run view %s --log-failed`." % rodada)
        elif veredito == "cobranca":
            # Não soma rodada reprovada: nenhum código falhou, e o time não tem o que corrigir.
            contar_o_resultado("ALERTA: não publiquei o commit %s: o GitHub nem começou o teste porque a conta tem pagamento pendente ou o limite de "
                               "gastos acabou. Só o dono resolve: github.com → Settings → Billing and plans. O time não corrige nada; avise o dono agora, "
                               "em uma linha. Quando resolver, a próxima entrega publica tudo junto." % commit[:10])
        elif veredito == "nao-comecou":
            contar_o_resultado("ALERTA: não publiquei o commit %s: o GitHub não começou o teste em %d minutos (o arquivo do teste quebrado, o GitHub fora do ar "
                               "ou a cota de minutos do plano acabou). Quando resolver, a próxima entrega publica tudo junto." % (commit[:10], APARECER_MAX // 60))
        else:
            contar_o_resultado("ALERTA: não publiquei o commit %s: o teste do GitHub não terminou nem em um dia." % commit[:10])
    finally:
        shutil.rmtree(pedido["pasta"], ignore_errors=True)
        try:
            os.remove(sinal)
        except OSError:
            pass
    raise Pronto()


# ---------------------------------------------------------------- o que vai e o que não vai ao GitHub (Parte C, 05/12/2026)
# Antes de gravar, a esteira lê o conteúdo de cada arquivo entregue (a lista do .gitignore barra só pelo nome): um segredo, ou um comentário
# que fala da conversa e não do código, faz a entrega ser recusada, e nada sobe. Por programa, nunca por uma IA achando. A recusa diz o
# arquivo e a linha, nunca o segredo. O SHIELD libera um arquivo de propósito (um teste com chave falsa) com `Aval: <arquivo> <impressão>`.
FORMATOS_DE_SEGREDO = SEGREDOS.FORMATOS_DE_SEGREDO  # a lista mora no segredos.py (19/12): um lugar só
# Só frases que falam da conversa com a IA, nunca do produto (um app de conversa diz "na conversa" no próprio código). "o dono pediu" e
# "a dona pediu" só avisam: um app com donos diz isso no próprio assunto. "as requested" sozinho é inglês comum sobre o produto.
FRASES_DE_CONVERSA = ("conforme combinado", "como combinado", "conforme conversado", "como conversamos", "como você pediu", "como voce pediu",
                      "conforme você pediu", "nesta conversa", "as discussed", "per our conversation", "as you asked", "per the user's request",
                      "the user asked me")
FRASES_DE_QUEM_PEDIU = ("o dono pediu", "a dona pediu")
EXTENSOES_DE_CODIGO = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".vue", ".svelte", ".swift", ".go", ".rs", ".java", ".kt", ".rb",
                       ".php", ".cs", ".c", ".h", ".cpp", ".css", ".scss", ".html", ".sh", ".sql", ".yml", ".yaml", ".toml"}
# Cada marca de comentário só vale na linguagem onde ela é comentário: `#` no JavaScript ou no HTML é texto.
COM_BARRAS = {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".vue", ".svelte", ".swift", ".go", ".rs", ".java", ".kt", ".cs", ".c", ".h", ".cpp",
              ".php", ".scss"}
COM_BLOCO_DE_BARRA = COM_BARRAS | {".css", ".sql"}
COM_BLOCO_DE_HTML = {".html", ".vue", ".svelte"}
COM_CERQUILHA = {".py", ".sh", ".rb", ".yml", ".yaml", ".toml", ".php"}
COM_DOIS_TRACOS = {".sql"}
# Código desligado num comentário (a linha que alguém comentou para não rodar): só avisa.
CODIGO_NO_COMENTARIO = re.compile(r"^\s*(?:(?:const|let|var)\s+[\w$]+\s*=|(?:if|for|while|switch)\s*\(.*\)\s*\{?\s*$|function\s+[\w$]+\s*\("
                                  r"|def\s+\w+\s*\(.*\)\s*:|import\s+.+\s+from\s+['\"]|from\s+[\w.]+\s+import\s|return\b.*;\s*$"
                                  r"|[\w$.]+\s*\(.*\)\s*;\s*$|[\w$.\[\]]+\s*=\s*.+;\s*$|[\w.]+\s*=\s*[\w.]+\(.*\)\s*$)")
AVISO_DE_QUEM_PEDIU = "comentário que fala de quem pediu (tire ou diga o que o código faz)"
AVISO_DE_CODIGO_DESLIGADO = "código desligado no comentário"
AVISO_DA_PASTA_PESSOAL = "caminho da pasta pessoal deste computador"
REPOSITORIO_PUBLICO = ".delta-11/esteira/repositorio-publico.md"
AVISOS_DA_ENTREGA = []  # [(arquivo, linha, o tipo)]: a entrega avisa e entra; o aviso vai ao quadro para o dono responder


def segredos_do_produto():
    """Os valores do cofre, do .env e de todo .env.* (8 caracteres ou mais): um deles escrito num arquivo é um segredo de verdade."""
    return SEGREDOS.valores_do_produto(RAIZ)


def achar_segredos(texto, valores=()):
    """[(linha, o tipo)] dos segredos no texto: os valores do produto e os formatos conhecidos. Nunca devolve o segredo."""
    return SEGREDOS.achar(texto, valores)


def pasta_pessoal_na_linha(linha, casa):
    """A linha cita a pasta pessoal `casa` deste computador? As duas barras, a barra dobrada de texto escapado, `/mnt/c/` e `/c/` valem como
    `C:/`; com letra de disco, sem diferença de maiúsculas. O nome termina ali: `/Users/ana` não é `/Users/anabela`."""
    def normal(texto):
        return re.sub(r"/{2,}", "/", texto.replace("\\", "/"))
    casa = normal(casa or "").rstrip("/")
    if len(casa) < 2:
        return False
    linha = normal(linha)
    if re.match(r"[A-Za-z]:/", casa):
        casa, linha = casa.lower(), linha.lower()
        linha = re.sub(r"(?<![\w.-])/mnt/([a-z])/", r"\1:/", linha)
        linha = re.sub(r"(?<![\w.:-])/([a-z])/", r"\1:/", linha)
        antes = r"(?<![a-z])"
    else:
        antes = r"(?<![\w.-])"
    return bool(re.search(antes + re.escape(casa) + r"(?=$|/|[\"'`\s])", linha))


def _comentarios_do_python(texto):
    """[(linha, texto, é docstring)] pelo `tokenize` (três aspas simples ou duplas; `#` dentro de texto não é comentário). None: não se lê."""
    import io
    import tokenize
    try:
        fichas = list(tokenize.generate_tokens(io.StringIO(texto).readline))
    except (tokenize.TokenError, SyntaxError):
        return None
    achados = []
    soltas = (tokenize.NL, tokenize.COMMENT)
    significativas = [f for f in fichas if f.type not in soltas]
    for i, ficha in enumerate(significativas):
        if ficha.type != tokenize.STRING:
            continue
        antes = significativas[i - 1].type if i else None
        depois = significativas[i + 1].type if i + 1 < len(significativas) else tokenize.ENDMARKER
        if antes in (None, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENCODING) and depois in (tokenize.NEWLINE, tokenize.ENDMARKER):
            for desvio, pedaco in enumerate(ficha.string.splitlines()):
                achados.append((ficha.start[0] + desvio, pedaco, True))
    achados += [(f.start[0], f.string[1:], False) for f in fichas if f.type == tokenize.COMMENT]
    return sorted(achados)


def comentarios_do_codigo(texto, extensao):
    """[(linha, o texto do comentário, é docstring)]. Fora do Python, uma leitura por letra: o texto entre aspas não é comentário, e o
    bloco `/* */` ou `<!-- -->` continua nas linhas seguintes."""
    if extensao == ".py":
        achados = _comentarios_do_python(texto)
        if achados is not None:
            return achados
    barras, bloco_de_barra, bloco_de_html = extensao in COM_BARRAS, extensao in COM_BLOCO_DE_BARRA, extensao in COM_BLOCO_DE_HTML
    cerquilha, tracos, com_aspas = extensao in COM_CERQUILHA, extensao in COM_DOIS_TRACOS, extensao != ".html"
    achados, fim_do_bloco = [], None
    for n, linha in enumerate(texto.splitlines(), 1):
        pedacos, aspa, i = [], None, 0
        while i < len(linha):
            if fim_do_bloco:
                fim = linha.find(fim_do_bloco, i)
                pedacos.append(linha[i:] if fim < 0 else linha[i:fim])
                if fim < 0:
                    break
                i, fim_do_bloco = fim + len(fim_do_bloco), None
                continue
            letra = linha[i]
            if aspa:
                i += 2 if letra == "\\" else 1
                if letra == aspa:
                    aspa = None
                continue
            if com_aspas and letra in "'\"`":
                aspa, i = letra, i + 1
            elif barras and linha.startswith("//", i) or tracos and linha.startswith("--", i):
                pedacos.append(linha[i + 2:])
                break
            elif cerquilha and letra == "#" and (i == 0 or linha[i - 1].isspace()):
                pedacos.append(linha[i + 1:])
                break
            elif bloco_de_barra and linha.startswith("/*", i):
                fim_do_bloco, i = "*/", i + 2
            elif bloco_de_html and linha.startswith("<!--", i):
                fim_do_bloco, i = "-->", i + 4
            else:
                i += 1
        if any(p.strip() for p in pedacos):
            achados.append((n, " ".join(pedacos), False))
    return achados


def conferir_o_que_sobe(nomes, arquivos, fonte, head, valores):
    """C1 e C2: segredo de certeza em qualquer arquivo entregue (recusa); comentário de conversa nas linhas novas do código (recusa). O que
    é suspeita (um valor numa variável de segredo, a pasta pessoal, código desligado, quem pediu) só avisa: AVISOS_DA_ENTREGA."""
    del AVISOS_DA_ENTREGA[:]
    com_aval = avais(nomes)
    liberacoes = SEGREDOS.ler_liberacoes(RAIZ)
    casa = os.path.expanduser("~")
    problemas = []
    for a in arquivos:
        caminho = os.path.join(fonte, a)
        if not os.path.isfile(caminho) or os.path.islink(caminho) or os.path.getsize(caminho) > 2000000:
            continue
        dados = open(caminho, "rb").read()
        if com_o_aval(com_aval, a, dados):
            continue
        if b"\0" in dados[:8000] and not SEGREDOS._jeito_utf16(dados):
            continue  # um arquivo que não é texto (uma imagem)
        texto = SEGREDOS._texto_de(dados)
        for linha, tipo in SEGREDOS.achar(texto, valores, arquivo=a, liberacoes=liberacoes)[:1]:
            problemas.append("%s, linha %d, tem %s: tire-o do arquivo (o ATLAS o põe no cofre; um teste com chave falsa de propósito passa com "
                             "`Aval: %s %s` na linha do SHIELD)" % (a, linha, tipo, a, impressao(dados)))
        antigo = conteudo_no(head, a)
        velho = set(SEGREDOS._texto_de(antigo).splitlines()) if antigo else set()
        linhas = texto.splitlines()
        avisos = {n: tipo for n, tipo in SEGREDOS.possiveis_segredos(texto, arquivo=a, liberacoes=liberacoes) if linhas[n - 1] not in velho}
        if os.path.splitext(a)[1].lower() in EXTENSOES_DE_CODIGO:
            achou_conversa = False
            for n, comentario, docstring in comentarios_do_codigo(texto, os.path.splitext(a)[1].lower()):
                if n - 1 < len(linhas) and linhas[n - 1] in velho:
                    continue
                minusculo = comentario.lower()
                frase = next((f for f in FRASES_DE_CONVERSA if f in minusculo), None)
                if frase and not achou_conversa:
                    problemas.append("%s, linha %d: o comentário fala da conversa (\"%s\"), não do código; diga o que o código faz" % (a, n, frase))
                    achou_conversa = True
                elif any(f in minusculo for f in FRASES_DE_QUEM_PEDIU):
                    avisos.setdefault(n, AVISO_DE_QUEM_PEDIU)
                elif pasta_pessoal_na_linha(comentario, casa):
                    avisos.setdefault(n, AVISO_DA_PASTA_PESSOAL)
                elif not docstring and CODIGO_NO_COMENTARIO.match(comentario):
                    avisos.setdefault(n, AVISO_DE_CODIGO_DESLIGADO)
        AVISOS_DA_ENTREGA.extend((a, n, tipo) for n, tipo in sorted(avisos.items()))
    if problemas:
        recusar("o que subiria ao GitHub não pode subir: " + "; ".join(problemas[:3]))


def quadro_dos_avisos(arvore):
    """O avisos.md do quadro cujo Inspetor aprovou esta versão; senão o da primeira camada aberta; senão o de .delta-11/quadro/."""
    quadro = os.path.join(RAIZ, ".delta-11/quadro")
    for aprovacao in sorted(str(c) for c in Path(quadro).glob("*/linhas/inspetor-*.md")):
        try:
            texto = open(aprovacao, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if re.search(r"vers[ãa]o aprovada\s*:.*/" + re.escape(arvore), texto, re.IGNORECASE):
            return os.path.join(os.path.dirname(os.path.dirname(aprovacao)), "avisos.md")
    abertas = camadas_abertas()
    return os.path.join(quadro, abertas[0], "avisos.md") if abertas else os.path.join(quadro, "avisos.md")


def registrar_avisos(arvore):
    """Cada aviso da entrega na saída (arquivo, linha e tipo, nunca o valor) e no avisos.md do quadro, onde o Inspetor responde com
    `Aval: <arquivo>, linha <n> — <por quê>` ou tirando a linha do código. Nenhum aviso recusa."""
    if not AVISOS_DA_ENTREGA:
        return
    caminho = quadro_dos_avisos(arvore)
    existente = open(caminho, encoding="utf-8", errors="replace").read() if os.path.isfile(caminho) else ""
    novas = []
    for a, n, tipo in AVISOS_DA_ENTREGA:
        dizer("Aviso: %s, linha %d: %s. A entrega entrou; o dono decide se tira, muda ou mantém" % (a, n, tipo))
        linha = "- %s, linha %d: %s" % (a, n, tipo)
        if linha not in existente.splitlines() and linha not in novas:
            novas.append(linha)
    if novas:
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        cabeca = "" if existente else ("# Avisos da entrega\n\nNenhum aviso recusa. Para manter o trecho de propósito: `Aval: <arquivo>, linha <n> — <por quê>`;"
                                       " para tirar, mude o código.\n\n")
        with open(caminho, "a", encoding="utf-8") as arquivo:
            arquivo.write(cabeca + ("" if not existente or existente.endswith("\n") else "\n") + "\n".join(novas) + "\n")


def conferir_se_ficou_publico():
    """C3: o repositório do produto ficou público? As anotações dos agentes (.delta-11/) ficam visíveis: a esteira avisa o ATLAS uma vez."""
    aviso = os.path.join(RAIZ, REPOSITORIO_PUBLICO)
    if ENSAIO or "github.com" not in (remoto() or "") or not shutil.which("gh"):
        return
    codigo, saida = gh("repo", "view", "--json", "visibility")
    visibilidade = (json.loads(saida) if codigo == 0 and saida.strip().startswith("{") else {}).get("visibility", "")
    if visibilidade.upper() == "PUBLIC":
        if not os.path.isfile(aviso):
            os.makedirs(os.path.dirname(aviso), exist_ok=True)
            with open(aviso, "w", encoding="utf-8") as arquivo:
                arquivo.write("O repositório do produto no GitHub está público: as anotações dos agentes (.delta-11/) ficam visíveis a qualquer pessoa. "
                              "(%s)\n" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
            dizer("Aviso: o repositório do produto no GitHub está público; o ATLAS conta ao dono o que fica visível")
    elif visibilidade and os.path.isfile(aviso):
        os.remove(aviso)


# ---------------------------------------------------------------- o git: remoto, commit, índice
def ramo():
    codigo, nome = git("symbolic-ref", "-q", "HEAD")  # 27/12: o `--short` dava `heads/main` quando há uma marca (tag) `main`
    if codigo != 0 or not nome.strip().startswith("refs/heads/"):
        recusar("a pasta não está em nenhum ramo (a esteira roda na pasta principal do produto)")
    return nome.strip()[len("refs/heads/"):]


def head_atual():
    codigo, sha = git("rev-parse", "-q", "--verify", "HEAD")
    if codigo != 0 or not sha.strip():
        recusar("o repositório não tem commit: instale o Delta-11 (o instalador faz o primeiro)")
    return sha.strip()


def remoto():
    codigo, url = git("remote", "get-url", "origin")
    return url.strip() if codigo == 0 and url.strip() else None


def trazer_remoto():
    """2 do contrato: avanço simples entra; o que só existe aqui mexendo só em .delta-11/ é juntado por cima (git merge-tree);
    código dos dois lados, choque, ou arquivo do remoto pela metade na pasta: RECUSOU, com aviso ao ARQUITETO."""
    if not remoto():
        return
    if ENSAIO:  # a issue #15 (17/12): o ensaio é só daqui; ele não envia nem publica, e também não consulta o remoto (sem rede, ou sem querer tocá-lo)
        dizer("ensaio: não consulta o remoto (só o que está aqui)")
        return
    if rodar(["git", "fetch", "-q", "origin"], env=com_credencial(), tempo=TEMPO_DO_REMOTO)[0] != 0:
        dizer("sem acesso ao remoto agora; sigo sem trazê-lo")
        return
    r = ramo()
    codigo, de_la = git("rev-parse", "-q", "--verify", "refs/remotes/origin/" + r)
    if codigo != 0:
        return
    de_la, head = de_la.strip(), head_atual()
    if git("merge-base", "--is-ancestor", de_la, head)[0] == 0:
        return  # nada novo lá
    if git("merge-base", "--is-ancestor", head, de_la)[0] == 0:
        junto = de_la
        dizer("traz o remoto (avanço simples)")
    else:
        base = git("merge-base", head, de_la)[1].strip()
        daqui = [a for a in git("diff", "--name-only", "--no-renames", "-z", base, head)[1].split("\0") if a]
        if any(not a.startswith(".delta-11/") for a in daqui):
            recusar("código dos dois lados (aqui e no remoto) para juntar: avise o ARQUITETO")
        codigo, arvore = git("merge-tree", "--write-tree", head, de_la)
        if codigo != 0:
            recusar("choque ao juntar o remoto (o mesmo arquivo dos dois lados): avise o ARQUITETO")
        codigo, junto = git("commit-tree", arvore.split()[0], "-p", head, "-p", de_la, "-m", "junção com o remoto", env=identidade())
        if codigo != 0:
            recusar("não consegui juntar o remoto")
        junto = junto.strip()
        dizer("traz o remoto e junta por cima o registro daqui (.delta-11/)")
    mudados = [a for a in git("diff", "--name-only", "--no-renames", "-z", head, junto)[1].split("\0") if a]
    if mudados and git("status", "--porcelain", "-z", "--", *mudados)[1].strip("\0"):
        recusar("o remoto muda um arquivo que está pela metade na pasta: avise o ARQUITETO")
    if git("update-ref", "refs/heads/" + r, junto, head)[0] != 0:
        recusar("outra mudança entrou enquanto o remoto era trazido; entregue de novo")
    acertar_pasta(junto, mudados)


def acertar_pasta(commit, arquivos):
    """Põe na pasta e no índice os arquivos como estão no commit (os que ele apagou, apaga)."""
    if not arquivos:
        return
    existem = {a for a in git("ls-tree", "-r", "-z", "--name-only", commit, "--", *arquivos)[1].split("\0") if a}
    if existem:
        git("checkout", "-q", commit, "--", *sorted(existem))
    for a in set(arquivos) - existem:
        caminho = os.path.join(RAIZ, a)
        if os.path.lexists(caminho) and not os.path.isdir(caminho):
            os.remove(caminho)
    git("reset", "-q", "--", *arquivos)


# ---------------------------------------------------------------- o repositório que ficou público (28/12, seção 6 do plano)
# Antes de cada envio ao origin de rede, a esteira pergunta ao endereço SEM login (nem o ajudante de senha do computador, nem o do gh) se ele
# responde: quem responde a qualquer um é público, e nada vai. Vale para GitHub, GitLab, Bitbucket e qualquer outro, sem o gh.
PEDIU_LOGIN = re.compile(r"could not read Username|terminal prompts disabled|Authentication failed|\b401\b|\b403\b|could not read Password", re.IGNORECASE)


def forma_de_rede(url):
    """(máquina, caminho sem .git) de um endereço de rede (https, `ssh://`, `git@máquina:caminho`; o apelido do ssh vira a máquina de
    verdade por `ssh -G`), ou None para uma pasta deste computador."""
    url = (url or "").strip()
    achado = re.match(r"^https?://(?:[^/@]+@)?([^/:]+)(?::\d+)?/(.+?)(?:\.git)?/?$", url)
    if achado:
        return achado.group(1).lower(), achado.group(2)
    achado = (re.match(r"^ssh://(?:[^@/]+@)?([^/:]+)(?::\d+)?/(.+?)(?:\.git)?/?$", url)
              or re.match(r"^(?:[^@/:]+@)?([^/:\\]{2,}):(?!/)(.+?)(?:\.git)?/?$", url))
    if not achado or re.match(r"^[A-Za-z]:[\\/]", url) or os.path.exists(url):
        return None
    maquina = achado.group(1).lower()
    if shutil.which("ssh"):
        try:
            visto = subprocess.run(["ssh", "-G", maquina], capture_output=True, text=True, timeout=20, env=SEM_GIT)
            dita = re.search(r"^hostname\s+(\S+)", visto.stdout or "", re.M)
            if dita:
                maquina = dita.group(1).lower()
        except (OSError, subprocess.SubprocessError):
            pass
    return maquina, achado.group(2)


def visibilidade_sem_login(url):
    """"publico" (respondeu sem login), "privado" (pediu login) ou "" (não respondeu, ou é pasta deste computador)."""
    forma = forma_de_rede(url)
    if forma is None:
        return ""
    env = {k: v for k, v in SEM_GIT.items() if k not in ("GIT_ASKPASS", "SSH_ASKPASS", "GIT_CONFIG_COUNT")}
    env["GIT_TERMINAL_PROMPT"] = "0"
    codigo, saida = rodar(["git", "-c", "credential.helper=", "-c", "core.askPass=", "ls-remote", "https://%s/%s" % forma, "HEAD"],
                          env=env, tempo=TEMPO_DO_REMOTO)
    if codigo == 0:
        return "publico"
    return "privado" if PEDIU_LOGIN.search(saida) else ""


FRASE_DO_PUBLICO = ("o repositório do produto (%s) está público: qualquer pessoa lê o código e as anotações dos agentes. Nada foi enviado. "
                    "Volte-o a privado e entregue de novo; ou, para mostrar o código ao mundo, use a cópia limpa: o BACK põe em %s a linha "
                    "`repositorio-publico: <endereço de outro repositório>`, que recebe só o código, sem .delta-11/ nem o histórico")


# ---------------------------------------------------------------- a cópia limpa (28/12, seção 6): o repositório público de propósito
FORA_DA_COPIA_LIMPA = (".delta-11/", ".claude/", ".codex/", "CLAUDE.md", "AGENTS.md", "esteira", COMANDOS)


def atualizar_copia_limpa(novo):
    """A cada entrega que entra: um commit novo no `main` do `repositorio-publico:`, filho só do commit anterior da própria cópia, com a
    árvore de agora menos o que é do Delta-11. Depois, os avisos sem resposta, para o ATLAS perguntar ao dono. Nunca recusa."""
    if ENSAIO:
        return
    codigo, texto = git("show", "%s:%s" % (novo, COMANDOS))
    url = ler_comandos(texto, tolerante=True).get("repositorio-publico", "") if codigo == 0 else ""
    if not url:
        return
    falha = _enviar_a_copia_limpa(novo, url)
    if falha:
        dizer("ALERTA: a cópia limpa (%s) não foi atualizada: %s. A entrega entrou aqui; a próxima entrega tenta de novo" % (url, falha))
    pendentes = SEGREDOS.avisos_sem_resposta(RAIZ)
    for a, n, tipo in pendentes:
        dizer("Aviso sem resposta: %s, linha %d: %s. O ATLAS pergunta ao dono se tira, muda ou mantém" % (a, n, tipo))
    SEGREDOS.gravar_avisos_sem_resposta(RAIZ, pendentes)


def _enviar_a_copia_limpa(novo, url):
    """Devolve o motivo da falha, ou ""."""
    env = dict(SEM_GIT, GIT_INDEX_FILE=os.path.join(RODADA, "indice-da-copia-limpa"))
    if git("read-tree", novo, env=env)[0] != 0:
        return "não consegui ler o commit"
    git("rm", "--cached", "-r", "-q", "-f", "--ignore-unmatch", "--", *[f.rstrip("/") for f in FORA_DA_COPIA_LIMPA], env=env)
    codigo, arvore = git("write-tree", env=env)
    with contextlib.suppress(OSError):
        os.remove(env["GIT_INDEX_FILE"])
    if codigo != 0:
        return "não consegui montar a árvore da cópia"
    arvore = arvore.strip()
    codigo, saida = rodar(["git", "ls-remote", url, "refs/heads/main"], env=com_credencial(), tempo=TEMPO_DO_REMOTO)
    if codigo != 0:
        return "ela não responde (%s)" % ultima_linha(saida)
    pai = (saida.split() or [""])[0] if re.match(r"^[0-9a-f]{40,64}\s", saida) else ""
    if pai and git("cat-file", "-e", pai + "^{commit}")[0] != 0:
        if rodar(["git", "fetch", "-q", url, "refs/heads/main"], env=com_credencial(), tempo=TEMPO_DO_REMOTO)[0] != 0:
            return "não consegui trazer o main dela"
    if pai and git("rev-parse", pai + "^{tree}")[1].strip() == arvore:
        return ""
    feito = subprocess.run(["git", "commit-tree", arvore] + (["-p", pai] if pai else []) + ["-m", "cópia limpa de %s" % novo[:10]],
                           cwd=RAIZ, env=identidade(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    commit = (feito.stdout or "").strip()
    if feito.returncode != 0 or not commit:
        return "não consegui gravar o commit da cópia"
    # Sem pai, a cópia inteira é conferida: um remoto de nome que não existe não esconde commit nenhum.
    try:
        achados = SEGREDOS.no_envio(RAIZ, commit, segredos_do_produto(), SEGREDOS.avais_de_todos_os_quadros(RAIZ),
                                    contra=pai or "--remotes=copia-limpa-sem-pai", env=SEM_GIT)
    except (OSError, ValueError, subprocess.SubprocessError) as erro:
        return "não consegui conferir o que iria (%s)" % erro
    if achados:
        return SEGREDOS.frase_do_envio(achados)
    if rodar(["git", "push", "-q", url, "%s:refs/heads/main" % commit], env=com_credencial(), tempo=TEMPO_DO_ENVIO)[0] != 0:
        return "o envio falhou (sem internet ou sem acesso)"
    return ""


TENTATIVAS_DE_ENVIO = (0, 5, 15)  # segundos antes de cada tentativa: como as equipes profissionais, o envio que falha é tentado de novo


def segredos_no_envio():
    """O que vai ao remoto e ele ainda não tem (no primeiro envio, o histórico inteiro), com um segredo dentro (19/12: até aqui só cada
    entrega era olhada; o que entrou no histórico por outro caminho subia sem ninguém olhar). Devolve a frase da recusa, ou ""."""
    try:
        achados = SEGREDOS.no_envio(RAIZ, ramo(), segredos_do_produto(), SEGREDOS.avais_de_todos_os_quadros(RAIZ), env=SEM_GIT)
    except (OSError, ValueError, subprocess.SubprocessError) as erro:
        return "nada foi enviado ao GitHub: não consegui conferir o que iria (%s)" % erro
    return SEGREDOS.frase_do_envio(achados) if achados else ""


def enviar():
    """Envia ao remoto. Devolve True (enviado), False (falhou em todas as tentativas, ou o que iria tem segredo) ou None (sem remoto, ou
    ensaio)."""
    if not remoto():
        return None
    if ENSAIO:
        dizer("ensaio: não envia ao remoto")
        return None
    if visibilidade_sem_login(remoto()) == "publico":
        dizer("ALERTA: " + FRASE_DO_PUBLICO % (remoto(), COMANDOS) + " (a mudança já entrou aqui)")
        return False
    segredo = segredos_no_envio()
    if segredo:
        dizer("ALERTA: " + segredo + " (a mudança já entrou aqui)")
        return False
    for espera in TENTATIVAS_DE_ENVIO:
        time.sleep(espera)
        if rodar(["git", "push", "-q", "origin", ramo()], env=com_credencial(), tempo=TEMPO_DO_ENVIO)[0] == 0:
            return True
    dizer("ALERTA: o envio ao remoto falhou %d vezes (sem internet ou sem acesso); a mudança já entrou aqui e vai no próximo envio" % len(TENTATIVAS_DE_ENVIO))
    return False


def arvore_com(head, arquivos, fonte):
    env = dict(SEM_GIT, GIT_INDEX_FILE=os.path.join(RODADA, "indice-do-commit"))
    if git("read-tree", head, env=env)[0] != 0:
        recusar("não consegui ler o último commit")
    for a in arquivos:
        origem = os.path.join(fonte, a)
        if os.path.islink(origem):
            feito = subprocess.run(["git", "hash-object", "-w", "--stdin"], input=os.readlink(origem).encode(), capture_output=True, cwd=RAIZ, env=SEM_GIT)
            sha, modo = feito.stdout.decode().strip(), "120000"
        elif os.path.isfile(origem):
            codigo, sha = git("hash-object", "-w", "--path", a, origem)
            sha, modo = sha.strip(), "100755" if os.access(origem, os.X_OK) else "100644"
        else:
            git("update-index", "--force-remove", "--", a, env=env)
            continue
        if not sha or git("update-index", "--add", "--cacheinfo", "%s,%s,%s" % (modo, sha, a), env=env)[0] != 0:
            recusar("não consegui pôr %s no commit" % a)
    codigo, arvore = git("write-tree", env=env)
    os.remove(env["GIT_INDEX_FILE"])
    if codigo != 0:
        recusar("não consegui escrever o commit")
    return arvore.strip()


ANOTACOES_DO_DELTA_11 = ".delta-11/"


def mudados(de, para):
    return {nome for nome in git("diff", "--name-only", "--no-renames", "-z", de, para)[1].split("\0") if nome}


def versao_aprovada_que_vale(versao):
    """A versão que o Inspetor aprovou e que vale para esta entrega: a exata, ou uma anterior quando, desde ela, só entraram
    anotações do Delta-11 (`.delta-11/`, como o registro) ou a atualização do motor, e a entrega muda os mesmos arquivos, com o mesmo conteúdo.
    O registro gravado não zera a revisão do código. None: nenhuma vale."""
    aprovadas = listados(REVISOR_DO_CODIGO, "versão aprovada", caminho_inteiro=True)
    if versao in aprovadas:
        return versao
    head, arvore = versao.split("/")
    entrega = mudados(head, arvore)
    for antiga in sorted(aprovadas):
        partes = antiga.split("/")
        if len(partes) != 2 or not all(re.fullmatch(r"[0-9a-f]{40,64}", parte) for parte in partes):
            continue
        base_antiga, arvore_antiga = partes
        if git("merge-base", "--is-ancestor", base_antiga, head)[0] != 0:
            continue
        # 12/12: a gravação da atualização do Delta-11 (o motor: `.claude/`, a `esteira`, as instruções) também não muda o código que ele viu;
        # antes, atualizar derrubava todas as aprovações, e o time teve de pedir a revisão de tudo de novo
        if any(not (nome.startswith(ANOTACOES_DO_DELTA_11) or do_motor(nome)) for nome in mudados(base_antiga, head)):
            continue
        if mudados(base_antiga, arvore_antiga) != entrega:
            continue
        if all(git("rev-parse", "-q", "--verify", "%s:%s" % (arvore_antiga, nome))[1].strip()
               == git("rev-parse", "-q", "--verify", "%s:%s" % (arvore, nome))[1].strip() for nome in entrega):
            return antiga
    return None


class TravaDoCommit:
    """Duas esteiras ao mesmo tempo: uma faz o commit por vez (o `git update-ref` com o antigo segura o resto)."""

    def __enter__(self):
        global NO_COMMIT
        pasta_do_git = git("rev-parse", "--git-common-dir")[1].strip()
        self.arquivo = open(os.path.join(RAIZ, pasta_do_git, "delta-11-esteira.lock"), "w", encoding="utf-8")
        SISTEMA.travar_arquivo(self.arquivo)
        NO_COMMIT = True

    def __exit__(self, *erro):
        global NO_COMMIT
        NO_COMMIT = False
        SISTEMA.destravar_arquivo(self.arquivo)
        self.arquivo.close()
        if SINAL_ADIADO is not None:
            raise Encerrada(SINAL_ADIADO)


def commitar(head, arvore, nomes, arquivos, fonte, copia=None, bateria=""):
    """5 do contrato: commit com a marca; avança o ramo só se ninguém entrou antes; põe na pasta e acerta o índice. None: outro entrou.
    `copia`: a entrega veio de uma cópia isolada, e o que entrou volta à pasta principal pela junção de três vias (a issue #16)."""
    resumo = ", ".join(arquivos[:3]) + (" e mais %d" % (len(arquivos) - 3) if len(arquivos) > 3 else "")
    with TravaDoCommit():
        if head_atual() != head:
            return None
        volta = plano_da_volta(head, arquivos, fonte, copia) if copia else {}
        versao = head + "/" + arvore
        aprovada = versao_aprovada_que_vale(versao)
        conferir_devolucoes(nomes, arquivos, aprovada or versao, versao, bateria)
        if not aprovada:
            pedido = pedir_revisao(nomes, arquivos, versao, bateria=bateria)
            guardar_a_entrega(pedido, versao, nomes, arquivos)
            raise AguardandoRevisao("falta a revisão do Inspetor desta versão. Pedido de revisão: %s (o CRONOS o entrega ao Inspetor). Versão para conferir: %s" % (pedido, versao))
        codigo, novo = git("commit-tree", arvore, "-p", head, "-m", "%s: %s\n\n%s" % (",".join(nomes), resumo, MARCA), env=identidade())
        if codigo != 0:
            recusar("não consegui fazer o commit")
        novo = novo.strip()
        do_ramo = "refs/heads/" + ramo()
        # 26/12: o comando pode gravar e mesmo assim devolver erro; quem diz se a entrega entrou é a história do ramo
        gravou, motivo = git_e_o_motivo("update-ref", do_ramo, novo, head)
        if gravou != 0 and git("merge-base", "--is-ancestor", novo, do_ramo)[0] != 0:
            if head_atual() == head:  # 27/12: ninguém entrou; só a gravação falhou
                recusar("não consegui gravar o commit no ramo (%s); nada entrou" % motivo)
            return None
        global ENTREGUE, ETAPA
        ENTREGUE, ETAPA = novo, "acertar a pasta principal com o que entrou"
        for guardada in guardadas_do_mesmo_pedido():  # entrou: a mesma entrega guardada sai da espera
            guardada.unlink(missing_ok=True)
        try:
            acertar_a_volta(volta, fonte)
        except Exception:  # 27/12 (a): a pasta ficou com a versão velha; a próxima entrega acerta ou recusa, nunca a desfaz calada
            anotar_a_pasta_velha(novo, volta, fonte)
            raise
        juntados = sorted(a for a, acao in volta.items() if acao != "copiar")
        if juntados:
            dizer("a pasta principal guardou o que tinha sem entregar em %s (junção de três vias com o que entrou)" % ", ".join(juntados))
        codigo, motivo = git_e_o_motivo("reset", "-q", "--", *arquivos)
        if codigo != 0:  # 27/12 (a): o índice preso ficava calado
            recusar("o índice do git não aceitou os arquivos entregues (%s)" % motivo)
    dizer("commit %s (%s)" % (novo[:10], MARCA))
    return novo


PASTA_VELHA = ".delta-11/esteira/pasta-velha.json"  # 27/12 (a): o que entrou e a pasta principal não aceitou escrever logo depois do commit


def o_que_a_volta_escreve(acao, origem):
    return ler_do_disco(origem) if acao == "copiar" else acao


def anotar_a_pasta_velha(commit, volta, fonte):
    """Guarda, de cada arquivo da volta que a pasta não recebeu, a versão de antes e a do commit (em base64; None: ausente)."""
    em_texto = lambda dados: None if dados is None else base64.b64encode(dados).decode()
    velhos = {}
    for a, acao in volta.items():
        alvo, origem = os.path.join(RAIZ, a), os.path.join(fonte, a)
        if acao == "manter" or os.path.islink(origem) or os.path.islink(alvo):
            continue
        agora, certo = ler_do_disco(alvo), o_que_a_volta_escreve(acao, origem)
        if agora != certo:
            velhos[a] = [em_texto(agora), em_texto(certo)]
    caminho = os.path.join(RAIZ, PASTA_VELHA)
    anotado, ilegivel = ler_a_pasta_velha()
    if ilegivel:  # 27/12 (a): o registro ilegível não se sobrescreve; vai para o lado, intacto, e a esteira avisa
        guardado = caminho + ".ilegivel"
        with contextlib.suppress(OSError):
            os.replace(caminho, guardado)
            dizer("ALERTA: %s estava ilegível (%s); guardei-o intacto em %s.ilegivel e comecei um registro novo" % (PASTA_VELHA, ilegivel, PASTA_VELHA))
    # 27/12 (a): acumula; o que já estava anotado e esta volta não tocou continua, cada um com o commit dele
    juntos = {a: v for a, v in anotado.items() if volta.get(a, "manter") == "manter"}
    juntos.update({a: v + [commit] for a, v in velhos.items()})
    if ilegivel and os.path.lexists(caminho):
        dizer("ALERTA: %s está ilegível (%s) e não saiu do lugar; não o sobrescrevi, então esta pasta velha (%s) não ficou anotada"
              % (PASTA_VELHA, ilegivel, ", ".join(sorted(velhos)) or "nada"))
        return
    with contextlib.suppress(OSError):
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as arquivo:
            json.dump({"commit": commit, "arquivos": juntos}, arquivo)


def ler_a_pasta_velha():
    """({arquivo: [velho, certo, commit]}, "") ou ({}, o que está errado) quando o registro não se lê; sem registro: ({}, "")."""
    caminho = os.path.join(RAIZ, PASTA_VELHA)
    if not os.path.isfile(caminho):
        return {}, ""
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            anotado = json.load(arquivo)
        arquivos = {}
        for a, linha in anotado["arquivos"].items():
            velho, certo = linha[0], linha[1]
            commit = linha[2] if len(linha) > 2 else anotado["commit"]
            for parte in (velho, certo):
                if parte is not None:
                    base64.b64decode(parte, validate=True)
            if not isinstance(a, str) or not isinstance(commit, str) or not commit:
                raise ValueError("linha sem arquivo ou sem commit")
            arquivos[a] = [velho, certo, commit]
        return arquivos, ""
    except Exception as erro:
        return {}, "%s: %s" % (type(erro).__name__, " ".join(str(erro).split())[:200])


def acertar_o_que_ficou_velho(arquivos):
    """27/12 (a): antes de cada entrega, o arquivo que ficou velho e ninguém mexeu recebe a versão do commit; o que foi mexido depois e ainda não
    tem o que entrou recusa a entrega que o leva (antes, a entrega feita da pasta velha desfazia a candidata sem aviso)."""
    caminho = os.path.join(RAIZ, PASTA_VELHA)
    anotado, ilegivel = ler_a_pasta_velha()
    if ilegivel:  # 27/12 (a): antes, toda entrega recusava com JSONDecodeError, para sempre; agora avisa onde e o que fazer, e segue
        dizer("ALERTA: o registro dos arquivos que ficaram velhos na pasta principal, %s, está ilegível (%s); não sei se algum ficou com a versão "
              "de antes de um commit. Confira com `git status` se a pasta principal tem o que entrou e depois apague ou conserte esse arquivo; até lá, "
              "este aviso se repete a cada entrega" % (PASTA_VELHA, ilegivel))
        return
    if not anotado:
        return
    de_texto = lambda texto: None if texto is None else base64.b64decode(texto)
    resto = {}
    for a, (velho_texto, certo_texto, commit) in anotado.items():
        velho, certo, alvo = de_texto(velho_texto), de_texto(certo_texto), os.path.join(RAIZ, a)
        agora = ler_do_disco(alvo)
        if agora == certo or (agora != velho and juntar_tres(agora, velho, certo) == agora):
            continue
        if agora == velho:
            try:
                if certo is None:
                    os.remove(alvo)
                else:
                    os.makedirs(os.path.dirname(alvo) or RAIZ, exist_ok=True)
                    with open(alvo, "wb") as escrito:
                        escrito.write(certo)
                dizer("a pasta principal recebeu agora a versão do commit %s em %s (logo depois dele, ela não tinha aceitado)" % (commit[:10], a))
                continue
            except OSError as erro:
                dizer("ALERTA: a pasta principal ainda não aceita a versão do commit %s em %s (%s); a próxima entrega tenta de novo"
                      % (commit[:10], a, " ".join(str(erro).split())[:200]))
        resto[a] = [velho_texto, certo_texto, commit]
    if resto:
        with open(caminho, "w", encoding="utf-8") as arquivo:
            json.dump({"commit": next(iter(resto.values()))[2], "arquivos": resto}, arquivo)
    else:
        os.remove(caminho)
    choques = sorted(set(resto) & set(arquivos))
    if choques:
        recusar("choque: %s ficou na pasta principal com a versão de antes do commit %s (a pasta não aceitou a escrita logo depois dele) e ainda "
                "não tem o que entrou nele; nada entrou. Ponha na pasta a versão do commit (`git show %s:<arquivo>`), junte a sua mudança, se houver, e entregue de novo"
                % (", ".join(choques), resto[choques[0]][2][:10], resto[choques[0]][2][:10]), 700)


def acertar_a_volta(volta, fonte):
    for a, acao in volta.items():
        origem, alvo = os.path.join(fonte, a), os.path.join(RAIZ, a)
        if acao == "copiar":
            if os.path.lexists(alvo) and not os.path.isdir(alvo):
                os.remove(alvo)
            if os.path.lexists(origem):
                os.makedirs(os.path.dirname(alvo) or RAIZ, exist_ok=True)
                shutil.copy2(origem, alvo, follow_symlinks=False)
        elif acao != "manter":  # a junção: o que entrou mais o que a pasta tinha sem entregar (o arquivo segue o mesmo, com as permissões dele)
            with open(alvo, "wb") as arquivo:
                arquivo.write(acao)


# ---------------------------------------------------------------- as cópias das candidatas
def pasta_de_copia(caminho):
    real = os.path.realpath(os.path.join(RAIZ, caminho))
    if not re.fullmatch(r"\.claude/worktrees/[^/\s]+/?", caminho) or os.path.dirname(real) != os.path.realpath(os.path.join(RAIZ, ".claude/worktrees")) or not os.path.isdir(real):
        recusar("--copia e --descartar só aceitam a cópia de uma candidata, `.claude/worktrees/<cópia>` (%s não é)" % caminho)
    return real


def base_da_copia(copia):
    cabeca = git("rev-parse", "HEAD", cwd=copia)[1].strip()
    base = git("merge-base", "HEAD", cabeca)[1].strip() if cabeca else ""
    if not base:
        recusar("a cópia %s não saiu do que já entrou aqui (nada em comum na história); nenhuma cópia foi apagada" % os.path.basename(copia))
    return base


def mudancas_da_copia(copia, base):
    """{arquivo: 'A' | 'M' | 'D'}: o que a cópia mudou desde que saiu (os commits dela, o que está sem commit e os arquivos novos)."""
    mudancas = {}
    partes = git("diff", "--name-status", "--no-renames", "-z", base, cwd=copia)[1].split("\0")
    for i in range(0, len(partes) - 1, 2):
        if partes[i]:
            mudancas[partes[i + 1]] = partes[i][0] if partes[i][0] in "AD" else "M"
    for novo in git("ls-files", "-z", "--others", "--exclude-standard", cwd=copia)[1].split("\0"):
        if novo:
            mudancas[novo] = "A"
    return mudancas


def linhas_da_copia(mudancas):
    return sorted(a for a, estado in mudancas.items() if estado != "D" and re.fullmatch(r"\.delta-11/quadro/[^/]+/linhas/[a-z-]+-\d+\.md", a))


def arquivos_da_copia(mudancas, nome, tabela):
    """Os do território de quem entrega e as dependências (o que fica fora de todo território); os de outro território, à parte."""
    dela, dependencias, fora = [], [], []
    for a in sorted(mudancas):
        if do_motor(a):
            continue
        dono = dono_de(a, tabela) if tabela is not None else nome
        if dono == nome:
            dela.append(a)
        elif (tabela is not None and mudancas[a] == "A" and "/" in a
              and not any(a.lower().startswith(p) if p.endswith("/") else a.lower() == p for p, _ in tabela)):
            dependencias.append(a)  # só arquivo novo, numa pasta fora de todo território (a raiz, com manifestos e comandos, é do BACK)
        else:
            fora.append(a)
    return dela, dependencias, fora


def mesclar_candidata(copia, arquivos, head, base):
    """A candidata entra como a diferença dela sobre a base, aplicada ao que já entrou depois; a mesma parte mudada dos dois lados é choque."""
    destino = tempfile.mkdtemp(prefix="candidata-", dir=RODADA)
    for a in arquivos:
        na_base, no_head = conteudo_no(base, a), conteudo_no(head, a)
        origem = os.path.join(copia, a)
        dela = open(origem, "rb").read() if os.path.isfile(origem) else None
        resultado = juntar_tres(no_head, na_base, dela)
        if resultado is CHOQUE:
            if dela is None or no_head is None or na_base is None:
                recusar("choque: a candidata mexe em %s, que mudou depois de a cópia nascer; nenhuma cópia foi apagada" % a)
            marcas = guardar_o_choque(copia, a)
            recusar("choque: a candidata muda a mesma parte de %s que outra entrega mudou depois; nenhuma cópia foi apagada%s"
                    % (a, "; as duas versões, com as marcas do choque, estão em %s" % marcas if marcas else ""), 700)
        if resultado is not None:
            alvo = os.path.join(destino, a)
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            open(alvo, "wb").write(resultado)
            if os.access(origem, os.X_OK):
                os.chmod(alvo, 0o755)
    return destino


CHOQUE = object()  # a junção de três vias achou a mesma parte mudada dos dois lados
MARCAS_DO_CHOQUE = [None]  # o último choque de `juntar_tres`, com as marcas das duas versões: quem recusa o grava num arquivo para quem vai juntar


def ler_do_disco(caminho):
    """O conteúdo como a junção o compara: os bytes do arquivo, o destino do atalho (como o git o guarda) ou None (não existe)."""
    if os.path.islink(caminho):
        return os.readlink(caminho).encode("utf-8", "surrogateescape")
    if os.path.isfile(caminho):
        with open(caminho, "rb") as arquivo:
            return arquivo.read()
    return None


def juntar_tres(nosso, base, dela):
    """A junção de três vias de um arquivo (o `git merge-file`): `nosso` e `dela` mudaram a partir de `base`; None é arquivo ausente.
    Devolve o conteúdo junto, ou CHOQUE quando os dois lados mudaram a mesma parte (ou um apagou e o outro mudou)."""
    MARCAS_DO_CHOQUE[0] = None
    if dela == base or nosso == dela:
        return nosso
    if nosso == base:
        return dela
    if nosso is None or base is None or dela is None:
        return CHOQUE
    pasta = tempfile.mkdtemp(prefix="mescla-", dir=RODADA)
    caminhos = []
    for rotulo, dados in (("nosso", nosso), ("base", base), ("dela", dela)):
        caminhos.append(os.path.join(pasta, rotulo))
        with open(caminhos[-1], "wb") as arquivo:
            arquivo.write(dados)
    feito = subprocess.run(["git", "merge-file", "-p", "-L", "o que está na pasta principal", "-L", "de onde as duas saíram", "-L", "o que vem na entrega",
                            *caminhos], capture_output=True, env=SEM_GIT)
    shutil.rmtree(pasta, ignore_errors=True)
    if feito.returncode == 0:
        return feito.stdout
    MARCAS_DO_CHOQUE[0] = feito.stdout if feito.returncode > 0 and feito.stdout else None
    return CHOQUE


def plano_da_volta(head, arquivos, fonte, copia):
    """A issue #16 (17/12): o que entrou de uma cópia isolada volta à pasta principal sem apagar o que ela tinha sem entregar (antes, o arquivo
    inteiro da cópia substituía o da pasta). Por arquivo: "copiar" (a pasta não mudou desde o último commit), "manter" (a pasta já tem o que
    entrou) ou o conteúdo da junção de três vias. A mesma parte mudada dos dois lados recusa ANTES do commit: nada entra e as duas versões ficam."""
    plano, choques, marcas = {}, [], []
    for a in arquivos:
        origem, alvo = os.path.join(fonte, a), os.path.join(RAIZ, a)
        if os.path.isdir(alvo) and not os.path.islink(alvo):
            choques.append(a)
            continue
        base, nosso, dela = conteudo_no(head, a), ler_do_disco(alvo), ler_do_disco(origem)
        if nosso == base:
            plano[a] = "copiar"
        elif dela == base or nosso == dela:
            plano[a] = "manter"
        elif os.path.islink(alvo) or os.path.islink(origem):
            choques.append(a)
        else:
            resultado = juntar_tres(nosso, base, dela)
            if resultado is CHOQUE:
                choques.append(a)
                marcas.append(guardar_o_choque(copia, a))
            else:
                plano[a] = resultado
    if choques:
        recusar("choque: a pasta principal tem mudança sem entregar em %s na mesma parte que esta entrega muda; nada entrou e nada mudou: a pasta "
                "ficou como estava e a entrega continua na cópia %s (nenhuma cópia foi apagada). O CRONOS decide com o dono do arquivo como juntar "
                "as duas, e a entrega vem de novo%s" % (", ".join(choques), os.path.relpath(copia, RAIZ),
                                                        ". As duas versões, com as marcas do choque: " + ", ".join(m for m in marcas if m) if any(marcas) else ""), 900)
    return plano


PENDENTE_DAS_REABERTURAS = ".delta-11/esteira/pendente"  # a foto do trabalho parado, que a trava tira quando a abertura de uma reabertura nasce


def linha_trabalhando(caminho):
    try:
        texto = open(caminho, encoding="utf-8", errors="replace").read()
    except OSError:
        return False
    achado = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto, re.IGNORECASE)
    return bool(achado and achado.group(1).strip().strip("*_ ").lower().startswith("trabalhando"))


def papeis_trabalhando(quadro):
    pasta = os.path.join(RAIZ, ".delta-11/quadro", quadro, "linhas")
    nomes = sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []
    return {re.sub(r"-\d+\.md$", "", n).lower() for n in nomes if re.fullmatch(r"[\w]+-\d+\.md", n) and linha_trabalhando(os.path.join(pasta, n))}


def do_pedido_de_antes(nomes, camada, pedidos):
    """A pista expressa (19/12): quem entrega é só de um pedido pequeno que já trabalhava quando a reabertura nasceu (a foto guarda quais) e
    segue trabalhando nele; nenhum desses papéis trabalha na reaberta. O que ele ainda não tinha entregado na hora da foto é do pedido, não
    da camada parada: a foto não vale para esta entrega. Com o mesmo papel trabalhando nos dois, vale a foto (protege a reabertura)."""
    do_pedido = set()
    for quadro, papeis in pedidos.items():
        if camada_aberta(quadro):
            do_pedido |= set(papeis) & papeis_trabalhando(quadro)
    return bool(nomes) and set(nomes) <= do_pedido and not set(nomes) & papeis_trabalhando(camada)


def fotos_do_pendente(nomes=None):
    """As fotos das reaberturas ainda abertas: [(reaberta, o commit da foto, {arquivo: "arquivo" | "ausente"})]. Com `nomes`, só as que
    valem para quem entrega (sem a de uma reabertura que nasceu com o pedido dele já trabalhando)."""
    fotos = []
    for camada in camadas_abertas():
        if not re.fullmatch(r"camada-[1-7]-r[1-9][0-9]*", camada):
            continue
        try:
            with open(os.path.join(RAIZ, PENDENTE_DAS_REABERTURAS, camada, "foto.json"), encoding="utf-8") as arquivo:
                dado = json.load(arquivo)
        except (OSError, ValueError):
            continue
        if isinstance(dado, dict) and isinstance(dado.get("head"), str) and isinstance(dado.get("arquivos"), dict):
            pedidos = dado.get("pedidos") if isinstance(dado.get("pedidos"), dict) else {}
            pedidos = {q: [p for p in v if isinstance(p, str)] for q, v in pedidos.items() if isinstance(q, str) and isinstance(v, list)}
            if nomes is not None and do_pedido_de_antes(nomes, camada, pedidos):
                continue
            fotos.append((camada, dado["head"], dado["arquivos"]))
    return fotos


def arquivos_na_foto(arquivos, nomes=None):
    return {a for _, _, lista in fotos_do_pendente(nomes) for a in arquivos if a in lista}


def tirar_da_foto_o_entregue(arquivos, nomes):
    """O pedido pequeno de antes da reabertura entregou: os arquivos dele deixam de ser pendentes. Sem isso, a próxima entrega da reaberta
    nesses arquivos juntaria o pedido pela metade (o da foto) com o pedido inteiro (o do commit), num choque falso."""
    validas = {camada for camada, _, _ in fotos_do_pendente(nomes)}
    for camada, _, _ in fotos_do_pendente():
        if camada in validas:
            continue
        caminho = os.path.join(RAIZ, PENDENTE_DAS_REABERTURAS, camada, "foto.json")
        try:
            with open(caminho, encoding="utf-8") as arquivo:
                dado = json.load(arquivo)
            tirar = [a for a in arquivos if a in dado["arquivos"]]
            if not tirar:
                continue
            for a in tirar:
                del dado["arquivos"][a]
        except (OSError, ValueError, KeyError, TypeError):
            continue  # a foto que não se lê fica como está
        with open(caminho, "w", encoding="utf-8") as arquivo:  # 27/12 (d): a escrita que falha chega ao veredito, não fica calada
            json.dump(dado, arquivo, ensure_ascii=False, indent=1)


def separar_do_pendente(arquivos, head, nomes=None):
    """A issue #16 (17/12): uma reabertura nasce com o trabalho sem entregar da camada que ela parou ainda na pasta (a diferença A), às vezes
    no mesmo arquivo da correção dela (a B). A entrega leva só B: por arquivo da foto, a junção de três vias do último commit com a pasta,
    tendo por base o trabalho parado (levado para cima do que entrou depois da foto). A fica na pasta, intacta, no sucesso, na recusa e no choque.
    Devolve a pasta com o que entra (só com os arquivos entregues)."""
    tocados = {}
    for camada, cabeca, lista in fotos_do_pendente(nomes):
        for a in arquivos:
            if a in lista and a not in tocados:
                tocados[a] = (camada, cabeca, lista[a])
    destino = tempfile.mkdtemp(prefix="sem-o-pendente-", dir=RODADA)
    so_parado, choques = [], []
    for a in arquivos:
        origem = os.path.join(RAIZ, a)
        if a in tocados and not os.path.islink(origem):
            camada, cabeca, estado = tocados[a]
            parado = ler_do_disco(os.path.join(RAIZ, PENDENTE_DAS_REABERTURAS, camada, "arquivos", a)) if estado == "arquivo" else None
            no_head = conteudo_no(head, a)
            parado_agora = juntar_tres(no_head, conteudo_no(cabeca, a), parado)  # o trabalho parado por cima do que entrou depois da foto
            resultado = CHOQUE if parado_agora is CHOQUE else juntar_tres(no_head, parado_agora, ler_do_disco(origem))
            if resultado is CHOQUE:
                choques.append("%s (a %s parou o trabalho dele: a foto está em %s/%s/arquivos/)" % (a, camada, PENDENTE_DAS_REABERTURAS, camada))
                continue
            if resultado == no_head:
                so_parado.append(a)
                continue
            if resultado is not None:
                alvo = os.path.join(destino, a)
                os.makedirs(os.path.dirname(alvo), exist_ok=True)
                with open(alvo, "wb") as arquivo:
                    arquivo.write(resultado)
                if os.access(origem, os.X_OK):
                    os.chmod(alvo, 0o755)
        elif os.path.lexists(origem):
            alvo = os.path.join(destino, a)
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            shutil.copy2(origem, alvo, follow_symlinks=False)
    if choques:
        recusar("choque: a correção da reabertura muda a mesma parte que o trabalho parado (sem entregar) em %s; nada entrou e nada na pasta mudou. "
                "As duas versões estão guardadas: a da pasta, com as duas mudanças, e a do trabalho parado, na foto. O CRONOS decide com o dono do "
                "arquivo como separar a correção, e a entrega vem de novo" % "; ".join(choques))
    if so_parado:
        recusar("%s só tem o trabalho parado (sem entregar) da camada que a reabertura parou: ele não entra pela reabertura (ele volta quando ela "
                "selar e a camada parada retomar). Entregue só os arquivos da correção; nada entrou" % ", ".join(so_parado))
    dizer("separou da correção o trabalho parado pela reabertura em %s: só a correção vai à revisão; o resto fica na pasta" % ", ".join(sorted(tocados)))
    return destino


def guardar_linhas_e_apagar(copias):
    """Antes de apagar as cópias, traz as linhas delas para .delta-11/quadro/<X>/candidatas/<cópia>-<nome>-<n>.md.
    A cópia cujas linhas não deu para trazer fica de pé, e isso é dito: uma cópia quebrada não derruba a entrega que já entrou."""
    ficaram = []
    for copia in copias:
        nome_da_copia = os.path.basename(copia)
        try:
            for rel in linhas_da_copia(mudancas_da_copia(copia, base_da_copia(copia))):
                camada = rel.split("/")[2]
                pasta = os.path.join(RAIZ, ".delta-11/quadro", camada, "candidatas")
                os.makedirs(pasta, exist_ok=True)
                shutil.copy2(os.path.join(copia, rel), os.path.join(pasta, "%s-%s" % (nome_da_copia, os.path.basename(rel))))
        except (OSError, Recusa) as erro:
            ficaram.append(copia)
            dizer("a cópia %s/%s ficou de pé: não consegui trazer as linhas dela (%s). CRONOS: `sh esteira <construtor> --descartar %s/%s` tenta de novo"
                  % (PASTA_DAS_COPIAS, nome_da_copia, " ".join(str(erro).split())[:200], PASTA_DAS_COPIAS, nome_da_copia))
    copias = [c for c in copias if c not in ficaram]
    for copia in copias:
        do_ramo = git("symbolic-ref", "-q", "--short", "HEAD", cwd=copia)[1].strip()
        rodar(["git", "worktree", "remove", "--force", copia])
        shutil.rmtree(copia, ignore_errors=True)
        if do_ramo.startswith(RAMOS_DE_COPIA) and do_ramo != git("symbolic-ref", "-q", "--short", "HEAD")[1].strip():
            git("branch", "-D", do_ramo)
        tirar_os_choques_da_copia(os.path.basename(copia))
    git("worktree", "prune")
    dizer("descartou %d cópia(s) de candidata (%s; as linhas delas foram para candidatas/)" % (len(copias), nomes_curtos(os.path.basename(c) for c in copias)))
    tirar_copias_orfas(dizer)  # Cópias pela esteira (Codex): o sinal das que acabaram de sair, e as órfãs


# ---------------------------------------------------------------- Cópias pela esteira (Codex)
# O Claude Code cria sozinho a cópia de cada candidata (`isolation: worktree`: `.claude/worktrees/<nome>`, ramo `worktree-<nome>`, a partir do HEAD da pasta
# principal, porque a configuração do produto põe `worktree.baseRef: "head"`). O Codex não tem isso: `sh esteira <papel> --nova-copia <nome>` cria a
# mesma cópia. Cada cópia criada aqui deixa um sinal em `.delta-11/esteira/copias/<nome>.json` (fora do git, fora do alcance dos agentes), que é como a esteira e
# o aviso de abertura sabem quais cópias são dela.
NOME_DE_COPIA = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,62}")
PASTA_DAS_COPIAS = ".claude/worktrees"
SINAIS_DAS_COPIAS = ".delta-11/esteira/copias"


def quem_cria_copias():
    """Os papéis que chamam candidatas numa cópia isolada (`jeito: cópia isolada` em rotas.md, pelo mapa da trava): hoje, o CRONOS."""
    caminho = os.path.join(RAIZ, MAPA)
    if not os.path.isfile(caminho):
        recusar("o motor do Delta-11 não está instalado nesta pasta (falta %s)" % MAPA)
    return {r["quem"] for r in json.load(open(caminho, encoding="utf-8"))["rotas"] if r["jeito"] == "cópia isolada"}


def travar_sem_esperar(arquivo):
    """Pega a trava do arquivo sem esperar: False se outra esteira a tem. (Mac e Linux: flock; Windows: msvcrt.)"""
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def travar_esperando(arquivo):
    if os.name == "nt":
        import msvcrt
        while True:
            try:
                msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                time.sleep(0.1)
    fcntl.flock(arquivo, fcntl.LOCK_EX)


class TravaDasCopias:
    """Várias candidatas nascem juntas: a criação e a limpeza das cópias passam uma por vez (o `git worktree` e os sinais não se atropelam).
    Vale dentro do mesmo processo mais de uma vez (a criação da cópia a pega e chama a limpeza das órfãs, que a pega de novo): só a primeira trava o arquivo."""
    _vezes = 0
    _arquivo = None

    def __enter__(self):
        if TravaDasCopias._vezes == 0:
            pasta_do_git = git("rev-parse", "--git-common-dir")[1].strip()
            TravaDasCopias._arquivo = open(os.path.join(RAIZ, pasta_do_git, "delta-11-copias.lock"), "w", encoding="utf-8")
            travar_esperando(TravaDasCopias._arquivo)
        TravaDasCopias._vezes += 1

    def __exit__(self, *erro):
        TravaDasCopias._vezes -= 1
        if TravaDasCopias._vezes == 0:
            TravaDasCopias._arquivo.close()  # fechar solta a trava, nos dois sistemas
            TravaDasCopias._arquivo = None


def esteira_juntando():
    """Os nomes das OUTRAS esteiras vivas que são junções (o sinal `.delta-11/esteira/rodando/<nomes>-<pid>`, conferido pela hora de início do processo). Quem cria
    cópias não conta: criar várias cópias ao mesmo tempo é o normal."""
    criam = quem_cria_copias()
    achadas = []
    pasta = os.path.join(RAIZ, ".delta-11/esteira/rodando")
    for nome in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []:
        achado = re.fullmatch(r"(.+)-(\d+)", nome)
        if not achado or int(achado.group(2)) == os.getpid():
            continue
        try:
            linhas = open(os.path.join(pasta, nome), encoding="utf-8").read().splitlines()
            comeco = SISTEMA.inicio_do_processo(int(achado.group(2)))
        except (OSError, ValueError):
            continue
        if not comeco or len(linhas) < 2 or linhas[1].strip() != comeco:
            continue  # o processo morreu (ou o número é de outro)
        if not all(n in criam for n in achado.group(1).split(",")):
            achadas.append(achado.group(1))
    return achadas


def conferir_que_a_esteira_esta_livre():
    """Recusa com a esteira ocupada por outra junção: a trava de "um por vez" do commit, ou outra esteira de junção rodando."""
    arquivo = open(os.path.join(RAIZ, git("rev-parse", "--git-common-dir")[1].strip(), "delta-11-esteira.lock"), "w", encoding="utf-8")
    try:
        if not travar_sem_esperar(arquivo):
            recusar("a esteira está juntando outra mudança agora (um por vez): nenhuma cópia foi criada; peça de novo daqui a pouco")
    finally:
        arquivo.close()
    juntando = esteira_juntando()
    if juntando:
        recusar("a esteira está juntando outra mudança agora (%s): nenhuma cópia foi criada; peça de novo quando ela acabar" % ", ".join(juntando))


def sinal_da_copia(nome):
    return os.path.join(RAIZ, SINAIS_DAS_COPIAS, nome + ".json")


def copias_registradas():
    """{nome: sinal} das cópias que a esteira criou e ainda não apagou (sinal ilegível não vale)."""
    pasta = os.path.join(RAIZ, SINAIS_DAS_COPIAS)
    achadas = {}
    for arquivo in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []:
        if not arquivo.endswith(".json") or not NOME_DE_COPIA.fullmatch(arquivo[:-5]):
            continue
        try:
            sinal = json.load(open(os.path.join(pasta, arquivo), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(sinal, dict) and sinal.get("nome") == arquivo[:-5]:
            achadas[arquivo[:-5]] = sinal
    return achadas


def gravar_o_sinal_da_copia(nome, ramo_da_copia, base, papel):
    os.makedirs(os.path.join(RAIZ, SINAIS_DAS_COPIAS), exist_ok=True)
    provisorio = sinal_da_copia(nome) + ".novo"
    with open(provisorio, "w", encoding="utf-8") as arquivo:
        json.dump({"nome": nome, "ramo": ramo_da_copia, "base": base, "criada_por": papel,
                   "criada_em": datetime.datetime.now().isoformat(timespec="seconds")}, arquivo, ensure_ascii=False)
    os.replace(provisorio, sinal_da_copia(nome))  # gravação inteira ou nenhuma


GUARDADO = "guardado/"  # o ramo em que fica o trabalho de uma cópia cuja pasta saiu sem entregar; o CRONOS o traz de volta com `--retomar`
RAMOS_DE_COPIA = (GUARDADO, "copia-guardada/", "worktree-")  # os de antes de 23/12 também valem como guardados, quando nenhuma pasta os usa
TAMANHO_MAX_DO_GUARDADO = 100 * 1024 ** 2  # bytes: trabalho mais pesado do que isso não é código, e não vai para o histórico sem alguém olhar
CHOQUES = ".delta-11/esteira/choques"  # o arquivo com as marcas do choque, para quem vai juntar as duas versões


def mapa_da_trava():
    """O mapa do motor (lugares.json), ou vazio se não dá para ler: quem pede um número usa o padrão."""
    caminho = os.path.join(RAIZ, MAPA)
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            return json.load(arquivo)
    except (OSError, ValueError):
        return {}


def prazo_das_copias_horas():
    """`primeira_versao_max` (valores.md): com a Camada 3 aberta, a cópia parada há mais do que isso foi abandonada."""
    if os.environ.get("DELTA11_PRAZO_DAS_COPIAS_HORAS"):  # o pulso da esteira
        return float(os.environ["DELTA11_PRAZO_DAS_COPIAS_HORAS"])
    return float(mapa_da_trava().get("primeira_versao_max_horas", 72))


def teto_de_copias():
    """`coracao_candidatas_max` (valores.md): quantas cópias de candidata cabem abertas ao mesmo tempo."""
    if os.environ.get("DELTA11_TETO_DE_COPIAS"):  # o pulso da esteira
        return int(os.environ["DELTA11_TETO_DE_COPIAS"])
    return int(mapa_da_trava().get("coracao_candidatas_max", 7))


def terceira_camada_aberta():
    return any(re.fullmatch(r"camada-3(?:-r[1-9][0-9]*)?", c) for c in camadas_abertas())


def numero_da_camada(nome: str) -> int:
    """O número da pasta de quadro de uma camada só (`camada-<N>` ou a reaberta, `camada-<N>-r<n>`); 0 para qualquer outro nome."""
    achado = re.fullmatch(r"camada-([1-7])(?:-r[1-9][0-9]*)?", nome)
    return int(achado.group(1)) if achado else 0


def camada_ja_selada(numero: int) -> bool:
    """Alguma pasta de quadro desta camada tem o `selo.md` com `SELADO`."""
    quadro = os.path.join(RAIZ, ".delta-11/quadro")
    for nome in (os.listdir(quadro) if os.path.isdir(quadro) else []):
        selo = os.path.join(quadro, nome, "selo.md")
        if numero_da_camada(nome) == numero and os.path.isfile(selo):
            with open(selo, encoding="utf-8", errors="replace") as texto:
                if re.search(r"\bSELADO\b", texto.read()):
                    return True
    return False


def git_e_o_motivo(*args, cwd=None, env=None):
    """O git, com o motivo quando falha: (código, a linha em que ele diz o erro; sem ela, a última do que ele disse)."""
    feito = subprocess.run(["git", *args], cwd=cwd or RAIZ, env=env if env is not None else SEM_GIT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    linhas = [linha.strip() for linha in (feito.stderr or feito.stdout or "").splitlines() if linha.strip()]
    graves = [linha for linha in linhas if linha.startswith(("fatal:", "error:"))]  # a última linha costuma ser só a dica; o erro vem antes
    return feito.returncode, (graves[0] if graves else linhas[-1] if linhas else "o git não disse o motivo")[:300]


def todas_as_copias():
    """{nome: caminho} de toda cópia de candidata com pasta em .claude/worktrees/: as que a esteira criou e as do Claude Code."""
    achadas = {}
    for nome in copias_registradas():
        copia = os.path.join(RAIZ, PASTA_DAS_COPIAS, nome)
        if os.path.isdir(copia) and not os.path.islink(copia):
            achadas[nome] = os.path.realpath(copia)
    achadas.update(copias_do_claude_code())
    return achadas


def nomes_curtos(nomes, quantos=7):
    nomes = list(nomes)
    return ", ".join(nomes[:quantos]) + (" e mais %d" % (len(nomes) - quantos) if len(nomes) > quantos else "")


def conferir_o_teto_de_copias():
    """Recusa a cópia nova quando as abertas já chegaram ao teto das regras: quem abre outra fecha a rodada antes."""
    abertas, teto = sorted(todas_as_copias()), teto_de_copias()
    if len(abertas) >= teto:
        recusar("já há %d cópias de candidata abertas (%s) e o teto é %d (`coracao_candidatas_max`): nenhuma cópia foi criada. O CRONOS fecha a "
                "rodada antes de abrir outra: `sh esteira <construtor> --copia %s/<a escolhida>` entrega a escolhida e tira as outras, e "
                "`sh esteira <construtor> --descartar %s/<cópia>` guarda as linhas e apaga"
                % (len(abertas), nomes_curtos(abertas), teto, PASTA_DAS_COPIAS, PASTA_DAS_COPIAS), 700)


def o_resto_da_rodada(ja_listadas):
    """Com a Camada 3 aberta, escolher uma candidata fecha a rodada inteira: as outras cópias saem junto, mesmo sem ninguém as listar (delas
    ficam as linhas, em candidatas/). Fora da Camada 3 não há rodada: só sai o que foi listado."""
    if not terceira_camada_aberta():
        return []
    resto = []
    for _nome, copia in sorted(todas_as_copias().items()):
        cabeca = git("rev-parse", "HEAD", cwd=copia)[1].strip()
        if copia not in ja_listadas and cabeca and git("merge-base", "HEAD", cabeca)[1].strip():
            resto.append(copia)
    return resto


def ramo_livre(nome):
    """`nome`, ou `nome-2`, `nome-3`...: o primeiro que nenhum ramo usa (há disco que não diferencia maiúsculas)."""
    ramos = {r.lower() for r in git("for-each-ref", "--format=%(refname:short)", "refs/heads/")[1].split()}
    candidato, numero = nome, 1
    while candidato.lower() in ramos:
        numero += 1
        candidato = "%s-%d" % (nome, numero)
    return candidato


def o_que_nao_se_guarda(copia):
    """O que impede guardar o trabalho solto de uma cópia num commit: [frases]. Biblioteca baixada, segredo e peso demais não vão para o
    histórico: ou guarda tudo, ou não grava nada e diz por quê."""
    soltos = git("ls-files", "-z", "--others", "--exclude-standard", cwd=copia)[1] + git("diff", "-z", "--name-only", "HEAD", cwd=copia)[1]
    valores, com_aval, motivos, bibliotecas, total = segredos_do_produto(), avais(), [], 0, 0
    for a in sorted({nome for nome in soltos.split("\0") if nome}):
        caminho = os.path.join(copia, a)
        if os.path.islink(caminho) or not os.path.isfile(caminho):
            continue
        if "node_modules" in a.split("/"):
            bibliotecas += 1
            continue
        tamanho = os.path.getsize(caminho)
        total += tamanho
        if SEGREDOS.o_que_e(a, nomes_verdadeiros=True).resposta != SEGREDOS.LIVRE:
            motivos.append("%s é arquivo de segredo" % a)
            continue
        if tamanho > SEGREDOS.TAMANHO_MAX:
            continue
        with open(caminho, "rb") as arquivo:
            dados = arquivo.read()
        if b"\0" in dados[:8000] or com_o_aval(com_aval, a, dados):
            continue
        for linha, tipo in achar_segredos(dados.decode("utf-8", "replace"), valores)[:1]:
            motivos.append("%s, linha %d, tem %s" % (a, linha, tipo))
    if bibliotecas:
        motivos.append("node_modules/ está fora do .gitignore (%d arquivos de biblioteca baixada)" % bibliotecas)
    if total > TAMANHO_MAX_DO_GUARDADO:
        motivos.append("o trabalho solto pesa %d MB (cabem %d MB)" % (total // 1024 ** 2, TAMANHO_MAX_DO_GUARDADO // 1024 ** 2))
    return motivos


def ramos_guardados():
    """Os ramos em que ficou trabalho de cópia e que nenhuma pasta usa: `guardado/*` e, de antes, `copia-guardada/*` e `worktree-*`."""
    em_uso = {linha[len("branch refs/heads/"):] for linha in git("worktree", "list", "--porcelain")[1].splitlines()
              if linha.startswith("branch refs/heads/")}
    em_uso |= {sinal.get("ramo") or "worktree-" + nome for nome, sinal in copias_registradas().items()}
    return [r for r in git("for-each-ref", "--format=%(refname:short)", "refs/heads/")[1].split() if r.startswith(RAMOS_DE_COPIA) and r not in em_uso]


def o_que_falta_entrar(ramo):
    """Os arquivos que o ramo guardado mudou e cujo conteúdo ainda não está na pasta principal. Vazio: já entrou tudo. Compara o conteúdo, não
    o histórico: a esteira entrega com commit próprio, e o ramo de quem já entregou nunca vira "antepassado" do que está aqui."""
    base = git("merge-base", ramo, "HEAD")[1].strip()
    if not base:
        return ["(o ramo não saiu do que está aqui: nada em comum na história)"]
    diferentes = {a for a in git("diff", "-z", "--name-only", "--no-renames", "HEAD", ramo)[1].split("\0") if a}
    falta = []
    for a in git("diff", "-z", "--name-only", "--no-renames", base, ramo)[1].split("\0"):
        if a not in diferentes or do_motor(a):  # igual ao que está aqui: já entrou
            continue
        nosso, dele = conteudo_no("HEAD", a), conteudo_no(ramo, a)
        if nosso != dele and juntar_tres(nosso, conteudo_no(base, a), dele) != nosso:
            falta.append(a)
    MARCAS_DO_CHOQUE[0] = None
    return falta


def varrer_os_guardados(falar):
    """O trabalho guardado não se perde nem fica esquecido: o ramo que já entrou inteiro sai; o que não entrou é dito a cada abertura, com o
    comando que o traz de volta."""
    git("worktree", "prune")
    for ramo in ramos_guardados():
        falta = o_que_falta_entrar(ramo)
        if not falta:
            if git("branch", "-D", ramo)[0] == 0:
                falar("- O ramo %s (trabalho guardado de uma cópia) já está inteiro na pasta principal: saiu." % ramo)
            continue
        falar("- Há trabalho guardado e não entregue no ramo %s (%d arquivo(s): %s). CRONOS: `sh esteira cronos --retomar %s` o traz de volta como "
              "cópia; daí `sh esteira <construtor> --copia %s/<nome>` entrega, ou `sh esteira <construtor> --descartar %s/<nome>` guarda as linhas e o apaga."
              % (ramo, len(falta), nomes_curtos(falta, 5), ramo, PASTA_DAS_COPIAS, PASTA_DAS_COPIAS))


def contar_as_copias(falar):
    """O teto das candidatas à vista, a cada abertura de conversa: quantas cópias há, e quantas cabem."""
    abertas = sorted(todas_as_copias())
    if not abertas:
        return
    teto = teto_de_copias()
    if terceira_camada_aberta():
        falar("- Cópias de candidata abertas: %d de no máximo %d (%s).%s" % (len(abertas), teto, nomes_curtos(abertas), "" if len(abertas) <= teto else
              " Passou do teto (`coracao_candidatas_max`): CRONOS, feche a rodada (`--copia` na escolhida, `--descartar` nas outras) antes de abrir outra."))
    else:
        falar("- Há %d cópia(s) de candidata fora da Camada 3 (%s): cópia é só para as candidatas do coração. CRONOS: `sh esteira <construtor> --copia "
              "%s/<nome>` entrega a que vale, e `sh esteira <construtor> --descartar %s/<nome>` guarda as linhas e apaga."
              % (len(abertas), nomes_curtos(abertas), PASTA_DAS_COPIAS, PASTA_DAS_COPIAS))


def copias_por_fechar():
    """Para o selo da Camada 3 (conferencia.py): o que ainda há de cópia de candidata e de trabalho guardado. Só olha: não tira nem guarda nada.
    A camada das candidatas só sela com a rodada fechada: trabalho numa cópia ou num ramo guardado é FALTA; pasta sem trabalho é INFORMA."""
    linhas = []
    for nome, copia in sorted(todas_as_copias().items()):
        onde = "%s/%s" % (PASTA_DAS_COPIAS, nome)
        ponta = git("rev-parse", "-q", "--verify", "HEAD", cwd=copia)[1].strip()
        if not ponta:
            linhas.append("FALTA: a cópia de candidata %s está quebrada (o git não a lê). CRONOS: `sh esteira <construtor> --descartar %s` a tira." % (onde, onde))
        elif git("status", "--porcelain", "--untracked-files=all", cwd=copia)[1].strip() or o_que_falta_entrar(ponta):
            linhas.append("FALTA: a cópia de candidata %s tem trabalho que não entrou; a Camada 3 só sela com as cópias fechadas. CRONOS: `sh esteira "
                          "<construtor> --copia %s` entrega, ou `sh esteira <construtor> --descartar %s` guarda as linhas e apaga." % (onde, onde, onde))
        else:
            linhas.append("INFORMA: a cópia de candidata %s não tem trabalho e a pasta ainda não saiu: a limpeza das cópias a tira na abertura de conversa." % onde)
    conhecidas, pasta = {n.lower() for n in todas_as_copias()}, os.path.join(RAIZ, PASTA_DAS_COPIAS)
    for nome in sorted(os.listdir(pasta)) if os.path.isdir(pasta) and not os.path.islink(pasta) else []:
        if nome.lower() not in conhecidas and (os.path.isdir(os.path.join(pasta, nome)) or os.path.islink(os.path.join(pasta, nome))):
            linhas.append("INFORMA: %s/%s não é uma cópia que o git conheça (sobra de uma cópia, ou um atalho): o Delta-11 não mexe nela. CRONOS: "
                          "conte ao dono." % (PASTA_DAS_COPIAS, nome))
    for ramo in ramos_guardados():
        falta = o_que_falta_entrar(ramo)
        if falta:
            linhas.append("FALTA: há trabalho guardado e não entregue no ramo %s (%d arquivo(s): %s). CRONOS: `sh esteira cronos --retomar %s` o traz de "
                          "volta como cópia; daí `--copia` entrega, ou `--descartar` guarda as linhas e o apaga." % (ramo, len(falta), nomes_curtos(falta, 5), ramo))
        else:
            linhas.append("INFORMA: o ramo %s (trabalho guardado de uma cópia) já está inteiro na pasta principal: a limpeza das cópias o tira." % ramo)
    return linhas or ["OK: nenhuma cópia de candidata aberta e nenhum trabalho guardado sem entregar."]


def guardar_o_choque(copia, arquivo):
    """Grava o arquivo com as marcas do choque (`<<<<<<<`, `=======`, `>>>>>>>`) para quem vai juntar ver as duas versões lado a lado.
    Devolve o caminho dele ("" quando não há marcas: um dos lados apagou ou criou o arquivo)."""
    marcas, MARCAS_DO_CHOQUE[0] = MARCAS_DO_CHOQUE[0], None
    if not marcas:
        return ""
    nome = "%s-%s" % (os.path.basename(copia.rstrip("/\\")), arquivo.replace("/", "-"))
    try:
        os.makedirs(os.path.join(RAIZ, CHOQUES), exist_ok=True)
        with open(os.path.join(RAIZ, CHOQUES, nome), "wb") as saida:
            saida.write(marcas)
    except OSError:
        return ""
    return "%s/%s" % (CHOQUES, nome)


def tirar_os_choques_da_copia(nome_da_copia):
    pasta = os.path.join(RAIZ, CHOQUES)
    for nome in os.listdir(pasta) if os.path.isdir(pasta) else []:
        if nome.startswith(nome_da_copia + "-"):
            with contextlib.suppress(OSError):
                os.remove(os.path.join(pasta, nome))


def tirar_ramo_da_copia(ramo_da_copia, base, falar):
    """O ramo de uma cópia cuja pasta sumiu: sai se não tem nada além da base; com commits da candidata fica guardado (a varredura dos
    guardados diz como trazê-lo de volta)."""
    if git("rev-parse", "-q", "--verify", "refs/heads/" + ramo_da_copia)[0] != 0:
        return
    ponta = git("rev-parse", "refs/heads/" + ramo_da_copia)[1].strip()
    if ponta == base:
        git("branch", "-D", ramo_da_copia)
    else:
        falar("- o ramo %s tem commits da candidata: ficou guardado" % ramo_da_copia)


HORAS_PARADA = 24  # uma cópia sem nenhum arquivo mexido há tanto tempo, sem Camada 3 aberta, foi abandonada


def copias_do_claude_code():
    """{nome: caminho} das cópias em .claude/worktrees/ que o git conhece e a esteira não criou (sem sinal): as do `isolation: worktree`."""
    registradas, base, achadas = copias_registradas(), os.path.realpath(os.path.join(RAIZ, PASTA_DAS_COPIAS)), {}
    for linha in git("worktree", "list", "--porcelain")[1].splitlines():
        if linha.startswith("worktree "):
            caminho = os.path.realpath(linha[len("worktree "):])
            if os.path.dirname(caminho) == base and os.path.basename(caminho) not in registradas and os.path.isdir(caminho):
                achadas[os.path.basename(caminho)] = caminho
    return achadas


def parada_ha_tempo(copia, horas=HORAS_PARADA):
    """Nenhum arquivo da cópia (fora do .git e do node_modules) mudou nas últimas `horas` horas."""
    limite = time.time() - horas * 3600
    for raiz, subpastas, arquivos in os.walk(copia):
        subpastas[:] = [s for s in subpastas if s not in (".git", "node_modules")]
        for nome in arquivos:
            try:
                if os.lstat(os.path.join(raiz, nome)).st_mtime > limite:
                    return False
            except OSError:
                pass
    return True


def guardar_no_ramo_e_tirar(copia, nome, falar):
    """Tira a pasta de uma cópia parada sem perder o trabalho: o que ela tem a mais que a pasta principal fica num commit do ramo
    `guardado/<nome>`, que o CRONOS traz de volta com `--retomar`. Devolve o nome do ramo; "" se não havia trabalho (ou se ele já estava
    inteiro na pasta principal); None se a pasta ficou, e aí diz o porquê: nada aqui falha calado."""
    onde = "%s/%s" % (PASTA_DAS_COPIAS, nome)
    antigo = git("symbolic-ref", "-q", "--short", "HEAD", cwd=copia)[1].strip()
    ponta = git("rev-parse", "-q", "--verify", "HEAD", cwd=copia)[1].strip()
    if not ponta:
        falar("- A cópia %s está parada e o git não a lê (a pasta está quebrada): ficou como está. CRONOS: `sh esteira <construtor> --descartar %s` a tira."
              % (onde, onde))
        return None
    sujo = bool(git("status", "--porcelain", "--untracked-files=all", cwd=copia)[1].strip())
    ramo = ""
    if sujo or git("merge-base", "--is-ancestor", ponta, "HEAD")[0] != 0:
        impede = o_que_nao_se_guarda(copia) if sujo else []
        if impede:
            falar("- A cópia %s está parada e tem trabalho que não vai para o histórico: %s. Nada foi gravado e a pasta ficou. CRONOS: tire isso "
                  "da cópia, ou `sh esteira <construtor> --descartar %s` guarda só as linhas e a apaga." % (onde, nomes_curtos(impede, 3), onde))
            return None
        ramo = antigo if antigo.startswith(GUARDADO) else ramo_livre(GUARDADO + nome)
        if ramo != antigo:
            codigo, motivo = git_e_o_motivo("switch", "-q", "-c", ramo, cwd=copia)
            if codigo != 0:
                falar("- A cópia %s está parada e não consegui abrir o ramo %s para guardar o trabalho dela (%s): a pasta ficou, com tudo dentro. "
                      "O Delta-11 tenta de novo na próxima abertura de conversa." % (onde, ramo, motivo))
                return None
        if sujo:
            codigo, motivo = git_e_o_motivo("add", "-A", "--", ".", cwd=copia)
            if codigo == 0 and git("diff", "--cached", "--quiet", cwd=copia)[0] != 0:
                # Os ganchos e a assinatura do dono valem para o trabalho dele, não para este commit de guarda: um gancho que reprova não pode prender a pasta
                codigo, motivo = git_e_o_motivo("-c", "core.hooksPath=" + os.devnull, "-c", "commit.gpgsign=false", "commit", "-q", "--no-verify",
                                                "-m", "trabalho da cópia guardado ao sair (Delta-11)", cwd=copia, env=identidade())
            if codigo != 0:
                falar("- A cópia %s está parada e não consegui guardar o trabalho dela no ramo %s (%s): a pasta ficou, com tudo dentro. "
                      "O Delta-11 tenta de novo na próxima abertura de conversa." % (onde, ramo, motivo))
                return None
    codigo, motivo = git_e_o_motivo("worktree", "remove", "--force", copia)
    if codigo != 0:
        falar("- A cópia %s está parada e a pasta não saiu (%s)%s. O Delta-11 tenta de novo na próxima abertura de conversa."
              % (onde, motivo, "; o trabalho dela já está no ramo %s" % ramo if ramo else ""))
        return None
    if antigo and antigo != ramo and antigo.startswith(RAMOS_DE_COPIA):
        git("branch", "-D", antigo)  # o ramo novo aponta para o mesmo trabalho (ou não havia trabalho)
    if ramo and not o_que_falta_entrar(ramo):
        git("branch", "-D", ramo)
        return ""
    return ramo


def tirar_copias_orfas(falar):
    """Tira as cópias de candidata que ninguém usa mais, sem perder trabalho e sem calar. A que a esteira criou e cuja pasta sumiu perde o
    sinal (e o ramo, se não tem commits). A que não tem trabalho sai. A que tem trabalho e parou (há HORAS_PARADA horas; com a Camada 3
    aberta, há `primeira_versao_max`, porque as candidatas estão trabalhando) tem o trabalho guardado num ramo e a pasta sai. Toda cópia que
    devia sair e não saiu vira uma linha com o motivo. No fim, o trabalho guardado que ainda não entrou é lembrado. Devolve os nomes das que saíram."""
    do_claude_code = copias_do_claude_code()
    if not copias_registradas() and not do_claude_code and not ramos_guardados():
        return []
    achados = []
    with TravaDasCopias():
        terceira_aberta = terceira_camada_aberta()
        horas = prazo_das_copias_horas() if terceira_aberta else HORAS_PARADA
        for nome, sinal in copias_registradas().items():
            copia, ramo_da_copia, base = os.path.join(RAIZ, PASTA_DAS_COPIAS, nome), sinal.get("ramo") or "worktree-" + nome, sinal.get("base") or ""
            onde = "%s/%s" % (PASTA_DAS_COPIAS, nome)
            if not os.path.lexists(copia):
                git("worktree", "prune")
                tirar_ramo_da_copia(ramo_da_copia, base, falar)
            elif os.path.islink(copia):
                falar("- A cópia %s é um atalho (link) para outra pasta: o Delta-11 não mexe nela. CRONOS: veja com o dono o que é, e tire o atalho." % onde)
                continue
            elif git("status", "--porcelain", "--untracked-files=all", cwd=copia)[1].strip() or git("rev-parse", "HEAD", cwd=copia)[1].strip() != base:
                if not parada_ha_tempo(copia, horas):
                    if not terceira_aberta:
                        falar("- A cópia %s (criada pela esteira) tem trabalho e nenhuma Camada 3 está aberta: `sh esteira <construtor> --descartar %s` "
                              "guarda as linhas e a apaga." % (onde, onde))
                    continue
                ramo_guardado = guardar_no_ramo_e_tirar(copia, nome, falar)
                if ramo_guardado is None:
                    continue
                if ramo_guardado:
                    falar("- A cópia %s estava parada: o trabalho dela ficou no ramo %s e a pasta saiu." % (onde, ramo_guardado))
            elif terceira_aberta and not parada_ha_tempo(copia, horas):
                continue  # acabou de nascer: a candidata ainda vai trabalhar nela
            else:
                codigo, motivo = git_e_o_motivo("worktree", "remove", copia)
                if codigo != 0:
                    falar("- A cópia %s não tem trabalho e a pasta não saiu (%s). O Delta-11 tenta de novo na próxima abertura de conversa." % (onde, motivo))
                    continue
                tirar_ramo_da_copia(ramo_da_copia, base, falar)
            try:
                os.remove(sinal_da_copia(nome))
            except OSError:
                pass
            achados.append(nome)
            falar("tirou a cópia órfã %s (criada pela esteira)" % onde)
        for nome, copia in do_claude_code.items():
            if not parada_ha_tempo(copia, horas):
                continue
            ramo_guardado = guardar_no_ramo_e_tirar(copia, nome, falar)
            if ramo_guardado is None:
                continue
            git("worktree", "prune")
            achados.append(nome)
            falar("- A cópia %s/%s estava parada: %s" % (PASTA_DAS_COPIAS, nome, "o trabalho dela ficou no ramo %s e a pasta saiu." % ramo_guardado
                                                          if ramo_guardado else "não tinha trabalho novo, e a pasta saiu."))
        varrer_os_guardados(falar)
    return achados


def copiar_o_que_o_worktreeinclude_manda(copia):
    """Como o Claude Code: só o que casa com um padrão de `.worktreeinclude` (sintaxe do .gitignore) E o git ignora (o `.env`) vai para a cópia."""
    if not os.path.isfile(os.path.join(RAIZ, ".worktreeinclude")):
        return
    casam = [a for a in git("ls-files", "-z", "--others", "--ignored", "--exclude-from=.worktreeinclude")[1].split("\0") if a]
    ignorados = {a for a in git("check-ignore", "-z", "--stdin", entrada="\0".join(casam) + "\0")[1].split("\0") if a} if casam else set()
    for a in sorted(ignorados):
        dado = PurePosixPath(a)
        origem, alvo = os.path.join(RAIZ, a), os.path.join(copia, a)
        if dado.is_absolute() or ".." in dado.parts or dado.parts[0] == ".git" or os.path.islink(origem) or not os.path.isfile(origem):
            continue
        os.makedirs(os.path.dirname(alvo), exist_ok=True)
        shutil.copy2(origem, alvo, follow_symlinks=False)


def comando_nova_copia(papel, resto):
    """`sh esteira <papel> --nova-copia <nome>`: a cópia isolada de uma candidata, como a do Claude Code. Devolve o caminho (`.claude/worktrees/<nome>`)."""
    if len(resto) != 1:
        recusar("uso: sh esteira <papel> --nova-copia <nome> (um nome só, de letras, números e hífen)")
    nome = resto[0]
    if papel not in quem_cria_copias():
        recusar("o %s não cria cópias de candidata: quem as chama é %s (rotas.md)" % (papel or "(sem nome)", ", ".join(sorted(quem_cria_copias())) or "ninguém"))
    if PARTIU_DE != RAIZ or git("rev-parse", "--git-dir")[1].strip() != git("rev-parse", "--git-common-dir")[1].strip():
        recusar("a cópia nasce na raiz da pasta principal do produto: a esteira foi chamada de outro lugar (%s)" % PARTIU_DE)
    if not NOME_DE_COPIA.fullmatch(nome):
        recusar("o nome da cópia tem só letras, números e hífen (sem começar por hífen, até 63 caracteres): '%s' não serve" % nome[:40])
    for pasta in (os.path.join(RAIZ, ".claude"), os.path.join(RAIZ, PASTA_DAS_COPIAS)):
        if os.path.islink(pasta):
            recusar("%s é um atalho (link): a esteira não cria cópia por ele" % os.path.relpath(pasta, RAIZ))
    head = head_atual()
    ramo_da_copia, copia = "worktree-" + nome, os.path.join(RAIZ, PASTA_DAS_COPIAS, nome)
    with TravaDasCopias():  # a conferência também passa uma por vez: duas conferências juntas pegavam a trava da esteira e uma via a outra como "esteira ocupada"
        conferir_que_a_esteira_esta_livre()
        tirar_copias_orfas(dizer)
        conferir_o_teto_de_copias()
        existentes = [n.lower() for n in os.listdir(os.path.join(RAIZ, PASTA_DAS_COPIAS))] if os.path.isdir(os.path.join(RAIZ, PASTA_DAS_COPIAS)) else []
        ramos = [r.lower() for r in git("for-each-ref", "--format=%(refname:short)", "refs/heads/")[1].split()]
        if nome.lower() in existentes or os.path.lexists(copia) or ramo_da_copia.lower() in ramos or nome.lower() in (n.lower() for n in copias_registradas()):
            recusar("já existe uma cópia, um ramo ou um sinal chamado '%s': escolha outro nome (há disco que não diferencia maiúsculas, como o do Mac e o do Windows)" % nome)
        codigo, saida = rodar(["git", "worktree", "add", "-q", "-b", ramo_da_copia, copia, head])
        if codigo != 0:
            git("worktree", "remove", "--force", copia)
            shutil.rmtree(copia, ignore_errors=True)
            git("worktree", "prune")
            git("branch", "-D", ramo_da_copia)
            recusar("não consegui criar a cópia: %s" % ultima_linha(saida))
        try:
            copiar_o_que_o_worktreeinclude_manda(copia)
            gravar_o_sinal_da_copia(nome, ramo_da_copia, head, papel)
        except (OSError, ValueError) as erro:  # a cópia pela metade não fica
            git("worktree", "remove", "--force", copia)
            shutil.rmtree(copia, ignore_errors=True)
            git("worktree", "prune")
            git("branch", "-D", ramo_da_copia)
            recusar("não consegui terminar a cópia (%s: %s)" % (type(erro).__name__, erro))
    dizer("cópia criada: %s/%s (ramo %s, a partir de %s)" % (PASTA_DAS_COPIAS, nome, ramo_da_copia, head[:10]))
    dizer("CAMINHO: %s/%s" % (PASTA_DAS_COPIAS, nome))
    raise Pronto()


def comando_retomar(papel, resto):
    """`sh esteira cronos --retomar <ramo guardado>`: o trabalho que ficou num ramo quando a pasta da cópia saiu volta a ser uma cópia em
    `.claude/worktrees/<nome>`, e daí segue o caminho de toda candidata: `--copia` entrega, `--descartar` guarda as linhas e apaga."""
    if len(resto) != 1:
        recusar("uso: sh esteira cronos --retomar <ramo guardado> (um ramo só; o aviso de abertura diz quais há)")
    ramo = resto[0]
    if papel not in quem_cria_copias():
        recusar("o %s não retoma trabalho guardado: quem o traz de volta é %s (rotas.md)" % (papel or "(sem nome)", ", ".join(sorted(quem_cria_copias())) or "ninguém"))
    if PARTIU_DE != RAIZ or git("rev-parse", "--git-dir")[1].strip() != git("rev-parse", "--git-common-dir")[1].strip():
        recusar("o trabalho guardado volta na raiz da pasta principal do produto: a esteira foi chamada de outro lugar (%s)" % PARTIU_DE)
    for pasta in (os.path.join(RAIZ, ".claude"), os.path.join(RAIZ, PASTA_DAS_COPIAS)):
        if os.path.islink(pasta):
            recusar("%s é um atalho (link): a esteira não cria cópia por ele" % os.path.relpath(pasta, RAIZ))
    with TravaDasCopias():
        conferir_que_a_esteira_esta_livre()
        git("worktree", "prune")
        guardados = ramos_guardados()
        if ramo not in guardados:
            recusar("não há trabalho guardado no ramo '%s': %s" % (ramo[:80], "os que há são " + nomes_curtos(guardados) if guardados else "não há nenhum ramo guardado"))
        nome = ramo.split("/", 1)[1] if "/" in ramo else ramo[len("worktree-"):]
        if not NOME_DE_COPIA.fullmatch(nome):
            recusar("o ramo %s não vira nome de cópia (só letras, números e hífen, até 63 caracteres)" % ramo[:80])
        copia = os.path.join(RAIZ, PASTA_DAS_COPIAS, nome)
        existentes = [n.lower() for n in os.listdir(os.path.join(RAIZ, PASTA_DAS_COPIAS))] if os.path.isdir(os.path.join(RAIZ, PASTA_DAS_COPIAS)) else []
        if nome.lower() in existentes or os.path.lexists(copia) or nome.lower() in (n.lower() for n in copias_registradas()):
            recusar("já existe uma cópia chamada '%s': feche-a antes (`--copia` ou `--descartar`) e retome de novo" % nome)
        conferir_o_teto_de_copias()
        base = git("merge-base", ramo, "HEAD")[1].strip()
        if not base:
            recusar("o ramo %s não saiu do que está aqui (nada em comum na história): não dá para retomar" % ramo)
        codigo, saida = rodar(["git", "worktree", "add", "-q", copia, ramo])
        try:
            if codigo != 0:
                raise ValueError(ultima_linha(saida))
            copiar_o_que_o_worktreeinclude_manda(copia)
            gravar_o_sinal_da_copia(nome, ramo, base, papel)
        except (OSError, ValueError) as erro:  # a cópia pela metade não fica; o ramo, com o trabalho, fica
            git("worktree", "remove", "--force", copia)
            shutil.rmtree(copia, ignore_errors=True)
            git("worktree", "prune")
            recusar("não consegui retomar o ramo %s (%s); o trabalho continua guardado nele" % (ramo, erro))
    dizer("cópia retomada: %s/%s (ramo %s)" % (PASTA_DAS_COPIAS, nome, ramo))
    dizer("CAMINHO: %s/%s" % (PASTA_DAS_COPIAS, nome))
    raise Pronto()


# ---------------------------------------------------------------- uma entrega
# --- manifestos de dependências: início (funções puras: só re, json, os, hashlib e recusar; o teste dos leitores roda este trecho sozinho)
MANIFESTO_MAX = 512 * 1024
FORA_DO_REGISTRO = "(git)"
REGISTRO_DO_MANIFESTO = {
    "package.json": "npm", "requirements.txt": "pypi", "pyproject.toml": "pypi", "cargo.toml": "cargo", "go.mod": "go",
    "pom.xml": "maven", "build.gradle": "maven", "build.gradle.kts": "maven", "libs.versions.toml": "maven",
    "packages.config": "nuget", "directory.packages.props": "nuget", "directory.build.props": "nuget",
    "gemfile": "rubygems", "composer.json": "packagist", "pubspec.yaml": "pub",
}
REGISTRO_PELO_FINAL = {".csproj": "nuget", ".fsproj": "nuget", ".vbproj": "nuget", ".gemspec": "rubygems"}
CAMPO_DO_TOML = re.compile(r"""([A-Za-z0-9_.-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|(true|false))""")
CABECALHO_DO_TOML = re.compile(r"\[\[?\s*(.+?)\s*\]\]?")
TEXTO_ENTRE_ASPAS = re.compile(r""""([^"]*)"|'([^']*)'""")
SECAO_DO_CARGO = re.compile(r"(?:(?:^|\.)(?:dev-|build-)?dependencies|^patch\.[\w-]+)(?:\.([A-Za-z0-9_-]+))?$")
SECAO_DO_POETRY = re.compile(r"^tool\.poetry\.(?:group\.[A-Za-z0-9_-]+\.)?(?:dev-)?dependencies(?:\.([A-Za-z0-9_.-]+))?$")
REQUISITO_DO_PYTHON = re.compile(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*(.*)$")
COORDENADA_DO_GRADLE = re.compile(r"""(["'])([A-Za-z0-9][A-Za-z0-9_.-]*):([A-Za-z0-9][A-Za-z0-9_.-]*)(?::([^"':@]*))?(?:[:@][^"']*)?\1""")
VERSAO_DO_PROPRIO_PROJETO = re.compile(r"\$\{(?:project|pom)\.(?:parent\.)?version\}")
FONTE_DE_FORA_NO_RUBY = re.compile(r"\b(?:git|github|gitlab|bitbucket|gist|source)\s*:|:(?:git|github|gitlab|bitbucket|gist|source)\s*=>")


def nome_do_arquivo(caminho):
    return caminho.replace("\\", "/").rsplit("/", 1)[-1].lower()


def registro_do_manifesto(caminho):
    """O registro de pacotes de um manifesto de dependências, pelo nome do arquivo; None quando o arquivo não é manifesto."""
    nome = nome_do_arquivo(caminho)
    if nome in REGISTRO_DO_MANIFESTO:
        return REGISTRO_DO_MANIFESTO[nome]
    if re.fullmatch(r"requirements[-_.][a-z0-9_.-]+\.txt", nome):
        return "pypi"
    for final, registro in REGISTRO_PELO_FINAL.items():
        if nome.endswith(final):
            return registro
    return None


def nome_no_registro(registro, nome):
    nome = nome.strip().lower()
    return re.sub(r"[-_.]+", "-", nome) if registro == "pypi" else nome


def para_a_tela(texto, limite=80):
    """O nome e a versão vêm do manifesto, que o agente escreve: na tela só vai a lista curta de letras e sinais."""
    return re.sub(r"[^A-Za-z0-9_.@/:+~^<>=*, ()\[\]-]", "?", str(texto))[:limite]


def guardar(pecas, nome, versao):
    """Anota a peça; o mesmo nome com outra versão fica anotado à parte (as duas são conferidas)."""
    while nome in pecas and pecas[nome] != versao:
        nome += " "
    pecas[nome] = versao


def ilegivel(pecas, trecho, linha):
    """O que o leitor não soube ler entra como item à parte (a chave não mostra o conteúdo): a conferência o recusa às claras."""
    pecas["?" + hashlib.sha256(str(trecho).encode("utf-8", "replace")).hexdigest()[:12]] = str(linha)


def sem_comentario(linha, marca="#"):
    """A linha sem o comentário e o saldo de colchetes e chaves abertos, sem olhar dentro das aspas."""
    aspas, saldo, i = "", 0, 0
    while i < len(linha):
        c = linha[i]
        if aspas:
            if c == "\\" and aspas == '"':
                i += 1
            elif c == aspas:
                aspas = ""
        elif c in "\"'":
            aspas = c
        elif linha.startswith(marca, i):
            return linha[:i], saldo
        elif c in "[{":
            saldo += 1
        elif c in "]}":
            saldo -= 1
        i += 1
    return linha, saldo


def sem_trecho(texto, padrao):
    """Apaga os trechos e mantém as quebras de linha (o número da linha continua valendo)."""
    return re.sub(padrao, lambda m: "\n" * m.group(0).count("\n"), texto, flags=re.S | re.I)


def linha_de(texto, posicao):
    return texto.count("\n", 0, posicao) + 1


def linhas_do_toml(texto):
    """(número da primeira linha, linha lógica): o valor que ocupa várias linhas vira uma linha só, até os colchetes fecharem."""
    junta, inicio, saldo = "", 0, 0
    for numero, linha in enumerate(texto.splitlines(), 1):
        limpa, aberto = sem_comentario(linha)
        if not junta:
            inicio = numero
        junta = (junta + " " + limpa.strip()).strip()
        saldo += aberto
        if saldo <= 0:
            if junta:
                yield inicio, junta
            junta, saldo = "", 0
    if junta:
        yield inicio, junta


def campos_do_toml(valor):
    return {m.group(1): m.group(2) if m.group(2) is not None else m.group(3) if m.group(3) is not None else m.group(4)
            for m in CAMPO_DO_TOML.finditer(valor)}


def texto_simples(valor):
    """O texto de um valor que é só um texto entre aspas; None quando o valor é outra coisa."""
    m = TEXTO_ENTRE_ASPAS.fullmatch(valor.strip())
    return None if not m else m.group(1) if m.group(1) is not None else m.group(2)


def versao_da_tabela(campos):
    """A versão de uma peça escrita como tabela: fora do registro, pasta do próprio produto, só o nome (None), a versão, ou ilegível."""
    if any(c in campos for c in ("git", "url", "registry", "registry-index", "source")):
        return FORA_DO_REGISTRO
    if "path" in campos:
        return "(local)"
    if campos.get("workspace") == "true":
        return None
    return campos["version"] if "version" in campos else "?"


def fechar_tabela(pecas, nome, campos, numero, fora):
    nome, versao = campos.get("package", nome), versao_da_tabela(campos)
    if nome in fora or versao == "(local)":
        return
    if versao == "?":
        ilegivel(pecas, nome, numero)
    else:
        guardar(pecas, nome, versao)


def pecas_de_tabelas(texto, secao_de_pecas, fora=()):
    """Cargo.toml e a parte do Poetry no pyproject.toml. As formas: nome = "versão"; nome = { ... }; nome.version = "..."; e a
    tabela [dependencies.nome]."""
    pecas, tabelas, vale, dona = {}, {}, False, None
    for numero, linha in linhas_do_toml(texto):
        cabecalho = CABECALHO_DO_TOML.fullmatch(linha)
        if cabecalho:
            m = secao_de_pecas.search(cabecalho.group(1).replace('"', "").replace("'", ""))
            vale, dona = bool(m), (m.group(1) if m else None)
            if dona:
                tabelas.setdefault(dona, [numero, {}])
            continue
        if not vale:
            continue
        m = re.match(r"""(["']?)([A-Za-z0-9_.-]+?)\1\s*=\s*(.+)$""", linha)
        if not m:
            ilegivel(pecas, linha, numero)
            continue
        com_aspas, chave, valor = m.group(1), m.group(2), m.group(3).strip()
        if dona:
            tabelas[dona][1].update(campos_do_toml(linha))
        elif not com_aspas and "." in chave:
            nome, _, campo = chave.rpartition(".")
            tabelas.setdefault(nome, [numero, {}])[1].update(campos_do_toml(campo + " = " + valor))
        elif valor.startswith("{"):
            fechar_tabela(pecas, chave, campos_do_toml(valor), numero, fora)
        elif texto_simples(valor) is None:
            ilegivel(pecas, linha, numero)
        elif chave not in fora:
            guardar(pecas, chave, texto_simples(valor))
    for nome, (numero, campos) in tabelas.items():
        fechar_tabela(pecas, nome, campos, numero, fora)
    return pecas


def peca_do_requisito(texto):
    """Um requisito do Python (PEP 508): (nome, versão como está escrita); None quando não dá para ler."""
    m = REQUISITO_DO_PYTHON.match(texto)
    if not m:
        return None
    resto = re.split(r"\s--hash\b", m.group(2).split(";", 1)[0], maxsplit=1)[0].strip().rstrip("\\").strip()
    if resto.startswith("@"):
        return m.group(1), FORA_DO_REGISTRO
    if resto.startswith("(") and resto.endswith(")"):
        resto = resto[1:-1].strip()
    exata = re.fullmatch(r"==\s*([^\s,*]+)", resto)
    return m.group(1), exata.group(1) if exata else resto


def pecas_dos_requisitos(texto):
    pecas = {}
    for numero, linha in enumerate(texto.splitlines(), 1):
        linha = linha.split("#", 1)[0].strip().rstrip("\\").strip()
        if not linha:
            continue
        if linha.startswith("-"):
            outro = re.fullmatch(r"(?:-r|--requirement|-c|--constraint)[\s=]+(\S+)", linha)
            if linha.startswith("--hash") or re.fullmatch(r"(?:-e|--editable)\s+\.{1,2}(?:/\S*)?", linha) \
                    or (outro and registro_do_manifesto(outro.group(1)) == "pypi"):
                continue  # o resumo de conferência do pacote, o próprio produto, ou outro manifesto que a esteira também confere
            ilegivel(pecas, linha, numero)  # outro servidor, endereço direto ou arquivo que a esteira não confere
            continue
        peca = peca_do_requisito(linha)
        if peca:
            guardar(pecas, *peca)
        else:
            ilegivel(pecas, linha, numero)
    return pecas


def pecas_do_pyproject(texto):
    pecas, secao = pecas_de_tabelas(texto, SECAO_DO_POETRY, fora=("python",)), ""
    for numero, linha in linhas_do_toml(texto):
        cabecalho = CABECALHO_DO_TOML.fullmatch(linha)
        if cabecalho:
            secao = cabecalho.group(1).replace('"', "").replace("'", "")
            continue
        m = re.match(r"""["']?([A-Za-z0-9_.-]+)["']?\s*=\s*(.+)$""", linha)
        if not m:
            continue
        chave, valor = m.group(1), m.group(2).strip()
        if not (secao == "project" and (chave == "dependencies" or chave.startswith("optional-dependencies."))
                or secao in ("project.optional-dependencies", "dependency-groups")
                or secao == "tool.uv" and chave == "dev-dependencies"):
            continue
        if not valor.startswith("["):
            ilegivel(pecas, linha, numero)
            continue
        for a, b in TEXTO_ENTRE_ASPAS.findall(re.sub(r"\{[^{}]*\}", "", valor)):
            peca = peca_do_requisito(a or b)
            if peca:
                guardar(pecas, *peca)
            else:
                ilegivel(pecas, a or b, numero)
    return pecas


def pecas_do_go(texto):
    pecas, bloco = {}, ""
    for numero, crua in enumerate(texto.splitlines(), 1):
        indireta = "// indirect" in crua
        linha = sem_comentario(crua, "//")[0].strip()
        if not linha:
            continue
        if bloco:
            if linha == ")":
                bloco = ""
                continue
            verbo, resto = bloco, linha
        else:
            m = re.match(r"([a-z]+)\s*(.*)$", linha)
            if not m:
                ilegivel(pecas, linha, numero)
                continue
            verbo, resto = m.group(1), m.group(2).strip()
            if resto == "(":
                bloco = verbo
                continue
        if verbo == "require" and not indireta:
            partes = [parte.strip('"') for parte in resto.split()]
            if len(partes) == 2:
                guardar(pecas, partes[0], partes[1])
            else:
                ilegivel(pecas, resto, numero)
        elif verbo == "replace":
            alvo = [parte.strip('"') for parte in resto.split("=>", 1)[1].split()] if "=>" in resto else []
            if len(alvo) == 2:
                guardar(pecas, alvo[0], alvo[1])
            elif len(alvo) != 1:  # com um só pedaço, o alvo é uma pasta do próprio produto
                ilegivel(pecas, resto, numero)
    return pecas


def pecas_do_maven(texto):
    for padrao in (r"<!--.*?-->", r"<exclusions\b.*?</exclusions\s*>", r"<build\b.*?</build\s*>", r"<reporting\b.*?</reporting\s*>"):
        texto = sem_trecho(texto, padrao)
    propriedades = {}
    for bloco in re.findall(r"<properties\b[^>]*>(.*?)</properties\s*>", texto, flags=re.S):
        propriedades.update({n: v.strip() for n, v in re.findall(r"<([A-Za-z0-9_.-]+)>([^<]*)</\1\s*>", bloco)})

    def resolver(valor):
        for _ in range(5):
            if not valor or "${" not in valor:
                break
            valor = re.sub(r"\$\{([^}]+)\}", lambda p: propriedades.get(p.group(1), p.group(0)), valor)
        return valor

    sem_as_pecas = re.sub(r"<(dependencies|dependencyManagement)\b.*?</\1\s*>", "", texto, flags=re.S)
    proprios = set(re.findall(r"<groupId>\s*([^<]*?)\s*</groupId\s*>", sem_as_pecas))
    proprios.update(("${project.groupId}", "${pom.groupId}", "${project.parent.groupId}"))
    pecas, sem_versao = {}, []
    for m in re.finditer(r"<(repositories|pluginRepositories)\b[^>]*>(.*?)</\1\s*>", texto, flags=re.S):
        if m.group(2).strip():  # outro endereço de onde baixar: a porta de fora só confere o registro de pacotes oficial
            ilegivel(pecas, " ".join(m.group(2).split()), linha_de(texto, m.start()))
    for m in re.finditer(r"<dependency\b[^>]*>(.*?)</dependency\s*>", texto, flags=re.S):
        def campo(nome):
            achado = re.search(r"<%s>\s*([^<]*?)\s*</%s\s*>" % (nome, nome), m.group(1))
            return achado.group(1) if achado else ""
        numero, grupo_escrito, versao_escrita = linha_de(texto, m.start()), campo("groupId"), campo("version")
        grupo, artefato, versao = resolver(grupo_escrito), resolver(campo("artifactId")), resolver(versao_escrita)
        if not grupo or not artefato or "${" in grupo + artefato:
            ilegivel(pecas, " ".join(m.group(1).split()), numero)
            continue
        nome = grupo + ":" + artefato
        if campo("systemPath"):
            guardar(pecas, nome, FORA_DO_REGISTRO)
        elif VERSAO_DO_PROPRIO_PROJETO.fullmatch(versao_escrita) and (grupo_escrito in proprios or grupo in proprios):
            continue  # módulo irmão, do próprio produto
        elif "${" in versao:
            ilegivel(pecas, nome, numero)
        elif not versao:
            sem_versao.append(nome)
        else:
            guardar(pecas, nome, versao)
    for nome in sem_versao:
        pecas.setdefault(nome, "")
    return pecas


def pecas_do_gradle(texto):
    texto = sem_trecho(texto, r"/\*.*?\*/")
    pecas, fundo, piso = {}, 0, None
    for numero, crua in enumerate(texto.splitlines(), 1):
        linha, saldo = sem_comentario(crua, "//")
        if piso is None and re.search(r"\bdependencies\s*\{", linha):
            piso = fundo
        fundo += saldo
        if piso is None:
            continue
        achou = False
        for m in COORDENADA_DO_GRADLE.finditer(linha):
            achou = True
            if "$" in m.group(0):
                ilegivel(pecas, m.group(0), numero)
            else:
                guardar(pecas, m.group(2) + ":" + m.group(3), m.group(4) or "")
        campos = {c: a or b for c, a, b in re.findall(r"""\b(group|name|version)\s*[:=]\s*(?:"([^"]*)"|'([^']*)')""", linha)}
        if not achou and "group" in campos and "name" in campos:
            achou = True
            if "$" in "".join(campos.values()):
                ilegivel(pecas, linha.strip(), numero)
            else:
                guardar(pecas, campos["group"] + ":" + campos["name"], campos.get("version", ""))
        if not achou and any("$" in (a or b) and ":" in (a or b) for a, b in TEXTO_ENTRE_ASPAS.findall(linha)):
            ilegivel(pecas, linha.strip(), numero)
        if fundo <= piso:
            piso = None
    return pecas


def pecas_do_catalogo(texto):
    """O catálogo de versões do Gradle (libs.versions.toml): as seções [versions] e [libraries]."""
    pecas, versoes, secao, itens = {}, {}, "", []
    for numero, linha in linhas_do_toml(texto):
        cabecalho = CABECALHO_DO_TOML.fullmatch(linha)
        if cabecalho:
            secao = cabecalho.group(1)
            continue
        m = re.match(r"""["']?([A-Za-z0-9_.-]+)["']?\s*=\s*(.+)$""", linha)
        if secao == "versions" and m and texto_simples(m.group(2)) is not None:
            versoes[m.group(1)] = texto_simples(m.group(2))
        elif secao == "libraries":
            itens.append((numero, m.group(2).strip() if m else None, linha))
    for numero, valor, linha in itens:
        if valor is None:
            ilegivel(pecas, linha, numero)
            continue
        if texto_simples(valor) is not None:
            partes = texto_simples(valor).split(":")
            if len(partes) in (2, 3) and all(partes):
                guardar(pecas, partes[0] + ":" + partes[1], partes[2] if len(partes) == 3 else "")
            else:
                ilegivel(pecas, linha, numero)
            continue
        campos = campos_do_toml(valor)
        modulo = campos.get("module") or ("%s:%s" % (campos["group"], campos["name"]) if "group" in campos and "name" in campos else "")
        referencia = campos.get("version.ref") or campos.get("ref")
        versao = versoes.get(referencia) if referencia else campos.get("version") or campos.get("strictly") or campos.get("require") or ""
        if modulo.count(":") != 1 or versao is None:
            ilegivel(pecas, linha, numero)
        else:
            guardar(pecas, modulo, versao)
    return pecas


def pecas_do_dotnet(texto):
    texto, pecas = sem_trecho(texto, r"<!--.*?-->"), {}
    for m in re.finditer(r"<(PackageReference|PackageVersion|GlobalPackageReference|package)\b([^>]*?)(?:/>|>(.*?)</\1\s*>)", texto, flags=re.S | re.I):
        atributos = {n.lower(): a if a else b for n, a, b in re.findall(r"""([A-Za-z]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""", m.group(2))}
        numero, nomes = linha_de(texto, m.start()), atributos.get("include") or atributos.get("update") or atributos.get("id")
        if not nomes:
            if "remove" not in atributos:
                ilegivel(pecas, " ".join(m.group(0).split()), numero)
            continue
        filho = re.search(r"<Version>\s*([^<]*?)\s*</Version\s*>", m.group(3) or "", flags=re.I)
        versao = atributos.get("versionoverride") or atributos.get("version") or (filho.group(1) if filho else None)
        if any(marca in nomes + (versao or "") for marca in ("$(", "@(")):
            ilegivel(pecas, " ".join(m.group(0).split()), numero)
            continue
        for nome in nomes.split(";"):
            if nome.strip():
                guardar(pecas, nome.strip(), versao)  # sem versão (None): ela mora no Directory.Packages.props, conferido também
    return pecas


def pecas_do_ruby(texto):
    pecas = {}
    for numero, crua in enumerate(texto.splitlines(), 1):
        linha = sem_comentario(crua)[0].strip()
        fonte = re.match(r"""source\b\s*\(?\s*(["'])(.*?)\1""", linha)
        if fonte and fonte.group(2).rstrip("/") != "https://rubygems.org" or re.match(r"""(?:git|github|git_source)\b\s*\(?\s*[:"']""", linha):
            ilegivel(pecas, linha, numero)  # outro endereço de onde baixar
            continue
        m = re.match(r"""(?:gem|[A-Za-z_]\w*\.add(?:_runtime|_development)?_dependency)\b\s*\(?\s*(.*)$""", linha)
        if not m:
            continue
        cabeca = re.match(r"""(["'])((?:(?!\1).)*)\1""", m.group(1))
        if not cabeca or "#{" in cabeca.group(2):
            ilegivel(pecas, linha, numero)
            continue
        nome, resto = cabeca.group(2), m.group(1)[cabeca.end():]
        if re.search(r"\bpath\s*:|:path\s*=>", resto):
            continue
        if FONTE_DE_FORA_NO_RUBY.search(resto):
            guardar(pecas, nome, FORA_DO_REGISTRO)
            continue
        versoes = []
        for parte in resto.lstrip(" ,").split(","):
            versao = texto_simples(parte.strip().rstrip(")").strip())
            if versao is None:
                break
            versoes.append(versao.strip())
        guardar(pecas, nome, ", ".join(versoes))
    return pecas


def pecas_do_dart(texto):
    pecas, vale, nivel, atual = {}, False, None, None

    def fechar():
        if atual:
            nome, campos = atual
            if not ("sdk" in campos or "path" in campos):
                guardar(pecas, nome, FORA_DO_REGISTRO if "git" in campos or "hosted" in campos else campos.get("version", ""))

    for numero, crua in enumerate(texto.splitlines(), 1):
        linha = sem_comentario(crua)[0].rstrip()
        if not linha.strip():
            continue
        recuo = len(linha) - len(linha.lstrip())
        if recuo == 0:
            fechar()
            vale, nivel, atual = linha.strip() in ("dependencies:", "dev_dependencies:", "dependency_overrides:"), None, None
            continue
        if not vale:
            continue
        m = re.match(r"""\s*["']?([A-Za-z0-9_.-]+)["']?\s*:\s*(.*)$""", linha)
        if not m:
            ilegivel(pecas, linha, numero)
            continue
        chave, valor = m.group(1), m.group(2).strip()
        nivel = recuo if nivel is None else nivel
        if recuo > nivel:
            if atual:
                atual[1][chave] = valor.strip("\"'")
            continue
        fechar()
        atual = None
        if valor.startswith("{"):
            atual = (chave, {c: v.strip().strip("\"'") for c, v in re.findall(r"([A-Za-z_]+)\s*:\s*([^,{}]*)", valor)})
        elif not valor:
            atual = (chave, {})
        else:
            guardar(pecas, chave, valor.strip("\"'"))
    fechar()
    return pecas


LEITOR_DO_MANIFESTO = {
    "requirements.txt": pecas_dos_requisitos, "pyproject.toml": pecas_do_pyproject, "go.mod": pecas_do_go, "pom.xml": pecas_do_maven,
    "cargo.toml": lambda texto: pecas_de_tabelas(texto, SECAO_DO_CARGO), "build.gradle": pecas_do_gradle,
    "build.gradle.kts": pecas_do_gradle, "libs.versions.toml": pecas_do_catalogo, "pubspec.yaml": pecas_do_dart,
}
LEITOR_DO_REGISTRO = {"pypi": pecas_dos_requisitos, "nuget": pecas_do_dotnet, "rubygems": pecas_do_ruby}


def nomes_e_versoes(caminho, texto):
    """As peças que um manifesto de dependências declara: {nome: versão como está escrita}. A versão None diz que só o nome se
    confere; FORA_DO_REGISTRO, que a peça não vem do registro de pacotes; a chave que começa com "?" é o que o leitor não soube
    ler. Arquivo que não é manifesto de nenhum registro conhecido devolve vazio."""
    nome, registro = nome_do_arquivo(caminho), registro_do_manifesto(caminho)
    if not texto or not registro:
        return {}
    if nome in ("package.json", "composer.json"):
        try:
            dados = json.loads(texto)
        except ValueError:
            dados = None
        if not isinstance(dados, dict):
            recusar("%s não é JSON válido" % caminho)
        pecas, chaves = {}, ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
        for chave in chaves if nome == "package.json" else ("require", "require-dev"):
            declaradas = dados.get(chave) or {}
            if not isinstance(declaradas, dict):
                recusar("%s não é JSON válido" % caminho)
            pecas.update({n: str(v) for n, v in declaradas.items() if nome == "package.json" or "/" in n})
        if nome == "composer.json" and dados.get("repositories"):  # outro endereço de onde baixar
            ilegivel(pecas, json.dumps(dados["repositories"], sort_keys=True), 1)
        return pecas
    try:
        return (LEITOR_DO_MANIFESTO.get(nome) or LEITOR_DO_REGISTRO[registro])(texto)
    except (ValueError, IndexError, KeyError, TypeError, AttributeError, re.error):
        recusar("%s: a esteira não conseguiu ler este manifesto de dependências" % caminho)


def versao_limpa(registro, versao):
    versao = versao.strip()
    return versao if registro == "npm" else re.sub(r"\+incompatible$", "", re.sub(r"^v(?=\d)", "", versao))


def versao_pedida(registro, versao):
    """A versão exata que o manifesto pede, pronta para comparar com a da lista. No Cargo, a versão sem o sinal de igual é um
    intervalo (vale como circunflexo): devolve None."""
    versao = versao.strip()
    if registro == "npm":
        return re.sub(r"^(?:npm:)?=?\s*", "", versao)
    if registro == "cargo":
        return versao_limpa(registro, versao[1:]) if versao.startswith("=") and not versao.startswith("==") else None
    versao = re.sub(r"^==?\s*", "", versao)
    entre_colchetes = re.fullmatch(r"\[([^,\[\]()\s]+)\]", versao)
    return versao_limpa(registro, entre_colchetes.group(1) if entre_colchetes else versao)


def ler_manifesto(caminho, nome):
    """O texto do manifesto que está na entrega. Atalho (link) e arquivo grande demais não são lidos: são recusados."""
    if os.path.islink(caminho):
        recusar("%s é um atalho (link): o manifesto de dependências tem de ser um arquivo de verdade" % nome)
    if not os.path.isfile(caminho):
        return ""
    if os.path.getsize(caminho) > MANIFESTO_MAX:
        recusar("%s passa de 512 KB: a esteira não confere manifesto de dependências desse tamanho" % nome)
    with open(caminho, encoding="utf-8", errors="replace") as f:
        return f.read()
# --- manifestos de dependências: fim


def conferir_pecas(arquivos, fonte, head):
    """Com a lista do programa de preparação (.delta-11/pecas/preparadas.json), um manifesto do produto só declara peça da lista,
    na versão exata dela; peça que já estava no manifesto antes desta entrega continua (a entrega não a acrescentou). Vale para o
    manifesto de dependências de cada registro de pacotes que a porta de fora confere; o que a esteira não sabe ler é recusado."""
    lista_arquivo = os.path.join(RAIZ, ".delta-11", "pecas", "preparadas.json")
    if not os.path.isfile(lista_arquivo):
        return
    try:
        with open(lista_arquivo, encoding="utf-8") as f:
            preparadas = json.load(f)
        loja, lista = str(preparadas.get("loja") or "").lower(), {}
        for p in preparadas.get("pecas", []):
            if not p.get("ja_vem"):
                registro = str(p.get("registro") or loja).lower()
                lista[(registro, nome_no_registro(registro, p["nome"]))] = str(p.get("versao") or "")
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        recusar(".delta-11/pecas/preparadas.json está ilegível: o CRONOS roda a preparação das peças de novo")
    for a in arquivos:
        registro = registro_do_manifesto(a)
        if not registro:
            continue
        agora = nomes_e_versoes(a, ler_manifesto(os.path.join(fonte, a), a))
        velho = conteudo_no(head, a) or b""
        try:
            antes = nomes_e_versoes(a, velho.decode("utf-8", "replace") if len(velho) <= MANIFESTO_MAX else "")
        except Recusa:
            antes = {}  # o que estava antes não se lia: a entrega inteira é conferida
        for nome, versao in agora.items():
            if nome in antes and (nome.startswith("?") or antes[nome] == versao):
                continue  # já estava assim antes desta entrega
            if nome.startswith("?"):
                recusar("%s declara algo que a esteira não sabe ler (linha %s): escreva cada dependência no próprio manifesto, com o "
                        "nome e a versão exata, vinda do registro de pacotes oficial" % (a, versao))
            chave, mostra = nome_no_registro(registro, nome), para_a_tela(nome.strip())
            fixada = lista.get((registro, chave), lista.get(("", chave)))
            if fixada is None:
                outros = sorted(r for r, n in lista if n == chave and r)
                if outros:
                    recusar("%s acrescenta a peça %s, que está na lista preparada, mas para outro registro de pacotes (%s): se ela faz "
                            "falta aqui, avise o CRONOS na sua linha (ele a prepara para o registro %s)" % (a, mostra, ", ".join(outros), registro))
                recusar("%s acrescenta a peça %s, que não está na lista preparada (.delta-11/pecas/preparadas.json): só entra a peça "
                        "preparada; se ela faz falta, avise o CRONOS na sua linha (ele a prepara, do cardápio ou pela porta de fora)" % (a, mostra))
            if versao == FORA_DO_REGISTRO:
                recusar("%s busca a peça %s fora do registro de pacotes (por git, endereço direto ou outro servidor): só entra a peça "
                        "do registro, na versão da lista preparada" % (a, mostra))
            if versao is None or not fixada:
                continue  # só o nome se confere: a versão mora em outro manifesto, ou a lista não fixa versão
            if versao_pedida(registro, versao) != versao_limpa(registro, fixada):
                dica = ' (no Cargo.toml a versão exata leva o sinal de igual: "=%s")' % para_a_tela(fixada) if registro == "cargo" else ""
                recusar("%s pede %s %s, e a lista preparada fixa a versão %s: use a versão exata da lista%s"
                        % (a, mostra, para_a_tela(versao), para_a_tela(fixada), dica))


def conferir_as_camadas_que_passaram(nomes):
    """A tranca de 05/12: enquanto uma camada que já passou deve o fruto pelas regras de agora (o projeto veio de uma versão anterior, ou
    pulou uma etapa), só entra entrega com a primeira dessas camadas reaberta. O SCOUT, que mantém no ar o que já está, não para."""
    if "scout" in nomes:
        return
    programa = os.path.join(RAIZ, ".claude/hooks/delta-11/conferencia.py")
    if not os.path.isfile(programa):  # falha fechada: sem a conferência, ninguém sabe se uma camada de antes deve
        recusar("falta a conferência por programa (.claude/hooks/delta-11/conferencia.py): o motor do Delta-11 não está instalado por inteiro "
                "(quem mantém o Delta-11 roda `instalar.py --atualizar <pasta do produto>`)")
    especificacao = importlib.util.spec_from_file_location("conferencia_da_esteira", programa)
    conferencia = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(conferencia)
    devendo = conferencia.camadas_que_devem(Path(RAIZ))
    if not devendo:
        return
    primeira = devendo[0][0]
    if any(re.fullmatch(r"camada-%d(?:-r[1-9][0-9]*)?" % primeira, c) for c in camadas_abertas()):
        return
    recusar("pelas regras de agora, faltam coisas numa camada que já passou: %s O ATLAS conta ao dono e reabre a Camada %d; até lá, só entra "
            "entrega nela" % (conferencia.dizer_o_que_devem(devendo), primeira))


def atualizacao_que_ainda_vem_para_ca():
    """A atualização do computador inteiro pedida a um ATLAS (o deste projeto ou o de outro) ainda roda e ainda não passou por aqui? Ela troca
    o motor desta pasta e grava no git dela, e o time de outro projeto não sabe que ela começou: a entrega espera. O estado fica na casa do
    Delta-11 (`portas-do-atlas.py` mexe nele a cada 2 segundos; calado há 2 minutos, ela foi interrompida e não segura ninguém). O projeto por
    onde ela já passou tem a marca da versão mais nova do que o começo dela, e entrega normalmente. Qualquer dúvida na leitura: não segura."""
    try:
        marca = os.path.getmtime(os.path.join(RAIZ, ".delta-11", "motor", "VERSAO"))
        especificacao = importlib.util.spec_from_file_location("carimbo_da_esteira", os.path.join(RAIZ, ".claude/hooks/delta-11/carimbo.py"))
        modulo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)
        estado = os.path.join(str(modulo.casa()), ".delta-11", "ultima-atualizacao-pelo-atlas.json")
        with open(estado, encoding="utf-8") as aberto:
            lido = json.load(aberto)
        return (isinstance(lido, dict) and not lido.get("terminou") and time.time() - os.path.getmtime(estado) < 120
                and marca < float(lido.get("comecou") or 0))
    except Exception:
        return False


def entregar(nomes, arquivos, fonte, apagar=(), candidata=None, base=None, dependencias=()):
    global ETAPA, O_RESTO_RODOU, FALHA_DAS_FOTOS
    if atualizacao_que_ainda_vem_para_ca():
        recusar("a atualização do Delta-11 está rodando neste computador e ainda não passou por este projeto (ela troca o motor desta pasta e grava "
                "no git dela). Nada entrou e nada se perdeu: o trabalho continua na pasta. Entregue de novo quando ela terminar; costuma levar de 10 "
                "a 30 minutos, e o ATLAS vê se terminou com `python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py atualizar --andamento`", limite=700)
    head = head_atual()
    ramo()
    conferir_as_camadas_que_passaram(nomes)
    arquivos = expandir([caminho_limpo(a) for a in arquivos], fonte)
    if not arquivos:
        recusar("nenhum arquivo entregue: sh esteira <nome> <arquivos>")
    arquivos = [caminho_limpo(a) for a in arquivos]
    acertar_o_que_ficou_velho(arquivos)
    parar = parar_do_dono()
    # a issue #16: na reabertura, só a correção dela entra; o trabalho que ela parou fica na pasta (o padronizador não mexe nesses arquivos, que
    # têm as duas mudanças: formatar a parte parada a misturaria na correção)
    na_foto = arquivos_na_foto(arquivos, nomes) if candidata is None and not parar else set()
    pedido_de_antes = candidata is None and not parar and arquivos_na_foto(arquivos) != na_foto
    problemas = juntar(lambda: conferir_arquivos(arquivos, fonte, head), lambda: conferir_donos(nomes, arquivos, fonte, parar, dependencias),
                       lambda: conferir_pecas(arquivos, fonte, head))
    so_apaga = parar and "back" in nomes and not any(os.path.lexists(os.path.join(fonte, a)) for a in arquivos)
    if not so_apaga:  # 12/12: a candidata também (antes, ela entrava sem passar pelo padronizador); nunca o arquivo que a entrega recusou acima
        padronizar(fonte, [a for a in arquivos if a not in na_foto
                           and not any(re.search(r"(?<![\w./-])" + re.escape(a) + r"(?![\w/-]|\.\w)", motivo) for motivo in problemas)])
    if problemas:
        if candidata is None:  # a conferência dos testes e do que sobe também diz o que achou, para o autor corrigir tudo de uma vez
            problemas += [m for m in juntar(lambda: conferir_testes(nomes, arquivos, fonte, head, parar),
                                            lambda: conferir_o_que_sobe(nomes, arquivos, fonte, head, segredos_do_produto())) if m not in problemas]
        recusar_todos(problemas)
    trazer_remoto()
    no_comeco = {a: conteudo_no(head_atual(), a) for a in arquivos}
    origem = fonte
    for tentativa in range(5):
        head = head_atual()
        if tentativa:
            dizer("outra mudança entrou antes do commit; confiro de novo sobre o que entrou")
            if candidata is None:
                mudou = [a for a in arquivos if conteudo_no(head, a) != no_comeco[a]]
                if mudou:
                    recusar("choque: %s mudou no que entrou enquanto esta entrega era conferida; junte as duas mudanças e entregue de novo" % ", ".join(mudou))
        if candidata:
            fonte = mesclar_candidata(candidata, arquivos, head, base)
        elif na_foto:
            fonte = separar_do_pendente(arquivos, head, nomes)
        problemas = juntar(lambda: conferir_testes(nomes, arquivos, fonte, head, parar),
                           lambda: conferir_o_que_sobe(nomes, arquivos, fonte, head, segredos_do_produto()))
        if problemas:
            recusar_todos(problemas)
        arvore = arvore_com(head, arquivos, fonte)
        if arvore == git("rev-parse", head + "^{tree}")[1].strip():
            recusar("nenhuma mudança nos arquivos entregues")
        if so_apaga:
            dizer("Parar do dono: a entrega que só apaga não monta, não testa nem publica")
            comandos, copia, bateria = {}, None, ""
        else:
            copia = montar_copia(arvore, os.path.join(RODADA, "copia"))
            comandos = comandos_de(copia)
            sistemas_do_produto(comandos)
            conferir_o_fluxo_do_github(copia)
            destino = testes_em_outro_computador()
            chave = chave_dos_testes(arvore, copia, destino)
            passaram = testes_ja_passaram(chave, copia)
            montar_e_testar(copia, comandos, so_montar=passaram, destino=destino)
            if testes_em_outro_computador() != destino:
                recusar("o destino dos testes mudou durante a entrega. Entregue de novo")
            if not passaram:
                guardar_os_testes_que_passaram(chave, copia)
            bateria = quando_os_testes_passaram(chave)
        novo = commitar(head, arvore, nomes, arquivos, fonte, copia=candidata, bateria=bateria)
        if novo is None:
            continue
        if pedido_de_antes:
            ETAPA = "tirar da foto da reabertura o que entrou"
            tirar_da_foto_o_entregue(arquivos, nomes)
        falha_das_fotos = None
        if copia and comandos.get("capturas"):
            ETAPA = "guardar as fotos das telas"
            try:
                guardar_as_capturas(copia, arvore)
            except Exception as erro:  # 27/12 (b): as fotos que quebram não barram o envio nem a publicação; o veredito diz no fim
                falha_das_fotos = erro
                FALHA_DAS_FOTOS = str(erro) if isinstance(erro, Recusa) else "defeito na esteira (%s: %s)" % (type(erro).__name__, " ".join(str(erro).split())[:200])
        if apagar:
            ETAPA = "fechar as cópias de candidata"
            guardar_linhas_e_apagar(apagar)
        registrar_avisos(arvore)
        ETAPA = "enviar ao remoto"
        enviado = enviar()
        if enviado:
            ETAPA = "conferir se o repositório ficou público"
            conferir_se_ficou_publico()
        ETAPA = "atualizar a cópia limpa"
        atualizar_copia_limpa(novo)
        if copia:
            ETAPA = "publicar"
            falta = falta_para_o_github(novo) if comandos.get("publicar") and not ENSAIO else ""
            if comandos.get("publicar") and not ENSAIO and not falta:
                if enviado:
                    deixar_a_publicacao_esperando(copia, comandos, novo)
                else:
                    dizer("ALERTA: não publiquei: o envio ao GitHub falhou, então o GitHub não pôde conferir este commit; a próxima entrega envia e publica tudo junto")
            elif falta and not liberado_sem_github():
                contar_o_resultado("ALERTA: não publiquei o commit %s: a publicação espera o teste do GitHub, e %s. Quando isso se resolver, a próxima "
                                   "entrega publica tudo junto. Se o dono insistir em publicar sem o teste, o ATLAS explica uma vez o que se perde e "
                                   "escreve %s" % (novo[:10], falta, LIBERADO_SEM_GITHUB))
            else:
                if falta:
                    dizer("o dono liberou publicar sem o teste do GitHub (%s): publico sem a conferência, porque %s" % (LIBERADO_SEM_GITHUB, falta))
                publicar(copia, comandos)
        if falha_das_fotos is not None:
            ETAPA, O_RESTO_RODOU = "guardar as fotos das telas", True
            raise falha_das_fotos
        raise Pronto()
    recusar("outras mudanças entraram sem parar; entregue de novo")


# ---------------------------------------------------------------- os testes de uma pasta só (durante a construção)
PASTAS_QUE_NAO_SAO_DA_FUNCIONALIDADE = (".git", ".delta-11", ".claude", "node_modules")


def pasta_da_funcionalidade(dada):
    """A pasta mexida que o `--testar-quadro` roda, conferida antes de ir para a linha de comando: de dentro do produto, de verdade (sem atalho no
    caminho), fora das pastas do motor e das bibliotecas, e só com letras que não quebram a linha de comando em nenhum sistema."""
    dado = PurePosixPath(dada.replace("\\", "/"))
    if dado.is_absolute() or dada.startswith("-") or ".." in dado.parts or not dado.parts or re.match(r"[A-Za-z]:", dada):
        recusar("%s não é uma pasta do produto: diga a pasta da funcionalidade a partir da raiz (ex.: tests/carrinho)" % dada[:80])
    pasta = "/".join(dado.parts)
    if not re.fullmatch(r"[\w .@()\[\]+=,/-]+", pasta):
        recusar("o nome da pasta %s tem um sinal que a linha de comando não aceita (valem letras, números, espaço e . @ ( ) [ ] + = , -)" % pasta[:80])
    if any(parte.lower() in PASTAS_QUE_NAO_SAO_DA_FUNCIONALIDADE for parte in dado.parts):
        recusar("%s não é pasta de funcionalidade (é do motor, do git ou das bibliotecas)" % pasta)
    inteira = os.path.join(RAIZ, *dado.parts)
    if not os.path.isdir(inteira):
        recusar("a pasta %s não existe na raiz do produto" % pasta)
    com_atalho = any(os.path.islink(os.path.join(RAIZ, *dado.parts[:i + 1])) for i in range(len(dado.parts)))
    raiz_de_verdade = os.path.realpath(RAIZ)
    if com_atalho or os.path.commonpath([raiz_de_verdade, os.path.realpath(inteira)]) != raiz_de_verdade:
        recusar("a pasta %s passa por um atalho ou sai da pasta do produto" % pasta)
    return pasta


def testes_da_pasta(pasta, padroes, mesa=None):
    """Os arquivos de teste que moram na pasta, pelos padrões de `testes:` (os mesmos que a entrega usa)."""
    if mesa is not None:
        return sorted(t for t in mesa if (not pasta or t.startswith(pasta + "/")) and e_teste(t, padroes))
    achados = []
    for onde, pastas, arquivos in os.walk(os.path.join(RAIZ, *pasta.split("/"))):
        pastas[:] = sorted(p for p in pastas if p.lower() not in PASTAS_QUE_NAO_SAO_DA_FUNCIONALIDADE and not os.path.islink(os.path.join(onde, p)))
        for arquivo in sorted(arquivos):
            relativo = os.path.relpath(os.path.join(onde, arquivo), RAIZ).replace(os.sep, "/")
            if e_teste(relativo, padroes):
                achados.append(relativo)
    return achados


def comando_testar_pasta_do_produto(comandos):
    """A linha `testar-pasta:` de `esteira-comandos.txt`. O produto sem ela é recusado, com o pedido ao BACK."""
    comando = comandos.get("testar-pasta")
    if not comando:
        recusar("%s sem a linha `testar-pasta:` (o comando que roda só os testes de uma pasta ou de um arquivo; a esteira põe o caminho no fim, ex.: "
                "`testar-pasta: npx vitest run`). Escreva na sua linha `PARA CRONOS:` que falta essa linha: o BACK a põe" % COMANDOS, limite=600)
    return comando


def rodar_os_testes_da_pasta(comando, pasta, testes):
    dizer("testar-pasta, na pasta do produto e pela caixa do produto: %s '%s' (%d arquivos na pasta pelos padrões de `testes:`)" % (comando, pasta, len(testes)))
    codigo, saida = na_caixa(RAIZ, "%s '%s'" % (comando, pasta), ambiente_do_produto())
    if codigo != 0:
        recusar("os testes da pasta %s falharam: %s (testar-pasta: %s)" % (pasta, ultima_linha(saida), comando[:80]))


def os_que_o_nome_diz_que_sao_teste(testes, padroes):
    """Para contar: o padrão de pasta (`tests/`) marca também o dado e o ajudante que moram nela, e eles não rodam como teste. Vale o padrão
    pelo nome do arquivo; sem nenhum que case, ficam todos."""
    pelo_nome = [p for p in padroes if not p.endswith("/")]
    return [t for t in testes if e_teste(t, pelo_nome)] or testes


def testes_que_a_linha_nao_roda(comando, testes, sondas=None):
    """O teste de navegador (importa o `@playwright/test`) que o `testar-pasta:` não roda, perguntado arquivo por arquivo: ele não conta
    como rodado. O nome que a linha de comando não aceita também fica de fora, sem ir para o comando."""
    fora = []
    for teste in testes:
        caminho = Path(RAIZ, *teste.split("/"))
        if sondas is None:
            texto = caminho.read_text(encoding="utf-8", errors="replace")
        else:
            try:
                texto = SEGREDOS.ler_sem_ligacao(caminho, 64 * 1024 * 1024).decode("utf-8", errors="replace")
            except (OSError, ValueError):
                recusar("não consegui conferir o arquivo de teste para o outro computador")
        if not TESTE_DE_NAVEGADOR.search(texto):
            continue
        if not re.fullmatch(r"[\w .@()\[\]+=,/-]+", teste) or teste.startswith("-"):
            fora.append(teste)
        elif sondas is not None:
            sondas.append(teste)  # O destino confere os arquivos na mesma rodada do quadro.
        elif na_caixa(RAIZ, "%s '%s'" % (comando, teste), ambiente_do_produto())[0] != 0:
            fora.append(teste)
    return fora


def aviso_do_que_nao_rodou(fora):
    if not fora:
        return ""
    return ("; NÃO rodou aqui e não conta: %s (teste de navegador que o `testar-pasta:` não roda; quem o roda é a entrega, pelas linhas "
            "`capturas:` e `fluxo-principal:` de %s; sem a linha dele, ninguém o roda)" % (", ".join(fora), COMANDOS))


def conferir_nome_do_teste_solto(solto):
    try:
        pasta_da_funcionalidade(posixpath.dirname(solto))
        if not re.fullmatch(r"[\w .@()\[\]+=,-]+", posixpath.basename(solto)) or posixpath.basename(solto).startswith("-"):
            recusar("o nome tem um sinal que a linha de comando não aceita")
    except Recusa as recusa:
        recusar("o teste solto %s não rodou: %s. Renomeie e rode de novo" % (solto[:120], recusa), limite=600)


def rodar_os_testes_soltos(comando, soltos):
    """O teste solto na pasta que guarda equipe aberta vai sozinho no fim do `testar-pasta:`: a pasta inteira rodaria o trabalho pela metade
    da equipe. Antes, o comando tem de dizer não a um caminho que não existe: o que sai 0 assim não prova que rodou o arquivo (28/12)."""
    codigo, _ = na_caixa(RAIZ, "%s 'nao-existe-delta11.test'" % comando, ambiente_do_produto())
    if codigo == 0:
        recusar("o teste solto %s não roda sozinho: o `testar-pasta:` sai 0 até para um arquivo que não existe. Leve o teste para uma "
                "subpasta que não seja de equipe e rode de novo" % soltos[0], limite=600)
    for solto in soltos:
        conferir_nome_do_teste_solto(solto)
        dizer("testar-pasta, num teste solto: %s '%s'" % (comando, solto))
        codigo, saida = na_caixa(RAIZ, "%s '%s'" % (comando, solto), ambiente_do_produto())
        if codigo != 0:
            recusar("o teste solto %s não passou: %s (testar-pasta: %s)" % (solto, ultima_linha(saida), comando[:80]), limite=600)


# ---------------------------------------------------------------- os testes que o programa escolhe pelo quadro do brief (27/12)
def testes_pelo_quadro(quadro):
    """A regra sai da pasta do quadro, e não de quais camadas estão abertas: "todos" (camada 1 a 4, também reaberta, e a reaberta que
    junta uma camada até a 4 com outra de cima), "pasta" (camada 5 em diante, `funcionalidade-<nome>` e `pedido-<nome>`)
    ou vazio (não é quadro de brief). Os nomes saem da lista única do segredos.py (`tipo_do_quadro`), a mesma da trava."""
    tipo, camada = SEGREDOS.tipo_do_quadro(quadro)
    if tipo in ("camada", "camadas-juntas"):
        return "todos" if camada <= 4 else "pasta"
    return "pasta" if tipo in ("funcionalidade", "pedido") else ""


def quadro_do_brief(nome, dado):
    """O endereço do quadro do brief (`.delta-11/quadro/<quadro>`), conferido: a pasta existe, sem atalho, e tem a linha de quem chama."""
    partes = PurePosixPath(dado.replace("\\", "/")).parts
    if len(partes) != 3 or partes[:2] != (".delta-11", "quadro") or partes[2] in (".", ".."):
        recusar("%s não é o endereço de um quadro: diga o do seu brief, ex.: .delta-11/quadro/camada-3" % dado[:80])
    quadro = partes[2]
    pasta = os.path.join(RAIZ, ".delta-11", "quadro", quadro)
    if not os.path.isdir(pasta) or any(os.path.islink(os.path.join(RAIZ, *partes[:i + 1])) for i in range(3)):
        recusar("o quadro %s não existe (ou é um atalho): diga o endereço do quadro do seu brief" % "/".join(partes))
    if not testes_pelo_quadro(quadro):
        recusar("%s não é quadro de brief (valem camada-<N>, a reaberta, funcionalidade-<nome> e pedido-<nome>)" % quadro)
    linhas = os.path.join(pasta, "linhas")
    if not any(re.fullmatch(re.escape(nome) + r"-\d+\.md", n) for n in (os.listdir(linhas) if os.path.isdir(linhas) else [])):
        recusar("o quadro %s não é do %s: não tem a sua linha (linhas/%s-<n>.md). Rode os testes pelo quadro do seu brief" % (quadro, nome, nome))
    return quadro


def partes_sem_as_equipes(pasta, padroes, fora_de, soltos, mesa=None):
    """A pasta mexida que guarda a pasta de uma equipe aberta não roda inteira (a busca de testes desce pelas subpastas): entram as
    subpastas dela que têm teste e não são de equipe. Os testes soltos nela vão para `soltos` e rodam um a um, pelo arquivo."""
    testes = testes_da_pasta(pasta, padroes, mesa)
    if not any(equipe.startswith(pasta.lower() + "/") for equipe in fora_de):
        return [pasta] if testes else []
    soltos += [t for t in testes if posixpath.dirname(t).lower() == pasta.lower()]
    partes = []
    if mesa is None:
        nomes = os.listdir(os.path.join(RAIZ, *pasta.split("/")))
    else:
        prefixo = len(pasta) + 1
        nomes = {t[prefixo:].split("/", 1)[0] for t in testes if "/" in t[prefixo:]}
    for nome in sorted(nomes):
        filha = pasta + "/" + nome
        inteira = os.path.join(RAIZ, *filha.split("/"))
        if (os.path.isdir(inteira) and not os.path.islink(inteira) and nome.lower() not in PASTAS_QUE_NAO_SAO_DA_FUNCIONALIDADE
                and filha.lower() + "/" not in fora_de):
            partes += partes_sem_as_equipes(filha, padroes, fora_de, soltos, mesa)
    return partes


def pastas_mexidas(padroes, dentro_de="", fora_de=(), mesa=None):
    """As pastas do que mudou e não entrou (o `git status`) que têm teste, sem as do motor, do git e das bibliotecas e sem a raiz. Uma pasta
    de dentro de outra já escolhida não roda de novo. Com `dentro_de` (a pasta da equipe, no quadro `funcionalidade-<nome>`), o que mudou
    dentro dela escolhe a pasta da equipe inteira (o teste pode morar ao lado ou acima do código). `fora_de` são as pastas das equipes
    abertas, para quem não é delas: o trabalho pela metade delas não entra na conta de quem chama (27 e 28/12).
    Devolve as pastas a rodar, as pastas mexidas (com teste ou sem) e os testes soltos, que rodam pelo arquivo."""
    codigo, saida = git("status", "--porcelain", "-z", "--untracked-files=all")
    if codigo != 0:
        recusar("a esteira não conseguiu ver a mesa: o `git status` falhou (%s)" % git_e_o_motivo("status", "--porcelain")[1])
    partes, caminhos, i = saida.split("\0"), [], 0
    while i < len(partes):
        item = partes[i]
        i += 1
        if len(item) >= 4:
            caminhos.append(item[3:])
            if "R" in item[:2] or "C" in item[:2]:
                i += 1  # o nome antigo vem depois, no -z
    candidatas = set()
    for caminho in caminhos:
        if mesa is not None and caminho not in mesa and os.path.lexists(os.path.join(RAIZ, caminho)):
            continue  # Um arquivo privado ou ignorado não escolhe os testes. A exclusão de código ainda escolhe.
        pasta = posixpath.dirname(caminho.rstrip("/"))
        if not pasta or any(p.lower() in PASTAS_QUE_NAO_SAO_DA_FUNCIONALIDADE for p in pasta.split("/")):
            continue
        if (pasta.lower() + "/").startswith(fora_de):
            continue
        if dentro_de:
            if not (pasta.lower() + "/").startswith(dentro_de):
                continue
            pasta = "/".join(pasta.split("/")[:dentro_de.count("/")])
        if os.path.isdir(os.path.join(RAIZ, *pasta.split("/"))):
            candidatas.add(pasta)
    escolhidas, vistas, soltos = [], [], []
    for pasta in sorted(candidatas, key=lambda p: (p.count("/"), p)):
        if not any((pasta + "/").startswith(e + "/") for e in vistas):
            vistas.append(pasta)
            escolhidas += [p for p in partes_sem_as_equipes(pasta, padroes, fora_de, soltos, mesa) if p not in escolhidas]
    return escolhidas, candidatas, soltos


def pasta_que_a_linha_aceita(pasta):
    """A pasta mexida que vai para a linha de comando; a de nome com um sinal que a linha não aceita volta vazia, e quem chama reprova
    (28/12: pasta deixada de fora nunca dá PASSOU com teste que não rodou)."""
    try:
        return pasta_da_funcionalidade(pasta)
    except Recusa:
        return ""


def rodar_quadro_remoto(destino, mesa, comandos, testes, pastas=None, soltos=()):
    """Uma instalação e uma rodada para todos os alvos do quadro, sem montagem nem publicação."""
    comando = comandos.get("testar-pasta")
    rodada = {"instalar": comandos.get("instalar")}
    if pastas is None:
        rodada["testar"] = comandos["testar"]
    else:
        for solto in soltos:
            conferir_nome_do_teste_solto(solto)
        if soltos:
            rodada["sonda-solto"] = "%s 'nao-existe-delta11.test'" % comando
        rodada["testar"] = ["%s '%s'" % (comando, alvo) for alvo in (*pastas, *soltos)]
    sondas = []
    fora = testes_que_a_linha_nao_roda(comando, testes, sondas) if comando else []
    if sondas:
        rodada["sondas-navegador"] = ["%s '%s'" % (comando, teste) for teste in sondas]
    dizer("testar-quadro: enviando a cópia da mesa ao computador escolhido.")
    indices = testes_em_outro_computador(RAIZ, rodada, destino, mesa=mesa)
    if indices is False:
        recusar("o destino dos testes mudou. Rode o teste do quadro de novo")
    return fora + [sondas[i] for i in indices]


def comando_testar_quadro(nome, args):
    """`sh esteira <seu-nome> --testar-quadro <endereço do quadro do brief>`. O agente usa um
    comando só, e o programa escolhe os testes pelo quadro do brief. Camada 1 a 4: todos (o `testar:`). Camada 5 em diante, equipe e
    pedido pequeno: só os da pasta mexida (pelo `testar-pasta:`; na equipe, só dentro da pasta dela). Nada entra e nada conta como entrega: o veredito
    é PASSOU ou REPROVOU. A esteira continua rodando todos os testes antes de aceitar a entrega."""
    try:
        if len(args) != 1:
            recusar("uso: sh esteira <seu-nome> --testar-quadro <o endereço do quadro do seu brief, ex.: .delta-11/quadro/camada-3>")
        quem_constroi = construtores()
        if nome not in quem_constroi | {"scout"}:
            recusar("quem roda os testes pelo quadro é quem constrói (%s)" % ", ".join(sorted(quem_constroi)))
        quadro = quadro_do_brief(nome, args[0])
        sinal_so_de_uma_equipe(quadro if SEGREDOS.tipo_do_quadro(quadro)[0] == "funcionalidade" else "")
        destino = testes_em_outro_computador()
        comandos = comandos_de(RAIZ, sem_ligacao=bool(destino))
        regra = testes_pelo_quadro(quadro)
        mesa = arquivos_do_quadro_remoto(destino) if destino else None
        if regra == "todos":
            if not destino:
                dizer("testar-quadro %s: todos os testes, na pasta do produto e pela caixa do produto: %s" % (quadro, comandos["testar"]))
                codigo, saida = na_caixa(RAIZ, comandos["testar"], ambiente_do_produto())
                if codigo != 0:
                    recusar("os testes falharam (quadro %s, todos os testes): %s (testar: %s)" % (quadro, ultima_linha(saida), comandos["testar"][:80]))
            todos = []
            if comandos.get("testar-pasta"):
                padroes = padroes_de_teste(comandos)
                todos = os_que_o_nome_diz_que_sao_teste(testes_da_pasta("", padroes, mesa), padroes)
            fora = (rodar_quadro_remoto(destino, mesa, comandos, todos) if destino else
                    testes_que_a_linha_nao_roda(comandos.get("testar-pasta"), todos))
            raise TestesDaPastaPassaram("%s (quadro %s). Nada entrou%s" % ("os testes do `testar:` passaram" if fora else
                                        "todos os testes passaram", quadro, aviso_do_que_nao_rodou(fora)))
        comando = comando_testar_pasta_do_produto(comandos)
        padroes = padroes_de_teste(comandos)
        equipe, fora_de = "", ()
        if SEGREDOS.tipo_do_quadro(quadro)[0] == "funcionalidade":
            if not pasta_das_funcionalidades():
                recusar("falta em .delta-11/regras/enderecos.txt a linha `funcionalidades <pasta>/` (a pasta da sua equipe sai dela): "
                        "escreva na sua linha `PARA CRONOS:` que falta essa linha")
            equipe = pasta_das_funcionalidades() + quadro[len("funcionalidade-"):] + "/"
        elif pasta_das_funcionalidades():
            fora_de = tuple(pasta_das_funcionalidades() + q[len("funcionalidade-"):] + "/" for q in equipes_abertas())
        escolhidas, mexidas, soltos = pastas_mexidas(padroes, equipe, fora_de, mesa)
        pastas = [p for p in (pasta_que_a_linha_aceita(m) for m in escolhidas) if p]
        if len(pastas) < len(escolhidas):
            recusar("uma pasta mexida com teste tem nome que a linha de comando não aceita: renomeie, ou o teste dela não roda")
        if not pastas and not soltos:
            if (equipe and mexidas) or not testes_da_pasta("", padroes, mesa):
                recusar("nenhuma pasta mexida (o que mudou e não entrou) tem teste (pelos padrões de `testes:`, %s): escreva os testes da "
                        "sua parte" % comandos["testes"][:120])
            raise TestesDaPastaPassaram("nenhum teste rodou (quadro %s): nenhuma pasta mexida (o que mudou e não entrou) tem teste para rodar. "
                                        "Se mudou código, escreva o teste na mesma pasta e rode de novo; se não, siga para a entrega: a bateria "
                                        "completa roda na esteira, antes de aceitar" % quadro)
        das_pastas = []
        for pasta in pastas:
            testes = testes_da_pasta(pasta, padroes, mesa)
            das_pastas += testes
            if not destino:
                rodar_os_testes_da_pasta(comando, pasta, testes)
        contados = os_que_o_nome_diz_que_sao_teste(sorted(set(das_pastas)), padroes)
        if destino:
            fora = rodar_quadro_remoto(destino, mesa, comandos, contados, pastas, soltos)
        else:
            fora = testes_que_a_linha_nao_roda(comando, contados)
            if soltos:
                rodar_os_testes_soltos(comando, soltos)
        total = len(contados) - len(fora) + len(soltos)
    except Recusa as recusa:
        raise TestesDaPastaReprovaram(str(recusa))
    raise TestesDaPastaPassaram("os testes da pasta %s passaram (quadro %s, %d arquivos de teste). Nada entrou: a bateria completa roda na "
                                "esteira, antes de aceitar a entrega%s" % (", ".join(pastas + soltos), quadro, total, aviso_do_que_nao_rodou(fora)))


def modo_que_nao_e_entrega(args):
    """O modo que deixa relato sem ser entrega, ou vazio. Só descartar cópias também não é: com um arquivo antes ou `--copia` depois, é entrega.
    O modo vem depois do nome, ou no lugar dele quando quem chama esquece o nome."""
    if args[0] in ("--automacao", "--publicar-depois"):
        return args[0]
    for modo in args[1:2] + args[:1]:
        if modo == "--descartar":
            return "" if "--copia" in args else modo
        if modo in ("--remoto", "--impressao", "--testar-pasta", "--testar-quadro", "--retomar", "--nova-copia"):
            return modo
    return ""


def comando_de_entrega(args):
    global ARGS_DA_ENTREGA
    ARGS_DA_ENTREGA = list(args)
    segurar_a_trava_da_guardada()
    nomes = [n for n in args[0].lower().split(",") if n]
    copia, descartar, arquivos, i = None, [], [], 1
    while i < len(args):
        if args[i] == "--copia":
            if i + 1 >= len(args) or args[i + 1].startswith("--"):
                recusar("falta a cópia depois de --copia")
            copia, i = args[i + 1], i + 2
        elif args[i] == "--descartar":
            i += 1
            while i < len(args) and not args[i].startswith("--"):
                descartar.append(args[i])
                i += 1
        elif args[i].startswith("--"):
            recusar("opção desconhecida %s: sh esteira <nome> <arquivos> (ou --copia, --descartar, --remoto)" % args[i])
        else:
            arquivos.append(args[i])
            i += 1
    if not nomes:
        recusar("falta o nome de quem entrega: sh esteira <nome> <arquivos>")
    descartadas = [pasta_de_copia(c) for c in descartar]
    if copia:
        if arquivos:
            recusar("com --copia, os arquivos vêm da cópia: sh esteira <nome> --copia <cópia> --descartar <as outras>")
        pasta = pasta_de_copia(copia)
        if len(nomes) != 1 or nomes[0] == "scout":
            recusar("a candidata escolhida entra pelo nome de um Construtor só")
        construtores_validos = construtores()
        if nomes[0] not in construtores_validos:
            recusar("quem entrega é um Construtor (%s)" % ", ".join(sorted(construtores_validos)))
        base = base_da_copia(pasta)
        for c in descartadas:
            base_da_copia(c)
        dela, dependencias, fora = arquivos_da_copia(mudancas_da_copia(pasta, base), nomes[0], enderecos())
        if fora:
            recusar("a candidata mexeu no território de outro: %s; só vão junto, como dependências, os arquivos novos numa pasta fora de todo território "
                    "(mudar um que já existe, ou um da raiz, é brief ao dono dele). "
                    "A cópia segue de pé" % ", ".join(fora))
        if not dela:
            recusar("a candidata escolhida não mudou nada no território de %s" % nomes[0])
        for a in dependencias:
            dizer("leva a dependência da candidata: %s" % a)
        entregar(nomes, dela + dependencias, pasta, apagar=[pasta] + [c for c in descartadas + o_resto_da_rodada(descartadas) if c != pasta],
                 candidata=pasta, base=base, dependencias=set(dependencias))
    if not arquivos:
        if descartadas:
            validos = construtores() | {"scout"}
            if not all(n in validos for n in nomes):
                recusar("quem descarta é um Construtor")
            for c in descartadas:
                base_da_copia(c)
            guardar_linhas_e_apagar(descartadas)
            raise Pronto()
        recusar("nenhum arquivo entregue: sh esteira <nome> <arquivos>")
    entregar(nomes, arquivos, RAIZ, apagar=descartadas)


def comando_remoto(nomes, endereco):
    """Liga o repositório remoto (o BACK): `sh esteira back --remoto <endereço>`."""
    if nomes != ["back"]:
        recusar("quem liga o remoto é o BACK: sh esteira back --remoto <endereço>")
    if not endereco or endereco.startswith("-"):
        recusar("falta o endereço: sh esteira back --remoto <endereço>")
    # A issue #12 (16/12): ligar o remoto muda `.git/config` (o remoto e, no envio, o ramo que o segue), que a impressão digital vigia como peça
    # das travas. A mudança é da própria esteira, pelo caminho oficial: ao fim (mesmo se recusar no meio), só o hash do config entra na foto,
    # e só se a foto guardava o config de antes (o que outro mudou por fora continua no aviso ao dono).
    digital = impressao_digital()
    antes = digital.hash_do_config_do_git(Path(RAIZ)) if digital else ""
    try:
        ligar_o_remoto(endereco)
    finally:
        if digital:
            try:
                digital.regravar_so_o_config_do_git(Path(RAIZ), antes)
            except (OSError, TimeoutError, ValueError):
                pass  # sem a foto regravada, o aviso aparece e o dono aprova: o lado seguro


def impressao_digital():
    """A impressão digital (ao lado da trava), pelo caminho; sem ela (Claude Code sem a porta do Codex), não há foto a acertar."""
    programa = os.path.join(RAIZ, ".claude/hooks/delta-11/impressao_digital.py")
    if not os.path.isfile(programa):
        return None
    especificacao = importlib.util.spec_from_file_location("impressao_digital_da_esteira", programa)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def ligar_o_remoto(endereco):
    git("remote", "set-url" if remoto() else "add", "origin", endereco)
    if ENSAIO:  # a issue #15: no ensaio só o endereço fica gravado; nada consulta, cria nem envia ao remoto
        dizer("ensaio: não consulta o remoto (o endereço ficou gravado; ele é conferido fora do ensaio)")
    elif visibilidade_sem_login(remoto()) == "publico":
        recusar(FRASE_DO_PUBLICO % (remoto(), COMANDOS), limite=700)
    elif rodar(["git", "ls-remote", "origin"], env=com_credencial(), tempo=TEMPO_DO_REMOTO)[0] != 0:
        achado = re.search(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", endereco)
        if achado and shutil.which("gh"):
            rodar(["gh", "repo", "create", "%s/%s" % achado.groups(), "--private"], tempo=TEMPO_DO_REMOTO)
        if rodar(["git", "ls-remote", "origin"], env=com_credencial(), tempo=TEMPO_DO_REMOTO)[0] != 0:
            recusar("o remoto não responde: falta o repositório ou o login do gh neste computador (`gh auth login`)")
    trazer_remoto()
    segredo = "" if ENSAIO else segredos_no_envio()
    if segredo:
        recusar(segredo + " (o remoto ficou ligado; o envio espera)")
    if ENSAIO:
        dizer("ensaio: não envia ao remoto")
    elif rodar(["git", "push", "-q", "-u", "origin", ramo()], env=com_credencial(), tempo=TEMPO_DO_ENVIO)[0] != 0:
        recusar("não consegui enviar ao remoto")
    dizer("remoto ligado: %s. Para a automação do repositório, o BACK copia .delta-11/motor/modelos/esteira-automacao.yml "
          "para .github/workflows/esteira.yml (com as ferramentas do produto) e o entrega; ela roda numa máquina do GitHub de cada sistema "
          "da linha `sistemas:`, sem nenhuma opção do instalador" % endereco)
    raise Pronto()


# ---------------------------------------------------------------- a automação do repositório
def ultima_linha_da_mensagem(commit):
    linhas = [l.strip() for l in git("log", "-1", "--format=%B", commit)[1].splitlines() if l.strip()]
    return linhas[-1] if linhas else ""


def comando_automacao(alvo):
    """A cada envio: recusa commit do produto (fora de .delta-11/ e .claude/) sem `Esteira: entrou` (a junção e o do instalador não
    contam) e roda a montagem e todos os testes no último commit do envio."""
    SEM_GIT["DELTA11_AUTOMACAO"] = "1"  # a caixa do produto aceita, só aqui e só no GitHub, a pasta instalada em outro sistema
    de, ate = alvo.split("..", 1) if ".." in alvo else (None, alvo)
    ultimo = git("rev-parse", "-q", "--verify", ate + "^{commit}")[1].strip()
    if not ultimo:
        recusar("não achei o commit %s" % ate)
    if de and (set(de) <= {"0"} or git("cat-file", "-e", de + "^{commit}")[0] != 0):
        de = None  # ramo novo, ou envio forçado: vale o último commit
    commits = git("rev-list", "--reverse", "%s..%s" % (de, ultimo))[1].split() if de else [ultimo]
    envio = git("diff", "--name-only", "--no-renames", "-z", de, ultimo)[1].split("\0") if de else git("ls-tree", "-r", "-z", "--name-only", ultimo)[1].split("\0")
    for commit in commits:
        if len(git("rev-list", "--parents", "-n", "1", commit)[1].split()) > 2:
            continue  # a junção
        if ultima_linha_da_mensagem(commit) in (MARCA, MARCA_DO_INSTALADOR):
            continue
        mudados = [a for a in git("diff-tree", "--no-commit-id", "--name-only", "--no-renames", "-z", "-r", "--root", commit)[1].split("\0") if a]
        if all(a.startswith((".delta-11/", ".claude/")) for a in mudados):
            continue
        recusar("o commit %s mexe no produto sem `%s`: não passou pela esteira" % (commit[:10], MARCA))
    achados = []
    for a in (a for a in envio if a):
        dados = git_bytes("show", "%s:%s" % (ultimo, a))[1] if git("cat-file", "-e", "%s:%s" % (ultimo, a))[0] == 0 else b""
        if dados and b"\0" not in dados[:8000] and len(dados) <= 2000000:
            achados += ["%s, linha %d, tem %s" % (a, linha, tipo) for linha, tipo in achar_segredos(dados.decode("utf-8", "replace"))[:1]]
    if achados:
        recusar("o envio tem segredo num arquivo (troque-o já: ele já está no GitHub): " + "; ".join(achados[:3]))
    if all(a.startswith(".delta-11/") for a in envio if a):
        dizer("o envio muda só .delta-11/: nada a montar nem a testar")
        raise Pronto()
    copia = os.path.join(RODADA, "copia")
    os.makedirs(copia)
    env = dict(SEM_GIT, GIT_INDEX_FILE=os.path.join(RODADA, "indice-da-automacao"))
    subprocess.run(["git", "read-tree", ultimo], cwd=RAIZ, env=env, check=True, capture_output=True)
    subprocess.run(["git", "checkout-index", "-a", "-f", "--prefix=" + copia + "/"], cwd=RAIZ, env=env, check=True, capture_output=True)
    montar_e_testar(copia, comandos_de(copia), automacao=True)
    dizer("a automação conferiu %d commit(s) e testou o último, %s" % (len(commits), ultimo[:10]))
    raise Pronto()


# ---------------------------------------------------------------- começo
def entrou_e_depois_falhou(motivo):
    """O veredito e o código de saída da entrega que já está no commit quando uma etapa seguinte falha (26/12: dizia RECUSOU, e quem lia entregava
    de novo o que já tinha entrado). O código é 0, como no ALERTA da publicação que falha: com outro, o servidor do Codex a devolve como recusada."""
    depois = "o envio e a publicação rodaram mesmo assim" if O_RESTO_RODOU else "o que vinha depois dela não rodou"
    if FALHA_DAS_FOTOS and not O_RESTO_RODOU:  # 27/12 (b): a etapa que quebrou depois das fotos não apaga o erro delas
        depois += "; antes dela, falhou também a etapa `guardar as fotos das telas`: %s" % FALHA_DAS_FOTOS.rstrip(" .;")
    return ("ENTROU: commit %s; depois do commit falhou a etapa `%s`: %s; %s. Não entregue de novo: a mudança já "
            "entrou. Escreva esta falha na sua linha `PARA CRONOS:`" % (ENTREGUE[:10], ETAPA, str(motivo).rstrip(" .;"), depois), 0)


def principal(args):
    global R
    if not args or args[0] in ("-h", "--help"):
        print("RECUSOU: uso: sh esteira <nome> <arquivos> (o contrato: .delta-11/motor/modelos/esteira.md)")
        return 1
    if args == ["--varrer-copias"]:  # Cópias pela esteira (Codex): o aviso de abertura pede a limpeza das órfãs (sem relato: roda a cada abertura de conversa)
        def falar(texto):
            print(texto if texto.startswith("- ") else "- " + texto, flush=True)
        try:
            tirar_copias_orfas(falar)
            contar_as_copias(falar)
        except Exception as erro:  # o aviso de abertura mostra esta linha: a limpeza que para não some calada
            falar("- A limpeza das cópias de candidata parou no meio por um erro do Delta-11 (%s: %s). Ela tenta de novo na próxima abertura de "
                  "conversa; se repetir, conte ao dono: é defeito do Delta-11, não do produto." % (type(erro).__name__, " ".join(str(erro).split())[:200]))
            return 1
        return 0
    if args == ["--copias-por-fechar"]:  # o selo da Camada 3 (conferencia.py) pergunta o que ainda há de cópia; só olha, sem relato
        try:
            print("\n".join(copias_por_fechar()), flush=True)
        except Exception as erro:
            print("FALTA: a conferência das cópias de candidata parou num erro do Delta-11 (%s: %s)." % (type(erro).__name__, " ".join(str(erro).split())[:200]), flush=True)
            return 1
        return 0
    if len(args) == 2 and args[0].lower() == "cronos" and args[1] == "--na-mesa":  # issue #22: só mostra, sem relato
        try:
            comando_pendente(lambda texto: print(texto, flush=True))
        except Recusa as recusa:
            print("RECUSOU: %s" % recusa, flush=True)
            return 1
        except Exception as erro:
            print("RECUSOU: não consegui ler a mesa (%s: %s)" % (type(erro).__name__, erro), flush=True)
            return 1
        return 0
    if len(args) == 2 and args[0].lower() == "cronos" and args[1] == "--entrar-aprovadas":  # o item 4: sem relato próprio; cada entrega tem o dela
        try:
            return comando_entrar_aprovadas()
        except Exception as erro:
            print("RECUSOU: não consegui pôr para dentro as entregas aprovadas (%s: %s)" % (type(erro).__name__, " ".join(str(erro).split())[:300]), flush=True)
            return 1
    if args[0] == "auditoria":  # o pedido de auditoria da camada (25/12): grava o pedido e a versão auditada, sem relato
        if len(args) != 1:
            print("RECUSOU: uso: sh esteira auditoria (sozinho, na raiz)", flush=True)
            return 1
        try:
            print("MOSTROU: nada entrou; pedido de auditoria em %s" % comando_auditoria(), flush=True)
        except Recusa as recusa:
            print("RECUSOU: %s" % recusa, flush=True)
            return 1
        except Exception as erro:
            print("RECUSOU: não consegui gravar o pedido de auditoria (%s: %s)" % (type(erro).__name__, " ".join(str(erro).split())[:300]), flush=True)
            return 1
        return 0
    if args == ["--contar-na-mesa"]:  # o aviso de abertura pergunta se há trabalho parado na mesa; sem relato
        try:
            contar_pendente()
        except Recusa as recusa:  # o aviso de abertura (situacao.py) recolhe as linhas que começam por "- "
            texto = str(recusa)
            print("- %s%s. Se repetir, ATLAS, conte ao dono: é defeito do Delta-11, não do produto." % (texto[:1].upper(), texto[1:]), flush=True)
            return 1
        except Exception:
            return 1
        return 0
    if args == ["--maquinas"]:  # o teste do GitHub do produto pergunta em quais máquinas rodar (a linha `sistemas:`); sem relato
        try:
            print(json.dumps([MAQUINAS_DO_GITHUB[s] for s in sistemas_do_produto(comandos_de(RAIZ))]), flush=True)
        except Recusa as recusa:
            print("RECUSOU: %s" % recusa, flush=True)
            return 1
        return 0
    global RODANDO
    R = Relato("automacao" if args[0] == "--automacao" else "publicar" if args[0] == "--publicar-depois" else args[0],
               automacao=args[0] == "--automacao")
    modo = modo_que_nao_e_entrega(args)
    if modo:  # a segunda linha do relato: a conferência não o soma nas entregas
        R.escrever("modo: %s (não é entrega)" % modo)
    try:
        if args[0] == "--publicar-depois":  # a publicação que espera o GitHub (opção C): não conta como esteira rodando
            if RODANDO:
                os.remove(RODANDO)
                RODANDO = None
            if len(args) != 2 or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args[1]):
                recusar("uso: esteira.py --publicar-depois <commit>")
            comando_publicar_depois(args[1])
        elif args[0] == "--automacao":
            if len(args) != 2:
                recusar("uso: sh esteira --automacao <commit antes>..<commit depois>")
            comando_automacao(args[1])
        elif len(args) >= 2 and args[1] == "--remoto":
            comando_remoto([n for n in args[0].lower().split(",") if n], args[2] if len(args) > 2 else "")
        elif len(args) >= 2 and args[1] == "--impressao":
            comando_impressao(args[2:])
        elif len(args) >= 2 and args[1] == "--testar-pasta":  # 27/12: saiu; quem chama recebe o comando que ficou no lugar dele
            raise TestesDaPastaReprovaram("o `--testar-pasta` saiu: rode `sh esteira <seu-nome> --testar-quadro <o endereço do quadro do seu "
                                          "brief>` (o programa escolhe os testes pelo quadro). Nada rodou")
        elif len(args) >= 2 and args[1] == "--testar-quadro":  # os testes que o programa escolhe pelo quadro do brief: nada entra
            comando_testar_quadro(args[0].lower(), args[2:])
        elif len(args) >= 2 and args[1] == "--retomar":  # o trabalho guardado de uma cópia volta a ser cópia
            comando_retomar(args[0].lower(), args[2:])
        elif len(args) >= 2 and args[1] == "--nova-copia":  # Cópias pela esteira (Codex)
            comando_nova_copia(args[0].lower(), args[2:])
        elif args[0].startswith("-"):
            recusar("o primeiro é o nome de quem entrega: sh esteira <nome> <arquivos>")
        else:
            comando_de_entrega(args)
        recusar("a esteira terminou sem dizer se entrou")
    except Pronto:
        veredito, codigo = "ENTROU", 0
    except Encerrada as encerrada:  # quem chamou a esteira a encerrou (o tempo limite do servidor, o dono): o recibo diz onde e se entrou
        onde = " ".join((ETAPA if ENTREGUE and ETAPA else PASSO).split())[:200]  # 27/12 (c): depois do commit, a etapa; o PASSO é o último comando, já acabado
        if ENTREGUE:
            veredito = ("ENTROU: commit %s; a esteira foi encerrada de fora (sinal %d) logo depois, durante `%s`: o que vinha depois do commit "
                        "não rodou" % (ENTREGUE[:10], encerrada.numero, onde))
            if FALHA_DAS_FOTOS:
                veredito += "; antes, falhou também a etapa `guardar as fotos das telas`: %s" % FALHA_DAS_FOTOS.rstrip(" .;")
        else:
            veredito = ("RECUSOU: a esteira foi encerrada de fora (sinal %d, o tempo limite de quem a chamou) durante `%s`; nada desta entrega "
                        "entrou. Entregue de novo: o teste que já passou nesta versão do código não roda outra vez" % (encerrada.numero, onde))
        codigo = 128 + encerrada.numero
    except SoMostrou as mostrou:  # não começa por ENTROU nem RECUSOU: a conferência conta as entregas pelos relatos
        veredito, codigo = "MOSTROU: nada entrou; %s" % mostrou, 0
    except TestesDaPastaPassaram as passaram:  # como o MOSTROU: não começa por ENTROU nem RECUSOU
        veredito, codigo = "PASSOU: %s" % passaram, 0
    except TestesDaPastaReprovaram as reprovaram:
        veredito, codigo = "REPROVOU: nada entrou; %s" % reprovaram, 1
    except AguardandoRevisao as espera:  # antes da Recusa, de quem é filha; o código 1 continua: nada entrou
        veredito, codigo = "AGUARDANDO REVISÃO: nada entrou ainda; %s" % espera, 1
    except Recusa as recusa:
        veredito, codigo = entrou_e_depois_falhou(recusa) if ENTREGUE else ("RECUSOU: %s" % recusa, 1)
    except Exception as erro:  # qualquer defeito antes do commit recusa: a esteira nunca entra pela metade
        defeito = "defeito na esteira (%s: %s)" % (type(erro).__name__, " ".join(str(erro).split())[:200])
        veredito, codigo = entrou_e_depois_falhou(defeito) if ENTREGUE else ("RECUSOU: %s" % defeito, 1)
    if codigo == 1 and veredito.startswith("RECUSOU"):  # recusa sem sinal (o sinal dá 128 + ele; a espera do Inspetor começa por AGUARDANDO)
        apagar_a_guardada_recusada()
    print("relato inteiro: %s" % os.path.relpath(R.caminho, RAIZ), flush=True)
    R.dizer(veredito)
    return codigo


class Encerrada(BaseException):  # BaseException: nenhum `except Exception` do caminho a engole
    def __init__(self, numero):
        super().__init__(numero)
        self.numero = int(numero)


def sair_por_sinal(numero, quadro):
    global SINAL_ADIADO
    if R is None:
        raise SystemExit(128 + numero)
    if NO_COMMIT:
        SINAL_ADIADO = numero
        return
    raise Encerrada(numero)


class SaidaSemLeitor:
    """2 da revisão 3 (27/12): a chamada que lia a saída desta esteira morreu (a entrega órfã do `--entrar-aprovadas`). Antes, a linha seguinte na
    tela dava BrokenPipeError e a entrega terminava como "defeito na esteira"; agora a tela passa a ir para o nada, e a entrega segue até o fim,
    com o veredito de verdade no relato."""

    def __init__(self, fluxo):
        self.fluxo = fluxo

    def __getattr__(self, nome):
        return getattr(self.fluxo, nome)

    def _sem_leitor(self, erro):
        if not isinstance(erro, BrokenPipeError) and not (os.name == "nt" and getattr(erro, "errno", None) == 22):  # no Windows, o cano fechado: EINVAL
            raise erro
        nada = os.open(os.devnull, os.O_WRONLY)
        os.dup2(nada, self.fluxo.fileno())
        os.close(nada)

    def write(self, texto):
        try:
            return self.fluxo.write(texto)
        except OSError as erro:
            self._sem_leitor(erro)
            return self.fluxo.write(texto)

    def flush(self):
        try:
            self.fluxo.flush()
        except OSError as erro:
            self._sem_leitor(erro)
            self.fluxo.flush()


if sys.stdout is not None:
    sys.stdout = SaidaSemLeitor(sys.stdout)
if sys.stderr is not None:
    sys.stderr = SaidaSemLeitor(sys.stderr)
for _sinal in SISTEMA.sinais_de_encerramento():
    signal.signal(_sinal, sair_por_sinal)
try:
    _codigo = principal(sys.argv[1:])
finally:
    shutil.rmtree(RODADA, ignore_errors=True)
    if RODANDO:
        try:
            os.remove(RODANDO)
        except OSError:
            pass
sys.exit(_codigo)
