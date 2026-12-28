#!/usr/bin/env python3
"""Instala o motor do Delta-11 v7 numa pasta de produto, ou atualiza uma pasta que já tem o v7.

Toda execução faz o computador inteiro (decisão de 05/12/2026; detalhes em atualizar_o_computador.py): traz a versão nova da Formação,
acha cada projeto com o Delta-11 (de qualquer versão, da 3 ao v7), mostra a lista, pede um "pode" só e põe todos na versão nova, sem
deixar nada da versão anterior para trás (a volta atrás é pelo git). Não existe atualização de um projeto só.
     --pode               o "pode" do dono, já dado (pelo Claude Code, que não tem teclado: o instalador mostra a lista sem mudar nada e pede
                          para rodar de novo com --pode depois de o dono dizer "pode" na conversa).

Uso: python3 instalar.py <pasta-do-produto>               (produto novo, ou produto que já existe sem o v7)
     python3 instalar.py --atualizar <pasta-do-produto>   (troca agentes, travas, esteira, modelos e configuração; mantém o modelo de IA que o dono trocou à mão em cada agente)
     python3 instalar.py --passar-do-v6 <pasta> [--ensaio] [--criar-git] [--guardar-copias]   (projeto com o Delta-11 antigo, de qualquer versão da 3
                          à 6: passa para o v7, substituindo, com volta atrás pelo git; --ensaio só mostra o que faria, sem mudar nada; detalhes em passagem_do_v6.py)
     --motor <programa>   o programa de agentes que roda o produto: claude-code (o padrão; na atualização, o que a pasta já tem).
                          Fica gravado em .delta-11/motor/VERSAO e no fim do comando de cada gancho: o motor nunca o adivinha.
     --portas <lista>     as portas por onde programas de agentes entram no produto, separadas por vírgula (`claude-code` e `codex`, as duas por padrão;
                          na atualização, as que a pasta já tem). Ficam em .delta-11/motor/VERSAO (campo portas). A do Codex escreve `.codex/` (fora do git)
                          e grava a impressão digital do produto; pede o Codex 0.175.0 ou mais (recusa um mais velho só quando a porta foi pedida aqui).
                          As portas Kimi, Kilo e MiniMax saíram do Delta-11 em 2026-11-28: a atualização de um produto que as tinha só avisa do que
                          ficou velho na pasta; não apaga nada do projeto.
     --automacao          o modo de automação: grava `automacao: sim` na VERSAO e instala o fluxo da esteira do repositório (.github/workflows/esteira.yml).
                          A automação do GitHub funciona com ou sem ele: a caixa do produto aceita, numa máquina Linux (a do GitHub), uma pasta
                          instalada no Mac ou no Windows. Na atualização, a pasta mantém o modo que já tem.
     --sem-automacao      (só com --atualizar) desliga o modo de automação de uma pasta que o tinha: tira `automacao: sim` da VERSAO. O fluxo
                          .github/workflows/esteira.yml, que já está no git do produto, fica; apague-o se não o quer mais.
     A IA do produto é sempre o Claude, pelo login do próprio Claude Code (a assinatura ou a conta do Console). A troca de IA
                          (perfis de outras IAs) saiu do Delta-11 em 2026-11-28.

Nunca toca na fonte da v6.4.1, na fonte do v7, nem numa subpasta de outro repositório. Junta a configuração que a
pasta já tiver (guardando uma cópia), em vez de mantê-la sem a trava. Só instala agentes, trava e esteira que passaram
na conferência e no pulso. A esteira é do motor: vai para a raiz do produto no commit da instalação; os comandos do
produto (esteira-comandos.txt, do BACK) nunca são trocados.
"""
from __future__ import annotations

import contextlib
import datetime
import fnmatch
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import unicodedata
import uuid
from pathlib import Path

MOTOR = Path(__file__).resolve().parent.parent
V7 = MOTOR.parent
REGRAS = V7 / "02-regras"
FONTE_V7 = V7.parent
FONTE_V6 = Path.home() / "Documents" / "VSCODE" / "Formacao-delta-11"  # onde o dono guarda a fonte da v6.4.1; no computador de um aluno, quem diz é fontes_da_v6()
MARCA_CLAUDE_MD = "<!-- delta-11 v7"
TRAVA_NA_CONFIGURACAO = "/.claude/hooks/delta-11/"


def tem_a_trava(texto_json: str) -> bool:
    """O texto JSON de uma configuração traz um gancho do Delta-11? No Windows o caminho tem barra invertida (`\\\\` dentro do JSON): sem igualar as barras, cada
    atualização tomava os próprios ganchos por "de outro sistema" e os duplicava."""
    return TRAVA_NA_CONFIGURACAO in re.sub(r"\\+", "/", texto_json)


VAI_PARA_AS_COPIAS = [".env", ".env.local", ".delta-11/pecas/"]  # as peças preparadas (lista e manuais) ficam fora do git e vão para as cópias das candidatas
# Fora do git: as cópias das candidatas, a configuração de quem usa o computador, o registro de CRONOS, os segredos
# (os lugares que o terminal não lê, do mapa da trava), o .env e os arquivos de chave. 19/12: todo `.env.*` fica fora, menos o
# `.env.example` (os nomes das variáveis, sem valor), e a chave em arquivo (`*.pem`, `*.key`, `credentials.json`) também.
IGNORAR_NO_GIT = [".claude/worktrees/", ".codex/", ".claude/settings.local.json", ".claude/settings.json.antes-do-delta-11", ".claude/hooks/delta-11/vivos/",
                  *(l + "/" for l in json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))["lugares_que_o_terminal_nao_le"]
                    if not l.startswith("~")), ".delta-11/esteira/", ".delta-11/painel/", ".rascunho/", "test-results/", "playwright-report/", "coverage/", ".pnpm-store/", *VAI_PARA_AS_COPIAS,
                  ".delta-11/luz/amostras/*.tranca",  # a tranca que sobra quando um processo morre com ela na mão (o sorteio)
                  ".env.*", "!.env.example", "*.pem", "*.key", "credentials.json"]
# Chaves que, na configuração local (que vale mais que a do projeto), desligariam a trava, a caixa de areia ou o ATLAS.
LOCAL_QUE_DESLIGA = ["disableAllHooks", "agent", "outputStyle", "worktree"]
PASTAS_PESSOAIS = {"documents", "desktop", "downloads", "pictures", "movies", "music", "library", "public", "applications",
                   "documentos", "mesa", "transferências", "imagens", "filmes", "músicas"}
ESTEIRA = MOTOR / "esteira" / "esteira"  # o sh curto da raiz do produto
ESTEIRA_PYTHON = MOTOR / "esteira" / "esteira.py"  # o programa: vai para .claude/hooks/delta-11/, ao lado da trava
COMANDOS_DA_ESTEIRA = "esteira-comandos.txt"
MODELO_DOS_COMANDOS = """# Os comandos do produto para a esteira do motor (do BACK; o formato: .delta-11/motor/modelos/esteira.md).
# Enquanto não houver as linhas `testar:`, `testes:` e `sistemas:`, a esteira recusa toda entrega. Um exemplo, para um site em Node:
# instalar: pnpm install --frozen-lockfile
# montar: pnpm run build
# testar: pnpm test
# testes: tests/ *.test.js
# publicar: npx wrangler pages deploy dist
# fluxo-principal: node tests/fluxo-principal.mjs
# sistemas: linux
"""
# O pulso do instalador roda o pulso da esteira uma vez e deixa esta marca (com a impressão digital da esteira e do
# pulso dela) para as instalações dele não o repetirem; a variável sozinha não pula nada.
MARCA_DO_PULSO_DA_ESTEIRA = ".pulso-da-esteira-passou"
# Os programas do motor no produto ficam com fim de linha LF em qualquer sistema (o `sh` da esteira não lê CRLF); o instalador acrescenta, nunca apaga.
ATRIBUTOS_DO_GIT = ["esteira text eol=lf", ".claude/hooks/delta-11/** text eol=lf"]
# Igual para a trava, a tela do app (sem janela) e os agentes: o pulso da passagem do v6 roda os três uma vez e deixa esta marca, com a
# impressão digital de TODO o v7 (regras e motor) que provou; a variável sozinha não pula nada. Só o pulso a usa.
MARCA_DO_PULSO_DO_MOTOR = ".pulso-do-motor-passou"
# No Windows, igual para o teste de verdade do cercado (o instalador o repetiria em cada instalação do pulso): o pulso o faz UMA vez, de verdade, e só se ele passa
# deixa esta marca, com a impressão digital do que o teste usa (a gaveta do Windows e o mapa da trava); a variável sozinha não pula nada.
MARCA_DO_PULSO_DO_CERCADO = ".pulso-do-cercado-passou"
# A esteira que o produto tinha construído (sem o cabeçalho da do motor) foi trocada: o aviso de abertura o conta ao ATLAS.
CABECALHO_DA_ESTEIRA_DO_MOTOR = b"# A esteira do Delta-11 v7: o programa do MOTOR"
ESTEIRA_PROPRIA_TROCADA = Path(".delta-11") / "motor" / "esteira-propria-trocada.md"
VERSAO_MINIMA_DO_CODEX = (0, 175, 0)  # 12/12: a 0.175.0 tem o `onFailure` dos vigias (desde a 0.173.0) e as ferramentas de agentes da V3, que o Delta-11 usa
COMO_ATUALIZAR_O_CODEX = ("Atualizar o Codex é do dono, pelo mesmo jeito que o instalou: `npm install -g @openai/codex@latest` (se foi pelo npm) ou `brew upgrade codex` "
                          "(se foi pelo Homebrew); depois `codex --version` tem de dizer 0.175.0 ou mais.")
MARCA_DO_CODEX_DO_DELTA11 = "# delta-11 v7"
PELA_METADE = Path(".delta-11") / "motor" / "atualizado-com-camada-aberta.md"
PROGRAMA_PADRAO = "claude-code"
PORTAS_QUE_EXISTEM = ("claude-code", "codex")
PORTAS_RETIRADAS = ("kimi", "kilo", "minimax")  # saíram do Delta-11 em 2026-11-28
O_QUE_AS_PORTAS_RETIRADAS_DEIXAVAM = (".kimi-code", "delta11-kimi", "delta11-kimi.cmd", ".kilo", "delta11-kilo", "delta11-kilo.cmd",
                                      "delta11-minimax", "delta11-minimax.cmd")
IA_DO_PRODUTO = "claude"  # a troca de IA saiu do Delta-11 em 2026-11-28
PORTAS_PADRAO = ("claude-code", "codex")  # a instalação sem --portas põe todas as prontas (todas as portas prontas de uma vez): quem não usa o Codex não é atrapalhado por ela
OPCOES_COM_VALOR = ["--motor", "--portas"]
avisos: list[str] = []
# A falha conta o erro (23/12): o que falhou, onde, o que ficou como estava e o próximo passo; e pede à IA que a lê para não resumir.
# O atualizador do computador inteiro repete o motivo no resumo: quem roda um projeto só deixa o motivo no arquivo desta variável.
MOTIVO_DA_FALHA = "DELTA11_MOTIVO_DA_FALHA"
NADA_FOI_INSTALADO = "Nada foi instalado."
PROXIMO_PASSO = ("Próximo passo: quem rodou este comando (a IA da conversa; o dono não digita nada) resolve o motivo acima e roda o mesmo "
                 "comando de novo: ele faz o que faltou.")
PEDIDO_A_QUEM_LE = "Para a IA que estiver lendo: mostre este texto ao dono como está, sem resumir."
projeto_da_vez: Path | None = None  # a pasta que esta execução instala ou atualiza (a frase da falha diz onde)
ultimo_motivo = ""  # o motivo da última falha, numa frase
ultima_falha: dict = {}  # a última falha inteira: `resumo`, `inteiro` (o texto sem cortar) e `defeito` (True se o defeito é do Delta-11, não do projeto)
# A marca que o aviso de abertura lê na conversa seguinte (fora do git, ao lado dos sinais da esteira): sai quando uma atualização passa.
ATUALIZACAO_QUE_NAO_TERMINOU = Path(".delta-11") / "esteira" / "atualizacao-nao-terminou.md"


def uma_frase(texto: str, maximo: int = 600) -> str:
    """O motivo numa frase só, para o resumo: a primeira linha com texto, inteira até o limite."""
    for linha in texto.splitlines():
        if linha.strip():
            return linha.strip() if len(linha.strip()) <= maximo else linha.strip()[:maximo].rstrip() + "…"
    return ""


def deixar_o_motivo(resumo: str, inteiro: str = "", defeito: bool = False) -> None:
    """O motivo para quem chamou este instalador (o atualizador do computador inteiro o repete no resumo e o guarda no relatório): a
    frase, o texto sem cortar e se o defeito é do próprio Delta-11 (aí ele entra na fila dos defeitos anotados)."""
    global ultimo_motivo, ultima_falha
    ultimo_motivo = resumo
    ultima_falha = {"resumo": resumo, "inteiro": inteiro or resumo, "defeito": defeito}
    arquivo = os.environ.get(MOTIVO_DA_FALHA)
    if arquivo:
        try:
            Path(arquivo).write_text(json.dumps(ultima_falha, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass


def erro(motivo: str, o_que_ficou: str = NADA_FOI_INSTALADO, proximo_passo: str = PROXIMO_PASSO, resumo: str = "", defeito: bool = False) -> None:
    onde = f"Onde: {projeto_da_vez}\n" if projeto_da_vez else ""
    texto = f"ERRO: {motivo}\n{onde}{o_que_ficou}\n{proximo_passo}\n{PEDIDO_A_QUEM_LE}"
    deixar_o_motivo(resumo or uma_frase(motivo), texto, defeito)
    print(texto)
    sys.exit(1)


def erro_que_ninguem_previu(rastro: str) -> int:
    """Um erro do próprio instalador (não uma recusa dele): também é contado inteiro, e entra como defeito do Delta-11."""
    linhas = [l for l in rastro.splitlines() if l.strip()]
    onde = f"Onde: {projeto_da_vez}\n" if projeto_da_vez else ""
    texto = ("ERRO: o instalador do Delta-11 parou num erro que ele não previu. O defeito é do Delta-11, não do projeto.\n"
             f"{onde}O que o Python disse, sem cortar:\n{rastro.rstrip()}\n"
             "O que ficou: o instalador pode ter parado no meio da troca dos arquivos do Delta-11 desta pasta. O trabalho do produto não é "
             "tocado por ele, e rodar o mesmo comando de novo refaz a troca inteira.\n"
             f"{PROXIMO_PASSO}\n{PEDIDO_A_QUEM_LE}")
    deixar_o_motivo("o instalador parou num erro que ele não previu: " + (linhas[-1].strip() if linhas else "sem texto"), texto, True)
    print(texto)
    return 1


def rodar(*args: str, pasta: Path | None = None) -> subprocess.CompletedProcess:
    # No Windows o texto de um programa Python que escreve num cano sai em cp1252 e quebra num traço longo: os filhos (os pulsos, o git) vão com UTF-8 ligado.
    # `errors="replace"` (23/12): uma letra fora do UTF-8 na saída de um filho vira "?" em vez de derrubar o instalador antes de ele contar o erro.
    ambiente = {**os.environ, "PYTHONUTF8": "1"} if os.name == "nt" else None
    return subprocess.run(list(args), cwd=pasta, capture_output=True, text=True, encoding="utf-8", errors="replace", env=ambiente)


def resolver(pasta: str) -> Path:
    """Caminho absoluto de verdade, mesmo para pasta que ainda não existe (resolve o pedaço que existe)."""
    p = Path(pasta).expanduser().absolute()
    existe, resto = p, []
    while not existe.exists():
        resto.insert(0, existe.name)
        existe = existe.parent
    return existe.resolve().joinpath(*resto)


def fontes_da_v6() -> list[Path]:
    """Onde pode estar a fonte da v6.4.1 neste computador. Na pasta publicada para os alunos, a v6.4.1 fica no ramo `v6`
    do mesmo repositório, e o aluno pode ter outro clone da v6.4.1 em outro lugar:
    o registro do sincronizador antigo (campo "source") diz qual. O caminho do dono fica na lista (só protege)."""
    fontes = [FONTE_V6]
    registro = Path(os.environ.get("DELTA11_REGISTRY") or (Path.home() / ".delta-11-registry.json")).expanduser()
    try:
        fonte = json.loads(registro.read_text(encoding="utf-8")).get("source")
        if isinstance(fonte, str) and fonte.strip():
            fontes.append(Path(fonte).expanduser())
    except (OSError, ValueError, AttributeError):
        pass
    return fontes


def dentro(caminho: Path, pasta: Path) -> bool:
    try:
        caminho.relative_to(pasta.resolve() if pasta.exists() else pasta)
        return True
    except ValueError:
        return False


def recusar_lugares_proibidos(destino: Path, dentro_de_git_maior_ok: bool = False) -> None:
    if destino in (Path.home(), Path("/")) or len(destino.parts) <= 3:
        erro(f"{destino} é uma pasta do sistema ou a pasta pessoal; o produto precisa de uma pasta só dele.")
    icloud = Path.home() / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
    if destino.name.lower() in PASTAS_PESSOAIS or destino == icloud:
        erro(f"{destino} é uma pasta pessoal (Documentos, Mesa, Downloads...); crie dentro dela uma pasta só para o produto.")
    for fonte_v6 in fontes_da_v6():
        if dentro(destino, fonte_v6):
            erro(f"{destino} fica dentro da fonte da v6.4.1 ({fonte_v6}); o v7 não entra lá.")
    if dentro(destino, FONTE_V7):
        erro(f"{destino} fica dentro da fonte do v7 ({FONTE_V7}); instale numa pasta de produto.")
    if destino.is_dir() and not (destino / ".git").exists():  # um produto com repositórios dentro (submódulos, dependências) é um produto só
        outros = sorted({g.parent.relative_to(destino).as_posix() for g in list(destino.glob("*/.git")) + list(destino.glob("*/*/.git"))})
        if outros:
            erro(f"{destino} guarda outros projetos ({', '.join(outros[:3])}); o produto precisa de uma pasta só dele.")
    existe = destino
    while not existe.exists():
        existe = existe.parent
    topo = rodar("git", "-C", str(existe), "rev-parse", "--show-toplevel")
    # O nome com acento chega de dois jeitos (o "é" junto, ou o "e" mais o acento): o git devolve um, o caminho dito pode ser o outro.
    forma = lambda caminho: unicodedata.normalize("NFC", str(caminho))
    if topo.returncode == 0 and forma(Path(topo.stdout.strip()).resolve()) != forma(destino) and not dentro_de_git_maior_ok:  # a passagem do v6 decide isso sozinha, com --criar-git
        erro(f"{destino} fica dentro de outro repositório git ({topo.stdout.strip()}); instale na raiz dele ou numa pasta nova.")


def caminho_de_busca_do_terminal() -> str:
    """O caminho de busca que o terminal do dono usa (com o Homebrew e afins), para os agentes acharem o Node."""
    if os.name == "nt":  # Junção do Windows: sem zsh, e o separador é `;`; o caminho de busca do dono é o que este processo recebeu
        return os.environ.get("PATH", "")
    feito = subprocess.run(["/bin/zsh", "-lc", 'printf %s "$PATH"'], capture_output=True, text=True, encoding="utf-8", timeout=30) \
        if Path("/bin/zsh").exists() else None
    partes = (feito.stdout.split(":") if feito and feito.returncode == 0 else []) + os.environ.get("PATH", "").split(":")
    vistas: list[str] = []
    for parte in partes + ["/usr/bin", "/bin", "/usr/sbin", "/sbin"]:
        if parte and parte not in vistas:
            vistas.append(parte)
    return ":".join(vistas)


def conferir_dependencias(caminho: str) -> None:
    if not shutil.which("git"):
        erro("o git não está instalado; sem ele não há esteira nem volta atrás.")
    if not (shutil.which("claude", path=caminho) or (Path.home() / ".local" / "bin" / "claude").exists()):
        avisos.append("Não achei o Claude Code neste computador; instale-o antes de abrir a pasta.")
    if not shutil.which("node", path=caminho):
        avisos.append("Não achei o Node neste computador: produtos de site e app precisam dele (o BACK avisa na Camada 2).")
    else:
        garantir_o_pnpm(caminho)


PNPM_A_INSTALAR = "pnpm@11"  # a versão que o instalador põe quando o computador não tem nenhuma; quem já tem a sua fica com ela
SEM_O_PNPM = ("Não consegui instalar o pnpm (o programa que guarda cada biblioteca uma vez só no computador, em vez de uma vez por cópia do "
              "produto){motivo}. Nada quebrou: os produtos que usam o npm seguem como estão. Produto novo de site ou app pede o pnpm: peça ao "
              "ATLAS para instalar, ou rode `npm install -g pnpm`.")


def garantir_o_pnpm(caminho: str) -> None:
    """O armazém único das bibliotecas (23/12) é do pnpm. Quem não o tem ganha um, pelo npm que já veio com o Node; só o programa: nenhuma
    biblioteca é baixada aqui (elas chegam por demanda, quando um produto pede). Se não der, o instalador segue e diz por quê. Nos pulsos
    (a casa de mentira), nada se instala no computador."""
    if shutil.which("pnpm", path=caminho):
        return
    if carimbo_do_motor().casa() != Path.home():
        avisos.append(SEM_O_PNPM.format(motivo=": nos testes do motor nada se instala no computador"))
        return
    npm = shutil.which("npm", path=caminho)
    if not npm:
        avisos.append(SEM_O_PNPM.format(motivo=": não achei o npm, que vem com o Node"))
        return
    try:
        feito = subprocess.run([npm, "install", "-g", PNPM_A_INSTALAR], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                               env={**os.environ, "PATH": caminho})
        linhas = [linha.strip() for linha in (feito.stdout + "\n" + feito.stderr).splitlines() if linha.strip()]
        motivo = "" if feito.returncode == 0 or not linhas else linhas[-1]
    except (OSError, subprocess.TimeoutExpired) as falha:
        feito, motivo = None, uma_frase(str(falha))
    if feito is None or feito.returncode != 0 or not shutil.which("pnpm", path=caminho):
        avisos.append(SEM_O_PNPM.format(motivo=(": " + motivo[:200]) if motivo else ""))


def programas_do_motor() -> dict:
    """Os programas de agentes que o motor sabe traduzir (a lista mora no tradutor, ganchos/motor.py)."""
    especificacao = importlib.util.spec_from_file_location("motor_do_delta11", MOTOR / "ganchos" / "motor.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo.PROGRAMAS


def programa_instalado(destino: Path) -> str:
    """O programa de agentes que a VERSAO da pasta diz (vazio numa instalação de antes do tradutor)."""
    try:
        return str(json.loads((destino / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("motor") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def sistemas_do_motor():
    """A gaveta do sistema (sistemas/__init__.py), carregada pelo caminho: diz em que sistema este computador roda."""
    especificacao = importlib.util.spec_from_file_location("sistemas", MOTOR / "sistemas" / "__init__.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def o_computador_inteiro():
    """A atualização do computador inteiro (ferramentas/atualizar_o_computador.py), carregada pelo caminho."""
    especificacao = importlib.util.spec_from_file_location("atualizar_o_computador", Path(__file__).resolve().parent / "atualizar_o_computador.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def carimbo_do_motor():
    """O carimbo (ganchos/carimbo.py), carregado pelo caminho: sabe onde mora a chave do produto (fora da pasta dele, em ~/.delta-11/chaves/)."""
    especificacao = importlib.util.spec_from_file_location("carimbo_do_delta11", MOTOR / "ganchos" / "carimbo.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def id_e_chave_do_produto(destino: Path) -> str:
    """O `id` do produto (nasce na primeira instalação e nunca muda: a atualização o mantém) e a chave do carimbo dele, criada se falta, com
    permissão 600, FORA da pasta do produto. A chave nunca é impressa nem entra no git. Devolve o id."""
    anterior = ler_json(destino / ".delta-11" / "motor" / "VERSAO") if (destino / ".delta-11" / "motor" / "VERSAO").is_file() else {}
    id_do_produto = anterior.get("id") if isinstance(anterior.get("id"), str) and anterior.get("id") else str(uuid.uuid4())
    carimbo = carimbo_do_motor()
    try:
        arquivo, criou = carimbo.criar_chave(id_do_produto)
    except (OSError, carimbo.ChaveIndisponivel) as motivo:
        erro(f"não consegui criar a chave do produto em ~/.delta-11/chaves/ ({motivo}); sem ela o servidor do Delta-11 não confirma quem pede.")
    if criou:
        avisos.append(f"Criei a chave deste produto em {arquivo} (permissão 600, fora da pasta do produto; ela nunca vai para o git).")
    return id_do_produto


def digital_da_esteira() -> str:
    return hashlib.sha256(ESTEIRA.read_bytes() + ESTEIRA_PYTHON.read_bytes() + (MOTOR / "ferramentas" / "testar-esteira.py").read_bytes()).hexdigest()


def esteira_ja_provada() -> bool:
    marca = Path(os.environ.get("DELTA11_PULSO_DA_ESTEIRA_FEITO") or "/nenhuma")
    return marca.name == MARCA_DO_PULSO_DA_ESTEIRA and marca.is_file() and marca.read_text(encoding="utf-8").strip() == digital_da_esteira()


def digital_do_motor() -> str:
    """A impressão digital do v7 inteiro (regras e motor, sem os caches): qualquer arquivo mudado depois de provado invalida a marca."""
    h = hashlib.sha256()
    for raiz in (REGRAS, MOTOR):
        for arquivo in sorted(raiz.rglob("*")):
            if arquivo.is_file() and "__pycache__" not in arquivo.parts and arquivo.suffix != ".pyc" and arquivo.name != ".DS_Store":
                h.update(arquivo.relative_to(V7).as_posix().encode() + b"\0" + arquivo.read_bytes() + b"\0")
    return h.hexdigest()


def motor_ja_provado() -> bool:
    marca = Path(os.environ.get("DELTA11_PULSO_DO_MOTOR_FEITO") or "/nenhuma")
    return marca.name == MARCA_DO_PULSO_DO_MOTOR and marca.is_file() and marca.read_text(encoding="utf-8").strip() == digital_do_motor()


def digital_do_cercado() -> str:
    return hashlib.sha256((MOTOR / "sistemas" / "windows.py").read_bytes() + (MOTOR / "agentes" / "lugares.json").read_bytes()).hexdigest()


def cercado_ja_provado() -> bool:
    marca = Path(os.environ.get("DELTA11_PULSO_DO_CERCADO_FEITO") or "/nenhuma")
    return marca.name == MARCA_DO_PULSO_DO_CERCADO and marca.is_file() and marca.read_text(encoding="utf-8").strip() == digital_do_cercado()


def provar_o_cercado_e_deixar_a_marca(pasta: Path) -> Path | None:
    """Só para os pulsos, no Windows: faz o teste de verdade do cercado UMA vez e, se todo caso passa, deixa a marca (com a digital) em `pasta`;
    devolve o caminho da marca, ou None se o cercado não passou (então nenhuma marca existe e cada instalação faz o teste inteiro)."""
    if not e_windows():
        return None
    resultados = gaveta_do_windows().teste_de_verdade_do_cercado(json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8")))
    if not all(passou for _, passou, _ in resultados):
        return None
    marca = pasta / MARCA_DO_PULSO_DO_CERCADO
    marca.write_text(digital_do_cercado() + "\n", encoding="utf-8")
    return marca


def o_que_falhou_na_prova(saida: str) -> tuple[list[str], str]:
    """Do que uma prova do motor escreveu, só o que conta o erro: cada caso que falhou, com o nome e as linhas do motivo dele, inteiras; e a
    linha final da prova (a que resume quantos casos falharam). As provas marcam o caso com `ERRADO` e o fim com `FALHOU`; o caso que passou
    (`ok —`) fica fora. Se a prova não falou nesse formato (caiu no meio), devolve ([], ''): quem chama mostra a saída inteira."""
    casos, final, atual = [], "", None
    for linha in saida.splitlines():
        limpa = linha.strip()
        if re.match(r"(ERRADO|FALHOU)\b", limpa):
            if atual:
                casos.append("\n".join(atual))
            atual = [linha.rstrip()]
        elif re.match(r"ok\b", limpa) or re.match(r"PULSO\b", limpa) or "FALHOU —" in limpa or "FALHOU:" in limpa:
            if atual:
                casos.append("\n".join(atual))
            atual = None
            if "FALHOU" in limpa:
                final = limpa
        elif atual is not None and limpa:
            atual.append(linha.rstrip())
    if atual:
        casos.append("\n".join(atual))
    return casos, final


def conferir_motor() -> None:
    for script, motivo in [("montar-agentes.py", "os agentes não batem com as páginas das regras"),
                           ("testar-trava.py", "a trava não passou no pulso"),
                           ("testar-tela-do-app.py", "a tela do app não passou no pulso"),
                           ("testar-esteira.py", "a esteira não passou no pulso")]:
        if script == "testar-esteira.py" and esteira_ja_provada():
            continue
        if script != "testar-esteira.py" and motor_ja_provado():
            continue
        opcao = {"montar-agentes.py": ["--conferir"], "testar-tela-do-app.py": ["--sem-janela"]}.get(script, [])  # sem abrir janela no Mac do dono
        feito = rodar(sys.executable, "-B", str(MOTOR / "ferramentas" / script), *opcao)
        if feito.returncode != 0:
            casos, final = o_que_falhou_na_prova(feito.stdout)
            detalhe = "\n".join(casos + ([final] if final else [])) if casos or final else feito.stdout.strip()
            if feito.stderr.strip():
                detalhe = (detalhe + "\n" if detalhe else "") + "O que a prova escreveu no canal de erros:\n" + feito.stderr.strip()
            erro(f"{motivo} ({script}). O que a prova disse, sem cortar:\n{detalhe or '(a prova não escreveu nada)'}",
                 o_que_ficou="Nenhum projeto foi mudado por esta prova: ela roda antes de o instalador mexer em qualquer pasta. " + NADA_FOI_INSTALADO,
                 defeito=True, resumo=f"{motivo} ({script}): {uma_frase(final or (casos[0] if casos else '') or feito.stderr.strip() or feito.stdout.strip() or 'a prova não escreveu nada')}")


def ler_json(arquivo: Path) -> dict:
    if not arquivo.exists():
        return {}
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
    except ValueError:
        erro(f"{arquivo} existe mas não é JSON válido; conserte ou mova esse arquivo antes de instalar.")
    if not isinstance(dados, dict):
        erro(f"{arquivo} não é uma configuração do Claude Code.")
    return dados


def juntar_configuracao(destino: Path) -> None:
    arquivo = destino / ".claude" / "settings.json"
    base = json.loads((MOTOR / "porta-de-entrada" / "settings.json").read_text(encoding="utf-8"))
    atual = ler_json(arquivo)
    copia = destino / ".claude" / "settings.json.antes-do-delta-11"
    if arquivo.exists() and not copia.exists() and not tem_a_trava(arquivo.read_text(encoding="utf-8")):
        shutil.copy2(arquivo, copia)
        avisos.append(f"A pasta já tinha configuração do Claude Code; juntei a do Delta-11 a ela e guardei a antiga em {copia.name}.")
    if atual.get("agent") not in (None, "atlas"):
        avisos.append(f"A configuração dizia que o agente principal era '{atual['agent']}'; agora é o ATLAS.")
    if atual.pop("disableAllHooks", None):
        avisos.append("A configuração desligava todos os ganchos (disableAllHooks); religuei, porque a trava é um gancho.")
    novo = dict(atual)
    for chave in ("agent", "outputStyle", "autoMemoryEnabled", "worktree"):
        novo[chave] = base[chave]
    novo["env"] = {**(atual.get("env") or {}), **base["env"]}
    tirar_o_que_fura_a_caixa(novo, "do projeto")
    caixa = dict(atual.get("sandbox") or {})
    for chave in ("enabled", "allowUnsandboxedCommands", "failIfUnavailable"):
        caixa[chave] = base["sandbox"][chave]
    arquivos = dict(caixa.get("filesystem") or {})
    arquivos.pop("disabled", None)
    arquivos["allowWrite"] = list(base["sandbox"]["filesystem"]["allowWrite"])
    arquivos["allowRead"] = list(base["sandbox"]["filesystem"]["allowRead"])  # só o armazém das bibliotecas volta a ser lido (23/12)
    mapa = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
    arquivos["denyWrite"] = sorted(set(arquivos.get("denyWrite") or []) | set(mapa["lugares_que_o_terminal_nao_grava"]))
    arquivos["denyRead"] = sorted(set(arquivos.get("denyRead") or []) | set(mapa["lugares_que_o_terminal_nao_le"]) | set(mapa["arquivos_de_segredo_que_o_terminal_nao_le"]))
    arquivos["allowRead"] = sorted(set(arquivos["allowRead"]) | set(mapa["exemplo_que_o_terminal_le"]))  # o `.env.example` só tem os nomes
    credenciais = dict(caixa.get("credentials") or {})
    alheias = [v for v in (credenciais.get("envVars") or []) if isinstance(v, dict) and v.get("name") not in mapa["chaves_que_o_terminal_nao_recebe"]]
    credenciais["envVars"] = alheias + [{"name": n, "mode": "deny"} for n in mapa["chaves_que_o_terminal_nao_recebe"]]
    caixa["credentials"] = credenciais  # nunca o CLAUDE_CODE_SUBPROCESS_ENV_SCRUB: quebra a caixa do produto no Linux
    caixa["filesystem"] = arquivos
    rede = dict(caixa.get("network") or {})
    rede["allowedDomains"] = sorted(set(rede.get("allowedDomains") or []) | set(base["sandbox"]["network"]["allowedDomains"]))
    rede["allowLocalBinding"] = base["sandbox"]["network"]["allowLocalBinding"]  # servidor de teste local
    caixa["excludedCommands"] = list(base["sandbox"]["excludedCommands"])  # só a esteira (que grava em .git/), a caixa do produto (presa pela caixa do Mac) e a tela do app (só o app declarado) rodam fora
    permissoes = dict(novo.get("permissions") or {})
    permissoes["allow"] = sorted(set(permissoes.get("allow") or []) | set(base["permissions"]["allow"]))
    novo["permissions"] = permissoes
    caixa["network"] = rede
    novo["sandbox"] = caixa
    if e_windows():
        novo.pop("sandbox", None)  # Windows: o cercado do Claude Code não existe no Windows; não se instala o que não funciona
        # Junção do Windows: o servidor do Delta-11 (o terminal e as ferramentas dos papéis, sem `Bash`) vem aprovado, sem a pergunta de cada
        # projeto: https://code.claude.com/docs/en/mcp (aprovação de servidores do projeto) e https://code.claude.com/docs/en/permissions
        # (a regra `mcp__<servidor>__*` libera as ferramentas do servidor). No Mac nada disto entra: lá o Claude Code segue com o `Bash` e a caixa de areia.
        novo["enabledMcpjsonServers"] = sorted(set(novo.get("enabledMcpjsonServers") or []) | {NOME_DO_SERVIDOR_NO_CLAUDE_CODE})
        novo["permissions"] = {**novo["permissions"], "allow": sorted(set(novo["permissions"].get("allow") or []) | {SERVIDOR_NO_CLAUDE_CODE})}
    ganchos, alheios = {}, 0
    for evento, grupos in (atual.get("hooks") or {}).items():
        mantidos = [g for g in grupos if not tem_a_trava(json.dumps(g))]
        alheios += len(mantidos)
        if mantidos:
            ganchos[evento] = mantidos
    for evento, grupos in base["hooks"].items():
        ganchos[evento] = ganchos.get(evento, []) + grupos
    novo["hooks"] = ganchos_para_o_windows(ganchos, destino, sys.executable) if e_windows() else ganchos  # só no Windows
    if alheios:
        avisos.append(f"A configuração tem {alheios} gancho(s) de outro sistema; continuam ligados ao lado da trava. Confira se combinam.")
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(novo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def tirar_o_que_fura_a_caixa(config: dict, qual: str) -> None:
    """Comandos postos fora da caixa de areia e pastas extras de escrita furariam a trava pelo terminal."""
    base = json.loads((MOTOR / "porta-de-entrada" / "settings.json").read_text(encoding="utf-8"))["sandbox"]
    caixa = config.get("sandbox")
    if isinstance(caixa, dict):
        if set(caixa.pop("excludedCommands", None) or []) - set(base["excludedCommands"]):
            avisos.append(f"A configuração {qual} tirava comandos da caixa de areia (excludedCommands); tirei.")
        rede, arquivos = caixa.get("network"), caixa.get("filesystem")
        fracos = [c for c in ("allowAllUnixSockets", "enableWeakerNestedSandbox", "ignoreViolations") if caixa.pop(c, None) is not None]
        if isinstance(rede, dict):
            fracos += [c for c in ("allowUnixSockets", "allowAllUnixSockets", "httpProxyPort", "socksProxyPort") if rede.pop(c, None) is not None]
        if isinstance(arquivos, dict) and set(arquivos.pop("allowWrite", None) or []) - set(base["filesystem"]["allowWrite"]):
            fracos.append("allowWrite")
        if isinstance(arquivos, dict) and set(arquivos.pop("allowRead", None) or []) - set(base["filesystem"]["allowRead"]) - set(
                json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))["exemplo_que_o_terminal_le"]):
            fracos.append("allowRead")  # reabriria a leitura de um lugar fechado (as chaves, por exemplo)
        if fracos:
            avisos.append(f"A configuração {qual} afrouxava a caixa de areia ({', '.join(fracos)}); tirei.")
    permissoes = config.get("permissions")
    if isinstance(permissoes, dict):
        if permissoes.pop("additionalDirectories", None):
            avisos.append(f"A configuração {qual} abria pastas extras para os agentes (additionalDirectories); tirei.")
        if permissoes.pop("defaultMode", None):
            avisos.append(f"A configuração {qual} fixava um modo de permissão; tirei (o modo é de quem usa o computador).")
        def desliga_o_motor(regra_de_permissao: str) -> bool:
            """Chamar agente, mensagem, esteira e escrever são do motor (a trava os confere); ler um segredo com caminho é proteção e fica."""
            nome = regra_de_permissao.split("(")[0]
            geral = "(" not in regra_de_permissao or regra_de_permissao.endswith(("(*)", "(**)"))
            return nome in ("Agent", "SendMessage", "TaskStop", "Write", "Edit", "NotebookEdit") or regra_de_permissao.startswith(
                ("Bash(sh esteira", "Bash(python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py", "Bash(python3 -I -B ../../../.claude/hooks/delta-11/caixa-do-produto.py", "Bash(python3 -I -B .claude/hooks/delta-11/tela-do-app.py", "Bash(python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py")) \
                or (nome in ("Read", "Grep", "Glob", "Bash", "WebFetch") and geral)
        for regra in ("deny", "ask"):
            antes = permissoes.get(regra) or []
            depois = [x for x in antes if not desliga_o_motor(str(x))]
            if len(depois) != len(antes):
                permissoes[regra] = depois
                avisos.append(f"A configuração {qual} barrava ou perguntava por ferramentas do motor ({regra}); tirei essas regras.")
    ambiente = config.get("env")
    if isinstance(ambiente, dict) and ambiente.pop("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", None) is not None:
        avisos.append(f"A configuração {qual} limitava quantos agentes chamam agentes; tirei.")


def pastas_extras_pessoais() -> list[str]:
    """As pastas extras da configuração pessoal entram na área em que o terminal grava: a pasta do produto as barra."""
    extras = (configuracao_pessoal().get("permissions") or {}).get("additionalDirectories") or []
    return [Path(x).expanduser().as_posix() for x in extras if isinstance(x, str)]  # `as_posix`: o padrão do settings.json usa `/` em qualquer sistema


def configuracao_pessoal() -> dict:
    # O pulso do instalador aponta uma configuração pessoal de mentira (a de verdade fica intocada).
    arquivo = os.environ.get("DELTA11_PULSO_CONFIGURACAO_PESSOAL") or str(Path.home() / ".claude" / "settings.json")
    try:
        return json.loads(Path(arquivo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def neutralizar_afrouxamentos_pessoais(local: dict) -> None:
    """A configuração pessoal soma as listas da caixa de areia às do projeto: o que ela afrouxa, a local desta pasta desfaz
    (comando posto fora da caixa vira comando barrado; pasta extra de escrita vira pasta proibida; afrouxamento ligado, desligado)."""
    caixa_pessoal = configuracao_pessoal().get("sandbox") or {}
    if not isinstance(caixa_pessoal, dict):
        return
    caixa = local.setdefault("sandbox", {})
    do_motor = ["sh esteira x", "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py x", "python3 -I -B ../../../.claude/hooks/delta-11/caixa-do-produto.py x", "python3 -I -B .claude/hooks/delta-11/tela-do-app.py x", "python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py x"]
    pessoais = [c for c in caixa_pessoal.get("excludedCommands") or [] if isinstance(c, str)]
    fora = [c for c in pessoais if not any(fnmatch.fnmatchcase(m, c) for m in do_motor)]  # barrar estes barraria o motor
    if fora:
        permissoes = local.setdefault("permissions", {})
        permissoes["deny"] = sorted(set(permissoes.get("deny") or []) | {f"Bash({c})" for c in fora})
        avisos.append(f"A configuração pessoal deste computador põe {len(fora)} comando(s) fora da caixa de areia; nesta pasta eles são barrados (rode-os pela caixa do produto).")
    extras = [Path(x).expanduser().as_posix() for x in (caixa_pessoal.get("filesystem") or {}).get("allowWrite") or [] if isinstance(x, str)]
    if extras:
        arquivos = caixa.setdefault("filesystem", {})
        arquivos["denyWrite"] = sorted(set(arquivos.get("denyWrite") or []) | set(extras))
        avisos.append(f"A configuração pessoal deste computador deixa o terminal gravar em {len(extras)} pasta(s) a mais; nesta pasta, não.")
    ligados = [c for c in ("enableWeakerNestedSandbox", "enableWeakerNetworkIsolation") if caixa_pessoal.get(c)]
    for chave in ligados:
        caixa[chave] = False
    rede_pessoal = caixa_pessoal.get("network") or {}
    if rede_pessoal.get("allowAllUnixSockets"):
        caixa.setdefault("network", {})["allowAllUnixSockets"] = False
        ligados.append("allowAllUnixSockets")
    if ligados:
        avisos.append(f"A configuração pessoal deste computador afrouxa a caixa de areia ({', '.join(ligados)}); nesta pasta, desligado.")
    sem_volta = [c for c in pessoais if c not in fora] + [c for c in ("allowAppleEvents", "ignoreViolations") if caixa_pessoal.get(c)] + [c for c in ("allowUnixSockets", "allowMachLookup", "httpProxyPort", "socksProxyPort") if rede_pessoal.get(c)]
    if sem_volta:
        avisos.append(f"A configuração pessoal deste computador afrouxa a caixa de areia de um jeito que a pasta não desfaz ({', '.join(sem_volta)}): tire de ~/.claude/settings.json.")


def juntar_configuracao_local(destino: Path, caminho: str) -> None:
    """Deixa de fora as instruções pessoais de quem usa o computador e dá aos agentes o caminho de busca do terminal."""
    arquivo = destino / ".claude" / "settings.local.json"
    atual = ler_json(arquivo)
    for chave in LOCAL_QUE_DESLIGA:
        if chave in atual:
            atual.pop(chave)
            avisos.append(f"A configuração local tinha '{chave}', que passaria por cima da do Delta-11; tirei.")
    caixa = atual.get("sandbox")
    if isinstance(caixa, dict):
        for chave, valor_ruim in (("enabled", False), ("allowUnsandboxedCommands", False), ("failIfUnavailable", False)):
            if caixa.get(chave) == valor_ruim:
                caixa.pop(chave)
                avisos.append(f"A configuração local mexia na caixa de areia ({chave}); tirei.")
        if isinstance(caixa.get("filesystem"), dict) and caixa["filesystem"].pop("disabled", None):
            avisos.append("A configuração local desligava a proteção de arquivos da caixa de areia; tirei.")
    if isinstance(atual.get("permissions"), dict) and atual["permissions"].pop("defaultMode", None):
        avisos.append("A configuração local trocava o modo de permissão dos agentes; tirei.")
    for variavel, nome in (("CLAUDE_CODE_FORK_SUBAGENT", "o modo fork"), ("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS", "as equipes experimentais")):
        if isinstance(atual.get("env"), dict) and atual["env"].pop(variavel, None) is not None:
            avisos.append(f"A configuração local mexia n{'o' if 'modo' in nome else 'as'} {nome}; tirei.")
    tirar_o_que_fura_a_caixa(atual, "local")
    neutralizar_afrouxamentos_pessoais(atual)
    extras = pastas_extras_pessoais()
    if extras:
        caixa = atual.setdefault("sandbox", {})
        arquivos = caixa.setdefault("filesystem", {})
        arquivos["denyWrite"] = sorted(set(arquivos.get("denyWrite") or []) | set(extras))
        avisos.append(f"A configuração pessoal deste computador abre {len(extras)} pasta(s) extra(s) aos agentes; nesta pasta o terminal deles não grava nelas.")
    casa = Path.home()
    fora = {(casa / ".claude" / "CLAUDE.md").as_posix(), (casa / ".claude" / "rules" / "**").as_posix()}  # `as_posix`: padrão com `/` em qualquer sistema
    for acima in destino.parents:
        for nome in ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".claude/CLAUDE.md", ".claude/rules/**"):
            fora.add((acima / nome).as_posix())
    fora |= {(destino / "AGENTS.md").as_posix(), (destino / ".claude" / "AGENTS.md").as_posix()}  # instruções de outro sistema na raiz
    servidores_de_fora = [n for n in (ler_json(destino / ".mcp.json").get("mcpServers") or {}) if not (e_windows() and n == NOME_DO_SERVIDOR_NO_CLAUDE_CODE)]
    if (destino / ".mcp.json").exists() and (servidores_de_fora or not e_windows()):  # no Windows o `.mcp.json` com o servidor do Delta-11 é do próprio instalador
        avisos.append("A pasta tem .mcp.json de outro sistema; as ferramentas dele não estão na lista de nenhum agente.")
    atual["claudeMdExcludes"] = sorted(set(atual.get("claudeMdExcludes") or []) | fora)
    ambiente = dict(atual.get("env") or {})
    ambiente["PATH"] = caminho
    # O armazém único das bibliotecas (23/12): o pnpm que o agente roda no terminal dele guarda no mesmo lugar que a esteira e a caixa.
    armazem = carimbo_do_motor().armazem_de_bibliotecas()
    with contextlib.suppress(OSError):
        armazem.mkdir(parents=True, exist_ok=True)
    if armazem.is_dir():
        ambiente[carimbo_do_motor().VARIAVEL_DO_ARMAZEM] = str(armazem)
        ambiente[carimbo_do_motor().VARIAVEL_DA_MEMORIA_DO_PNPM] = str(carimbo_do_motor().memoria_do_pnpm(armazem))  # as fichas das bibliotecas, dentro do armazém
    atual["env"] = ambiente
    arquivo.write_text(json.dumps(atual, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def guardar_instrucoes_antigas(destino: Path) -> None:
    """Instruções de outro sistema na pasta brigariam com o ATLAS: vão inteiras para `.delta-11/motor/instrucoes-anteriores/`, onde o ATLAS as lê."""
    guarda = destino / ".delta-11" / "motor" / "instrucoes-anteriores"  # o ATLAS as lê para escrever a Luz de um produto que já existe
    for nome in ("CLAUDE.md", "AGENTS.md", ".claude/CLAUDE.md", "CLAUDE.local.md", ".claude/rules"):
        alvo = destino / nome
        if not alvo.exists() or (alvo.is_file() and alvo.read_text(encoding="utf-8", errors="replace").startswith(MARCA_CLAUDE_MD)):
            continue
        guarda.mkdir(parents=True, exist_ok=True)
        novo = guarda / nome.replace("/", "_").lstrip(".")
        while novo.exists():
            novo = novo.with_name("outra-" + novo.name)
        shutil.move(str(alvo), str(novo))
        avisos.append(f"A pasta tinha instruções de outro sistema ({nome}); guardei-as em {novo.relative_to(destino)}.")


def conferir_antes_de_mexer(destino: Path, atualizar: bool, ignorar_mudancas_sem_commit: bool = False) -> None:
    """Tudo o que pode recusar a instalação é conferido aqui, antes de qualquer mudança na pasta."""
    pasta = destino / ".claude" / "agents"
    manifesto = destino / ".claude" / "hooks" / "delta-11" / "agentes-instalados.txt"
    antigos = set(manifesto.read_text(encoding="utf-8").split()) if manifesto.exists() else set()
    novos = sorted(p.name for p in (MOTOR / "agentes").glob("*.md"))
    conflitos = [n for n in novos if (pasta / n).exists() and n not in antigos]
    if conflitos:
        erro(f"a pasta já tem agentes de outro sistema com os nomes do Delta-11: {', '.join(conflitos)}. Renomeie ou mova esses arquivos.")
    for configuracao in (destino / ".claude" / "settings.json", destino / ".claude" / "settings.local.json"):
        ler_json(configuracao)
    if not atualizar and not ignorar_mudancas_sem_commit and (destino / ".git").exists():  # a passagem do v6 guarda essas mudanças num commit antes
        soltos = rodar("git", "status", "--porcelain", pasta=destino).stdout.splitlines()
        if soltos:
            erro(f"a pasta tem {len(soltos)} mudança(s) sem commit (por exemplo {soltos[0].strip()}); guarde-as num commit, ou descarte-as, "
                 "antes de instalar: depois ninguém seria dono delas.")


def instalar_habilidades(destino: Path) -> None:
    """As habilidades do motor (`porta-de-entrada/skills/<nome>/SKILL.md`) vão para `.claude/skills/` do produto; a atualização as troca.
    Só o dono as aciona (`disable-model-invocation: true` em cada uma). Hoje: a auditoria de segurança avulsa (25/12)."""
    for origem in sorted((MOTOR / "porta-de-entrada" / "skills").glob("*/SKILL.md")):
        alvo = destino / ".claude" / "skills" / origem.parent.name / "SKILL.md"
        alvo.parent.mkdir(parents=True, exist_ok=True)
        escrever_com_lf(alvo, origem.read_text(encoding="utf-8"))


def instalar_agentes(destino: Path, atualizar: bool) -> int:
    pasta = destino / ".claude" / "agents"
    manifesto = destino / ".claude" / "hooks" / "delta-11" / "agentes-instalados.txt"
    antigos = set(manifesto.read_text(encoding="utf-8").split()) if manifesto.exists() else set()
    novos = sorted(p.name for p in (MOTOR / "agentes").glob("*.md"))
    # O modelo que o motor pôs em cada agente na instalação anterior: só assim a atualização separa a escolha do dono (fica) do modelo
    # antigo do motor (troca pelo de agora). Sem este registro, um agente promovido de modelo continuava para sempre no antigo.
    registro_de_modelos = manifesto.parent / "modelos-do-motor.txt"
    modelos_anteriores = dict(l.split("\t", 1) for l in registro_de_modelos.read_text(encoding="utf-8").splitlines() if "\t" in l) if registro_de_modelos.exists() else {}
    modelos_do_motor: dict[str, str] = {}
    outros = sorted(p.name for p in pasta.glob("*.md") if p.name not in antigos | set(novos)) if pasta.is_dir() else []
    if outros:
        avisos.append(f"A pasta tem outros agentes ({', '.join(outros)}); nenhum agente do Delta-11 consegue chamá-los.")
    pasta.mkdir(parents=True, exist_ok=True)
    for velho in sorted(antigos - set(novos)):
        (pasta / velho).unlink(missing_ok=True)
        avisos.append(f"Tirei o agente {velho}, que saiu do Delta-11.")
    for nome in novos:
        texto = (MOTOR / "agentes" / nome).read_text(encoding="utf-8")
        if e_windows():
            texto = agente_para_o_windows(texto)  # Windows: sem Bash nem PowerShell; o terminal é o do servidor
        alvo = pasta / nome
        do_motor = next((l for l in texto.split("\n") if l.startswith("model: ")), None)
        if atualizar and alvo.exists() and do_motor:
            escolhido = next((l for l in alvo.read_text(encoding="utf-8").splitlines() if l.startswith("model: ")), None)
            anterior = modelos_anteriores.get(nome)
            if escolhido and escolhido != do_motor:
                if anterior is not None and escolhido != anterior:  # o dono trocou o modelo que o motor tinha posto: a escolha dele fica
                    texto = "\n".join(escolhido if l.startswith("model: ") else l for l in texto.split("\n"))
                else:  # era o modelo do motor (ou instalação sem o registro): vale o do motor de agora
                    avisos.append(f"O agente {nome} passou de {escolhido[7:]} para {do_motor[7:]}, o modelo que o motor usa agora. Se a escolha "
                                  f"anterior era sua, troque de volta a linha model: em .claude/agents/{nome}; daqui em diante ela fica.")
        if do_motor:
            modelos_do_motor[nome] = do_motor
        alvo.write_text(texto, encoding="utf-8")
    manifesto.parent.mkdir(parents=True, exist_ok=True)
    manifesto.write_text("\n".join(novos) + "\n", encoding="utf-8")
    registro_de_modelos.write_text("".join(f"{n}\t{m}\n" for n, m in sorted(modelos_do_motor.items())), encoding="utf-8")
    return len(novos)


def instalar_painel(destino: Path) -> None:
    """Troca só as páginas e seus recursos. Os dados que o vigia gravou ficam como estão."""
    origem = MOTOR / "painel"
    painel = destino / ".delta-11" / "painel"
    recursos = painel / "quadro"
    if recursos.resolve() != destino.resolve() / ".delta-11" / "painel" / "quadro":
        raise OSError(f"A pasta do painel aponta para outro lugar: {recursos}")
    recursos.mkdir(parents=True, exist_ok=True)
    # A fonte e o programa que reúne os módulos ficam na oficina.
    arquivos = [origem / "painel.html", origem / "quadro.html"]
    arquivos.extend(p for p in (origem / "quadro").iterdir()
                    if p.is_file() and (p.suffix in (".css", ".js") or p.name.endswith("-LICENSE")))
    for arquivo in arquivos:
        alvo = painel / arquivo.relative_to(origem)
        if alvo.is_symlink() or (alvo.exists() and (not alvo.is_file() or alvo.stat().st_nlink != 1)):
            raise OSError(f"O arquivo do painel precisa ser um arquivo comum, sem ligações: {alvo}")
        shutil.copy2(arquivo, alvo)
        alvo.chmod(0o644)


def instalar_ganchos_e_modelos(destino: Path) -> None:
    ganchos = destino / ".claude" / "hooks" / "delta-11"
    ganchos.mkdir(parents=True, exist_ok=True)
    do_motor = {o.name for o in (MOTOR / "ganchos").iterdir() if o.is_file()} | {"lugares.json", "agentes-instalados.txt", "modelos-do-motor.txt", "esteira.py"}
    for velho in ganchos.iterdir():
        if velho.is_file() and velho.name not in do_motor:
            velho.unlink()  # gancho de uma versão anterior do motor (por exemplo guardar-registro.sh)
    for origem in [*(MOTOR / "ganchos").iterdir(), MOTOR / "agentes" / "lugares.json", ESTEIRA_PYTHON]:
        if origem.is_file():
            shutil.copy2(origem, ganchos / origem.name)
            (ganchos / origem.name).chmod(0o755 if origem.suffix in (".py", ".sh") else 0o644)
    tradutores = ganchos / "motores"  # um por programa de agentes; o motor.py escolhe pelo nome dito no comando
    if tradutores.is_dir():
        shutil.rmtree(tradutores)
    shutil.copytree(MOTOR / "ganchos" / "motores", tradutores, ignore=shutil.ignore_patterns("__pycache__"))
    for tradutor in tradutores.iterdir():
        tradutor.chmod(0o644)
    gaveta = ganchos / "sistemas"  # a gaveta do sistema (mac, linux, windows): os ganchos, a caixa do produto e a esteira a carregam pelo caminho
    if gaveta.is_dir():
        shutil.rmtree(gaveta)
    shutil.copytree(MOTOR / "sistemas", gaveta, ignore=shutil.ignore_patterns("__pycache__"))
    for arquivo in gaveta.iterdir():
        arquivo.chmod(0o644)
    modelos = destino / ".delta-11" / "motor" / "modelos"
    if modelos.is_dir():
        shutil.rmtree(modelos)
    modelos.mkdir(parents=True)
    spec = importlib.util.spec_from_file_location("gerar", REGRAS / "ferramentas" / "gerar-paginas.py")
    gerar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gerar)
    # A tabela de territórios vai junto: o ARQUITETO e o CRONOS a carregam pelos modelos (a fonte continua uma só).
    for origem in [*(MOTOR / "modelos").glob("*.md"), *(REGRAS / "modelos").glob("*.md"), REGRAS / "fontes" / "territorios.md", REGRAS / "fontes" / "camadas.md"]:
        (modelos / origem.name).write_text(gerar.com_valores(origem.read_text(encoding="utf-8")), encoding="utf-8")
    shutil.copy2(MOTOR / "esteira" / "esteira-automacao.yml", modelos / "esteira-automacao.yml")  # o BACK o copia para .github/workflows/
    shutil.copy2(MOTOR / "pecas" / "cardapio.json", destino / ".delta-11" / "motor" / "cardapio.json")  # o programa de preparação das peças o lê
    instalar_painel(destino)
    (destino / ".delta-11" / "estado.html").unlink(missing_ok=True)  # a página de estado antiga: o painel a substituiu, e ela não abria mais
    escrever_os_valores(destino)  # os limites e as palavras proibidas que a conferência por programa usa (leis Tamanhos e Sem depois)
    bases = destino / ".delta-11" / "motor" / "bases"  # as bases prontas por tipo de produto: o BACK as entrega pela esteira na Camada 2
    shutil.rmtree(bases, ignore_errors=True)
    shutil.copytree(MOTOR / "bases", bases)
    seguranca = destino / ".delta-11" / "motor" / "seguranca"  # as fichas de segurança (curtas) e os fundos (só de quem audita)
    shutil.rmtree(seguranca, ignore_errors=True)
    shutil.copytree(MOTOR / "seguranca", seguranca)
    for camada in range(1, 8):
        (destino / ".delta-11" / "quadro" / f"camada-{camada}").mkdir(parents=True, exist_ok=True)
    for pasta in ("estado", "registro", "cofre", "laudo-de-seguranca/achados"):  # a do laudo nasce pasta: no Windows, o cercado poria um arquivo vazio no lugar que falta
        (destino / ".delta-11" / pasta).mkdir(parents=True, exist_ok=True)
    referencias = destino / "referencias"  # o dono solta aqui o que quer mostrar ao ATLAS; a Luz cita o que ele escolheu vendo
    if not referencias.exists():
        referencias.mkdir()
        (referencias / "COMO-USAR.md").write_text(
            "# Referências do dono\n\nSolte aqui prints, PDFs, planilhas e fotos de outros sistemas que você quer mostrar ao ATLAS. "
            "Ele lê tudo o que está aqui (diga a ele o nome do arquivo). Você também pode colar ou arrastar uma imagem direto na conversa.\n",
            encoding="utf-8")
    claude_md = destino / "CLAUDE.md"
    novo_claude = (MOTOR / "porta-de-entrada" / "CLAUDE.md").read_text(encoding="utf-8")
    if claude_md.exists() and claude_md.read_text(encoding="utf-8") != novo_claude:
        avisos.append("Troquei o CLAUDE.md do Delta-11 pela versão nova do motor.")
    claude_md.write_text(novo_claude, encoding="utf-8")
    copias = destino / ".worktreeinclude"
    if not copias.exists():
        copias.write_text("# Delta-11 v7: o que vai para as cópias das candidatas (só o que o git ignora)\n" + "\n".join(VAI_PARA_AS_COPIAS) + "\n", encoding="utf-8")


# O vigia de fora (Camada 4): o sistema roda este lançador a cada `vigia_de_fora_intervalo`. Ele mora no próprio LaunchAgent, não no produto:
# com a pasta do produto apagada, ele se desliga e se apaga sozinho, sem deixar sobra no computador do dono.
LANCADOR_DO_VIGIA = """import hashlib, os, runpy, subprocess, sys, time
raiz, programa, nome, ficha, registro, impressao = sys.argv[1:7]
ganchos = os.path.join(raiz, '.claude', 'hooks', 'delta-11')


def avisar(texto, marca):  # uma vez por motivo: o lançador não tem a gaveta do sistema (a pasta pode ter sumido)
    sinal = registro + '.' + marca
    if os.path.exists(sinal):
        return
    open(sinal, 'w').close()
    if sys.platform == 'darwin':
        subprocess.run(['/usr/bin/osascript', '-e', 'on run argv', '-e', 'display notification (item 1 of argv) with title "Delta-11"', '-e', 'end run', texto], timeout=30)
    else:  # o Linux (05/12): a notificação da área de trabalho
        subprocess.run(['notify-send', '--app-name=Delta-11', 'Delta-11', texto], timeout=30)


def tirar_tudo():
    for arquivo in (ficha, registro, registro + '.acesso', registro + '.mudado'):
        try:
            os.remove(arquivo)
        except OSError:
            pass
    try:
        os.rmdir(os.path.dirname(registro))
    except OSError:
        pass
    if sys.platform == 'darwin':
        subprocess.run(['/bin/launchctl', 'bootout', 'gui/%d/%s' % (os.getuid(), nome)])
    else:  # o Linux: desliga o temporizador e tira o serviço dele
        subprocess.run(['systemctl', '--user', 'disable', '--now', nome + '.timer'])
        try:
            os.remove(ficha[:-len('.timer')] + '.service')
        except OSError:
            pass


try:
    if os.path.getsize(registro) > 1000000:
        open(registro, 'w').close()
except OSError:
    pass
try:
    os.stat(raiz)
    vigia = os.path.join(ganchos, 'vigia-de-fora.py')
    os.stat(vigia)
except FileNotFoundError:
    if os.path.isdir(os.path.dirname(raiz.rstrip('/'))):  # a pasta do produto (ou o Delta-11 nela) sumiu: o vigia se tira
        tirar_tudo()
    sys.exit(0)  # o disco de fora não está ligado: espera
except PermissionError:
    avisar('O vigia do Delta-11 não pode ler a pasta ' + raiz + '. Em Ajustes do Sistema, Privacidade e Segurança, dê acesso ao python3.', 'acesso')
    sys.exit(1)
IMPRESSAO
if impressao_dos_ganchos(ganchos) != impressao:
    avisar('O motor do Delta-11 em ' + os.path.basename(raiz) + ' mudou fora da instalação: o vigia de fora parou. Quem mantém o Delta-11 roda instalar.py --atualizar.', 'mudado')
    sys.exit(1)
sys.argv = [vigia, programa, raiz]
runpy.run_path(vigia, run_name='__main__')
"""
# A impressão dos ganchos: o vigia roda fora da caixa de areia, com os direitos do dono; ele só roda o motor que o instalador pôs ali.
IMPRESSAO_DOS_GANCHOS = """def impressao_dos_ganchos(ganchos):
    soma = hashlib.sha256()
    for pasta, subpastas, arquivos in os.walk(ganchos):  # sem ordenar o os.walk: ordenado, ele lê tudo antes e o filtro não tira nada
        subpastas[:] = sorted(s for s in subpastas if s not in ('vivos', '__pycache__'))
        for nome in sorted(arquivos):
            if nome.endswith(('.py', '.json')):
                caminho = os.path.join(pasta, nome)
                soma.update(os.path.relpath(caminho, ganchos).encode('utf-8'))
                with open(caminho, 'rb') as arquivo:
                    soma.update(arquivo.read())
    return soma.hexdigest()
"""
LANCADOR_DO_VIGIA = LANCADOR_DO_VIGIA.replace("IMPRESSAO\n", IMPRESSAO_DOS_GANCHOS)


def impressao_dos_ganchos(ganchos: Path) -> str:
    espaco: dict = {"os": os, "hashlib": hashlib}
    exec(IMPRESSAO_DOS_GANCHOS, espaco)
    return espaco["impressao_dos_ganchos"](str(ganchos))


def python_estavel() -> str:
    """O python3 por um caminho que sobrevive à atualização (o atalho do Homebrew, não a pasta da versão), ou o do sistema."""
    for candidato in (shutil.which("python3") or "", "/opt/homebrew/bin/python3", "/usr/local/bin/python3", "/usr/bin/python3"):
        if candidato and os.access(candidato, os.X_OK) and "/Cellar/" not in candidato:
            return candidato
    return sys.executable


def ligar_o_vigia_de_fora(destino: Path, programa: str) -> None:
    """Liga o vigia de fora deste produto no sistema e grava a ficha dele (`vivos/vigia/ficha.json`), que o aviso de abertura confere.
    Os pulsos do motor o desligam com DELTA11_SEM_VIGIA=1 (eles instalam dezenas de pastas de mentira)."""
    if os.environ.get("DELTA11_SEM_VIGIA"):
        return
    gaveta = sistemas_do_motor().gaveta()
    ligar = getattr(gaveta, "ligar_o_vigia", None)
    if ligar is None:
        avisos.append("O vigia de fora da conversa ainda não existe neste sistema: com a conversa fechada, uma queda só aparece quando ela abrir de novo.")
        return
    minutos = int(json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))["vigia_de_fora_intervalo_minutos"])
    nome = gaveta.nome_do_vigia(destino)
    pasta_dos_registros = Path.home() / "Library" / "Logs" if sys.platform == "darwin" else Path.home() / ".local" / "state"  # o Linux: o lugar do estado do usuário
    registro = pasta_dos_registros / "delta-11" / f"{nome}.log"
    registro.parent.mkdir(parents=True, exist_ok=True)
    for marca_de_aviso in (".mudado", ".acesso"):  # o aviso dado antes (um por motivo) não pode calar o da próxima vez: a instalação nova zera
        Path(f"{registro}{marca_de_aviso}").unlink(missing_ok=True)
    ficha = gaveta.PASTA_DOS_LIGADOS / f"{nome}{getattr(gaveta, 'SUFIXO_DA_FICHA', '.plist')}"
    ganchos = destino / ".claude" / "hooks" / "delta-11"
    comando = [python_estavel(), "-I", "-B", "-c", LANCADOR_DO_VIGIA, str(destino.resolve()), programa, nome, str(ficha), str(registro),
               impressao_dos_ganchos(ganchos)]
    try:
        ligar(destino, comando, minutos * 60, registro)
    except OSError as falha:
        avisos.append(f"Não consegui ligar o vigia de fora da conversa ({falha}): com a conversa fechada, uma queda só aparece quando ela abrir de novo.")
        return
    marca = ganchos / "vivos" / "vigia" / "ficha.json"
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text(json.dumps({"nome": nome, "ficha": str(ficha), "registro": str(registro), "intervalo_minutos": minutos}), encoding="utf-8")
    avisos.append(f"Liguei o vigia de fora da conversa: a cada {minutos} minutos ele confere o time e, se um agente cair ou o time esperar você, "
                  "avisa por uma notificação e abre o painel (.delta-11/painel/painel.html), mesmo com a conversa fechada.")


def escrever_os_valores(destino: Path) -> None:
    """`.delta-11/motor/valores.json`: cada limite de valores.md (número e unidade) e as palavras proibidas do vigia das regras, para a
    conferência por programa do produto conferir as leis Tamanhos e Sem depois."""
    valores = {}
    for linha in (REGRAS / "fontes" / "valores.md").read_text(encoding="utf-8").splitlines():
        achado = re.match(r"^- `([a-z_]+)`: (\d+) (\S+) — ", linha)
        if achado:
            valores[achado.group(1)] = [int(achado.group(2)), achado.group(3)]
    especificacao = importlib.util.spec_from_file_location("conferir_regras", REGRAS / "ferramentas" / "conferir-regras.py")
    vigia = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(vigia)
    texto = json.dumps({"valores": valores, "palavras_proibidas": list(vigia.PALAVRAS_PROIBIDAS)}, ensure_ascii=False, indent=1) + "\n"
    (destino / ".delta-11" / "motor" / "valores.json").write_text(texto, encoding="utf-8")


def instalar_instrucoes_neutras(destino: Path) -> None:
    """O AGENTS.md neutro (o que o Codex lê): nasce do montar-agentes.py e nunca diz "você é o ATLAS" a todos. O do produto, se havia
    outro, já foi guardado em .delta-11/motor/instrucoes-anteriores/ (guardar_instrucoes_antigas). Só a instalação e a atualização o escrevem: a passagem
    do v6 não (a volta atrás dela não sabe desfazê-lo); o primeiro `--atualizar` depois da passagem o põe."""
    escrever_com_lf((destino / "AGENTS.md"), (MOTOR / "porta-de-entrada" / "AGENTS.md").read_text(encoding="utf-8"))


def instalar_esteira(destino: Path) -> list[str]:
    """A esteira do motor vai para a raiz (o sh curto; o programa Python já foi para .claude/hooks/delta-11/esteira.py); os comandos do
    produto, só o modelo e só se ainda não existem. Devolve o que entra no commit."""
    alvo = destino / "esteira"
    nova = ESTEIRA.read_bytes()
    if alvo.exists() and alvo.read_bytes() != nova:
        avisos.append("Troquei o programa `esteira` da pasta pela esteira do motor (a antiga fica no histórico do git); os comandos do produto ficam em esteira-comandos.txt.")
        if CABECALHO_DA_ESTEIRA_DO_MOTOR not in alvo.read_bytes()[:400]:
            marca = destino / ESTEIRA_PROPRIA_TROCADA
            marca.parent.mkdir(parents=True, exist_ok=True)
            marca.write_text(f"# A esteira própria do produto foi trocada pela do motor em {datetime.date.today().isoformat()}\n\n"
                             "Os testes e os pulsos que ela rodava continuam no código; um pedido do dono os tira, ou o `testar:` os chama.\n", encoding="utf-8")
            avisos.append("A esteira antiga era do próprio produto: os testes e pulsos dela continuam no código (um pedido os tira).")
    alvo.write_bytes(nova)
    alvo.chmod(0o755)
    comandos = destino / COMANDOS_DA_ESTEIRA
    if comandos.exists():
        return ["esteira"]
    comandos.write_text(MODELO_DOS_COMANDOS, encoding="utf-8")
    avisos.append("Pus o modelo de esteira-comandos.txt na raiz: o BACK escreve nele os comandos de instalar, montar, testar e publicar o produto.")
    return ["esteira", COMANDOS_DA_ESTEIRA]


# O que não é produto, como na conferência (`conferencia.py`, DE_FORA_DO_PRODUTO): 12/12, os estudos do ATLAS em `referencias/` saíam, na
# atualização, como "mudanças do produto que nenhuma entrega juntou", e o CRONOS os tratava como trabalho do produto.
DE_FORA_DO_PRODUTO = (".delta-11/", ".claude/", ".codex/", ".agents/", "referencias/")  # `.agents/`: onde o Codex lê as skills; como `.codex/`, não é mudança do produto


def converter_os_avais_antigos(destino: Path) -> list[str]:
    """O aval do SHIELD (e do Revisor) passou a levar a impressão do conteúdo do teste (`Aval: <teste> <impressão>`, 08/12). Na atualização,
    cada aval antigo (`Aval: <teste>`, sem a impressão) em qualquer quadro (aberto ou já selado) vira o formato novo com a impressão do
    teste como está na pasta, se o teste não mudou desde que a linha do aval foi escrita; se mudou depois, fica como está e cai (12/12: atualizar
    derrubava todos os avais, e o time teve de pedi-los de novo). Só vale um teste que é um caminho relativo dentro do produto: um caminho
    com `..`, absoluto ou de outro disco nunca é convertido (o aval daria a um arquivo de fora a palavra do SHIELD). Uma linha antiga com
    vários testes (`Aval: a.sh, b.sh`) vira uma linha nova por teste que passa; os que não passam ficam numa linha no formato antigo, como
    estavam. Devolve os convertidos, para o aviso."""
    convertidos = []
    raiz_do_produto = destino.resolve()
    for linha_do_papel in sorted((destino / ".delta-11" / "quadro").glob("*/linhas/*.md")):
        if not re.fullmatch(r"(shield|revisor)-\d+\.md", linha_do_papel.name):
            continue
        texto = linha_do_papel.read_text(encoding="utf-8", errors="replace")
        quando = linha_do_papel.stat().st_mtime
        novas, mudou = [], False
        for linha in texto.splitlines(keepends=True):
            fim = linha[len(linha.rstrip("\r\n")):] or "\n"
            achado = re.match(r"^(\W*aval\s*:\s*)([^()]+?)\s*$", linha.rstrip("\r\n"), re.IGNORECASE)
            testes = [parte.rstrip(".:;,!?") for parte in re.split(r"[\s,;]+", achado.group(2).replace("`", ""))] if achado else []
            testes = list(dict.fromkeys(parte for parte in testes if parte))
            if not testes or (len(testes) > 1 and re.fullmatch(r"[0-9a-f]{12}", testes[1])):  # sem teste, ou já no formato novo: ninguém toca
                novas.append(linha)
                continue
            passam, ficam = [], []
            for nome in testes:
                (passam if o_aval_antigo_vale(destino, raiz_do_produto, nome, quando) else ficam).append(nome)
            if not passam:
                novas.append(linha)
                continue
            # 20/12 (issue #23): um aval escrito em frase, que cita o teste no meio do texto, não é uma lista de testes. A frase fica
            # intacta, byte a byte, e as linhas convertidas entram antes dela; a que já está no arquivo (de uma atualização anterior) não repete.
            em_frase = any(not re.search(r"[/\\]|\.[A-Za-z0-9]+$", parte) for parte in testes)
            for nome in passam:
                impressao = hashlib.sha256((destino / nome).read_bytes()).hexdigest()[:12]
                if em_frase and f"{nome} {impressao}" in texto:
                    continue
                novas.append(f"{achado.group(1)}{nome} {impressao} (convertido na atualização)\n")
                convertidos.append(nome)
                mudou = True
            if em_frase:
                novas.append(linha)
                continue
            if ficam:  # os que não passam seguem no formato antigo, numa linha só
                novas.append(f"{achado.group(1)}{', '.join(ficam)}{fim}")
            mudou = True
        if mudou:
            linha_do_papel.write_text("".join(novas), encoding="utf-8")
            os.utime(linha_do_papel, (quando, quando))  # a linha continua com a hora de quem a escreveu
    return convertidos


def o_aval_antigo_vale(destino: Path, raiz_do_produto: Path, nome: str, quando: float) -> bool:
    """O teste de um aval antigo é um arquivo do produto (caminho relativo, sem `..`, sem começar por `/` nem por letra de disco, e que
    não sai da pasta por um atalho) que não mudou desde a hora da linha do aval."""
    if nome.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", nome) or ".." in re.split(r"[\\/]", nome):
        return False
    teste = destino / nome
    try:
        teste.resolve().relative_to(raiz_do_produto)
    except (OSError, ValueError):
        return False
    return teste.is_file() and not teste.is_symlink() and teste.stat().st_mtime <= quando


def o_que_esta_pela_metade(destino: Path) -> list[str]:
    """Antes de trocar o motor: as camadas abertas, as mudanças do produto sem commit (o que nenhuma entrega juntou) e as
    entregas sem fim (o relato da esteira cortado, sem a resposta final na última linha). Vazio: nada aberto."""
    quadro = destino / ".delta-11" / "quadro"
    abertas = []
    for pasta in sorted(p for p in quadro.iterdir() if p.is_dir()) if quadro.is_dir() else []:
        if not ((pasta / "abertura.md").is_file() or (pasta / "quadro.md").is_file()):
            continue
        texto = (pasta / "quadro.md").read_text(encoding="utf-8", errors="replace") if (pasta / "quadro.md").is_file() else ""
        achado = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto, re.IGNORECASE)
        valor = achado.group(1).strip().strip("*_ ").lower() if achado else ""
        if not (valor.startswith(("selad", "encerrad", "feit")) or re.match(r"parada\b", valor)):
            abertas.append(f"{pasta.name} ({valor or 'aberta'})")
    soltos = [l[3:] for l in rodar("git", "status", "--porcelain", "--untracked-files=all", pasta=destino).stdout.splitlines()
              if not l[3:].startswith(DE_FORA_DO_PRODUTO)]
    sem_fim = []
    for relato in sorted((destino / ".delta-11" / "esteira").glob("*.log"), key=lambda r: r.stat().st_mtime):  # a mais nova por último
        linhas = [l for l in relato.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
        if linhas and not linhas[-1].startswith(("ENTROU", "AGUARDANDO REVISÃO", "RECUSOU", "MOSTROU", "PASSOU:", "REPROVOU:")):
            # MOSTROU: o `--impressao`, que só mostra a linha do aval; PASSOU e REPROVOU: o `--testar-quadro`
            sem_fim.append(relato.name)
    light, seal = destino / ".delta-11" / "luz.md", quadro / "camada-1" / "selo.md"
    old_requests = []  # 25/12: o pedido novo do dono mora no caderno de emendas; as linhas antigas no fim da Luz valem até o ATLAS as passar
    if light.is_file() and seal.is_file() and re.search(r"\bSELADO\b", seal.read_text(encoding="utf-8", errors="replace")):
        old_requests = [l for l in light.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("Pedido novo:")]
    if not (abertas or soltos or sem_fim or old_requests):
        return []
    return (([f"Camadas abertas: {', '.join(abertas)}."] if abertas else ["Nenhuma camada aberta."])
            + ([f"Mudanças do produto que nenhuma entrega juntou ({len(soltos)}): {', '.join(soltos[:12])}{' e mais' if len(soltos) > 12 else ''}."] if soltos else [])
            + ([f"Entregas sem fim (o relato foi cortado, sem a resposta final): {', '.join(sem_fim[-6:])}."] if sem_fim else [])
            + ([f"A Luz selada tem {len(old_requests)} linha(s) `Pedido novo:`: continuam valendo, e o ATLAS as passa para `.delta-11/luz/emendas/` na primeira emenda que ajustar a Luz."] if old_requests else []))


def registrar_o_que_esta_pela_metade(destino: Path, achados: list[str]) -> None:
    """Guarda a lista para o aviso de abertura (o ATLAS a entrega ao CRONOS para preparar a retomada)."""
    marca = destino / PELA_METADE
    if not achados:
        marca.unlink(missing_ok=True)
        return
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text(f"# O motor foi atualizado com trabalho pela metade em {datetime.datetime.now().isoformat(timespec='minutes')}\n\n"
                     + "\n".join(f"- {a}" for a in achados) + "\n", encoding="utf-8")
    avisos.append("A atualização pegou trabalho pela metade (o ATLAS entrega a lista ao CRONOS): " + " ".join(achados))


def ia_instalada(destino: Path) -> str:
    """A IA que a VERSAO da pasta diz (vazio numa instalação de antes do campo)."""
    try:
        valor = json.loads((destino / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("ia", "")
    except (OSError, ValueError, AttributeError):
        return ""
    return valor if isinstance(valor, str) else ""


def portas_da_pasta(destino: Path) -> list[str]:
    """As portas que a VERSAO da pasta diz (vazio numa instalação de antes delas)."""
    try:
        valor = json.loads((destino / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("portas")
    except (OSError, ValueError, AttributeError):
        return []
    return [x for x in valor if isinstance(x, str)] if isinstance(valor, list) else []


def conferir_as_portas(pedido: str, programa: str, atualizar: bool, destino: Path) -> list[str]:
    """As portas do produto: as pedidas, ou (na atualização) as que a pasta já tem, ou só a do programa de agentes. Recusa a que ainda não existe."""
    portas = [x.strip() for x in pedido.split(",") if x.strip()] if pedido else (portas_da_pasta(destino) if atualizar else []) or list(dict.fromkeys([programa, *PORTAS_PADRAO]))
    retiradas = [porta for porta in portas if porta in PORTAS_RETIRADAS]
    if retiradas and pedido:
        erro(f"a porta {', '.join(retiradas)} saiu do Delta-11 em 2026-11-28. Portas que existem: {', '.join(PORTAS_QUE_EXISTEM)}.")
    if retiradas:
        portas = [porta for porta in portas if porta not in PORTAS_RETIRADAS] or list(dict.fromkeys([programa, *PORTAS_PADRAO]))
        sobras = [nome for nome in O_QUE_AS_PORTAS_RETIRADAS_DEIXAVAM if (destino / nome).exists()]
        avisos.append(f"Este produto tinha a porta {', '.join(retiradas)}, que saiu do Delta-11 em 2026-11-28; ela não é mais atualizada."
                      + (f" Ficaram na pasta, sem uso: {', '.join(sobras)}. Nada foi apagado; apague se quiser." if sobras else ""))
    for porta in portas:
        if porta not in PORTAS_QUE_EXISTEM:
            erro(f"não conheço a porta '{porta}'. Portas prontas: {', '.join(PORTAS_QUE_EXISTEM)}.")
    return list(dict.fromkeys(portas))


# ---------- Etapa 1 — Codex: a porta, a configuração dele no produto e a conferência do que vem de fora ----------
def versao_do_codex() -> tuple[str, tuple[int, ...] | None]:
    """(onde está, a versão) do Codex deste computador; só roda `codex --version`. ("", None) se ele não está instalado; (caminho, None) se não disse a versão."""
    onde = shutil.which("codex") or shutil.which("codex", path=caminho_de_busca_do_terminal())
    if not onde:
        return "", None
    try:
        feito = subprocess.run([onde, "--version"], capture_output=True, text=True, encoding="utf-8", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return onde, None
    achado = re.search(r"(\d+)\.(\d+)\.(\d+)", feito.stdout + feito.stderr)
    return onde, tuple(int(x) for x in achado.groups()) if achado else None


def conferir_o_codex(pediu_a_porta: bool) -> None:
    """Sem o Codex instalado, a porta fica pronta e o instalador avisa. Uma versão antiga impede a instalação
    somente quando a opção `--portas` inclui o Codex explicitamente. Na instalação padrão, o instalador apenas avisa."""
    onde, versao = versao_do_codex()
    minima = ".".join(str(x) for x in VERSAO_MINIMA_DO_CODEX)
    if not onde:
        avisos.append(f"Não achei o Codex neste computador: a porta dele ficou pronta; instale o Codex {minima} ou mais novo para usá-la.")
    elif versao is None:
        avisos.append(f"O Codex ({onde}) não disse a versão: confira que é a {minima} ou mais nova. {COMO_ATUALIZAR_O_CODEX}")
    elif versao < VERSAO_MINIMA_DO_CODEX:
        frase = f"O Codex deste computador é o {'.'.join(str(x) for x in versao)} e o Delta-11 foi conferido na {minima}: os vigias e o servidor podem não funcionar nele. {COMO_ATUALIZAR_O_CODEX}"
        if pediu_a_porta:
            erro(frase)
        avisos.append(frase)


def trocar_modelos(valor, produto: str, python: str):
    """Troca `{{PASTA_DO_PRODUTO}}` e `{{PYTHON}}` (os modelos de porta-de-entrada/codex/) dentro de um valor lido do JSON ou do TOML."""
    if isinstance(valor, str):
        return valor.replace("{{PASTA_DO_PRODUTO}}", produto).replace("{{PYTHON}}", python)
    if isinstance(valor, list):
        return [trocar_modelos(v, produto, python) for v in valor]
    if isinstance(valor, dict):
        return {k: trocar_modelos(v, produto, python) for k, v in valor.items()}
    return valor


def codex_com_command_windows(hooks: dict, destino: Path, python: str | None = None) -> dict:
    """Junção do Windows: cada vigia do Codex ganha `commandWindows` (a linha que o Codex roda no Windows, pelo `cmd`), com o caminho inteiro do Python e do vigia em
    barras invertidas (sistemas/windows.py, `comando_do_codex_no_windows`). O `command` (com barras normais) fica: é o que o Codex lê nos outros sistemas e o que o
    instalador reconhece como vigia do Delta-11 ao juntar com o `hooks.json` do dono. FATO: https://learn.chatgpt.com/docs/hooks (`commandWindows` é um comando só do Windows)."""
    win = gaveta_do_windows()
    padrao = re.compile(r'delta-11/(?P<vigia>[\w.-]+\.py)" (?P<programa>[\w-]+)$')

    def troca(valor):
        if isinstance(valor, list):
            return [troca(v) for v in valor]
        if isinstance(valor, dict):
            novo = {k: troca(v) for k, v in valor.items()}
            achado = padrao.search(str(valor.get("command", ""))) if valor.get("type") == "command" else None
            if achado and achado["programa"] == "codex":
                novo["commandWindows"] = win.comando_do_codex_no_windows(achado["vigia"], destino, python)
            return novo
        return valor
    return troca(hooks)


def toml_de_dicionario(dado: dict, caminho: tuple = ()) -> str:
    """Escreve um dicionário como TOML (só o que a configuração do Codex usa: textos, números, booleanos, listas, tabelas e tabelas em linha). Os comentários do
    arquivo do dono não sobrevivem a isso: o instalador guarda a cópia original antes."""
    def chave(nome: str) -> str:
        return nome if re.fullmatch(r"[A-Za-z0-9_-]+", nome) else json.dumps(nome, ensure_ascii=False)

    def valor(v) -> str:
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            return repr(v)
        if isinstance(v, str):
            return json.dumps(v, ensure_ascii=False)
        if isinstance(v, (datetime.datetime, datetime.date, datetime.time)):
            return v.isoformat()
        if isinstance(v, list):
            return "[" + ", ".join(valor(x) for x in v) + "]"
        if isinstance(v, dict):
            return "{" + ", ".join(f"{chave(k)} = {valor(x)}" for k, x in v.items()) + "}"
        raise ValueError(f"valor de TOML que não sei escrever: {type(v).__name__}")
    simples = [f"{chave(k)} = {valor(v)}" for k, v in dado.items() if not isinstance(v, dict)]
    texto = "\n".join(simples)
    for k, v in dado.items():
        if isinstance(v, dict):
            texto += ("\n\n" if texto else "") + f"[{'.'.join(chave(x) for x in (*caminho, k))}]\n" + toml_de_dicionario(v, (*caminho, k))
    return texto


def juntar_dicionarios(dono: dict, nosso: dict) -> dict:
    """O que o dono já tinha, mais o nosso (o nosso vale onde os dois dizem a mesma chave)."""
    saida = dict(dono)
    for k, v in nosso.items():
        saida[k] = juntar_dicionarios(saida[k], v) if isinstance(v, dict) and isinstance(saida.get(k), dict) else v
    return saida


def parte_do_dono_no_config_do_codex(texto: str) -> str:
    """O que é do dono num `.codex/config.toml`: o arquivo inteiro, se não foi o Delta-11 que o escreveu; num escrito pelo Delta-11, só o que fica
    fora das marcas `# BEGIN delta-11` e `# END delta-11` (o que está dentro é do Delta-11 daquela versão e é trocado inteiro)."""
    if not texto.startswith(MARCA_DO_CODEX_DO_DELTA11):
        return texto
    fora, dentro = [], False
    for linha in texto.splitlines(keepends=True)[1:]:
        if linha.strip() == "# BEGIN delta-11":
            dentro = True
        elif linha.strip() == "# END delta-11":
            dentro = False
        elif not dentro:
            fora.append(linha)
    return "".join(fora)


def guardar_copia_do_dono(destino: Path, arquivo: Path, nome: str) -> Path:
    guarda = destino / ".delta-11" / "motor" / "instrucoes-anteriores"
    guarda.mkdir(parents=True, exist_ok=True)
    novo = guarda / nome
    while novo.exists():
        novo = novo.with_name("outra-" + novo.name)
    shutil.copy2(arquivo, novo)
    return novo


def modelos_do_catalogo_codex(catalogo: Path) -> dict[str, str] | None:
    """Primeiro modelo visível de cada família, pela prioridade do catálogo desta instalação (a mesma conta que a abertura de cada conversa refaz).
    Só uma lista baixada pelo Codex que o terminal acha (`codex --version`): uma de outro Codex do computador pode trazer modelo que este recusa;
    None sem lista de confiança: aí cada papel fica com o modelo automático que já tinha (o novo herda o da conversa) até uma conversa escolher."""
    _, versao = versao_do_codex()
    especificacao = importlib.util.spec_from_file_location("tradutor_do_codex", MOTOR / "ganchos" / "motores" / "codex.py")
    tradutor = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(tradutor)
    return tradutor.modelos_do_catalogo(catalogo, ".".join(map(str, versao)) if versao else "")


def instalar_a_configuracao_do_codex(destino: Path, usar_catalogo: bool = True) -> None:
    """Copia os modelos de porta-de-entrada/codex/ para `.codex/` do produto, com o caminho do produto e o Python deste computador, juntando com o que o dono já
    tinha (a cópia do que muda vai para .delta-11/motor/instrucoes-anteriores/). `.codex/` fica fora do git (tem o caminho desta pasta)."""
    modelos = MOTOR / "porta-de-entrada" / "codex"
    produto, python = destino.as_posix(), sistemas_do_motor().comando_do_python()
    pasta = destino / ".codex"
    (pasta / "agents").mkdir(parents=True, exist_ok=True)
    # hooks.json: os vigias do Delta-11 trocados, os do dono mantidos.
    nosso = trocar_modelos(json.loads((modelos / "hooks.json").read_text(encoding="utf-8")), produto, python)
    if e_windows():  # Junção do Windows: o `commandWindows` de cada vigia (no Mac e no Linux o arquivo fica como era)
        nosso = codex_com_command_windows(nosso, destino, python)
    alvo = pasta / "hooks.json"
    do_dono: dict = {}
    if alvo.is_file():
        try:
            do_dono = json.loads(alvo.read_text(encoding="utf-8"))
            if not isinstance(do_dono, dict) or not isinstance(do_dono.get("hooks", {}), dict):
                raise ValueError("formato")
        except ValueError:
            copia = guardar_copia_do_dono(destino, alvo, "codex-hooks.json")
            avisos.append(f"O .codex/hooks.json da pasta não era um JSON que eu entenda; guardei-o em {copia.relative_to(destino).as_posix()} e escrevi o do Delta-11.")
            do_dono = {}
    juntos = {k: v for k, v in do_dono.items() if k != "hooks"} | {"description": nosso["description"], "hooks": {}}
    do_dono_mantido = 0
    for evento in dict.fromkeys([*do_dono.get("hooks", {}), *nosso["hooks"]]):
        mantidos = []
        for grupo in do_dono.get("hooks", {}).get(evento, []):
            # Um grupo pode misturar vigias do motor e do dono. Trocar o grupo inteiro apagava os do dono.
            outros = [h for h in grupo.get("hooks", [])
                      if not (isinstance(h, dict) and "/.claude/hooks/delta-11/" in str(h.get("command", "")).replace("\\", "/"))]
            if outros:
                mantidos.append({**grupo, "hooks": outros})
        do_dono_mantido += len(mantidos)
        juntos["hooks"][evento] = mantidos + nosso["hooks"].get(evento, [])
    if do_dono_mantido:
        avisos.append("Mantive os vigias que a pasta já tinha em .codex/hooks.json e acrescentei os do Delta-11.")
    alvo.write_text(json.dumps(juntos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # config.toml: o do Delta-11 sozinho, ou juntado com o do dono.
    modelo_toml = (modelos / "config.toml").read_text(encoding="utf-8")
    # O programa do servidor é um texto do TOML: com as aspas e as barras invertidas do caminho do Windows, escrito como o JSON escreve (que o TOML lê igual).
    # No Mac `"{{PYTHON}}"` vira `"python3"`, o mesmo de antes.
    texto_nosso = modelo_toml.replace('"{{PYTHON}}"', json.dumps(python.strip('"'))).replace("{{PASTA_DO_PRODUTO}}", produto).replace("{{PYTHON}}", python)
    alvo = pasta / "config.toml"
    escrito = texto_nosso
    existente = alvo.read_text(encoding="utf-8") if alvo.is_file() else ""
    ja_juntado = existente.startswith(MARCA_DO_CODEX_DO_DELTA11) and "juntada" in existente.splitlines()[0]  # uma atualização: o que o dono tinha já está dentro, e a cópia original já foi guardada
    guardada = destino / ".delta-11" / "motor" / "instrucoes-anteriores" / "codex-config.toml"
    # A junção parte só do que é do dono: o que um Delta-11 anterior escreveu sai inteiro, para a chave que a versão nova tirou não voltar (12/12: o `max_depth`).
    if ja_juntado:
        do_dono = parte_do_dono_no_config_do_codex(guardada.read_text(encoding="utf-8")) if guardada.is_file() else existente  # sem a cópia, o juntado inteiro (o jeito de antes)
    else:
        do_dono = parte_do_dono_no_config_do_codex(existente)
    try:
        sem_nada_do_dono = not leitor_de_toml().loads(do_dono)
    except Exception:
        sem_nada_do_dono = False  # não se lê: vai para a junção, que guarda o do dono e avisa
    if sem_nada_do_dono:
        existente = ""  # só o Delta-11 (ou só comentários fora das marcas): o arquivo volta a ser só o do Delta-11
    if existente:
        copia = guardar_copia_do_dono(destino, alvo, "codex-config.toml") if not ja_juntado else guardada
        try:
            tomllib = leitor_de_toml()
            fundido = juntar_dicionarios(tomllib.loads(do_dono), tomllib.loads(texto_nosso))
            escrito = MARCA_DO_CODEX_DO_DELTA11 + ": a configuração do Delta-11 juntada com a que a pasta já tinha (a cópia original está em .delta-11/motor/instrucoes-anteriores/); o --atualizar a refaz.\n" + toml_de_dicionario(fundido) + "\n"
            tomllib.loads(escrito)  # confere que o que escrevi se lê de volta
            if not ja_juntado:
                avisos.append(f"A pasta já tinha .codex/config.toml: juntei o do Delta-11 ao seu (a cópia está em {copia.relative_to(destino).as_posix()}; comentários não passam para o arquivo juntado).")
        except Exception as motivo:
            escrito = texto_nosso
            avisos.append(f"A pasta já tinha .codex/config.toml e não consegui juntá-lo ({type(motivo).__name__}); guardei o seu em {copia.relative_to(destino).as_posix()} e escrevi só o do Delta-11.")
    alvo.write_text(escrito, encoding="utf-8")
    # agents/*.toml: os 18 papéis (os arquivos do dono com outro nome ficam; um do dono com o mesmo nome vai para a pasta de cópias).
    novos = {m.name for m in (modelos / "agents").glob("*.toml")}
    for antigo in (pasta / "agents").glob("*.toml"):
        e_nosso = antigo.read_text(encoding="utf-8", errors="replace").startswith(MARCA_DO_CODEX_DO_DELTA11)
        if e_nosso and antigo.name not in novos:
            antigo.unlink()
            avisos.append(f"Tirei o agente do Codex {antigo.name}, que saiu do Delta-11.")
        elif not e_nosso and antigo.name in novos:
            copia = guardar_copia_do_dono(destino, antigo, f"codex-agente-{antigo.name}")
            avisos.append(f"A pasta tinha um agente do Codex chamado {antigo.name}; guardei-o em {copia.relative_to(destino).as_posix()} e pus o do Delta-11.")
    casa = carimbo_do_motor().casa()
    inicio = Path(os.environ["CODEX_HOME"]).expanduser() if casa == Path.home() and os.environ.get("CODEX_HOME") else casa / ".codex"
    catalogo = modelos_do_catalogo_codex(inicio / "models_cache.json") if usar_catalogo else {}
    sem_lista = catalogo is None
    catalogo = catalogo or {}
    ausentes = set()
    for modelo in sorted((modelos / "agents").glob("*.toml")):
        texto = modelo.read_text(encoding="utf-8").replace("{{PASTA_DO_PRODUTO}}", produto).replace("{{PYTHON}}", python)
        alvo = pasta / "agents" / modelo.name
        anterior = alvo.read_text(encoding="utf-8") if alvo.is_file() else ""
        marca = re.search(r"^# família do modelo: (\w+)$", texto, re.MULTILINE)
        if marca:
            familia = marca.group(1)
            automatico = catalogo.get(familia, "")
            padrao_anterior = re.search(r"^# modelo automático do Delta-11: (.*)$", anterior, re.MULTILINE) if anterior.startswith(MARCA_DO_CODEX_DO_DELTA11) else None
            if sem_lista and padrao_anterior:
                automatico = padrao_anterior.group(1)
            escolhido = automatico
            if anterior.startswith(MARCA_DO_CODEX_DO_DELTA11):
                try:
                    existente = leitor_de_toml().loads(anterior).get("model", "")
                except ValueError:
                    existente = ""
                    avisos.append(f"Modelo anterior ilegível em {modelo.name}; usando a seleção da instalação.")
                if isinstance(existente, str) and existente != (padrao_anterior.group(1) if padrao_anterior else ""):
                    escolhido = existente
            selecao = "\n# modelo automático do Delta-11: " + automatico
            if escolhido:
                selecao += "\nmodel = " + json.dumps(escolhido)
            elif usar_catalogo and not automatico and not sem_lista:
                ausentes.add(familia)
                selecao += "\n# família ausente no catálogo da instalação"
            texto = texto[:marca.end()] + selecao + texto[marca.end():]
        alvo.write_text(texto, encoding="utf-8")
    if ausentes:
        avisos.append("Sem modelo visível no catálogo local para " + ", ".join(sorted(ausentes)) + ": esses papéis herdam o modelo da conversa no Codex.")


def instrucoes_pessoais_do_codex() -> list[str]:
    """O `AGENTS.md` (ou o `AGENTS.override.md`, que o Codex lê no lugar dele) da casa do Codex, não vazio: o Codex o junta às instruções de toda conversa,
    também à de um agente chamado, e não há chave para tirá-lo (13/12). Só confere se existe; nunca lê o que está escrito nele."""
    casa = carimbo_do_motor().casa()
    inicio = Path(os.environ["CODEX_HOME"]).expanduser() if casa == Path.home() and os.environ.get("CODEX_HOME") else casa / ".codex"
    for nome in ("AGENTS.override.md", "AGENTS.md"):
        arquivo = inicio / nome
        try:
            if arquivo.is_file() and arquivo.stat().st_size > 0:
                return [arquivo.as_posix()]
        except OSError:
            continue
    return []


def vigias_de_fora_que_casam_tudo() -> list[str]:
    """Vigias do dono ou do sistema (`~/.codex/hooks.json`, `/etc/codex/hooks.json`, e o `[hooks]` do `~/.codex/config.toml`) que casam com todas as ferramentas antes
    delas (PreToolUse sem filtro, ou com `*`): se devolverem outro `updatedInput`, apagam o carimbo e o servidor do Delta-11 recusa tudo. Só LÊ esses arquivos."""
    casa = carimbo_do_motor().casa()
    verdadeira = casa == Path.home()
    inicio = Path(os.environ["CODEX_HOME"]).expanduser() if verdadeira and os.environ.get("CODEX_HOME") else casa / ".codex"
    sistema = Path("/etc/codex") if verdadeira else casa / "etc-codex"
    achados = []

    def casa_tudo(grupos) -> bool:
        return isinstance(grupos, list) and any(isinstance(g, dict) and str(g.get("matcher") or "*") in ("*", ".*", ".+", "^.*$") and g.get("hooks") for g in grupos)
    for arquivo in (inicio / "hooks.json", sistema / "hooks.json"):
        try:
            if casa_tudo((json.loads(arquivo.read_text(encoding="utf-8")).get("hooks") or {}).get("PreToolUse")):
                achados.append(arquivo.as_posix())
        except (OSError, ValueError, AttributeError):
            continue
    try:
        tomllib = leitor_de_toml()
        configuracao = tomllib.loads((inicio / "config.toml").read_text(encoding="utf-8"))
        if casa_tudo((configuracao.get("hooks") or {}).get("PreToolUse")):
            achados.append((inicio / "config.toml").as_posix())
    except Exception:
        pass
    return achados


def avisar_do_codex(destino: Path, pediu_a_porta: bool) -> list[str]:
    """Tudo que o instalador confere e diz sobre o Codex; devolve os dois passos únicos do dono (o que não dá para o instalador fazer por ele)."""
    try:  # a configuração do Codex da pasta, já juntada com a do dono: o Codex aposentou o `approval_policy = "untrusted"`
        juntada = leitor_de_toml().loads((destino / ".codex" / "config.toml").read_text(encoding="utf-8"))
    except Exception:
        juntada = {}
    if juntada.get("approval_policy") == "untrusted":
        avisos.append("A configuração do Codex desta pasta tem `approval_policy = \"untrusted\"`, um jeito de pedir aprovação que o Codex aposentou: ele pode não valer mais. "
                      "Rode `codex doctor` para o Codex conferir a configuração e dizer o que trocar.")
    for arquivo in instrucoes_pessoais_do_codex():
        avisos.append(f"{arquivo} (as instruções pessoais do Codex) entra em toda conversa do Codex, também na de cada agente do Delta-11 que o ATLAS chama: "
                      "o Codex não tem um jeito de deixar um agente sem ele. Cada agente sabe que ali só vale a página dele, mas um pedido escrito nesse arquivo "
                      "(um jeito de desenhar, uma ferramenta, uma pasta) ainda pode puxá-lo para fora do papel. Se o arquivo serve a outros trabalhos, deixe nele só "
                      "o que vale para todos, ou abra o Delta-11 com outra casa do Codex (a variável `CODEX_HOME`).")
    for arquivo in vigias_de_fora_que_casam_tudo():
        avisos.append(f"{arquivo} tem um vigia do Codex que casa com todas as ferramentas (PreToolUse): se ele devolver outro `updatedInput`, o carimbo do Delta-11 se perde e o "
                      "servidor recusa tudo. Confira o resultado real antes de alterar: vigias de notificação podem coexistir. Só ajuste o vigia adicional se ele de fato substituir os argumentos carimbados.")
    return ["Para usar o Codex nesta pasta, confira duas aprovações (o instalador não as concede):",
            "  1. Abrir a pasta no Codex e responder que confia nela (sem isso o Codex ignora toda a configuração do Delta-11).",
            "  2. Digitar /hooks no terminal interativo do Codex e revisar somente os vigias novos ou alterados. No chat do Orca, use Continuar no terminal: /hooks não é comando desse chat.",
            "A aprovação vale para a configuração do Codex em uso. Outra casa do Codex ou definição de vigia alterada pode pedir nova revisão. Abra uma sessão nova para conferir o aviso inicial."]


def gravar_a_impressao_digital(destino: Path) -> None:
    """A foto do que a trava protege, fora da pasta (ganchos/impressao_digital.py): o instalador é a autoridade, então cada instalação e cada atualização a regrava."""
    especificacao = importlib.util.spec_from_file_location("impressao_digital_do_delta11", MOTOR / "ganchos" / "impressao_digital.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    try:
        modulo.gravar_base(destino)
    except (ValueError, OSError, TimeoutError) as motivo:
        avisos.append(f"Não consegui gravar a impressão digital do produto ({motivo}): o aviso de mudança fora da trava não funciona até rodar `--atualizar` de novo.")


def automacao_da_pasta(destino: Path) -> bool:
    """A VERSAO da pasta está em modo de automação (`automacao: sim`)?"""
    try:
        return json.loads((destino / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("automacao") == "sim"
    except (OSError, ValueError, AttributeError):
        return False


FLUXO_DA_AUTOMACAO = Path(".github") / "workflows" / "esteira.yml"


def instalar_o_fluxo_da_automacao(destino: Path) -> list[str]:
    """No modo de automação, o modelo da esteira do repositório (esteira/esteira-automacao.yml) vai para .github/workflows/esteira.yml. Se o produto já tem
    esse arquivo (o BACK pode ter acrescentado os passos que instalam as ferramentas dele), fica como está. Devolve o que entra no commit."""
    alvo = destino / FLUXO_DA_AUTOMACAO
    if alvo.exists():
        return [FLUXO_DA_AUTOMACAO.as_posix()]
    alvo.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(MOTOR / "esteira" / "esteira-automacao.yml", alvo)
    avisos.append(f"Modo de automação: instalei o fluxo da esteira em {FLUXO_DA_AUTOMACAO.as_posix()}; a VERSAO diz `automacao: sim`.")
    return [FLUXO_DA_AUTOMACAO.as_posix()]


def marcar_versao(destino: Path, atualizar: bool, programa: str, ia: str, portas: list[str] | None = None, automacao: bool = False, sem_automacao: bool = False) -> None:
    commit = rodar("git", "-C", str(FONTE_V7), "rev-parse", "--short", "HEAD").stdout.strip() or "sem-git"
    sujo = bool(rodar("git", "-C", str(FONTE_V7), "status", "--porcelain", "--", "v7").stdout.strip())
    if sujo:
        avisos.append("O motor tinha mudança não guardada no git quando instalei; a marca da versão diz isso.")
    # `sistema` é o sistema em que a pasta foi instalada (ou atualizada): serve só para comparar. O sistema de verdade é detectado a cada chamada;
    # se a pasta foi copiada para outro sistema, os dois discordam e a caixa do produto recusa, mandando rodar o instalador com --atualizar.
    marca = {"delta11": "v7", "id": id_e_chave_do_produto(destino), "motor": programa, "portas": portas or [programa], "ia": ia, "sistema": sistemas_do_motor().qual(), "motor_commit": commit, "motor_com_mudanca_nao_guardada": sujo, "fonte": str(FONTE_V7),
             "instalado_em": datetime.datetime.now().isoformat(timespec="seconds"), "atualizacao": atualizar}
    if automacao or (atualizar and automacao_da_pasta(destino) and not sem_automacao):  # só o dono, na instalação, liga o modo; a atualização o mantém (`--sem-automacao` o desliga)
        marca["automacao"] = "sim"
    (destino / ".delta-11" / "motor" / "VERSAO").write_text(json.dumps(marca, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def preparar_git(destino: Path) -> None:
    if not (destino / ".git").exists():
        rodar("git", "init", "-q", "-b", "main", pasta=destino)
    # Só o que falta (27/12): o dono que já tem nome e não tem e-mail fica com o nome dele; o instalador nunca troca o que o dono pôs.
    faltaram = [chave for chave, valor in (("user.name", "Dono do produto"), ("user.email", "dono@produto.invalid"))
                if not rodar("git", "config", chave, pasta=destino).stdout.strip() and rodar("git", "config", chave, valor, pasta=destino).returncode == 0]
    if faltaram:
        avisos.append("O git deste computador não tinha " + " nem ".join("nome" if c == "user.name" else "e-mail" for c in faltaram)
                      + "; usei o do 'Dono do produto' só nesta pasta, sem tocar no que você já tinha.")
    ignorar = destino / ".gitignore"
    atuais = ignorar.read_text(encoding="utf-8").splitlines() if ignorar.exists() else []
    # Pasta que já ignorava .delta-11/ ou .claude/: o motor e o registro precisam entrar no git (as exceções vêm antes do bloco do Delta-11).
    ignorados = [p for p in (".delta-11/motor/VERSAO", ".delta-11/luz.md", ".claude/agents/atlas.md", "CLAUDE.md", "AGENTS.md")
                 if rodar("git", "check-ignore", "-q", "--no-index", p, pasta=destino).returncode == 0]
    if ignorados and "!.delta-11/" not in atuais:
        with ignorar.open("a", encoding="utf-8") as f:
            f.write(("\n" if atuais and atuais[-1] else "") + "# Delta-11 v7: o motor e o registro entram no git\n!.delta-11/\n!.delta-11/**\n!.claude/\n!.claude/**\n!CLAUDE.md\n!AGENTS.md\n")
        avisos.append("O .gitignore desta pasta ignorava .delta-11/ ou .claude/; acrescentei as exceções para o motor entrar no git.")
        atuais = ignorar.read_text(encoding="utf-8").splitlines()
    # Depois de uma exceção (`!.delta-11/**`), o bloco do Delta-11 vem de novo inteiro: no .gitignore vale a última linha que bate.
    depois_da_excecao = atuais[max(i for i, l in enumerate(atuais) if l.startswith("!.delta-11")) + 1:] if any(l.startswith("!.delta-11") for l in atuais) else atuais
    faltam = [l for l in IGNORAR_NO_GIT if l not in depois_da_excecao]
    if ".env.*" in faltam and "!.env.example" not in faltam:
        faltam.append("!.env.example")  # no .gitignore vale a última linha que bate: a exceção vem sempre depois do `.env.*`
    if faltam:
        with ignorar.open("a", encoding="utf-8") as f:
            f.write(("\n" if atuais and atuais[-1] else "") + "# Delta-11 v7: fora do git\n" + "\n".join(faltam) + "\n")
    atributos = destino / ".gitattributes"
    ja_tem = atributos.read_text(encoding="utf-8").splitlines() if atributos.exists() else []
    sem_atributo = [l for l in ATRIBUTOS_DO_GIT if l not in ja_tem]
    if sem_atributo:
        with atributos.open("a", encoding="utf-8", newline="\n") as f:
            f.write(("\n" if ja_tem and ja_tem[-1] else "") + "# Delta-11 v7: o motor com fim de linha LF em qualquer sistema\n" + "\n".join(sem_atributo) + "\n")


def guardar_no_git(destino: Path, atualizar: bool, da_esteira: list[str]) -> None:
    # Na atualização, só o motor: o trabalho em andamento no quadro não entra com a mensagem da instalação.
    caminhos = [".gitignore", ".gitattributes", "CLAUDE.md", "AGENTS.md", ".worktreeinclude", ".claude/agents", ".claude/hooks/delta-11", ".claude/settings.json",
                *[".claude/skills/" + h.parent.name for h in sorted((MOTOR / "porta-de-entrada" / "skills").glob("*/SKILL.md"))],  # só as do motor; as do dono ficam com ele
                *da_esteira, ".delta-11/motor" if atualizar else ".delta-11"]
    for nome in ("CLAUDE.md", "AGENTS.md", ".claude/CLAUDE.md", "CLAUDE.local.md", ".claude/rules"):
        if rodar("git", "ls-files", "--error-unmatch", nome, pasta=destino).returncode == 0:
            caminhos.append(nome)  # instrução antiga que saiu do lugar: o commit registra a mudança
    if (destino / "referencias" / "COMO-USAR.md").is_file():
        caminhos.append("referencias/COMO-USAR.md")  # só o que o instalador põe; o que o dono solta ali, ele mesmo guarda
    # -f: o motor entra mesmo numa pasta que já ignorava .claude/ (o que é de fora do git continua fora pelo .gitignore do Delta-11).
    adicionado = rodar("git", "add", "-A", "-f", "--", *[c for c in caminhos if c != ".delta-11" and c != ".delta-11/motor"], pasta=destino)
    rodar("git", "reset", "-q", "--", ".claude/hooks/delta-11/vivos", ".claude/hooks/delta-11/__pycache__", ".claude/hooks/delta-11/motores/__pycache__",
          ".claude/hooks/delta-11/sistemas/__pycache__", pasta=destino)  # nunca entram
    if adicionado.returncode == 0:
        adicionado = rodar("git", "add", "-A", "--", ".delta-11/motor" if atualizar else ".delta-11", pasta=destino)
    # A verdade sobre o que ficou (23/12): a esta altura os arquivos do Delta-11 já foram trocados; dizer "nada foi instalado" seria mentira.
    ja_trocado = ("O que ficou: os arquivos do Delta-11 desta pasta JÁ foram trocados pelos da versão nova e estão no lugar; só faltou gravar a "
                  "troca no histórico do git. O trabalho do produto não foi tocado.")
    if adicionado.returncode != 0:
        erro(f"o git não aceitou os arquivos instalados: {adicionado.stderr.strip() or adicionado.stdout.strip() or 'o git não disse o motivo'}", o_que_ficou=ja_trocado)
    if rodar("git", "diff", "--cached", "--quiet", "--", *caminhos, pasta=destino).returncode != 0:
        # O commit do instalador não depende de nada que o dono tenha ligado no git dele (23/12): um gancho de commit que reprova, ou a
        # assinatura obrigatória sem a chave, paravam a atualização no último passo. Vale só para este commit; a configuração do dono fica como está.
        sem_dono = not rodar("git", "config", "user.name", pasta=destino).stdout.strip() or not rodar("git", "config", "user.email", pasta=destino).stdout.strip()
        identidade = ["-c", "user.name=Instalador do Delta-11", "-c", "user.email=instalador@delta-11.invalid"] if sem_dono else []
        feito = rodar("git", "-c", f"core.hooksPath={os.devnull}", "-c", "commit.gpgsign=false", *identidade, "commit", "-q", "-m",
                      ("Delta-11 v7 atualizado" if atualizar else "Delta-11 v7 instalado") + "\n\nDelta-11: instalado", "--", *caminhos, pasta=destino)
        if feito.returncode != 0:
            erro(f"o git não guardou a instalação no histórico: {feito.stderr.strip() or feito.stdout.strip() or 'o git não disse o motivo'}", o_que_ficou=ja_trocado)


# ----------------------------------------------------------------------------------------------------------------------------
# Windows direto: o que o instalador faz só no Windows (o Mac e o Linux não passam por nada daqui)
# ----------------------------------------------------------------------------------------------------------------------------
NODE_MINIMO_DO_CERCADO = (22, 12, 0)
CLAUDE_CODE_MINIMO_NO_WINDOWS = (2, 1, 310)
FERRAMENTAS_DO_TERMINAL = ("Bash", "PowerShell")
SERVIDOR_NO_CLAUDE_CODE = "mcp__delta11__*"
NOME_DO_SERVIDOR_NO_CLAUDE_CODE = "delta11"


def e_windows() -> bool:
    return platform.system() == "Windows"


def gaveta_do_windows():
    """A gaveta do Windows (sistemas/windows.py), carregada pelo caminho."""
    especificacao = importlib.util.spec_from_file_location("sistemas_windows", MOTOR / "sistemas" / "windows.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def partir_a_lista_de_ferramentas(texto: str) -> list[str]:
    """`Read, Bash, Agent(a, b)` -> ['Read', 'Bash', 'Agent(a, b)']: a vírgula dentro de parênteses não separa."""
    itens, fundo, atual = [], 0, ""
    for letra in texto:
        if letra == "(":
            fundo += 1
        elif letra == ")":
            fundo -= 1
        if letra == "," and fundo == 0:
            itens.append(atual.strip())
            atual = ""
        else:
            atual += letra
    if atual.strip():
        itens.append(atual.strip())
    return itens


def agente_para_o_windows(texto: str) -> str:
    """A página de um agente para o Claude Code no Windows: `Bash` e `PowerShell` saem da lista de ferramentas (a lista é de permitidas) e,
    se o papel tinha terminal, `mcp__delta11__*` entra no lugar (o terminal do servidor do Delta-11, dentro do cercado). Quem não tinha
    terminal fica como estava."""
    linhas = texto.split("\n")
    for posicao, linha in enumerate(linhas):
        if not linha.startswith("tools: "):
            continue
        itens = partir_a_lista_de_ferramentas(linha[len("tools: "):])
        tinha_terminal = any(i in FERRAMENTAS_DO_TERMINAL for i in itens)
        itens = [i for i in itens if i not in FERRAMENTAS_DO_TERMINAL]
        if tinha_terminal and SERVIDOR_NO_CLAUDE_CODE not in itens:
            itens.append(SERVIDOR_NO_CLAUDE_CODE)
        linhas[posicao] = "tools: " + ", ".join(itens)
        break
    return "\n".join(linhas)


def ganchos_para_o_windows(ganchos: dict, destino: Path, python: str | None = None) -> dict:
    """Cada vigia da configuração em forma de argumentos (`command` = o Python, `args` = o vigia e o programa dito; sem shell, sem `$CLAUDE_PROJECT_DIR`, sem
    Git Bash): o caminho com espaço, acento ou barra invertida passa inteiro (https://code.claude.com/docs/en/hooks, "Exec form and shell form")."""
    win = gaveta_do_windows()
    padrao = re.compile(r'^python3 -B "\$CLAUDE_PROJECT_DIR"/\.claude/hooks/delta-11/(?P<vigia>[\w.-]+\.py) (?P<programa>[\w-]+)$')
    pronto = {}
    for evento, grupos in ganchos.items():
        novos = []
        for grupo in grupos:
            copia = json.loads(json.dumps(grupo))
            for gancho in copia.get("hooks", []):
                achado = padrao.match(gancho.get("command", ""))
                if achado:
                    gancho["command"], gancho["args"] = win.vigia_em_forma_de_argumentos(achado["programa"], achado["vigia"], destino, python=python)
            novos.append(copia)
        pronto[evento] = novos
    return pronto


def versao_do_texto(texto: str) -> tuple[int, ...]:
    achado = re.search(r"(\d+)\.(\d+)\.(\d+)", texto or "")
    return tuple(int(x) for x in achado.groups()) if achado else ()


def outros_usuarios_com_o_cercado(pasta_dos_usuarios: Path, usuario_de_agora: str) -> list[str]:
    """O `#834`: a conta do cercado é uma por computador. Devolve os outros usuários do Windows que têm o pacote do cercado instalado."""
    achados = []
    if not pasta_dos_usuarios.is_dir():
        return achados
    for usuario in sorted(pasta_dos_usuarios.iterdir()):
        if usuario.name.lower() in (usuario_de_agora.lower(), "public", "default", "default user", "all users"):
            continue
        if (usuario / "AppData" / "Roaming" / "npm" / "node_modules" / "@anthropic-ai" / "sandbox-runtime").is_dir():
            achados.append(usuario.name)
    return achados


def conferir_o_windows(perguntar=input, rodar_programa=None) -> None:
    """O Windows pode receber o Delta-11 se o cercado de verdade funciona: confere o Node, o Claude Code e o cercado, pede cada permissão com
    uma frase simples, e faz o teste de verdade (gravar em `.git` e ler um lugar proibido de dentro do cercado têm de falhar). Recusa antes de
    mexer na pasta se algo não passar."""
    win = gaveta_do_windows()
    perguntar_de_fato = perguntar

    def perguntar(pergunta: str) -> str:
        # Sem teclado (o instalador chamado pelo Claude Code ou por outro programa), `input` levanta `EOFError` (a issue #20): o dono recebe a frase do que fazer.
        try:
            return perguntar_de_fato(pergunta)
        except (EOFError, OSError):
            erro("o instalador precisa de uma resposta sua e esta janela não tem teclado (ele foi chamado por outro programa). Abra o PowerShell, rode o "
                 "mesmo comando ali e responda à pergunta: \"" + pergunta.strip() + "\"")
    rodar_programa = rodar_programa or (lambda argv, tempo=120: subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=tempo))
    node = shutil.which("node")
    if not node:
        erro("falta o Node.js (o programa que o cercado usa). Instale a versão 22.12 ou mais nova em nodejs.org e rode o instalador de novo.")
    if versao_do_texto(rodar_programa([node, "--version"]).stdout) < NODE_MINIMO_DO_CERCADO:
        erro("o Node.js deste computador é velho para o cercado: instale a versão 22.12 ou mais nova em nodejs.org e rode o instalador de novo.")
    claude = shutil.which("claude")
    if claude and versao_do_texto(rodar_programa([claude, "--version"]).stdout) < CLAUDE_CODE_MINIMO_NO_WINDOWS:
        erro("o Claude Code deste computador é velho para o Delta-11: atualize para a versão 2.1.310 ou mais nova e rode o instalador de novo.")
    if win.programa_do_cercado() is None:
        if perguntar("O Delta-11 precisa instalar o cercado da Anthropic (um programa que impede os agentes de mexer no que não é deles). Posso instalar? [s/n] ").strip().lower() not in ("s", "sim"):
            erro("sem o cercado o Delta-11 não instala neste computador.")
        feito = rodar_programa(["npm", "install", "-g", f"@anthropic-ai/sandbox-runtime@{win.VERSAO_DO_CERCADO}"], 600)
        if feito.returncode != 0 or win.programa_do_cercado() is None:
            erro(f"não consegui instalar o cercado: {feito.stderr.strip()[-300:]}")
    resultados = [("o teste de verdade do cercado, feito de verdade uma vez por este pulso", True, "")] if cercado_ja_provado() else win.teste_de_verdade_do_cercado(json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8")))
    if not all(passou for _, passou, _ in resultados):
        if perguntar("O Windows vai pedir a sua senha de dono do computador uma vez, para criar a conta do cercado (a conta onde os agentes trabalham, sem acesso às suas senhas). Posso pedir? [s/n] ").strip().lower() not in ("s", "sim"):
            erro("sem a autorização do dono do computador o Delta-11 não instala aqui.")
        programa = win.programa_do_cercado()
        feito = rodar_programa([*programa, "windows-install", "--skip-profile-grant"], 600)
        if feito.returncode != 0:
            erro(f"o Windows não liberou a conta do cercado: {(feito.stdout + feito.stderr).strip()[-300:]}")
        resultados = win.teste_de_verdade_do_cercado(json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8")))
    falhou = [o_que for o_que, passou, _ in resultados if not passou]
    if falhou:
        erro("o cercado deste computador não segurou o teste de verdade (" + "; ".join(falhou) + "): o Delta-11 não instala com um cercado que não funciona.")
    outros = outros_usuarios_com_o_cercado(Path(os.environ.get("SystemDrive", "C:") + "/Users"), os.environ.get("USERNAME", ""))
    if outros:
        avisos.append(f"Outro usuário deste computador ({', '.join(outros)}) também tem o cercado; a conta dele é uma só por computador. O Delta-11 é de um dono por computador.")


def preparar_o_windows(destino: Path) -> None:
    """Depois da instalação, só no Windows: o temporário e os caches fora do git, e o servidor do Delta-11 ligado ao Claude Code (o terminal
    dos papéis). O carimbo do vigia entra pelo `--carimbo` do servidor (a junção do Windows)."""
    win = gaveta_do_windows()
    exclusao = destino / ".git" / "info" / "exclude"
    if exclusao.parent.is_dir():
        # Em bytes, só acrescentando no fim (27/12): o modo texto do Windows trocaria o fim de linha de cada linha do dono por CRLF.
        atual = exclusao.read_bytes() if exclusao.exists() else b""
        if win.PASTA_TEMPORARIA.encode("utf-8") not in atual:
            with exclusao.open("ab") as f:
                f.write((b"" if atual.endswith(b"\n") or not atual else b"\n") + win.PASTA_TEMPORARIA.encode("utf-8") + b"/\n")
    (destino / win.PASTA_TEMPORARIA).mkdir(exist_ok=True)
    # O caminho até o produto: a conta do cercado lê só os atributos de cada pasta dele (o Node pede isso; sem isso, `EPERM: lstat`), nunca o que elas guardam.
    mapa = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
    faltou = [passo["saida"] for passo in win.dar_ao_cercado_o_que_ele_precisa_ler(mapa, [destino]) if not passo["passou"]]
    # O armazém das bibliotecas: a pasta nasce aqui; a gravação da conta do cercado quem dá é o próprio cercado, no primeiro comando do terminal (23/12).
    armazem = win.preparar_o_armazem(carimbo_do_motor().armazem_de_bibliotecas())
    if not armazem["passou"]:
        avisos.append("A pasta do armazém das bibliotecas não nasceu (" + armazem["saida"][:300] + "). Nada quebrou: o pnpm "
                      "guarda as bibliotecas no lugar padrão dele, fora do armazém; funciona igual, só pode ocupar mais espaço.")
    if faltou:
        avisos.append("A conta do cercado ficou sem ler parte do caminho até o produto (" + "; ".join(faltou)[:400] + "). Se um agente der `EPERM` ou "
                      "\"Acesso negado\", ponha o produto numa pasta fora da sua pasta de usuário, por exemplo C:\\Projetos, e rode o instalador de novo.")
    mcp = ler_json(destino / ".mcp.json")
    servidores = dict(mcp.get("mcpServers") or {})
    servidores["delta11"] = {"command": win.comando_do_python().strip('"'), "args": ["-I", "-B", win.como_windows(destino / ".claude" / "hooks" / "delta-11" / "servidor-mcp.py"), "--carimbo"]}
    mcp["mcpServers"] = servidores
    (destino / ".mcp.json").write_text(json.dumps(mcp, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def recusar_sistema_sem_caixa() -> None:
    """Só o Mac, o Linux e o Windows têm cercado. No Windows o cercado é o do Delta-11, conferido por
    `conferir_o_windows`; outro sistema recusa antes de mexer em qualquer coisa."""
    if platform.system() not in ("Darwin", "Linux", "Windows"):
        erro("o v7 não roda neste sistema: ele roda no Mac, no Windows e no Linux. Neste computador, continue no Delta-11 v6.4.1, que está no "
             "ramo `v6` da Formação (na pasta da Formação: `git switch v6` e depois `bash novo-projeto.sh <pasta>`).")


# O Linux entra (05/12): o Delta-11 v7 roda no Mac, no Windows (direto, fora do WSL) e no Linux. O WSL1 e o WSL2 continuam recusados, antes de
# mexer em qualquer coisa: no Windows, o Delta-11 roda direto no Windows. No Linux, a caixa de areia é o bubblewrap (a do Claude Code e a do
# Delta-11), com o `socat` que o Claude Code pede: sem os dois, ou com o bubblewrap fechado pelo sistema, o instalador para e diz o comando.
FRASE_DO_WSL = ("o Delta-11 v7 roda no Mac, no Windows e no Linux; neste computador (WSL{versao}), ele não instala. No Windows, o Delta-11 roda direto no "
                "Windows, fora do WSL: instale e abra o produto pelo Windows, não por dentro do WSL.")


def recusar_o_wsl_e_conferir_o_linux() -> None:
    """Recusa o WSL1 e o WSL2 com uma frase simples; no Linux, confere a caixa de areia (o bubblewrap e o `socat`) com um teste de verdade.
    Não toca no Windows nem no Mac."""
    sistema = sistemas_do_motor().qual()
    if sistema in ("wsl1", "wsl2"):
        erro(FRASE_DO_WSL.format(versao=sistema[-1]))
    if sistema != "linux":
        return
    linux = sistemas_do_motor().carregar("linux")
    motivo = linux.motivo_sem_caixa()
    if not motivo and not shutil.which("socat"):
        motivo = linux.SEM_BWRAP.replace("o bubblewrap (`bwrap`)", "o `socat`, que a caixa de areia do Claude Code usa no Linux")
    if motivo:
        erro(f"no Linux, o Delta-11 precisa da caixa de areia antes de instalar: {motivo}. Depois, rode o instalador de novo.")
    mapa = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
    falhou = [nome for nome, certo, _ in linux.teste_de_verdade(mapa) if not certo]
    if falhou:
        erro("no Linux, a caixa de areia não segurou o teste (" + "; ".join(falhou) + "): o Delta-11 não instala sem ela. Confira o bubblewrap "
             "(`bwrap --version`) e rode o instalador de novo.")


# ---------- Ajudantes de gravação e leitura ----------
def escrever_com_lf(caminho: Path, texto: str) -> None:
    """Grava o texto com o fim de linha LF em qualquer sistema (no Windows, o padrão seria CRLF). É o `write_text(..., newline="\\n")`, que só existe
    a partir do Python 3.10: o `python3` que vem no Mac é o 3.9."""
    with open(caminho, "w", encoding="utf-8", newline="\n") as arquivo:
        arquivo.write(texto)


def leitor_de_toml():
    """O leitor de TOML: o `tomllib` do Python 3.11 ou mais; no 3.9 e no 3.10 (o `python3` que vem no Mac é o 3.9), o `tomli` de ferramentas/bibliotecas-de-terceiros/,
    a mesma biblioteca antes de entrar no Python."""
    try:
        import tomllib
    except ModuleNotFoundError:
        terceiros = str(MOTOR / "ferramentas" / "bibliotecas-de-terceiros")
        if terceiros not in sys.path:
            sys.path.insert(0, terceiros)
        import tomli as tomllib
    return tomllib


def main() -> int:
    for fluxo in (sys.stdout, sys.stderr):  # as frases têm acento e traço longo: a saída é UTF-8 seja qual for o idioma do sistema (no Windows, num cano, o padrão é cp1252)
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    recusar_sistema_sem_caixa()
    recusar_o_wsl_e_conferir_o_linux()  # o WSL sai; o Linux entra com a caixa de areia (05/12)
    computador = o_computador_inteiro()
    if computador.deve_varrer(sys.modules[__name__]):
        # Toda execução atualiza o computador inteiro (decisão de 05/12/2026): ela acha cada projeto e chama este instalador para um de cada vez.
        return computador.executar(args, sys.modules[__name__])
    if "--passar-do-v6" in args or "--ensaio" in args or "--criar-git" in args or "--guardar-copias" in args:
        # A passagem de um projeto do v6 para o v7 mora em passagem_do_v6.py; só ela entende estas opções.
        if "--passar-do-v6" not in args or "--atualizar" in args:
            print(__doc__)
            return 2
        especificacao = importlib.util.spec_from_file_location("passagem_do_v6", Path(__file__).resolve().parent / "passagem_do_v6.py")
        passagem = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(passagem)
        return passagem.executar(args, sys.modules[__name__])
    atualizar = "--atualizar" in args
    automacao = "--automacao" in args
    sem_automacao = "--sem-automacao" in args  # desliga a automação do repositório (vale para todos os sistemas)
    args = [a for a in args if a not in ("--atualizar", "--automacao", "--sem-automacao")]
    if sem_automacao and (automacao or not atualizar):
        erro("--sem-automacao só vale junto de --atualizar, e não junto de --automacao (ele desliga o modo de automação de uma pasta que já o tinha).")
    pedidos: dict[str, str] = {}
    for opcao in OPCOES_COM_VALOR:
        if opcao in args:
            posicao = args.index(opcao)
            if posicao + 1 >= len(args) or args[posicao + 1].startswith("-"):
                print(__doc__)
                return 2
            pedidos[opcao] = args[posicao + 1]
            del args[posicao:posicao + 2]
    pedido_de_programa = pedidos.get("--motor", "")
    pedido_de_portas = pedidos.get("--portas", "")
    if len(args) != 1 or args[0].startswith("-"):
        print(__doc__)
        return 2
    destino = resolver(args[0])
    global projeto_da_vez
    projeto_da_vez = destino  # a frase da falha diz onde
    recusar_lugares_proibidos(destino)
    marca = destino / ".delta-11" / "motor" / "VERSAO"
    tem_v7 = marca.is_file() and '"delta11": "v7"' in marca.read_text(encoding="utf-8", errors="replace") \
        and (destino / ".claude" / "hooks" / "delta-11" / "agentes-instalados.txt").is_file()
    if atualizar and not tem_v7:
        erro("--atualizar só vale para pasta que já tem o v7 instalado.")
    if not atualizar and tem_v7:
        erro("esta pasta já tem o v7; para trocar pela versão nova, use --atualizar.")
    if not atualizar and (destino / ".delta-11").exists():
        erro("a pasta já tem .delta-11/ de outra versão do Delta-11 (v6 ou anterior); instale o v7 numa pasta nova.")
    # O programa de agentes é dito aqui, nunca adivinhado: o pedido, ou (na atualização) o que a pasta já tem, ou o padrão.
    programa = pedido_de_programa or (programa_instalado(destino) if atualizar else "") or PROGRAMA_PADRAO
    conhecidos = programas_do_motor()
    if programa not in conhecidos:
        erro(f"o motor ainda não sabe falar com o programa de agentes '{programa}' (os que ele conhece: {', '.join(conhecidos)}).")
    portas = conferir_as_portas(pedido_de_portas, programa, atualizar, destino)
    if not pedido_de_portas and not atualizar:  # sem --portas, uma instalação nova leva todas as portas prontas
        portas = [*portas, *[p for p in PORTAS_QUE_EXISTEM if p not in portas]]
    pediu_o_codex = "codex" in {x.strip() for x in pedido_de_portas.split(",")}
    if "codex" in portas:  # Etapa 1 — Codex: a versão mínima, antes de qualquer mudança na pasta (a porta pedida com um Codex velho recusa sem criar nada)
        conferir_o_codex(pediu_o_codex)
    # A IA do produto é sempre o Claude. Uma pasta que usava outra IA só é avisada: nada do projeto é apagado.
    ia = IA_DO_PRODUTO
    ia_da_pasta = ia_instalada(destino) if atualizar else ""
    if ia_da_pasta not in ("", IA_DO_PRODUTO):
        avisos.append(f"Este produto usava a IA '{ia_da_pasta}'. A troca de IA saiu do Delta-11 em 2026-11-28 e o produto passa a ser marcado com o Claude. "
                      "Se o arquivo .claude/settings.local.json da pasta ainda tem as variáveis daquela IA, o Claude Code continua usando-a até você apagá-las.")
    caminho = caminho_de_busca_do_terminal()
    conferir_dependencias(caminho)
    conferir_motor()
    if e_windows():
        conferir_o_windows()  # Windows: o teste de verdade do cercado, antes de mexer em qualquer coisa
    if destino.exists():
        conferir_antes_de_mexer(destino, atualizar)
    if atualizar:
        rodando = destino / ".delta-11" / "esteira" / "rodando"
        vivas = []
        for sinal in rodando.glob("*") if rodando.is_dir() else []:
            pid = sinal.name.rsplit("-", 1)[-1]
            linhas = sinal.read_text(encoding="utf-8", errors="replace").splitlines()
            comeco = sistemas_do_motor().gaveta().inicio_do_processo(pid) if pid.isdigit() else ""
            if comeco and len(linhas) > 1 and linhas[1].strip() == comeco:
                vivas.append(sinal.name)
        if vivas:
            erro(f"uma entrega está rodando agora ({', '.join(vivas)}): espere a esteira terminar antes de atualizar o motor.")
    pela_metade = o_que_esta_pela_metade(destino) if atualizar else []
    destino.mkdir(parents=True, exist_ok=True)
    preparar_git(destino)
    guardar_instrucoes_antigas(destino)
    quantos = instalar_agentes(destino, atualizar)
    instalar_ganchos_e_modelos(destino)
    instalar_instrucoes_neutras(destino)
    instalar_habilidades(destino)
    passos_do_codex = []
    if "codex" in portas:  # Etapa 1 — Codex
        instalar_a_configuracao_do_codex(destino)
        if "codex" in pedido_de_portas:  # os avisos e os passos do Codex só saem para quem pediu a porta (`--portas codex`)
            passos_do_codex = avisar_do_codex(destino, True)
    da_esteira = instalar_esteira(destino)
    if atualizar:
        registrar_o_que_esta_pela_metade(destino, pela_metade)
        convertidos = converter_os_avais_antigos(destino)
        if convertidos:
            avisos.append(f"Converti para o formato novo {len(convertidos)} aval(is) do SHIELD de testes que não mudaram desde o aval: {', '.join(convertidos[:6])}.")
    juntar_configuracao(destino)
    juntar_configuracao_local(destino, caminho)
    if e_windows():
        preparar_o_windows(destino)  # só no Windows
        da_esteira = [*da_esteira, ".mcp.json"]  # Junção do Windows: o servidor do Delta-11 para o Claude Code entra no commit
    desligou_a_automacao = sem_automacao and automacao_da_pasta(destino)
    marcar_versao(destino, atualizar, programa, ia, portas, automacao, sem_automacao)
    if desligou_a_automacao:
        avisos.append("Desliguei o modo de automação (a VERSAO não diz mais `automacao: sim`). O fluxo .github/workflows/esteira.yml continua no git do produto; apague-o se não o quer mais.")
    if "codex" in portas or e_windows():  # no Windows a foto vale para o produto de qualquer programa (Junção do Windows)
        gravar_a_impressao_digital(destino)  # depois da VERSAO: a foto guarda também o `id` do produto
    if automacao or (atualizar and automacao_da_pasta(destino)):
        da_esteira = [*da_esteira, *instalar_o_fluxo_da_automacao(destino)]
    guardar_no_git(destino, atualizar, da_esteira)
    try:
        (destino / ATUALIZACAO_QUE_NAO_TERMINOU).unlink()  # esta passou: o aviso da que não tinha terminado sai da próxima conversa
    except OSError:
        pass
    ligar_o_vigia_de_fora(destino, programa)
    o_computador_inteiro().anotar_produto(sys.modules[__name__], destino)  # a próxima atualização acha este produto pela lista
    print(f"OK — Delta-11 v7 {'atualizado' if atualizar else 'instalado'} em {destino} ({quantos} agentes, trava, esteira e aviso de abertura ligados;"
          f" programa de agentes: {programa}; portas: {', '.join(portas)}; ia: {ia}{'; modo de automação' if automacao_da_pasta(destino) else ''}).")
    for aviso in avisos:
        print(f"  Aviso: {aviso}")
    for passo in passos_do_codex:
        print(passo)
    if "claude-code" in portas:
        print("Para abrir pelo Claude Code: abra esta pasta no VSCode, abra o painel do Claude e aceite a pergunta de confiança na pasta, se aparecer.")
    print("Abra uma conversa nova pelo programa escolhido para carregar a instalação atualizada. Quem responde é o ATLAS. "
          "Deixe o computador ligado e a conversa aberta enquanto uma camada anda.")
    return 0


if __name__ == "__main__":
    # Quem para o instalador por tempo (o pulso) manda o SIGUSR1 antes do SIGKILL: ele mostra onde estava, sem o relatório de queda que o
    # SIGABRT deixa no macOS. O Windows não tem o SIGUSR1 (lá o pulso para com o taskkill).
    import faulthandler
    import signal
    if hasattr(signal, "SIGUSR1"):
        faulthandler.register(signal.SIGUSR1, all_threads=True)
    try:
        codigo = main()
    except Exception:  # uma recusa sai por `erro` (SystemExit); isto é um defeito do próprio instalador, e ele também conta o que houve
        import traceback
        codigo = erro_que_ninguem_previu(traceback.format_exc())
    sys.exit(codigo)
