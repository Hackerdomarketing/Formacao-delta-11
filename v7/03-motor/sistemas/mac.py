"""A gaveta do Mac: o que só existe no macOS. Antes estava espalhado pelo meio do código; o comportamento é o mesmo.

- a caixa do produto: o perfil do `sandbox-exec` (o Seatbelt) e a conferência "já estou preso numa caixa";
- os processos pelo `ps` e pelo sinal 0 (o que o Mac divide com a máquina Linux da automação do GitHub está em `_posix.py`).
"""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

NOME = "mac"
COMANDOS = "esteira-comandos.txt"
# O ambiente do dono (um app de Mac instalado e os dados dele): (prefixo, só um arquivo .plist direto nele, vale no modo de olhar).
AMBIENTE_DO_DONO = (
    ("Applications", False, False),
    ("Library/Application Support", False, True),
    ("Library/Caches", False, True),
    ("Library/Logs", False, True),
    ("Library/Preferences", True, True),
    ("Library/LaunchAgents", True, False),
)
ENSINA_O_AMBIENTE = ("vale, uma linha por lugar, um caminho dentro (nunca a pasta inteira) de ~/Applications/ (o app: <App>.app), "
                     "~/Library/Application Support/, Caches/ ou Logs/ (<id>), ou ~/Library/Preferences/ ou LaunchAgents/ (<id>.plist, "
                     "para ligar com o Mac)")

_especificacao = importlib.util.spec_from_file_location("sistemas__posix", Path(__file__).with_name("_posix.py"))
_posix = importlib.util.module_from_spec(_especificacao)
_especificacao.loader.exec_module(_posix)
comando_do_python = _posix.comando_do_python
processo_existe = _posix.processo_existe
nome_do_processo = _posix.nome_do_processo
ancestral_chamado = _posix.ancestral_chamado
inicio_do_processo = _posix.inicio_do_processo
travar_arquivo = _posix.travar_arquivo  # o mesmo código roda no Windows
destravar_arquivo = _posix.destravar_arquivo
sinais_de_encerramento = _posix.sinais_de_encerramento
substituir_processo = _posix.substituir_processo


class Recusa(Exception):
    """A caixa do produto recusa o pedido (a caixa do produto diz o motivo e sai com 2)."""


def tem_sandbox_exec() -> bool:
    return bool(shutil.which("sandbox-exec"))


def preso_em_outra_caixa() -> bool:
    """Este programa já roda dentro de uma caixa do Mac (a de areia do Claude Code), onde uma caixa nova não abre."""
    return tem_sandbox_exec() and subprocess.run(["sandbox-exec", "-p", "(version 1)(allow default)", "/usr/bin/true"],
                                                 capture_output=True).returncode != 0


def texto(p: Path | str) -> str:
    """O caminho entre aspas, como ele é (acentos inclusive): a caixa do Mac não entende o \\u00e7 do json."""
    return '"' + str(p).replace("\\", "\\\\").replace('"', '\\"') + '"'


def em_regex(caminho: Path | str) -> str:
    """O caminho como texto literal numa expressão da caixa do Mac."""
    return re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", str(caminho))


def ignorados(raiz: Path) -> tuple[list[str], list[str]]:
    """Onde o modo de olhar grava: o que as linhas simples do .gitignore nomeiam (já existindo ou não) e o arquivo
    temporário que a configuração da montagem cria ao lado dela. Devolve também o que volta a ser proibido dentro disso:
    as linhas com `!`, os .env e os arquivos que estão no git."""
    proibidos = (".env", ".git", ".delta-11", ".claude")
    livres, de_volta = [f"^{em_regex(raiz)}/(.*/)?[^/]*\\.timestamp-[^/]*\\.mjs$"], [f"^{em_regex(raiz)}/(.*/)?\\.env[^/]*$"]
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    listados = subprocess.run(["git", "-C", str(raiz), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                              capture_output=True, text=True, encoding="utf-8", env=sem_git).stdout.split("\0")
    arquivos_de_ignorar = sorted({raiz / ".gitignore", *(raiz / a for a in listados if a == ".gitignore" or a.endswith("/.gitignore"))})
    for arquivo, linha in ((f, l) for f in arquivos_de_ignorar if f.is_file() for l in f.read_text(encoding="utf-8").splitlines()):
        base = arquivo.parent  # o .gitignore de uma subpasta vale a partir dela
        molde = linha.strip()
        negado = molde.startswith("!")
        molde = molde.lstrip("!")
        partes = [x.lstrip("*") for x in molde.strip("/").split("/")]
        if not molde or molde.startswith("#") or "[" in molde or (not negado and any(x.startswith(proibidos) for x in partes)):
            continue
        if molde.startswith("**/"):
            molde = molde[3:]  # "**/x" vale também na raiz
        ancorado = molde.startswith("/") or "/" in molde.strip("/")
        corpo = em_regex(molde.strip("/")).replace("\\*\\*", ".*").replace("\\*", "[^/]*").replace("\\?", "[^/]")
        (de_volta if negado else livres).append(f"^{em_regex(base)}/{'' if ancorado else '(.*/)?'}{corpo}(/.*)?$")
    do_git = subprocess.run(["git", "-C", str(raiz), "ls-files", "-z"], capture_output=True, text=True, encoding="utf-8", env=sem_git).stdout.split("\0")
    ja_no_git = [str(raiz / a) for a in do_git if a and any(re.search(e, str(raiz / a)) for e in livres)]
    return livres, de_volta + [f"^{em_regex(a)}$" for a in ja_no_git]


def ambiente_do_dono(raiz: Path, olhar: bool, criar: bool = True) -> list[Path]:
    """Os lugares do ambiente do dono que esteira-comandos.txt da pasta declara (`ambiente: <caminho>`). Um caminho fora de
    AMBIENTE_DO_DONO recusa a caixa inteira, ensinando (Recusa). No modo de olhar, só os dados do app."""
    arquivo = raiz / COMANDOS
    if not arquivo.is_file():
        return []
    casa = Path.home()
    achados = []
    for linha in arquivo.read_text(encoding="utf-8", errors="replace").splitlines():
        declarado = re.match(r"\s*ambiente\s*:(.*)$", linha)
        if not declarado:
            continue
        pedido = declarado.group(1).strip().strip("'\"")
        caminho = Path(os.path.expanduser(pedido)) if pedido.startswith("~/") else Path(pedido)
        lugar = None
        if caminho.is_absolute() and ".." not in caminho.parts:
            for prefixo, so_plist, no_olhar in AMBIENTE_DO_DONO:
                base = casa / prefixo
                dentro = (caminho.parent == base and caminho.suffix == ".plist") if so_plist else base in caminho.parents
                if dentro and Path(os.path.realpath(base)) in Path(os.path.realpath(caminho)).parents:  # um atalho não leva para fora
                    lugar = (base, no_olhar)
                    break
        if lugar is None:
            raise Recusa(f"`ambiente: {pedido}` ({COMANDOS}) fica fora do ambiente do dono; {ENSINA_O_AMBIENTE}.")
        if olhar and not lugar[1]:
            continue
        if criar:  # só quando vai gravar: conferir não deixa pasta vazia na pasta pessoal do dono
            caminho.parent.mkdir(parents=True, exist_ok=True)  # ~/Applications pode ainda não existir; a caixa a cria, fora da caixa do Mac
        achados.append(caminho)
    return achados


def dentro_de(caminho: Path, pastas: set[Path]) -> bool:
    return any(caminho == p or p in caminho.parents for p in pastas)


def perfil_do_sandbox_exec(raiz: Path, principal: Path, git: Path | None, olhar: bool, sem_ambiente: bool, *, mapa: dict,
                           caches: list[Path], temporarios: list[Path], ataque: bool, arquivos_privados: tuple[str, ...] = ()) -> str:
    """Na caixa do Mac vale a última regra que bate: libera, depois proíbe a pasta principal (quando roda noutra pasta),
    libera de novo a pasta em que roda, e por fim proíbe os lugares de controle das duas (e, no modo de olhar, o que já existe).
    Quem chama (a caixa do produto) traz o que não é do Mac: o mapa da trava, os caches das ferramentas, os temporários e se
    a pasta é uma cópia de ataque."""
    controle = {git} if git else set()
    for base in {raiz, principal}:
        controle |= {base / ".git", base / ".delta-11"} | {base / lugar for lugar in mapa["lugares_que_o_terminal_nao_grava"] if "*" not in lugar}
    controle |= {principal / ".claude"} if raiz == principal else {raiz / ".claude"}
    if ataque:  # descartável: a cópia inteira é dela, o .git e o .delta-11 dela também; a pasta principal segue proibida
        controle = {c for c in controle if raiz not in c.parents and c != raiz}
    nao_le = set()
    for lugar in mapa["lugares_que_o_terminal_nao_le"]:
        nao_le |= {Path(lugar).expanduser()} if lugar.startswith("~") else {raiz / lugar, principal / lugar}
    regras = lambda acao, pastas: f"({acao} file-write* " + " ".join(f"(subpath {texto(p)})" for p in sorted(pastas)) + ")"
    # A tela, o teclado e os programas são do dono: pela caixa, nada abre app, manda ordem a outro programa nem simula tecla
    # (isso só pela tela do app, na hora que ele libera).
    linhas = ["(version 1)", "(allow default)", "(deny lsopen)", "(deny appleevent-send)", "(deny hid-control)",
              '(deny mach-lookup (global-name "com.apple.windowserver.active"))',  # sem sessão de tela: nenhuma janela, nenhum evento
              '(deny process-exec (literal "/bin/launchctl") (literal "/usr/bin/open") (literal "/usr/bin/osascript"))',
              "(deny file-write*)", regras("allow", [*temporarios, *caches, Path("/dev")])]
    ambiente = ambiente_do_dono(raiz, olhar, criar=not (ataque or sem_ambiente))  # confere o `ambiente:` sempre (o errado recusa, ensinando)
    if ataque or sem_ambiente:
        ambiente = []  # da cópia de ataque, e fora do publicar, nada no ambiente do dono
    if ambiente:
        linhas.append(regras("allow", ambiente))
    if raiz != principal:
        linhas.append(regras("deny", [principal]))  # a pasta principal, e as cópias das outras candidatas
    linhas.append(regras("allow", [raiz]))
    if olhar and not ataque:  # a pasta só para ler; de volta, só o que o git ignora (a cópia de ataque é toda dele)
        livres, de_volta = ignorados(raiz)
        linhas += [regras("deny", [raiz]), "(allow file-write* " + " ".join(f'(regex #"{e}")' for e in livres) + ")",
                   "(deny file-write* " + " ".join(f'(regex #"{e}")' for e in de_volta) + ")"]
    linhas.append(regras("deny", controle))
    pessoais = sorted(p for p in nao_le if not dentro_de(p, {raiz, principal}))
    if pessoais:
        linhas.append("(deny file-read* " + " ".join(f"(subpath {texto(p)})" for p in pessoais) + ")")
        # Um cache que mora dentro de um lugar pessoal fechado (o armazém das bibliotecas, dentro da pasta do Delta-11 na casa do dono)
        # volta a ser lido: só ele, e o resto do lugar segue fechado (vale a última regra que bate).
        reabertos = sorted(Path(c) for c in caches if any(p in Path(c).parents for p in pessoais))
        if reabertos:
            linhas.append("(allow file-read* " + " ".join(f"(subpath {texto(c)})" for c in reabertos) + ")")
            # Quem abre um arquivo pelo caminho inteiro (o banco do pnpm) pergunta por cada pasta do caminho se ela existe: as pastas
            # fechadas que ficam entre o lugar pessoal e o cache respondem só isso (que existem), nunca o que guardam.
            caminho = sorted({pai for c in reabertos for pai in c.parents if any(pai == p or p in pai.parents for p in pessoais)})
            linhas.append("(allow file-read-metadata " + " ".join(f"(literal {texto(pai)})" for pai in caminho) + ")")
    # Os segredos da pasta: o conteúdo dos arquivos, não a pasta (quem varre a raiz, como uma ferramenta de teste, passa por ela).
    for pasta in sorted(set(nao_le) - set(pessoais)):
        linhas.append(f'(deny file-read-data (require-all (regex #"^{em_regex(pasta)}/") (vnode-type REGULAR-FILE)))')
    for nome in arquivos_privados:
        linhas.append(f'(deny file-read-data (regex #"/{em_regex(nome)}$"))')
    return "\n".join(linhas) + "\n"


# O vigia de fora (Camada 4, o ritmo): o sistema o roda de tempos em tempos, com a conversa aberta ou fechada; ele avisa o dono pela
# notificação do Mac e abre o painel. Nada disto roda pela caixa do produto (ela nega o `launchctl`, o `open` e o `osascript`):
# só o instalador liga e desliga, e só o vigia avisa e abre. Fora da lista FUNCOES de propósito: o Windows está congelado nesta fase.
PASTA_DOS_LIGADOS = Path.home() / "Library" / "LaunchAgents"


def nome_do_vigia(raiz: Path) -> str:
    import hashlib
    return "com.delta-11.vigia." + hashlib.sha256(str(raiz.resolve()).encode("utf-8")).hexdigest()[:12]


def avisar_o_dono(titulo: str, texto: str) -> bool:
    """A notificação do Mac (o canto de cima da tela), com som. O texto vai como argumento, nunca dentro do script."""
    script = ["-e", "on run argv", "-e", 'display notification (item 2 of argv) with title (item 1 of argv) sound name "Glass"', "-e", "end run"]
    try:
        feito = subprocess.run(["/usr/bin/osascript", *script, titulo[:120], texto[:240]], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return feito.returncode == 0


def abrir_a_pagina(pagina: Path) -> bool:
    try:
        feito = subprocess.run(["/usr/bin/open", str(pagina)], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return feito.returncode == 0


def ligar_o_vigia(raiz: Path, comando: list[str], intervalo_segundos: int, registro: Path) -> str:
    """Grava o LaunchAgent do vigia deste produto e o liga já (substituindo o de antes, se havia). Devolve o caminho do .plist."""
    import plistlib
    nome = nome_do_vigia(raiz)
    PASTA_DOS_LIGADOS.mkdir(parents=True, exist_ok=True)
    arquivo = PASTA_DOS_LIGADOS / f"{nome}.plist"
    alvo = f"gui/{os.getuid()}"
    subprocess.run(["/bin/launchctl", "bootout", f"{alvo}/{nome}"], capture_output=True)
    with arquivo.open("wb") as saida:
        plistlib.dump({"Label": nome, "ProgramArguments": comando, "StartInterval": int(intervalo_segundos), "RunAtLoad": True,
                       "ProcessType": "Background", "StandardOutPath": str(registro), "StandardErrorPath": str(registro)}, saida)
    for _ in range(10):  # logo depois do bootout, o launchd ainda pode estar tirando o antigo (erro 5): tenta de novo
        feito = subprocess.run(["/bin/launchctl", "bootstrap", alvo, str(arquivo)], capture_output=True, text=True)
        if feito.returncode == 0:
            break
        time.sleep(0.5)
    if feito.returncode != 0:
        raise OSError(f"o Mac não ligou o vigia de fora ({feito.stderr.strip() or feito.returncode})")
    return str(arquivo)

