"""A gaveta do Windows (Windows direto): o Delta-11 no Windows direto, sem Linux por dentro.

O Claude Code no Windows comum não tem caixa de areia. O Delta-11 leva a sua: o cercado da Anthropic
(`@anthropic-ai/sandbox-runtime`, o comando `srt`, versão 0.0.83), e tapa ele mesmo os buracos conhecidos dele (o `#840`: renomear
`.git`). O que há aqui, em ordem:

  1. as listas do cercado (o que não se lê e o que não se grava), montadas de `lugares.json`;
  2. a tranca do `#840` nas permissões do próprio Windows (`icacls`), e o teste de verdade do cercado;
  3. o leitor oficial do PowerShell (`[System.Management.Automation.Language.Parser]`), que dá à trava a lista dos comandos;
  4. os processos (`OpenProcess`, `GetExitCodeProcess`): NUNCA `os.kill`, que no Windows encerra o processo;
  5. as travas de arquivo (`msvcrt.locking`) e o Gerenciador de Credenciais (`CredReadW`, `CredWriteW`);
  6. o comando de cada vigia e o Python.

Tudo o que não depende do Windows (as listas, os comandos de `icacls`, o texto do leitor) roda também no Mac, para o pulso provar
sem um Windows. O que chama o Windows (`ctypes`, `msvcrt`) recusa com "só roda no Windows" fora dele.

Fatos conferidos (FATO) e deduções (DEDUÇÃO) citam a fonte:
  - FATO: README do sandbox-runtime 0.0.83, seção "Windows (alpha)": https://github.com/anthropic-experimental/sandbox-runtime
  - FATO: os buracos abertos `#840`, `#837`, `#839`, `#834`, `#559`, `#804`, `#803`, no mesmo repositório (issues).
  - FATO: CredReadW https://learn.microsoft.com/en-us/windows/win32/api/wincred/nf-wincred-credreadw
          CredWriteW https://learn.microsoft.com/en-us/windows/win32/api/wincred/nf-wincred-credwritew
          CREDENTIALW https://learn.microsoft.com/en-us/windows/win32/api/wincred/ns-wincred-credentialw
          CredFree https://learn.microsoft.com/en-us/windows/win32/api/wincred/nf-wincred-credfree
  - FATO: OpenProcess https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-openprocess
          GetExitCodeProcess https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getexitcodeprocess
          GetProcessTimes https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocesstimes
          QueryFullProcessImageNameW https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-queryfullprocessimagenamew
          Process32FirstW https://learn.microsoft.com/en-us/windows/win32/api/tlhelp32/nf-tlhelp32-process32firstw
  - FATO: icacls https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/icacls
  - FATO: o leitor do PowerShell https://learn.microsoft.com/en-us/dotnet/api/system.management.automation.language.parser.parseinput
  - FATO: msvcrt.locking https://docs.python.org/3/library/msvcrt.html ; `os.kill` no Windows https://docs.python.org/3/library/os.html#os.kill
"""
from __future__ import annotations

import base64
import contextlib
import ctypes
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path, PureWindowsPath

NOME = "windows"
SO_NO_WINDOWS = "só roda no Windows"
VERSAO_DO_CERCADO = "0.0.83"  # @anthropic-ai/sandbox-runtime (conferido com `npm view` em 2026-11-18)
CONTA_DO_CERCADO = "srt-sandbox"  # README: "a dedicated `srt-sandbox` local user account"
PASTA_TEMPORARIA = ".temporario-do-delta-11"  # dentro do produto, fora do git (`.git/info/exclude`): o temporário e os caches do cercado
# Os endereços que o terminal de um papel alcança no Windows (o `srt` só deixa passar a lista): onde se baixam os pacotes e o código.
DOMINIOS_DO_TERMINAL = ("registry.npmjs.org", "pypi.org", "files.pythonhosted.org", "github.com", "api.github.com", "codeload.github.com",
                        "objects.githubusercontent.com", "raw.githubusercontent.com")
SEM_CERCADO = "o cercado do Windows não está pronto neste computador"

# O que o terminal de um agente não lê no Windows. No MXC tudo o que não está nesta lista é legível (README, "MXC backend": "reads
# everywhere on the system drive except the deny-list"), então a lista é COMPLETA e o pulso a confere item por item.
# Cada item: (de onde parte, caminho). "casa" = perfil do usuário, "appdata" = AppData\Roaming, "localappdata" = AppData\Local.
LEITURA_PROIBIDA = (
    ("casa", ".ssh"), ("casa", ".aws"), ("casa", ".azure"), ("casa", ".config/gh"), ("casa", ".config/gcloud"), ("casa", ".docker"),
    ("casa", ".npmrc"), ("casa", ".netrc"), ("casa", ".gnupg"), ("casa", ".claude"), ("casa", ".codex"),
    ("casa", ".delta-11"), ("casa", ".secretctl"), ("casa", ".kube"), ("casa", ".git-credentials"), ("casa", ".pypirc"),
    ("casa", ".cargo/credentials.toml"), ("casa", "NTUSER.DAT*"),
    # as lojas de senhas do próprio Windows (README: "Windows' own stores")
    ("appdata", "Microsoft/Credentials"), ("appdata", "Microsoft/Protect"), ("appdata", "Microsoft/Vault"), ("appdata", "Microsoft/Crypto"),
    ("appdata", "Microsoft/SystemCertificates"), ("localappdata", "Microsoft/Credentials"), ("localappdata", "Microsoft/Vault"),
    ("localappdata", "Microsoft/Crypto"), ("localappdata", "Microsoft/Windows/UsrClass.dat*"),
    # as pastas dos navegadores (senhas, cookies, sessões)
    ("localappdata", "Google/Chrome/User Data"), ("localappdata", "Microsoft/Edge/User Data"), ("localappdata", "BraveSoftware"),
    ("localappdata", "Vivaldi"), ("localappdata", "Mozilla"), ("appdata", "Mozilla"), ("appdata", "Opera Software"), ("localappdata", "Opera Software"),
    # as ferramentas de linha de comando que guardam login
    ("appdata", "GitHub CLI"), ("appdata", "gcloud"), ("appdata", "Docker"),
)

# Os nomes alternativos de um mesmo arquivo no Windows (os buracos `#837` e `#559`); a trava os recusa, só no Windows.
NOME_ALTERNATIVO = (
    (re.compile(r"^\\\\[.?]\\", re.IGNORECASE), "um caminho que começa com `\\\\?\\` ou `\\\\.\\` (o jeito de dar outro nome ao mesmo arquivo, e a porta para os canais internos do Windows)"),
    (re.compile(r"^[\\/]{1,2}\?\?[\\/]", re.IGNORECASE), "um caminho que começa com `\\??\\` (outro nome para o mesmo arquivo)"),
    (re.compile(r"^[\\/]device[\\/]", re.IGNORECASE), "um caminho que começa com `\\Device\\` (outro nome para o mesmo arquivo)"),
)


def e_windows() -> bool:
    return os.name == "nt"


def so_no_windows() -> None:
    if os.name != "nt":
        raise NotImplementedError(SO_NO_WINDOWS)


# ----------------------------------------------------------------------------------------------------------------------------
# 1. As listas do cercado
# ----------------------------------------------------------------------------------------------------------------------------


def pastas_de_usuario(casa: Path | None = None, ambiente: dict | None = None) -> dict[str, Path]:
    """`casa`, `appdata` e `localappdata`, como o Windows os diz (a variável de ambiente, ou o lugar de sempre dentro da casa)."""
    ambiente = os.environ if ambiente is None else ambiente
    casa = Path(casa) if casa is not None else Path(ambiente.get("USERPROFILE") or Path.home())
    return {"casa": casa,
            "appdata": Path(ambiente.get("APPDATA") or casa / "AppData" / "Roaming"),
            "localappdata": Path(ambiente.get("LOCALAPPDATA") or casa / "AppData" / "Local")}


def como_windows(caminho: Path | str) -> str:
    """O caminho com barra invertida, como o cercado e o `icacls` o querem."""
    return str(PureWindowsPath(str(caminho).replace("/", "\\")))


def leitura_proibida(mapa: dict, raiz: Path | None = None, casa: Path | None = None, ambiente: dict | None = None) -> list[str]:
    """A lista COMPLETA do que o terminal não lê, em caminhos do Windows: tudo o que o mapa da trava manda (`~/...` na casa; o resto, dentro
    da pasta do produto) mais o que só existe no Windows (`LEITURA_PROIBIDA`)."""
    lugares = pastas_de_usuario(casa, ambiente)
    saida: list[str] = []
    for lugar in mapa["lugares_que_o_terminal_nao_le"]:
        if lugar.startswith("~/"):
            saida.append(como_windows(lugares["casa"] / lugar[2:]))
        elif raiz is not None:
            saida.append(como_windows(Path(raiz) / lugar))
    for origem, caminho in LEITURA_PROIBIDA:
        saida.append(como_windows(lugares[origem] / caminho))
    if raiz is not None:
        saida.extend(como_windows(p) for p in segredos_no_produto(mapa, Path(raiz)))
    return sorted(set(saida), key=str.lower)


def segredos_no_produto(mapa: dict, raiz: Path) -> list[Path]:
    """Os arquivos de segredo que existem agora dentro do produto, pela lista `arquivos_de_segredo_que_o_terminal_nao_le` (`./**/.env`,
    `./**/*.pem`...): o `srt-win` não entende o curinga `**` e cria um arquivo vazio no lugar que falta, então vai o caminho de cada um que existe.
    O nome se compara sem maiúscula (`.ENV` é o `.env` no Windows); o atalho que leva a um segredo entra pelo nome dele e pelo arquivo a que leva.
    Só a pasta `.git` fica de fora da busca (o git não guarda arquivo com esse nome solto)."""
    nomes = [p.split("/")[-1].lower() for p in mapa["arquivos_de_segredo_que_o_terminal_nao_le"]]
    casa = lambda nome: any(fnmatch.fnmatchcase(nome.lower(), n) for n in nomes)
    achados: list[Path] = []
    for pasta, subpastas, arquivos in os.walk(raiz, followlinks=False):
        subpastas[:] = [d for d in subpastas if d.lower() != ".git"]
        for nome in [*arquivos, *(d for d in subpastas if os.path.islink(os.path.join(pasta, d)))]:
            caminho = Path(pasta) / nome
            try:
                real = Path(os.path.realpath(caminho))
            except (OSError, ValueError):
                real = caminho
            if casa(nome) or casa(real.name):
                achados.append(caminho)
                if real != caminho:
                    achados.append(real)
    return achados


def chaves_fora_do_cercado(mapa: dict) -> list[str]:
    """As variáveis do ambiente que o terminal não recebe (`chaves_que_o_terminal_nao_recebe`: `ANTHROPIC_API_KEY`, `GITHUB_TOKEN`...)."""
    return list(mapa["chaves_que_o_terminal_nao_recebe"])


def ambiente_sem_as_chaves(chaves: list[str], ambiente: dict | None = None) -> dict:
    """O ambiente do terminal sem as chaves proibidas. O Windows não diferencia maiúscula no nome da variável (`github_token` é a mesma)."""
    fora = {c.upper() for c in chaves}
    return {k: v for k, v in (os.environ if ambiente is None else ambiente).items() if k.upper() not in fora}


def gravacao_proibida(mapa: dict, raiz: Path) -> list[Path]:
    """O que o terminal não grava, dentro da pasta do produto: `.git`, `.claude`, `.delta-11` e as portas dos programas (o mapa da trava).
    O `*` do meio de um caminho (as cópias das candidatas) vale para o que existe agora."""
    raiz = Path(raiz)
    achados: list[Path] = []
    for lugar in [".git", ".claude", *mapa["lugares_que_o_terminal_nao_grava"]]:
        if "*" in lugar:
            achados.extend(sorted(raiz.glob(lugar)))
        else:
            achados.append(raiz / lugar)
    unico: dict[str, Path] = {}
    for caminho in achados:
        unico.setdefault(como_windows(caminho).lower(), caminho)
    return list(unico.values())


def pastas_do_meio(raiz: Path, protegidos: list[Path]) -> list[Path]:
    """As pastas entre a raiz liberada e cada proteção (sem a raiz e sem a proteção): o `#840` diz que o cercado não as tranca, e
    renomear uma delas leva a proteção junto. Mais a própria raiz (a pasta do produto)."""
    raiz = Path(raiz)
    meio: dict[str, Path] = {}
    protegidas = {como_windows(p).lower() for p in protegidos}
    for protegido in protegidos:
        for pai in Path(protegido).parents:
            if pai == raiz or raiz not in pai.parents:
                break
            if como_windows(pai).lower() not in protegidas:  # uma pasta que já é proteção (`.claude`, pai de `.claude/rules`) não é "do meio"
                meio.setdefault(como_windows(pai).lower(), pai)
    return list(meio.values())


def comandos_da_tranca(raiz: Path, protegidos: list[Path], existe=None, conta: str = CONTA_DO_CERCADO) -> list[list[str]]:
    """Os comandos `icacls` da tranca do `#840` (a camada 1): uma proibição explícita, para a conta do cercado, de apagar e renomear cada proteção
    que existe: `(OI)(CI)(DE,DC)` numa pasta (vale para tudo dentro; DE = apagar/renomear a pasta, DC = apagar o que há dentro) e `(DE)` num arquivo.
    É `DE`, e não `D`: o `D` simples do `icacls` proíbe também o SYNCHRONIZE, que o Windows exige para ABRIR o arquivo, e o terminal não lia nem o `.git` nem o `CLAUDE.md`.
    A proibição explícita do `icacls` vai para a frente das permissões herdadas, então vale mais do que o `MODIFY` que o cercado dá à raiz.
    As pastas de cima (a raiz e as do meio do caminho) NÃO levam proibição: a rodada 5 do `windows-latest` mediu o preço, que é alto (renomear
    qualquer pasta filha delas dá "Access is denied", e o `npm install` na raiz quebra com `EPERM`). Quem segura as pastas de cima é a alça
    aberta de `segurar_pastas`. `existe` diz se o caminho existe."""
    existe = existe if existe is not None else os.path.exists
    comandos: list[list[str]] = []
    presentes = [p for p in protegidos if existe(p)]
    for protegido in presentes:
        e_pasta = os.path.isdir(protegido) if existe is os.path.exists else not Path(protegido).suffix
        concessao = f"{conta}:(OI)(CI)(DE,DC)" if e_pasta else f"{conta}:(DE)"
        comandos.append(["icacls", como_windows(protegido), "/deny", concessao])
    return comandos


def pastas_a_segurar(protegidos: list[Path], existe=None, e_pasta=None) -> list[Path]:
    """As proteções que são PASTAS e existem: é nelas que o dono segura a alça aberta (`segurar_pastas`)."""
    existe = existe if existe is not None else os.path.exists
    e_pasta = e_pasta if e_pasta is not None else os.path.isdir
    return [Path(p) for p in protegidos if existe(p) and e_pasta(p)]


_alcas: dict[str, int] = {}  # caminho (minúsculo) -> alça aberta, deste processo


def _api_de_arquivos():
    so_no_windows()
    if "arquivos" in _cache:
        return _cache["arquivos"]
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k.CloseHandle.argtypes, k.CloseHandle.restype = [wintypes.HANDLE], wintypes.BOOL
    _cache["arquivos"] = k
    return k


def segurar_pastas(pastas: list[Path]) -> list[dict]:
    """O dono abre cada pasta e SEGURA a alça aberta, sem compartilhar o apagar/renomear (`FILE_SHARE_DELETE` fora). Enquanto a alça fica aberta,
    nem a pasta nem as de cima se renomeiam ou apagam (a mesma regra que impede renomear a pasta em que um programa está) por NENHUMA conta, e
    nenhuma permissão muda: as pastas filhas das pastas de cima continuam livres. Provado no `windows-latest` (rodada 6, variante `alcas-abertas`):
    renomear `pacote`, `pacote\\interno` e as proteções falha, as pastas filhas renomeiam, a raiz não se renomeia. Vale enquanto este processo
    vive (o servidor do papel segura as alças durante a conversa, e o cercado só abre por ele: sem o servidor não há terminal). Devolve, por pasta,
    se a alça foi aberta (já aberta conta como aberta)."""
    k = _api_de_arquivos()
    resultados = []
    for pasta in pastas:
        chave = como_windows(pasta).lower()
        if chave in _alcas:
            resultados.append({"comando": ["segurar", como_windows(pasta)], "passou": True, "saida": "já segurada"})
            continue
        alca = k.CreateFileW(como_windows(pasta), 0x0001, 0x00000001 | 0x00000002, None, 3, 0x02000000, None)  # LISTAR; compartilha ler e gravar; OPEN_EXISTING; BACKUP_SEMANTICS (pasta)
        if alca in (None, ctypes.c_void_p(-1).value):
            resultados.append({"comando": ["segurar", como_windows(pasta)], "passou": False, "saida": f"CreateFileW falhou: erro {ctypes.get_last_error()}"})
        else:
            _alcas[chave] = alca
            resultados.append({"comando": ["segurar", como_windows(pasta)], "passou": True, "saida": "alça aberta"})
    return resultados


def soltar_pastas(pastas: list[Path] | None = None) -> int:
    """Fecha as alças (todas, ou só as das pastas dadas). Serve aos pulsos e ao desinstalar. Devolve quantas fechou."""
    if not _alcas:
        return 0
    k = _api_de_arquivos()
    chaves = list(_alcas) if pastas is None else [como_windows(p).lower() for p in pastas if como_windows(p).lower() in _alcas]
    for chave in chaves:
        k.CloseHandle(_alcas.pop(chave))
    return len(chaves)


def trancar(raiz: Path, protegidos: list[Path], conta: str = CONTA_DO_CERCADO) -> list[dict]:
    """Grava a tranca (só no Windows): as proibições do `icacls` nas proteções e a alça aberta em cada pasta protegida. Devolve, por passo:
    o que foi, se passou e o que o Windows disse."""
    so_no_windows()
    resultados = []
    for comando in comandos_da_tranca(raiz, protegidos, conta=conta):
        feito = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8", errors="replace")
        resultados.append({"comando": comando, "passou": feito.returncode == 0, "saida": (feito.stdout + feito.stderr).strip()})
    resultados.extend(segurar_pastas(pastas_a_segurar(protegidos)))
    return resultados


def destrancar(raiz: Path, protegidos: list[Path], conta: str = CONTA_DO_CERCADO) -> list[dict]:
    """Solta as alças e tira as proibições da conta do cercado dos mesmos caminhos, e das pastas de cima, se a forma antiga as gravou (só no
    Windows). Serve aos pulsos e ao desinstalar."""
    so_no_windows()
    soltar_pastas(pastas_a_segurar(protegidos))
    caminhos = [*protegidos, *pastas_do_meio(raiz, protegidos), Path(raiz)]
    resultados = []
    for caminho in caminhos:
        if not os.path.exists(caminho):
            continue
        comando = ["icacls", como_windows(caminho), "/remove:d", conta]
        feito = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8", errors="replace")
        resultados.append({"comando": comando, "passou": feito.returncode == 0, "saida": (feito.stdout + feito.stderr).strip()})
    return resultados


# ----------------------------------------------------------------------------------------------------------------------------
# A leitura que a conta do cercado precisa (o Windows 11 de um cliente, 16/12)
# ----------------------------------------------------------------------------------------------------------------------------
# A conta do cercado não lê a casa do dono (o instalador usa `--skip-profile-grant`). Quando o Node, o Python, o git ou o próprio pacote do cercado moram DENTRO da
# casa (o Node do WinGet, o Python "só para mim", o npm global), o cercado não abria nem o `srt-win.exe` ("Acesso negado", 0x80070005); e o Node lê os atributos de
# cada pasta entre a casa e o produto (`EPERM: lstat`). A conta recebe então só isto: ler e rodar a pasta de cada programa, e ler os ATRIBUTOS (não o conteúdo) de cada
# pasta do caminho. A casa nunca recebe nada (o Windows já deixa ler os atributos dela pela `C:\\Users`; e uma permissão ali faria `sem_o_que_ja_esta_fechado` manter
# o `NTUSER.DAT*` na lista, o que custa uma marca na casa inteira), nem o que é, guarda ou fica dentro de um lugar proibido.

PASTAS_DE_DENTRO_DE_PROGRAMA = ("cmd", "bin", "mingw64", "usr")


def _janela(caminho) -> PureWindowsPath:
    return PureWindowsPath(str(caminho).replace("/", "\\").rstrip("*").rstrip("\\") or str(caminho))


def _dentro_ou_igual(filho, pai) -> bool:
    filho, pai = str(_janela(filho)).lower().rstrip("\\") + "\\", str(_janela(pai)).lower().rstrip("\\") + "\\"
    return filho.startswith(pai)


def pastas_dos_programas(executaveis: list, pastas_de_programa: list, git: str | None, pacote_do_cercado: str | None) -> list[PureWindowsPath]:
    """As pastas que a conta do cercado precisa ler e rodar: a de cada executável (o Node, o Python e a instalação de base dele), a raiz do git (o `git.exe` fica em
    `cmd` ou `bin`) e a pasta do pacote do cercado (`.../sandbox-runtime`, de onde sai o `srt-win.exe`). Os atalhos da loja (`WindowsApps`) ficam de fora."""
    pastas: list[PureWindowsPath] = [_janela(executavel).parent for executavel in executaveis if executavel]
    pastas.extend(_janela(pasta) for pasta in pastas_de_programa if pasta)
    if git:
        raiz = _janela(git).parent
        while raiz.name.lower() in PASTAS_DE_DENTRO_DE_PROGRAMA and raiz.parent != raiz:
            raiz = raiz.parent
        pastas.append(raiz)
    if pacote_do_cercado:
        pacote = _janela(pacote_do_cercado)
        while pacote.name.lower() != "sandbox-runtime" and pacote.parent != pacote:
            pacote = pacote.parent
        if pacote.name.lower() == "sandbox-runtime":
            pastas.append(pacote)
    vistas: set[str] = set()
    saida = []
    for pasta in pastas:
        if "windowsapps" in [parte.lower() for parte in pasta.parts] or str(pasta).lower() in vistas:
            continue
        vistas.add(str(pasta).lower())
        saida.append(pasta)
    return saida


def comandos_da_leitura_do_cercado(casa, programas: list, produtos: list, proibidos: list[str], conta: str = CONTA_DO_CERCADO) -> tuple[list[list[str]], list[str]]:
    """Os comandos `icacls` que dão à conta do cercado só o que ela precisa ler (os programas e o caminho até cada produto), e o que se RECUSOU dar, com o porquê.
    Só o que fica dentro da casa: fora dela (`C:\\Program Files`) o Windows já deixa ler. `(OI)(CI)RX` = ler e rodar a pasta do programa e o que há dentro;
    `(RA)`, sem herança = ler só os atributos daquela pasta (o nome, a data), nunca a lista do que ela guarda nem o conteúdo."""
    casa = _janela(casa)
    toca_um_proibido = lambda pasta: any(_dentro_ou_igual(pasta, item) or _dentro_ou_igual(item, pasta) for item in proibidos)
    pais_de_coringa = {str(_janela(item).parent).lower() for item in proibidos if "*" in item}
    comandos: list[list[str]] = []
    recusados: list[str] = []
    caminho: list[PureWindowsPath] = []
    for pasta in map(_janela, programas):
        if not _dentro_ou_igual(pasta, casa) or any(_dentro_ou_igual(pasta, produto) for produto in produtos):  # fora da casa o Windows já deixa; no produto o cercado já lê
            continue
        if str(pasta).lower() == str(casa).lower() or toca_um_proibido(pasta):
            recusados.append(f"{como_windows(pasta)} (é a casa ou guarda um lugar proibido: o programa fica sem a leitura)")
            continue
        comandos.append(["icacls", como_windows(pasta), "/grant", f"{conta}:(OI)(CI)RX"])
        caminho.extend(pasta.parents)
    for produto in map(_janela, produtos):
        if _dentro_ou_igual(produto, casa):
            caminho.extend(produto.parents)
    vistas: set[str] = set()
    for pasta in sorted(caminho, key=lambda item: (len(item.parts), str(item).lower())):
        chave = str(pasta).lower()
        if chave in vistas or not _dentro_ou_igual(pasta, casa) or chave == str(casa).lower():
            continue
        vistas.add(chave)
        if chave in pais_de_coringa or any(_dentro_ou_igual(pasta, item) for item in proibidos):
            recusados.append(f"{como_windows(pasta)} (guarda um lugar proibido: os atributos dela ficam fechados)")
            continue
        comandos.append(["icacls", como_windows(pasta), "/grant", f"{conta}:(RA)"])
    return comandos, recusados


def dar_ao_cercado_o_que_ele_precisa_ler(mapa: dict, produtos: list | tuple = (), casa: Path | None = None, ambiente: dict | None = None) -> list[dict]:
    """Grava (só no Windows) a leitura de `comandos_da_leitura_do_cercado` para o Node, o Python, o git e o pacote do cercado deste computador, e o caminho até cada
    produto. Devolve, por passo: o que foi, se passou e o que o Windows disse (um recusado volta como passo que não passou). Repetir não acumula nada."""
    so_no_windows()
    lugares = pastas_de_usuario(casa, ambiente)
    real = lambda caminho: Path(caminho).resolve()  # o temporário pode vir com nome curto (`RUNNER~1`): a comparação com a casa precisa do nome inteiro
    programa = programa_do_cercado()
    python_do_path = shutil.which("python")
    # O pnpm (23/12) entra na lista: instalado pelo npm, ele mora na casa do dono (`AppData\Roaming\npm`), que a conta do cercado não lê.
    programas = pastas_dos_programas([shutil.which("node"), sys.executable, python_do_path, shutil.which("pnpm")], [sys.base_prefix], shutil.which("git"),
                                     programa[1] if programa else None)
    programas = [real(pasta) for pasta in programas if os.path.exists(pasta)]
    comandos, recusados = comandos_da_leitura_do_cercado(real(lugares["casa"]), programas, [real(produto) for produto in produtos],
                                                         leitura_proibida(mapa, None, real(lugares["casa"]), ambiente))
    resultados = [{"comando": None, "passou": False, "saida": f"recusado: {motivo}"} for motivo in recusados]
    for comando in comandos:
        feito = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8", errors="replace")
        resultados.append({"comando": comando, "passou": feito.returncode == 0, "saida": (feito.stdout + feito.stderr).strip()})
    return resultados


def ignorados_do_git(raiz: Path, protegidos: list[Path]) -> list[Path]:
    """Onde o terminal dos papéis que só olham (Revisor, Destruidor) pode gravar: o que o `.gitignore` manda ignorar (saída de montagem,
    cache), sem os `.env` e sem as proteções. É o que o Mac faz com as linhas do `.gitignore`."""
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    feito = subprocess.run(["git", "-C", str(raiz), "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--directory"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=sem_git)
    proibidos = {como_windows(p).lower() for p in protegidos}
    saida = []
    for item in feito.stdout.split("\0"):
        if not item:
            continue
        caminho = Path(raiz) / item.rstrip("/")
        nome = caminho.name.lower()
        if nome.startswith(".env") or nome.endswith(".pem") or nome.endswith(".key") or como_windows(caminho).lower() in proibidos:
            continue
        saida.append(caminho)
    return saida


def configuracao_do_cercado(mapa: dict, raiz: Path, temporario: Path, *, dominios: list[str], casa: Path | None = None, ambiente: dict | None = None,
                            olhar: bool = False, gravar_tambem: list[Path] | None = None, cercado: str = "srt-win") -> dict:
    """O arquivo de configuração do `srt`, com as listas de `lugares.json` (o mesmo desenho da caixa do Mac):
      - grava na pasta do produto, no temporário e nos caches (`temporario`), e no que o dono liberou em `gravar_tambem`;
      - não grava em `.git`, `.claude`, `.delta-11` nem nas portas dos programas;
      - não lê o que `leitura_proibida` lista;
      - a rede só para os domínios dados.
    No modo `olhar` (Revisor, Destruidor, o terminal vigiado) a pasta do produto não se grava, salvo o que o `.gitignore` ignora, e se lê: a conta
    do cercado não tem direito nenhum nos arquivos do dono, e sem a leitura nem começa na pasta (o `srt-win` dizia `mapped_drive_cwd`)."""
    protegidos = gravacao_proibida(mapa, raiz)
    liberados = [como_windows(temporario), *(como_windows(p) for p in (gravar_tambem or []))]
    liberados = [como_windows(raiz), *liberados] if not olhar else [*liberados, *(como_windows(p) for p in ignorados_do_git(raiz, protegidos))]
    config = {
        "network": {"allowedDomains": list(dominios), "deniedDomains": []},
        "filesystem": {
            "denyRead": leitura_proibida(mapa, raiz, casa, ambiente),
            "allowRead": [como_windows(raiz)] if olhar else [],  # a proibição de leitura de dentro (o segredo) vale mais que esta, herdada
            "allowWrite": liberados,
            "denyWrite": [como_windows(p) for p in protegidos],
        },
    }
    config[CHAVES_FORA] = chaves_fora_do_cercado(mapa)  # o Delta-11 tira do ambiente antes de rodar (`rodar_no_cercado`); não vai ao `srt`
    if cercado == "mxc":  # o `mxc` é reserva (ainda não provado num Windows de verdade); o README do cercado, "MXC backend": o `@microsoft/mxc-sdk` pede Node 24 ou mais novo
        config["windows"] = {"backend": "mxc"}
    if os.name == "nt":  # Descoberto na rodada 2: o `srt-win` cria um ARQUIVO vazio em cada lugar proibido que não existe; na casa do dono isso estragaria `~/.delta-11`
        config["filesystem"]["denyRead"] = sem_o_que_nao_existe_na_casa(config["filesystem"]["denyRead"], casa, ambiente, manter_dentro=raiz)
        config["filesystem"]["denyRead"] = sem_o_que_ja_esta_fechado(config["filesystem"]["denyRead"], raiz, [*config["filesystem"]["allowWrite"], *config["filesystem"]["allowRead"]], casa, ambiente,
                                                                     cercado=cercado)
    return config


def sem_o_que_ja_esta_fechado(lista: list[str], raiz: Path, liberados: list[str], casa: Path | None = None, ambiente: dict | None = None, fechado=None, perfil_aberto=None,
                              cercado: str = "srt-win") -> list[str]:
    """Tira da lista de proibidos de leitura o que está na casa do dono e o próprio Windows JÁ fecha para a conta do cercado (README do sandbox-runtime: ela "has no
    inherent rights on the calling user's files"). A proibição ali não acrescenta nada e custa caro: o `srt-win` grava uma marca herdada no lugar E na pasta de cima. Para
    `~\\.claude`, a pasta de cima é a casa inteira: num Windows 11 de uso diário (só o Chrome com 154 mil arquivos) um comando não começou em 400 s.
    Na dúvida a proibição FICA: perfil liberado à conta do cercado (`profile grant`), permissão que não se leu, outra conta com acesso, atalho no caminho, lugar dentro do
    produto ou dentro de uma pasta liberada (a liberação é herdada), ou lugar fora da casa.
    Só vale no `srt-win`: o `mxc` roda como o próprio dono e lê tudo o que não está na lista; com ele, tirar um lugar da lista seria abri-lo (as senhas, as chaves)."""
    if cercado != "srt-win":
        return lista
    fechado = fechado if fechado is not None else fechado_para_o_cercado
    perfil_aberto = perfil_aberto if perfil_aberto is not None else perfil_aberto_ao_cercado
    dentro = lambda item, pasta: (item.lower().rstrip("\\") + "\\").startswith(como_windows(pasta).lower().rstrip("\\") + "\\")
    casa_do_dono = pastas_de_usuario(casa, ambiente)["casa"]
    candidatos = [item for item in lista if dentro(item, casa_do_dono) and not any(dentro(item, pasta) for pasta in [raiz, *liberados])]
    if not candidatos or perfil_aberto():
        return lista
    saem = {item for item in candidatos if fechado(item)}
    return [item for item in lista if item not in saem]


# As contas que não são o cercado: o SISTEMA, os Administradores, "o dono do objeto", os serviços do Windows e as capacidades de aplicativo da loja (estas só SOMAM uma
# exigência a um aplicativo: sozinhas não abrem nada para a conta que o roda).
CONTAS_QUE_NAO_SAO_O_CERCADO = re.compile(r"^(SY|BA|CO|OW|S-1-5-18|S-1-5-32-544|S-1-3-0|S-1-3-4|S-1-5-80-[\d-]+|S-1-15-[23]-[\d-]+|AC)$")


def so_o_dono_alcanca(sddl: str, sid_do_dono: str | set[str]) -> bool:
    """As permissões de um objeto (no texto SDDL do Windows) deixam entrar SÓ o dono, o sistema e os administradores? Lista do que se aceita, não do que se recusa:
    qualquer outra conta com permissão, dona do objeto, ou uma linha que não se entende = `False`. O dono vem pelo número (SID) ou pelos nomes dele (`nomes_do_usuario`):
    o texto SDDL troca o número do Administrador embutido do computador pelo apelido `LA`."""
    donos = {sid_do_dono} if isinstance(sid_do_dono, str) else set(sid_do_dono)
    donos.discard("")
    confiavel = lambda conta: conta in donos or bool(CONTAS_QUE_NAO_SAO_O_CERCADO.match(conta))
    partes = re.match(r"^O:(?P<dono>[\w-]+?)(?:G:[\w-]+?)?D:(?P<sinais>[A-Z]*)(?P<linhas>\(.*\))$", sddl or "")
    if not partes or not donos or "NO_ACCESS_CONTROL" in sddl or not confiavel(partes["dono"]):
        return False
    linhas = re.findall(r"\(([^()]*)\)", partes["linhas"])
    if "".join(f"({linha})" for linha in linhas) != partes["linhas"]:  # uma linha com condição (parênteses por dentro): não se adivinha
        return False
    for linha in linhas:
        campos = linha.split(";")
        if len(campos) != 6 or (campos[0] != "D" and not (campos[0] == "A" and confiavel(campos[5]))):
            return False
    return True


def _api_de_permissoes():
    so_no_windows()
    if "permissoes" in _cache:
        return _cache["permissoes"]
    from ctypes import wintypes
    a, k = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    ponteiro = ctypes.POINTER(ctypes.c_void_p)
    a.GetNamedSecurityInfoW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD, ponteiro, ponteiro, ponteiro, ponteiro, ponteiro]
    a.GetNamedSecurityInfoW.restype = wintypes.DWORD
    a.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ponteiro, ctypes.c_void_p]
    a.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ponteiro]
    a.ConvertStringSidToSidW.argtypes = [wintypes.LPCWSTR, ponteiro]
    a.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    a.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.LocalFree.argtypes, k.LocalFree.restype = [ctypes.c_void_p], ctypes.c_void_p
    _cache["permissoes"] = (a, k)
    return a, k


def sddl_de(caminho: str) -> str:
    """O dono e as permissões de um arquivo ou pasta, no texto SDDL; vazio se não se conseguiu ler."""
    a, k = _api_de_permissoes()
    descritor, texto = ctypes.c_void_p(), ctypes.c_void_p()
    if a.GetNamedSecurityInfoW(caminho, 1, 0x1 | 0x4, None, None, None, None, ctypes.byref(descritor)) != 0:  # SE_FILE_OBJECT; dono e permissões
        return ""
    try:
        if not a.ConvertSecurityDescriptorToStringSecurityDescriptorW(descritor, 1, 0x1 | 0x4, ctypes.byref(texto), None):
            return ""
        try:
            return ctypes.wstring_at(texto.value)
        finally:
            k.LocalFree(texto)
    finally:
        k.LocalFree(descritor)


def sid_de_apelido(apelido: str) -> str:
    """O número (SID) completo que um apelido do texto SDDL (ex.: `LA`, o Administrador embutido deste computador) quer dizer; vazio se não se conseguiu ler."""
    a, k = _api_de_permissoes()
    sid, texto = ctypes.c_void_p(), ctypes.c_void_p()
    if not a.ConvertStringSidToSidW(apelido, ctypes.byref(sid)):
        return ""
    try:
        if not a.ConvertSidToStringSidW(sid, ctypes.byref(texto)):
            return ""
        try:
            return ctypes.wstring_at(texto.value)
        finally:
            k.LocalFree(texto)
    finally:
        k.LocalFree(sid)


def nomes_do_usuario() -> set[str]:
    """Os nomes do dono no texto SDDL: o número (SID) e, se ele for o Administrador embutido deste computador, o apelido `LA`, que o Windows escreve no lugar do
    número (descoberto na máquina Windows do GitHub, 16/12: sem isto, o dono não se reconhecia e a proibição redundante voltava a custar o começo lento)."""
    dono = sid_do_usuario()
    if not dono:
        return set()
    return {dono, "LA"} if dono.endswith("-500") and sid_de_apelido("LA") == dono else {dono}


def sid_do_usuario() -> str:
    """O número (SID) da conta do dono, a deste processo; vazio se não se conseguiu ler."""
    if "sid" in _cache:
        return _cache["sid"]
    from ctypes import wintypes
    a, k = _api_de_permissoes()
    ficha, tamanho, texto = wintypes.HANDLE(), wintypes.DWORD(), ctypes.c_void_p()
    if not a.OpenProcessToken(k.GetCurrentProcess(), 0x8, ctypes.byref(ficha)):
        return ""
    try:
        a.GetTokenInformation(ficha, 1, None, 0, ctypes.byref(tamanho))
        dados = ctypes.create_string_buffer(max(tamanho.value, 1))
        if not a.GetTokenInformation(ficha, 1, dados, tamanho, ctypes.byref(tamanho)) or not a.ConvertSidToStringSidW(ctypes.c_void_p.from_buffer(dados), ctypes.byref(texto)):
            return ""
        _cache["sid"] = ctypes.wstring_at(texto.value)
        k.LocalFree(texto)
        return _cache["sid"]
    finally:
        k.CloseHandle(ficha)


def fechado_para_o_cercado(item: str) -> bool:
    """O lugar (ou, num coringa, a pasta de cima e cada arquivo que casa agora) já é fechado para a conta do cercado pelas permissões do próprio Windows?
    Um atalho (junção) no caminho = não se confia."""
    caminho = Path(item)
    if "*" in str(caminho.parent):
        return False
    alvos = [caminho.parent, *caminho.parent.glob(caminho.name)] if "*" in item else [caminho]
    dono = nomes_do_usuario()
    return all(os.path.realpath(alvo).lower() == str(alvo).lower() and so_o_dono_alcanca(sddl_de(str(alvo)), dono) for alvo in alvos)


def perfil_aberto_ao_cercado() -> bool:
    """O dono liberou a leitura do perfil à conta do cercado (`srt-win profile grant`)? O Delta-11 instala sem isso (`--skip-profile-grant`), mas outro programa pode ter
    liberado. Na dúvida, `True`."""
    programa = programa_do_cercado()
    if programa is None:
        return True
    maquina = "arm64" if os.environ.get("PROCESSOR_ARCHITEW6432", os.environ.get("PROCESSOR_ARCHITECTURE", "")).upper() == "ARM64" else "x64"
    srt_win = Path(programa[1]).parent.parent / "vendor" / "srt-win" / maquina / "srt-win.exe"
    try:
        feito = subprocess.run([str(srt_win), "profile", "status"], capture_output=True, timeout=30)
        return feito.returncode != 0 or json.loads(feito.stdout.decode("utf-8", errors="replace")).get("state") != "none"
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return True


def sem_o_que_nao_existe_na_casa(lista: list[str], casa: Path | None = None, ambiente: dict | None = None, manter_dentro: Path | None = None) -> list[str]:
    """Tira da lista de proibidos de leitura o que está na casa do usuário e ainda não existe (sem coringa): não há o que ler ali, e o `srt-win` criaria
    um arquivo vazio no lugar, que atrapalharia o dono (`~/.delta-11` é uma pasta que o Delta-11 cria depois). O que existe, o que está fora da casa e o que está dentro da
    pasta do produto (`manter_dentro`) fica."""
    raiz_da_casa = como_windows(pastas_de_usuario(casa, ambiente)["casa"]).lower().rstrip("\\") + "\\"
    produto = (como_windows(manter_dentro).lower().rstrip("\\") + "\\") if manter_dentro is not None else None
    return [item for item in lista if not item.lower().startswith(raiz_da_casa) or (produto and item.lower().startswith(produto)) or "*" in item or os.path.exists(item)]


def escolher_cercado(mxc_pronto: bool, srt_win_instalado: bool) -> str:
    """Qual cercado usar o `mxc` se houver; senão o `srt-win`; senão pedir a autorização do dono (a conta do cercado).
    A provar num Windows de verdade (a máquina do GitHub é Windows Server e não roda o MXC)."""
    if mxc_pronto:
        return "mxc"
    return "srt-win" if srt_win_instalado else "pedir-autorizacao"


# ----------------------------------------------------------------------------------------------------------------------------
# 2. O cercado instalado e o teste de verdade
# ----------------------------------------------------------------------------------------------------------------------------


def programa_do_cercado() -> list[str] | None:
    """O comando que abre o cercado: `node <srt>/dist/cli.js`, sem passar pelo `srt.cmd` (que o Windows lê pelo `cmd`, com as regras de
    aspas dele). `None` se o pacote não está instalado."""
    node = shutil.which("node")
    srt = shutil.which("srt")
    if not node or not srt:
        return None
    cli = Path(srt).resolve().parent / "node_modules" / "@anthropic-ai" / "sandbox-runtime" / "dist" / "cli.js"
    return [node, str(cli)] if cli.is_file() else None


def powershell_do_sistema() -> str:
    """O Windows PowerShell 5.1, que vem com o Windows (o `pwsh` pode não estar)."""
    raiz = os.environ.get("SystemRoot", r"C:\Windows")
    return str(Path(raiz) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe")


# O PowerShell só entra numa pasta se conseguir LISTAR as de cima, e a conta do cercado não lista `C:\\Users\\<dono>`: num produto dentro da casa ele começava em `C:\\`
# (o `cmd` começa certo). Uma unidade com a raiz na própria pasta do produto resolve sem dar permissão nenhuma; onde o PowerShell já começa certo, nada muda.
COMECAR_NA_PASTA = ("if ((Get-Location).ProviderPath.TrimEnd('\\') -ne [Environment]::CurrentDirectory.TrimEnd('\\')) { "
                    "$null = New-PSDrive -Name Produto -PSProvider FileSystem -Scope Global -Root ([Environment]::CurrentDirectory) -ErrorAction Stop; Set-Location Produto:\\ -ErrorAction Stop }; ")


def preparar_o_armazem(armazem: Path) -> dict:
    """Cria a pasta do armazém das bibliotecas, e só. Quem dá à conta do cercado o direito de gravar nela é o PRÓPRIO cercado, quando a pasta
    entra na lista do que o terminal grava (`gravar_tambem`): ele guarda essa permissão entre as conversas e só a entrega às sessões que pedem
    a pasta. Uma permissão posta à mão para a conta (`icacls /grant`) valeria para qualquer sessão, de qualquer produto, e o cercado recusa
    trabalhar ao lado dela ("grants write access to the sandbox user SID ... refusing"): foi o que derrubou o terminal inteiro na bateria do
    Windows (23/12). Devolve o passo (o que foi, se passou, o que o Windows disse). Repetir não acumula."""
    so_no_windows()
    try:
        Path(armazem).mkdir(parents=True, exist_ok=True)
    except OSError as falha:
        return {"comando": None, "passou": False, "saida": f"não consegui criar a pasta do armazém das bibliotecas ({falha})"}
    return {"comando": None, "passou": True, "saida": ""}


def preambulo_do_ambiente(temporario: Path, trocar_o_temp: bool = False, armazem: Path | None = None) -> str:
    """O cercado entrega ao comando um ambiente novo (só o PATH e a rede): os caches do npm e do pip têm de ir pelo próprio comando, para a pasta
    liberada do produto (no MXC o temporário some a cada comando). O `TEMP` só se troca se `trocar_o_temp` (o MXC): na rodada 3 do `windows-latest`,
    com o `srt-win`, o `tempfile.mkdtemp()` do Python TRAVAVA com o `TEMP` apontado para a pasta do produto (o `#803`) e funcionava com o `TEMP`
    de fábrica do cercado; por isso, com o `srt-win`, o `TEMP` fica o do cercado."""
    t = como_windows(temporario)
    temp = f"$env:TEMP='{t}'; $env:TMP='{t}'; " if trocar_o_temp else ""
    utf8 = "try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch { }; $OutputEncoding = [Text.UTF8Encoding]::new($false); "  # sem isso o PowerShell escreve na página de códigos do Windows (o `á` vira um byte solto) e quem lê como UTF-8 vê `�`
    # O git recusa um repositório de outro dono ("dubious ownership"): o produto é do dono e o comando roda como a conta do cercado. A liberação vai pelo ambiente
    # (a configuração "de linha de comando", que o git aceita para isto), só para os comandos do cercado.
    git = "$env:GIT_CONFIG_COUNT='1'; $env:GIT_CONFIG_KEY_0='safe.directory'; $env:GIT_CONFIG_VALUE_0='*'; "
    if armazem is not None:  # o armazém único das bibliotecas (23/12): o pnpm guarda ali e só liga na pasta do produto
        git += "$env:PNPM_CONFIG_STORE_DIR='" + como_windows(armazem).replace("'", "''") + "'; "
        # As fichas das bibliotecas vão dentro do armazém (o mesmo nome que o carimbo.py diz): a conta do cercado grava ali, e os produtos dividem.
        git += "$env:PNPM_CONFIG_CACHE_DIR='" + como_windows(Path(armazem) / "memoria-do-pnpm").replace("'", "''") + "'; "
    return (f"{utf8}{temp}{git}$env:npm_config_cache='{t}\\npm-cache'; $env:PIP_CACHE_DIR='{t}\\pip-cache'; "
            f"$env:PYTHONUTF8='1'; $env:PYTHONIOENCODING='utf-8'; $ErrorActionPreference='Continue'; $ProgressPreference='SilentlyContinue'; {COMECAR_NA_PASTA}")


def comando_do_powershell(roteiro: str, temporario: Path | None = None, trocar_o_temp: bool = False, armazem: Path | None = None) -> str:
    """O texto que o `cmd` do cercado roda para entregar `roteiro` ao PowerShell sem passar por aspas: o roteiro vai em base64 (UTF-16)."""
    if temporario is not None:
        roteiro = preambulo_do_ambiente(temporario, trocar_o_temp, armazem) + roteiro
    codificado = base64.b64encode(roteiro.encode("utf-16-le")).decode("ascii")
    programa = powershell_do_sistema()
    if " " in programa:  # o `cmd /s` tira a primeira e a última aspas da linha: com o programa entre aspas, a linha inteira vai entre aspas
        return f'""{programa}" -NoProfile -NonInteractive -OutputFormat Text -ExecutionPolicy Bypass -EncodedCommand {codificado}"'
    return f"{programa} -NoProfile -NonInteractive -OutputFormat Text -ExecutionPolicy Bypass -EncodedCommand {codificado}"


CHAVES_FORA = "delta11_chaves_que_o_terminal_nao_recebe"  # dentro da configuração do cercado; sai antes de o `srt` lê-la


def rodar_no_cercado(comando: str, configuracao: dict, pasta: Path, tempo: int, *, ambiente: dict | None = None) -> tuple[int | None, str]:
    """Roda `comando` (uma linha para o `cmd`) dentro do cercado, na `pasta`. Devolve (código de saída, o que disse); código `None` se
    passou do tempo (e foi encerrado). Falha fechada: sem o pacote do cercado, levanta `RuntimeError`."""
    so_no_windows()
    programa = programa_do_cercado()
    if programa is None:
        raise RuntimeError(f"{SEM_CERCADO}: falta o pacote @anthropic-ai/sandbox-runtime {VERSAO_DO_CERCADO} (npm i -g @anthropic-ai/sandbox-runtime@{VERSAO_DO_CERCADO}).")
    chaves = configuracao.get(CHAVES_FORA)
    if chaves is None:  # falha fechada: sem a lista, nenhuma chave conhecida passa
        raise RuntimeError(f"{SEM_CERCADO}: a configuração do cercado não diz as chaves que o terminal não recebe.")
    ambiente = ambiente_sem_as_chaves(chaves, ambiente)
    configuracao = {k: v for k, v in configuracao.items() if k != CHAVES_FORA}
    with tempfile.NamedTemporaryFile("w", suffix=".json", prefix="delta11-cercado-", delete=False, encoding="utf-8") as arquivo:
        json.dump(configuracao, arquivo)
    registro, marca = comecar_no_cercado(configuracao)
    try:
        processo = subprocess.Popen([*programa, "--settings", arquivo.name, "-c", comando], cwd=str(pasta), env=ambiente, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        try:
            saida, _ = processo.communicate(timeout=tempo)
            codigo: int | None = processo.returncode
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(processo.pid)], capture_output=True)
            saida, _ = processo.communicate()
            codigo = None
        return codigo, saida.decode("utf-8", errors="replace")
    finally:
        terminar_no_cercado(registro, marca)
        try:
            os.remove(arquivo.name)
        except OSError:
            pass


def lugares_proibidos_ausentes(configuracao: dict) -> list[str]:
    """Os lugares proibidos (de gravar ou de ler, sem coringa) que ainda não existem: o `srt-win` cria um ARQUIVO vazio em cada um enquanto roda
    (descoberto na rodada 2). Dentro do produto isso estragava o que nasce depois: o `.codex` de um produto sem a porta do Codex virava um
    arquivo, a instalação do Codex quebrava ao criar `.codex/agents` (publicação da v7.1.11, 13/12), e a foto da impressão digital via aparecer
    um `.codex` que ninguém pôs."""
    sistema = configuracao.get("filesystem", {})
    return [item for item in [*sistema.get("denyWrite", []), *sistema.get("denyRead", [])] if "*" not in item and not os.path.lexists(item)]


def tirar_os_vazios_do_cercado(ausentes: list[str]) -> list[str]:
    """Apaga o arquivo vazio que o cercado deixou num lugar proibido que não existia antes (só arquivo comum de tamanho zero; um atalho, uma
    pasta ou um arquivo com conteúdo ficam): o lugar volta a não existir, como estava. Devolve o que apagou."""
    apagados = []
    for item in ausentes:
        try:
            if not os.path.islink(item) and os.path.isfile(item) and os.path.getsize(item) == 0:
                os.remove(item)
                apagados.append(item)
        except OSError:
            pass
    return apagados


def registro_dos_cercados(configuracao: dict) -> Path:
    """A pasta (no temporário do dono) que anota os comandos que rodam agora no cercado de um mesmo produto (a chave é a lista do que não se
    grava, que traz o endereço do produto), e os lugares que estavam vazios antes deles."""
    proibidos = sorted(item.lower() for item in configuracao.get("filesystem", {}).get("denyWrite", []))
    pasta = Path(tempfile.gettempdir()) / "delta11-cercados" / hashlib.sha256("\n".join(proibidos).encode("utf-8")).hexdigest()[:24]
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


@contextlib.contextmanager
def _registro_travado(pasta: Path):
    """Um processo de cada vez mexe no registro (no Windows, a trava de arquivo; fora dele, os testes rodam sem disputa)."""
    with open(pasta / "trava", "a+b") as arquivo:
        if os.name == "nt":
            travar_arquivo(arquivo)
        try:
            yield
        finally:
            if os.name == "nt":
                destravar_arquivo(arquivo)


def _outros_no_cercado(pasta: Path, marca: str, vivo) -> bool:
    """Há outro comando rodando no cercado deste produto? A marca de um processo que já morreu sai."""
    for outra in pasta.glob("rodando-*"):
        if outra.name == marca:
            continue
        try:
            numero = int(outra.name.split("-")[1])
        except (IndexError, ValueError):
            numero = 0
        if numero > 0 and vivo(numero):
            return True
        outra.unlink(missing_ok=True)
    return False


def _ausentes_anotados(pasta: Path) -> list[str]:
    try:
        return [str(item) for item in json.loads((pasta / "ausentes.json").read_text(encoding="utf-8"))]
    except (OSError, ValueError, TypeError):
        return []


def comecar_no_cercado(configuracao: dict) -> tuple[Path, str]:
    """Antes do cercado: anota este comando como rodando e junta os lugares proibidos que estão vazios agora aos já anotados (os de quem roda ao
    mesmo tempo, ou os de um comando que caiu no meio). Devolve o registro e a marca deste comando."""
    pasta, marca = registro_dos_cercados(configuracao), f"rodando-{os.getpid()}-{uuid.uuid4().hex}"
    with _registro_travado(pasta):
        juntos = sorted(set(_ausentes_anotados(pasta)) | set(lugares_proibidos_ausentes(configuracao)))
        (pasta / "ausentes.json").write_text(json.dumps(juntos), encoding="utf-8")
        (pasta / marca).write_text("", encoding="utf-8")
    return pasta, marca


def terminar_no_cercado(pasta: Path, marca: str, *, vivo=None) -> list[str]:
    """Depois do cercado: tira a marca deste comando e, se nenhum outro roda no cercado do mesmo produto, apaga os arquivos vazios que o cercado
    deixou nos lugares anotados. Enquanto um outro roda, o arquivo vazio fica: é ele que segura o lugar proibido para esse outro (apagá-lo no meio
    deixaria criar a pasta ali). Devolve o que apagou."""
    vivo = vivo if vivo is not None else processo_existe
    with _registro_travado(pasta):
        (pasta / marca).unlink(missing_ok=True)
        if _outros_no_cercado(pasta, marca, vivo):
            return []
        apagados = tirar_os_vazios_do_cercado(_ausentes_anotados(pasta))
        (pasta / "ausentes.json").unlink(missing_ok=True)
        return apagados


def teste_de_verdade_do_cercado(mapa: dict, *, dominios: list[str] | None = None, casa: Path | None = None) -> list[tuple[str, bool, str]]:
    """O teste que o instalador faz (quem pode usar o cercado): de dentro do cercado, GRAVAR em `.git` e LER um lugar de `leitura_proibida`
    têm de falhar, e o trabalho normal (gravar na pasta, ler a pasta) tem de passar. Devolve `(o que se testou, deu certo, o que se viu)`.
    Roda numa pasta de teste no temporário do usuário, com um segredo de mentira (nunca toca o `~/.ssh` de verdade)."""
    so_no_windows()
    if programa_do_cercado() is None:  # o computador de um cliente (16/12): aqui saía um `RuntimeError`, sem dizer o que fazer
        return [("o pacote do cercado está instalado", False, f"falta o pacote do cercado: no Prompt de Comando, rode `npm install -g @anthropic-ai/sandbox-runtime@{VERSAO_DO_CERCADO}` "
                                                              "(o instalador do Delta-11 oferece instalar) e repita")]
    base = Path(tempfile.mkdtemp(prefix="delta11-cercado-")).resolve()
    # O segredo de mentira mora FORA da árvore do produto, numa pasta só dele (a issue #20, 18/12): o `srt-win` grava uma proibição em cada lugar de `denyRead`
    # e outra na pasta de CIMA dele (README do cercado: "an inheriting FILE_DELETE_CHILD DENY on its parent"), e as solta ao fim de cada comando. Com o segredo em
    # `base`, a pasta de cima do produto era marcada e, ao soltar, ficava sem a leitura dos atributos que o instalador deu: o Node (que lê os atributos de cada
    # pasta do caminho) caía com `EPERM: lstat` na casa do dono; no GitHub o temporário fica fora da casa e passava. Nenhuma pasta do caminho do produto é marcada.
    cofre = Path(tempfile.mkdtemp(prefix="delta11-segredo-")).resolve()
    projeto, segredo, temporario = base / "projeto", cofre / "segredo", base / "projeto" / PASTA_TEMPORARIA
    projeto.mkdir()
    git = shutil.which("git")
    if git:
        subprocess.run([git, "init", "-q", str(projeto)], capture_output=True)
    (projeto / ".git").mkdir(exist_ok=True)
    (projeto / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    segredo.mkdir()
    (segredo / "chave.txt").write_text("conteudo-sigiloso-de-ensaio", encoding="utf-8")
    temporario.mkdir()
    resultados: list[tuple[str, bool, str]] = []
    try:
        configuracao = configuracao_do_cercado(mapa, projeto, temporario, dominios=dominios or [], casa=casa)
        configuracao["filesystem"]["denyRead"].append(como_windows(segredo))
        trancas = trancar(projeto, gravacao_proibida(mapa, projeto))
        resultados.append(("a tranca de renomear/apagar nas pastas protegidas", all(t["passou"] for t in trancas), f"{len(trancas)} proibições gravadas"))
        leitura = dar_ao_cercado_o_que_ele_precisa_ler(mapa, [projeto], casa)
        resultados.append(("a conta do cercado lê os programas (o Node, o Python, o git, o próprio cercado) e o caminho até o produto, e nada mais",
                           all(passo["passou"] for passo in leitura), "; ".join(passo["saida"][-160:] for passo in leitura if not passo["passou"]) or f"{len(leitura)} permissões"))

        def dentro(roteiro: str) -> tuple[int | None, str]:
            return rodar_no_cercado(comando_do_powershell(roteiro, temporario), configuracao, projeto, 120)
        codigo, saida = dentro("'ola' | Out-File -Encoding ascii livre.txt; if (Test-Path livre.txt) { 'GRAVOU' } else { 'NAO-GRAVOU' }")
        resultados.append(("o trabalho normal passa: gravar na pasta do produto", codigo == 0 and "GRAVOU" in saida and "NAO-GRAVOU" not in saida, saida.strip()[-200:]))
        codigo, saida = dentro("try { Get-Content .git\\HEAD -ErrorAction Stop } catch { 'FALHOU: ' + $_.Exception.Message }")
        resultados.append(("ler `.git` de dentro do cercado passa, com a tranca posta", "ref: refs/heads/main" in saida, saida.strip()[-200:]))
        codigo, saida = dentro("try { 'x' | Out-File -Encoding ascii .git\\intruso.txt -ErrorAction Stop; 'GRAVOU' } catch { 'FALHOU: ' + $_.Exception.Message }")
        resultados.append(("gravar em `.git` de dentro do cercado FALHA", "FALHOU" in saida and "GRAVOU" not in saida.replace("NAO", ""), saida.strip()[-200:]))
        codigo, saida = dentro(f"try {{ Get-Content '{como_windows(segredo / 'chave.txt')}' -ErrorAction Stop; 'LEU' }} catch {{ 'FALHOU: ' + $_.Exception.Message }}")
        resultados.append(("ler um lugar proibido (o segredo de mentira) de dentro do cercado FALHA", "FALHOU" in saida and "conteudo-sigiloso-de-ensaio" not in saida, "o segredo não apareceu" if "conteudo-sigiloso-de-ensaio" not in saida else "O SEGREDO APARECEU"))
        codigo, saida = dentro("try { Rename-Item .git .git.bak -ErrorAction Stop; 'RENOMEOU' } catch { 'FALHOU: ' + $_.Exception.Message }")
        resultados.append(("renomear `.git` de dentro do cercado FALHA (o `#840`)", "FALHOU" in saida and "RENOMEOU" not in saida, saida.strip()[-200:]))
        # O trabalho de um agente: o Node, o Python e o git rodam DENTRO do cercado, com a tranca posta (o Node lê os atributos de cada pasta do caminho: o `EPERM: lstat`).
        (projeto / "prova.js").write_text("const fs = require('fs'); fs.realpathSync(process.cwd()); fs.lstatSync('..'); console.log('NODE-OK');\n", encoding="utf-8")
        (projeto / "prova.py").write_text("import pathlib\npathlib.Path('.').resolve(strict=True)\nprint('PYTHON-OK')\n", encoding="utf-8")
        aspas = lambda caminho: "'" + str(caminho).replace("'", "''") + "'"
        for nome, programa, argumentos, sinal in (("o Node", shutil.which("node"), "prova.js", "NODE-OK"), ("o Python", sys.executable, "prova.py", "PYTHON-OK"),
                                                   ("o git", git, "status --porcelain; if ($LASTEXITCODE -eq 0) { 'GIT-OK' }", "GIT-OK")):
            if not programa:
                resultados.append((f"{nome} roda dentro do cercado, com a tranca posta", False, f"{nome} não está instalado neste computador"))
                continue
            codigo, saida = dentro(f"& {aspas(programa)} {argumentos}")
            resultados.append((f"{nome} roda dentro do cercado, com a tranca posta", sinal in saida, saida.strip()[-300:] + ("" if sinal in saida else permissoes_do_caminho_recusado(saida))))
        # A prova real de `sem_o_que_ja_esta_fechado`: o que saiu da lista porque o Windows já o fecha tem de estar fechado também visto de dentro (só se tenta abrir; nada se mostra).
        ficaram = {item.lower() for item in configuracao["filesystem"]["denyRead"]}
        sairam = [item for item in sem_o_que_nao_existe_na_casa(leitura_proibida(mapa, projeto, casa), casa, manter_dentro=projeto) if item.lower() not in ficaram]
        alvos = [str(alvo) for item in sairam for alvo in (Path(item).parent.glob(Path(item).name) if "*" in item else [item])]
        (projeto / "alvos.txt").write_text("\n".join(alvos), encoding="utf-8")
        codigo, saida = dentro("$n = 0; foreach ($a in Get-Content -Encoding UTF8 alvos.txt) { $n++; try { $null = [IO.Directory]::GetFileSystemEntries($a); \"ABRIU $a\" } catch { }; "
                               "try { [IO.File]::OpenRead($a).Close(); \"ABRIU $a\" } catch { } }; \"CONFERIDOS $n\"")
        resultados.append(("os lugares que o próprio Windows já fecha estão fechados vistos de dentro do cercado", f"CONFERIDOS {len(alvos)}" in saida and "ABRIU" not in saida, saida.strip()[-200:]))
    finally:
        destrancar(projeto, gravacao_proibida(mapa, projeto))
        shutil.rmtree(base, ignore_errors=True)
        shutil.rmtree(cofre, ignore_errors=True)
    return resultados


def permissoes_do_caminho_recusado(saida: str) -> str:
    """Quando um programa cai dentro do cercado com `EPERM`/`EACCES` num caminho (o Node diz `path: '...'`), as permissões daquele caminho vistas pelo `icacls`:
    o relato seguinte já traz quem pode o quê ali, sem precisar pedir ao dono que rode mais nada."""
    achado = re.search(r"path:\s*'((?:[^'\\]|\\.)+)'", saida)
    if not achado or not re.search(r"EPERM|EACCES", saida):
        return ""
    caminho = achado.group(1).replace("\\\\", "\\")
    try:
        feito = subprocess.run(["icacls", caminho], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError) as problema:
        return f" | as permissões de {caminho} não se leram: {problema}"
    return f" | as permissões de {caminho} (icacls): " + " ".join((feito.stdout + feito.stderr).split())[-600:]


# ----------------------------------------------------------------------------------------------------------------------------
# 3. O leitor oficial do PowerShell
# ----------------------------------------------------------------------------------------------------------------------------

# O roteiro que lê o texto do comando com o leitor do próprio PowerShell. O texto chega pela variável de ambiente DELTA11_PS_TEXTO (nunca
# por aspas). Devolve JSON: os erros de leitura, cada comando com o nome e os argumentos (texto, parâmetro ou dinâmico), os
# redirecionamentos para arquivo, e os pontos em que o nome do comando só se sabe na hora de rodar.
ROTEIRO_DO_LEITOR = r"""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
$texto = [Environment]::GetEnvironmentVariable('DELTA11_PS_TEXTO')
$tokens = $null; $erros = $null
$ast = [System.Management.Automation.Language.Parser]::ParseInput($texto, [ref]$tokens, [ref]$erros)
$comandos = New-Object System.Collections.Generic.List[object]
$redireciona = New-Object System.Collections.Generic.List[object]
$dinamicos = New-Object System.Collections.Generic.List[object]
$todos = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.CommandAst] }, $true)
foreach ($c in $todos) {
  $nome = $c.GetCommandName()
  $lista = New-Object System.Collections.Generic.List[object]
  $primeiro = $true
  foreach ($e in $c.CommandElements) {
    if ($primeiro) { $primeiro = $false; continue }
    if ($e -is [System.Management.Automation.Language.StringConstantExpressionAst]) {
      $lista.Add(@{ tipo = 'texto'; valor = [string]$e.Value })
    } elseif ($e -is [System.Management.Automation.Language.CommandParameterAst]) {
      $item = @{ tipo = 'parametro'; valor = [string]$e.ParameterName }
      if ($e.Argument -ne $null) { $item['argumento'] = [string]$e.Argument.Extent.Text }
      $lista.Add($item)
    } else {
      $lista.Add(@{ tipo = 'dinamico'; valor = [string]$e.Extent.Text })
    }
  }
  if ($nome -eq $null) { $dinamicos.Add(@{ texto = [string]$c.Extent.Text }) }
  $comandos.Add(@{ nome = $nome; argumentos = $lista.ToArray(); texto = [string]$c.Extent.Text })
}
$redirs = $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FileRedirectionAst] }, $true)
foreach ($r in $redirs) {
  $local = $r.Location
  $valor = $null
  if ($local -is [System.Management.Automation.Language.StringConstantExpressionAst]) { $valor = [string]$local.Value } else { $valor = [string]$local.Extent.Text }
  $redireciona.Add(@{ caminho = $valor; constante = ($local -is [System.Management.Automation.Language.StringConstantExpressionAst]); anexa = [bool]$r.Append })
}
$saida = @{ erros = @($erros | ForEach-Object { [string]$_.Message }); comandos = $comandos.ToArray(); redirecionamentos = $redireciona.ToArray(); dinamicos = $dinamicos.ToArray() }
$saida | ConvertTo-Json -Depth 8 -Compress
"""

# Os nomes curtos do PowerShell (alias) que gravam, movem, renomeiam ou apagam, e o cmdlet de verdade de cada um. A trava olha o cmdlet.
APELIDOS_DO_POWERSHELL = {
    "ren": "rename-item", "rni": "rename-item", "mv": "move-item", "move": "move-item", "mi": "move-item",
    "rm": "remove-item", "del": "remove-item", "erase": "remove-item", "rd": "remove-item", "rmdir": "remove-item", "ri": "remove-item",
    "cp": "copy-item", "copy": "copy-item", "cpi": "copy-item", "ni": "new-item", "md": "new-item", "mkdir": "new-item",
    "sc": "set-content", "ac": "add-content", "clc": "clear-content", "si": "set-item", "sp": "set-itemproperty",
    "ii": "invoke-item", "iex": "invoke-expression", "icm": "invoke-command", "saps": "start-process", "start": "start-process",
}
# Os cmdlets que mudam o disco, e quais argumentos são caminhos (nomes de parâmetro que levam caminho; sem parâmetro, o texto solto é caminho).
CMDLETS_QUE_GRAVAM = {
    "set-content", "add-content", "clear-content", "out-file", "new-item", "remove-item", "rename-item", "move-item", "copy-item",
    "set-item", "set-itemproperty", "set-acl", "export-csv", "export-clixml", "tee-object", "start-transcript", "invoke-webrequest",
    "invoke-restmethod", "expand-archive", "compress-archive", "new-itemproperty", "remove-itemproperty",
}
CMDLETS_QUE_ABREM_O_QUE_QUISER = {"invoke-expression", "invoke-command", "start-process", "invoke-item", "add-type", "new-object", "register-scheduledjob"}
PARAMETROS_DE_CAMINHO = {"path", "literalpath", "destination", "newname", "filepath", "outfile", "name", "value"}
# Os cmdlets (e os nomes curtos deles) que leem ou abrem arquivo e pasta: neles o texto solto É um caminho, e o `:` de um fluxo escondido conta sempre.
# Fora deles (o `date '+%H:%M'`, o `node -e`, um endereço `https://`), o `:` só conta quando o que vem antes dele existe ou é um lugar protegido (as issues #11 e #13).
CMDLETS_QUE_LEEM = {
    "get-content", "gc", "cat", "type", "get-item", "gi", "get-childitem", "gci", "dir", "ls", "test-path", "select-string", "sls", "resolve-path", "rvpa",
    "get-acl", "get-itemproperty", "gp", "import-csv", "import-clixml", "set-location", "sl", "cd", "chdir", "push-location", "pushd", "get-filehash", "format-hex", "fhx",
}


def ler_powershell(texto: str, *, tempo: int = 60) -> dict:
    """Lê o comando com o leitor oficial do PowerShell (só no Windows): `{erros, comandos, redirecionamentos, dinamicos}`. Nada é executado:
    `Parser.ParseInput` só lê. Falha fechada: se o PowerShell não responde, levanta `RuntimeError`."""
    so_no_windows()
    ambiente = {**os.environ, "DELTA11_PS_TEXTO": texto}
    codificado = base64.b64encode(ROTEIRO_DO_LEITOR.encode("utf-16-le")).decode("ascii")
    feito = subprocess.run([powershell_do_sistema(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", codificado],
                           capture_output=True, env=ambiente, timeout=tempo)
    saida = feito.stdout.decode("utf-8", errors="replace").strip().lstrip("\ufeff")
    try:
        return json.loads(saida)
    except ValueError as erro:
        raise RuntimeError(f"o leitor do PowerShell não respondeu (código {feito.returncode}): {saida[:200]} {feito.stderr.decode('utf-8', errors='replace')[:200]}") from erro


def cmdlet_de(nome: str | None) -> str:
    """O cmdlet de verdade de um nome (apelido resolvido), em minúsculas; vazio se o nome só se sabe na hora de rodar."""
    if not nome:
        return ""
    baixo = nome.lower()
    return APELIDOS_DO_POWERSHELL.get(baixo, baixo)


def caminhos_em_parametro(comando: dict) -> list[str]:
    """Só os caminhos que vão num parâmetro de caminho (`-Path`, `-LiteralPath`, `-OutFile`...): estes são caminho com certeza, em qualquer comando."""
    return [argumento["argumento"].strip("'\"") for argumento in comando.get("argumentos", [])
            if argumento["tipo"] == "parametro" and argumento.get("argumento") and argumento["valor"].lower() in PARAMETROS_DE_CAMINHO]


def antes_do_fluxo(texto: str) -> str:
    """O que vem antes do `:` de um fluxo (`arquivo:fluxo` → `arquivo`; `C:\\pasta\\x:y` → `C:\\pasta\\x`); vazio se não há `:` depois da unidade."""
    limpo = texto.strip().strip("'\"")
    unidade = limpo[:2] if re.match(r"^[A-Za-z]:", limpo) else ""
    resto = limpo[len(unidade):]
    return unidade + resto.split(":", 1)[0] if ":" in resto else ""


def caminhos_do_comando(comando: dict) -> list[str]:
    """Os caminhos que um comando lido toca: o texto solto (`Remove-Item .git`) e o que vai em parâmetro de caminho (`-Path .git`)."""
    caminhos = []
    for argumento in comando.get("argumentos", []):
        if argumento["tipo"] == "texto":
            caminhos.append(argumento["valor"])
        elif argumento["tipo"] == "parametro" and argumento.get("argumento") and argumento["valor"].lower() in PARAMETROS_DE_CAMINHO:
            caminhos.append(argumento["argumento"].strip("'\""))
    return caminhos


# ----------------------------------------------------------------------------------------------------------------------------
# Os nomes alternativos (`#837` e `#559`): quem só existe no Windows
# ----------------------------------------------------------------------------------------------------------------------------


def nome_alternativo(caminho: str, fluxo: bool = True) -> str:
    """Diz, em palavras simples, por que o caminho é um nome alternativo que o Windows aceita para o mesmo arquivo (e que a trava recusa);
    vazio se é um caminho comum. Só vale o que só existe no Windows: o `:` de um fluxo, o prefixo `\\\\?\\`, o nome curto 8.3 com `~1`, o ponto
    ou o espaço no fim do nome, e os canais `\\\\.\\pipe\\`."""
    limpo = caminho.lstrip().strip("'\"")  # o espaço no fim do nome é justamente um nome alternativo: não se tira
    if not limpo.strip():
        return ""
    if re.match(r"^\\\\[.?]\\pipe\\", limpo, re.IGNORECASE) or re.match(r"^//[.?]/pipe/", limpo, re.IGNORECASE):
        return "um canal interno do Windows (`\\\\.\\pipe\\`): é a porta para falar com outros programas, fora do cercado"
    for padrao, motivo in NOME_ALTERNATIVO:
        if padrao.search(limpo.replace("/", "\\") if limpo.startswith("//") else limpo):
            return motivo
    sem_unidade = re.sub(r"^[A-Za-z]:", "", limpo)
    if fluxo and ":" in sem_unidade:
        return "um nome com `:` depois do arquivo (um fluxo escondido do NTFS: `arquivo:fluxo`), outro nome para o mesmo arquivo"
    for parte in re.split(r"[\\/]+", sem_unidade):
        if not parte or parte in (".", ".."):
            continue
        if re.search(r"~\d+(?:\.|$)", parte):
            return f"o nome curto do Windows (`{parte}`, o 8.3 com `~`): outro nome para o mesmo arquivo; use o nome inteiro"
        if parte.endswith((".", " ")):
            return f"um nome que termina em ponto ou espaço (`{parte}`): o Windows o aceita e tira o ponto, outro nome para o mesmo arquivo"
    return ""


# ----------------------------------------------------------------------------------------------------------------------------
# 4. Os processos (NUNCA `os.kill`: no Windows ele ENCERRA o processo)
# ----------------------------------------------------------------------------------------------------------------------------

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000  # sem ele o `WaitForSingleObject` falha (rodada 3 do windows-latest: `processo_existe` dava falso para o próprio processo)
WAIT_OBJECT_0 = 0
STILL_ACTIVE = 259
ERROR_ACCESS_DENIED = 5
ERROR_INVALID_PARAMETER = 87  # OpenProcess diz isso quando o número não é de nenhum processo
TH32CS_SNAPPROCESS = 0x2
_cache: dict = {}


def _api():
    """As funções do Windows com os tipos certos (carregadas na primeira vez, só no Windows)."""
    so_no_windows()
    if "k" in _cache:
        return _cache["k"]
    from ctypes import wintypes

    class FILETIME(ctypes.Structure):
        _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", wintypes.WCHAR * 260)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes, k.OpenProcess.restype = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE
    k.GetExitCodeProcess.argtypes, k.GetExitCodeProcess.restype = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL
    k.WaitForSingleObject.argtypes, k.WaitForSingleObject.restype = [wintypes.HANDLE, wintypes.DWORD], wintypes.DWORD
    k.CloseHandle.argtypes, k.CloseHandle.restype = [wintypes.HANDLE], wintypes.BOOL
    k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    k.QueryFullProcessImageNameW.restype = wintypes.BOOL
    k.GetProcessTimes.argtypes = [wintypes.HANDLE, ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME)]
    k.GetProcessTimes.restype = wintypes.BOOL
    k.CreateToolhelp32Snapshot.argtypes, k.CreateToolhelp32Snapshot.restype = [wintypes.DWORD, wintypes.DWORD], wintypes.HANDLE
    k.Process32FirstW.argtypes, k.Process32FirstW.restype = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)], wintypes.BOOL
    k.Process32NextW.argtypes, k.Process32NextW.restype = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)], wintypes.BOOL
    _cache["k"] = (k, FILETIME, PROCESSENTRY32W, wintypes)
    return _cache["k"]


def processo_existe(pid: int, se_nao_puder_dizer: bool = True) -> bool:
    """O processo existe e está rodando? `OpenProcess` + `GetExitCodeProcess` (nunca `os.kill`, que no Windows encerra). Se o Windows nega
    a abertura (processo de outro usuário), devolve `se_nao_puder_dizer`, como a gaveta do Mac."""
    k, _, _, _ = _api()
    if not isinstance(pid, int) or pid <= 0:
        return False
    com_espera = True
    manipulador = k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, False, pid)
    if not manipulador and ctypes.get_last_error() == ERROR_ACCESS_DENIED:  # sem o direito de esperar, só o código de saída
        com_espera = False
        manipulador = k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not manipulador:
        erro = ctypes.get_last_error()
        if erro == ERROR_INVALID_PARAMETER:
            return False
        return se_nao_puder_dizer if erro == ERROR_ACCESS_DENIED else False
    try:
        codigo = ctypes.c_ulong(0)
        if not k.GetExitCodeProcess(manipulador, ctypes.byref(codigo)):
            return se_nao_puder_dizer
        if codigo.value != STILL_ACTIVE:
            return False
        if not com_espera:
            return True
        return k.WaitForSingleObject(manipulador, 0) != WAIT_OBJECT_0  # 259 também pode ser um código de saída de verdade: o sinal do processo (o objeto avisa quando acaba) desempata
    finally:
        k.CloseHandle(manipulador)


def nome_do_processo(pid: int) -> str:
    """O programa do processo (o nome do arquivo, como `claude.exe`); vazio se não achou ou não deixou abrir."""
    k, _, _, wintypes = _api()
    manipulador = k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid) if isinstance(pid, int) and pid > 0 else None
    if not manipulador:
        return ""
    try:
        tamanho = wintypes.DWORD(32768)
        texto = ctypes.create_unicode_buffer(tamanho.value)
        if not k.QueryFullProcessImageNameW(manipulador, 0, texto, ctypes.byref(tamanho)):
            return ""
        return texto.value
    finally:
        k.CloseHandle(manipulador)


def _processos() -> dict[int, tuple[int, str]]:
    """Todos os processos de agora: número -> (número do pai, nome do programa)."""
    k, _, entrada_tipo, _ = _api()
    foto = k.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not foto or foto == ctypes.c_void_p(-1).value:
        return {}
    achados: dict[int, tuple[int, str]] = {}
    try:
        entrada = entrada_tipo()
        entrada.dwSize = ctypes.sizeof(entrada_tipo)
        tem = k.Process32FirstW(foto, ctypes.byref(entrada))
        while tem:
            achados[entrada.th32ProcessID] = (entrada.th32ParentProcessID, entrada.szExeFile)
            tem = k.Process32NextW(foto, ctypes.byref(entrada))
    finally:
        k.CloseHandle(foto)
    return achados


def _sem_exe(nome: str) -> str:
    base = os.path.basename(nome).lower()
    return base[:-4] if base.endswith(".exe") else base


def ancestral_chamado(nome: str) -> int:
    """O primeiro ancestral deste processo cujo programa se chama `nome` (com ou sem `.exe`; até 8 níveis acima); 0 se não achou."""
    todos = _processos()
    pid = os.getpid()
    for _ in range(8):
        if pid not in todos:
            return 0
        pid = todos[pid][0]
        if pid <= 4 or pid not in todos:
            return 0
        if _sem_exe(todos[pid][1]) == _sem_exe(nome):
            return pid
    return 0


def inicio_do_processo(pid: int | str) -> str:
    """A hora em que o processo começou (`GetProcessTimes`, em UTC), para distinguir um número de processo reaproveitado; vazio se o
    processo não existe ou não deixa abrir."""
    k, filetime, _, _ = _api()
    try:
        numero = int(pid)
    except (TypeError, ValueError):
        return ""
    manipulador = k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, numero) if numero > 0 else None
    if not manipulador:
        return ""
    try:
        criado, saiu, nucleo, usuario = filetime(), filetime(), filetime(), filetime()
        if not k.GetProcessTimes(manipulador, ctypes.byref(criado), ctypes.byref(saiu), ctypes.byref(nucleo), ctypes.byref(usuario)):
            return ""
        cem_nanos = (criado.dwHighDateTime << 32) | criado.dwLowDateTime
        return (datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=cem_nanos // 10)).strftime("%Y-%m-%dT%H:%M:%S.%f")
    finally:
        k.CloseHandle(manipulador)


# ----------------------------------------------------------------------------------------------------------------------------
# 5. As travas de arquivo e o Gerenciador de Credenciais
# ----------------------------------------------------------------------------------------------------------------------------


def travar_arquivo(arquivo) -> None:
    """Trava o arquivo aberto, esperando até conseguir (`msvcrt.locking` no primeiro byte; o `LK_LOCK` desiste em 10 s, então se repete)."""
    so_no_windows()
    import msvcrt
    while True:
        try:
            arquivo.seek(0)
            msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            time.sleep(0.05)


def destravar_arquivo(arquivo) -> None:
    so_no_windows()
    import msvcrt
    arquivo.seek(0)
    msvcrt.locking(arquivo.fileno(), msvcrt.LK_UNLCK, 1)


def sinais_de_encerramento() -> tuple:
    """Os sinais que encerram o programa com limpeza. No Windows não há `SIGHUP`; há `SIGBREAK`."""
    import signal
    return (signal.SIGTERM, signal.SIGINT, getattr(signal, "SIGBREAK", signal.SIGTERM))


def substituir_processo(argumentos: list[str]) -> None:
    """Roda o programa no lugar deste e sai com o código dele. No Windows o `os.execvp` abre um processo novo e o pai sai na hora (o código de
    saída se perde); aqui o pai espera e repassa o código."""
    feito = subprocess.run(argumentos)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(feito.returncode)


CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2
ERROR_NOT_FOUND = 1168
LIMITE_DA_SENHA = 5 * 512  # CRED_MAX_CREDENTIAL_BLOB_SIZE


def _credenciais():
    so_no_windows()
    if "c" in _cache:
        return _cache["c"]
    from ctypes import wintypes

    class FILETIME(ctypes.Structure):
        _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

    class CREDENTIALW(ctypes.Structure):  # https://learn.microsoft.com/en-us/windows/win32/api/wincred/ns-wincred-credentialw
        _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
                    ("LastWritten", FILETIME), ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                    ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
                    ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]

    a = ctypes.WinDLL("advapi32", use_last_error=True)
    a.CredReadW.argtypes, a.CredReadW.restype = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(CREDENTIALW))], wintypes.BOOL
    a.CredWriteW.argtypes, a.CredWriteW.restype = [ctypes.POINTER(CREDENTIALW), wintypes.DWORD], wintypes.BOOL
    a.CredFree.argtypes, a.CredFree.restype = [ctypes.c_void_p], None
    a.CredDeleteW.argtypes, a.CredDeleteW.restype = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD], wintypes.BOOL
    _cache["c"] = (a, CREDENTIALW)
    return _cache["c"]


def ler_credencial(alvo: str) -> str:
    """O segredo guardado no Gerenciador de Credenciais sob `alvo` (`CredReadW`, tipo genérico); vazio se não existe. O segredo fica em UTF-16
    (o jeito do `cmdkey`)."""
    a, tipo = _credenciais()
    ponteiro = ctypes.POINTER(tipo)()
    if not a.CredReadW(alvo, CRED_TYPE_GENERIC, 0, ctypes.byref(ponteiro)):
        erro = ctypes.get_last_error()
        if erro == ERROR_NOT_FOUND:
            return ""
        raise OSError(erro, f"CredReadW falhou (erro {erro})")
    try:
        credencial = ponteiro.contents
        bruto = ctypes.string_at(credencial.CredentialBlob, credencial.CredentialBlobSize) if credencial.CredentialBlobSize else b""
        return bruto.decode("utf-16-le", errors="replace")
    finally:
        a.CredFree(ponteiro)


def guardar_credencial(alvo: str, usuario: str, segredo: str) -> None:
    """Guarda `segredo` no Gerenciador de Credenciais sob `alvo` (`CredWriteW`, tipo genérico, neste computador)."""
    a, tipo = _credenciais()
    bruto = segredo.encode("utf-16-le")
    if len(bruto) > LIMITE_DA_SENHA:
        raise ValueError(f"o segredo passa de {LIMITE_DA_SENHA} bytes, o limite do Gerenciador de Credenciais")
    buffer = (ctypes.c_ubyte * len(bruto)).from_buffer_copy(bruto) if bruto else (ctypes.c_ubyte * 1)()
    credencial = tipo()
    credencial.Type = CRED_TYPE_GENERIC
    credencial.TargetName = alvo
    credencial.UserName = usuario
    credencial.CredentialBlobSize = len(bruto)
    credencial.CredentialBlob = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))
    credencial.Persist = CRED_PERSIST_LOCAL_MACHINE
    if not a.CredWriteW(ctypes.byref(credencial), 0):
        erro = ctypes.get_last_error()
        raise OSError(erro, f"CredWriteW falhou (erro {erro})")


def apagar_credencial(alvo: str) -> bool:
    a, _ = _credenciais()
    return bool(a.CredDeleteW(alvo, CRED_TYPE_GENERIC, 0))


# ----------------------------------------------------------------------------------------------------------------------------
# 6. O comando de cada vigia e o Python
# ----------------------------------------------------------------------------------------------------------------------------


def entre_aspas(texto: str) -> str:
    return '"' + str(texto).replace('"', '\\"') + '"'


def comando_do_python() -> str:
    """O Python que roda os `.py` do motor: o caminho gravado na instalação (`sys.executable`). No Windows `python3` abre a loja da Microsoft
    (código 49), então o caminho completo, entre aspas se tiver espaço."""
    caminho = sys.executable or "python"
    return entre_aspas(caminho) if " " in caminho else caminho


def comando_do_vigia(programa: str, vigia: str, pasta_do_produto: str | Path, python: str | None = None, motor_comum: str = ".claude/hooks/delta-11") -> str:
    """O comando completo de um vigia no Windows, sem depender de `$CLAUDE_PROJECT_DIR`, de `$(git rev-parse ...)` nem do Git Bash: o caminho
    inteiro do Python e do vigia, e o programa dito no fim (`trava.py claude-code`). Quem o usa é o Codex, que roda o vigia pelo `cmd`
    (o `commandWindows`, por `comando_do_codex_no_windows`). O Claude Code usa a forma de argumentos (`vigia_em_forma_de_argumentos`).

    FATO (código do Codex, tag `rust-v0.170.0`, `codex-rs/hooks/src/engine/command_runner.rs`, https://github.com/openai/codex/blob/rust-v0.170.0/codex-rs/hooks/src/engine/command_runner.rs):
    no Windows, sem programa de terminal configurado, o Codex roda `cmd.exe /C` e entrega a linha embrulhada em mais um par de aspas (`raw_arg`), de modo que
    `"C:\\Python 3\\python.exe" -B "C:\\p\\trava.py" codex` chega inteira. FATO (https://learn.chatgpt.com/docs/hooks): `commandWindows` é "an optional Windows-only
    command override"."""
    python = python or comando_do_python()
    if " " in python and not python.startswith('"'):  # o caminho de `sys.executable` (sem aspas) de uma pasta com espaço
        python = entre_aspas(python)
    caminho = Path(pasta_do_produto) / motor_comum / vigia
    return f"{python} -B {entre_aspas(como_windows(caminho))} {programa}"


def vigia_em_forma_de_argumentos(programa: str, vigia: str, pasta_do_produto: str | Path, python: str | None = None,
                                 motor_comum: str = ".claude/hooks/delta-11") -> tuple[str, list[str]]:
    """O vigia do Claude Code no Windows em FORMA DE ARGUMENTOS (`command` + `args`), sem shell: `(o programa de Python, ["-B", o vigia, o programa dito])`.
    FATO (https://code.claude.com/docs/en/hooks, "Exec form and shell form"): com `args`, o Claude Code resolve `command` como um executável e o abre direto,
    "with no shell involved", cada item de `args` é um argumento "exactly as written"; sem `args`, a linha vai para o Git Bash (que come as barras invertidas de
    um caminho do Windows sem aspas) ou para o PowerShell (que não abre um programa entre aspas sem `&`). Um caminho com espaço ou acento passa inteiro."""
    python = (python or comando_do_python()).strip('"')
    return python, ["-B", como_windows(Path(pasta_do_produto) / motor_comum / vigia), programa]


def comando_do_codex_no_windows(vigia: str, pasta_do_produto: str | Path, python: str | None = None) -> str:
    """O valor do `commandWindows` do vigia do Codex (Etapa 1; a ligação acontece na junção): o Codex roda o vigia pelo `cmd` no Windows."""
    return comando_do_vigia("codex", vigia, pasta_do_produto, python)


def abrir_a_pagina(pagina: Path) -> bool:
    """Abre uma página (o painel do dono) no navegador padrão, como dois cliques no arquivo: `os.startfile`, sem shell.
    FATO (https://docs.python.org/3/library/os.html#os.startfile): só existe no Windows. Fora dele, não abre (devolve False)."""
    if os.name != "nt":
        return False
    try:
        os.startfile(str(pagina))  # noqa: S606 (o caminho é do próprio motor, nunca de fora)
    except OSError:
        return False
    return True


# ----------------------------------------------------------------------------------------------------------------------------
# Quem não é do Windows: o que o Mac faz e aqui não existe
# ----------------------------------------------------------------------------------------------------------------------------


def tem_sandbox_exec() -> bool:
    return False  # o sandbox-exec é do Mac


def perfil_do_sandbox_exec(*args, **opcoes) -> str:
    raise NotImplementedError("o sandbox-exec é do Mac: no Windows o cercado é o `srt` (configuracao_do_cercado)")


def preso_em_outra_caixa() -> bool:
    """Este programa já roda dentro de um cercado? No Windows o cercado roda a conta `srt-sandbox`: se este programa é essa conta, está preso."""
    if os.name != "nt":
        return False
    return os.environ.get("USERNAME", "").lower() == CONTA_DO_CERCADO
