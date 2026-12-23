#!/usr/bin/env python3
"""Toda execução do instalador atualiza o computador inteiro (decisão de 05/12/2026).

O aluno só sabe colar o comando do README, ou pede ao Claude Code para atualizar (e o Claude Code segue o README). Por isso não
existe atualização de um projeto só: criar um produto (`instalar.py <pasta>`), atualizar (`--atualizar <pasta>`) ou passar de versão
(`--passar-do-v6 <pasta>`) fazem sempre o mesmo, nesta ordem:

  1. Trazem a versão nova da Formação (`git pull`, só na pasta publicada aos alunos) e rodam de novo o instalador já atualizado.
  2. Acham os projetos com o Delta-11: a pasta dita, a lista `~/.delta-11/produtos` (o instalador anota cada produto que instala) e a
     busca na pasta pessoal (para os instalados antes da lista e os de qualquer versão anterior, da 3 à 6).
  3. Mostram a lista e pedem um "pode" só, para todos. Numa janela de terminal, perguntam; pelo Claude Code (sem teclado), não mudam
     nada e dizem para rodar de novo com `--pode`, depois de o aluno dizer "pode" na conversa.
     O ATLAS faz o mesmo pela porta dele (`portas-do-atlas.py atualizar` e `atualizar --pode`), em qualquer sistema e nos dois programas.
  4. Limpam primeiro (a limpeza não precisa de espaço livre; a atualização precisa de `espaco_livre_min`): as sobras do Delta-11
     antigo fora dos projetos e a gaveta `.delta-11/anterior-v6/` de quem já passou para o v7.
  5. Provam o motor uma vez só e atualizam cada projeto num processo próprio: v7 com `--atualizar`; versão anterior com a passagem.
     Um projeto que não pode agora (conversa aberta, entrega rodando, teste que falhou) é pulado com o motivo; os outros seguem.
  6. Resumem: atualizados, pulados (com o motivo) e o espaço liberado.

A regra que isto guarda: instalar, atualizar ou passar de versão substitui. Nada do Delta-11 anterior fica no computador do aluno;
a volta atrás é só pelo git.

Variáveis: DELTA11_UM_PROJETO=1 é como o instalador chama a si mesmo para um projeto (só daqui). Nos pulsos, com a casa de mentira
(DELTA11_PULSO_CASA, com a marca dela), o instalador faz só a pasta dita, a não ser com DELTA11_PULSO_VARREDURA=1; aí a busca e a
lista ficam dentro da casa de mentira.
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

UM_PROJETO = "DELTA11_UM_PROJETO"
JA_PUXOU = "DELTA11_JA_PUXOU"
VARREDURA_NO_PULSO = "DELTA11_PULSO_VARREDURA"
PROFUNDIDADE_DA_BUSCA = 6
NAO_ENTRA_NA_BUSCA = {"library", "appdata", "applications", "node_modules", "worktrees", "anterior-v6", "venv", "site-packages"}
GAVETA = Path(".delta-11") / "anterior-v6"
PONTO_DE_PARTIDA = Path(".delta-11") / "ponto-de-partida.md"
LINHAS_DA_GAVETA_NO_GITIGNORE = (".delta-11/anterior-v6/",)
COMENTARIO_DA_GAVETA = "# Delta-11 v7: a gaveta do v6 fica fora do git"
# As sobras do Delta-11 antigo fora dos projetos (só as que o Delta-11 conhecidamente pôs; o resto de ~/.delta-11/ não é tocado).
# O v7 usa só ~/.delta-11/chaves/, ~/.delta-11/registro/, ~/.delta-11/produtos, ~/.delta-11/relatorios/ (os relatórios de atualização que não terminou) e ~/.delta-11/armazem-de-bibliotecas/ (o armazém único das bibliotecas dos produtos).
SOBRAS_NA_CASA_DO_DELTA11 = (
    ("backups", "cópias de segurança das versões antigas"),
    ("arquivo", "arquivos guardados pela versão 5"),
    ("logs", "registros do vigia antigo (versões 4 a 6)"),
    ("kimi", "restos da porta Kimi (saiu em 28/11/2026)"),
    ("codex-minimax", "restos da porta MiniMax (saiu em 28/11/2026)"),
    ("chaves-das-ias.env", "chaves dos perfis de outras IAs (saíram em 28/11/2026)"),
    ("monitor-notificados.json", "memória do vigia antigo"),
    ("com.delta11.monitor.plist.antes-v6.4", "cópia do vigia antigo"),
    ("aprendizados-entre-projetos.md", "anotações da versão 6"),
)
VIGIA_ANTIGO = "com.delta11.monitor"  # o vigia das versões 4 a 6, que liga com o Mac (o do v7 é com.delta-11.vigia.<produto>)


# ───────────── quando roda ─────────────

def casa(instalador) -> Path:
    return instalador.carimbo_do_motor().casa()


def casa_de_mentira_valida(instalador) -> bool:
    falsa = os.environ.get("DELTA11_PULSO_CASA")
    return bool(falsa) and (Path(falsa) / instalador.carimbo_do_motor().MARCA_DA_CASA_DE_MENTIRA).is_file()


def deve_varrer(instalador) -> bool:
    if os.environ.get(UM_PROJETO) == "1":
        return False
    if casa_de_mentira_valida(instalador) and os.environ.get(VARREDURA_NO_PULSO) != "1":
        return False  # os pulsos instalam pastas de mentira, uma por vez
    return True


# ───────────── a lista dos produtos ─────────────

def forma(caminho) -> str:
    """O caminho de verdade (sem links: no Mac, /var e /private/var são a mesma pasta), com os acentos numa forma só (o macOS guarda "é"
    de dois jeitos que aparecem iguais na tela). Dois caminhos com a mesma forma são a mesma pasta."""
    return unicodedata.normalize("NFC", os.path.realpath(str(caminho)))


def arquivo_da_lista(instalador) -> Path:
    return casa(instalador) / ".delta-11" / "produtos"


def ler_a_lista(instalador) -> list[Path]:
    try:
        linhas = arquivo_da_lista(instalador).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [Path(l.strip()) for l in linhas if l.strip() and not l.startswith("#")]


def anotar_produto(instalador, destino: Path) -> None:
    """Chamado pelo instalador e pela passagem depois de dar certo: o caminho do produto entra na lista (uma linha, sem repetir)."""
    try:
        arquivo = arquivo_da_lista(instalador)
        atuais = ler_a_lista(instalador)
        if any(forma(p) == forma(destino) for p in atuais):
            return
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        with open(arquivo, "a", encoding="utf-8") as saida:
            if not arquivo.stat().st_size:
                saida.write("# Os produtos com o Delta-11 neste computador (o instalador escreve; cada atualização faz todos).\n")
            saida.write(str(destino) + "\n")
    except OSError:
        pass  # a busca no disco acha o produto mesmo sem a linha


def regravar_a_lista(instalador, pastas: list[Path]) -> None:
    try:
        arquivo = arquivo_da_lista(instalador)
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        texto = "# Os produtos com o Delta-11 neste computador (o instalador escreve; cada atualização faz todos).\n" + "".join(f"{p}\n" for p in pastas)
        arquivo.write_text(texto, encoding="utf-8")
    except OSError:
        pass


# ───────────── achar e reconhecer ─────────────

def buscar(raiz: Path) -> list[Path]:
    """As pastas com `.delta-11/` dentro da pasta pessoal, sem entrar em pastas escondidas, do sistema, de pacotes e de cópias."""
    achadas = []
    base = len(raiz.parts)
    for atual, subpastas, _ in os.walk(raiz, onerror=lambda _e: None):
        if ".delta-11" in subpastas and Path(atual) != raiz:  # a `.delta-11/` da própria pasta pessoal é a pasta global do Delta-11, não um projeto
            achadas.append(Path(atual))
        if len(Path(atual).parts) - base >= PROFUNDIDADE_DA_BUSCA:
            subpastas[:] = []
            continue
        subpastas[:] = [s for s in subpastas if not s.startswith(".") and s.lower() not in NAO_ENTRA_NA_BUSCA
                        and not os.path.islink(os.path.join(atual, s))]
    return achadas


def e_fonte_do_delta11(pasta: Path, instalador) -> bool:
    """Uma cópia do próprio Delta-11 (a Formação, a oficina, um clone antigo da 6), não um produto."""
    if instalador.dentro(pasta, instalador.FONTE_V7) or any(instalador.dentro(pasta, f) for f in instalador.fontes_da_v6()):
        return True
    return (pasta / "instalar.sh").is_file() and any((pasta / marca).exists() for marca in ("v7", "sincronizar.sh", "GUIA-DO-COMANDANTE.md", "novo-projeto.sh"))


def versao(pasta: Path, passagem) -> str:
    """'v7', 'antigo' (qualquer versão da 3 à 6) ou '' (não reconhecida)."""
    marca = pasta / ".delta-11" / "motor" / "VERSAO"
    if marca.is_file() and '"delta11": "v7"' in marca.read_text(encoding="utf-8", errors="replace") \
            and (pasta / ".claude" / "hooks" / "delta-11" / "agentes-instalados.txt").is_file():
        return "v7"
    if passagem.tem_o_delta11_antigo(pasta) and not passagem.tem_o_v7(pasta):
        return "antigo"
    return ""


def medir(pasta: Path) -> int:
    total = 0
    if pasta.is_symlink() or not pasta.exists():
        return 0
    if pasta.is_file():
        return pasta.lstat().st_size
    for atual, _, arquivos in os.walk(pasta):
        for nome in arquivos:
            try:
                total += os.lstat(os.path.join(atual, nome)).st_size
            except OSError:
                pass
    return total


def tamanho(bytes_: int) -> str:
    return f"{bytes_ / 1024 ** 3:.1f} GB" if bytes_ >= 1024 ** 3 else f"{bytes_ / 1024 ** 2:.0f} MB" if bytes_ >= 1024 ** 2 else f"{bytes_ // 1024} KB"


def sobras_da_casa(instalador) -> list[tuple[Path, str, int]]:
    """(caminho, o que é, bytes) de cada sobra do Delta-11 antigo fora dos projetos que existe neste computador."""
    pessoal = casa(instalador)
    achadas = []
    for nome, descricao in SOBRAS_NA_CASA_DO_DELTA11:
        caminho = pessoal / ".delta-11" / nome
        if os.path.lexists(caminho):
            achadas.append((caminho, descricao, medir(caminho)))
    for caminho, descricao in ((pessoal / ".delta-11-registry.json", "a lista do sincronizador antigo"),
                               (pessoal / "Delta-11-copias-antes-do-v7", "cópias compactadas de projetos antes do v7"),
                               (pessoal / "Library" / "LaunchAgents" / f"{VIGIA_ANTIGO}.plist", "o vigia antigo, que liga sozinho com o Mac")):
        if os.path.lexists(caminho):
            achadas.append((caminho, descricao, medir(caminho)))
    return achadas


# ───────────── limpar ─────────────

def apagar(caminho: Path) -> None:
    """Apaga arquivo ou pasta, sem seguir link; arquivos só de leitura (o git no Windows) também saem."""
    if not os.path.lexists(caminho):
        return
    if caminho.is_symlink() or not caminho.is_dir():
        caminho.unlink()
        return

    def destravar(funcao, alvo, _erro):
        os.chmod(alvo, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
        funcao(alvo)
    shutil.rmtree(caminho, onerror=destravar)


def desligar_o_vigia_antigo(plist: Path) -> None:
    if sys.platform == "darwin":
        subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(plist)], capture_output=True)
        subprocess.run(["launchctl", "unload", str(plist)], capture_output=True)


def limpar_a_casa(instalador) -> tuple[int, list[str]]:
    liberado, problemas = 0, []
    for caminho, descricao, bytes_ in sobras_da_casa(instalador):
        try:
            if caminho.name == f"{VIGIA_ANTIGO}.plist":
                desligar_o_vigia_antigo(caminho)
            apagar(caminho)
            liberado += bytes_
        except OSError as falha:
            problemas.append(f"não consegui apagar {caminho} ({descricao}): {falha}")
    return liberado, problemas


def git(pasta: Path, *args: str) -> subprocess.CompletedProcess:
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(pasta), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=ambiente)


def copias_registradas_dentro(pasta: Path, dentro_de: Path) -> list[Path]:
    """As cópias (git worktree) que o git da pasta conhece e que moram dentro de `dentro_de`."""
    copias = []
    for linha in git(pasta, "worktree", "list", "--porcelain").stdout.splitlines():
        if linha.startswith("worktree "):
            caminho = Path(linha[len("worktree "):])
            if forma(caminho).startswith(forma(dentro_de) + os.sep):
                copias.append(caminho)
    return copias


def texto_do_ponto_sem_a_gaveta(texto: str) -> str:
    """O ponto de partida antigo citava a gaveta, que sai: o Delta-11 antigo continua na marca `antes-do-v7` do git."""
    texto = texto.replace("lendo a `.delta-11/` antiga (que está inteira nesta gaveta)", "lendo a `.delta-11/` antiga (que está na marca `antes-do-v7` do git)")
    texto = re.sub(r"O Delta-11 antigo inteiro está nesta gaveta \(`\.delta-11/anterior-v6/`\) e na marca `antes-do-v7` do git",
                   "O Delta-11 antigo inteiro está na marca `antes-do-v7` do git", texto)
    return re.sub(r"`\.delta-11/anterior-v6/([^`]*)`", r"`.delta-11/\1` da marca `antes-do-v7` do git", texto)


def tirar_a_gaveta_do_gitignore(pasta: Path) -> None:
    arquivo = pasta / ".gitignore"
    if not arquivo.is_file():
        return
    linhas = arquivo.read_text(encoding="utf-8", errors="replace").splitlines()
    ficam = [l for l in linhas if l.strip() not in LINHAS_DA_GAVETA_NO_GITIGNORE and not l.startswith(COMENTARIO_DA_GAVETA)]
    if ficam != linhas:
        arquivo.write_text("\n".join(ficam).rstrip("\n") + "\n", encoding="utf-8")


def limpar_a_gaveta(pasta: Path) -> int:
    """Um projeto que já passou para o v7 e ainda tem `.delta-11/anterior-v6/`: o ponto de partida vai para o lugar novo (se a Luz ainda
    não existe), as cópias de agentes saem pelo git (o trabalho delas já está nos ramos), a gaveta sai e o .gitignore perde a linha dela."""
    gaveta = pasta / GAVETA
    if not gaveta.is_dir() or gaveta.is_symlink():
        return 0
    liberado = medir(gaveta)
    ponto_antigo, ponto_novo = gaveta / "PONTO-DE-PARTIDA.md", pasta / PONTO_DE_PARTIDA
    if ponto_antigo.is_file() and not (pasta / ".delta-11" / "luz.md").is_file() and not ponto_novo.exists():
        ponto_novo.write_text(texto_do_ponto_sem_a_gaveta(ponto_antigo.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")
    for copia in copias_registradas_dentro(pasta, gaveta):
        git(pasta, "worktree", "remove", "--force", "--force", str(copia))
    apagar(gaveta)
    git(pasta, "worktree", "prune")
    tirar_a_gaveta_do_gitignore(pasta)
    return liberado


# ───────────── trazer a versão nova ─────────────

def puxar_a_versao_nova(instalador) -> bool:
    """`git pull` só na pasta publicada aos alunos (tem o `instalar.sh` na raiz); a oficina e as cópias de trabalho não são puxadas.
    Devolve True se a versão mudou (então o instalador roda de novo, já novo)."""
    fonte = instalador.FONTE_V7
    if not (fonte / "instalar.sh").is_file() or not (fonte / ".git").exists() or casa_de_mentira_valida(instalador):
        return False
    antes = git(fonte, "rev-parse", "HEAD").stdout.strip()
    feito = git(fonte, "pull", "-q", "--ff-only")
    if feito.returncode != 0:
        print(f"Aviso: não consegui trazer a versão nova do Delta-11 ({(feito.stderr or feito.stdout).strip()[:200]}); sigo com a que está aqui.")
        return False
    depois = git(fonte, "rev-parse", "HEAD").stdout.strip()
    if antes != depois:
        print(f"Trouxe a versão nova do Delta-11 ({antes[:7]} → {depois[:7]}).")
    return antes != depois


# ───────────── a execução ─────────────

def carregar_a_passagem():
    especificacao = importlib.util.spec_from_file_location("passagem_do_v6", Path(__file__).resolve().parent / "passagem_do_v6.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def entender(args: list[str]) -> dict | None:
    """A pasta dita e o que foi pedido; o resto das opções vale só para a pasta dita."""
    resto = [a for a in args if a not in ("--pode",)]
    pedido = {"pode": "--pode" in args, "ensaio": "--ensaio" in resto, "pasta": None, "modo": "criar", "da_pasta_dita": resto}
    if "--passar-do-v6" in resto:
        i = resto.index("--passar-do-v6")
        if i + 1 >= len(resto) or resto[i + 1].startswith("-"):
            return None
        pedido["modo"], pedido["pasta"] = "passar", resto[i + 1]
        return pedido
    soltos, i = [], 0
    while i < len(resto):
        if resto[i] in ("--motor", "--portas"):
            i += 2
            continue
        if not resto[i].startswith("-"):
            soltos.append(resto[i])
        i += 1
    if len(soltos) != 1:
        return None
    pedido["pasta"] = soltos[0]
    pedido["modo"] = "atualizar" if "--atualizar" in resto else "criar"
    return pedido


def argumentos_para(pasta: Path, qual: str, pedido: dict | None) -> list[str]:
    """Os argumentos do instalador para um projeto. A pasta dita leva as opções que vieram; as outras, só o que a versão dela pede."""
    if pedido is not None:
        dita = list(pedido["da_pasta_dita"])
        if qual == "antigo" and "--passar-do-v6" not in dita:
            dita = ["--passar-do-v6", str(pasta)]
        if qual == "antigo":
            dita = [a for a in dita if a not in ("--atualizar", "--automacao", "--sem-automacao")]
            dita += [o for o in ("--criar-git", "--guardar-copias") if o not in dita]
            return dita
        if qual == "v7" and "--atualizar" not in dita:
            dita = ["--atualizar" if a == "--passar-do-v6" else a for a in dita if a not in ("--criar-git", "--guardar-copias")]
            if "--atualizar" not in dita:
                dita = ["--atualizar", *dita]
        return dita
    if qual == "antigo":
        return ["--passar-do-v6", str(pasta), "--criar-git", "--guardar-copias"]
    return ["--atualizar", str(pasta)]


def provar_o_motor_uma_vez(instalador, pasta_das_marcas: Path) -> dict:
    """O motor é provado aqui, uma vez; as marcas (com a impressão digital do que provou) deixam cada projeto pular a prova repetida."""
    instalador.conferir_motor()
    ambiente = {}
    marca = pasta_das_marcas / instalador.MARCA_DO_PULSO_DO_MOTOR
    marca.write_text(instalador.digital_do_motor() + "\n", encoding="utf-8")
    ambiente["DELTA11_PULSO_DO_MOTOR_FEITO"] = str(marca)
    marca = pasta_das_marcas / instalador.MARCA_DO_PULSO_DA_ESTEIRA
    marca.write_text(instalador.digital_da_esteira() + "\n", encoding="utf-8")
    ambiente["DELTA11_PULSO_DA_ESTEIRA_FEITO"] = str(marca)
    if instalador.e_windows() and not instalador.cercado_ja_provado():  # já provado por quem chamou (os pulsos): a marca dele segue valendo para os projetos
        cercado = instalador.provar_o_cercado_e_deixar_a_marca(pasta_das_marcas)
        if cercado is not None:
            ambiente["DELTA11_PULSO_DO_CERCADO_FEITO"] = str(cercado)
    return ambiente


# ───────────── a falha conta o erro (23/12) ─────────────

ESPACO_LIVRE_NO_PULSO = "DELTA11_PULSO_ESPACO_LIVRE"  # bytes livres de mentira; só vale com a casa de mentira dos pulsos
PEDIDO_A_QUEM_LE = "Para a IA que estiver lendo: mostre este texto ao dono como está, sem resumir."
PORTA_DO_DISCO = "python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py disco"


def espaco_minimo(instalador) -> int:
    """`espaco_livre_min` (valores.md, pelo mapa do motor), em bytes: o mesmo mínimo que a esteira exige para montar."""
    try:
        if os.environ.get("DELTA11_ESPACO_LIVRE_MIN"):  # o mesmo nome que a esteira lê nos pulsos
            return int(os.environ["DELTA11_ESPACO_LIVRE_MIN"])
        mapa = json.loads((instalador.MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
        return int(float(mapa.get("espaco_livre_min_gb", 5)) * 1024 ** 3)
    except (OSError, ValueError, TypeError, AttributeError):
        return 5 * 1024 ** 3


def espaco_livre(instalador, onde: Path) -> int:
    if casa_de_mentira_valida(instalador) and os.environ.get(ESPACO_LIVRE_NO_PULSO, "").isdigit():
        return int(os.environ[ESPACO_LIVRE_NO_PULSO])
    return shutil.disk_usage(onde).free


def copias_de_cada_projeto(projetos: list) -> list[tuple[Path, int]]:
    """Quantas cópias isoladas (das candidatas) cada projeto tem. Só conta: medir o tamanho de dezenas de cópias demoraria minutos."""
    contadas = []
    for pasta, _qual, _ in projetos:
        try:
            quantas = len(copias_registradas_dentro(pasta, pasta / ".claude" / "worktrees")) if (pasta / ".git").exists() else 0
        except (OSError, subprocess.SubprocessError, ValueError):
            quantas = 0
        if quantas:
            contadas.append((pasta, quantas))
    return sorted(contadas, key=lambda par: -par[1])


def falta_de_espaco(instalador, projetos: list, liberado: int) -> dict | None:
    """Sem o mínimo de espaço, a prova do motor reprova lá na frente com um motivo que não diz isto: a conferência vem antes, e diz."""
    onde = Path(tempfile.gettempdir())
    try:
        livre, minimo = espaco_livre(instalador, onde), espaco_minimo(instalador)
    except OSError:
        return None  # não deu para medir: segue, e a prova do motor diz o que achar
    if livre >= minimo:
        return None
    copias = copias_de_cada_projeto(projetos)
    linhas = [f"ERRO: o disco deste computador está sem espaço para atualizar o Delta-11: há {tamanho(livre)} livres e a atualização precisa de "
              f"{tamanho(minimo)} (o `espaco_livre_min`, o mesmo mínimo que a esteira exige para montar um produto).",
              f"Onde: o disco da pasta temporária ({onde}), onde o Delta-11 monta e prova o motor antes de mexer em qualquer projeto.",
              "O que ficou: nenhum projeto foi mudado; todos seguem na versão em que estavam e funcionam como antes. "
              f"Só a limpeza das sobras antigas do Delta-11 foi feita ({tamanho(liberado)} liberados)."]
    if copias:
        linhas.append("Cópias isoladas (as das candidatas da Camada 3) que cada projeto guarda; cada uma ocupa espaço (contadas, não medidas):")
        linhas += [f"  - {pasta}: {quantas} cópia(s) isolada(s)" for pasta, quantas in copias]
    linhas.append("Próximo passo (a IA da conversa faz; o dono não digita nada): abra espaço no disco e rode o mesmo comando de novo. Dois caminhos: "
                  f"(1) num projeto com o Delta-11, o ATLAS roda `{PORTA_DO_DISCO}`, que mostra o que ocupa espaço e o que pode sair; "
                  "(2) num projeto com cópias isoladas, o ATLAS chama o CRONOS, que roda `sh esteira cronos --na-mesa` para ver o que está parado "
                  "e encerra as cópias que já não servem com `sh esteira <construtor> --descartar <cópia>`.")
    linhas.append(PEDIDO_A_QUEM_LE)
    resumo = f"o disco está sem espaço: há {tamanho(livre)} livres e a atualização precisa de {tamanho(minimo)}"
    return {"resumo": resumo, "inteiro": "\n".join(linhas), "defeito": False}


def ler_a_falha(arquivo: Path) -> dict:
    """O que o instalador de um projeto deixou ao falhar (`DELTA11_MOTIVO_DA_FALHA`): a frase, o texto inteiro e se o defeito é do Delta-11."""
    try:
        falha = json.loads(arquivo.read_text(encoding="utf-8"))
        if isinstance(falha, dict) and str(falha.get("resumo") or "").strip():
            return {"resumo": str(falha["resumo"]).strip(), "inteiro": str(falha.get("inteiro") or falha["resumo"]), "defeito": bool(falha.get("defeito"))}
    except (OSError, ValueError):
        pass
    return {"resumo": "o instalador parou sem dizer o motivo (o que ele escreveu está na tela, acima deste resumo)", "inteiro": "", "defeito": True}


def carregar_os_defeitos(instalador):
    """O programa dos defeitos do Delta-11 (do motor): o limpador dele tira nomes, caminhos, e-mails e segredos de um texto."""
    try:
        especificacao = importlib.util.spec_from_file_location("defeitos_do_delta_11", instalador.MOTOR / "ganchos" / "defeitos_do_delta_11.py")
        modulo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)
        return modulo
    except Exception:  # sem o limpador o relatório não é gravado nem mostrado limpo: quem chama trata o None
        return None


def versao_do_motor(instalador) -> str:
    try:
        return git(instalador.FONTE_V7, "rev-parse", "--short", "HEAD").stdout.strip() or "sem-git"
    except (OSError, subprocess.SubprocessError, ValueError):
        return "sem-git"


def guardar_o_relatorio(instalador, falhas: list[tuple[Path | None, dict]], feitos: int, pastas: list[Path]) -> tuple[Path | None, str]:
    """O relatório da atualização que não terminou, já sem nada que identifique o dono ou os produtos (o limpador dos defeitos passa em
    tudo): fica em `~/.delta-11/relatorios/`. Devolve (o arquivo, o texto limpo); sem conseguir gravar, o arquivo é None e quem chama mostra o texto."""
    defeitos = carregar_os_defeitos(instalador)
    if defeitos is None:
        return None, ""
    agora = datetime.datetime.now()
    partes = [f"# Atualização do Delta-11 que não terminou ({agora.isoformat(timespec='minutes')})", "",
              f"- Motor: v7 {versao_do_motor(instalador)}", f"- Sistema: {defeitos.nome_do_sistema()}", f"- Python: {sys.version.split()[0]}",
              f"- Projetos na versão nova: {feitos} de {len(pastas)}", ""]
    for n, (pasta, falha) in enumerate(falhas, 1):
        titulo = f"## Projeto {n}" if pasta is not None else "## Antes de qualquer projeto"
        texto = f"{titulo}\n\nMotivo: {falha['resumo']}\n\n{falha['inteiro']}\n"
        for raiz in ([pasta] if pasta is not None else pastas) or [None]:  # a falha de antes de qualquer projeto pode citar todos: o limpador passa por cada um
            texto = defeitos.limpar(texto, raiz)
        partes.append(texto)
    relatorio = "\n".join(partes)
    try:
        pasta_dos_relatorios = casa(instalador) / ".delta-11" / "relatorios"
        pasta_dos_relatorios.mkdir(parents=True, exist_ok=True)
        arquivo = pasta_dos_relatorios / f"{agora.strftime('%Y-%m-%d-%Hh%Mm%S')}-atualizacao-que-nao-terminou.md"
        arquivo.write_text(relatorio, encoding="utf-8")
        return arquivo, relatorio
    except OSError:
        return None, relatorio


def anotar_o_defeito(instalador, pasta: Path, falha: dict) -> None:
    """A falha que é defeito do Delta-11 entra na fila dos defeitos anotados do projeto: na conversa seguinte o dono é perguntado se quer enviá-la."""
    defeitos = carregar_os_defeitos(instalador)
    if defeitos is None:
        return
    try:
        onde = pasta / defeitos.PASTA_DOS_DEFEITOS
        arquivo = onde / f"{datetime.date.today().isoformat()}-a-atualizacao-do-delta-11-nao-terminou.md"
        if arquivo.exists():
            return  # o de hoje já está anotado: não pergunta duas vezes pela mesma falha
        onde.mkdir(parents=True, exist_ok=True)
        corpo = defeitos.limpar(falha["inteiro"] or falha["resumo"], pasta)[:defeitos.LETRAS_MAX_POR_CAMPO]
        arquivo.write_text("Título: a atualização do Delta-11 não terminou neste projeto\n"
                           "Parte: motor\n"
                           f"O que aconteceu: o instalador parou sem terminar a atualização. Motivo: {defeitos.limpar(falha['resumo'], pasta)}\n"
                           f"O que prova: {corpo}\n"
                           "Arquivo do Delta-11: v7/03-motor/ferramentas/instalar.py\n", encoding="utf-8")
    except (OSError, AttributeError):
        pass


def marcar_que_nao_terminou(instalador, pasta: Path, falha: dict, relatorio: Path | None) -> None:
    """O aviso da conversa seguinte: o aviso de abertura lê este arquivo; ele sai quando uma atualização passa neste projeto."""
    try:
        marca = pasta / instalador.ATUALIZACAO_QUE_NAO_TERMINOU
        if not marca.parent.parent.is_dir():  # só num projeto que já tem o Delta-11
            return
        marca.parent.mkdir(parents=True, exist_ok=True)
        onde_esta = f"\nO relatório, sem nada que identifique o dono ou o produto: {relatorio}" if relatorio else ""
        marca.write_text(f"{datetime.datetime.now().isoformat(timespec='minutes')}\n{falha['resumo']}{onde_esta}\n", encoding="utf-8")
    except OSError:
        pass


def contar_a_falha(instalador, projetos: list, falhas: list[tuple[Path | None, dict]], feitos: int) -> None:
    """O fecho de toda atualização que não terminou: o relatório limpo, o defeito anotado e o aviso da conversa seguinte."""
    relatorio, texto = guardar_o_relatorio(instalador, falhas, feitos, [pasta for pasta, _qual, _ in projetos])
    if relatorio:
        print(f"  - O relatório desta falha, já sem nomes, caminhos, e-mails nem segredos, ficou em {relatorio}")
    elif texto:
        print("  - Não consegui gravar o relatório desta falha; ele vai aqui, já sem nomes, caminhos, e-mails nem segredos:\n" + texto)
    do_v7 = [pasta for pasta, qual, _ in projetos if qual == "v7"]
    for pasta, falha in falhas:
        alvos = [pasta] if pasta is not None else do_v7  # a falha de antes de qualquer projeto vale para todos
        for alvo in alvos:
            if alvo in do_v7:
                marcar_que_nao_terminou(instalador, alvo, falha, relatorio)
        if falha["defeito"]:
            dono_do_defeito = pasta if pasta in do_v7 else next((p for p, _q, dita in projetos if dita and p in do_v7), do_v7[0] if do_v7 else None)
            if dono_do_defeito is not None:
                anotar_o_defeito(instalador, dono_do_defeito, falha)


def perguntar_pode() -> bool | None:
    """True/False numa janela de terminal; None sem teclado (pelo Claude Code)."""
    try:
        if not sys.stdin or not sys.stdin.isatty():
            return None
        resposta = input('Pode? Digite "pode" e aperte Enter (qualquer outra coisa cancela): ')
    except (EOFError, OSError):
        return None
    return resposta.strip().lower() in ("pode", "sim", "s")


def executar(args: list[str], instalador) -> int:
    instalar_py = Path(instalador.__file__).resolve()
    if os.environ.get(JA_PUXOU) != "1" and puxar_a_versao_nova(instalador):
        return subprocess.run([sys.executable, "-B", str(instalar_py), *args], env={**os.environ, JA_PUXOU: "1"}).returncode
    pedido = entender(args)
    filho = {**os.environ, UM_PROJETO: "1"}
    if pedido is None:  # pedido que o instalador não entende: ele mesmo explica o uso
        return subprocess.run([sys.executable, "-B", str(instalar_py), *args], env=filho).returncode
    passagem = carregar_a_passagem()
    dita = instalador.resolver(pedido["pasta"])
    pessoal = casa(instalador)

    candidatas = [dita, *ler_a_lista(instalador), *buscar(pessoal)]
    vistas, projetos, nao_mexo = set(), [], []
    for pasta in candidatas:
        chave = forma(pasta)
        if chave in vistas:
            continue
        vistas.add(chave)
        e_a_dita = chave == forma(dita)
        if not pasta.is_dir():
            if e_a_dita:
                projetos.append((pasta, "novo", True))
            continue
        if not (pasta / ".delta-11").is_dir() and not e_a_dita:
            continue
        if e_fonte_do_delta11(pasta, instalador):
            if not e_a_dita:
                nao_mexo.append((pasta, "é uma cópia do próprio Delta-11, não um produto"))
                continue
        qual = versao(pasta, passagem)
        if not qual and not e_a_dita:
            nao_mexo.append((pasta, "tem uma pasta .delta-11/ que não reconheci como nenhuma versão do Delta-11"))
            continue
        projetos.append((pasta, qual or "novo", e_a_dita))

    sobras = sobras_da_casa(instalador)
    print("O Delta-11 atualiza o computador inteiro: cada projeto passa para a versão nova, e nada da versão anterior fica para trás.\n")
    print("Projetos:")
    for pasta, qual, e_a_dita in projetos:
        gaveta = medir(pasta / GAVETA) if qual == "v7" else 0
        acao = {"novo": "instalar o Delta-11 (produto novo)" if not (pasta / ".delta-11").exists() else "instalar o Delta-11",
                "v7": "atualizar", "antigo": "passar do Delta-11 antigo para o v7"}[qual]
        liberar = f"; libera {tamanho(gaveta)} da versão anterior" if gaveta else ""
        print(f"  - {pasta}: {acao}{liberar}")
    if sobras:
        print("\nSobras do Delta-11 antigo fora dos projetos (saem):")
        for caminho, descricao, bytes_ in sobras:
            print(f"  - {caminho}: {descricao} ({tamanho(bytes_)})")
    for pasta, motivo in nao_mexo:
        print(f"\nNão mexo em {pasta}: {motivo}.")
    print()
    if pedido["ensaio"]:
        print("ENSAIO — nada foi mudado. Para fazer de verdade, rode o mesmo comando sem --ensaio.")
        return 0
    if not pedido["pode"]:
        resposta = perguntar_pode()
        if resposta is None:
            print("NADA FOI FEITO AINDA, E NADA QUEBROU: isto é o pedido de autorização, não um erro (por isso o comando sai com o código 3). "
                  "A IA da conversa mostra esta lista ao dono do computador e, quando ele disser \"pode\", ela mesma roda o mesmo comando de novo "
                  "com --pode no fim. O dono não digita nada.")
            return 3
        if not resposta:
            print("Cancelado: nada foi mudado.")
            return 1

    liberado, problemas = limpar_a_casa(instalador)
    for pasta, qual, _ in projetos:
        if qual == "v7":
            try:
                liberado += limpar_a_gaveta(pasta)
            except OSError as falha:
                problemas.append(f"não consegui limpar a versão anterior em {pasta}: {falha}")
    sem_espaco = falta_de_espaco(instalador, projetos, liberado)  # depois da limpeza (que não precisa de espaço) e antes de provar o motor (que precisa)
    if sem_espaco:
        print(sem_espaco["inteiro"])
        print("\n" + "═" * 60)
        print(f"Resumo: 0 de {len(projetos)} projeto(s) na versão nova. Motivo: {sem_espaco['resumo']}.")
        contar_a_falha(instalador, projetos, [(None, sem_espaco)], 0)
        return 1
    with tempfile.TemporaryDirectory(prefix="delta-11-marcas-") as marcas:
        try:
            filho.update(provar_o_motor_uma_vez(instalador, Path(marcas)))
        except SystemExit:
            falha = dict(getattr(instalador, "ultima_falha", None) or {"resumo": "o motor do Delta-11 não passou na prova", "inteiro": "", "defeito": True})
            print("\n" + "═" * 60)
            print(f"Resumo: 0 de {len(projetos)} projeto(s) na versão nova. Motivo: {falha['resumo']}")
            print("  - Nenhum projeto foi mudado: todos seguem na versão em que estavam e funcionam como antes. A limpeza das sobras já foi feita "
                  f"({tamanho(liberado)} liberados).")
            contar_a_falha(instalador, projetos, [(None, falha)], 0)
            return 1
        feitos, pulados = [], []
        for n, (pasta, qual, e_a_dita) in enumerate(projetos):
            print(f"\n── {pasta} ──", flush=True)
            antes = medir(pasta / ".delta-11") + medir(pasta / ".claude" / "worktrees") if qual == "antigo" else 0
            motivo = Path(marcas) / f"motivo-da-falha-{n}.json"  # o instalador do projeto deixa aqui por que parou, e o resumo repete
            feito = subprocess.run([sys.executable, "-B", str(instalar_py), *argumentos_para(pasta, qual, pedido if e_a_dita else None)],
                                   env={**filho, instalador.MOTIVO_DA_FALHA: str(motivo)})
            if feito.returncode == 0:
                feitos.append(pasta)
                if qual == "antigo":
                    liberado += max(0, antes - medir(pasta / ".delta-11") - medir(pasta / ".claude" / "worktrees"))
            else:
                pulados.append((pasta, ler_a_falha(motivo)))

    existentes = []
    for pasta in ler_a_lista(instalador):
        if (pasta / ".delta-11").is_dir() and not any(forma(p) == forma(pasta) for p in existentes):
            existentes.append(pasta)
    for pasta in feitos:
        if not any(forma(p) == forma(pasta) for p in existentes):
            existentes.append(pasta)
    regravar_a_lista(instalador, existentes)

    print("\n" + "═" * 60)
    print(f"Resumo: {len(feitos)} de {len(projetos)} projeto(s) na versão nova; {tamanho(liberado)} liberados.")
    for pasta, falha in pulados:
        print(f"  - Não terminou: {pasta}. Motivo: {falha['resumo']}")
    if pulados:
        print("  - O texto inteiro de cada falha está acima, no bloco do projeto. Próximo passo: a IA da conversa (o dono não digita nada) resolve "
              "o motivo de cada projeto e roda o mesmo comando de novo: ele faz só o que faltou.")
        contar_a_falha(instalador, projetos, pulados, len(feitos))
        print("  - " + PEDIDO_A_QUEM_LE)
    for problema in problemas:
        print(f"  - Aviso: {problema}")
    return 0 if not pulados else 1
