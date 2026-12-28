#!/usr/bin/env python3
"""As portas do ATLAS: o que a caixa de areia não deixa terminal nenhum fazer (fora da pasta do produto, o login guardado no sistema, a
atualização do próprio Delta-11), feito pelo motor. Roda FORA da caixa (o Claude Code a põe em `excludedCommands`; no Codex, o servidor do Delta-11 a roda fora do cercado),
e a trava só a deixa ao ATLAS, sozinha na linha, na raiz do produto, e só esta cópia, igual à do motor (decisão de 2026-11-22: o time não
pede ao dono o que ele mesmo pode fazer). Neutra: vale em qualquer Mac, Windows ou Linux, com o que existir nele; nada de programa só de um computador.

Uso, na raiz do produto:
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py disco
      o espaço livre do disco e, de cada sobra que se refaz sozinha e EXISTE neste computador, o nome e o tamanho
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py liberar-disco <sobra> [<sobra> ...]
      apaga só essas sobras (o ATLAS roda depois de o dono dizer "pode"); diz quanto ficou livre
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py repositorio <conta>/<nome>
      cria no GitHub o repositório PRIVADO, com o login dessa conta no `gh` deste computador (sem trocar a conta ativa)
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py testes estado
      consulta o destino da entrega. Para mudar a pedido do dono, troque estado por local, ssh usuario@computador --pode,
      github dono/repositorio --pode ou ubicloud dono/repositorio projeto --pode. As chaves ficam no cofre do produto.
      GitHub e Ubicloud exigem um novo sim do dono a cada tentativa com testes autorizar --pode.
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py versao
      diz se o Delta-11 deste produto está na última versão publicada (só lê: pergunta ao GitHub, com limite de tempo)
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py atualizar [--pode | --andamento]
      sem `--pode`, mostra a lista dos projetos que a atualização alcança, sem mudar nada; com `--pode` (o ATLAS roda depois de o dono
      dizer "pode"), traz a versão nova e atualiza todos os projetos com o Delta-11 neste computador. A atualização leva vários minutos
      (prova o motor antes de trocar qualquer coisa) e o terminal de uma IA corta comando longo: por isso ela roda SOLTA do terminal, e a
      porta só a acompanha por pouco mais de um minuto; `--andamento` diz depois se terminou, se ainda roda ou por que parou
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py laudo montar
      junta os achados do laudo de segurança e as decisões em `.delta-11/laudo-de-seguranca/laudo.json`
  python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py laudo versao-final
      procura chave no que vai ao ar e falha grave conhecida nas bibliotecas; passando, grava `versao-final.json` ao lado do laudo
Nunca imprime senha nem chave. Para os pulsos: com DELTA11_PULSO_CASA (e a marca `.pulso-de-mentira`), a casa é a de mentira,
DELTA11_PULSO_GH aponta um `gh` de mentira e DELTA11_PULSO_PNPM, um `pnpm` de mentira; numa casa de mentira o aviso de abertura só
pergunta pela versão nova com DELTA11_PULSO_VERSAO=1 (os outros pulsos não vão à internet) e DELTA11_PULSO_ESPERA diz quantos segundos
`atualizar --pode` acompanha a atualização antes de devolver o terminal, e DELTA11_PULSO_FAXINA, quantos a faxina do armazém espera pelo pnpm."""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # com -I a pasta deste arquivo não entra sozinha: o carimbo mora ao lado
import carimbo  # noqa: E402  (a casa do dono e o armazém das bibliotecas: um lugar só diz onde ficam)

MARCA_DA_CASA_DE_MENTIRA = ".pulso-de-mentira"  # a mesma de ganchos/carimbo.py
PORTA = "python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py"
REPOSITORIO_OFICIAL = "Hackerdomarketing/Formacao-delta-11"  # o mesmo de ganchos/defeitos_do_delta_11.py
LIMITE_DA_REDE = 20  # segundos para o GitHub dizer qual é a última versão
LIMITE_DO_AVISO = 6  # no aviso de abertura a espera é curta: a conversa não fica parada por causa da internet
UM_DIA = 24 * 3600
MARCA_DE_VERSAO = re.compile(r"refs/tags/(v\d+(?:\.\d+)+)(\^\{\})?")
ARMAZEM = "bibliotecas-sem-uso"  # a sobra que não se apaga inteira: a faxina é do pnpm, que tira só o que nenhum produto usa mais
REPOSITORIO = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}")
LIMITE_DO_GH = 120

# As sobras que se refazem sozinhas: (nome, o que é, onde no Mac, onde no Windows, onde no Linux), a partir da casa (no Windows, de %LOCALAPPDATA%).
# Vazio = essa sobra não existe nesse sistema.
SOBRAS = (
    ("pip", "os pacotes do Python já baixados (o pip baixa de novo quando precisa)", "Library/Caches/pip", "pip/Cache", ".cache/pip"),
    ("npm", "os pacotes do Node já baixados (o npm baixa de novo quando precisa)", ".npm/_cacache", "npm-cache/_cacache", ".npm/_cacache"),
    ("yarn", "os pacotes do yarn já baixados", "Library/Caches/Yarn", "Yarn/Cache", ".cache/yarn"),
    ("navegadores-de-teste", "os navegadores dos testes automáticos (o teste baixa de novo; demora uns minutos)", "Library/Caches/ms-playwright", "ms-playwright", ".cache/ms-playwright"),
    ("homebrew", "os instaladores que o Homebrew já usou", "Library/Caches/Homebrew", "", ".cache/Homebrew"),
    ("cache-do-chrome", "as páginas que o Chrome guardou para abrir mais rápido (o login continua)", "Library/Caches/Google/Chrome", "Google/Chrome/User Data/Default/Cache", ".cache/google-chrome"),
    ("atualizacao-do-vscode", "a atualização do VS Code já baixada", "Library/Caches/com.microsoft.VSCode.ShipIt", "", ""),
)


def casa() -> Path:
    falsa = os.environ.get("DELTA11_PULSO_CASA")
    if falsa and (Path(falsa) / MARCA_DA_CASA_DE_MENTIRA).is_file():
        return Path(falsa)
    return Path.home()


def onde_fica(sobra: tuple) -> Path | None:
    _nome, _o_que_e, no_mac, no_windows, no_linux = sobra
    if os.name == "nt":
        if not no_windows:
            return None
        base = Path(os.environ["LOCALAPPDATA"]) if os.environ.get("LOCALAPPDATA") and casa() == Path.home() else casa() / "AppData" / "Local"
        return base / no_windows
    aqui = no_mac if sys.platform == "darwin" else no_linux
    return casa() / aqui if aqui else None


def tamanho(pasta: Path) -> int:
    total = 0
    for atual, pastas, arquivos in os.walk(pasta, followlinks=False):
        for nome in arquivos:
            try:
                total += os.lstat(os.path.join(atual, nome)).st_size
            except OSError:
                pass
    return total


def em_gb(bytes_: int) -> str:
    return f"{bytes_ / 1024 ** 3:.1f} GB"


def existentes() -> list[tuple[tuple, Path]]:
    achadas = []
    for sobra in SOBRAS:
        pasta = onde_fica(sobra)
        if pasta is not None and pasta.is_dir() and not pasta.is_symlink():
            achadas.append((sobra, pasta))
    return achadas


def disco(raiz: Path) -> int:
    print(f"Espaço livre no disco do produto: {em_gb(shutil.disk_usage(raiz).free)}.")
    achadas = existentes()
    armazem = armazem_das_bibliotecas()
    if not achadas and armazem is None:
        print("Nenhuma sobra que se refaz sozinha neste computador.")
        return 0
    print("Sobras que se refazem sozinhas (o dono escolhe quais apagar; depois do \"pode\", rode `liberar-disco <nome>`):")
    for (nome, o_que_e, *_onde), pasta in achadas:
        print(f"- {nome}: {em_gb(tamanho(pasta))} — {o_que_e}")
    if armazem is not None:
        print(f"- {ARMAZEM}: o armazém das bibliotecas dos produtos tem {em_gb(tamanho(armazem))} — a faxina tira só as bibliotecas que nenhum produto "
              "deste computador usa mais (as que estão em uso ficam; o pnpm baixa de novo a que fizer falta)")
    return 0


def armazem_das_bibliotecas() -> Path | None:
    """O armazém único das bibliotecas (ganchos/carimbo.py diz onde fica), se já existe neste computador."""
    pasta = carimbo.armazem_de_bibliotecas()
    return pasta if pasta.is_dir() and not pasta.is_symlink() else None


LIMITE_DA_FAXINA = 90  # segundos: menos que os 120 s que o terminal de uma IA dá por padrão a um comando


def limite_da_faxina() -> float:
    pulso = os.environ.get("DELTA11_PULSO_FAXINA")
    if pulso and carimbo.casa() != Path.home():  # só os pulsos, numa casa de mentira
        with contextlib.suppress(ValueError):
            return float(pulso)
    return LIMITE_DA_FAXINA


def pnpm() -> str | None:
    return os.environ.get("DELTA11_PULSO_PNPM") or shutil.which("pnpm")


def faxina_do_armazem() -> None:
    """A faxina é do próprio pnpm (`pnpm store prune`): ele sabe o que cada produto ainda usa. Apagar a pasta inteira obrigaria todo produto a baixar tudo de novo."""
    armazem = armazem_das_bibliotecas()
    if armazem is None:
        print(f"- {ARMAZEM}: o armazém das bibliotecas ainda não existe neste computador, nada a limpar.")
        return
    programa = pnpm()
    if not programa:
        print(f"- {ARMAZEM}: este computador não tem o pnpm (o programa que guarda as bibliotecas), nada a limpar.")
        return
    limite = limite_da_faxina()
    # A resposta do pnpm vai para um arquivo, não para um cano: com cano, passado o limite, a porta ficaria esperando o programa que o pnpm
    # abriu por baixo (no Windows o `pnpm` é um `.cmd` que abre o Node) e o limite não valeria.
    with tempfile.TemporaryFile() as resposta:
        try:
            feito = subprocess.run([programa, "store", "prune"], stdout=resposta, stderr=subprocess.STDOUT, timeout=limite, stdin=subprocess.DEVNULL,
                                   env={**os.environ, carimbo.VARIAVEL_DO_ARMAZEM: str(armazem)})
        except subprocess.TimeoutExpired:
            print(f"- {ARMAZEM}: a faxina não terminou em {limite:g} segundos (o armazém é grande) e a porta parou de esperar; o que ela já tirou está "
                  "tirado, nada foi apagado à força e pedir de novo continua de onde parou.")
            return
        except (OSError, subprocess.SubprocessError) as erro:
            print(f"- {ARMAZEM}: a faxina não rodou ({type(erro).__name__}); nada foi apagado à força.")
            return
        resposta.seek(0)
        dito = resposta.read().decode("utf-8", errors="replace")
    if feito.returncode != 0:
        print(f"- {ARMAZEM}: a faxina parou com erro; o pnpm respondeu: {(dito.strip().splitlines() or ['nada'])[-1][:300]}")
        return
    print(f"- {ARMAZEM}: faxina feita; saíram só as bibliotecas que nenhum produto usa mais.")


def liberar_disco(raiz: Path, pedidas: list[str]) -> int:
    conhecidas = {s[0]: s for s in SOBRAS}
    desconhecidas = [n for n in pedidas if n not in conhecidas and n != ARMAZEM]
    if not pedidas or desconhecidas:
        print("Não apaguei nada: " + (f"não conheço {', '.join(desconhecidas)}. " if desconhecidas else "diga quais sobras. ")
              + "As que existem saem em `disco`: " + ", ".join([s[0] for s, _ in existentes()] + ([ARMAZEM] if armazem_das_bibliotecas() else [])) + ".")
        return 2
    antes = shutil.disk_usage(raiz).free
    for nome in pedidas:
        if nome == ARMAZEM:
            faxina_do_armazem()
            continue
        pasta = onde_fica(conhecidas[nome])
        if pasta is None or not pasta.is_dir() or pasta.is_symlink():
            print(f"- {nome}: não existe neste computador, nada a apagar.")
            continue
        shutil.rmtree(pasta, ignore_errors=True)
        print(f"- {nome}: apagada." if not pasta.exists() else f"- {nome}: apaguei o que deu (um programa aberto segura parte dela).")
    print(f"Espaço livre agora: {em_gb(shutil.disk_usage(raiz).free)} (eram {em_gb(antes)}).")
    return 0


def gh() -> str | None:
    return os.environ.get("DELTA11_PULSO_GH") or shutil.which("gh")


def repositorio(nome_inteiro: str) -> int:
    if not REPOSITORIO.fullmatch(nome_inteiro):
        print("Não criei: o repositório se escreve `<conta>/<nome>`, só com letras, números, ponto, hífen e sublinhado.")
        return 2
    conta = nome_inteiro.split("/", 1)[0]
    programa = gh()
    if not programa:
        print(f"Este computador não tem o `gh` (o programa do GitHub). O dono cria o repositório no site: github.com/new, com o nome "
              f"{nome_inteiro.split('/', 1)[1]}, na conta {conta}, marcado como Private.")
        return 3
    ambiente = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
    try:
        token = subprocess.run([programa, "auth", "token", "--user", conta], capture_output=True, text=True, encoding="utf-8", timeout=LIMITE_DO_GH, env=ambiente)
    except (OSError, subprocess.SubprocessError) as erro:
        print(f"Não criei: o `gh` não respondeu ({type(erro).__name__}).")
        return 3
    if token.returncode != 0 or not token.stdout.strip():
        print(f"Não criei: a conta {conta} não está ligada ao `gh` deste computador. O dono a liga uma vez, no Terminal: `gh auth login` (e escolhe a conta {conta}).")
        return 3
    try:
        feito = subprocess.run([programa, "repo", "create", nome_inteiro, "--private"], capture_output=True, text=True, encoding="utf-8", timeout=LIMITE_DO_GH,
                               env={**ambiente, "GH_TOKEN": token.stdout.strip()})
    except (OSError, subprocess.SubprocessError) as erro:
        print(f"Não criei: o `gh` não respondeu ({type(erro).__name__}).")
        return 3
    texto = (feito.stdout + feito.stderr).replace(token.stdout.strip(), "<chave>")
    if feito.returncode == 0:
        print(f"Repositório privado criado: https://github.com/{nome_inteiro}")
        return 0
    if "already exists" in texto.lower() or "name already exists" in texto.lower():
        print(f"O repositório {nome_inteiro} já existe: nada a criar.")
        return 0
    print(f"Não criei: o GitHub respondeu: {texto.strip()[-300:]}")
    return 3


# ───────────── a versão do Delta-11 e a atualização (plano de 21/12) ─────────────

def versao_instalada(raiz: Path) -> dict:
    """O que o instalador anotou neste produto: de que pasta veio o Delta-11 (`fonte`) e em que versão está (`motor_commit`)."""
    try:
        marca = json.loads((raiz / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return marca if isinstance(marca, dict) else {}


def como_baixar_de_novo(raiz: Path) -> str:
    return (f"ATLAS: pergunte ao dono em que pasta ele quer guardar o Delta-11 (não invente o caminho), baixe-o lá com "
            f"`git clone https://github.com/{REPOSITORIO_OFICIAL}.git` e rode, de dentro da pasta baixada, `bash instalar.sh --atualizar \"{raiz}\"` "
            f"(no Windows: `python -B v7\\03-motor\\ferramentas\\instalar.py --atualizar \"{raiz}\"`).")


def a_fonte(raiz: Path) -> tuple[Path | None, dict, str]:
    """A pasta de onde este produto recebeu o Delta-11, a marca da versão e, sem a pasta, o motivo em palavras claras."""
    marca = versao_instalada(raiz)
    if not marca:
        return None, marca, "Esta pasta não tem o Delta-11 instalado (falta `.delta-11/motor/VERSAO`): as portas rodam na raiz do produto."
    anotada = str(marca.get("fonte") or "")
    if not anotada or not Path(anotada).is_dir():
        return None, marca, (f"A pasta de onde o Delta-11 foi instalado neste produto ({anotada or 'não anotada'}) não existe mais neste computador. "
                             + como_baixar_de_novo(raiz))
    if not (Path(anotada) / "v7" / "03-motor" / "ferramentas" / "instalar.py").is_file():
        return None, marca, f"A pasta de onde o Delta-11 foi instalado neste produto ({anotada}) não tem mais o instalador dele. " + como_baixar_de_novo(raiz)
    return Path(anotada), marca, ""


def e_a_publicada(fonte: Path) -> bool:
    """A pasta é a baixada do GitHub (tem o `instalar.sh` na raiz e o git dela)? Uma pasta de trabalho do Delta-11 não tem versão publicada a conferir."""
    return (fonte / "instalar.sh").is_file() and (fonte / ".git").exists()


def git_da_fonte(fonte: Path, *argumentos: str, limite: int) -> subprocess.CompletedProcess:
    """O git da pasta do Delta-11, só para ler, com limite de tempo e sem nunca abrir pedido de senha (ele travaria a conversa)."""
    return subprocess.run(["git", "-C", str(fonte), "-c", "http.lowSpeedLimit=1", "-c", f"http.lowSpeedTime={limite}", *argumentos],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limite, stdin=subprocess.DEVNULL,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"})


def perguntar_ao_github(fonte: Path, limite: int) -> tuple[str, dict, str]:
    """O commit da última versão publicada, as marcas de versão (commit → nome) e, se não deu, o motivo. Só leitura (`git ls-remote`)."""
    try:
        feito = git_da_fonte(fonte, "ls-remote", "origin", "HEAD", "refs/tags/v*", limite=limite)
    except subprocess.TimeoutExpired:
        return "", {}, f"o GitHub não respondeu em {limite} segundos"
    except (OSError, subprocess.SubprocessError) as erro:
        return "", {}, f"o git não rodou ({type(erro).__name__})"
    if feito.returncode != 0:
        return "", {}, ((feito.stderr or "").strip().splitlines() or ["o git não disse o motivo"])[-1][:200]
    ultimo, por_nome = "", {}
    for linha in feito.stdout.splitlines():
        commit, _, nome = linha.strip().partition("\t")
        if nome == "HEAD":
            ultimo = commit
        achou = MARCA_DE_VERSAO.fullmatch(nome)
        if achou and (achou.group(2) or achou.group(1) not in por_nome):  # a marca com anotação aponta o commit na linha `^{}`
            por_nome[achou.group(1)] = commit
    if not ultimo:
        return "", {}, "o GitHub não disse qual é a última versão"
    return ultimo, {commit: nome for nome, commit in por_nome.items()}, ""


def arquivo_da_ultima_conferencia() -> Path:
    return carimbo.casa() / ".delta-11" / "ultima-conferencia-de-versao.json"


def anotar_a_conferencia(fonte: Path, ultimo: str, marcas: dict, quando: float) -> None:
    """A resposta do GitHub fica anotada na casa do Delta-11 (uma por computador): o aviso de abertura só pergunta de novo no dia seguinte."""
    arquivo = arquivo_da_ultima_conferencia()
    try:
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(json.dumps({"quando": quando, "fonte": str(fonte), "ultimo": ultimo, "marcas": marcas}, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError:
        pass  # sem a anotação o aviso só pergunta de novo na próxima conversa: nada quebra


def ultima_versao_do_dia(fonte: Path) -> tuple[str, dict]:
    """Para o aviso de abertura: pergunta ao GitHub no máximo uma vez por dia neste computador; sem resposta, cala e tenta de novo depois de uma hora."""
    try:
        anotado = json.loads(arquivo_da_ultima_conferencia().read_text(encoding="utf-8"))
        idade = time.time() - float(anotado["quando"])
        if anotado["fonte"] == str(fonte) and 0 <= idade < UM_DIA:
            return str(anotado.get("ultimo") or ""), {str(c): str(n) for c, n in dict(anotado.get("marcas") or {}).items()}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    ultimo, marcas, _motivo = perguntar_ao_github(fonte, LIMITE_DO_AVISO)
    anotar_a_conferencia(fonte, ultimo, marcas, time.time() if ultimo else time.time() - UM_DIA + 3600)
    return ultimo, marcas


def nome_da_versao(commit: str, marcas: dict) -> str:
    for inteiro, nome in marcas.items():
        if commit and inteiro.startswith(commit):
            return nome
    return f"cópia {commit[:7]}" if commit else "versão que a marca do produto não diz"


def foi_publicado(fonte: Path, commit: str, marcas: dict) -> bool:
    """O commit instalado é uma versão publicada (tem marca de versão, ou está na linha principal que a pasta baixou do GitHub)? Uma cópia de
    trabalho ou de teste não é: dela o aviso de abertura não fala."""
    if any(inteiro.startswith(commit) for inteiro in marcas):
        return True
    try:
        return bool(git_da_fonte(fonte, "for-each-ref", "--count=1", "--contains", commit, "refs/remotes/origin/main", "refs/remotes/origin/HEAD", limite=10).stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return False


def versao(raiz: Path, resto: list[str]) -> int:
    """Só lê. Com `--aviso` (é o aviso de abertura quem chama) responde com uma linha só quando há versão nova, e cala em todo o resto."""
    aviso = resto == ["--aviso"]
    if resto and not aviso:
        print("A versão se pergunta com `versao`, sem mais nada.")
        return 2
    if aviso and aviso_da_atualizacao_solta(raiz):  # a atualização pedida que ainda roda, ou que ficou pela metade: fala antes da versão nova
        print(aviso_da_atualizacao_solta(raiz))
        return 0
    fonte, marca, motivo = a_fonte(raiz)
    if fonte is None:
        if not aviso:
            print(motivo)
        return 0 if aviso else 3
    if not e_a_publicada(fonte):
        if not aviso:
            print(f"Este produto recebeu o Delta-11 de uma pasta de trabalho ({fonte}), não da versão baixada do GitHub: não há versão publicada a conferir por aqui.")
        return 0
    instalado = str(marca.get("motor_commit") or "")
    if instalado == "sem-git":
        instalado = ""
    if aviso:
        if not instalado or (carimbo.casa() != Path.home() and os.environ.get("DELTA11_PULSO_VERSAO") != "1"):  # os pulsos não vão à internet
            return 0
        ultimo, marcas = ultima_versao_do_dia(fonte)
        if not ultimo or ultimo.startswith(instalado) or not foi_publicado(fonte, instalado, marcas):
            return 0
    else:
        ultimo, marcas, motivo = perguntar_ao_github(fonte, LIMITE_DA_REDE)
        if not ultimo:
            print("Não consegui perguntar ao GitHub qual é a última versão do Delta-11 (o computador está sem internet, ou o GitHub não respondeu): "
                  f"{motivo}. Este produto está na {nome_da_versao(instalado, {})}. Nada foi mudado; tente de novo mais tarde.")
            return 3
        anotar_a_conferencia(fonte, ultimo, marcas, time.time())
        if not instalado:
            print(f"A última versão publicada do Delta-11 é a {nome_da_versao(ultimo, marcas)}, mas a marca deste produto não diz em que versão ele está: "
                  f"não dá para comparar. ATLAS: conte isto ao dono; se ele disser \"pode\", `{PORTA} atualizar --pode` deixa todos os projetos na última.")
            return 0
        if ultimo.startswith(instalado):
            print(f"O Delta-11 deste produto está na última versão ({nome_da_versao(ultimo, marcas)}).")
            return 0
    print(("- " if aviso else "") + f"Há versão nova do Delta-11: este produto está na {nome_da_versao(instalado, marcas)} e a última é a "
          f"{nome_da_versao(ultimo, marcas)}. ATLAS: conte isto ao dono e pergunte se pode atualizar; quando ele disser \"pode\", rode "
          f"`{PORTA} atualizar --pode` (atualiza todos os projetos com o Delta-11 neste computador e pode levar vários minutos; "
          "o dono não digita nada e, no fim, fecha esta conversa e abre de novo).")
    return 0


ESPERA_NA_FRENTE = 75  # segundos que `atualizar --pode` acompanha a atualização: menos que os 120 s que o terminal de uma IA dá por padrão
BATIDA = 2  # de quanto em quanto tempo a atualização solta avisa que está viva
PAROU_DE_BATER = 120  # sem aviso por este tempo, ela foi interrompida (o computador desligou, o programa foi fechado)
MARCA_DA_SOLTA = "DELTA11_ATUALIZACAO_SOLTA"  # a porta a põe no ambiente do processo solto que ela mesma abre
FIM_DO_REGISTRO = 40  # linhas do fim do que o instalador escreveu, para quem pergunta depois


def estado_da_atualizacao() -> Path:
    return carimbo.casa() / ".delta-11" / "ultima-atualizacao-pelo-atlas.json"


def registro_da_atualizacao() -> Path:
    return carimbo.casa() / ".delta-11" / "ultima-atualizacao-pelo-atlas.txt"


def ler_o_estado() -> dict:
    try:
        lido = json.loads(estado_da_atualizacao().read_text(encoding="utf-8"))
        return lido if isinstance(lido, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_o_estado(estado: dict) -> None:
    """Grava de uma vez só (arquivo ao lado e troca), para quem lê nunca pegar o estado pela metade."""
    arquivo = estado_da_atualizacao()
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    ao_lado = arquivo.with_name(arquivo.name + ".novo")
    ao_lado.write_text(json.dumps(estado, ensure_ascii=False), encoding="utf-8")
    os.replace(ao_lado, arquivo)


def ainda_roda(estado: dict) -> bool:
    """A atualização solta mexe no arquivo do estado a cada BATIDA. Não se pergunta ao sistema pelo número do processo: no Windows, o
    jeito do Python de perguntar encerra o processo."""
    if not estado or estado.get("terminou"):
        return False
    try:
        return time.time() - estado_da_atualizacao().stat().st_mtime < PAROU_DE_BATER
    except OSError:
        return False


def ha_quanto(desde: float) -> str:
    minutos = int(max(0.0, time.time() - float(desde or 0)) // 60)
    if minutos >= 2 * 24 * 60:
        return f"{minutos // (24 * 60)} dias"
    if minutos >= 120:
        return f"{minutos // 60} horas"
    return "menos de 1 minuto" if minutos < 1 else ("1 minuto" if minutos == 1 else f"{minutos} minutos")


def espera_na_frente() -> float:
    pulso = os.environ.get("DELTA11_PULSO_ESPERA")
    if pulso and carimbo.casa() != Path.home():  # só os pulsos, numa casa de mentira
        with contextlib.suppress(ValueError):
            return float(pulso)
    return ESPERA_NA_FRENTE


def mostrar_o_que_chegou(lido: int, ate_o_fim: bool = False) -> int:
    """Escreve o que o instalador disse desde a última vez (só linhas inteiras, até ele terminar) e devolve até onde leu."""
    try:
        with open(registro_da_atualizacao(), "rb") as registro:
            registro.seek(lido)
            novo = registro.read()
    except OSError:
        return lido
    if not ate_o_fim:
        novo = novo[:novo.rfind(b"\n") + 1]
    if novo:
        sys.stdout.write(novo.decode("utf-8", errors="replace"))
        sys.stdout.flush()
    return lido + len(novo)


def fim_do_registro() -> str:
    try:
        linhas = registro_da_atualizacao().read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(linhas[-FIM_DO_REGISTRO:]).strip()


TERMINOU_BEM = "ATLAS: a atualização terminou. Diga ao dono para fechar esta conversa e abrir de novo: é assim que as regras novas passam a valer."
SEM_RESUMIR = "ATLAS: mostre este texto ao dono como está, sem resumir."


def continua_sozinha(estado: dict) -> str:
    return (f"A atualização do Delta-11 continua rodando sozinha neste computador (começou há {ha_quanto(estado.get('comecou'))}; costuma levar de 10 a "
            "30 minutos, porque prova o motor antes de trocar qualquer coisa). Ela não depende desta conversa nem deste terminal. ATLAS: conte isto ao "
            "dono, não entregue nada pela esteira enquanto ela roda e, daqui a alguns minutos, rode "
            f"`{PORTA} atualizar --andamento` para saber se terminou; quando terminar, o dono fecha esta conversa e abre de novo.")


def aviso_da_atualizacao_solta(raiz: Path) -> str:
    """Para o aviso de abertura: a atualização pedida pelo ATLAS que ainda roda, ou que ficou pela metade sem ninguém saber (o computador
    desligou), em uma linha. Cala quando ela terminou (a que terminou mal deixa a marca dela em cada projeto, e o aviso a lê de lá) e quando
    este produto recebeu o Delta-11 depois dela: aí ele já está em dia, por ela mesma ou por uma atualização feita à mão."""
    estado = ler_o_estado()
    if not estado or estado.get("terminou"):
        return ""
    if ainda_roda(estado):
        return "- " + continua_sozinha(estado)
    try:
        if (raiz / ".delta-11" / "motor" / "VERSAO").stat().st_mtime > float(estado.get("comecou") or 0):
            return ""
    except (OSError, ValueError, TypeError):
        pass
    return (f"- A atualização do Delta-11 pedida há {ha_quanto(estado.get('comecou'))} foi interrompida no meio (o computador desligou ou o programa foi "
            "fechado) e este projeto ficou na versão de antes; ele funciona. ATLAS: conte isto ao dono com estas palavras, peça o \"pode\" dele e rode "
            f"`{PORTA} atualizar --pode`: ela recomeça do começo, e o que já foi atualizado fica como está (o dono não digita nada).")


def andamento() -> int:
    """Como está a última atualização pedida pelo ATLAS: se terminou bem, se ainda roda, ou por que parou. Só lê."""
    estado = ler_o_estado()
    if not estado:
        print("Nenhuma atualização foi pedida pelo ATLAS neste computador.")
        return 0
    fim = fim_do_registro()
    if estado.get("terminou"):
        if estado.get("codigo") == 0:
            print(f"A última atualização pedida pelo ATLAS terminou bem, há {ha_quanto(estado.get('terminou'))}.\n{TERMINOU_BEM}")
            return 0
        print(f"A última atualização pedida pelo ATLAS parou sem terminar, há {ha_quanto(estado.get('terminou'))} (código {estado.get('codigo')}). "
              f"O fim do que o instalador disse:\n{fim or '(ele não escreveu nada)'}\n{SEM_RESUMIR}")
        return int(estado.get("codigo") or 3)
    if ainda_roda(estado):
        print(continua_sozinha(estado) + (f"\nO fim do que o instalador disse até agora:\n{fim}" if fim else ""))
        return 0
    print(f"A atualização pedida há {ha_quanto(estado.get('comecou'))} foi interrompida no meio (o computador desligou ou o programa foi fechado) e não "
          f"diz mais nada. ATLAS: conte isto ao dono e rode de novo `{PORTA} atualizar --pode`: ela recomeça do começo, e o que já foi atualizado fica "
          "como está." + (f"\nO fim do que o instalador disse:\n{fim}" if fim else ""))
    return 3


def comando_do_instalador(fonte: Path, raiz: Path, pode: bool) -> list[str]:
    return [sys.executable, "-B", str(fonte / "v7" / "03-motor" / "ferramentas" / "instalar.py"), "--atualizar", str(raiz), *(["--pode"] if pode else [])]


def ambiente_do_instalador() -> dict:
    return {**{nome: valor for nome, valor in os.environ.items() if nome != MARCA_DA_SOLTA}, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}


def atualizar_solta(raiz: Path) -> int:
    """(uso da própria porta) O processo solto do terminal: roda o instalador com `--pode`, guarda o que ele escreve, avisa que está vivo a
    cada BATIDA e, no fim, anota como terminou."""
    estado, codigo = ler_o_estado(), 3
    try:
        registro_da_atualizacao().parent.mkdir(parents=True, exist_ok=True)
        with open(registro_da_atualizacao(), "ab") as registro:
            fonte, _marca, motivo = a_fonte(raiz)
            if fonte is None:
                registro.write(("Não atualizei nada. " + motivo + "\n").encode("utf-8"))
            else:
                processo = subprocess.Popen(comando_do_instalador(fonte, raiz, True), stdin=subprocess.DEVNULL, stdout=registro, stderr=subprocess.STDOUT,
                                            env=ambiente_do_instalador())
                while True:
                    try:
                        codigo = processo.wait(timeout=BATIDA)
                        break
                    except subprocess.TimeoutExpired:
                        with contextlib.suppress(OSError):
                            os.utime(estado_da_atualizacao())
    except (OSError, subprocess.SubprocessError) as erro:
        with contextlib.suppress(OSError), open(registro_da_atualizacao(), "ab") as registro:
            registro.write(f"Não atualizei nada: o instalador do Delta-11 não rodou ({type(erro).__name__}: {erro}).\n".encode("utf-8"))
    gravar_o_estado({**estado, "terminou": time.time(), "codigo": codigo})
    return codigo


def soltar_a_atualizacao(raiz: Path) -> subprocess.Popen:
    """Abre a atualização num processo que não é filho do terminal: nova sessão no Mac e no Linux; grupo próprio e sem janela no Windows.
    Nada dela fica preso à saída desta porta (quem chamou recebe o terminal de volta quando a porta termina)."""
    if os.name == "nt":
        solto = {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    else:
        solto = {"start_new_session": True}
    return subprocess.Popen([sys.executable, "-I", "-B", str(Path(__file__).resolve()), "atualizar", "--pode", "--solta"], cwd=raiz,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, MARCA_DA_SOLTA: "1"}, **solto)


def atualizar_de_verdade(raiz: Path) -> int:
    """`atualizar --pode`: solta a atualização e a acompanha por ESPERA_NA_FRENTE. Se ela termina nesse tempo, responde como ela terminou;
    senão, devolve o terminal dizendo que ela segue sozinha e como perguntar depois."""
    estado = ler_o_estado()
    if ainda_roda(estado):
        print("Já há uma atualização do Delta-11 rodando neste computador: não comecei outra.")
        return andamento()
    try:
        registro_da_atualizacao().parent.mkdir(parents=True, exist_ok=True)
        registro_da_atualizacao().write_bytes(b"")
        estado = {"comecou": time.time(), "produto": str(raiz), "terminou": None, "codigo": None}
        gravar_o_estado(estado)
        solta = soltar_a_atualizacao(raiz)
    except (OSError, subprocess.SubprocessError) as erro:
        with contextlib.suppress(OSError):
            gravar_o_estado({**estado, "terminou": time.time(), "codigo": 3})
        print(f"Não atualizei nada: a atualização do Delta-11 não começou ({type(erro).__name__}: {erro}).")
        return 3
    lido, limite = 0, time.monotonic() + espera_na_frente()
    while True:
        lido = mostrar_o_que_chegou(lido)
        estado = ler_o_estado()
        if estado.get("terminou"):
            break
        if solta.poll() is not None:  # o processo solto acabou sem anotar o fim: uma última leitura, e a verdade
            time.sleep(0.3)
            estado = ler_o_estado()
            if not estado.get("terminou"):
                estado = {**estado, "terminou": time.time(), "codigo": solta.returncode or 3}
                gravar_o_estado(estado)
                mostrar_o_que_chegou(lido, ate_o_fim=True)
                print(f"A atualização parou antes de começar o instalador (código {estado['codigo']}). Nada foi mudado por ela. {SEM_RESUMIR}")
                return int(estado["codigo"])
            break
        if time.monotonic() >= limite:
            print(continua_sozinha(estado))
            return 0
        time.sleep(0.2)
    mostrar_o_que_chegou(lido, ate_o_fim=True)
    codigo = int(estado.get("codigo") if estado.get("codigo") is not None else 3)
    if codigo == 0:
        print(TERMINOU_BEM)
    return codigo


def atualizar(raiz: Path, resto: list[str]) -> int:
    """Roda o instalador da pasta de onde este produto recebeu o Delta-11: ele traz a versão nova e faz o computador inteiro. Sem `--pode`,
    o instalador só mostra a lista dos projetos e para (não há teclado aqui); com `--pode`, faz, solto do terminal (`atualizar_de_verdade`);
    `--andamento` diz como está. O que o instalador escreve sai como ele escreveu."""
    if resto == ["--andamento"]:
        return andamento()
    if resto == ["--pode", "--solta"]:
        if os.environ.get(MARCA_DA_SOLTA) != "1":  # só a própria porta abre o processo solto (a trava não deixa agente nenhum pôr variável na linha)
            print("Não rodei: a atualização se pede com `atualizar --pode`.")
            return 2
        return atualizar_solta(raiz)
    pode = resto == ["--pode"]
    if resto and not pode:
        print("Não rodei: a atualização se pede com `atualizar` (mostra a lista dos projetos, sem mudar nada), `atualizar --pode` (depois do \"pode\" do dono) "
              "ou `atualizar --andamento` (diz como está a que foi pedida).")
        return 2
    fonte, _marca, motivo = a_fonte(raiz)
    if fonte is None:
        print("Não atualizei nada. " + motivo)
        return 3
    if pode:
        return atualizar_de_verdade(raiz)
    sys.stdout.flush()
    try:
        feito = subprocess.run(comando_do_instalador(fonte, raiz, False), stdin=subprocess.DEVNULL, env=ambiente_do_instalador())
    except (OSError, subprocess.SubprocessError) as erro:
        print(f"Não atualizei nada: o instalador do Delta-11 não rodou ({type(erro).__name__}: {erro}).")
        return 3
    return feito.returncode


def main(argumentos: list[str]) -> int:
    raiz = Path.cwd()
    if not argumentos:
        print(__doc__)
        return 2
    acao, resto = argumentos[0], argumentos[1:]
    if acao == "testes":
        import testes_remotos
        return testes_remotos.porta(raiz, resto)
    if acao == "laudo":  # o programa do laudo de segurança (laudo.py, ao lado deste)
        import laudo
        return laudo.main(resto, raiz)
    if acao == "disco" and not resto:
        return disco(raiz)
    if acao == "liberar-disco":
        return liberar_disco(raiz, resto)
    if acao == "repositorio" and len(resto) == 1:
        return repositorio(resto[0])
    if acao == "versao":
        return versao(raiz, resto)
    if acao == "atualizar":
        return atualizar(raiz, resto)
    print("Ação que não existe. " + __doc__.split("Uso, na raiz do produto:", 1)[1].split("Nunca imprime", 1)[0])
    return 2


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema (o Windows escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
