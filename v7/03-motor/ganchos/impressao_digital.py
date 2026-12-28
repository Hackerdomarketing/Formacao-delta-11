"""Impressão digital do produto: o que a trava não alcança, o motor confere depois.

Os vigias do Codex falham abertos (um defeito, uma saída que ele não entende, uma ferramenta que ele não passa pelo vigia: a ação segue) e o
`apply_patch` do Codex escreve arquivos sem passar pelo terminal. A defesa de fundo é esta: o motor guarda, FORA da pasta do produto
(`~/.delta-11/registro/<id do produto>`, que nenhum agente lê nem escreve), uma foto do que protege a trava, e o aviso de abertura e o relógio
comparam. Se algo mudou sem a trava ter liberado, o ATLAS para e avisa o dono (a frase de `avisos`).

A foto guarda:
  - o hash de cada arquivo vigiado: tudo em `.codex/` (a configuração do Codex: só o instalador escreve) e em `.agents/` (onde o Codex lê as skills), tudo em
    `.delta-11/regras/` e `.delta-11/motor/VERSAO`, e todo arquivo de `.delta-11/`, `.codex/` ou `.agents/` que uma escrita LIBERADA pela trava tocou (o relógio, depois da
    ferramenta, refaz a conta da trava para o pedido e só então grava o hash novo; se a trava o barraria, é um aviso na hora), e o que um programa do
    próprio motor grava ali (`registrar_gravados_pelo_motor`: a cópia para as amostras);
  - a presença de `.git`, `.delta-11`, `.claude`, `.codex`, `.agents` e das portas (`AGENTS.md`, `.claude/agents/atlas.md`, `.claude/settings.json`,
    `.claude/hooks/delta-11/`, `.codex/hooks.json`) que existiam;
  - as peças do `.git`: o `HEAD`, o hash do `config`, a lista de `hooks` (com o hash de cada um) e os nomes de `refs/heads` e `refs/tags`
    (um ramo ou etiqueta que SUMIU é aviso; um novo não é: a esteira cria ramos).
Vale para produto com a porta do Codex (`.codex/hooks.json`) em qualquer sistema e, no Windows, para o produto de qualquer programa (Claude Code e Codex):
lá o terminal roda dentro do cercado e a tranca das pastas protegidas (`#840`) é a segunda camada; esta foto é a terceira (a que avisa, se um caminho do meio foi
renomeado de fora). No Mac, com o Claude Code sozinho, nada é gravado nem comparado. A foto também guarda, ao lado, o jeito de achá-la pela pasta do produto
(`registro/pastas/`): se `.delta-11` for renomeada ou apagada, o `id` some junto com a `VERSAO` e só assim a foto ainda é achada e o aviso sai.
Quem aprova uma mudança: o time, quando ela é trabalho dele (o CRONOS ou o ATLAS escreve, pela trava, uma nota em `.delta-11/registro/impressao-aprovada/`
que cita cada mudança, e o vigia regrava a foto: `aprovar_pelo_time`); o dono, sempre, pelo sim dele, com que o ATLAS roda `python3 impressao_digital.py --regravar <pasta do produto>`,
e só ele quando a mudança mexe nas próprias travas (`so_do_dono`). O instalador também a regrava.
Só biblioteca padrão; usa a casa de `carimbo.casa()` (a casa de mentira dos pulsos), `as_posix()` e utf-8."""
from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import secrets
import stat
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

try:  # a trava do sistema: `fcntl` no Mac e no Linux, `msvcrt` no Windows
    import fcntl
    msvcrt = None
except ImportError:
    fcntl = None
    import msvcrt

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
sys.dont_write_bytecode = True  # o dono roda `python3 impressao_digital.py --regravar` sem o -B: sem isto ficava um __pycache__ solto na pasta dos vigias do produto
import carimbo  # noqa: E402

PORTA_DO_CODEX = ".codex/hooks.json"
VIGIADAS = (".codex", ".agents", ".delta-11/regras")  # pastas inteiras: todo arquivo precisa estar na foto
VIGIADAS_AVULSAS = (".delta-11/motor/VERSAO",)
ONDE_SE_REGISTRA = (".delta-11/", ".codex/", ".agents/")
PRESENCAS = (".git", ".delta-11", ".claude", ".codex", ".agents", "AGENTS.md", ".claude/agents/atlas.md", ".claude/settings.json", ".claude/hooks/delta-11", PORTA_DO_CODEX)
ESPERA_DA_TRANCA = 5.0  # segundos à espera de outro programa soltar a tranca; o dono que morre a solta na hora
ESPERA_DA_TROCA = 2.0  # segundos, só no Windows, à espera de quem está com o arquivo aberto
NOME_DO_PROVISORIO = re.compile(r"\..+\.\d+\.[0-9a-f]{8}\.novo")
SOBRA_VELHA = 3600.0  # segundos: um provisório parado há tanto tempo é de quem morreu no meio (nenhuma gravação demora isso)
TRANCA_OCUPADA = {errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, errno.EDEADLK}  # ao travar (nunca ao abrir): outro programa a tem
PASTA_DAS_APROVACOES = ".delta-11/registro/impressao-aprovada"  # a trava deixa o CRONOS e o ATLAS escreverem aqui (lugares.md)
APROVA_O_TIME_ATE = 12  # mais mudanças de uma vez não é deslize do time: só o dono aprova
# As peças que SÃO as travas: o time não as muda em trabalho nenhum (só o instalador), e aprovar a mudança delas seria o agente se destravar sozinho.
DAS_TRAVAS = (".codex", ".agents", ".delta-11/regras/", ".delta-11/motor/VERSAO", ".git/hooks/", ".git/config", ".git deixou")


def no_windows() -> bool:
    return os.name == "nt"


def indice_da_pasta(raiz: Path) -> Path:
    """Onde mora o `id` do produto, achado pela PASTA dele (fora da pasta, na casa do Delta-11): a foto continua achável se `.delta-11/motor/VERSAO` sumir."""
    nome = hashlib.sha256(str(raiz.resolve()).lower().encode("utf-8")).hexdigest()[:32]
    return carimbo.casa() / ".delta-11" / "registro" / "pastas" / nome


def identidade_do_produto(raiz: Path) -> str:
    """O `id` da `VERSAO` ou, sem ela, o que o instalador deixou no índice da pasta."""
    do_produto = carimbo.id_do_produto(raiz)
    if do_produto:
        return do_produto
    try:
        valor = indice_da_pasta(raiz).read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return valor if valor.replace("-", "").isalnum() else ""


def raiz_pela_foto(pasta: str | Path) -> Path | None:
    """A pasta do produto achada pelo índice, para quando `.delta-11` sumiu e os programas de agentes não a acham mais pela `VERSAO`: a primeira, de `pasta` para cima, que tem índice."""
    if not pasta:
        return None
    atual = Path(pasta).expanduser()
    for candidata in (atual, *atual.parents):
        try:
            if indice_da_pasta(candidata).is_file():
                return candidata
        except OSError:
            continue
    return None


def ativa(raiz: Path) -> bool:
    """O produto tem id e a porta do Codex (ou, no Windows, é um produto do Delta-11 de qualquer programa), ou a foto dele já existe: só então há impressão digital.
    (Com a foto, apagar `.codex/hooks.json` não desliga a conferência: é justamente uma das mudanças que ela avisa.)"""
    if carimbo.id_do_produto(raiz):
        return (raiz / PORTA_DO_CODEX).is_file() or caminho_do_registro(raiz).is_file() or no_windows()
    return caminho_do_registro(raiz).is_file()  # sem a VERSAO (a pasta foi renomeada ou apagada): só vale se a foto existe e foi achada pelo índice


def caminho_do_registro(raiz: Path) -> Path:
    return carimbo.casa() / ".delta-11" / "registro" / (identidade_do_produto(raiz) or "sem-id")


def marca_dos_bytes(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def hash_de(arquivo: Path) -> str:
    """A marca do arquivo agora. Quem também usa o conteúdo lê uma vez (`ler_inteiro`) e tira a marca desses bytes: entre duas leituras o arquivo pode mudar."""
    return marca_dos_bytes(ler_inteiro(arquivo))


def _insistir_no_windows(acao):
    """No Windows, abrir ou trocar um arquivo é recusado enquanto outro programa o tem aberto ou o está trocando, e isso passa logo. Nos outros sistemas a recusa
    é falta de permissão, e esperar não resolve."""
    limite = time.monotonic() + ESPERA_DA_TROCA
    while True:
        try:
            return acao()
        except PermissionError:
            if not no_windows() or time.monotonic() > limite:
                raise
            time.sleep(0.05)


def ler_inteiro(arquivo: Path) -> bytes:
    return _insistir_no_windows(arquivo.read_bytes)


def _hash_se_existe(arquivo: Path) -> str | None:
    """A marca, ou None se o arquivo sumiu entre ser listado e ser lido: para a foto, é um arquivo que não está ali."""
    try:
        return hash_de(arquivo)
    except FileNotFoundError:
        return None


def _pasta_dos_provisorios(destino: Path) -> Path | None:
    """`.delta-11/esteira/provisorios/` do produto do destino: o git do produto a ignora e a foto não a vigia. Dentro de uma pasta vigiada o provisório
    apareceria como arquivo novo para quem confere no meio, ou para sempre se quem grava morresse. None: fora de um produto (a foto, na casa), ou se ela
    não serve (sem licença, um atalho)."""
    das_casas = {carimbo.casa(), carimbo.casa().resolve()}
    acima = [pasta for pasta in destino.parents if pasta not in das_casas]
    do_produto = [pasta for pasta in acima if pasta.name == ".delta-11" and pasta.parent not in das_casas][-1:] or \
                 [pasta / ".delta-11" for pasta in acima if (pasta / ".delta-11").is_dir()][:1]
    if not do_produto:
        return None
    lugar = do_produto[0] / "esteira" / "provisorios"
    try:
        lugar.mkdir(parents=True, exist_ok=True)
        serve = not (lugar.is_symlink() or lugar.parent.is_symlink())
    except OSError:
        return None
    return lugar if serve else None


class SemLugarParaOProvisorio(OSError):
    """A pasta dos provisórios não deixou criar nada (a caixa de areia de um agente): nada foi escrito, e a gravação segue ao lado do destino."""


def _tirar_as_sobras(lugar: Path) -> None:
    """Apaga os provisórios de quem morreu no meio de uma gravação, e nada mais: só o nome que `gravar_inteiro` dá, e só o que está parado há muito tempo."""
    try:
        velhas = [pasta for pasta in lugar.iterdir() if NOME_DO_PROVISORIO.fullmatch(pasta.name) and not pasta.is_symlink() and pasta.is_dir()
                  and time.time() - pasta.stat().st_mtime > SOBRA_VELHA]
    except OSError:
        return  # outro programa a apagou agora: a próxima gravação olha de novo
    for pasta in velhas:
        try:
            (pasta / pasta.name[1:].rsplit(".", 3)[0]).unlink(missing_ok=True)
            pasta.rmdir()
        except OSError:
            continue


def _gravar_a_pasta_no_disco(pasta: Path) -> None:
    """A troca do nome mora na pasta: sem isto, numa queda de energia o arquivo pode voltar ao de antes. O Windows não abre pasta assim."""
    if no_windows():
        return
    try:
        descritor = os.open(pasta, os.O_RDONLY)
        try:
            os.fsync(descritor)
        finally:
            os.close(descritor)
    except OSError:
        pass  # há disco que não aceita: a troca já foi feita


def gravar_inteiro(destino: Path, dados: bytes, modo: int | None = None) -> None:
    """Grava o arquivo inteiro ou não o toca: escreve num provisório e só então troca um pelo outro. Quem lê vê o de antes ou o novo, nunca a metade; numa
    falha, o de antes fica como estava e nada sobra. `modo`: as permissões (sem ele, as que o arquivo já tinha)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    lugar = _pasta_dos_provisorios(destino)
    if lugar:
        try:
            return _gravar_por_provisorio(destino, dados, modo, lugar)
        except SemLugarParaOProvisorio:
            pass
        except OSError as erro:
            if erro.errno != errno.EXDEV:  # noutro disco, a troca só vale de dentro da pasta do destino
                raise
    _gravar_por_provisorio(destino, dados, modo, destino.parent)


def _gravar_por_provisorio(destino: Path, dados: bytes, modo: int | None, lugar: Path) -> None:
    _tirar_as_sobras(lugar)
    if modo is None and destino.exists():
        modo = stat.S_IMODE(destino.stat().st_mode)
    # O provisório leva o nome do destino, dentro de uma pasta só dele. No Windows, uma pasta criada com 0o700 passaria a permissão fechada ao arquivo, que a leva
    # consigo na troca: ali ela nasce com as permissões da pasta de cima.
    pasta = lugar / (f".{destino.name}.{os.getpid()}.{secrets.token_hex(4)}.novo")
    provisorio = pasta / destino.name
    try:
        pasta.mkdir(0o777 if no_windows() else 0o700)
    except OSError as erro:
        if lugar == destino.parent:
            raise
        raise SemLugarParaOProvisorio(str(erro)) from erro
    try:
        provisorio.write_bytes(dados)
        with open(provisorio, "r+b") as escrito:
            os.fsync(escrito.fileno())
        if modo is not None and not no_windows():
            provisorio.chmod(modo)
        _insistir_no_windows(lambda: os.replace(provisorio, destino))
        _gravar_a_pasta_no_disco(destino.parent)
    finally:
        try:
            provisorio.unlink(missing_ok=True)
            pasta.rmdir()
        except OSError:
            pass  # a sobra não pode esconder o erro de verdade


def relativo(arquivo: Path, raiz: Path) -> str | None:
    try:
        return arquivo.resolve().relative_to(raiz.resolve()).as_posix()
    except (ValueError, OSError):
        return None


def arquivos_vigiados(raiz: Path, tambem: tuple | list = ()) -> dict[str, str]:
    """{caminho a partir da raiz: hash} de tudo que a base protege agora no disco, mais os arquivos de `tambem` (os que escritas liberadas registraram) que ainda existem."""
    achados: dict[str, str | None] = {}
    for rel in tambem:
        if (raiz / rel).is_file() and not (raiz / rel).is_symlink():
            achados[rel] = _hash_se_existe(raiz / rel)
    for pasta in VIGIADAS:
        base = raiz / pasta
        for arquivo in sorted(base.rglob("*")) if base.is_dir() else []:
            if arquivo.is_file() and not arquivo.is_symlink():
                achados[arquivo.relative_to(raiz).as_posix()] = _hash_se_existe(arquivo)
    for avulso in VIGIADAS_AVULSAS:
        if (raiz / avulso).is_file():
            achados[avulso] = _hash_se_existe(raiz / avulso)
    return {rel: marca for rel, marca in achados.items() if marca is not None}


def pecas_do_git(raiz: Path) -> dict:
    """HEAD, hash do config, hooks e nomes dos refs. `.git` que é um arquivo (cópia de trabalho) ou que não existe: nada a guardar."""
    git = raiz / ".git"
    if not git.is_dir():
        return {}

    def texto(arquivo: Path) -> str:
        try:
            return ler_inteiro(arquivo).decode("utf-8", errors="replace").strip() if arquivo.is_file() else ""
        except FileNotFoundError:
            return ""  # o git o trocou ou apagou agora

    refs = sorted(a.relative_to(git).as_posix() for pasta in ("refs/heads", "refs/tags") for a in (git / pasta).rglob("*") if a.is_file())
    empacotados = [l.split(" ", 1)[1].strip() for l in texto(git / "packed-refs").splitlines() if " " in l and not l.startswith(("#", "^"))]
    hooks = {a.name: _hash_se_existe(a) or "" for a in sorted((git / "hooks").iterdir()) if a.is_file() and not a.name.endswith(".sample")} if (git / "hooks").is_dir() else {}
    return {"HEAD": texto(git / "HEAD"), "config": hash_do_config_do_git(raiz), "hooks": hooks,
            "refs": sorted(set(refs) | set(empacotados))}


def presencas(raiz: Path) -> list[str]:
    return [p for p in PRESENCAS if (raiz / p).exists()]


def lugar_da_tranca(caminho: Path) -> Path:
    """O arquivo da tranca nunca é apagado (apagá-lo deixaria dois programas com trancas diferentes do mesmo nome). O de um arquivo do produto mora em
    `.delta-11/esteira/trancas/`, que o git do produto já ignora; o da foto, ao lado dela, na casa. O nome leva a marca do caminho: trocar a barra por
    traço faria `a/b-c` e `a-b/c` dividirem a mesma. A caixa e a forma do acento não contam: num disco que não as distingue, é o mesmo arquivo."""
    if carimbo.casa() / ".delta-11" / "registro" not in caminho.parents:
        for pasta in caminho.parents:
            if pasta.name == ".delta-11":
                rel = unicodedata.normalize("NFC", unicodedata.normalize("NFC", caminho.relative_to(pasta).as_posix()).casefold())
                return pasta / "esteira" / "trancas" / f"{rel.replace('/', '-')[-80:]}.{marca_dos_bytes(rel.encode('utf-8', 'surrogateescape'))[:12]}.tranca"
    return caminho.with_name(caminho.name + ".tranca")


class Tranca:
    """Um programa de cada vez grava `caminho`. É a trava do sistema, num arquivo só dela: quem morre a solta na hora, e quem demora não a perde.
    Não se entra duas vezes: quem já a tem e a pede de novo espera até o limite."""

    def __init__(self, caminho: Path):
        self.do_arquivo, self.caminho = caminho, lugar_da_tranca(caminho)
        self.descritor = -1

    def _tentar(self) -> None:
        if fcntl is None:
            os.lseek(self.descritor, 0, os.SEEK_SET)  # o Windows trava a partir de onde o arquivo está posicionado
            msvcrt.locking(self.descritor, msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(self.descritor, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def __enter__(self):
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self.descritor = os.open(self.caminho, os.O_CREAT | os.O_RDWR, 0o600)  # a falta de permissão aparece aqui, e não se espera por ela
        limite = time.monotonic() + ESPERA_DA_TRANCA
        try:
            while True:
                try:
                    self._tentar()
                    return self
                except OSError as erro:
                    if erro.errno not in TRANCA_OCUPADA:
                        raise
                    if time.monotonic() > limite:
                        raise TimeoutError(self._ocupada()) from erro
                time.sleep(0.02)
        except BaseException:
            os.close(self.descritor)
            raise

    def _ocupada(self) -> str:
        if self.do_arquivo.parent == carimbo.casa() / ".delta-11" / "registro":
            return f"a foto da impressão digital está ocupada ({self.do_arquivo})"
        return f"{self.do_arquivo} está ocupado: outro programa o está gravando"

    def __exit__(self, *_):
        try:
            if fcntl is None:
                os.lseek(self.descritor, 0, os.SEEK_SET)
                msvcrt.locking(self.descritor, msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(self.descritor, fcntl.LOCK_UN)
        finally:
            os.close(self.descritor)


def ler_registro(raiz: Path) -> dict | None:
    try:
        dado = json.loads(ler_inteiro(caminho_do_registro(raiz)).decode("utf-8"))
    except (OSError, ValueError):
        return None
    return dado if isinstance(dado, dict) and isinstance(dado.get("arquivos"), dict) else None


def gravar_registro(raiz: Path, dado: dict) -> None:
    gravar_inteiro(caminho_do_registro(raiz), json.dumps(dado, ensure_ascii=False, indent=1, sort_keys=True).replace("\n", os.linesep).encode("utf-8"), 0o600)


def gravar_base(raiz: Path, aprovacoes: dict | None = None, conferido: dict | None = None) -> Path:
    """A foto inteira: do disco agora (o instalador e o `--regravar` do dono) ou, na aprovação do time, exatamente o que ela conferiu (`conferido`, de
    `_conferir_com_a_foto`; e `aprovacoes`: {nota: hash}). Levanta ValueError se o produto não tem a porta do Codex ou id."""
    if not ativa(raiz):
        raise ValueError("o produto não tem a porta do Codex (.codex/hooks.json) ou o id (.delta-11/motor/VERSAO): não há impressão digital a gravar")
    if carimbo.id_do_produto(raiz):  # o índice pela pasta: só o instalador o escreve (a pasta renomeada o usa para achar a foto)
        gravar_inteiro(indice_da_pasta(raiz), (carimbo.id_do_produto(raiz) + os.linesep).encode("utf-8"))
    with Tranca(caminho_do_registro(raiz)):
        anterior = ler_registro(raiz) or {}
        antigos = anterior.get("arquivos", {})
        aprovacoes = {**(anterior.get("aprovacoes") or {}), **(aprovacoes or {})}  # as notas de aprovação já lidas não valem de novo
        if conferido is None:
            estado = {"arquivos": arquivos_vigiados(raiz, list(antigos)), "presenca": presencas(raiz), "git": pecas_do_git(raiz)}
        else:
            estado = _com_o_que_outros_registraram(conferido, anterior)
        gravar_registro(raiz, {**estado, "aprovacoes": aprovacoes, "gravado_em": time.strftime("%Y-%m-%d %H:%M:%S %z")})
    return caminho_do_registro(raiz)


def _com_o_que_outros_registraram(conferido: dict, anterior: dict) -> dict:
    """O estado conferido, sem perder o que outro programa registrou na foto entre a conferência e agora (a marca dele é mais nova que a leitura daqui)."""
    arquivos, na_conferencia, agora = dict(conferido["arquivos"]), conferido["foto"]["arquivos"], anterior.get("arquivos", {})
    for rel in {*na_conferencia, *agora}:
        if agora.get(rel) == na_conferencia.get(rel):
            continue
        if rel in agora:
            arquivos[rel] = agora[rel]
        else:
            arquivos.pop(rel, None)
    git, git_de_antes, git_agora = conferido["git"], conferido["foto"].get("git") or {}, anterior.get("git") or {}
    if git and git_agora.get("config") != git_de_antes.get("config"):
        git = {**git, "config": git_agora.get("config", "")}
    return {"arquivos": arquivos, "presenca": conferido["presenca"], "git": git}


def hash_do_config_do_git(raiz: Path) -> str:
    """O hash de `.git/config` agora ("" sem ele, ou numa cópia de trabalho, onde `.git` é um arquivo): o mesmo que a foto guarda."""
    config = raiz / ".git" / "config"
    return (_hash_se_existe(config) or "") if (raiz / ".git").is_dir() and config.is_file() else ""


def regravar_so_o_config_do_git(raiz: Path, antes: str) -> bool:
    """A esteira mudou `.git/config` pelo caminho oficial (`sh esteira back --remoto <endereço>`: o remoto e o ramo que o segue; a issue #12, 16/12):
    só o hash do config entra na foto, nada mais. E só se a foto ainda guardava o config de antes dessa mudança (`antes`, o hash que a esteira leu
    antes de mexer): se alguém já o tinha mudado por fora, a foto fica como está e o aviso segue para o dono. Devolve se regravou."""
    if not ativa(raiz):
        return False
    with Tranca(caminho_do_registro(raiz)):
        dado = ler_registro(raiz)
        if dado is None or not isinstance(dado.get("git"), dict) or not dado["git"] or dado["git"].get("config") != antes:
            return False
        agora = hash_do_config_do_git(raiz)
        if agora == antes:
            return False
        dado["git"]["config"] = agora
        gravar_registro(raiz, dado)
    return True


def criado_nesta_escrita(raiz: Path, rel: str, foto: dict | None) -> bool:
    """O arquivo `rel` nasceu na escrita que acabou de acontecer? Sim quando existe agora, não está na foto (toda escrita liberada entra nela) e o git do
    produto não o conhece (o que já existia antes da foto está no histórico: o instalador e o `guardar-registro.py` gravam `.delta-11/`). Na dúvida
    (o git não respondeu), não: a conta de depois continua barrando, que é o lado seguro."""
    if not (raiz / rel).is_file() or rel in ((foto or {}).get("arquivos") or {}):
        return False
    if not (raiz / ".git").exists():
        return True  # sem git não há histórico a consultar: vale a foto
    try:
        sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        conhecido = subprocess.run(["git", "-C", str(raiz), "ls-files", "--error-unmatch", "--", rel], capture_output=True, timeout=15, env=sem_git)
    except (OSError, subprocess.SubprocessError):
        return False
    return conhecido.returncode == 1  # 1: o git não o tem; 0: já existia; outro código: o git falhou


def registrar_escritas(raiz: Path, pedido: dict, conferir) -> list[str]:
    """Depois de uma ferramenta que escreveu arquivos (`pedido["arquivos"]`, caminhos inteiros): para cada um que fica em `.delta-11/`, `.codex/` ou `.agents/`,
    a trava confere o pedido de novo (`conferir(pedido, raiz)`: a frase da recusa ou None). Liberado: o hash novo entra na foto (ou o arquivo sai
    dela, se foi apagado). Barrado: não entra, e devolve o aviso (a escrita aconteceu mesmo assim: o vigia falhou aberto ou foi contornado)."""
    if not ativa(raiz) or not pedido.get("arquivos"):
        return []
    alvos = [(a, relativo(Path(a), raiz)) for a in pedido["arquivos"]]
    alvos = [(a, r) for a, r in alvos if r and r.startswith(ONDE_SE_REGISTRA)]
    if not alvos:
        return []
    # A conta é refeita DEPOIS da escrita: um arquivo que a própria escrita criou já existe agora, e os lugares de "só arquivo novo" (`.delta-11/registro/`)
    # o barrariam como "já existe". A trava recebe quais dos alvos nasceram nesta escrita.
    foto = ler_registro(raiz)
    novos = frozenset(Path(a).resolve() for a, r in alvos if criado_nesta_escrita(raiz, r, foto))
    depois_da_escrita = {**pedido, "evento": "antes"}
    # O resumo é lido antes de conferir: na foto só entra o que já estava no disco quando a conferência começou.
    conferidos = {rel: hash_de(Path(a)) if Path(a).is_file() else None for a, rel in alvos}
    barrada = conferir(depois_da_escrita, raiz, novos) if novos else conferir(depois_da_escrita, raiz)
    if barrada:
        return [f"{', '.join(r for _, r in alvos)} foi escrito sem a trava ter liberado ({barrada.replace('TRAVA DO DELTA-11: ', '')})"]
    with Tranca(caminho_do_registro(raiz)):
        dado = ler_registro(raiz)
        if dado is None:
            return []  # sem foto: quem avisa é a comparação
        for arquivo, rel in alvos:
            agora = hash_de(Path(arquivo)) if Path(arquivo).is_file() else None
            if agora != conferidos[rel]:
                continue  # mudou depois de lido: fica a foto como está, e quem mudou confere a sua escrita (sem isso, a comparação avisa)
            if agora:
                dado["arquivos"][rel] = conferidos[rel]
            else:
                dado["arquivos"].pop(rel, None)
        gravar_registro(raiz, dado)
    return []


def marcas_da_foto(raiz: Path) -> dict[str, str] | None:
    """As marcas da foto, para um programa do motor saber, antes de gravar, o que já está acusado. None sem impressão digital ou sem foto neste
    produto. Levanta erro se há foto e não dá para lê-la."""
    if not ativa(raiz) or not caminho_do_registro(raiz).is_file():
        return None
    dado = ler_registro(raiz)
    if dado is None:
        raise ValueError(f"a foto em {caminho_do_registro(raiz)} não pôde ser lida")
    return dado["arquivos"]


def _mesmo_nome(raiz: Path, marcas: dict, rel: str) -> list[str]:
    """As chaves da foto que só diferem de `rel` no que alguns discos não distinguem (a caixa, a forma do acento). Quem compara é `segredos.py`, como em todo o motor."""
    import segredos  # só quem grava pelo motor chega aqui
    procurado = segredos.dobrar(rel)
    return [chave for chave in marcas if chave != rel and segredos.dobrar(chave) == procurado]


def sumidos_com_outra_escrita(raiz: Path, marcas: dict, rel: str) -> list[str]:
    """Os arquivos da foto que sumiram e cujo nome só difere de `rel` na caixa ou na forma do acento. Sem o arquivo não há como saber se o disco os
    trata como o mesmo: quem vai gravar `rel` pergunta isto antes e, depois de gravar, confere quais passaram a ser o arquivo gravado."""
    return [chave for chave in _mesmo_nome(raiz, marcas, rel) if not (raiz / chave).is_file()]


def chave_na_foto(raiz: Path, marcas: dict, rel: str) -> str:
    """O nome pelo qual a foto já conhece o arquivo `rel`. O disco do Mac e o do Windows não distinguem maiúsculas: o mesmo arquivo, dito com outra
    caixa ou com o acento na outra forma (composto, NFC, ou decomposto, NFD), tem de achar a marca que já existe, e não ganhar uma segunda."""
    if rel not in marcas:
        candidatas = [chave for chave in _mesmo_nome(raiz, marcas, rel) if (raiz / chave).is_file()]
        if candidatas:
            import segredos
            decisao = segredos.o_que_e(rel, raiz, padrao=lambda partes: None, registrados=candidatas, identidades_secretas=())
            if decisao.resposta == segredos.REGISTRADO:
                return decisao.qual
    return rel


def registrar_gravados_pelo_motor(raiz: Path, gravados: dict[Path, str]) -> None:
    """Um programa do próprio motor gravou arquivos pelo caminho oficial (a cópia para as amostras, a issue #26): só eles entram na foto, cada um
    com o hash dos bytes que o programa escreveu ({arquivo: hash}), nada mais: o que mudou por fora em qualquer outro segue avisado. Sem impressão
    digital neste produto, ou sem foto, não faz nada. Levanta erro se há foto e não dá para registrar nela."""
    if not gravados or not ativa(raiz) or not caminho_do_registro(raiz).is_file():
        return
    with Tranca(caminho_do_registro(raiz)):
        dado = ler_registro(raiz)
        if dado is None:
            raise ValueError(f"a foto em {caminho_do_registro(raiz)} não pôde ser lida")
        for arquivo, marca in gravados.items():
            rel = relativo(arquivo, raiz)
            if rel:
                dado["arquivos"][chave_na_foto(raiz, dado["arquivos"], rel)] = marca
        gravar_registro(raiz, dado)


def comparar(raiz: Path) -> list[str]:
    """O que mudou desde a foto, em frases curtas; lista vazia quando está tudo como estava (ou quando o produto não tem a porta do Codex)."""
    return _conferir_com_a_foto(raiz)[0]


def _conferir_com_a_foto(raiz: Path) -> tuple[list[str], dict | None]:
    """(o que mudou, em frases; o que foi lido para dizer isso: a foto e o estado do disco). Quem aprova grava este estado, e não o que estiver no disco depois."""
    if not ativa(raiz):
        return [], None
    dado = ler_registro(raiz)
    if dado is None:
        return [f"a foto da impressão digital não existe em {caminho_do_registro(raiz)} (o instalador a grava): sem ela não dá para saber se algo foi escrito fora da trava"], None
    avisos: list[str] = []
    antes, agora = dado["arquivos"], arquivos_vigiados(raiz, list(dado["arquivos"]))
    for rel, hash_antigo in sorted(antes.items()):
        if rel not in agora:
            avisos.append(f"{rel} sumiu")
        elif agora[rel] != hash_antigo:
            avisos.append(f"{rel} mudou")
    for rel in sorted(set(agora) - set(antes)):
        avisos.append(f"{rel} apareceu")
    presentes = presencas(raiz)
    for peca in dado.get("presenca", []):
        if peca not in presentes and not (raiz / peca).exists():
            avisos.append(f"{peca} sumiu")
    git_antes, git_agora = dado.get("git") or {}, pecas_do_git(raiz)
    if git_antes:
        if not git_agora:
            avisos.append(".git deixou de ser uma pasta de git")
        else:
            if git_agora["HEAD"] != git_antes.get("HEAD"):
                avisos.append(f".git/HEAD mudou (era `{git_antes.get('HEAD')}`, agora `{git_agora['HEAD']}`)")
            if git_agora["config"] != git_antes.get("config"):
                avisos.append(".git/config mudou")
            for nome in sorted(set(git_antes.get("hooks", {})) | set(git_agora["hooks"])):
                if git_antes.get("hooks", {}).get(nome) != git_agora["hooks"].get(nome):
                    avisos.append(f".git/hooks/{nome} " + ("apareceu" if nome not in git_antes.get("hooks", {}) else "sumiu" if nome not in git_agora["hooks"] else "mudou"))
            for ref in sorted(set(git_antes.get("refs", [])) - set(git_agora["refs"])):
                avisos.append(f".git/{ref} sumiu")
    return avisos, {"foto": dado, "arquivos": agora, "presenca": presentes, "git": git_agora}


def so_do_dono(aviso: str) -> bool:
    """A mudança mexe nas próprias travas (ou é a peça de proteção que sumiu), ou o aviso nem é de uma mudança (a conferência falhou)? Então só o dono a aprova."""
    if " foi escrito sem a trava ter liberado" in aviso:  # o aviso na hora, de `registrar_escritas`: os caminhos vêm antes, separados por vírgula
        return any(c.startswith(DAS_TRAVAS) for c in aviso.split(" foi escrito", 1)[0].split(", "))
    mudanca = aviso.endswith((" mudou", " sumiu", " apareceu")) or aviso.startswith(".git/HEAD mudou")
    return not mudanca or aviso.startswith(DAS_TRAVAS) or aviso in {f"{p} sumiu" for p in PRESENCAS}


def citada(aviso: str, texto: str) -> bool:
    """A nota de aprovação cita esta mudança? Basta o caminho (a primeira palavra do aviso), com ou sem crases."""
    return aviso.split(" ", 1)[0] in texto.replace("`", "")


def aprovar_pelo_time(raiz: Path) -> list[str]:
    """As notas novas de `PASTA_DAS_APROVACOES`: cada uma vale uma vez (fica anotada na foto pelo hash) e só se entrou pela trava (o hash dela está
    na foto: uma nota escrita pelo terminal não está). Vale e cita toda mudança de agora, e nenhuma é das travas: a foto é regravada. Devolve, em frases, o que fez."""
    pasta = raiz / PASTA_DAS_APROVACOES
    if not ativa(raiz) or not pasta.is_dir():
        return []
    dado = ler_registro(raiz)
    if dado is None:
        return []
    lidas = dado.get("aprovacoes") or {}
    # Cada nota é lida uma vez: o texto que aprova é o mesmo cuja marca foi conferida.
    notas = [(a.relative_to(raiz).as_posix(), ler_inteiro(a)) for a in sorted(pasta.glob("*.md")) if a.is_file() and not a.is_symlink()]
    novas = [(rel, dados, marca_dos_bytes(dados)) for rel, dados in notas if lidas.get(rel) != marca_dos_bytes(dados)]
    if not novas:
        return []
    frases: list[str] = []
    aprovou = False
    for rel, dados, h in novas:
        mudou, conferido = _conferir_com_a_foto(raiz)
        if dado["arquivos"].get(rel) != h:
            frases.append(f"a aprovação {rel} não vale: não foi escrita pela trava (só o CRONOS ou o ATLAS a escrevem, pela ferramenta de escrever)")
        elif not mudou:
            frases.append(f"a aprovação {rel} não tinha o que aprovar: a foto já estava em dia" if not aprovou else f"a aprovação {rel} sobrou: a anterior já aprovou tudo")
        elif any(so_do_dono(a) for a in mudou) or len(mudou) > APROVA_O_TIME_ATE:
            frases.append(f"a aprovação {rel} não vale: " + (f"mudaram mais de {APROVA_O_TIME_ATE} coisas de uma vez" if len(mudou) > APROVA_O_TIME_ATE else
                          "a mudança mexe nas travas (" + "; ".join(a for a in mudou if so_do_dono(a)) + ")") + ", e isso só o dono aprova")
        else:
            texto = dados.decode("utf-8", errors="replace")
            faltam = [a for a in mudou if not citada(a, texto)]
            if faltam:
                frases.append(f"a aprovação {rel} não vale: não cita " + "; ".join(faltam) + " (escreva outra nota que cite cada mudança)")
            else:
                gravar_base(raiz, {rel: h}, conferido)
                aprovou = True
                frases.append(f"o time aprovou ({rel}): " + "; ".join(mudou) + ". A foto foi regravada e o trabalho segue; o ATLAS conta ao dono no próximo recado, sem perguntar")
                dado = ler_registro(raiz) or dado
                continue
        with Tranca(caminho_do_registro(raiz)):  # a nota que não valeu também fica lida: não volta a cada ferramenta
            atual = ler_registro(raiz)
            if atual is not None:
                atual.setdefault("aprovacoes", {})[rel] = h
                gravar_registro(raiz, atual)
                dado = atual
    return frases


def frase_do_aviso(avisos: list[str]) -> str:
    """O que o aviso de abertura e o relógio dizem ao ATLAS, ao ARQUITETO, ao CRONOS e ao Documentador quando a comparação achou diferença."""
    do_dono = [a for a in avisos if so_do_dono(a)]
    frase = ("IMPRESSÃO DIGITAL DO PRODUTO MUDOU (o motor confere o que a trava não alcança): " + "; ".join(avisos[:APROVA_O_TIME_ATE])
             + (f"; e mais {len(avisos) - APROVA_O_TIME_ATE}" if len(avisos) > APROVA_O_TIME_ATE else "") + ". Pare o trabalho nisso agora. ")
    dono = ("o dono aprova, se foi de propósito: o ATLAS conta a ele em palavras simples o que mudou e, com o sim dele, roda "
            "`python3 .claude/hooks/delta-11/impressao_digital.py --regravar <pasta do produto>` (o dono nunca digita comando); "
            "até o sim, só o que depende disso espera")
    if do_dono or len(avisos) > APROVA_O_TIME_ATE:
        return frase + ("Isto mexe nas travas (" + "; ".join(do_dono[:4]) + "): " if do_dono else f"Mudaram mais de {APROVA_O_TIME_ATE} coisas de uma vez: ") + "só " + dono + ". Não tente consertar sozinho."
    return (frase + "O CRONOS da camada (sem CRONOS, o ATLAS; o ARQUITETO e o Documentador passam o aviso a ele) descobre quem mudou e por quê, pelo quadro, pelas linhas e pelo terminal dele (`git diff`, `git log`). "
            f"Se é trabalho do time e não estraga nada (por exemplo, um agente escreveu a própria anotação pelo terminal), ele mesmo aprova: escreve a nota nova "
            f"`{PASTA_DAS_APROVACOES}/<AAAA-MM-DD-HHMM>-<papel>.md` com cada caminho acima e o porquê; o vigia regrava a foto na hora e o time segue, e o ATLAS "
            "conta ao dono no próximo recado, sem perguntar. Se não sabe explicar a mudança, não aprove: " + dono + ".")


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema (o Windows escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    if len(sys.argv) == 3 and sys.argv[1] == "--regravar":
        try:
            print(f"Impressão digital regravada em {gravar_base(Path(sys.argv[2]).resolve())}")
        except (ValueError, OSError) as erro:
            print(f"Não regravou: {erro}")
            sys.exit(1)
    elif len(sys.argv) == 3 and sys.argv[1] == "--comparar":
        mudou = comparar(Path(sys.argv[2]).resolve())
        print("\n".join(mudou) if mudou else "Nada mudou.")
        sys.exit(1 if mudou else 0)
    else:
        print("uso: impressao_digital.py --regravar <pasta do produto> | --comparar <pasta do produto>")
        sys.exit(2)
