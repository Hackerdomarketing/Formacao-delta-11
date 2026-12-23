#!/usr/bin/env python3
"""Trava do Delta-11 v7: o programa de agentes a chama antes de toda ferramenta que escreve, lê, usa o terminal, chama
agente, manda mensagem, pesquisa na internet ou usa uma ferramenta de fora (o navegador e os programas do computador).

Lê pelo tradutor (motor.py: o programa é o dito no fim do comando, como `trava.py claude-code`) qual agente age, com
qual ferramenta e em quais arquivos, e confere no mapa lugares.json (que mora ao lado deste arquivo, em
.claude/hooks/delta-11/, área que nenhum papel escreve e que a caixa de areia protege). Sai com 0 para deixar e com 2
para barrar, explicando o motivo. Sem programa dito, barra. Qualquer erro barra: no Claude Code, a configuração a chama
com "onFailure": "block", então nem um script ausente libera.
O disco do Mac e o do Windows não diferenciam maiúsculas: a trava também não, em sistema nenhum.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
import subprocess
import re
import tempfile
import shlex
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import registro_de_cronos as reg  # noqa: E402
import motor  # noqa: E402
TEMPORARIO = r"(?:/dev/null|/tmp/|\"?\$\{?TMPDIR)"
COMANDO_QUE_GRAVA = r"(?<![-\w.])(cp|mv|rm|ln|mkdir|touch|chmod|truncate|dd|patch|rsync|tee|unzip|wget|(?<![\w-]\s)install)(?=\s|$)(?!\s+(?:-\w+\s+)*" + TEMPORARIO + r")"
# Gravar pelo terminal: redirecionamento (também 2> e &>) para fora do temporário, edição no lugar, comando que grava,
# e programas de linguagem que abrem arquivo para escrita. O texto entre aspas (o que o comando manda) não conta,
# salvo o código de um programa de linguagem, que é conferido inteiro.
REDIRECIONA = re.compile(r"(?:^|[^<>&=-])(?:\d|&)?>>?(?!&)(?!=)(?!\s*" + TEMPORARIO + r")(?!\s*\d)")
GRAVA_PELO_TERMINAL = re.compile(r"\bsed\s+(-[a-zA-Z]*\s+)*-i|\bperl\s+(-[a-zA-Z]*\s+)*-i|\bcurl\b[^|;&]*\s-(o|O|-output)\b"
                                 r"|\btar\b[^|;&]*\s-?[a-zA-Z]*x|" + COMANDO_QUE_GRAVA)
SAIDA_DE_CURL_NO_TEMPORARIO = re.compile(r"\s-(o|O|-output)\s*" + TEMPORARIO)
PROGRAMA_QUE_GRAVA = re.compile(r"open\([^)]*['\"][wax+]b?['\"]|mode\s*=\s*['\"][wax+]|write_text|write_bytes|writeFile|appendFile|createWriteStream"
                               r"|fs\.write|shutil\.|os\.(remove|rename|unlink|system|symlink|link)|\bsymlink|subprocess|child_process|execSync|spawnSync")
GIT_QUE_MUDA = re.compile(r"(?:^|[;&|(\n]\s*|(?:sh|bash|zsh|dash)\s+-\w*c\w*\s+)(?:\w+=\S*\s+)*(?:(?:env|exec|nohup|time|command|sudo)\s+)*git\b[^|;&]*?\s(add|commit|merge|push|pull|reset|checkout|restore|rm|mv|stash(?!\s+(?:list|show))|rebase|cherry-pick|revert|apply|am|clean"
                          r"|switch|tag|branch\s+-[dDfmM]|worktree\s+(add|remove|move|prune)|config|init|update-ref|commit-tree|read-tree|update-index|gc|filter-branch)\b")
GIT_QUE_MOSTRA_HISTORIA = re.compile(r"\bgit\b[^|;&]*?\s(log|show|diff|blame|grep|cat-file|archive|reflog|clone|bundle|fast-export)\b")
LE_O_QUE_NAO_E_DELE = re.compile(r"(?<![\w-])\.del(?:t|\*|\?|\[)|(?:^|(?<=[\s/=]))\.[\w-]{0,8}[*?\[]|(?<![\w-])\.git(?![\w-])", re.IGNORECASE)
ARGUMENTO = r"(?:'[^']*'|\"[^\"$`]*\"|[^\s;&|<>`$()'\"]+)"
ESTEIRA_SOZINHA = re.compile(r"sh esteira" + r"(?: " + ARGUMENTO + r")+")  # caminho com ( ou $ vai entre aspas
# Rodar um programa: no começo de um comando da linha (depois de variáveis e de env, exec, nohup...). Ler, mudar a
# permissão ou procurar o arquivo (cat esteira, chmod +x esteira, git diff esteira) não é rodar.
COMECO_DE_COMANDO = r"(?:^|[;&|(\n]\s*|(?:sh|bash|zsh|dash)\s+-\w*c\w*\s+)(?:\w+=\S*\s+)*(?:(?:env|exec|nohup|time|command|builtin|nice|sudo)\s+(?:-\w+\s+)*)*"
CHAMA_A_ESTEIRA = re.compile(COMECO_DE_COMANDO + r"(?:(?:sh|bash|zsh|dash|python3?|py)\s+(?:-\w+\s+)*)?(?:\S*/)?esteira(?:\.py)?(?=\s|$)")  # o esteira.py do motor, chamado direto, também é "rodar a esteira"
CHAMA_A_CAIXA = re.compile(COMECO_DE_COMANDO + r"(?:python3?(?:\.\d+)?\s+(?:-\w+\s+)*)?\S*caixa-do-produto\.py(?=\s|$)")
CHAMA_O_CONTEXT7 = re.compile(r"(?:^|[;&|(]\s*|\b(?:npx|bunx)\s+(?:-\S+\s+)*|\bpnpm\s+(?:dlx|exec)\s+|\bnpm\s+(?:exec|x)\s+(?:-\S+\s+)*)(?:ctx7|@upstash/context7-mcp)(?:@\S+)?(?=\s|$)", re.IGNORECASE)
PREPARA_AS_PECAS = re.compile(r"caixa-do-produto\.py\s+(?:(?:olhar|--raiz\s+\S+)\s+)*pecas(?=\s|$)")
COPIA_PARA_A_AMOSTRA = re.compile(r"caixa-do-produto\.py\s+(?:(?:olhar|--raiz\s+\S+)\s+)*amostra(?=\s|$)")
CHAMA_A_TELA = re.compile(COMECO_DE_COMANDO + r"(?:python3?(?:\.\d+)?\s+(?:-\w+\s+)*)?\S*tela-do-app\.py(?=\s|$)")
CHAMA_AS_PORTAS = re.compile(COMECO_DE_COMANDO + r"(?:python3?(?:\.\d+)?\s+(?:-\w+\s+)*)?\S*portas-do-atlas\.py(?=\s|$)")
BUSCA = re.compile(r"\b(grep|egrep|rg|ag|ack|find|ls)\b([^|;&]*)")
CAMINHO_AMPLO = {".", "./", "/", "~", "~/", "..", "../", "*", "./*", "**", ".*", "./.*"}
# A busca em tudo no PowerShell (19/12): `Get-ChildItem -Recurse | Select-String`, `Select-String -Path *` e `findstr /s` também passam
# pelo `.env` (no Windows o nome com ponto não fica escondido).
LE_DO_QUE_SE_LISTOU = re.compile(r"(?i)\|\s*(?:select-string|sls|get-content|gc|cat|type)\b")
TODOS_OS_ARQUIVOS_NO_WINDOWS = re.compile(r"(?i)\b(?:select-string|sls|get-content|gc)\b[^|;&]*?(?:-path\s+|-literalpath\s+|\s)['\"]?(?:\.[\\/])?\*(?:\.\*)?['\"]?(?=\s|$|[|;&])")
FINDSTR_EM_TUDO = re.compile(r"(?i)\bfindstr\b(?=[^|;&]*\s/s\b)")


def busca_ampla_no_windows(comando: str) -> bool:
    """A busca do PowerShell que passa por todos os arquivos da raiz (e por isso pelos segredos)."""
    lista_em_tudo = False
    for trecho in re.split(r"[|;&]", comando):
        palavras = trecho.split()
        if not palavras or palavras[0].lower() not in ("get-childitem", "gci", "dir", "ls"):
            continue
        opcoes = [x.lower() for x in palavras[1:] if x.startswith("-")]
        if not any(o in ("-r", "-recurse") for o in opcoes):
            continue
        pastas, valor_de = [], ""
        for x in palavras[1:]:
            if valor_de:  # o valor da opção anterior: pasta só se a opção era o -Path
                if valor_de in ("-path", "-literalpath"):
                    pastas.append(x.strip("'\""))
                valor_de = ""
            elif x.lower() in ("-path", "-literalpath", "-filter", "-include", "-exclude", "-depth", "-attributes"):
                valor_de = x.lower()
            elif not x.startswith("-"):
                pastas.append(x.strip("'\""))
        if not pastas or any(x.replace("\\", "/").rstrip("/") in {".", "", "~", "*", "./*", ".."} for x in pastas):
            lista_em_tudo = True
    return bool((lista_em_tudo and LE_DO_QUE_SE_LISTOU.search(comando))
                or TODOS_OS_ARQUIVOS_NO_WINDOWS.search(comando) or FINDSTR_EM_TUDO.search(comando))


def busca_ampla(comando: str, raiz: Path | None = None) -> bool:
    """Busca recursiva sem apontar uma pasta do código (na raiz, em ".", ou sem pasta nenhuma)."""
    for m in BUSCA.finditer(comando):
        programa, resto = m.group(1), m.group(2).split()
        opcoes = [x for x in resto if x.startswith("-")]
        recursiva = programa in ("rg", "ag", "ack", "find") or any(("r" in o.lower() and not o.startswith("--")) or o in ("--recursive",) for o in opcoes) \
            or (programa == "ls" and any("R" in o for o in opcoes))
        if not recursiva:
            continue
        soltos = [x for x in resto if not x.startswith("-")]
        if programa in ("grep", "egrep", "rg", "ag", "ack") and soltos:
            soltos = soltos[1:]  # o primeiro é o que se procura
        if programa == "find":
            soltos = soltos[:1]
        if not soltos or any(x in CAMINHO_AMPLO or x.rstrip("/") in {".", "..", "~", ""} or raiz_inteira(x, raiz) for x in soltos):
            return True
    return False


def raiz_inteira(caminho: str, raiz: Path | None) -> bool:
    """O caminho é a raiz do produto (escrita por inteiro, ou com $PWD) ou a raiz de uma cópia de candidata."""
    limpo = caminho.rstrip("/").replace("$PWD", str(raiz or "")).replace("${PWD}", str(raiz or ""))
    if raiz is not None and limpo and minusculo(Path(limpo)) in (minusculo(raiz), minusculo(raiz.resolve())):
        return True
    return bool(re.fullmatch(r"(?:\./)?\.claude(?:/worktrees(?:/[^/]+)?)?|.*/\.claude(?:/worktrees(?:/[^/]+)?)?", limpo))


PROGRAMA_EM_LINHA = re.compile(r"\b(sh|bash|zsh|dash|eval|python3?|node|perl|ruby)\b\s+(-\w*[ce]\w*\b|[\"'])")


def sem_marcas_de_aspas(comando: str) -> str:
    """Tira só as marcas de aspas e as barras de escape, deixando o que estava dentro (git "commit" vira git commit)."""
    return re.sub(r"[\"'\\]", "", comando)


def sem_aspas(comando: str) -> str:
    """Tira o texto entre aspas (o que o comando manda), mas mantém um caminho temporário entre aspas ("$TMPDIR/x")."""
    def trocar(m: re.Match) -> str:
        dentro_das_aspas = m.group(0)[1:-1]
        return dentro_das_aspas if re.match(r"(\$\{?TMPDIR|/tmp/|/dev/null)", dentro_das_aspas) else " "
    return re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", trocar, comando)


# Os programas de busca: o texto que se procura (o padrão) não é caminho. `grep -rn "\.env" src/` lê o código, não os segredos (19/12).
BUSCADORES = {"grep", "egrep", "fgrep", "rg", "ag", "ack", "select-string", "sls", "findstr"}
OPCOES_COM_VALOR_DA_BUSCA = set("ABCDdmfgjMtT") | {"max-count", "context", "after-context", "before-context", "glob", "type", "include",
                                                    "exclude", "exclude-dir", "file", "path", "literalpath", "encoding"}


def sem_o_padrao_da_busca(comando: str) -> str:
    """O comando sem o texto que cada programa de busca procura (o primeiro argumento solto, ou o valor de -e, --regexp e -Pattern;
    no findstr, o /c:texto). O resto fica, para a trava conferir onde a busca lê. Comando que não se lê (aspas abertas) volta inteiro."""
    try:  # a barra invertida fica como está (no Windows ela separa as pastas: `.\\.env`), guardada num marcador enquanto se lê
        lexico = shlex.shlex(comando.replace("\\", "\0"), posix=True, punctuation_chars=True)
        lexico.whitespace_split = True
        palavras = [palavra.replace("\0", "\\") for palavra in lexico]
    except ValueError:
        return comando
    ficam, i, comeco = [], 0, True
    while i < len(palavras):
        palavra = palavras[i]
        if palavra in ("|", "||", "&&", ";", "&", "(", ")"):
            ficam.append(palavra)
            comeco, i = True, i + 1
            continue
        programa = re.split(r"[\\/]", palavra)[-1].lower().removesuffix(".exe")
        de_git = comeco and programa == "git" and i + 1 < len(palavras) and palavras[i + 1] == "grep"
        if not comeco or (programa not in BUSCADORES and not de_git):
            ficam.append(palavra)
            comeco, i = False, i + 1
            continue
        ficam.append(palavra)
        i += 2 if de_git else 1
        if de_git:
            ficam.append("grep")
        padrao_dito, so_soltos = False, False
        while i < len(palavras) and palavras[i] not in ("|", "||", "&&", ";", "&", "(", ")"):
            argumento = palavras[i]
            minusculo_ = argumento.lower()
            if not so_soltos and argumento == "--":
                so_soltos, i = True, i + 1
                continue
            if not so_soltos and minusculo_ in ("-e", "--regexp", "-pattern", "-simplematch"):
                padrao_dito, i = True, i + 2  # o valor de -e (ou de -Pattern) é o texto procurado
                continue
            if not so_soltos and (re.match(r"--regexp=|-e.+", argumento) or minusculo_.startswith("/c:")):
                padrao_dito, i = True, i + 1
                continue
            if not so_soltos and argumento.startswith("-") and len(argumento) > 1:
                ficam.append(argumento)
                curta = len(argumento) == 2 and argumento[1] in OPCOES_COM_VALOR_DA_BUSCA  # `-A 3`, `-f padroes.txt`
                if curta or (len(argumento) > 2 and minusculo_.lstrip("-") in OPCOES_COM_VALOR_DA_BUSCA):
                    if i + 1 < len(palavras):
                        ficam.append(palavras[i + 1])  # o valor da opção (a pasta, o arquivo de padrões) é conferido
                    i += 1
                if re.match(r"-[a-zA-Z]*f$", argumento) or minusculo_ == "--file":
                    padrao_dito = True  # os padrões vêm de um arquivo (conferido acima)
                i += 1
                continue
            if programa == "findstr" and argumento.startswith("/"):
                ficam.append(argumento)
                i += 1
                continue
            if not padrao_dito:
                padrao_dito, i = True, i + 1  # o primeiro argumento solto é o texto procurado
                continue
            ficam.append(argumento)
            i += 1
        comeco = False
    return " ".join(ficam)


SEGREDOS_DO_PRODUTO = (".env", ".env.local", ".env.")  # `.env.` é o `.env.<X>` de lugares.md (19/12)


def nome_do_lugar(lugar: dict) -> str:
    return lugar["lugar"].strip("`") if lugar["fixo"].endswith(".") else lugar["fixo"]


def cita_o_lugar(fixo: str, comando: str, exceto: str = "") -> bool:
    """O comando cita o lugar (`.env`, `.delta-11/registro`) como caminho, fora do texto que uma busca procura: lido de dois jeitos, sem
    as marcas de aspas e de escape (o `\\.env` do terminal do Mac vira `.env`) e com a barra invertida como separador de pasta (o
    `.\\.env` e o `.delta-11\\registro` do Windows: 19/12, antes a barra sumia e o caminho do Windows passava). `exceto`: a pasta de dentro
    que todos leem (`impressao-aprovada`, no registro)."""
    lido = sem_o_padrao_da_busca(comando)
    cabeca, _, resto = fixo.rstrip("/").partition("/")
    caminho = re.escape(cabeca) + ("[\\\\/]+" + re.escape(resto) if resto else "")
    if fixo.endswith("."):  # `.env.<X>` (19/12): todo `.env.` com nome (`.env.producao`), menos o `.env.example`, que só tem os nomes
        caminho += r"(?!example(?![\w.-]))[\w-][\w.-]*"
    fim = r"(?![\w.-])" + (r"(?![\\/]+" + re.escape(exceto) + r"(?![\w.-]))" if exceto else "")
    return any(re.search(r"(?<![\w.-])" + caminho + fim, texto, re.IGNORECASE)
               for texto in (sem_marcas_de_aspas(lido), re.sub(r"[\"']", "", lido).replace("\\", "/")))


class Recusa(Exception):
    """A trava recusou o pedido. O texto é a frase inteira que o vigia diz ao agente."""


def frase_da_recusa(motivo: str) -> str:
    return f"TRAVA DO DELTA-11: {motivo} Não tente outro caminho (terminal, outro arquivo): se o trabalho precisa disso, é aviso para quem decide."


def barrar(motivo: str) -> None:
    """Recusa o pedido (levanta Recusa). Quem encerra o processo é o vigia (main); o servidor do Delta-11 devolve a frase."""
    raise Recusa(frase_da_recusa(motivo))


def minusculo(p: Path) -> str:
    return p.as_posix().lower().rstrip("/")


def dentro(caminho: Path, pasta: Path) -> bool:
    c, d = minusculo(caminho), minusculo(pasta)
    return c == d or c.startswith(d + "/")


def rascunho_da_sessao(caminho: Path) -> bool:
    """O rascunho que o Claude Code dá a cada conversa (o scratchpad): uma pasta `claude-...` no temporário do sistema. O ATLAS, que é livre,
    escreve nele os programas que ajudam o dono (08/12: a trava o barrava, e ele passou a escrever pelo terminal). Só o ATLAS; e nunca as
    cópias da esteira, que ficam no temporário com outro nome."""
    for temporario in {Path(tempfile.gettempdir()), Path("/tmp"), Path("/private/tmp")}:
        try:
            partes = Path(os.path.realpath(caminho)).relative_to(Path(os.path.realpath(temporario))).parts
        except ValueError:
            continue
        if partes and partes[0].lower().startswith("claude-"):
            return True
    return False


def relativo(caminho: Path, pasta: Path) -> str:
    return caminho.as_posix()[len(pasta.as_posix()):].lstrip("/") if dentro(caminho, pasta) else ""


def enderecos(base: Path, raiz: Path | None = None) -> dict[str, list[str]]:
    arquivo = base / ".delta-11" / "regras" / "enderecos.txt"
    if not arquivo.is_file() and raiz is not None:
        arquivo = raiz / ".delta-11" / "regras" / "enderecos.txt"  # a cópia de uma candidata lê os da pasta principal
    if not arquivo.is_file():
        return {}
    pastas: dict[str, list[str]] = {}
    for n, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), 1):
        partes = linha.split()
        if not partes or linha.lstrip().startswith("#"):
            continue
        if not re.fullmatch(r"[a-z]+", partes[0].lower()) or len(partes) < 2 or any(not re.fullmatch(r"[\w.@()$\[\]-]+(?:/[\w.@()$\[\]-]+)*/?", x) for x in partes[1:]):
            barrar(f".delta-11/regras/enderecos.txt fora do formato na linha {n} ('{linha.strip()}'): uma linha por território, `<nome> <pasta>/ [<outra pasta>/]` (o ARQUITETO a corrige).")
        for pasta in partes[1:]:  # mais de uma pasta na mesma linha; sem barra no fim e com extensão, um arquivo (o index.html da raiz)
            arquivo = not pasta.endswith("/") and "." in pasta.rsplit("/", 1)[-1]
            pastas.setdefault(partes[0].lower(), []).append(pasta.lower() if arquivo else pasta.strip("/").lower() + "/")
    return pastas


def lugar_de(mapa: dict, rel: str) -> dict:
    for lugar in mapa["lugares"]:
        if lugar["regex"] and re.match(lugar["regex"], rel, re.IGNORECASE):
            return lugar
    return next(l for l in mapa["lugares"] if not l["regex"])  # o código do produto


def pode_ler(papel: str, lugar: dict) -> bool:
    le = lugar["le"]
    return (papel not in le["menos"]) if le["todos"] else (papel in le["so"])


def raiz_da_regra(raiz: Path, alvo: Path) -> tuple[Path, str] | None:
    """Onde as regras de lugar valem para este arquivo: a cópia de uma candidata, se ele está numa; senão a pasta do produto."""
    copias = raiz / ".claude" / "worktrees"
    if dentro(alvo, copias) and not dentro(copias, alvo):
        copia = copias / relativo(alvo, copias).split("/")[0]
        return copia, relativo(alvo, copia)
    if dentro(alvo, raiz):
        return raiz, relativo(alvo, raiz)
    return None


AUTORES_DAS_NOTAS = AQUI / "vivos" / "autores-das-notas"  # uma ficha por nota do registro (o papel que a criou); `.claude/` ninguém grava pelo terminal


def ficha_da_nota(rel: str) -> Path:
    return AUTORES_DAS_NOTAS / hashlib.sha256(rel.lower().encode("utf-8")).hexdigest()[:32]


def anotar_autor_da_nota(rel: str, papel: str) -> None:
    try:
        AUTORES_DAS_NOTAS.mkdir(parents=True, exist_ok=True)
        ficha_da_nota(rel).write_text(papel + "\n", encoding="utf-8")
    except OSError:
        pass  # sem a ficha, a nota fica sem autor conhecido: ninguém a edita (o lado seguro)


def autor_da_nota(rel: str) -> str:
    try:
        return ficha_da_nota(rel).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def selada(base: Path, rel: str) -> bool:
    """A nota já foi para o histórico do git do produto? Na dúvida (o git não respondeu, ou a pasta não é um repositório), sim: fica só arquivo novo."""
    try:
        sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        conhecida = subprocess.run(["git", "-C", str(base), "ls-files", "--error-unmatch", "--", rel], capture_output=True, timeout=15, env=sem_git)
    except (OSError, subprocess.SubprocessError):
        return True
    return conhecida.returncode != 1  # 1: o git não a tem (não selada); 0: já está lá; outro código: o git falhou


def conferir_luz_selada(base: Path, rel: str) -> None:
    """Lei "Luz selada": com a Camada 1 selada, a Luz só muda numa reabertura da Camada 1 ainda aberta (`camada-1-r<n>`,
    sem selo SELADO), que nasce da resposta do dono (Ajustar no momento 1, ou a chamada 1)."""
    if rel.lower() != ".delta-11/luz.md":
        return
    quadros = base / ".delta-11" / "quadro"
    selo = quadros / "camada-1" / "selo.md"
    if not (selo.is_file() and re.search(r"\bSELADO\b", selo.read_text(encoding="utf-8", errors="replace"))):
        return
    abertas = [r for r in quadros.glob("camada-1-r*") if r.is_dir()
               and not ((r / "selo.md").is_file() and re.search(r"\bSELADO\b", (r / "selo.md").read_text(encoding="utf-8", errors="replace")))]
    if not abertas:
        barrar("Luz selada: a Luz só muda com a resposta do dono, numa reabertura da Camada 1. Peça ao CRONOS que abra `.delta-11/quadro/camada-1-r<n>/` e escreva a Luz depois.")


def conferir_ordem_das_camadas(base: Path, rel: str, alvo: Path) -> None:
    """Lei "Ordem das camadas": a abertura de uma camada nova só nasce com a anterior selada (o selo dela diz SELADO,
    no quadro dela ou numa reabertura dela). Reescrever uma abertura que já existe não é abrir a camada."""
    achado = re.fullmatch(r"\.delta-11/quadro/camada-([2-7])/abertura\.md", rel.lower())
    if not achado or alvo.exists():
        return
    anterior = int(achado.group(1)) - 1
    quadros = base / ".delta-11" / "quadro"
    selos = [quadros / f"camada-{anterior}" / "selo.md", *sorted(quadros.glob(f"camada-{anterior}-r*/selo.md"))]
    if not any(selo.is_file() and re.search(r"\bSELADO\b", selo.read_text(encoding="utf-8", errors="replace")) for selo in selos):
        barrar(f"Ordem das camadas: a Camada {anterior + 1} só abre com a Camada {anterior} selada (o selo dela ainda não diz SELADO).")


PENDENTE_DAS_REABERTURAS = ".delta-11/esteira/pendente"


def pedidos_trabalhando(base: Path) -> dict:
    """A pista expressa (19/12): os pedidos pequenos que já trabalhavam quando a reabertura nasceu, {pasta do pedido: [papéis com a linha
    trabalhando]}. O que eles ainda não entregaram é deles, não da camada parada: a esteira não o separa como trabalho parado."""
    pedidos = {}
    for pasta in sorted((base / ".delta-11" / "quadro").glob("pedido-*")):
        if pasta.is_dir() and reg.quadro_aberto(base, pasta.name):
            papeis = sorted({reg.papel_da_linha(l) for l in (pasta / "linhas").glob("*-*.md") if reg.trabalhando_na_linha(l)})
            if papeis:
                pedidos[pasta.name] = papeis
    return pedidos


def guardar_o_pendente_da_reabertura(base: Path, rel: str, alvo: Path) -> None:
    """A issue #16 (17/12): a reabertura nasce com o trabalho sem entregar da camada que ela parou ainda na pasta, às vezes no mesmo arquivo
    que ela vai corrigir. Logo antes de a abertura dela nascer, a trava guarda a foto desse trabalho (`.delta-11/esteira/pendente/<reaberta>/`,
    fora do git); a esteira a usa para levar à revisão só a correção da reabertura. Não barra nada: sem a foto, a esteira segue como antes."""
    achado = re.fullmatch(r"\.delta-11/quadro/(camada-[1-7]-r\d+)/abertura\.md", rel.lower())
    if not achado or alvo.exists():
        return
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        head = subprocess.run(["git", "-C", str(base), "rev-parse", "-q", "--verify", "HEAD"], capture_output=True, text=True, timeout=15, env=sem_git)
        estado = subprocess.run(["git", "-C", str(base), "status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames"],
                                capture_output=True, timeout=30, env=sem_git)
    except (OSError, subprocess.SubprocessError):
        return
    if head.returncode != 0 or estado.returncode != 0:
        return
    pasta = base / PENDENTE_DAS_REABERTURAS / achado.group(1)
    arquivos = {}
    try:
        if pasta.is_dir() and not pasta.is_symlink():
            shutil.rmtree(pasta)  # a foto anterior desta reabertura (de uma escrita da abertura que não chegou a acontecer) dá lugar à de agora
        for item in estado.stdout.decode("utf-8", "surrogateescape").split("\0"):
            nome = item[3:]
            partes = nome.lower().split("/")
            if len(item) < 4 or partes[0] in (".delta-11", ".claude") or ".claude" in partes or partes[-1] in ("claude.md", "agents.md", ".mcp.json"):
                continue
            origem = base / nome
            if origem.is_symlink() or (origem.exists() and not origem.is_file()):
                continue
            if origem.is_file():
                copia = pasta / "arquivos" / nome
                copia.parent.mkdir(parents=True, exist_ok=True)
                copia.write_bytes(origem.read_bytes())
                arquivos[nome] = "arquivo"
            else:
                arquivos[nome] = "ausente"  # apagado no trabalho parado
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "foto.json").write_text(json.dumps({"head": head.stdout.strip(), "arquivos": arquivos, "pedidos": pedidos_trabalhando(base)},
                                                    ensure_ascii=False, indent=1), encoding="utf-8")
    except (OSError, ValueError):
        return


def conferir_escrita(mapa: dict, papel: str, base: Path, alvo: Path, raiz: Path, recem_criados: frozenset = frozenset()) -> None:
    if alvo.exists() and alvo.is_file() and os.stat(alvo).st_nlink > 1:
        barrar(f"o arquivo {alvo} tem mais de um nome (link): escrita barrada.")
    if not dentro(alvo, base):
        if papel == "atlas" and rascunho_da_sessao(alvo):
            return
        barrar(f"o papel {papel} não escreve fora da pasta em que trabalha ({alvo}).")
    rel = relativo(alvo, base)
    if rel.lower() == ".git":  # Cópias pela esteira (Codex): na cópia de uma candidata o `.git` é um ARQUIVO (o elo dela com o histórico); o lugar `.git/` só pegava a pasta
        barrar(f"o papel {papel} não escreve em `.git/` ({rel}).")
    conferir_ordem_das_camadas(base, rel, alvo)
    guardar_o_pendente_da_reabertura(base, rel, alvo)
    conferir_luz_selada(base, rel)
    lugar = lugar_de(mapa, rel)
    quem = lugar["escreve"]
    if "todos" in quem or papel in quem:
        return
    if "todos_novo" in quem:
        # `recem_criados`: só a conta de DEPOIS da ferramenta (a impressão digital) o passa, com os arquivos que a própria escrita acabou de criar;
        # nela o arquivo novo já existe, e sem isto todo arquivo novo do registro viraria "já existe". O vigia de antes nunca o recebe.
        if alvo.exists() and alvo not in recem_criados:
            # O selo é a ida para o histórico do git (o `guardar-registro.py`, no fim do Documentador e do CRONOS). Antes dele, a nota que o próprio ATLAS criou
            # é trabalho do dia: ele a corrige. Depois dele é história, e de quem quer que seja: só arquivo novo.
            if papel == "atlas" and autor_da_nota(rel) == "atlas" and not selada(base, rel):
                return
            barrar(f"em {lugar['lugar']} só se cria arquivo novo; {rel} já existe."
                   + (" (O ATLAS só edita a nota que ele mesmo criou e que ainda não foi guardada no histórico do git.)" if papel == "atlas" else ""))
        anotar_autor_da_nota(rel, papel)  # quem cria a nota fica anotado (fora do alcance dos agentes), para a regra acima
        return
    if "o dono da linha" in quem:
        m = re.match(lugar["regex"], rel, re.IGNORECASE)
        if m and m.group("nome").lower() == papel:
            return
        barrar(f"o papel {papel} só escreve na própria linha ({rel} é de outro).")
    if "construtores_sem_territorios" in quem and papel in mapa["construtores"] and not enderecos(base, raiz):
        return  # sem territórios declarados (produto antigo, ou antes de o CRONOS escrever enderecos.txt): o Construtor escreve no código
    if "construtores" in quem and papel in mapa["construtores"]:
        pastas = enderecos(base, raiz)
        rel_min = rel.lower()
        if not pastas:
            return
        # Território dentro de território (front src/, pixel src/estilos/): vale a pasta mais específica.
        donos = sorted(((len(p), dono) for dono, ps in pastas.items() for p in ps if (rel_min == p if not p.endswith("/") else rel_min.startswith(p))), reverse=True)
        if donos and donos[0][1] == papel:
            return
        if not donos and (papel == "back" or base != raiz):
            return  # arquivo fora de todo território é do BACK; na cópia da candidata, dela (as dependências do coração)
        barrar(f"{rel} não fica nas pastas do território de {papel} (.delta-11/regras/enderecos.txt).")
    barrar(f"o papel {papel} não escreve em {lugar['lugar']} ({rel}).")


def conferir_leitura(mapa: dict, papel: str, raiz: Path, alvo: Path, pasta: bool, glob: bool = False) -> None:
    so_le_em = mapa["agentes"][papel]["so_le_em"]
    if so_le_em:
        atual = raiz / so_le_em / "atual.txt"
        nome = atual.read_text(encoding="utf-8").strip() if atual.is_file() else ""
        if not nome or "/" in nome or nome.startswith("."):
            barrar(f"o {papel} só lê a pasta do teste em curso, e {so_le_em}atual.txt não diz qual é.")
        if not dentro(alvo, raiz / so_le_em / nome):
            barrar(f"o {papel} só lê dentro de {so_le_em}{nome}/.")
        return
    if any(dentro(alvo, privada) for privada in motor.pastas_privadas()) and "tool-results" in minusculo(alvo).split("/"):
        # 19/12: a saída longa de um comando o Claude Code guarda ali, e o agente tentava abri-la. Ela fica fechada (a pasta é das
        # conversas gravadas, com o que outros agentes viram), mas a recusa diz o caminho que serve.
        barrar("a saída longa de um comando fica guardada nas conversas gravadas do Claude Code, que ninguém lê (guardam o que cada agente viu, "
               "inclusive segredos): rode o comando de novo com a saída curta, filtrada por `head`, `tail` ou `grep` (pela caixa do produto, "
               "com o filtro dentro do `sh -c`).")
    if any(dentro(alvo, privada) for privada in motor.pastas_privadas()):
        barrar("as conversas gravadas do Claude Code guardam o que cada agente viu (inclusive segredos e testes): ninguém as lê.")
    for pessoal in (Path(l).expanduser() for l in mapa["lugares_que_o_terminal_nao_le"] if l.startswith("~")):
        if dentro(alvo, pessoal) or (pasta and dentro(pessoal, alvo) and alvo != raiz and not dentro(raiz, alvo)):
            barrar(f"{pessoal} é de quem usa o computador (chaves, configurações): nenhum agente o lê.")
    onde = raiz_da_regra(raiz, alvo)
    if onde is None:
        if not alvo.exists() and not alvo.parent.exists():
            barrar(f"{alvo} não existe: o caminho foi digitado errado. A pasta do produto é {raiz}; use o caminho a partir dela.")
        if ".delta-11" in minusculo(alvo).split("/"):
            barrar(f"{alvo} não fica nesta pasta (outro produto, a cópia temporária da esteira, ou o caminho digitado errado: confira): ninguém daqui lê o .delta-11 de fora.")
        return
    base, rel = onde
    if pasta:
        # Busca numa pasta que contém um lugar vedado a este papel ("todos menos ele") é barrada. Os lugares secretos de
        # "só ..." (teste guardado, cofre) ficam fora do git, e a busca do Claude Code não entra no que o git ignora: a trava
        # confere o .gitignore. O registro não é segredo (só não se lê para trabalhar): a leitura direta é que é barrada.
        sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        linhas_do_ignorar = (base / ".gitignore").read_text(encoding="utf-8").splitlines() if (base / ".gitignore").is_file() else []

        def ignora(fixo: str) -> bool:  # o que o git ignora de fato; sem git que responda, pelo texto do .gitignore
            feito = subprocess.run(["git", "-C", str(base), "check-ignore", "-q", "--no-index", fixo.rstrip("/") + "/x"], capture_output=True, env=sem_git)
            return feito.returncode == 0 if feito.returncode in (0, 1) else fixo in linhas_do_ignorar
        for lugar in mapa["lugares"]:
            if not lugar["regex"] or pode_ler(papel, lugar) or not dentro(base / lugar["fixo"].rstrip("/"), alvo):
                continue
            if lugar["le"]["todos"] or (lugar["fixo"].rstrip("/") in mapa["lugares_que_o_terminal_nao_le"] and (glob or not ignora(lugar["fixo"]))):
                barrar(f"o papel {papel} não busca em {rel or 'na raiz'}: ali dentro há {lugar['lugar']}, que não é dele. Busque numa pasta mais funda (do código, ou `.delta-11/quadro/`, por exemplo).")
        rel = rel + "/" if rel else rel
    elif glob and rel:
        rel += "/"  # listar o que está direto numa pasta: o lugar é o da pasta, não o de cima (`registro/impressao-aprovada/*`)
    lugar = lugar_de(mapa, rel)
    if re.fullmatch(r"\.delta-11/quadro/[a-z0-9-]+/linhas/" + re.escape(papel) + r"-\d+\.md", rel.lower()):
        return  # a própria linha, cada um lê
    if not pode_ler(papel, lugar):
        barrar(f"o papel {papel} não lê {lugar['lugar']}.")


def conferir_esteira(mapa: dict, papel: str, comando: str, cwd: Path, raiz: Path) -> None:
    """A esteira roda fora da caixa de areia: só a de verdade (na raiz), só por quem constrói, só com o próprio nome."""
    if "--nova-copia" in comando:  # Cópias pela esteira (Codex): o pedido de uma cópia é outro comando, com a própria regra, e nunca cai na entrega
        conferir_nova_copia(mapa, papel, comando, cwd, raiz)
        return
    if "--na-mesa" in comando.split():  # issue #22: o CRONOS vê o trabalho parado na mesa; só mostra, com a própria regra
        conferir_pendente(papel, comando, cwd, raiz)
        return
    if "--retomar" in comando.split():  # 23/12: o CRONOS traz de volta, como cópia, o trabalho de uma cópia que ficou guardado num ramo
        conferir_retomar(papel, comando, cwd, raiz)
        return
    if not ESTEIRA_SOZINHA.fullmatch(comando):
        barrar("rode a esteira sozinha na linha, exatamente `sh esteira <nome> <arquivos>` (sem `&&`, `;`, `cd`, redirecionamento nem `$(...)`; caminho com parênteses ou $ vai entre aspas simples): só assim ela roda fora da caixa de areia e consegue juntar.")
    if mapa["agentes"][papel]["terminal"] != "livre" or papel not in set(mapa["construtores"]) | {"scout"}:  # o ATLAS tem o terminal livre e não constrói
        barrar(f"o {papel} não entrega à esteira: quem entrega é quem constrói.")
    if minusculo(cwd) != minusculo(raiz):
        if dentro(cwd, raiz / ".claude" / "worktrees"):
            barrar("a esteira só roda na raiz da pasta do produto (numa cópia de candidata, a escolhida entra por um agente novo da pasta principal).")
        # 19/12: o agente que tinha entrado numa subpasta (`cd src`) não sabia voltar; a recusa diz o caminho e o comando.
        barrar(f"a esteira só roda na raiz da pasta do produto, e o terminal está em `{cwd}`: rode antes, sozinho na linha, "
               f"`cd '{raiz}'`, e depois a esteira, como sempre.")
    nome = comando.split()[2].strip("'\"").lower()
    nomes = nome.split(",")
    if papel not in nomes or not set(nomes) <= set(mapa["construtores"]) | {"scout"} or (len(nomes) > 1 and "scout" in nomes):
        barrar(f"o {papel} entrega com o próprio nome: `sh esteira {papel} <arquivos>` (numa entrega conjunta, o nome dele está entre os da entrega).")
    for outro in (n for n in nomes if n != papel):  # o colega aceitou: escreveu na linha dele, numa camada aberta, os arquivos que entrega junto
        linhas = [l for l in (raiz / ".delta-11" / "quadro").glob(f"*/linhas/{outro}-*.md") if camada_aberta(raiz, l.parent.parent.name)]
        if not any(re.search(r"^\W*entrego junto\s*:[^\n<]*?[\w-]+(?:/[\w.-]*|\.\w+)", l.read_text(encoding="utf-8"), re.IGNORECASE | re.MULTILINE) for l in linhas):
            barrar(f"o {outro} não escreveu `Entrego junto: <arquivos>` na linha dele: a entrega conjunta precisa do aceite de cada um.")
    partes = comando.split()
    for opcao in ("--copia", "--descartar"):
        for i, parte in enumerate(partes):
            if parte == opcao:
                for alvo in partes[i + 1:]:
                    if alvo.startswith("--"):
                        break
                    if not re.fullmatch(r"\.claude/worktrees/[^/\s]+/?", alvo.strip("'\"")):
                        barrar(f"{opcao} só aceita a cópia de uma candidata, `.claude/worktrees/<cópia>` ({alvo} não é).")


# Cópias pela esteira (Codex): o Claude Code cria sozinho a cópia de cada candidata; no Codex quem a pede é o CRONOS, pela esteira.
NOVA_COPIA = re.compile(r"sh esteira ([a-z]+) --nova-copia ([A-Za-z0-9][A-Za-z0-9-]{0,62})")


def conferir_nova_copia(mapa: dict, papel: str, comando: str, cwd: Path, raiz: Path) -> None:
    """`sh esteira <papel> --nova-copia <nome>`: só com essa forma exata (nenhum outro argumento nem comando junto), só na raiz, só por quem as rotas dizem que chama
    candidatas numa cópia isolada (hoje o CRONOS), com o próprio nome, e só com a Camada 3 aberta (a mesma regra da cópia isolada do Claude Code)."""
    achado = NOVA_COPIA.fullmatch(comando)
    if not achado:
        barrar("a cópia de uma candidata se pede exatamente assim: `sh esteira <seu-nome> --nova-copia <nome>` (o nome só com letras, números e hífen; sem outros argumentos, "
               "`&&`, `;`, `cd`, redirecionamento nem `$(...)`).")
    criam = sorted({r["quem"] for r in mapa["rotas"] if r["jeito"] == "cópia isolada"})
    if papel not in criam:
        barrar(f"o {papel} não cria cópias de candidata: quem as chama é {', '.join(criam) or 'ninguém'} (rotas do motor).")
    if achado.group(1) != papel:
        barrar(f"o {papel} pede a cópia com o próprio nome: `sh esteira {papel} --nova-copia <nome>`.")
    if minusculo(cwd) != minusculo(raiz):
        barrar("a cópia de uma candidata só se pede na raiz da pasta do produto.")
    quadros = raiz / ".delta-11" / "quadro"
    terceira = [p.name for p in quadros.iterdir() if p.is_dir() and re.fullmatch(r"camada-3(-r\d+)?", p.name)] if quadros.is_dir() else []
    if not any(camada_aberta(raiz, q) for q in terceira):
        barrar("cópia de candidata só para as candidatas do coração, com a Camada 3 aberta.")


RETOMAR = re.compile(r"sh esteira cronos --retomar (?:guardado/|copia-guardada/|worktree-)[A-Za-z0-9][A-Za-z0-9-]{0,62}")


def conferir_retomar(papel: str, comando: str, cwd: Path, raiz: Path) -> None:
    """`sh esteira cronos --retomar <ramo>` (23/12): traz de volta, como cópia, o trabalho de uma cópia que o Delta-11 guardou num ramo. Só com
    essa forma exata (o ramo é um dos que o Delta-11 cria, nunca outro), só pelo CRONOS, só na raiz. Vale em qualquer camada: o trabalho guardado
    não pode ficar preso; quem entrega ou descarta a cópia retomada segue as regras de sempre."""
    if not RETOMAR.fullmatch(comando):
        barrar("o trabalho guardado de uma cópia se traz de volta exatamente assim, sozinho na linha: `sh esteira cronos --retomar <ramo>` "
               "(o ramo que o aviso de abertura mostrou: `guardado/<nome>`, `copia-guardada/<nome>` ou `worktree-<nome>`).")
    if papel != "cronos":
        barrar(f"o {papel} não roda o `--retomar`: quem traz de volta o trabalho guardado de uma cópia é o CRONOS.")
    if minusculo(cwd) != minusculo(raiz):
        barrar("o `--retomar` cria a cópia a partir da pasta principal: rode-o na raiz da pasta do produto.")


def conferir_pendente(papel: str, comando: str, cwd: Path, raiz: Path) -> None:
    """`sh esteira cronos --na-mesa` (issue #22, 22/12): só mostra o trabalho parado na mesa e a entrega pronta; nada grava. Só com essa forma
    exata, só pelo CRONOS (que conduz a entrega), só na raiz, em qualquer camada."""
    if comando != "sh esteira cronos --na-mesa":
        barrar("o trabalho parado na mesa se vê exatamente assim, sozinho na linha: `sh esteira cronos --na-mesa`.")
    if papel != "cronos":
        barrar(f"o {papel} não roda o `--na-mesa`: quem vê o trabalho parado na mesa e conduz a entrega é o CRONOS.")
    if minusculo(cwd) != minusculo(raiz):
        barrar("o `--na-mesa` olha a pasta principal: rode-o na raiz da pasta do produto.")


# A caixa da pasta principal, chamada de dentro de uma cópia de candidata (`.claude/worktrees/<cópia>`). A cópia leva o motor de quando nasceu: depois
# de uma atualização do Delta-11 a caixa dela fica diferente da do motor, e a cópia roda pela da pasta principal em vez de ficar barrada (23/12/2026).
CAIXA_DA_PRINCIPAL = "python3 -I -B ../../../.claude/hooks/delta-11/caixa-do-produto.py"


def forma_da_caixa(mapa: dict, comando: str, base: Path, raiz: Path | None) -> str:
    """O começo exato do comando da caixa: o do mapa; numa cópia de candidata, também o que chama a caixa da pasta principal."""
    if raiz is not None and minusculo(base) != minusculo(raiz) and comando.startswith(CAIXA_DA_PRINCIPAL + " "):
        return CAIXA_DA_PRINCIPAL
    return mapa["caixa_do_produto"]


def conferir_caixa(mapa: dict, comando: str, cwd: Path, base: Path, raiz: Path | None = None) -> None:
    """A caixa do produto roda fora da caixa de areia do Claude Code: só sozinha na linha, e só a do motor (a da pasta
    principal; numa cópia de candidata, a dela se for igual à do motor, ou a da pasta principal com `--raiz .`)."""
    forma = forma_da_caixa(mapa, comando, base, raiz)
    pela_principal, numa_copia = forma == CAIXA_DA_PRINCIPAL, raiz is not None and minusculo(base) != minusculo(raiz)
    if not re.fullmatch(re.escape(forma) + r"(?: " + ARGUMENTO + r")+", comando):
        barrar(f"rode a caixa do produto sozinha na linha, exatamente `{mapa['caixa_do_produto']} <comando>` (sem `&&`, `;`, `|`, `cd`, "
               f"redirecionamento nem `$(...)`; para encadear, passe o `sh -c` à caixa, `{mapa['caixa_do_produto']} olhar sh -c '<comandos>'` (quem tem o "
               "terminal livre, sem o `olhar`), nunca a caixa dentro de um `sh -c`; caminho com parênteses ou $ vai entre aspas simples): "
               "só assim ela roda fora da caixa de areia, onde o navegador e o banco funcionam.")
    if "$(" in comando or "`" in comando:
        barrar("com `$(...)` ou crase, mesmo entre aspas, o Claude Code deixa a caixa do produto dentro da caixa de areia, onde ela não abre: "
               "ponha os comandos num roteiro (quem confere, em `.rascunho/`; quem constrói, no seu território) e rode o roteiro pela caixa.")
    try:  # as opções da caixa, lidas como o terminal as lê (sem as aspas), antes do comando
        palavras = shlex.split(comando)[len(shlex.split(forma)):]
    except ValueError:
        barrar("o comando da caixa do produto não fecha as aspas.")
    raiz_dita = None
    while palavras:
        if palavras[0] == "--com-ambiente":
            barrar("só o publicar da esteira grava no ambiente do dono (o app instalado e os dados reais dele): rode o produto pela caixa "
                   "sem --com-ambiente, com os dados numa cópia de teste.")
        if palavras[0] == "olhar":
            palavras = palavras[1:]
        elif palavras[0] == "--raiz":
            raiz_dita, palavras = (palavras[1] if len(palavras) > 1 else None), palavras[2:]
        else:
            break
    if minusculo(cwd) != minusculo(base):
        barrar("a caixa do produto roda na raiz da pasta do produto (ou na raiz da cópia da candidata).")
    if pela_principal and raiz_dita != ".":
        barrar(f"pela caixa da pasta principal, diga que o comando roda nesta cópia, com `--raiz .`: `{CAIXA_DA_PRINCIPAL} --raiz . <comando>` "
               f"(quem só olha: `{CAIXA_DA_PRINCIPAL} olhar --raiz . <comando>`).")
    chamada = (raiz if pela_principal else cwd) / ".claude" / "hooks" / "delta-11" / "caixa-do-produto.py"
    if not chamada.is_file() or chamada.resolve() != chamada.absolute() or chamada.read_bytes() != (AQUI / "caixa-do-produto.py").read_bytes():
        if numa_copia and not pela_principal:
            barrar("a caixa do produto desta cópia não é a do motor (o Delta-11 foi atualizado depois de a cópia nascer, ou ela foi mudada): rode pela da "
                   f"pasta principal, que ninguém altera, sozinha na linha, exatamente `{CAIXA_DA_PRINCIPAL} --raiz . <comando>` "
                   f"(quem só olha: `{CAIXA_DA_PRINCIPAL} olhar --raiz . <comando>`).")
        barrar("esta cópia da caixa do produto não é a do motor (foi mudada): use a da pasta principal, que ninguém altera.")


def conferir_tela(mapa: dict, papel: str, comando: str, cwd: Path, base: Path) -> None:
    """A tela do app roda fora da caixa de areia do Claude Code: só por quem está em `usam_a_tela` no mapa (hoje, o Revisor),
    só sozinha na linha e só a do motor (a da pasta principal; numa cópia de candidata, igual a ela)."""
    if papel not in mapa["usam_a_tela"]:
        barrar(f"o {papel} não usa a tela do app: a tela do Mac é do dono, e só o Revisor a usa, na hora que ele libera; quem constrói prova pelo código, pela caixa.")
    if not re.fullmatch(re.escape(mapa["tela_do_app"]) + r"(?: " + ARGUMENTO + r")+", comando) or "$(" in comando or "`" in comando:
        barrar(f"rode a tela do app sozinha na linha, exatamente `{mapa['tela_do_app']} <ação> [\"<texto>\"]` (sem `&&`, `;`, `|`, `cd`, "
               "redirecionamento, `$(...)` nem a caixa do produto; texto com $ ou crase, entre aspas simples): só assim ela roda fora da caixa "
               "de areia, onde o macOS deixa ver e usar a janela do app.")
    if minusculo(cwd) != minusculo(base):
        barrar("a tela do app roda na raiz da pasta do produto (ou na raiz da cópia da candidata).")
    chamada = cwd / ".claude" / "hooks" / "delta-11" / "tela-do-app.py"
    if not chamada.is_file() or chamada.resolve() != chamada.absolute() or chamada.read_bytes() != (AQUI / "tela-do-app.py").read_bytes():
        barrar("esta cópia da tela do app não é a do motor (foi mudada): use a da pasta principal, que ninguém altera.")


def conferir_portas(mapa: dict, papel: str, comando: str, cwd: Path, raiz: Path) -> None:
    """As portas do ATLAS (o disco e o GitHub, que a caixa não alcança) rodam fora da caixa de areia: só pelo ATLAS, sozinhas na linha, na raiz
    do produto (nunca numa cópia de candidata) e só a do motor."""
    if papel not in mapa["usam_as_portas"]:
        barrar(f"o {papel} não usa as portas do ATLAS (o disco e o GitHub): peça ao ATLAS, pelo quadro ou por mensagem.")
    if not re.fullmatch(re.escape(mapa["portas_do_atlas"]) + r"(?: " + ARGUMENTO + r")+", comando) or "$(" in comando or "`" in comando:
        barrar(f"rode as portas sozinhas na linha, exatamente `{mapa['portas_do_atlas']} <ação> [...]` (sem `&&`, `;`, `|`, `cd`, redirecionamento nem `$(...)`): "
               "só assim elas rodam fora da caixa de areia.")
    if minusculo(cwd) != minusculo(raiz):
        barrar("as portas do ATLAS rodam na raiz da pasta do produto.")
    chamada = cwd / ".claude" / "hooks" / "delta-11" / "portas-do-atlas.py"
    if not chamada.is_file() or chamada.resolve() != chamada.absolute() or chamada.read_bytes() != (AQUI / "portas-do-atlas.py").read_bytes():
        barrar("esta cópia das portas do ATLAS não é a do motor (foi mudada): use a da pasta principal, que ninguém altera.")


def textos_de(dados) -> list[str]:
    """Todo texto que um pedido traz, em qualquer campo (nome de programa, lista de programas...)."""
    if isinstance(dados, str):
        return [dados]
    if isinstance(dados, dict):
        return [t for v in dados.values() for t in textos_de(v)]
    if isinstance(dados, list):
        return [t for v in dados for t in textos_de(v)]
    return []


TELA_DO_DONO = ("claude-in-chrome", "computer-use", "cua_repl")  # o navegador e os programas do dono: ver vale sempre, mexer na hora liberada


def conferir_ferramenta_de_fora(mapa: dict, papel: str, ferramenta: str, dados: dict, raiz: Path, pedido: dict | None = None) -> None:
    """O navegador do dono (Claude in Chrome) e os programas do computador (computer use): só quem tem o servidor na lista
    de ferramentas (agentes.md); ver vale sempre, mexer só no Dia 1 ou na hora que o dono liberou; terminal e editor de
    código, nunca. Qualquer outra ferramenta de fora é barrada, menos para quem tem `todas` (o ATLAS)."""
    de_fora = mapa["ferramentas_de_fora"]
    partes = ferramenta.split("__", 2)
    servidor, nome = (partes[1], partes[2]) if len(partes) == 3 else ("", ferramenta)
    livre = papel in de_fora.get("livres", [])  # o ATLAS (decisão de 2026-11-28): todo conector da conversa
    if livre and servidor not in TELA_DO_DONO:
        return  # um conector que não é a tela do dono: as regras abaixo (ver e mexer, os programas proibidos) são da tela dele
    if not livre and servidor not in de_fora["servidores"]:
        barrar(f"{ferramenta} é uma ferramenta de fora que o Delta-11 não conhece: nesta pasta só valem o navegador do dono (Claude in Chrome) "
               "e os programas do computador (computer use), e só para quem os tem.")
    if not livre and papel not in de_fora["servidores"][servidor]:
        barrar(f"o {papel} não usa {ferramenta}: a tela, o navegador e os programas são do dono, e só quem conversa com ele os usa.")
    if servidor == "cua_repl":
        import cua_repl
        try:
            cua_repl.conferir(nome, dados, pedido, raiz, AQUI / "vivos" / "cua-repl", de_fora["programas_proibidos"], reg.pode_mexer)
        except cua_repl.Recusa as erro:
            barrar(str(erro))
        return
    if nome in ("request_access", "open_application"):
        proibido = re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(n.lower()) for n in de_fora["programas_proibidos"]) + r")(?![a-z0-9])")
        for texto in textos_de(dados):
            achado = proibido.search(texto.lower())
            if achado:
                barrar(f"terminal e editor de código ({texto}) ficam de fora, mesmo com o dono pedindo: por eles se passaria por cima da trava. "
                       "Se o dono precisa de algo lá, ele mesmo faz, ou vira pedido para o time.")
    acao = str(dados.get("action") or "") if isinstance(dados, dict) else ""
    ver = nome in de_fora["ver"] or (nome == "computer" and acao in de_fora["ver_pelo_computer_do_navegador"])
    if not ver and not reg.pode_mexer(raiz):
        barrar("a Camada 1 já selou: daqui em diante, mexer no navegador e nos programas do dono só na hora que ele libera. Pergunte até que "
               "horas ele libera e escreva `.delta-11/tela-liberada.md` com `até: <AAAA-MM-DD HH:MM>` (no máximo `tela_liberada_max` adiante). "
               "Ver (a foto da tela, ler a página) continua liberado.")


def conferir_terminal(mapa: dict, papel: str, comando: str, cwd: Path, raiz: Path, base: Path) -> None:
    """Aviso cedo. A parede de verdade é a caixa de areia: o terminal de ninguém grava em .git/, .delta-11/ nem na esteira."""
    terminal = mapa["agentes"][papel]["terminal"]
    cru = sem_marcas_de_aspas(comando)
    # Um programa em linha (sh -c "...", python -c "...") é conferido inteiro; o resto, sem o texto que o comando manda.
    conferido = cru if PROGRAMA_EM_LINHA.search(comando) else sem_aspas(comando)
    mudanca = GIT_QUE_MUDA.search(cru)
    # Sem as marcas de aspas: sh "esteira" roda a esteira do mesmo jeito.
    if CHAMA_A_ESTEIRA.search(cru) and comando.strip() != "sh -n esteira":
        conferir_esteira(mapa, papel, comando.strip(), cwd, raiz)
    if CHAMA_O_CONTEXT7.search(cru):
        barrar("o manual das peças vem pronto na ordem (em .delta-11/pecas/manuais/): só o programa de preparação, que o CRONOS roda, consulta o Context7. "
               "Se faltar o manual de uma peça, peça ao CRONOS na sua linha.")
    pela_caixa = bool(CHAMA_A_CAIXA.search(cru))
    if pela_caixa:
        conferir_caixa(mapa, comando.strip(), cwd, base, raiz)
        if PREPARA_AS_PECAS.search(cru) and papel != "cronos":
            barrar("só o CRONOS prepara as peças (caixa-do-produto.py olhar pecas <base>): quem constrói recebe a lista e os manuais prontos na ordem.")
        if COPIA_PARA_A_AMOSTRA.search(cru) and papel not in ("atlas", "pixel"):
            barrar("só o PIXEL e o ATLAS põem arquivos nas amostras da Camada 1 (caixa-do-produto.py amostra <direção> <origem>).")
        olhando = comando.strip().startswith(forma_da_caixa(mapa, comando.strip(), base, raiz) + " olhar ")
        if terminal == "vigiado" and not olhando:
            barrar(f"o terminal do {papel} é vigiado: rode o produto com `{mapa['caixa_do_produto']} olhar <comando>` (nada do que já existe na pasta muda).")
    pela_tela = bool(CHAMA_A_TELA.search(cru))
    if pela_caixa and "tela-do-app.py" in cru:
        barrar(f"rode a tela do app sozinha na linha, exatamente `{mapa['tela_do_app']} <ação>`, nunca pela caixa do produto (lá dentro o macOS não deixa ver a janela).")
    if pela_tela:
        conferir_tela(mapa, papel, comando.strip(), cwd, base)
    pelas_portas = bool(CHAMA_AS_PORTAS.search(cru))
    if pelas_portas:
        conferir_portas(mapa, papel, comando.strip(), cwd, raiz)
        return  # conferida inteira acima: o resto do que o terminal confere (gravar, ler) é para comandos que rodam dentro da caixa
    no_temporario = re.search(r"\bgit\b\s+(?:-C\s+|init\s+(?:-\w+\s+)*)[\"']?(?:/tmp/|/private/tmp/|/private/var/folders/|\$\{?TMPDIR)", cru) \
        or re.match(r"\s*cd\s+[\"']?(?:/tmp/|/private/tmp/|/private/var/folders/|\$\{?TMPDIR)[^;&|]*&&\s*git\b", cru)  # repositório de ensaio no temporário
    if papel == "atlas":  # o ATLAS livre (2026-11-28; tudo, 2026-11-29): só o teste guardado continua fechado também pelo terminal
        fechados = [l["fixo"] for l in mapa["lugares"] if l["fixo"] in SEGREDOS_DO_PRODUTO and not pode_ler(papel, l)]
        for lugar in fechados + [".delta-11/teste-guardado"]:
            if cita_o_lugar(lugar, comando):
                barrar(f"o {papel} não lê {lugar}, nem pelo terminal.")
    if terminal == "livre":
        if mudanca and not no_temporario:  # um repositório de ensaio no temporário é do agente
            if mudanca.group(1) in ("restore", "checkout"):
                barrar(f"o terminal não grava em .git/, e o git {mudanca.group(1)} precisa: para desfazer a sua mudança num arquivo, `git show HEAD:<arquivo> > <arquivo>`.")
            barrar(f"o {papel} não mexe na história do git (git {mudanca.group(1)}): a mudança entra pela esteira (sh esteira <nome> <arquivos>); numa cópia de candidata, deixe sem commit.")
        return
    if terminal != "vigiado":
        return
    em_linha = bool(PROGRAMA_EM_LINHA.search(comando))
    conferido = SAIDA_DE_CURL_NO_TEMPORARIO.sub(" ", conferido)
    gravaria = REDIRECIONA.search(conferido) or GRAVA_PELO_TERMINAL.search(conferido) or (em_linha and PROGRAMA_QUE_GRAVA.search(comando))
    if mudanca or (gravaria and not pela_caixa and not pela_tela):  # pela caixa com olhar, a caixa do Mac não deixa mudar o que existe
        barrar(f"o terminal do {papel} é vigiado: não grava arquivo, não copia, não apaga e não mexe no git.")
    # Os segredos do produto (`.env`, `.env.local`): a caixa de areia deixa o terminal lê-los (os testes precisam), então quem tem o terminal vigiado e não os lê
    # pela tabela (o CRONOS, o Selador...) também não os lê pelo terminal.
    # O texto que uma busca procura não conta (`grep -rn ".env" src/` lê o código), e o caminho do Windows (`.\\.env`) conta (19/12).
    segredos = [l for l in mapa["lugares"] if l["fixo"] in SEGREDOS_DO_PRODUTO and not pode_ler(papel, l)]
    for segredo in segredos:
        if cita_o_lugar(segredo["fixo"], comando):
            barrar(f"o {papel} não lê {nome_do_lugar(segredo)} (os segredos do produto), nem pelo terminal.")
    # O registro (19/12): a trava já o barrava na leitura direta e dizia "nem pelo terminal", mas o terminal deixava. A pasta de dentro
    # que todos leem (`impressao-aprovada/`) continua aberta.
    for registro in (l for l in mapa["lugares"] if l["fixo"] == ".delta-11/registro/" and not pode_ler(papel, l)):
        if cita_o_lugar(registro["fixo"], comando, exceto="impressao-aprovada"):
            barrar(f"o {papel} não lê {registro['lugar']} (o que cada agente registrou é do ATLAS e do Documentador), nem pelo terminal: "
                   "o que você precisa saber vem no seu brief ou na linha do quadro.")
    # A busca em tudo pelo terminal (`grep -rn texto .`) lê também os segredos, que o git ignora mas o grep não: busque numa pasta do código.
    sem_os_textos = re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", " TEXTO ", comando)
    if segredos and papel not in ("revisor", "destruidor") and (busca_ampla(re.sub(r"\b(find|ls)\b[^|;&]*", " ", sem_os_textos), raiz)
                                                               or busca_ampla_no_windows(comando)):
        barrar(f"o {papel} não busca em tudo pelo terminal: a busca passaria pelos segredos do produto (`.env`). Busque com o caminho de uma "
               "pasta do código (ex.: grep -rn texto src/) ou em `.delta-11/quadro/`.")
    if papel in ("revisor", "destruidor"):
        aspas_neutras = re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", " TEXTO ", comando)  # o que se procura não esconde a pasta
        sem_o_que_e_dele = re.sub(r"\b[a-z][a-z0-9+.-]*://\S+", " ", cru, flags=re.IGNORECASE)  # endereço na rede: o site publicado, não a pasta
        if papel == "destruidor":
            # As regras do produto são dele (o caminho sem `..`); o relato da cópia de ataque, só pela caixa (`relato-da-copia`).
            sem_o_que_e_dele = re.sub(r"\.delta-11/regras(?:/[\w./-]*)?", lambda m: m.group(0) if ".." in m.group(0) else " ", sem_o_que_e_dele)
        if LE_O_QUE_NAO_E_DELE.search(sem_o_que_e_dele) or busca_ampla(aspas_neutras, raiz):
            barrar(f"o {papel} não lê pelo terminal o que conta como foi feito (.delta-11/, a história do git, busca em tudo): busque com o caminho de uma pasta do código (ex.: grep -rn texto src/).")
        if GIT_QUE_MOSTRA_HISTORIA.search(cru):
            barrar(f"o {papel} não lê a história do git (ela conta como foi feito).")


def rotas_de(mapa: dict, papel: str, chamado: str) -> list[str]:
    return [r["jeito"] for r in mapa["rotas"] if r["quem"] == papel and chamado in r["chama"]]


# Quem chama agentes: quem coordena (ATLAS, CRONOS) e o Selador, que chama o leitor do teste. As rotas orientam; não são lista de permissão.
QUEM_CHAMA = {"atlas", "cronos", "selador"}


def conferir_chamada(mapa: dict, papel: str, dados: dict, pedido: dict, raiz: Path) -> None:
    chamado = dados.get("subagent_type") or ""
    if not chamado:
        barrar("toda chamada de agente diz qual papel chama (subagent_type).")
    if chamado not in mapa["agentes"]:
        barrar(f"o {papel} não chama o {chamado}: nesta pasta só trabalham os agentes do Delta-11.")
    if papel not in QUEM_CHAMA:
        barrar(f"o {papel} não chama o {chamado}: quem constrói, confere ou registra não escolhe outro agente; peça ao CRONOS.")
    if chamado == "leitor-do-teste" and papel != "selador":
        barrar(f"o {papel} não chama o leitor-do-teste: só o Selador, que prepara a cópia do que ele pode ler.")
    jeitos = [j for j in rotas_de(mapa, papel, chamado) if j != "mensagem"]
    isolamento = dados.get("isolation")
    if isolamento and (isolamento != "worktree" or "cópia isolada" not in jeitos):
        barrar(f"o {papel} não chama o {chamado} com isolamento '{isolamento}'.")
    quadros = raiz / ".delta-11" / "quadro"
    terceira = [p.name for p in quadros.iterdir() if p.is_dir() and re.fullmatch(r"camada-3(-r\d+)?", p.name)] if quadros.is_dir() else []
    if isolamento and not any(camada_aberta(raiz, q) for q in terceira):
        barrar("cópia isolada só para as candidatas do coração, com a Camada 3 aberta.")
    if not pedido.get("chamada_assincrona"):  # o Codex só chama em segundo plano (quem espera é o wait_agent): não há run_in_background para acertar
        # O jeito é caminho, não fronteira: a trava o acerta em vez de recusar (o Claude Code aplica o `updatedInput` do vigia).
        segundo_plano = "segundo plano" in jeitos
        if dados.get("run_in_background") is not segundo_plano:
            pedido["corrigir"] = {"run_in_background": segundo_plano}
            pedido["corrigir_frase"] = (f"o {papel} chama o {chamado} em {'segundo' if segundo_plano else 'primeiro'} plano "
                                        f"(run_in_background: {'true' if segundo_plano else 'false'}); chame de novo assim.")
    if chamado == "cronos":
        conferir_um_cronos(dados, pedido)
    else:
        conferir_paralelo(raiz)
    if chamado == "arquiteto":
        vivos = reg.arquitetos_trabalhando()
        if vivos:
            barrar(f"um ARQUITETO trabalha agora{' (agentId ' + vivos[0]['agente'] + ')' if vivos[0].get('agente') else ' (acabou de ser chamado)'}: "
                   "espere a resposta dele e chame depois, um por vez. Dois ARQUITETOS escrevendo as regras e a abertura ao mesmo tempo apagam a "
                   "decisão um do outro.")
        if not pedido.get("so_revisao"):  # a chamada que o Codex só revê não roda: nada a anotar
            reg.anotar_pedido_de_arquiteto(pedido["sessao"])


def conferir_paralelo(raiz: Path) -> None:
    """Lei "Paralelo": no máximo `paralelo_max` agentes chamados trabalhando ao mesmo tempo, somando todos os quadros abertos
    (camadas e pedidos pequenos; o CRONOS não conta). Conta as linhas de cada quadro aberto que dizem `trabalhando`; o limite vem
    de `.delta-11/motor/valores.json`. A linha do quadro que aponta a linha de um agente que já terminou, foi substituído ou está
    calada há mais de `silencio_max` (o vigia a dá como parada no meio) não ocupa vaga: antes, a marca de quem caiu prendia a vaga
    para sempre."""
    try:
        limite = json.loads((raiz / ".delta-11" / "motor" / "valores.json").read_text(encoding="utf-8"))["valores"]["paralelo_max"][0]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return
    try:
        silencio = int(reg.mapa()["silencio_max_minutos"]) * 60
    except (OSError, ValueError, KeyError, TypeError):
        silencio = 0
    def parada(pasta: Path, linha_do_quadro: str) -> bool:
        citada = re.search(r"linhas[\\/]([\w.-]+?\.md)", linha_do_quadro)
        arquivo = pasta / "linhas" / citada.group(1) if citada else None
        if not arquivo or not arquivo.is_file():
            return False
        return (not reg.trabalhando_na_linha(arquivo) or reg.substituida(arquivo)
                or bool(silencio and reg.acordado_desde(arquivo.stat().st_mtime) > silencio))
    quadros = raiz / ".delta-11" / "quadro"
    trabalhando: list[str] = []
    for pasta in sorted(q for q in quadros.iterdir() if q.is_dir()) if quadros.is_dir() else []:
        tabela = pasta / "quadro.md"
        if not tabela.is_file() or not camada_aberta(raiz, pasta.name):
            continue
        trabalhando += [pasta.name for l in tabela.read_text(encoding="utf-8", errors="replace").splitlines()
                        if l.startswith("|") and re.search(r"\|\s*trabalhando\s*\|?\s*$", l) and "cronos" not in l.lower()
                        and not parada(pasta, l)]
    if len(trabalhando) >= limite:
        onde = ", ".join(dict.fromkeys(trabalhando))
        barrar(f"Paralelo: {len(trabalhando)} agentes já trabalham ({onde}; o limite, `paralelo_max`, é {limite}, somando as camadas e "
               "os pedidos); espere um terminar e chame depois.")


def camada_aberta(raiz: Path, quadro: str) -> bool:
    return reg.quadro_aberto(raiz, quadro)


def medindo(raiz: Path, quadro: str) -> str:
    """A Camada 7 esperando o tempo do teste supremo, com a hora ainda por vir: devolve até quando (vazio, se não)."""
    if not quadro.startswith("camada-7"):
        return ""
    arquivo = raiz / ".delta-11" / "quadro" / quadro / "quadro.md"
    texto = registro_da_reabertura(raiz, arquivo)
    if texto is None and (arquivo.exists() or arquivo.is_symlink()):
        barrar("o quadro da medição precisa ser um arquivo próprio do produto.")
    m = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto or "", re.IGNORECASE)
    valor = m.group(1).strip().strip("*_ ").lower() if m else ""
    data = re.search(r"(\d{4}-\d{2}-\d{2})(?:[ t]+(\d{1,2}:\d{2}))?", valor) if valor.startswith("esperando o tempo") else None
    if not data:
        return ""  # sem a data no formato do quadro, a trava não sabe a hora: o vigia decide
    try:
        fim = datetime.strptime(data.group(1) + " " + (data.group(2) or "00:00"), "%Y-%m-%d %H:%M")
    except ValueError:
        return ""
    return data.group(0) if datetime.now() < fim else ""


def registro_da_reabertura(raiz: Path, arquivo: Path) -> str | None:
    """A prova pertence ao papel que escreve no endereço original."""
    try:
        if arquivo.resolve() != arquivo or not arquivo.is_relative_to(raiz) or not arquivo.is_file() or arquivo.stat().st_nlink != 1:
            return None
        return arquivo.read_text(encoding="utf-8")
    except (OSError, RuntimeError, UnicodeError):
        return None


def tamanho_da_abertura(texto: str) -> str:
    """Lê declarações do tamanho, inclusive em aberturas antigas com explicação e Markdown."""
    texto = re.sub(r"[*_`]", "", texto.casefold())
    portes = r"\b(pequeno|m[eé]dio|grande)\b"
    achados = set()
    for linha in texto.splitlines():
        campo = re.search(r"(?:^|[|;•]|\s- )\s*[-# ]*(?:tamanho|porte|caminho)(?: do produto)?\s*[:|]\s*(.*)", linha)
        if campo:
            valores = re.findall(portes, campo[1])
            # Um campo condicional, negativo ou com opções não declara o tamanho.
            if len(set(valores)) != 1 or re.search(r"\b(?:não|se|talvez)\b[^.;()]*" + portes, campo[1]):
                return ""
            achados.update(valores)
        if re.search(r"\b(?:não|se|talvez|seria|fosse|exemplo|poderia)\b", linha):
            continue
        for afirmacao in re.finditer(r"\b(?:produto|caminho)\s+(?:é\s+(?:classificado como\s+)?|adotado é\s+|escolhido é\s+|classificado como\s+)" + portes, linha):
            achados.add(afirmacao[1])
    normalizados = {valor.replace("medio", "médio") for valor in achados}
    return normalizados.pop() if len(normalizados) == 1 else ""


def reabertura_decidida(raiz: Path, origem: str, destino: str, ate: str, mensagem: str, tarefa: str) -> bool:
    camada = re.fullmatch(r"camada-([1-6])(?:-([1-6]))?-r[1-9][0-9]*", destino)
    if not camada or (camada[2] and camada[2] <= camada[1]):
        return False
    quadros = raiz / ".delta-11" / "quadro"
    pasta = quadros / destino
    quadro_destino = pasta / "quadro.md"
    selo = pasta / "selo.md"
    if selo.exists() or selo.is_symlink():
        texto = registro_da_reabertura(raiz, selo)
        decisoes = re.findall(r"^\s*decis[aã]o\s*:\s*(.*?)\s*$", (texto or "").replace("*", "").replace("_", ""), re.I | re.M)
        if [d.casefold() for d in decisoes] != ["bloqueado"]:
            return False
    if quadro_destino.exists() or quadro_destino.is_symlink():
        if not registro_da_reabertura(raiz, quadro_destino) or not camada_aberta(raiz, destino):
            return False
    abertura = registro_da_reabertura(raiz, quadros / origem / "abertura.md")
    tamanho = tamanho_da_abertura(abertura or "")
    if not tamanho:
        return False
    decisor = "arquiteto" if tamanho == "grande" else "cronos"
    referencia = f".delta-11/quadro/{destino}/linhas/{decisor}-1.md"
    campo = mensagem.strip() == referencia or re.fullmatch(r"\[[^\[\]\n]{1,80}\]\(" + re.escape(referencia) + r"\)", mensagem.strip())
    cifrada = re.fullmatch(r"gAAAA[A-Za-z0-9_=-]+", mensagem.strip())
    nome_de_reabertura = "quadro_" + destino.replace("-", "_") + "__reabertura"
    if not campo and not (cifrada and tarefa == nome_de_reabertura):
        return False
    linha = registro_da_reabertura(raiz, raiz / referencia)
    return (linha or "").splitlines() == [f"Reabertura: {origem} -> {destino}", f"Medição até: {ate}"]


DECISAO_DE_REABERTURA = re.compile(r"^[\s>*`-]*Reabertura\s*:\s*`?([a-z0-9-]+)\s*->\s*([a-z0-9-]+)`?[\s*`.]*$", re.M)


def origem_da_reabertura_nova(raiz: Path, destino: str) -> str:
    """A reaberta cuja pasta ainda não existe (a partida no Codex, que cifra a mensagem; issues #2 e #4) só nasce da decisão
    registrada: `Reabertura: <origem> -> <destino>` numa linha de quem decide (o CRONOS no pequeno e no médio, o ARQUITETO no
    grande), dentro do quadro da origem ainda aberto. O destino é a próxima revisão livre de uma camada já selada. Devolve a
    origem; vazio quando falta a decisão, quando o destino diverge ou quando há mais de uma origem para o mesmo destino."""
    camada = re.fullmatch(r"(camada-([1-6])(?:-([1-6]))?)-r([1-9][0-9]*)", destino)
    quadros = raiz / ".delta-11" / "quadro"
    if not camada or (camada[3] and camada[3] <= camada[2]) or not quadros.is_dir() or (quadros / destino).exists():
        return ""
    revisoes = {0 if p.name == camada[1] else int(p.name.rsplit("-r", 1)[1]) for p in quadros.iterdir()
                if p.is_dir() and re.fullmatch(re.escape(camada[1]) + r"(?:-r[1-9][0-9]*)?", p.name)}
    if not revisoes or int(camada[4]) != max(revisoes) + 1:
        return ""
    ultima = camada[1] + (f"-r{max(revisoes)}" if max(revisoes) else "")
    if not re.search(r"\bSELADO\b", registro_da_reabertura(raiz, quadros / ultima / "selo.md") or ""):
        return ""  # a camada ainda aberta se corrige nela mesma: reabrir é só o que já selou
    luz = tamanho_da_abertura(registro_da_reabertura(raiz, raiz / ".delta-11" / "luz.md") or "")
    origens = set()
    for origem in sorted(p for p in quadros.iterdir() if p.is_dir() and p.name != destino):
        if not camada_aberta(raiz, origem.name):
            continue
        tamanho = tamanho_da_abertura(registro_da_reabertura(raiz, origem / "abertura.md") or "") or luz
        decisor = {"grande": "arquiteto", "pequeno": "cronos", "médio": "cronos"}.get(tamanho)
        for linha in sorted((origem / "linhas").glob(f"{decisor}-*.md")) if decisor else []:
            if re.fullmatch(decisor + r"-[1-9][0-9]*\.md", linha.name) and any(
                    m[1] == origem.name and m[2] == destino for m in DECISAO_DE_REABERTURA.finditer(registro_da_reabertura(raiz, linha) or "")):
                origens.add(origem.name)
    return origens.pop() if len(origens) == 1 else ""


def barrar_na_medicao(raiz: Path, quadro: str, mensagem: str, tarefa: str = "") -> None:
    for origem in (raiz / ".delta-11" / "quadro").glob("camada-7*"):
        ate = medindo(raiz, origem.name)
        if ate and not reabertura_decidida(raiz, origem.name, quadro, ate, mensagem, tarefa):
            barrar(f"a Camada 7 mede o produto sozinho até {ate} ({origem.name}): até lá nenhum CRONOS dela trabalha; o pedido do dono espera o fim da medição (diga a ele quando ela acaba; o produto fora do ar é do SCOUT). Passada a hora, o vigia chama o CRONOS.")


def conferir_um_cronos(dados: dict, pedido: dict) -> None:
    """Um CRONOS por camada: com um trabalhando agora, o recado vai por mensagem (nesta conversa) ou espera (noutra)."""
    conduzido = reg.quadro_conduzido(dados.get("prompt") or "")
    declarado = dados.get("quadro_declarado") or ""
    if declarado:
        # O tradutor resolve o nome explícito contra uma única pasta real. A mensagem V2
        # chega cifrada ao gancho: não inventar texto nem inferir a camada mais recente.
        if pedido.get("motor") != "codex" or dados.get("quadro_declarado_origem") != "task_name":
            barrar("a declaração do quadro precisa vir do nome de tarefa conferido pelo Codex.")
        if any(q.lower() != declarado.lower() for q in reg.QUADRO_NA_MENSAGEM.findall(dados.get("prompt") or "")):
            barrar("o quadro declarado em task_name diverge da pasta na mensagem do CRONOS: cite só a pasta que ele conduz (o estado da camada anterior ele lê em .delta-11/estado/).")
        quadro = declarado
        pasta_declarada = motor.raiz().resolve() / ".delta-11" / "quadro" / quadro
        pedido_pequeno = re.fullmatch(r"pedido-[a-z0-9]+(?:-[a-z0-9]+)*", quadro)  # a pista expressa (19/12): nasce com o CRONOS dele, como no Claude Code
        if not pasta_declarada.is_dir() and not pedido_pequeno and not origem_da_reabertura_nova(motor.raiz().resolve(), quadro):
            barrar(f"a {quadro} ainda não existe e nasce só de uma reabertura decidida: quem decide (o CRONOS no pequeno e no médio, o "
                   f"ARQUITETO no grande) registra na linha dele, no quadro da origem ainda aberto, `Reabertura: <origem> -> {quadro}`, e o "
                   "destino é a próxima revisão livre de uma camada selada. Leve isso a quem decide; não crie a pasta à mão.")
    elif conduzido:
        quadro = conduzido
    elif conduzido is None:
        barrar("a mensagem que liga o CRONOS cita mais de uma pasta do quadro e não diz qual ele conduz: escreva 'Conduza .delta-11/quadro/<X>/' "
               "só para a que ele conduz (o estado da camada anterior ele lê em .delta-11/estado/).")
    else:
        complemento = " No Codex com mensagem cifrada, declare também task_name='quadro_<pasta_com_sublinhados>__<identificador>'." if pedido.get("motor") == "codex" else ""
        barrar("a mensagem que liga o CRONOS diz a pasta do quadro: 'Conduza .delta-11/quadro/<X>/'." + complemento)
    sessao = pedido["sessao"] or "sem-sessao"
    for vivo in reg.trabalhando_em(quadro):
        if vivo.get("sessao") == sessao:
            barrar(f"o CRONOS de {quadro} está trabalhando nesta conversa: mande o recado por mensagem (SendMessage para {vivo.get('agente')}).")
        barrar(f"o CRONOS de {quadro} trabalha em outra conversa aberta nesta pasta; espere ela terminar.")
    raiz = motor.raiz().resolve()
    tarefa = dados.get("task_name", "") if declarado and pedido.get("motor") == "codex" else ""
    barrar_na_medicao(raiz, quadro, dados.get("prompt") or "", tarefa)
    # A pista expressa (19/12): o pedido pequeno tem pasta e CRONOS próprios e roda mesmo com uma camada aberta, reaberta ou pausada por uma
    # reabertura. Antes, esta trava o mandava como brief da camada aberta; com uma reabertura que não mexe em código, ele esperava dias.
    if reg.pedidos_recentes(sessao):
        barrar("um CRONOS acabou de ser ligado nesta conversa e ainda não começou: ligue um por vez.")
    if not pedido.get("so_revisao"):  # a chamada que o Codex só revê não roda: nada a anotar
        reg.anotar_pedido(quadro, sessao, dados.get("task_name") or "")  # o Codex chama o agente pelo nome da tarefa, não só pelo agentId


def a_que_se_refere(registro: dict, alvo: str) -> bool:
    """O ID ou o nome exato comprovado: caminhos de tarefas diferentes não são aliases."""
    return reg.refere_ao_agente(registro, alvo.strip())


def conferir_mensagem(mapa: dict, papel: str, dados: dict, pedido: dict) -> None:
    para = dados.get("to") or ""
    sessao = pedido["sessao"] or "sem-sessao"
    if papel == "atlas" and "mensagem" in rotas_de(mapa, "atlas", "cronos"):
        alvo = next((r for r in reg.registros() if a_que_se_refere(r, para) and r.get("agente") and r.get("sessao") == sessao), None)
        if alvo:
            quadro = alvo.get("quadro", "")
            if any(v.get("sessao") != sessao for v in reg.trabalhando_em(quadro)):
                barrar(f"um CRONOS de {quadro} trabalha em outra conversa aberta: não acorde o desta; espere a outra terminar.")
            if reg.velho(alvo):
                barrar(f"{quadro} foi conduzido depois por um CRONOS de outra conversa: o desta tem o quadro velho na memória. Ligue um CRONOS novo, que segue pelo quadro.")
            barrar_na_medicao(motor.raiz().resolve(), quadro, dados.get("message") or "")
            return
        outro = next((r for r in reg.registros() if a_que_se_refere(r, para) and r.get("agente")), None)
        if outro or not para.strip() or "cronos" in para.lower():  # um coordenador por camada: nunca acordar um CRONOS que não é o confirmado desta conversa
            barrar(f"o ATLAS só manda mensagem a um CRONOS desta conversa, pelo agentId que a chamada devolveu ('{para}' não é um).")
    # Fora do coordenador, a mensagem é orientação: quem é do Delta-11 fala com quem precisa (a trava já barrou quem não é do time).


def conferir_pausa(raiz: Path, papel: str, ferramenta: str, arquivos: list[str], cwd: Path) -> None:
    """Pausar do dono: com .delta-11/pausa.md dizendo "pausado", nada roda; só o ATLAS, e o CRONOS marcando o quadro."""
    pausa = raiz / ".delta-11" / "pausa.md"
    texto = pausa.read_text(encoding="utf-8") if pausa.is_file() else ""
    todas = re.findall(r"situa[cç][aã]o\W*:([^\n]*)", texto, re.IGNORECASE)
    valor = todas[-1].strip().strip("*_ ").lower() if todas else ""  # vale a última linha Situação
    pausado = bool(re.search(r"(?<!n[ãa]o )\bpausad", valor)) and not valor.startswith(("retomad", "despausad"))
    if not pausado or papel in ("atlas", "scout") or ferramenta in ("Read", "Grep", "Glob"):  # o SCOUT mantém de pé o que já está no ar
        return

    def no_dia(caminho: str) -> bool:  # a própria linha (e, do CRONOS, o quadro)
        alvo = (Path(caminho).expanduser() if Path(caminho).expanduser().is_absolute() else cwd / caminho).resolve()
        copias = raiz / ".claude" / "worktrees"
        casa = copias / relativo(alvo, copias).split("/")[0] if dentro(alvo, copias) and alvo != copias else raiz
        rel = relativo(alvo, casa) if dentro(alvo, casa) else ""
        return bool(re.fullmatch(r"\.delta-11/quadro/[a-z0-9-]+/linhas/" + re.escape(papel) + r"-\d+\.md", rel.lower())
                    or (papel == "cronos" and re.fullmatch(r"\.delta-11/quadro/[a-z0-9-]+/quadro\.md", rel.lower())))
    em_dia = ferramenta in ("Write", "Edit") and bool(arquivos) and all(no_dia(a) for a in arquivos)  # todos os arquivos da ação
    if (papel == "cronos" and ferramenta == "SendMessage") or em_dia:
        return  # deixar a própria linha (e, o CRONOS, o quadro) em dia; o resto dos lugares a trava confere em seguida
    barrar("o dono pausou o projeto (.delta-11/pausa.md): nada roda até ele voltar; encerre deixando a sua linha em dia.")


def conferir(pedido: dict, raiz: Path, recem_criados: frozenset = frozenset()) -> str | None:
    """Confere um pedido (o pedido comum do tradutor) e DEVOLVE a frase da recusa, ou None quando libera. Não encerra o
    processo: é o que o servidor do Delta-11 usa. Um defeito inesperado também recusa (falha fechada). O vigia (main)
    encerra com a mesma frase."""
    try:
        decidir(pedido, raiz, recem_criados)
    except Recusa as recusa:
        return str(recusa)
    except Exception as erro:  # qualquer defeito barra: a trava nunca falha aberta
        return frase_da_recusa(f"defeito na trava ({type(erro).__name__}: {erro}).")
    return None


# ----- Etapa 3W — Windows direto: o que só existe no Windows (o Mac não passa por nada daqui) -----
# O terminal do Windows é o PowerShell, e a trava o lê com o leitor oficial dele (a gaveta, `ler_powershell`) em vez de adivinhar pelo texto.
# Os nomes alternativos (`:fluxo`, `\\?\`, o curto 8.3, o ponto no fim, `\\.\pipe\`) só existem no Windows e a trava os recusa antes de o
# comando chegar ao cercado.
LEITOR_DO_POWERSHELL = None  # os pulsos põem aqui um leitor de mentira; sem ele, o da gaveta do Windows
OUTROS_INTERPRETADORES = {"cmd", "powershell", "pwsh", "wsl", "bash", "sh", "mshta", "wscript", "cscript", "rundll32", "regsvr32", "msiexec",
                          "icacls", "takeown", "cacls", "mklink", "subst", "schtasks", "reg", "net", "net1", "netsh", "bitsadmin", "certutil"}
ARQUIVO_DE_SAIDA_QUE_NAO_GRAVA = {"$null", "nul", "/dev/null"}


def e_windows() -> bool:
    return os.name == "nt"


def gaveta_do_windows():
    """A gaveta do Windows (sistemas/windows.py, ao lado dos ganchos na pasta instalada, ou em 03-motor na fonte), carregada pelo caminho."""
    import importlib.util
    for pasta in (AQUI / "sistemas", AQUI.parent / "sistemas"):
        if (pasta / "windows.py").is_file():
            especificacao = importlib.util.spec_from_file_location("sistemas_windows_da_trava", pasta / "windows.py")
            modulo = importlib.util.module_from_spec(especificacao)
            especificacao.loader.exec_module(modulo)
            return modulo
    raise FileNotFoundError("falta a gaveta do Windows (sistemas/windows.py) ao lado dos ganchos")


def caminhos_do_pedido(pedido: dict) -> list[str]:
    """Os caminhos que um pedido de arquivo traz (as ferramentas de ler, buscar e escrever)."""
    dados = pedido["dados"] if isinstance(pedido["dados"], dict) else {}
    achados = list(pedido["arquivos"])
    for campo in ("file_path", "path", "notebook_path"):
        if isinstance(dados.get(campo), str):
            achados.append(dados[campo])
    if pedido["ferramenta"] == "Glob" and isinstance(dados.get("pattern"), str):
        achados.append(dados["pattern"])
    return achados


def conferir_nomes_alternativos(pedido: dict) -> None:
    """Só no Windows: recusa o caminho que é outro nome para o mesmo arquivo (`#837`, `#559`). Vale para as ferramentas de arquivo."""
    win = gaveta_do_windows()
    for caminho in caminhos_do_pedido(pedido):
        motivo = win.nome_alternativo(caminho)
        if motivo:
            barrar(f"o caminho {caminho} é {motivo}. Use o caminho comum, com o nome inteiro.")


def conferir_powershell(mapa: dict, papel: str, comando: str, cwd: Path, raiz: Path, base: Path) -> None:
    """O terminal do Windows (PowerShell): as conferências de texto do terminal de sempre (git, esteira, terminal vigiado) e, por cima, a lista
    de comandos e caminhos que o leitor oficial do PowerShell devolve: nome de programa montado na hora, outro interpretador, redirecionamento,
    mudar o que fica nas pastas protegidas (gravar, renomear, mover, apagar) e os nomes alternativos."""
    conferir_terminal(mapa, papel, comando, cwd, raiz, base)
    if CHAMA_A_ESTEIRA.search(sem_marcas_de_aspas(comando)) or CHAMA_A_CAIXA.search(sem_marcas_de_aspas(comando)):
        return  # a esteira e a caixa do produto só passam sozinhas na linha, e o terminal acabou de conferir
    win = gaveta_do_windows()
    try:
        lido = (LEITOR_DO_POWERSHELL or win.ler_powershell)(comando)
    except Exception as erro:
        barrar(f"o leitor do PowerShell não respondeu ({type(erro).__name__}): sem ler o comando a trava não o confere, e ele não roda.")
    if lido["erros"]:
        barrar(f"o PowerShell não entende este comando ({lido['erros'][0]}): feche as aspas e os parênteses e escreva um comando só por vez.")
    if lido["dinamicos"]:
        barrar("o comando monta o nome do programa na hora de rodar (`& $nome`, `& (...)`): escreva o nome do programa inteiro.")
    terminal = mapa["agentes"][papel]["terminal"]
    protegidos = [raiz / lugar for lugar in [".git", ".claude", *mapa["lugares_que_o_terminal_nao_grava"]] if "*" not in lugar]
    protegidos += [base / lugar for lugar in [".git", ".claude", ".delta-11"]]

    def resolver(caminho: str) -> Path:
        pasta = Path(caminho.strip().strip("'\"")).expanduser()
        return (pasta if pasta.is_absolute() else cwd / pasta).resolve()

    def toca_o_protegido(caminho: str) -> bool:
        alvo = resolver(caminho)
        return any(dentro(alvo, p) or dentro(p, alvo) for p in protegidos)

    def existe_ou_protegido(caminho: str) -> bool:
        if not caminho.strip():
            return False
        try:
            return resolver(caminho).exists() or toca_o_protegido(caminho)
        except (OSError, ValueError, RuntimeError):
            return True  # na dúvida, o `:` conta

    for comando_lido in lido["comandos"]:
        nome = win.cmdlet_de(comando_lido["nome"])
        programa = Path(nome).name.lower().removesuffix(".exe")
        if programa in OUTROS_INTERPRETADORES or nome in win.CMDLETS_QUE_ABREM_O_QUE_QUISER:
            barrar(f"`{comando_lido['nome']}` abre outro interpretador de comandos ou roda texto montado na hora, e por ele se passaria por cima da trava: escreva o comando direto, um programa por vez.")
        caminhos = win.caminhos_do_comando(comando_lido)
        de_arquivo = nome in win.CMDLETS_QUE_GRAVAM or nome in win.CMDLETS_QUE_LEEM
        em_parametro = win.caminhos_em_parametro(comando_lido)
        for caminho in caminhos:
            # O `:` de um fluxo escondido conta no cmdlet que lê ou grava arquivo, no parâmetro de caminho e quando o que vem antes do `:` existe ou é protegido.
            # No resto (o formato da hora, `+%Y-%m-%d %H:%M`; o texto de um `node -e`; um endereço `https://`) o `:` não é arquivo: as issues #11 e #13.
            motivo = win.nome_alternativo(caminho, fluxo=de_arquivo or caminho in em_parametro or existe_ou_protegido(win.antes_do_fluxo(caminho)))
            if motivo:
                barrar(f"o caminho {caminho} é {motivo}. Use o caminho comum, com o nome inteiro.")
        if nome in win.CMDLETS_QUE_GRAVAM:
            if terminal == "vigiado":
                barrar(f"o terminal do {papel} é vigiado: não grava arquivo, não copia, não apaga e não mexe no git.")
            for caminho in caminhos:
                if re.search(r"[*?\[]", caminho):
                    barrar(f"`{comando_lido['nome']}` com coringa (`*`, `?`) no caminho ({caminho}): diga o nome inteiro, para a trava conferir onde grava.")
                if toca_o_protegido(caminho):
                    verbo = "renomeia, move nem apaga" if nome in ("rename-item", "move-item", "remove-item") else "grava em"
                    barrar(f"o terminal não {verbo} {caminho}: ali ficam o histórico do git, as regras e as portas do Delta-11, e só o instalador e a esteira mexem nelas.")
    for redireciona in lido["redirecionamentos"]:
        if not redireciona["constante"]:
            barrar("o redirecionamento (`>`) manda para um caminho montado na hora: escreva o caminho inteiro.")
        caminho = redireciona["caminho"]
        motivo = win.nome_alternativo(caminho)
        if motivo:
            barrar(f"o caminho {caminho} é {motivo}. Use o caminho comum, com o nome inteiro.")
        if caminho.lower() in ARQUIVO_DE_SAIDA_QUE_NAO_GRAVA:
            continue
        if terminal == "vigiado":
            barrar(f"o terminal do {papel} é vigiado: não grava arquivo, não copia, não apaga e não mexe no git.")
        if toca_o_protegido(caminho):
            barrar(f"o terminal não grava em {caminho}: ali ficam o histórico do git, as regras e as portas do Delta-11, e só o instalador e a esteira mexem nelas.")


# Lei "Porta única do dono" (a primeira lei a virar programa): o que chega ao dono sai só do ATLAS.
FERRAMENTAS_QUE_FALAM_COM_O_DONO = ("AskUserQuestion", "PushNotification")
AVISO_NA_TELA_DO_DONO = re.compile(r"\b(osascript|terminal-notifier|notify-send|zenity|kdialog)\b")  # o Mac e o Linux (05/12)


def decidir(pedido: dict, raiz: Path, recem_criados: frozenset = frozenset()) -> None:
    """Levanta Recusa quando a trava barra; volta sem nada quando libera."""
    mapa = json.loads((AQUI / "lugares.json").read_text(encoding="utf-8"))
    papel = pedido["papel"]
    if papel not in mapa["agentes"]:
        barrar(f"papel desconhecido ('{papel or 'conversa sem papel'}'): nesta pasta só trabalham os agentes do Delta-11.")
    if e_windows():
        conferir_nomes_alternativos(pedido)  # Etapa 3W: só vale para o que só existe no Windows
    cwd = Path(pedido["pasta"] or raiz).resolve()
    copias = raiz / ".claude" / "worktrees"
    base = raiz
    if dentro(cwd, copias) and not dentro(copias, cwd):
        base = copias / relativo(cwd, copias).split("/")[0]  # candidata do coração: a cópia dela é a pasta dela
    ferramenta, dados, arquivos = pedido["ferramenta"], pedido["dados"], pedido["arquivos"]
    conferir_pausa(raiz, papel, ferramenta, arquivos, cwd)

    def resolver(caminho: str) -> Path:
        p = Path(caminho).expanduser()
        return (p if p.is_absolute() else cwd / p).resolve()

    if papel != "atlas" and (ferramenta in FERRAMENTAS_QUE_FALAM_COM_O_DONO
                             or (ferramenta == "Bash" and AVISO_NA_TELA_DO_DONO.search(dados.get("command", "")))):
        barrar("Porta única do dono: só o ATLAS fala com o dono. Escreva `PARA CRONOS:` na sua linha do quadro, e o pedido chega a ele pelo ATLAS.")
    if ferramenta in ("Write", "Edit", "NotebookEdit"):
        if not arquivos:
            barrar("pedido de escrita sem arquivo.")
        for caminho in arquivos:  # todo arquivo que a ação escreve (no Claude Code, um só): um proibido barra a ação inteira
            alvo = resolver(caminho)
            conferir_escrita(mapa, papel, base, alvo, raiz, recem_criados)
            if papel == "atlas" and ferramenta != "Write" and not pode_ler(papel, lugar_de(mapa, relativo(alvo, base))):
                conferir_leitura(mapa, papel, raiz, alvo, pasta=False)
        if papel == "cronos" and pedido["agente_id"]:
            quadros = set()
            for caminho in arquivos:
                quadro_escrito = re.match(r"\.delta-11/quadro/([A-Za-z0-9-]+)/", relativo(resolver(caminho), raiz))
                if quadro_escrito:
                    quadros.add(quadro_escrito.group(1).lower())
            if quadros and not pedido.get("so_revisao"):  # a escrita que o Codex só revê não roda: nada a anotar
                motivo = reg.anotar_quadros(pedido, quadros)
                if motivo:
                    barrar(motivo)
    elif ferramenta == "Read":
        conferir_leitura(mapa, papel, raiz, resolver(dados.get("file_path") or ""), pasta=False)
    elif ferramenta in ("Grep", "Glob"):
        pasta = resolver(dados.get("path") or str(cwd))
        padrao = dados.get("pattern", "") if ferramenta == "Glob" else ""
        if padrao and not re.search(r"[*?\[{]", padrao):
            conferir_leitura(mapa, papel, raiz, resolver(str(pasta / padrao)), pasta=False)  # caminho exato: é um arquivo
            return
        fixo = re.split(r"[*?\[{]", padrao)[0]
        if fixo and "/" in fixo:
            pasta = resolver(str(pasta / fixo.rsplit("/", 1)[0]))
        resto = padrao[len(fixo.rsplit("/", 1)[0]) + 1:] if "/" in fixo else padrao
        funda = ferramenta == "Grep" or "**" in padrao or "/" in resto  # `.delta-11/*` só lista o que está direto ali
        conferir_leitura(mapa, papel, raiz, pasta, pasta=(pasta.is_dir() or not pasta.exists()) and funda, glob=ferramenta == "Glob")  # a listagem não respeita o .gitignore
    elif ferramenta in ("Bash", "PowerShell") and mapa["agentes"][papel]["terminal"] not in ("livre", "vigiado"):
        # Quem não tem terminal (ARQUITETO, PESQUISADOR, Documentador): no Claude Code a lista de ferramentas já o tira; a trava barra do mesmo jeito.
        barrar(f"o {papel} não tem terminal: quem constrói roda o produto; o ATLAS e o CRONOS olham pelo terminal vigiado; os outros pedem a quem tem.")
    elif ferramenta == "Bash":
        if dados.get("dangerouslyDisableSandbox") and papel not in (mapa.get("ferramentas_de_fora") or {}).get("livres", []):
            barrar(f"o {papel} roda o terminal dentro da caixa de areia: fora dela, só o ATLAS (decisão de 2026-11-29).")
        conferir_terminal(mapa, papel, dados.get("command", ""), cwd, raiz, base)
    elif ferramenta == "PowerShell" and e_windows():  # o terminal do Windows (Etapa 3W): conferido pelo leitor oficial do PowerShell
        conferir_powershell(mapa, papel, dados.get("command", ""), cwd, raiz, base)
    elif ferramenta == "PowerShell":  # fora do Windows ele não existe: não passa sem conferir
        barrar("o terminal PowerShell ainda não é conferido pela trava do Delta-11 neste sistema: use o terminal que ela confere.")
    elif ferramenta == "Agent":
        conferir_chamada(mapa, papel, dados, pedido, raiz)
    elif ferramenta == "SendMessage":
        conferir_mensagem(mapa, papel, dados, pedido)
    elif ferramenta.startswith("mcp__"):
        conferir_ferramenta_de_fora(mapa, papel, ferramenta, dados if isinstance(dados, dict) else {}, raiz, pedido)
    elif ferramenta == "TaskStop" and papel == "atlas":
        alvo = next((r for r in reg.registros() if r.get("agente") and r.get("sessao") == pedido.get("sessao")
                     and a_que_se_refere(r, str(dados.get("task_id") or ""))), None)
        if pedido.get("motor") == "codex" and not alvo:
            barrar("o ATLAS só para um CRONOS desta conversa, pelo identificador confirmado da chamada.")
        if alvo and alvo.get("trabalhando") and reg.conversa_roda(alvo) and reg.equipe_tem_sinal(alvo, raiz):
            barrar("este CRONOS tem agentes trabalhando (há atividade recente da equipe): pará-lo para todos eles. Mande-lhe mensagem para trocar só o "
                   "agente parado; se tudo parar, o próximo vigia o dá como caído.")
        if not pedido.get("confirmar_depois") and not pedido.get("so_revisao"):
            reg.parado(alvo["agente"] if alvo else str(dados.get("task_id") or ""))  # Codex confirma no PostToolUse; os demais mantêm o fluxo existente.


def barrar_o_processo(motivo: str) -> None:
    """O vigia: a frase da trava na saída de erros e o código 2."""
    motor.barrar(frase_da_recusa(motivo))


def main() -> None:
    try:
        pedido = motor.ler()  # pelo tradutor do programa dito no comando; sem programa dito, barra
    except motor.SemPrograma as erro:
        barrar_o_processo(str(erro))
    except (ValueError, OSError) as erro:
        barrar_o_processo(str(erro) if getattr(erro, "mostrar", False) else "a trava não conseguiu ler o pedido.")  # o tradutor do Codex diz o que não entendeu
    try:
        raiz = motor.raiz().resolve()
    except motor.SemRaiz as erro:
        barrar_o_processo(str(erro))
    try:
        reg.anotar_sono()  # antes da ferramenta: o primeiro gancho depois de o Mac acordar guarda o sono
    except OSError:
        pass
    frase = conferir(pedido, raiz)
    if frase:
        motor.barrar(frase)
    if pedido.get("corrigir") and not motor.acerta_a_chamada():
        motor.barrar(pedido["corrigir_frase"])  # o programa não sabe trocar os dados da chamada: a trava diz o jeito certo
    try:
        liberacao = motor.liberar(pedido, raiz)  # o carimbo do Codex nas ferramentas do servidor do Delta-11; os outros programas não têm o que dizer
    except Exception as erro:  # sem o carimbo o servidor recusaria de qualquer jeito: a trava diz o motivo
        barrar_o_processo(str(erro) if getattr(erro, "mostrar", False) else f"defeito ao carimbar o pedido ({type(erro).__name__}: {erro}).")
    if liberacao:
        print(liberacao)
    sys.exit(0)


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    try:
        main()
    except SystemExit:
        raise
    except Exception as erro:  # qualquer defeito barra: a trava nunca falha aberta
        barrar_o_processo(f"defeito na trava ({type(erro).__name__}: {erro}).")
