"""A gaveta do Linux (05/12: o Delta-11 v7 passa a rodar no Linux; o WSL, que é Linux por dentro, continua recusado pelo instalador).

A caixa do produto e a do terminal dos agentes são o bubblewrap (`bwrap`), o mesmo que o Claude Code usa no Linux para a caixa de areia dele, com o
desenho da caixa do Mac: grava só na pasta em que roda, nos temporários, nos caches e no ambiente do dono (no publicar); nunca em `.git`,
`.delta-11`, `.claude` nem nas portas dos programas; não lê o que o mapa da trava proíbe; a rede fica aberta, como no Mac. Os processos são
perguntados pelo `ps` e pelo sinal 0, igual ao Mac (o código está em `_posix.py`). Na máquina Linux do teste do GitHub (descartável, sem
cofre nem conversas), a caixa do produto roda sem caixa, como sempre rodou: lá o bubblewrap pode estar fechado pelo sistema."""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
from pathlib import Path

NOME = "linux"
NAO_EXISTE = "esta parte do Delta-11 v7 não existe no Linux"
SEM_BWRAP = ("falta o bubblewrap (`bwrap`), a caixa de areia do Linux: instale com `sudo apt install bubblewrap socat` (no Fedora, "
             "`sudo dnf install bubblewrap socat`)")
BWRAP_FECHADO = ("o bubblewrap está instalado, mas o sistema não deixa ele abrir a caixa (no Ubuntu 24.04, o AppArmor fecha os espaços de usuário "
                 "sem privilégio): rode `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0` e, para valer depois de reiniciar, "
                 "`echo kernel.apparmor_restrict_unprivileged_userns=0 | sudo tee /etc/sysctl.d/60-delta-11-bwrap.conf`")

_especificacao = importlib.util.spec_from_file_location("sistemas__posix", Path(__file__).with_name("_posix.py"))
_posix = importlib.util.module_from_spec(_especificacao)
_especificacao.loader.exec_module(_posix)
comando_do_python = _posix.comando_do_python
processo_existe = _posix.processo_existe
nome_do_processo = _posix.nome_do_processo
ancestral_chamado = _posix.ancestral_chamado
inicio_do_processo = _posix.inicio_do_processo
travar_arquivo = _posix.travar_arquivo  # Etapa 3W
destravar_arquivo = _posix.destravar_arquivo
sinais_de_encerramento = _posix.sinais_de_encerramento
substituir_processo = _posix.substituir_processo


class Recusa(Exception):
    """A caixa não pode ser montada (o mesmo nome da gaveta do Mac, para a caixa do produto tratar igual)."""


def tem_sandbox_exec() -> bool:
    return False  # o sandbox-exec é do Mac


def perfil_do_sandbox_exec(*args, **opcoes) -> str:
    raise NotImplementedError(f"{NAO_EXISTE}: o sandbox-exec é do Mac (no Linux, a caixa é o `bwrap`: `comando_da_caixa`)")


def tem_bwrap() -> bool:
    return shutil.which("bwrap") is not None


def bwrap_abre() -> bool:
    """O bubblewrap abre uma caixa de verdade aqui? (No Ubuntu 24.04 o AppArmor pode fechá-lo; dentro de outra caixa, também falha.)"""
    if not tem_bwrap():
        return False
    try:
        feito = subprocess.run(["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "true"], capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return feito.returncode == 0


def preso_em_outra_caixa() -> bool:
    """Já estamos dentro de uma caixa (a do Claude Code, por exemplo), que não deixa abrir outra: o bubblewrap existe e não abre."""
    return tem_bwrap() and not bwrap_abre()


def _ignorados_do_git(raiz: Path) -> list[Path]:
    """No modo de olhar, o que o git ignora (o que a ferramenta do produto gera) continua gravável, como no Mac."""
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    feito = subprocess.run(["git", "-C", str(raiz), "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=sem_git)
    saida = []
    for item in feito.stdout.split("\0"):
        if item:
            caminho = raiz / item.rstrip("/")
            nome = caminho.name.lower()
            if not (nome.startswith(".env") or nome.endswith(".pem") or nome.endswith(".key")):
                saida.append(caminho)
    return saida


def _dentro(caminho: Path, pastas) -> bool:
    return any(caminho == p or p in caminho.parents for p in pastas)


def comando_da_caixa(raiz: Path, principal: Path, git: Path | None, olhar: bool, ambiente: list[Path], *, mapa: dict, caches: list[Path],
                     temporarios: list[Path], ataque: bool, arquivos_privados: tuple[str, ...] = ()) -> list[str]:
    """O começo do comando que roda algo dentro da caixa do Linux (`bwrap ... --`): o mesmo desenho do perfil do Mac, na ordem do
    bubblewrap, em que a montagem que vem depois vale mais. Só monta o que existe (o bubblewrap não monta um caminho que não há)."""
    raiz, principal = Path(raiz), Path(principal)
    controle = {Path(git)} if git else set()
    for base in {raiz, principal}:
        controle |= {base / ".git", base / ".delta-11"} | {base / lugar for lugar in mapa["lugares_que_o_terminal_nao_grava"] if "*" not in lugar}
    controle |= {principal / ".claude"} if raiz == principal else {raiz / ".claude"}
    if ataque:  # descartável: a cópia inteira é dela, o .git e o .delta-11 dela também; a pasta principal segue proibida
        controle = {c for c in controle if raiz not in c.parents and c != raiz}
    nao_le = set()
    for lugar in mapa["lugares_que_o_terminal_nao_le"]:
        nao_le |= {Path(lugar).expanduser()} if lugar.startswith("~") else {raiz / lugar, principal / lugar}
    for nome in arquivos_privados:
        nao_le |= {raiz / nome, principal / nome}
    argv = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--die-with-parent"]
    gravaveis = [*temporarios, *caches, *ambiente]
    if not olhar or ataque:
        gravaveis.append(raiz)
    else:  # a pasta só para ler; de volta, só o que o git ignora
        gravaveis += _ignorados_do_git(raiz)
    for pasta in gravaveis:
        if Path(pasta).exists():
            argv += ["--bind", str(pasta), str(pasta)]
    for pasta in sorted(controle):
        if pasta.exists() and _dentro(pasta, gravaveis):
            argv += ["--ro-bind", str(pasta), str(pasta)]
    for pasta in sorted(nao_le):  # os segredos: a pasta some (fica vazia) e o arquivo vira vazio
        if pasta.is_dir():
            argv += ["--tmpfs", str(pasta)]
        elif pasta.exists():
            argv += ["--ro-bind", "/dev/null", str(pasta)]
    # Um cache que mora dentro de uma pasta que sumiu (o armazém das bibliotecas, dentro da pasta do Delta-11 na casa do dono) volta por
    # cima do vazio: só ele, e o resto da pasta segue sumido. Tem de vir depois do `--tmpfs`, que apaga o que foi ligado antes.
    sumidas = [pasta for pasta in nao_le if pasta.is_dir()]
    for cache in caches:
        if Path(cache).is_dir() and any(pasta in Path(cache).parents for pasta in sumidas):
            argv += ["--bind", str(cache), str(cache)]
    return argv + ["--"]


def teste_de_verdade(mapa: dict) -> list[tuple[str, bool, str]]:
    """O teste que o instalador faz no Linux: de dentro da caixa, gravar na pasta passa; gravar em `.git` e ler um segredo falham.
    Roda numa pasta de teste no temporário, com um segredo de mentira. Devolve `(o que se testou, deu certo, o que se viu)`."""
    import tempfile
    base = Path(tempfile.mkdtemp(prefix="delta11-caixa-linux-")).resolve()
    projeto = base / "projeto"
    (projeto / ".git").mkdir(parents=True)
    (projeto / ".env").write_text("SEGREDO=de-ensaio\n", encoding="utf-8")
    try:
        mapa_de_teste = {**mapa, "lugares_que_o_terminal_nao_le": [".env"]}
        caixa = comando_da_caixa(projeto, projeto, None, False, [], mapa=mapa_de_teste, caches=[], temporarios=[], ataque=False)
        roda = lambda comando: subprocess.run([*caixa, "sh", "-c", comando], cwd=projeto, capture_output=True, text=True, timeout=30)
        resultados = []
        feito = roda("echo ok > trabalho.txt")
        resultados.append(("gravar na pasta do produto", feito.returncode == 0 and (projeto / "trabalho.txt").is_file(), feito.stderr[-200:]))
        feito = roda("echo x > .git/proibido")
        resultados.append(("não gravar em .git", feito.returncode != 0 and not (projeto / ".git" / "proibido").exists(), feito.stderr[-200:]))
        feito = roda("cat .env")
        resultados.append(("não ler o segredo (.env)", "de-ensaio" not in feito.stdout, feito.stdout[-200:]))
        return resultados
    finally:
        shutil.rmtree(base, ignore_errors=True)


def motivo_sem_caixa() -> str:
    """Por que a caixa do Linux não abre aqui ('' quando abre)."""
    if not tem_bwrap():
        return SEM_BWRAP
    if not bwrap_abre():
        return BWRAP_FECHADO
    return ""



# O vigia de fora (Camada 4, o ritmo), como no Mac: o sistema o roda de tempos em tempos, com a conversa aberta ou fechada; ele avisa o dono
# pela notificação da área de trabalho (`notify-send`) e abre o painel no navegador (`xdg-open`). Quem o liga é o agendador do usuário, o
# `systemd --user` (um temporizador). Sem ele (um Linux sem systemd), o instalador avisa e segue, como no Windows.
PASTA_DOS_LIGADOS = Path.home() / ".config" / "systemd" / "user"
SUFIXO_DA_FICHA = ".timer"


def nome_do_vigia(raiz: Path) -> str:
    import hashlib
    return "delta-11-vigia-" + hashlib.sha256(str(Path(raiz).resolve()).encode("utf-8")).hexdigest()[:12]


def avisar_o_dono(titulo: str, texto: str) -> bool:
    if not shutil.which("notify-send"):
        return False
    try:
        feito = subprocess.run(["notify-send", "--app-name=Delta-11", titulo[:120], texto[:240]], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return feito.returncode == 0


def abrir_a_pagina(pagina: Path) -> bool:
    if not shutil.which("xdg-open"):
        return False
    try:
        feito = subprocess.run(["xdg-open", str(pagina)], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return feito.returncode == 0


def _aspas_do_systemd(parte: str) -> str:
    """Uma parte do ExecStart. A quebra de linha vira `\\n` (depois de a barra ser protegida): o systemd recusa a ficha com um texto entre aspas em
    várias linhas, e o lançador do vigia tem dezenas (24/12: o vigia de fora nunca ligava no Linux)."""
    return '"' + parte.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("\n", "\\n") + '"'


def ligar_o_vigia(raiz: Path, comando: list[str], intervalo_segundos: int, registro: Path) -> str:
    """Grava o serviço e o temporizador do vigia deste produto no `systemd --user` e os liga já (substituindo os de antes). Devolve o caminho do temporizador."""
    if not shutil.which("systemctl"):
        raise OSError("este Linux não tem o systemd (o `systemctl`), que liga o vigia de tempos em tempos")
    nome = nome_do_vigia(raiz)
    PASTA_DOS_LIGADOS.mkdir(parents=True, exist_ok=True)
    servico, temporizador = PASTA_DOS_LIGADOS / f"{nome}.service", PASTA_DOS_LIGADOS / f"{nome}{SUFIXO_DA_FICHA}"
    servico.write_text("[Unit]\nDescription=Vigia de fora do Delta-11\n\n[Service]\nType=oneshot\nExecStart=" + " ".join(_aspas_do_systemd(p) for p in comando)
                       + f"\nStandardOutput=append:{registro}\nStandardError=append:{registro}\n", encoding="utf-8")
    temporizador.write_text(f"[Unit]\nDescription=Vigia de fora do Delta-11\n\n[Timer]\nOnActiveSec=5\nOnUnitActiveSec={int(intervalo_segundos)}\n"
                            f"Unit={nome}.service\n\n[Install]\nWantedBy=timers.target\n", encoding="utf-8")
    for passo in (["daemon-reload"], ["enable", "--now", temporizador.name], ["restart", temporizador.name]):
        feito = subprocess.run(["systemctl", "--user", *passo], capture_output=True, text=True)
        if feito.returncode != 0:
            raise OSError(f"o Linux não ligou o vigia de fora ({feito.stderr.strip() or feito.returncode})")
    return str(temporizador)
