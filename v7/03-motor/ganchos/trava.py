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

import fnmatch
import glob as glob_do_disco
import unicodedata
import hashlib
import json
import os
from datetime import datetime
import subprocess
import re
import tempfile
import shlex
import shutil
import stat
import sys
from pathlib import Path, PurePosixPath

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
try:  # sem uma peça ao lado (ou com ela quebrada) a trava falha fechada: barra tudo, nunca deixa passar
    import registro_de_cronos as reg  # noqa: E402
    import motor  # noqa: E402
    import segredos as que_arquivo  # noqa: E402 (a função única que diz que arquivo é cada nome)
    import leitor_de_comando as leitor  # noqa: E402 (lê o comando do terminal como o terminal lê)
except Exception as _erro_ao_carregar:  # noqa: BLE001 (também SyntaxError de uma peça quebrada)
    sys.stderr.write(f"TRAVA DO DELTA-11: a trava não carregou uma peça dela ({type(_erro_ao_carregar).__name__}: {_erro_ao_carregar}); "
                     "até o instalador repor a peça, nada passa (nem a leitura dos segredos do produto, o `.env`). Avise o ATLAS.\n")
    sys.exit(2)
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
GIT_SO_LE = {"grep", "log", "show", "diff", "status", "ls-files", "ls-tree", "blame", "shortlog"}
OPCOES_DO_GIT_COM_VALOR = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env"}


def git_que_muda(cru: str) -> re.Match | None:
    """O `GIT_QUE_MUDA`, menos quando a palavra é só um argumento de um subcomando que lê (rodada 7, 27/12): em `git grep -n KEY -- config/app.json`,
    o `config` é a pasta, não o `git config`, e a recusa dizia "não grava arquivo" para uma busca."""
    for achado in GIT_QUE_MUDA.finditer(cru):
        trecho = cru[achado.start():achado.start(1)]
        comeco = re.match(r"(?:^|[;&|(\n]\s*|(?:sh|bash|zsh|dash)\s+-\w*c\w*\s+)(?:\w+=\S*\s+)*(?:(?:env|exec|nohup|time|command|sudo)\s+)*git\b", trecho)
        palavras, subcomando = (trecho[comeco.end():].split() if comeco else []), None
        while palavras:
            palavra = palavras.pop(0)
            if palavra in OPCOES_DO_GIT_COM_VALOR:
                palavras = palavras[1:]
            elif not palavra.startswith("-"):
                subcomando = palavra
                break
        if subcomando not in GIT_SO_LE:  # sem subcomando antes, a palavra é o próprio subcomando (`git commit`)
            return achado
    return None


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
    limpo = caminho.replace("$PWD", str(raiz or "")).replace("${PWD}", str(raiz or "")).rstrip("/\\")
    if raiz is not None and limpo and minusculo(Path(limpo)) in (minusculo(raiz), minusculo(raiz.resolve())):
        return True
    limpo = limpo.replace("\\", "/")  # no Windows o caminho vem com a barra invertida (`.claude\\worktrees\\agent-x`); o padrão é de `/`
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
    """O comando sem o texto que cada programa de busca procura, para a trava conferir onde a busca lê. Comando que não se lê (aspas abertas) volta inteiro."""
    palavras = palavras_sem_o_padrao_da_busca(comando)
    return comando if palavras is None else " ".join(palavras)


def palavras_sem_o_padrao_da_busca(comando: str) -> list[str] | None:
    """As palavras do comando, sem as aspas e sem o texto procurado (o primeiro argumento solto, ou o valor de -e, --regexp e -Pattern;
    no findstr, o /c:texto). None: o comando não se lê (aspas abertas)."""
    try:  # a barra invertida fica como está (no Windows ela separa as pastas: `.\\.env`), guardada num marcador enquanto se lê
        lexico = shlex.shlex(comando.replace("\\", "\0"), posix=True, punctuation_chars=True)
        lexico.whitespace_split = True
        palavras = [palavra.replace("\0", "\\") for palavra in lexico]
    except ValueError:
        return None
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
    return ficam


# As chaves do terminal (25/12): `.e{nv,x}` vira `.env .ex`, e `.e{m..n}v` vira `.emv .env`, antes de o programa ver o nome.
TETO_DE_NOMES = 1000
PEDACO_DO_TERMINAL = re.compile(r"\\.|\$\{[^}]*\}|'[^']*'|\"(?:[^\"\\]|\\.)*\"|.", re.DOTALL)  # um escape, uma variável, um texto entre aspas ou uma letra
TEXTO_QUE_O_COMANDO_MANDA = re.compile(r"^((?!.*\b(?:sh|bash|zsh|dash|eval)\b).*<<-?\s*[\"']?(\w+).*\n)(?:.*\n)*?[ \t]*\2[ \t]*$", re.MULTILINE)
SEQUENCIA = re.compile(r"(-?\d+)\.\.(-?\d+)(?:\.\.-?\d+)?|(.)\.\.(.)(?:\.\.-?\d+)?", re.DOTALL)
TERMINAL_EM_LINHA = re.compile(r"\b(?:sh|bash|zsh|dash|eval)\b\s+(?:-\w*c\w*\b|[\"'])")


class NomesDemais(Exception):
    """As chaves do comando abrem mais nomes do que a trava confere."""


def nomes_da_palavra(pedacos: list[str]) -> list[str]:
    """Os nomes que uma palavra com chaves vira, na regra do bash e do zsh: as chaves valem com uma vírgula ou uma sequência (`a..z`, `1..9`) dentro."""
    abertas, pares, virgulas = [], {}, {}
    for i, pedaco in enumerate(pedacos):
        if pedaco == "{":
            abertas.append(i)
            virgulas[i] = []
        elif pedaco == "," and abertas:
            virgulas[abertas[-1]].append(i)
        elif pedaco == "}" and abertas:
            pares[abertas.pop()] = i

    def abrir(inicio: int, fim: int) -> list[str]:
        nomes, i = [""], inicio
        while i < fim:
            opcoes, depois = [pedacos[i]], i + 1
            if i in pares:
                fecha = pares[i]
                sequencia = SEQUENCIA.fullmatch("".join(pedacos[i + 1:fecha]))
                if virgulas[i]:
                    limites = [i, *virgulas[i], fecha]
                    opcoes, depois = [nome for a, b in zip(limites, limites[1:]) for nome in abrir(a + 1, b)], fecha + 1
                elif sequencia:
                    de, ate = (int(sequencia[1]), int(sequencia[2])) if sequencia[1] else (ord(sequencia[3]), ord(sequencia[4]))
                    de, ate = min(de, ate), max(de, ate)
                    if ate - de >= TETO_DE_NOMES:
                        raise NomesDemais
                    opcoes, depois = [str(n) if sequencia[1] else chr(n) for n in range(de, ate + 1)], fecha + 1
                    if sequencia[1] and re.search(r"(?:^|\.\.)-?0\d", sequencia[0]):  # `{08..11}`: o zsh e o bash novo completam com zeros; o bash do Mac, não
                        largura = max(len(sequencia[1]), len(sequencia[2]))
                        opcoes = list(dict.fromkeys(opcoes + [str(n).zfill(largura) for n in range(de, ate + 1)]))
            if len(nomes) * len(opcoes) > TETO_DE_NOMES:
                raise NomesDemais
            nomes, i = [nome + opcao for nome in nomes for opcao in opcoes], depois
        return nomes

    return abrir(0, len(pedacos))


def com_as_chaves_abertas(comando: str) -> str:
    """O comando como o terminal o entende depois de abrir as chaves. Entre aspas elas são texto, a não ser no comando de um `sh -c`. A palavra
    que é só uma sequência de números (`{1..5000}`) fica como está: número nenhum é nome de segredo."""
    if "{" not in comando:
        return comando
    em_linha, saida, palavra, total = bool(TERMINAL_EM_LINHA.search(comando)), [], [], 0
    for pedaco in [*PEDACO_DO_TERMINAL.findall(comando), ""]:
        if pedaco and not re.fullmatch(r"[\s;|&<>()]", pedaco):
            if em_linha and len(pedaco) > 2 and pedaco[0] in "'\"":
                pedaco = pedaco[0] + com_as_chaves_abertas(pedaco[1:-1]) + pedaco[-1]
            palavra.append(pedaco)
            continue
        inteira = "".join(palavra)
        nomes = [inteira] if "{" not in palavra or re.fullmatch(r"\{-?\d+\.\.-?\d+(?:\.\.-?\d+)?\}", inteira) else nomes_da_palavra(palavra)
        total += len(nomes) - 1
        if total > TETO_DE_NOMES:
            raise NomesDemais
        saida += [" ".join(nomes), pedaco]
        palavra = []
    return "".join(saida)


def escritas_do_comando(papel: str, comando: str) -> list[str]:
    """O comando como foi escrito e, se tem chaves que abrem, como o terminal o entende. O ATLAS escreve arquivos pelo terminal: se as chaves
    passam do teto, o texto que ele manda gravar (`<<'FIM'`, onde o terminal não abre chaves) fica de fora da conta."""
    for conferido in (comando, TEXTO_QUE_O_COMANDO_MANDA.sub(r"\1", comando)) if papel == "atlas" else (comando,):
        try:
            return list(dict.fromkeys((comando, com_as_chaves_abertas(conferido))))
        except (NomesDemais, RecursionError):
            continue
    barrar(f"as chaves deste comando abrem nomes demais para conferir (mais de {TETO_DE_NOMES}): escreva os caminhos, ou use menos chaves.")
    return []


# O `git grep` sem pasta (25/12) procura no produto inteiro, sem precisar de `-r`: vale a resposta da busca em tudo.
# As extensões de código. O que não está aqui pode alcançar um segredo (`*.json`, o `credentials.json`; `*.sh`, o `.env.sh`).
SO_CODIGO = re.compile(r"(?:\*\*/)?\*(?:\.\w+)*\.(?:[cm]?[jt]s|[jt]sx|vue|svelte|astro|html|css|scss|less|py|rb|php|go|rs|java|kt|swift|dart|cs|c|h|cpp|sql|md|mdx)")
COM_VALOR_NO_GIT_GREP = re.compile(r"-[^efABCmO-]*[ABCm]|--(?:max-|th|con|af|be)[a-z-]*")  # o git aceita a opção abreviada


# Rodada 6 (26/12): o comando é lido pelo leitor_de_comando.py, como o terminal lê, e não mais por expressões. Cada comando simples que roda o git
# vai ao _este_git_grep_e_em_tudo com os lugares de onde a busca pode partir. A trava só segue o `cd` numa forma que ela sabe onde deixa o terminal:
# `cd <pasta escrita> && git grep ...`, com `| <programa>` depois; fora dela, a busca vale como se partisse da raiz, e a pasta dita tem de existir.
SHELLS = re.compile(r"(?:ba|da|k|mk|z|tc|c|fi|y|a|)sh|busybox|nu|xonsh|pwsh|powershell")  # os terminais que rodam um texto como comando
MUDA_DE_PASTA = {"cd", "pushd", "popd", "chdir", "source", ".", "eval"}
# Os programas cujas palavras são só texto (o que se imprime, se procura ou vai na mensagem do commit), nunca um comando que roda.
SO_TEXTO = {"echo", "printf", "grep", "egrep", "fgrep", "rg", "ag", "ack", "git", "test", "[", "[[", "cat", "tee", "wc", "head", "tail", "sort"}
PROGRAMA_QUE_MUDA = re.compile(r"[$\0{*?]|.\[")  # `$x`, a resposta de outro comando, `{git,grep}`, `gi?`: o programa só se sabe na hora de rodar
PASTA_ESCRITA = re.compile(r"[\w./@][\w./@+-]*")


def _nome_do_programa(palavra: str) -> str:
    return re.split(r"[\\/]", palavra.replace("\0", ""))[-1].lower().lstrip("=").removesuffix(".exe")  # `=git` do zsh, `/usr/bin/git`, `git.exe`


def _sai_da_pasta(palavra: str) -> bool:
    """A palavra cita um lugar fora da pasta do `cd`: `..` no caminho ou a casa (`~`)."""
    return palavra.startswith("~") or ".." in re.split(r"[\\/]", palavra)


def _pasta_escrita(pasta: str, comando: str) -> bool:
    """A pasta do `cd` está escrita como é, sem nada que o terminal troque: só letras, números e `./@+-`, ou entre aspas no comando (`cd "src/com
    espaco"`, `cd 'src/[id]'`), que é onde o terminal não abre curingas. Nunca sobe (`..`) nem vai à casa (`~`)."""
    if "\0" in pasta or pasta.startswith("-") or _sai_da_pasta(pasta):
        return False
    entre_aspas = re.match(r"\s*cd\s+(?:'([^']*)'|\"([^\"$`\\\\!]*)\")\s*&&", comando)  # as aspas são as do próprio `cd`, no começo
    return bool(PASTA_ESCRITA.fullmatch(pasta)) or bool(entre_aspas and pasta in entre_aspas.groups())


def _o_comando_da_valor_a(nome: str, comando: str, comandos: list) -> bool:
    """O comando dá valor ao nome (`X=-f...`, `export X`, `for X in`, `read X`, `printf -v X`) ou lê os valores de um arquivo (`. ./vars`): aí
    o `"$X"` pode virar uma opção do git (`-f<arquivo>`), e o valor só se sabe na hora. Fora disso, o nome vem de antes, e o agente não o escolhe."""
    return (any({"source", "."}.intersection(palavras[:3]) for palavras in comandos)
            or bool(re.search(rf"(?<![\w$])(?<!\$\{{){re.escape(nome)}(?!\w)", comando)))


def git_grep_em_tudo(comando: str, raiz: Path, cwd: Path, de_dentro: bool = False) -> bool:
    """O comando tem um `git grep` sem pasta do código (sem pasta nenhuma, na raiz, com um curinga que pega tudo, ou numa pasta que guarda um
    segredo). `de_dentro`: o comando é o texto que outro programa roda (`sh -c '...'`), e não se sabe onde o terminal dele está."""
    sem_aspas = re.sub(r"[\\'\"`]", "", comando.replace("\\\n", ""))
    try:
        comandos = leitor.ler(comando)
    except (leitor.NaoLi, RecursionError):  # não li: o que fala em git e em grep, ou em git e troca algo na hora de rodar, é barrado
        return "git" in sem_aspas.lower() and ("grep" in sem_aspas.lower() or bool(re.search(r"[$`]", comando)))
    if not any("grep" in palavra.replace("\0", "").lower() for palavras in comandos for palavra in palavras) and "grep" not in sem_aspas.lower():
        return False  # caminho rápido: quase todo comando sai aqui
    while len(comandos) > 1 and comandos[-1][:1] == ["cd"] and not comandos[-1].fundo and comandos[-1].antes in ("&&", ";"):
        comandos = comandos[:-1]  # `... && cd ..` no fim: a volta de pasta depois de tudo não muda onde nada leu
    primeiro = comandos[0] if comandos else []
    # O `cd <pasta escrita>` no começo, solto ou dentro de um parêntese (`(cd src && git grep KEY)`). Com `&&`, o resto só roda se ele entrou;
    # com `;` ou uma linha nova (rodada 7, 27/12), só quando a pasta existe e se deixa entrar: aí o `cd` não falha.
    entra = bool(len(primeiro) == 2 and primeiro[0] == "cd" and primeiro.fundo <= 1 and _pasta_escrita(primeiro[1], comando)
                 and os.path.isdir(cwd / primeiro[1]) and os.access(cwd / primeiro[1], os.X_OK))
    pasta = primeiro[1] if (len(primeiro) == 2 and primeiro[0] == "cd" and primeiro.fundo <= 1 and len(comandos) > 1
                            and (comandos[1].antes == "&&" or entra and comandos[1].antes in (";", "\n"))
                            and comandos[1].fundo == primeiro.fundo and _pasta_escrita(primeiro[1], comando)) else None
    outro_cd = any(MUDA_DE_PASTA.intersection(palavras[:3]) and not (k == 0 and pasta) for k, palavras in enumerate(comandos))
    if pasta and any(_sai_da_pasta(palavra) for palavras in comandos[1:] for palavra in palavras):  # `| cat - ../credentials.json`
        outro_cd = True
    seguro = pasta is not None and not de_dentro  # enquanto só houve `&&` e `|`, o terminal está na pasta do `cd`
    sabido = not de_dentro and not outro_cd
    valores = _valores_simples(comando, comandos)
    for k, palavras in enumerate(comandos):
        juntos = ("|", "&&", ";", "\n", "||") if entra else ("|",)  # a pasta existe: o terminal segue nela até o fim do parêntese do `cd`
        if k and (palavras.antes not in juntos and not (k == 1 and palavras.antes == "&&") or palavras.fundo != primeiro.fundo):
            seguro = False  # outro parêntese, ou fora do do `cd`: o terminal pode estar noutra pasta
        casas = ([cwd / pasta] if pasta else [cwd]) if sabido and (not pasta or (seguro and k)) else [raiz, cwd]
        while palavras and re.match(r"[A-Za-z_]\w*\+?=", palavras[0]):  # `X=1 git grep`: a atribuição não é o programa
            palavras = palavras.sem_a_primeira()
        if not palavras:
            continue
        nomes = [_nome_do_programa(palavra) for palavra in palavras]
        if palavras[0] not in ("[", "[[") and PROGRAMA_QUE_MUDA.search(palavras[0]) and ("grep" in nomes or "git" in sem_aspas.lower()):
            return True
        if "eval" in nomes:
            resto = " ".join(palavras[nomes.index("eval") + 1:])
            if "\0" in resto or "$" in resto or git_grep_em_tudo(resto, raiz, cwd, True):
                return True
        if any(SHELLS.fullmatch(nome) for nome in nomes) and (palavras.antes == "|" or palavras.entrada) and "git" in sem_aspas.lower():
            return True  # o terminal lê o comando pela entrada (`| sh`, `sh <<< '...'`)
        if nomes[0] not in SO_TEXTO:  # o texto que outro programa roda: `sh -c '...'`, `trap '...'`, `python3 -c "os.system('...')"`
            if any(re.search(r"\s", palavra) and "grep" in palavra and git_grep_em_tudo(palavra, raiz, cwd, True) for palavra in palavras):
                return True
            if palavras.entrada and "git" in sem_aspas.lower():  # e o que ele lê pela entrada (`python3 <<EOF`)
                return True
        if "git" not in nomes:
            continue
        g = nomes.index("git")
        antes_do_git, depois = palavras[:g], list(palavras[g + 1:])
        if depois and PROGRAMA_QUE_MUDA.search(depois[0]):  # `git $x`, `git grep$(true)`: o que o git roda só se sabe na hora
            return True
        if any(palavra.lower().startswith("alias.") for palavra in depois) and any("grep" in palavra.lower() for palavra in depois):
            return True  # `git -c alias.g=grep g KEY`, `git config alias.g grep`
        if any(p in ("-C", "--chdir") or p.startswith("--chdir=") for p in antes_do_git):  # `env -C`
            casas = [raiz, cwd]
        if {"xargs", "-exec", "-execdir"}.intersection(antes_do_git) and "grep" in depois:  # as pastas chegam depois, pela entrada ou pelo find
            return True
        if len(casas) == 1 and comando.count("PWD") == len(re.findall(r"\$\{?PWD\b\}?", comando)):  # `"$PWD/src"`, com o terminal onde se sabe
            depois = [re.sub(r"^\$(?:PWD\b|\{PWD\})", lambda _: str(casas[0]), palavra) for palavra in depois]
        for variante in _com_os_valores(depois, valores):
            if _este_git_grep_e_em_tudo(variante, raiz, casas, lambda nome: nome not in valores and _o_comando_da_valor_a(nome, comando, comandos),
                                        pelo_git=not re.search(r"(?<![\w$])GIT_\w*=|\bexport\b", comando)):
                return True
    return False


VALOR_SIMPLES = re.compile(r"[\w./@+][\w./@+-]*")
TETO_DE_VARIANTES = 64


def _valores_simples(comando: str, comandos: list) -> dict[str, list[str]]:
    """Os nomes que o próprio comando liga a valores escritos, sem nada que o terminal troque (rodada 7, 27/12): `dir=src; git grep KEY -- "$dir"`
    e `for t in KEY tela; do git grep -n "$t" -- src; done`. Vale só quando todo lugar em que o nome aparece sem `$` é uma destas ligações (sem
    `read`, `export`, `printf -v` nem `source`), e nenhum valor começa com `-` (o git o leria como opção). O resto fica com a regra de antes."""
    ligados: dict[str, list[str]] = {}
    vezes: dict[str, int] = {}
    for palavras in comandos:
        if palavras.fundo or palavras.antes not in ("", ";", "\n", "&&"):
            continue
        if palavras[:1] == ["for"] and len(palavras) >= 3 and palavras[2] == "in" and re.fullmatch(r"[A-Za-z_]\w*", palavras[1]):
            ligados.setdefault(palavras[1], []).extend(palavras[3:])
            vezes[palavras[1]] = vezes.get(palavras[1], 0) + 1
        elif palavras and all(re.fullmatch(r"[A-Za-z_]\w*=.*", palavra, re.DOTALL) for palavra in palavras):
            for palavra in palavras:
                nome, _, valor = palavra.partition("=")
                ligados.setdefault(nome, []).append(valor)
                vezes[nome] = vezes.get(nome, 0) + 1
    if any({"source", "."}.intersection(palavras[:3]) for palavras in comandos):
        return {}
    return {nome: sorted(set(lista)) for nome, lista in ligados.items()
            if lista and all(VALOR_SIMPLES.fullmatch(valor) for valor in lista)
            and len(re.findall(rf"(?<![\w$])(?<!\$\{{){re.escape(nome)}(?!\w)", comando)) == vezes[nome]}


def _com_os_valores(palavras: list[str], valores: dict[str, list[str]]) -> list[list[str]]:
    """As palavras com cada combinação dos valores ligados no lugar do `$nome` (o `"$t"` do `for` vale por `KEY` e por `tela`)."""
    usados = [nome for nome in valores if any(re.search(rf"\$(?:{re.escape(nome)}(?!\w)|\{{{re.escape(nome)}\}})", palavra) for palavra in palavras)]
    variantes = [list(palavras)]
    for nome in usados:
        variantes = [[re.sub(rf"\$(?:{re.escape(nome)}(?!\w)|\{{{re.escape(nome)}\}})", lambda _: valor, palavra) for palavra in variante]
                     for variante in variantes for valor in valores[nome]]
        if len(variantes) > TETO_DE_VARIANTES:
            return [list(palavras)]  # combinações demais: vale a regra de antes, sem os valores
    return variantes


def um_segredo_termina_com(extensao: str, raiz: Path) -> bool:
    """Um segredo da raiz ou do cofre tem esta extensão (o `.env.php`, uma nota `.md`), ou um dos dois lugares não se deixou olhar."""
    sem_olhar: list[OSError] = []
    da_raiz = [nome for nome in next(os.walk(raiz, onerror=sem_olhar.append), ("", [], []))[2] if nome.lower().startswith(".env.")]
    do_cofre = [nome for _, _, nomes in os.walk(raiz / ".delta-11" / "cofre", onerror=sem_olhar.append) for nome in nomes]
    return any(map(que_arquivo.nao_se_deixou_olhar, sem_olhar)) or any(nome.lower().endswith(extensao) for nome in da_raiz + do_cofre)


def arquivo_de_padroes_arriscado(arquivo: str) -> bool:
    """O arquivo que o `-f` manda o git ler (rodada 6, 26/12): o git o lê inteiro e, quando uma linha não é uma expressão que ele entende, mostra a
    linha no erro (`fatal: In '.env' at 1, 'SEGREDO=ab(c'`). Vale um arquivo escrito por inteiro, dentro de onde o terminal está e que não é
    segredo; o curinga (`.en*`), o nome que o terminal troca (`"$X"`), a resposta de outro comando, a subida (`..`), a casa e o caminho desde a
    raiz do disco ficam de fora."""
    if arquivo == "-":  # os padrões chegam pela entrada
        return False
    return bool("\0" in arquivo or re.search(r"[*?\[$]", arquivo) or re.match(r"[~/\\]|[A-Za-z]:", arquivo) or ".." in re.split(r"[\\/]", arquivo)
                or que_arquivo.e_arquivo_de_segredo(que_arquivo.partes_estritas([arquivo])))


CONFIGURACAO_SO_DA_TELA = re.compile(r"(?i)(?:color\.[\w.-]+|grep\.(?:linenumber|column|patterntype|extendedregexp|fullname)|core\.quotepath)(?:=[\w.-]*)?")


def _este_git_grep_e_em_tudo(argumentos: list[str], raiz: Path, casas: list[Path], ganha_valor=lambda nome: False, pelo_git: bool = False) -> bool:
    """`argumentos`: o que vem depois de `git`. `casas`: de onde a busca parte; quando não dá para saber, os lugares que a pasta dita não pode abrir.
    `ganha_valor`: o próprio comando dá valor a este nome (`_o_comando_da_valor_a`). `pelo_git`: o comando não mexe no ambiente do git (`GIT_DIR=`),
    então a trava pode perguntar ao git que arquivos a pasta dita tem (rodada 7, 27/12)."""
    if "\0" in "".join(argumentos):  # a resposta de outro comando pode trazer uma pasta junto do texto procurado, ou vir colada em `grep`
        return "grep" in [argumento.replace("\0", "") for argumento in argumentos]
    partida, i = ".", 0
    while argumentos[i:] and argumentos[i].startswith("-"):  # as opções do próprio git, antes de `grep`
        if argumentos[i] == "-C":
            partida, i = os.path.join(partida, *argumentos[i + 1:i + 2]), i + 1
        elif argumentos[i] == "-c" and CONFIGURACAO_SO_DA_TELA.fullmatch("".join(argumentos[i + 1:i + 2])):  # `-c color.ui=never`: só muda a tela
            i += 1
        elif argumentos[i] not in ("--no-pager", "-P", "-p", "--paginate"):  # as outras podem mudar o lugar da leitura (`--git-dir`)
            return "grep" in argumentos
        i += 1
    if argumentos[i:i + 1] != ["grep"] or argumentos[i + 1:] in (["--help"], ["-h"]):  # sozinhos, só mostram a ajuda
        return False
    so_no_git = not any(re.match("--no-[ie]", argumento) for argumento in argumentos)  # `--no-index` lê também o que o git ignora: o cofre, o teste guardado
    soltos, padrao_dito, de_padroes, i = [], False, [], i + 1
    while i < len(argumentos) and argumentos[i] != "--":
        if re.fullmatch("-[^efABCmO-]*[ef]", argumentos[i]):  # o valor é o texto procurado (ou o arquivo com ele)
            de_padroes += argumentos[i + 1:i + 2] if argumentos[i].endswith("f") else []
            padrao_dito, i = True, i + 1
        elif junto := re.match("-[^efABCmO-]*([ef])(.*)", argumentos[i]):
            de_padroes += [junto[2]] if junto[1] == "f" else []
            padrao_dito = True
        elif comprido := re.fullmatch("--fi(?:l(?:e)?)?(=.*)?", argumentos[i]):  # `--file`, também abreviado e com `=` (rodada 7, 27/12)
            de_padroes += [comprido[1][1:]] if comprido[1] is not None else argumentos[i + 1:i + 2]
            padrao_dito, i = True, i + (comprido[1] is None)
        elif COM_VALOR_NO_GIT_GREP.fullmatch(argumentos[i]):
            i += 1
        elif not argumentos[i].startswith("-"):
            if (variavel := re.match(r"\$\{?(\w+)", argumentos[i])) and ganha_valor(variavel[1]):
                return True  # `X=-f.env; git grep "$X" -- src`: o git lê como opção o valor que começa com `-`
            soltos.append(argumentos[i])
        i += 1
    if any(arquivo_de_padroes_arriscado(arquivo) for arquivo in de_padroes):
        return True  # o atalho (`ln -s .env notas.txt`) já se barra antes, pelo arquivo a que ele leva (`segredo_que_o_comando_le`)
    if i < len(argumentos) and not padrao_dito and not soltos:  # `git grep -- KEY HEAD -- :^src`: os dois traços só fecharam as opções; o primeiro
        fim = argumentos.index("--", i + 1) if "--" in argumentos[i + 1:] else len(argumentos)  # depois deles é o texto procurado, e o resto se lê
        soltos, i = argumentos[i + 1:fim], fim  # como depois do texto: commits ou pastas até os próximos dois traços, e só pastas depois deles
    pastas = argumentos[i + 1:]
    soltos = soltos if padrao_dito else soltos[1:]
    if i >= len(argumentos):  # sem os dois traços, o git toma por pasta o que existe, e por commit ou ramo o que não existe
        pastas = [solto for solto in soltos if re.search(r"[*?\[$]|^[:~]", solto) or any(os.path.lexists(os.path.join(casa, partida, solto)) for casa in casas)]
    pastas = [pasta for pasta in pastas if not re.match(r":[!^]|:\([^)]*exclude", pasta)]  # o que só tira da busca não diz onde ela lê
    de_um_commit = [solto.split(":", 1)[1] for solto in soltos if re.match(r"[^:]+:", solto)]  # a pasta pode vir junto do commit: `HEAD:src`
    if not pastas and (not de_um_commit or len(de_um_commit) < len(soltos)):
        pastas = ["."]
    cofre = raiz.resolve() / ".delta-11" / "cofre"
    guardado = raiz.resolve() / ".delta-11" / "teste-guardado"
    # O git diz que arquivos a pasta tem (rodada 7, 27/12): a pasta do monorepo com o `.env` que ele ignora (`apps/web`) e o curinga no meio
    # (`apps/*/src`) deixam de ser barrados só por guardar um segredo no disco. Fica com a regra de antes quando a busca não lê o que o git guarda
    # agora: num commit (`HEAD`), fora do git (`--no-index`), nos submódulos.
    pergunta_ao_git = pelo_git and so_no_git and not soltos and not any(re.match("--rec", argumento) for argumento in argumentos)
    tambem_os_soltos = any(re.match("--unt", argumento) for argumento in argumentos)
    for pasta, de_onde, desta, do_commit in [(pasta, casas, partida, False) for pasta in pastas] + [(pasta, [raiz, *casas], ".", True) for pasta in de_um_commit]:
        escrita = pasta
        if topo := re.match(r":(?:/(?![!^:/])|\(top\))", pasta):  # `:/src` e `:(top)src`: desde a raiz do git (o `:/!src` tira, e fica barrado)
            pasta, de_onde, desta = pasta[topo.end():] or ".", [raiz], "."
        antes, curinga, _ = re.split(r"([*?\[]|$)", pasta, maxsplit=1)
        antes = antes.rpartition("/")[0] if curinga else antes
        nome = pasta[len(antes):].lstrip("/") if curinga else ""
        so_codigo = so_no_git and SO_CODIGO.fullmatch(nome)
        inteiras = [Path(os.path.realpath(os.path.join(casa, desta, antes))) for casa in de_onde]
        if pasta.startswith(":") or re.search("[~$]", desta + pasta) or re.search(r"^\.|/\.\.", nome) or not any(map(os.path.lexists, inteiras)) and len(casas) > 1 \
                or any(dentro(inteira, cofre) or (dentro(cofre, inteira) or raiz_inteira(str(inteira), raiz)) and not so_codigo for inteira in inteiras):
            return True
        listas = [arquivos_do_git(Path(casa) / desta, [escrita], tambem_os_soltos) for casa in de_onde] if pergunta_ao_git and not do_commit else [None]
        if None not in listas:
            for casa, lista in zip(de_onde, listas):
                lidos = [Path(os.path.realpath(os.path.join(casa, desta, nome_listado))) for nome_listado in lista]
                if algum_e_segredo(Path(casa) / desta, lista) or any(dentro(lido, cofre) or dentro(lido, guardado) for lido in lidos):
                    return True
            continue
        if so_codigo and not um_segredo_termina_com(os.path.splitext(nome)[1], raiz):  # sem a resposta do git, a regra de antes
            continue
        if any(dentro(cofre, inteira) or raiz_inteira(str(inteira), raiz) or guarda_um_segredo(inteira, raiz) for inteira in inteiras):
            return True
    return False


ENTRADAS_A_OLHAR = 50000  # numa pasta maior que isto, a trava não confere tudo e barra


def guarda_um_segredo(pasta: Path, raiz: Path) -> bool:
    """A pasta do produto é um segredo ou guarda um mais para dentro (o `.env` de um app do monorepo, um `.pem`), ou não se deixou olhar.
    A pasta do git e a das bibliotecas (`node_modules`) não contam: o `git grep` não lê a primeira, e a segunda nunca entra no git."""
    if not dentro(pasta, raiz.resolve()) or not os.path.lexists(pasta):  # fora do produto o git não busca; o que não existe não guarda nada
        return False
    if que_arquivo.e_arquivo_de_segredo(que_arquivo.partes_estritas([pasta.name])):
        return True
    sem_olhar: list[OSError] = []
    vistas = 0
    for _, pastas, nomes in os.walk(pasta, onerror=sem_olhar.append):
        pastas[:] = [nome for nome in pastas if que_arquivo.partes_estritas([nome]) not in ((".git",), ("node_modules",))]
        vistas += len(pastas) + len(nomes)
        if vistas > ENTRADAS_A_OLHAR or any(que_arquivo.e_arquivo_de_segredo(que_arquivo.partes_estritas([nome])) for nome in nomes):
            return True
    return any(map(que_arquivo.nao_se_deixou_olhar, sem_olhar))


# O que lê o conteúdo de uma pasta inteira. O `ls` e o `find` sozinhos só mostram nomes.
LE_A_PASTA_INTEIRA = re.compile(r"(?i)(?<![\w-])(?:[ef]?grep|rg|ag|ack|select-string|sls|findstr|xargs|tar|zip|rsync|-exec(?:dir)?)(?![\w-])")
ANTES_DE_UMA_PASTA = re.compile(r"-C|--raiz|(?i:cd|pushd|set-location)")  # a palavra seguinte diz de onde o resto parte (o `-c` minúsculo é outra opção)


# Os arquivos de ambiente de outras ferramentas que guardam chave (o do Wrangler, o do direnv, o do npm): pelo terminal, só o ATLAS os lê (27/12).
OUTROS_ARQUIVOS_DE_SEGREDO_DO_TERMINAL = (".dev.vars", ".envrc", ".npmrc")


def e_segredo_pelo_terminal(partes: tuple) -> bool:
    return que_arquivo.e_arquivo_de_segredo(partes) or (bool(partes) and partes[-1] in OUTROS_ARQUIVOS_DE_SEGREDO_DO_TERMINAL)


def segredo_que_o_comando_le(comando: str, cwd: Path, citavel: str | None = None) -> str:
    """O arquivo de segredo que o comando cita (rodada 7, 27/12): o `credentials.json`, a chave em arquivo (`.pem`, `.key`) e o `.env` por outro
    caminho. A lista é a do `segredos.py`, a mesma da leitura direta, para não divergir. Vale de dois jeitos:
    - pelo nome escrito (`cat credentials.json`, `| cat - server.pem`), fora do texto que uma busca procura; o nome que começa com ponto
      (`jq .key`) fica para o segundo jeito, porque é também o campo de um programa;
    - pelo que existe no disco: o curinga (`cat .en*`, `cat cred*.json`) e o atalho (`ln -s .env notas.txt`, depois `cat notas.txt`) já
      resolvidos até o arquivo de verdade.
    O `citavel` é o comando sem o texto que um `echo` só escreve (`echo .env >> .gitignore`): vale para o nome e para o disco; a opção colada
    confere o comando inteiro (`printf -v X %s -f.env`).
    Devolve o nome achado, ou "" quando não há."""
    citavel = comando if citavel is None else citavel
    sem_enderecos = re.sub(r"\b[a-z][a-z0-9+.-]*://\S+", " ", sem_o_padrao_da_busca(citavel), flags=re.IGNORECASE)  # o endereço na rede não é arquivo
    for palavra in re.split(r"[\s;&|()<>=:,@`]+", re.sub(r"[\"']", "", sem_enderecos)):
        partes = que_arquivo.partes_estritas([palavra])
        if partes and not re.search(r"[*?\[$]", partes[-1]) and ((not partes[-1].startswith(".") and que_arquivo.e_arquivo_de_segredo(partes)) or partes[-1] in OUTROS_ARQUIVOS_DE_SEGREDO_DO_TERMINAL):
            return partes[-1]
    for citado in arquivos_citados(citavel, cwd):
        if citado.is_file() and e_segredo_pelo_terminal(que_arquivo.partes_estritas([citado.name])):
            return citado.name
    # A opção colada ao arquivo (`grep -f.env`, `git grep -nEfpl.txt`, trava-1 27/12): o nome vem logo depois das letras da opção.
    for palavra in re.split(r"[\s;&|()<>`]+", re.sub(r"[\"']", "", re.sub(r"\b[a-z][a-z0-9+.-]*://\S+", " ", comando, flags=re.IGNORECASE))):
        colada = re.fullmatch(r"-([A-Za-z]+)(.+)", palavra)
        for corte in range(1, len(colada[1]) + 1) if colada else ():
            caminho = cwd / (colada[1][corte:] + colada[2])
            try:
                real = Path(os.path.realpath(caminho)) if os.path.lexists(caminho) else None
            except (OSError, ValueError):
                continue
            if real is not None and real.is_file() and e_segredo_pelo_terminal(que_arquivo.partes_estritas([real.name])):
                return real.name
    return ""


# O caminho que o terminal só monta na hora (`cat config/$f` dentro de um `for`, `cat "$f"` lendo o `find`; trava-1 27/12): o que vem antes da
# variável diz a pasta; se ela guarda um segredo, o laço pode chegar nele.
LE_O_ARQUIVO = re.compile(r"(?i)(?<![\w-])(?:cat|head|tail|less|more|bat|nl|sed|awk|gawk|cut|sort|uniq|tac|rev|paste|xxd|od|hexdump|strings|base64|"
                          r"jq|yq|[ef]?grep|rg|ag|ack|diff|cmp|comm|join|column|fold|fmt|pr|iconv|openssl|source|\.)(?![\w-])")


def caminho_montado_que_guarda_segredo(comando: str, cwd: Path, raiz: Path) -> str:
    """A pasta em que um caminho montado por variável (`$f`, `${f}`, `$(...)`, crase) pode cair, quando ela guarda um segredo. O `$PWD` vale como a pasta
    do terminal. O `git` tem a conta dele (`git_grep_em_tudo`); a lista do git sem segredo (`for f in $(git ls-files)`, segredo fora do git) não barra.
    Devolve a pasta, ou ""."""
    sem_o_git = re.sub(r"(^|[;&|\n(])\s*(?:\w+=\S*\s+)*git\b[^;&|\n)]*", r"\1 true ", comando)
    if not LE_O_ARQUIVO.search(sem_o_git):
        return ""
    texto = re.sub(r"\$\{?PWD\}?", lambda _: str(cwd), sem_o_padrao_da_busca(sem_o_git))  # a função: o `\` do caminho do Windows não vira escape
    texto = re.sub(r"\$\(\s*pwd\s*\)", lambda _: str(cwd), texto)
    # O valor que se sabe (`for f in src/*.ts`, `dir=src`): a variável vira cada um deles, e o caminho de verdade é que se confere.
    conhecidos: dict[str, list[str]] = {}
    listadas: dict[str, list[Path]] = {}  # `for f in $(find src ...)`: a variável sai das pastas que a lista percorre
    for nome, lista in re.findall(r"\b(?:for|select)\s+(\w+)\s+in\s+([^;\n]*)", texto):
        conhecidos[nome] = [] if re.search(r"[$`]", lista) else re.sub(r"[\"']", "", lista).split()
        if (lista_de := re.fullmatch(r"\s*[\"']?\$\s*\(\s*(find|ls|fd)\s+([^)$`]*)\)[\"']?\s*", lista)):
            ditas = [w for w in re.sub(r"[\"']", "", lista_de.group(2)).split() if not w.startswith("-")]
            ditas = ditas[:1] if lista_de.group(1) == "find" else ditas  # depois da pasta, o `find` só tem filtros
            if ditas and all((cwd / w).is_dir() for w in ditas):
                listadas[nome] = [Path(os.path.realpath(cwd / w)) for w in ditas]
    for nome, valor in re.findall(r"(?:^|[;&|\n(]\s*)(\w+)=([^\s;&|$`]*)(?=[\s;&|]|$)", texto):
        conhecidos.setdefault(nome, [re.sub(r"[\"']", "", valor)])
    texto = re.sub(r"\b(?:for|select)\s+\w+\s+in\s+[^;\n]*", " ", texto)  # a lista do `for` diz os valores; o uso é que lê
    texto = re.sub(r"'[^']*'", " ", texto)  # o texto entre aspas simples não se expande (o programa do `awk '{print $1}'`)
    # Só as palavras dadas a um programa que lê arquivo, no mesmo comando simples (`echo $HOME` não lê nada).
    palavras = []
    for trecho in re.split(r"[;&|\n]+|\$\(|`|<\(", texto):
        partes = [w for w in re.split(r"[\s()<>]+", re.sub(r"\"", "", trecho)) if w]
        while partes and (partes[0] in ("do", "then", "else", "{", "!", "sudo", "command", "exec", "nice", "time") or re.fullmatch(r"\w+=\S*", partes[0])):
            partes = partes[1:]
        if partes and LE_O_ARQUIVO.fullmatch(os.path.basename(partes[0])):
            palavras += partes[1:]
    pastas = []
    for palavra in palavras:
        if not re.search(r"\$[A-Za-z_{(]|`", palavra) or re.fullmatch(r"\w+=.*", palavra):
            continue
        so_conhecidas = re.fullmatch(r"(?:[^$`]|\$\{?(\w+)\}?)*", palavra)
        variaveis = re.findall(r"\$\{?(\w+)\}?", palavra)
        if so_conhecidas and variaveis and all(conhecidos.get(v) for v in variaveis) and len(set(variaveis)) == 1:
            for valor in conhecidos[variaveis[0]]:
                caminho = re.sub(r"\$\{?" + variaveis[0] + r"\}?", valor, palavra)
                for achado in (sorted(glob_do_disco.glob(str(cwd / caminho)), key=ordem_dos_nomes) if re.search(r"[*?\[]", caminho) else [str(cwd / caminho)]):
                    real = Path(os.path.realpath(achado))
                    if (real.is_file() and que_arquivo.e_arquivo_de_segredo(que_arquivo.partes_estritas([real.name]))) or (real.is_dir() and guarda_um_segredo(real, raiz)):
                        return str(real.parent if real.is_file() else real)
            continue
        fixo = re.split(r"\$|`", palavra, maxsplit=1)[0]
        if not fixo and len(set(variaveis)) == 1 and variaveis[0] in listadas:
            pastas += listadas[variaveis[0]]
            continue
        pasta = fixo.rsplit("/", 1)[0] if "/" in fixo else ""
        pastas.append(Path(os.path.realpath(cwd / os.path.expanduser(pasta))) if pasta else Path(os.path.realpath(cwd)))
    if not pastas:
        return ""
    if re.search(r"git\s+ls-files", comando) and not re.search(r"(?<!\S)-(?:o|-others)\b", comando):
        listados = arquivos_do_git(cwd, [])
        if listados is not None and not algum_e_segredo(cwd, listados) and not re.search(r"(?i)(?<![\w-])(?:find|ls|fd)(?![\w-])", comando):
            return ""
    for pasta in pastas:
        if "node_modules" not in [parte.lower() for parte in pasta.parts] and guarda_um_segredo(pasta, raiz):
            return str(pasta)
    return ""


LISTA_ARQUIVOS = re.compile(r"(?<![\w-])(?:find|ls|fd|fdfind|gci|get-childitem|dir|git\s+ls-files|rg\s+(?:-\S+\s+)*--files)(?![\w-])", re.IGNORECASE)


def pasta_lida_que_guarda_segredo(comando: str, cwd: Path, raiz: Path) -> str:
    """A pasta que o comando lê inteira e que guarda um segredo (rodada 7, 27/12): `grep -rn KEY config` com a `config/chave.key` dentro, e
    `find . | xargs grep` sem pasta nenhuma do código. É o mesmo critério do `git grep` (`guarda_um_segredo`): a pasta do código sem segredo
    (`grep -rn KEY src`) continua aberta. A lista de arquivos que vai para o `xargs` parte da pasta do terminal; quando é a do git
    (`git ls-files | xargs grep`), vale o que o git guarda: o segredo que ele ignora não entra na lista. Devolve a pasta, ou ""."""
    sem_o_git = re.sub(r"(^|[;&|\n(])\s*(?:\w+=\S*\s+)*git\b[^;&|\n)]*", r"\1 true ", comando)  # o `git grep` tem a conta dele (`git_grep_em_tudo`)
    if not LE_A_PASTA_INTEIRA.search(sem_o_git):
        return ""
    pastas = [citado for citado in arquivos_citados(sem_o_git, cwd) if citado.is_dir()]
    if re.search(r"(?i)(?<![\w-])xargs(?![\w-])", comando) and LISTA_ARQUIVOS.search(comando) and not pastas:
        if re.search(r"git\s+ls-files", comando) and not re.search(r"(?<!\S)-(?:o|-others)\b", comando) and not re.search(r"\b[A-Z_]+=|\bexport\b", comando):
            listados = arquivos_do_git(cwd, [])
            if listados is not None and not algum_e_segredo(cwd, listados):
                return ""
        pastas = [Path(os.path.realpath(cwd))]
    for pasta in pastas:
        if "node_modules" not in [parte.lower() for parte in pasta.parts] and guarda_um_segredo(pasta, raiz):
            return str(pasta)
    return ""


def a_pasta_ignora_maiusculas(casa: Path) -> bool:
    """O disco desta pasta trata `.ENV` e `.env` como o mesmo arquivo (Mac e Windows, de costume)? Sem como saber, diz que sim (recusa a mais)."""
    try:
        real = Path(os.path.realpath(casa))
        for parte in (real, *real.parents):
            if parte.name and parte.name.swapcase() != parte.name:
                trocada = parte.with_name(parte.name.swapcase())
                return trocada.exists() and os.path.samefile(trocada, parte)
    except OSError:
        pass
    return True


def segredo_que_o_git_guarda(casa: Path, nome: str) -> bool:
    """Um nome que o git lista (ou que já esteve no histórico) é de segredo? No disco que distingue maiúsculas (o Linux), `.ENV.KT` é outro arquivo,
    não o `.env` de nenhum programa: lá vale o nome como está. Nos outros, o nome dobrado (`.ENV` é o `.env`)."""
    base = os.path.basename(nome)
    if not que_arquivo.e_arquivo_de_segredo(que_arquivo.partes_estritas([base])):
        return False
    return a_pasta_ignora_maiusculas(casa) or que_arquivo.e_arquivo_de_segredo(tuple(p for p in (base.rstrip(". "),) if p))


def algum_e_segredo(casa: Path, nomes: list[str]) -> bool:
    """Um destes arquivos (relativos a `casa`) é segredo pelo nome, ou pelo arquivo de verdade a que o atalho leva."""
    return any(segredo_que_o_git_guarda(casa, nome) or segredo_que_o_git_guarda(casa, os.path.realpath(os.path.join(casa, nome)))
               for nome in nomes)


def arquivos_do_git(casa: Path, pastas: list[str], tambem_os_soltos: bool = False) -> list[str] | None:
    """Os arquivos que o git lê nestas pastas, desde `casa` (rodada 7, 27/12): o próprio git diz o que guarda, em vez de a trava adivinhar
    pela pasta. Com `tambem_os_soltos`, também os que ainda não entraram e ele não ignora (o `--untracked` do `git grep`). Devolve None
    quando o git não respondeu (a pasta não é dele, o git falhou): quem chama barra pelo jeito antigo."""
    pedido = ["git", "-c", "core.fsmonitor=false", "-c", "core.quotepath=false", "-C", str(casa), "ls-files", "-z"]
    pedido += ["--cached", "--others", "--exclude-standard"] if tambem_os_soltos else []
    try:
        feito = subprocess.run(pedido + ["--", *pastas], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if feito.returncode != 0:
        return None
    return [nome for nome in os.fsdecode(feito.stdout).split("\0") if nome]


GIT_QUE_MOSTRA_MUDANCA = re.compile(r"\bgit\b(?:\s+-[Cc]\s+\S+|\s+--?[\w.-]+(?:=\S+)?)*\s+(log|show|whatchanged|reflog|diff)\b([^;&|\n)]*)")


GIT_QUE_DESPEJA_O_HISTORICO = re.compile(r"\bgit\b(?:\s+-[Cc]\s+\S+|\s+--?[\w.-]+(?:=\S+)?)*\s+(?:cat-file\b[^;&|\n)]*--batch|fast-export\b|format-patch\b|bundle\b)")


def segredos_do_historico(cwd: Path) -> list:
    """Os caminhos que um dia estiveram no git e são de segredo (`.env`, `credentials.json`, `.pem`); lista vazia se o git não responde."""
    try:
        feito = subprocess.run(["git", "-c", "core.quotepath=false", "-C", str(cwd), "log", "--all", "--name-only", "--pretty=format:"],
                               capture_output=True, timeout=10, env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    except (OSError, subprocess.SubprocessError):
        return []
    if feito.returncode != 0:
        return []
    return [nome for nome in sorted({n for n in os.fsdecode(feito.stdout).splitlines() if n}, key=ordem_dos_nomes)
            if segredo_que_o_git_guarda(cwd, nome)]


def historia_que_mostra_segredo(comando: str, cwd: Path, raiz: Path) -> str:
    """O `git log -p`, o `git show` e o `git diff` mostram o conteúdo do que mudou; se um segredo foi para o histórico (por engano, `git add -f`),
    mostram o valor dele (trava-1, 27/12). Barra quando o comando mostra mudança sem se limitar a pastas do código que não guardaram segredo, e o
    histórico tem um segredo. O que despeja o histórico inteiro (`cat-file --batch`, `fast-export`, `format-patch`, `bundle`) barra sempre que o
    histórico tem um segredo (trava-2, 27/12). Devolve o nome do segredo, ou ""."""
    if GIT_QUE_DESPEJA_O_HISTORICO.search(comando):
        guardados = segredos_do_historico(cwd)
        if guardados:
            return guardados[0]
    for programa, resto in GIT_QUE_MOSTRA_MUDANCA.findall(comando):
        opcoes = resto.split()
        if programa in ("log", "whatchanged", "reflog") and not any(re.fullmatch(r"-p|-u|--patch|-L.*|--full-diff|-\w*p\w*", o) for o in opcoes):
            continue
        if any(o in ("--stat", "--name-only", "--name-status", "--shortstat", "--numstat", "-s", "--no-patch", "--summary") for o in opcoes):
            continue
        caminhos = []
        if "--" in opcoes:
            caminhos = [re.sub(r"[\"']", "", c) for c in opcoes[opcoes.index("--") + 1:]]
            if caminhos and any(que_arquivo.e_arquivo_de_segredo(que_arquivo.partes_estritas([os.path.basename(c.rstrip("/")) or c]))
                                or ((cwd / c).is_dir() and guarda_um_segredo(Path(os.path.realpath(cwd / c)), raiz))
                                or re.search(r"[*?\[]", c) or c in (".", ":/", "*") for c in caminhos):
                caminhos = []
        guardados = segredos_do_historico(cwd)
        if caminhos:  # limitado a pastas: barra só se um segredo do histórico mora numa delas (a pasta `velho/` que sumiu do disco também)
            prefixos = [c.strip("/").lstrip("./") for c in caminhos]
            guardados = [g for g in guardados if any(not p or g == p or g.startswith(p + "/") for p in prefixos)]
        if guardados:
            return guardados[0]
    return ""


def ordem_dos_nomes(caminho) -> tuple:
    """A mesma ordem em qualquer sistema: nomes em minusculas primeiro, variacoes com maiuscula por ultimo (so contam em alguns discos)."""
    nome = unicodedata.normalize("NFC", str(caminho)).replace("\\", "/")
    final = nome.rstrip("/").rsplit("/", 1)[-1]  # so o nome: a pasta do dono pode ter maiuscula
    return (final != final.casefold(), nome.casefold(), nome)


def arquivos_citados(comando: str, cwd: Path) -> list[Path]:
    """Os arquivos e as pastas que existem e que o comando cita, a partir da pasta do terminal ou da que ele mesmo escolhe (`cd src && ...`), também
    dentro de um programa em linha (`sh -c '...'`) e com curinga. O texto que uma busca procura não conta."""
    bases, achados, por_ler = [cwd], [], [comando]

    def existentes(pedaco: str) -> list[Path]:
        caminhos = []
        for base in bases:
            try:
                caminho = base / os.path.expanduser(pedaco)
                caminhos += sorted(glob_do_disco.glob(str(caminho)), key=ordem_dos_nomes) if re.search(r"[*?\[]", pedaco) else [str(caminho)] if caminho.exists() else []
            except (OSError, ValueError, RuntimeError):
                continue  # um texto que não é caminho (comprido demais, com byte nulo)
        return [Path(os.path.realpath(caminho)) for caminho in caminhos]

    while por_ler:
        texto = por_ler.pop(0)
        palavras = palavras_sem_o_padrao_da_busca(texto.replace("\\ ", "\1"))  # o espaço com escape não separa palavras
        if palavras is None:
            palavras = re.split(r"[\s;&|()<>]+", sem_marcas_de_aspas(texto))
        anterior = ""
        for palavra in (palavra.replace("\1", " ") for palavra in palavras):
            if palavra != texto and re.search(r"[\s'\"()<>;&|]", palavra):
                por_ler.append(palavra)
            escritas = dict.fromkeys((palavra.replace("\\", "/"), palavra.replace("\\", "")))  # a barra invertida separa pastas no Windows; no Mac, é escape
            citados = [caminho for escrita in escritas for pedaco in dict.fromkeys(p for p in (escrita, *re.split(r"[=:,@]", escrita)) if p) for caminho in existentes(pedaco)]
            if ANTES_DE_UMA_PASTA.fullmatch(anterior) and any(caminho.is_dir() for caminho in citados):
                bases += [caminho for caminho in citados if caminho.is_dir()]
            else:
                achados += citados
            anterior = palavra
    return achados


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


NUNCA_E_PASTA_DE_FUNCIONALIDADE = {".", "..", ".delta-11", ".claude", ".git", "node_modules"}


def pasta_das_funcionalidades(base: Path, raiz: Path | None = None) -> str:
    """A pasta onde mora cada funcionalidade: a linha reservada `funcionalidades <pasta>/` de `.delta-11/regras/enderecos.txt`.
    Uma pasta só, com barra no fim, sem `.`, `..`, pasta do motor nem das bibliotecas no caminho; fora disso, vazio (vale como
    não declarada). A pasta de cada equipe sai daqui e do nome do quadro dela, nunca de texto livre escrito por um agente."""
    pastas = enderecos(base, raiz).get("funcionalidades", [])
    if len(pastas) != 1 or not pastas[0].endswith("/"):
        return ""
    if any(parte in NUNCA_E_PASTA_DE_FUNCIONALIDADE for parte in pastas[0].strip("/").split("/")):
        return ""
    return pastas[0]


def pasta_da_equipe(pasta: str, quadro: str) -> str:
    """O quadro `funcionalidade-login` é da pasta `<pasta das funcionalidades>login/`."""
    return pasta + quadro[len("funcionalidade-"):] + "/"


def equipes_abertas(raiz: Path) -> list[str]:
    """Os quadros de equipe (`funcionalidade-<nome>`) ainda abertos."""
    quadros = raiz / ".delta-11" / "quadro"
    if not quadros.is_dir():
        return []
    return sorted(q.name for q in quadros.iterdir() if q.is_dir() and reg.QUADRO_DE_EQUIPE.fullmatch(q.name) and camada_aberta(raiz, q.name))


def camada_5_aberta(raiz: Path) -> bool:
    """A Camada 5 original, ou uma reaberta dela (`camada-5-r1`), está aberta. A pasta que junta camadas não vale: cada camada tem a dela."""
    quadros = raiz / ".delta-11" / "quadro"
    for quadro in quadros.iterdir() if quadros.is_dir() else []:
        if quadro.is_dir() and re.fullmatch(r"camada-5(?:-r[1-9][0-9]*)?", quadro.name) and camada_aberta(raiz, quadro.name):
            return True
    return False


def conferir_nascimento_de_equipe(base: Path, raiz: Path, pedido: dict | None) -> None:
    """Uma equipe de funcionalidade só nasce no Claude Code, com a Camada 5 aberta e com a pasta das funcionalidades declarada."""
    if (pedido or {}).get("motor") == "codex":
        barrar("no Codex a Camada 5 anda em sequência, no quadro da própria camada: o quadro por funcionalidade "
               "(`.delta-11/quadro/funcionalidade-<nome>/`) é só do Claude Code.")
    if not camada_5_aberta(raiz):
        barrar("a equipe de uma funcionalidade só nasce com a Camada 5 aberta (o quadro `camada-5` com a lista fechada das funcionalidades).")
    if not pasta_das_funcionalidades(base, raiz):
        barrar("declare antes em `.delta-11/regras/enderecos.txt` a linha `funcionalidades <pasta>/` (uma pasta só, com barra no fim): "
               "é dela e do nome do quadro que sai a pasta de cada equipe. Quem a escreve é o CRONOS da camada ou o ARQUITETO.")


def conferir_quadro_de_equipe(base: Path, rel: str, alvo: Path, raiz: Path, papel: str, pedido: dict | None) -> None:
    """O quadro da equipe de uma funcionalidade (`.delta-11/quadro/funcionalidade-<nome>/`): nome só com minúsculas, números e hífen
    (é ele que diz a pasta da equipe), na pasta principal, e a abertura nova passa por `conferir_nascimento_de_equipe`."""
    achado = re.match(r"\.delta-11/quadro/(funcionalidade-[^/]*)/", rel, re.IGNORECASE)
    if not achado:
        return
    nome = achado.group(1)
    if not reg.QUADRO_DE_EQUIPE.fullmatch(nome):
        barrar(f"o quadro de uma equipe se chama `funcionalidade-<nome>`, só com letras minúsculas sem acento, números e hífen ('{nome}' não "
               "serve): é esse nome que diz a pasta da equipe.")
    if base != raiz:
        barrar("o quadro de uma equipe mora na pasta principal do produto, nunca numa cópia.")
    if (pedido or {}).get("motor") == "codex":
        conferir_nascimento_de_equipe(base, raiz, pedido)
    if rel.lower() == f".delta-11/quadro/{nome}/abertura.md" and not alvo.exists():
        conferir_nascimento_de_equipe(base, raiz, pedido)


def conferir_parede_das_equipes(base: Path, rel: str, raiz: Path, papel: str, pedido: dict | None) -> bool:
    """A parede entre as equipes de funcionalidade (Camada 5). Agente nascido no quadro de uma equipe aberta só grava na pasta dela
    (devolve True: dentro dela, qualquer Construtor da equipe grava); quem não é da equipe não grava na pasta de uma equipe aberta;
    o que é comum segue com os donos por profissão. Sem equipe aberta, nada muda (devolve False). A identidade vem da primeira
    linha que o agente escreve no quadro."""
    abertas = equipes_abertas(raiz)
    if not abertas:
        return False
    pasta = pasta_das_funcionalidades(base, raiz)
    if not pasta:
        barrar("há equipes de funcionalidade abertas e a linha `funcionalidades <pasta>/` de `.delta-11/regras/enderecos.txt` sumiu ou "
               "está fora do formato (uma pasta só, com barra no fim): o CRONOS da camada a corrige antes de alguém gravar código.")
    rel_min = rel.lower()
    equipe = reg.equipe_do_agente(pedido) if pedido else ""
    if equipe in abertas:
        if base != raiz:
            barrar("a equipe de uma funcionalidade trabalha na pasta principal do produto, sem cópia.")
        if rel_min.startswith(pasta_da_equipe(pasta, equipe)):
            return True
        barrar(f"{rel} fica fora da pasta da sua equipe ({pasta_da_equipe(pasta, equipe)}): o que é comum é dos donos por profissão. "
               "Peça ao seu CRONOS a tarefa para o dono do comum.")
    if pedido and pedido.get("agente_id") and not reg.quadro_de_nascimento(pedido):
        barrar("há equipes de funcionalidade abertas: escreva antes a sua linha no quadro que o CRONOS indicou "
               f"(`.delta-11/quadro/<quadro>/linhas/{papel}-<n>.md`); é ela que diz de que equipe você é.")
    if base == raiz:
        for outra in abertas:
            if rel_min.startswith(pasta_da_equipe(pasta, outra)):
                barrar(f"{rel} é da equipe de {outra}, que está aberta: só os agentes dela gravam ali.")
    return False


def arquivos_da_entrega(comando: str) -> list[str] | None:
    """Os arquivos que uma linha `sh esteira <nome> <arquivos>` entrega, em minúsculas e com barra normal. Lista vazia quando a
    linha não é uma entrega (um subcomando que só mostra ou testa); None quando a entrega usa uma cópia (`--copia`)."""
    try:
        partes = shlex.split(comando)
    except ValueError:
        partes = [parte.strip("'\"") for parte in comando.split()]
    resto = partes[3:]
    if resto and resto[0].startswith("--") and resto[0] not in ("--copia", "--descartar"):
        return []
    arquivos, valor_de_opcao = [], False
    for parte in resto:
        if parte == "--copia":
            return None
        if parte.startswith("--"):
            valor_de_opcao = parte == "--descartar"
            continue
        if not valor_de_opcao:
            limpo = parte.replace("\\", "/").lower()
            while limpo.startswith("./"):
                limpo = limpo[2:]
            arquivos.append(limpo)
    return arquivos


def conferir_entrega_das_equipes(comando: str, raiz: Path, pedido: dict | None) -> None:
    """A parede na entrega: a equipe de uma funcionalidade só entrega arquivo da pasta dela; quem não é da equipe não entrega
    arquivo da pasta de uma equipe aberta. (A esteira confere de novo, com a lista de verdade dos arquivos.)"""
    abertas = equipes_abertas(raiz)
    if not abertas:
        return
    pasta = pasta_das_funcionalidades(raiz)
    if not pasta:
        barrar("há equipes de funcionalidade abertas e a linha `funcionalidades <pasta>/` de `.delta-11/regras/enderecos.txt` sumiu ou "
               "está fora do formato: o CRONOS da camada a corrige antes de alguém entregar.")
    if pedido and reg.anotacao_estragada(pedido):
        barrar("a anotação que diz de que equipe você é está estragada: escreva antes a sua linha, no seu quadro, e entregue de novo.")
    equipe = reg.equipe_do_agente(pedido) if pedido else ""
    arquivos = arquivos_da_entrega(comando)
    if arquivos is None:
        if equipe in abertas:
            barrar("a equipe de uma funcionalidade trabalha na pasta principal do produto, sem cópia: entregue sem `--copia`.")
        return
    for arquivo in arquivos:
        if ".." in arquivo.split("/"):
            barrar(f"com equipes de funcionalidade abertas, o caminho entregue não leva `..` ({arquivo}).")
        if equipe in abertas:
            if not arquivo.startswith(pasta_da_equipe(pasta, equipe)):
                barrar(f"{arquivo} fica fora da pasta da sua equipe ({pasta_da_equipe(pasta, equipe)}): a equipe só entrega o que é dela. "
                       "O que é comum, o dono do comum entrega.")
            continue
        for outra in abertas:
            if arquivo.startswith(pasta_da_equipe(pasta, outra)):
                barrar(f"{arquivo} é da equipe de {outra}, que está aberta: só os agentes dela entregam o que é dela.")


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
    """Lei "Luz selada": com a Camada 1 selada, a Luz só muda com uma emenda aberta que traz o sim do dono para o trecho trocado e a camada
    atingida, ou numa reabertura da Camada 1 ainda aberta (`camada-1-r<n>`, sem selo SELADO)."""
    if rel.lower() != ".delta-11/luz.md":
        return
    quadros = base / ".delta-11" / "quadro"
    selo = quadros / "camada-1" / "selo.md"
    if not (selo.is_file() and re.search(r"\bSELADO\b", selo.read_text(encoding="utf-8", errors="replace"))):
        return
    abertas = [r for r in quadros.glob("camada-1-r*") if r.is_dir() and re.fullmatch(r"camada-1-r[1-9][0-9]*", r.name)
               and not ((r / "selo.md").is_file() and re.search(r"\bSELADO\b", (r / "selo.md").read_text(encoding="utf-8", errors="replace")))]
    if abertas:
        return
    # o nome exato: no Linux, `LUZ.md` é outro arquivo, e passaria a existir ao lado da Luz selada
    if rel == ".delta-11/luz.md" and any(e["open"] and e["approved"] and e["layer"] and e["changes_light"] and e["has_text"] and not e["contradiction"]
                                       for e in reg.read_amendments(base)):
        return
    barrar("Luz selada: a Luz só muda com uma emenda em `.delta-11/luz/emendas/` (`Situação: aberta`, `Sim do dono: <AAAA-MM-DD HH:MM>`, "
           "`Trecho da Luz trocado:`, `Troca:` sem `Acrescenta:` e `Camada mais baixa atingida:` de 1 a 7) ou numa reabertura da Camada 1 (`.delta-11/quadro/camada-1-r<n>/`, que o CRONOS abre); "
           "pedido que só acrescenta fica na emenda e não toca a Luz.")


def conferir_ordem_das_camadas(base: Path, rel: str, alvo: Path) -> None:
    """Lei "Ordem das camadas": a abertura de uma camada nova só nasce com a anterior selada (o selo dela diz SELADO,
    no quadro dela ou numa reabertura dela). Reescrever uma abertura que já existe não é abrir a camada. Cada camada tem a pasta dela:
    a pasta nova que junta camadas (`camada-4-5`) não nasce, que ela passaria por fora desta ordem. Abre a camada o primeiro arquivo
    da pasta dela sem abertura nem quadro (a `abertura.md`, o `quadro.md` ou uma linha), que todos a fazem nascer."""
    partes = rel.split("/")
    if len(partes) < 4 or alvo.exists():
        return
    pasta = base / partes[0] / partes[1] / partes[2]
    if (pasta / "abertura.md").exists() or (pasta / "quadro.md").exists():
        return
    if re.fullmatch(r"\.delta-11/quadro/camada-[1-7](?:-[1-7])+(?:-r\d+)?/.+", rel.lower()):
        barrar(("" if pasta.exists() else f"a pasta de quadro `{partes[2]}` não nasce com esse nome. As formas aceitas: {que_arquivo.FORMAS_DE_QUADRO}. ")
               + "Ordem das camadas: esta pasta junta camadas, e cada camada tem a pasta e o selo dela: abra uma de cada vez, pelo nome dela "
               "(`camada-<N>`, ou `camada-<N>-r<n>` na reaberta).")
    achado = re.fullmatch(r"\.delta-11/quadro/camada-([2-7])/.+", rel)  # o nome fora da forma (`Camada-6`) fica para a conferência do nome do quadro
    if not achado:
        return
    anterior = int(achado.group(1)) - 1
    quadros = base / ".delta-11" / "quadro"
    selos = [quadros / f"camada-{anterior}" / "selo.md", *sorted(s for s in quadros.glob(f"camada-{anterior}-r*/selo.md") if re.fullmatch(f"camada-{anterior}-r[1-9][0-9]*", s.parent.name))]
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
    achado = re.fullmatch(r"\.delta-11/quadro/(camada-[1-7]-r[1-9][0-9]*)/abertura\.md", rel.lower())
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


def conferir_nome_do_quadro_novo(base: Path, rel: str) -> None:
    """A pasta de quadro nova (`.delta-11/quadro/<nome>/`, que ainda não existe) só nasce com um nome da lista única do segredos.py
    (`quadro_que_nasce`, a mesma que a esteira usa no `--testar-quadro`). A pasta que já existe (a de um produto
    antigo, como `camada-4-5-r1`) segue aceita: só a nova é olhada (27/12). O caminho chega aqui já resolvido: a escrita por um atalho vale
    pelo nome da pasta de destino."""
    partes = rel.split("/")
    if len(partes) < 4 or partes[0].lower() != ".delta-11" or partes[1].lower() != "quadro":
        return
    pasta = base / ".delta-11" / "quadro" / partes[2]
    if not pasta.exists() and not que_arquivo.quadro_que_nasce(partes[2]):
        barrar(f"a pasta de quadro `{partes[2]}` não nasce com esse nome. As formas aceitas: {que_arquivo.FORMAS_DE_QUADRO}.")


def conferir_escrita(mapa: dict, papel: str, base: Path, alvo: Path, raiz: Path, recem_criados: frozenset = frozenset(),
                     pedido: dict | None = None) -> None:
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
    conferir_quadro_de_equipe(base, rel, alvo, raiz, papel, pedido)
    conferir_nome_do_quadro_novo(base, rel)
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
        pastas.pop("funcionalidades", None)  # nome reservado: a pasta das funcionalidades, não um território
        rel_min = rel.lower()
        if conferir_parede_das_equipes(base, rel, raiz, papel, pedido):
            return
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


def segredos_com_outro_nome(mapa: dict, papel: str, bases: set[Path]) -> tuple[dict[tuple[int, int], str], bool]:
    """({identidade no disco: lugar} dos segredos que este papel não lê e que têm mais de um nome (link duro), se deu para olhar tudo). Quase
    nunca existem. O lugar que o papel lê não entra na conta: se ele não se deixa olhar, nada muda para esse papel."""
    vedados, sem_olhar = {}, []

    def anotar(erro: OSError) -> None:
        if que_arquivo.nao_se_deixou_olhar(erro):
            sem_olhar.append(erro)

    nao_le = [lugar["fixo"] for lugar in mapa["lugares"] if not pode_ler(papel, lugar)]
    for base in bases:
        candidatos = []
        if any(fixo in SEGREDOS_DO_PRODUTO for fixo in nao_le):
            try:
                candidatos += [base / nome for nome in sorted(os.listdir(base), key=ordem_dos_nomes)
                               if que_arquivo.o_que_e(nome, padrao=que_arquivo.e_ambiente_com_valor, nomes_verdadeiros=True).resposta != que_arquivo.LIVRE]
            except OSError as erro:
                anotar(erro)
        if ".delta-11/cofre/" in nao_le:
            candidatos += sorted((Path(pasta) / nome for pasta, _, nomes in os.walk(base / ".delta-11" / "cofre", onerror=anotar) for nome in nomes), key=ordem_dos_nomes)
        for segredo in candidatos:
            try:
                estado = segredo.stat()
            except OSError as erro:
                anotar(erro)
                continue
            lugar = lugar_de(mapa, relativo(segredo, base))
            if stat.S_ISREG(estado.st_mode) and estado.st_nlink > 1 and not pode_ler(papel, lugar):
                vedados[(estado.st_dev, estado.st_ino)] = lugar["lugar"]
    return vedados, not sem_olhar


def conferir_outro_nome_de_segredo(mapa: dict, papel: str, raiz: Path, alvo: Path, conteudo_da_pasta: bool) -> None:
    """25/12: um segredo pode ter um segundo nome (link duro), e o mapa só vê o nome. Parte dos segredos que têm mais de um nome, que quase nunca
    existem: assim a leitura comum não paga nada, nem numa pasta com milhares de links duros (a das dependências). Se um lugar de segredo não se
    deixou olhar, o arquivo de mais de um nome pode ser um deles: a função única responde NÃO SEI, e a trava barra."""
    onde = raiz_da_regra(raiz, alvo)
    vedados, olhou_tudo = segredos_com_outro_nome(mapa, papel, {raiz, onde[0] if onde else raiz})
    if not vedados and olhou_tudo:
        return
    lidos = [alvo] if alvo.is_file() else [Path(pasta) / nome for pasta, _, nomes in os.walk(alvo) for nome in nomes] if conteudo_da_pasta else []
    lidos.sort(key=ordem_dos_nomes)
    for lido in lidos:
        casa = raiz_da_regra(raiz, lido)
        try:
            estado = lido.stat()
        except OSError:
            continue
        identidade = (estado.st_dev, estado.st_ino)
        if (olhou_tudo and identidade not in vedados) or estado.st_nlink < 2 or casa and not pode_ler(papel, lugar_de(mapa, casa[1])):
            continue  # o que já é vedado pelo próprio nome segue a regra de sempre, em `conferir_leitura`
        decisao = que_arquivo.o_que_e(lido, raiz, padrao=lambda partes: None, identidades_secretas=vedados, lista_completa=olhou_tudo)
        if identidade in vedados and decisao.resposta != que_arquivo.LIVRE:
            barrar(f"o papel {papel} não lê {vedados[identidade]} (`{lido.name}` é outro nome do mesmo arquivo).")
        if decisao.resposta != que_arquivo.LIVRE:
            barrar(f"o papel {papel} não lê `{lido.name}`: não dá para saber se é segredo ({decisao.motivo}).")


def conferir_segredo_lido_direto(mapa: dict, papel: str, raiz: Path, alvo: Path, busca: bool) -> None:
    """A leitura direta (Read) e a busca (Grep) de um segredo que o mapa não nomeia (trava-1, 27/12): o `.env.<X>` de um app do monorepo
    (`apps/web/.env.producao`), o `credentials.json` e a chave em arquivo (`.pem`, `.key`), em qualquer pasta, também por um atalho. Vale para
    quem não lê o `.env` da raiz, a mesma conta do terminal. A busca numa pasta barra quando ali há um segredo que o git não ignora: a busca do
    Claude Code pula o que o git ignora, mas lê o que ele guarda ou ainda não viu."""
    if all(pode_ler(papel, l) for l in mapa["lugares"] if l["fixo"] in SEGREDOS_DO_PRODUTO):
        return
    def e_segredo(caminho: Path) -> bool:
        return any(que_arquivo.e_arquivo_de_segredo(que_arquivo.partes_estritas([nome])) for nome in {caminho.name, os.path.basename(os.path.realpath(caminho))})
    if not alvo.is_dir():
        if e_segredo(alvo):
            barrar(f"o {papel} não lê `{alvo.name}` (os segredos do produto). Não tente outro caminho (terminal, outro arquivo): se o trabalho "
                   "precisa do valor, peça ao ATLAS; o modelo sem valores é o `.env.example`.")
        return
    if not busca or not guarda_um_segredo(Path(os.path.realpath(alvo)), raiz):
        return
    achados = [Path(pasta) / nome for pasta, pastas, nomes in os.walk(alvo) for nome in nomes
               if not pastas.__setitem__(slice(None), [p for p in pastas if p.lower() not in (".git", "node_modules")])
               and not os.path.islink(os.path.join(pasta, nome)) and e_segredo(Path(pasta) / nome)
               and segredo_que_o_git_guarda(Path(pasta), nome)]  # a busca do Claude Code não segue atalho
    sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for achado in sorted(achados, key=ordem_dos_nomes):
        feito = subprocess.run(["git", "-C", str(achado.parent), "check-ignore", "-q", str(achado)], capture_output=True, env=sem_git)
        if feito.returncode not in (0, 1):  # sem um git que responda, vale o que o mapa já decidiu (a regra de antes)
            continue
        guardado = subprocess.run(["git", "-C", str(achado.parent), "ls-files", "--error-unmatch", str(achado)], capture_output=True, env=sem_git).returncode == 0
        if feito.returncode == 1 or guardado:
            barrar(f"o {papel} não busca em {os.path.relpath(alvo, raiz) if dentro(alvo, raiz) else alvo}: ali dentro há um segredo do produto "
                   f"(`{achado.name}`) que a busca leria. Busque numa pasta do código (ex.: src/).")


def conferir_leitura(mapa: dict, papel: str, raiz: Path, alvo: Path, pasta: bool, glob: bool = False) -> None:
    conferir_outro_nome_de_segredo(mapa, papel, raiz, alvo, conteudo_da_pasta=pasta and not glob)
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


def conferir_esteira(mapa: dict, papel: str, comando: str, cwd: Path, raiz: Path, pedido: dict | None = None) -> None:
    """A esteira roda fora da caixa de areia: só a de verdade (na raiz), só por quem constrói, só com o próprio nome."""
    if "--nova-copia" in comando:  # Cópias pela esteira (Codex): o pedido de uma cópia é outro comando, com a própria regra, e nunca cai na entrega
        conferir_nova_copia(mapa, papel, comando, cwd, raiz)
        return
    if "--na-mesa" in comando.split() or "--entrar-aprovadas" in comando.split():  # issue #22 e item 4 (26/12): só o CRONOS, na raiz, sozinho na linha
        conferir_pendente(papel, comando, cwd, raiz)
        return
    if "--retomar" in comando.split():  # 23/12: o CRONOS traz de volta, como cópia, o trabalho de uma cópia que ficou guardado num ramo
        conferir_retomar(papel, comando, cwd, raiz)
        return
    partes = comando.split()
    if len(partes) >= 3 and partes[2].strip("'\"").lower() == "auditoria":  # 25/12: o pedido de auditoria da camada é do CRONOS
        conferir_auditoria(papel, comando, cwd, raiz)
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
    conferir_entrega_das_equipes(comando, raiz, pedido)
    if len(partes) > 3 and partes[3].strip("'\"") == "--testar-pasta":
        barrar(f"o `--testar-pasta` saiu. Rode `sh esteira {papel} --testar-quadro <o endereço do quadro do seu brief>`.")
    # Dois agentes do mesmo papel podem ter linhas de mesmo nome em quadros diferentes. Só o gancho recebe a
    # identidade do agente. A segunda conferência no servidor recebe apenas o papel e a esteira confere a pasta e a linha.
    if len(partes) > 3 and sem_marcas_de_aspas(partes[3]) == "--testar-quadro" and pedido and pedido.get("agente_id"):
        quadro = reg.quadro_de_nascimento(pedido)
        if not quadro:
            barrar(f"para testar, escreva antes a sua linha no quadro do seu brief (`.delta-11/quadro/<quadro>/linhas/{papel}-<n>.md`).")
        caminho = PurePosixPath(partes[4].strip("'\"").replace("\\", "/")) if len(partes) == 5 else None
        if not caminho or caminho.parts != (".delta-11", "quadro", quadro):
            barrar(f"teste pelo quadro da sua linha. Rode `sh esteira {papel} --testar-quadro .delta-11/quadro/{quadro}`.")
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
    terceira = [p.name for p in quadros.iterdir() if p.is_dir() and re.fullmatch(r"camada-3(-r[1-9][0-9]*)?", p.name)] if quadros.is_dir() else []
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
    """`sh esteira cronos --na-mesa` (issue #22, 22/12) só mostra o trabalho parado na mesa e a entrega pronta; `sh esteira cronos --entrar-aprovadas`
    (item 4, 26/12) põe para dentro as entregas que o Inspetor aprovou (grava o commit, pelo caminho de sempre). Só com essa forma exata, só
    pelo CRONOS (que conduz a entrega), só na raiz, em qualquer camada."""
    opcao = "--entrar-aprovadas" if "--entrar-aprovadas" in comando.split() else "--na-mesa"  # item 4: põe para dentro a entrega que o Inspetor aprovou
    if comando != f"sh esteira cronos {opcao}":
        barrar("o trabalho parado na mesa se vê exatamente assim, sozinho na linha: `sh esteira cronos --na-mesa`." if opcao == "--na-mesa"
               else "a entrega aprovada entra exatamente assim, sozinho na linha: `sh esteira cronos --entrar-aprovadas`.")
    if papel != "cronos":
        barrar(f"o {papel} não roda o `{opcao}`: quem vê o trabalho parado na mesa e conduz a entrega é o CRONOS.")
    if minusculo(cwd) != minusculo(raiz):
        barrar(f"o `{opcao}` olha a pasta principal: rode-o na raiz da pasta do produto.")


def conferir_auditoria(papel: str, comando: str, cwd: Path, raiz: Path) -> None:
    """`sh esteira auditoria` (25/12): grava o pedido de auditoria da camada. Só com essa forma exata, só pelo CRONOS (que conduz as entregas),
    só na raiz; a camada quem confere é a esteira."""
    if comando != "sh esteira auditoria":
        barrar("o pedido de auditoria da camada se faz exatamente assim, sozinho na linha: `sh esteira auditoria`.")
    if papel != "cronos":
        barrar(f"o {papel} não roda o `sh esteira auditoria`: quem pede a auditoria da camada é o CRONOS, que conduz as entregas.")
    if minusculo(cwd) != minusculo(raiz):
        barrar("o `sh esteira auditoria` olha a pasta principal: rode-o na raiz da pasta do produto.")


# A caixa da pasta principal, chamada de dentro de uma cópia de candidata (`.claude/worktrees/<cópia>`). A cópia leva o motor de quando nasceu: depois
# de uma atualização do Delta-11 a caixa dela fica diferente da do motor, e a cópia roda pela da pasta principal em vez de ficar barrada (23/12/2026).
CAIXA_DA_PRINCIPAL = "python3 -I -B ../../../.claude/hooks/delta-11/caixa-do-produto.py"


def forma_da_caixa(mapa: dict, comando: str, base: Path, raiz: Path | None) -> str:
    """O começo exato do comando da caixa: o do mapa; numa cópia de candidata, também o que chama a caixa da pasta principal."""
    if raiz is not None and minusculo(base) != minusculo(raiz) and comando.startswith(CAIXA_DA_PRINCIPAL + " "):
        return CAIXA_DA_PRINCIPAL
    return mapa["caixa_do_produto"]


def conferir_copia_de_ataque(papel: str, palavras: list[str], pedido: dict | None) -> None:
    """A cópia de ataque é de um Destruidor só: quem é de fora não a monta, não a lê e não a apaga, e cada um só mexe na dele (a do quadro e
    do número da linha que ele escreveu, por isso a linha vem antes)."""
    if not palavras or palavras[0] not in ("copia-de-ataque", "relato-da-copia", "apagar-copia-de-ataque"):
        return
    if papel not in ("destruidor", "atlas"):
        barrar(f"só o Destruidor usa a cópia de ataque (`{palavras[0]}`), e cada um a dele.")
    quadro = reg.quadro_de_nascimento(pedido) if papel == "destruidor" and pedido else ""
    if not quadro:
        if papel == "destruidor" and pedido and pedido.get("agente_id"):
            barrar("a cópia de ataque leva o nome da sua linha: escreva antes a sua linha no quadro que quem chamou você indicou "
                   "(`.delta-11/quadro/<quadro>/linhas/destruidor-<n>.md`).")
        return
    numero = re.fullmatch(r"destruidor-0*([1-9][0-9]*)", str(reg.anotacao_do_agente(pedido).get("linha") or ""))
    certo = f"{quadro}-destruidor-{numero[1] if numero else '<n>'}"
    dito = palavras[1].lower() if len(palavras) > 1 else ""
    if not (dito == certo if numero else re.fullmatch(re.escape(quadro) + r"-destruidor-[1-9][0-9]*", dito)):
        barrar(f"a sua cópia de ataque se chama `{certo}` (a pasta do quadro da sua linha e o seu número): rode `{palavras[0]} {certo}`. A de outro Destruidor é dele.")


def conferir_caixa(mapa: dict, comando: str, cwd: Path, base: Path, raiz: Path | None = None) -> list[str]:
    """A caixa do produto roda fora da caixa de areia do Claude Code: só sozinha na linha, e só a do motor (a da pasta
    principal; numa cópia de candidata, a dela se for igual à do motor, ou a da pasta principal com `--raiz .`). Devolve o comando que ela
    roda, já sem as aspas e sem as opções da caixa."""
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
    return palavras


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
    livre = papel in de_fora.get("livres", [])  # o ATLAS usa todo conector da conversa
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


# Issue #29: a página do DESTRUIDOR dá a ele a leitura das amostras da Camada 1, e o terminal barrava todo comando que as citasse.
AMOSTRA = re.compile(r"\.delta-11/luz/amostras(?:/[\w.-]+)*/?")
PROGRAMAS_QUE_LEEM_AMOSTRA = {"cat", "head", "tail", "ls", "wc", "grep", "file", "stat", "diff", "cmp", "shasum", "node", "git"}


def le_so_amostras(comando: str, forma: str, base: Path) -> bool:
    """O comando é a caixa só olhando, com um programa de leitura, sem nada que o terminal interprete (aspas, `;`, `&`, `|`, `$`, crase,
    curinga, redirecionamento, barra invertida) nem `..`, e cada caminho de amostra fica de verdade dentro de `.delta-11/luz/amostras/`
    (nenhum atalho dela leva para fora). Das opções da caixa, só a forma exata `--raiz .` (a própria pasta, que a caixa principal pede numa
    cópia de candidata). Na dúvida, não: as regras de sempre barram."""
    comeco = forma + " olhar "
    if not comando.startswith(comeco) or not re.fullmatch(r"[\w./=:,@+ -]+", comando[len(comeco):]):
        return False
    palavras = comando[len(comeco):].split()
    if palavras[:2] == ["--raiz", "."]:
        palavras = palavras[2:]
    if not palavras or ".." in comando[len(comeco):] or palavras[0] not in PROGRAMAS_QUE_LEEM_AMOSTRA:
        return False
    if palavras[0] == "git" and not (palavras[1:2] == ["hash-object"] and all(AMOSTRA.fullmatch(word) for word in palavras[2:])):
        return False  # só o resumo do arquivo, sem opção (`-w` gravaria no git)
    if palavras[0] == "node" and not (len(palavras) > 1 and AMOSTRA.fullmatch(palavras[1])):
        return False  # só o roteiro que está na própria amostra
    pasta = base.resolve() / ".delta-11" / "luz" / "amostras"
    citadas = [word for word in palavras if AMOSTRA.fullmatch(word)]
    for citada in citadas:
        alvo = base / citada
        dentro = [alvo, *alvo.rglob("*")] if alvo.is_dir() else [alvo]
        if not all(inner_path.resolve() == pasta or pasta in inner_path.resolve().parents for inner_path in dentro):
            return False
    return bool(citadas)


def conferir_terminal(mapa: dict, papel: str, comando: str, cwd: Path, raiz: Path, base: Path, pedido: dict | None = None) -> None:
    """Aviso cedo. A parede de verdade é a caixa de areia: o terminal de ninguém grava em .git/, .delta-11/ nem na esteira."""
    terminal = mapa["agentes"][papel]["terminal"]
    cru = sem_marcas_de_aspas(comando)
    # Um programa em linha (sh -c "...", python -c "...") é conferido inteiro; o resto, sem o texto que o comando manda.
    conferido = cru if PROGRAMA_EM_LINHA.search(comando) else sem_aspas(comando)
    mudanca = git_que_muda(cru)
    # Sem as marcas de aspas: sh "esteira" roda a esteira do mesmo jeito.
    if CHAMA_A_ESTEIRA.search(cru) and comando.strip() != "sh -n esteira":
        conferir_esteira(mapa, papel, comando.strip(), cwd, raiz, pedido)
    if CHAMA_O_CONTEXT7.search(cru):
        barrar("o manual das peças vem pronto na ordem (em .delta-11/pecas/manuais/): só o programa de preparação, que o CRONOS roda, consulta o Context7. "
               "Se faltar o manual de uma peça, peça ao CRONOS na sua linha.")
    pela_caixa = bool(CHAMA_A_CAIXA.search(cru))
    if pela_caixa:
        conferir_copia_de_ataque(papel, conferir_caixa(mapa, comando.strip(), cwd, base, raiz), pedido)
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
            if any(cita_o_lugar(lugar, escrito) for escrito in escritas_do_comando(papel, comando)):
                barrar(f"o {papel} não lê {lugar}, nem pelo terminal.")
    if terminal == "livre":
        if papel != "atlas":  # o terminal livre também não lê os segredos do produto (antes da história do git: `git add -f .env`)
            for escrito in escritas_do_comando(papel, comando):
                conferir_os_segredos_que_o_terminal_le(mapa, papel, escrito, cwd, raiz, base)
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
    for escrito in escritas_do_comando(papel, comando):
        conferir_o_que_o_terminal_le(mapa, papel, escrito, cwd, raiz, base)


GIT_QUE_PEGA_O_IGNORADO = re.compile(r"\bgit\b(?:\s+-\S+)*\s+(?:add\b[^;&|]*\s(?:-f|--force|-\w*f\w*)\b|stash\b[^;&|]*\s(?:-u|-a|--include-untracked|--all|-\w*[ua]\w*)\b)")


def conferir_os_segredos_que_o_terminal_le(mapa: dict, papel: str, comando: str, cwd: Path, raiz: Path, base: Path) -> list:
    """Só o ATLAS lê o `.env` pelo terminal. A regra vale para o terminal livre e o vigiado."""
    segredos = [l for l in mapa["lugares"] if l["fixo"] in SEGREDOS_DO_PRODUTO and not pode_ler(papel, l)]
    citavel = comando  # só para o nome citado: o texto de um `echo` sem cano nem conta (`echo .env >> .gitignore`) não lê o arquivo
    if "|" not in comando and "`" not in comando:  # as outras conferências (git grep, printf -v) leem o comando inteiro
        citavel = re.sub(r"(^|[;&\n\r]\s*)(?:echo|printf)\b[^;&<>$`(){}\n\r]*", r"\1 ", comando)
    # O comando que é só um `echo`/`printf` gravando num arquivo (`echo .env >> .gitignore`): o nome escrito é texto, não arquivo lido. Só nessa
    # forma inteira: com outro comando depois (`echo .env > f; xargs cat < f`), o texto pode virar leitura, e vale o comando todo.
    so_escreve = re.fullmatch(r"\s*(?:echo|printf)\b(?![^\n\r]*(?:^|\s)-v\b)[^;&|<>$`(){}\\\n\r]*(?:>>?\s*[\w./-]+\s*)?", comando)
    if segredos and GIT_QUE_PEGA_O_IGNORADO.search(sem_marcas_de_aspas(comando)):
        barrar(f"o {papel} não guarda no git o que o git ignora (`git add -f`, `git stash -u`/`-a`): levaria os segredos do produto (`.env`). "
               "Guarde só os arquivos do código, pela esteira.")
    for segredo in segredos:
        if cita_o_lugar(segredo["fixo"], citavel):
            barrar(f"o {papel} não lê {nome_do_lugar(segredo)} (os segredos do produto), nem pelo terminal.")
    # O segundo nome de um segredo (25/12): quem não pode citar o `.env` também não o lê por um link duro, que o texto do comando não mostra.
    if segredos and segredos_com_outro_nome(mapa, papel, {raiz, base}) != ({}, True):
        le_pastas = bool(LE_A_PASTA_INTEIRA.search(comando))
        for citado in sorted(set(arquivos_citados(comando, cwd))):
            conferir_outro_nome_de_segredo(mapa, papel, raiz, citado, conteudo_da_pasta=le_pastas and (citado == raiz or not dentro(raiz, citado)))
    # A busca em tudo pelo terminal (`grep -rn texto .`) lê também os segredos, que o git ignora mas o grep não: busque numa pasta do código.
    sem_os_textos = re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", " TEXTO ", comando)
    if segredos and papel not in ("revisor", "destruidor") and (busca_ampla(re.sub(r"\b(find|ls)\b[^|;&]*", " ", sem_os_textos), raiz) or busca_ampla_no_windows(comando)):
        barrar(f"o {papel} não busca em tudo pelo terminal: a busca passaria pelos segredos do produto (`.env`). Busque com o caminho de uma "
               "pasta do código (ex.: grep -rn texto src/) ou em `.delta-11/quadro/`.")
    if segredos and papel not in ("revisor", "destruidor") and git_grep_em_tudo(comando, raiz, cwd):
        barrar(f"o {papel} não busca em tudo pelo terminal: sem uma pasta do código, o `git grep` passaria pelos segredos do produto (`.env`). Da raiz "
               "do produto, sem `cd`, diga a pasta no fim, depois de dois traços (ex.: git grep KEY -- src). Para uma extensão, diga a pasta junto, uma "
               "extensão por vez (ex.: git grep KEY -- 'src/*.ts' 'src/*.json').")
    # O segredo que não é `.env` (rodada 7, 27/12): o `credentials.json` e a chave em arquivo, pelo nome, pelo curinga ou pelo atalho; e a pasta
    # que se lê inteira e guarda um deles. Vêm depois da busca em tudo, que já diz o caminho certo a quem buscou na raiz.
    if segredos and (citado := segredo_que_o_comando_le(comando, cwd, " " if so_escreve else comando)):  # o texto de um `echo` só escreve (`echo .env >> .gitignore`), não lê
        barrar(f"o {papel} não lê `{citado}` (os segredos do produto), nem pelo terminal.")
    if segredos and (pasta := caminho_montado_que_guarda_segredo(comando, cwd, raiz)):
        barrar(f"o {papel} não lê pelo terminal um caminho montado por variável dentro de `{os.path.relpath(pasta, raiz) if dentro(Path(pasta), raiz.resolve()) else pasta}`: "
               "a pasta guarda um segredo do produto (`.env`, `.pem`, `.key`, `credentials.json`), e o laço pode chegar nele. Cite os arquivos, "
               "ou use uma pasta do código (ex.: for f in src/*.ts; do head \"$f\"; done).")
    if segredos and (guardado := historia_que_mostra_segredo(comando, cwd, raiz)):
        barrar(f"o {papel} não mostra pelo terminal o que mudou no git sem uma pasta do código: o histórico guarda um segredo do produto "
               f"(`{os.path.basename(guardado)}`), e a mudança mostraria o valor. Limite a uma pasta do código (ex.: git log -p -- src) e avise o ATLAS: "
               "o segredo não devia estar no git.")
    if segredos and (pasta := pasta_lida_que_guarda_segredo(comando, cwd, raiz)):
        barrar(f"o {papel} não lê pelo terminal a pasta `{os.path.relpath(pasta, raiz) if dentro(Path(pasta), raiz.resolve()) else pasta}` inteira: "
               "ela guarda um segredo do produto (`.env`, `.pem`, `.key`, `credentials.json`). Busque com o caminho de uma pasta do código "
               "(ex.: grep -rn texto src/) ou cite os arquivos.")
    return segredos


def conferir_o_que_o_terminal_le(mapa: dict, papel: str, comando: str, cwd: Path, raiz: Path, base: Path) -> None:
    """O que um terminal vigiado lê: os segredos (também por outro nome), o registro, a busca em tudo e, para quem audita, como foi feito."""
    cru = sem_marcas_de_aspas(comando)
    # Os segredos do produto (`.env`, `.env.local`): a caixa de areia deixa o terminal lê-los (os testes precisam), então quem tem o terminal vigiado e não os lê
    # pela tabela (o CRONOS, o Selador...) também não os lê pelo terminal.
    # O texto que uma busca procura não conta (`grep -rn ".env" src/` lê o código), e o caminho do Windows (`.\\.env`) conta (19/12).
    segredos = conferir_os_segredos_que_o_terminal_le(mapa, papel, comando, cwd, raiz, base)
    # O registro (19/12): a trava já o barrava na leitura direta e dizia "nem pelo terminal", mas o terminal deixava. A pasta de dentro
    # que todos leem (`impressao-aprovada/`) continua aberta.
    for registro in (l for l in mapa["lugares"] if l["fixo"] == ".delta-11/registro/" and not pode_ler(papel, l)):
        if cita_o_lugar(registro["fixo"], comando, exceto="impressao-aprovada"):
            barrar(f"o {papel} não lê {registro['lugar']} (o que cada agente registrou é do ATLAS e do Documentador), nem pelo terminal: "
                   "o que você precisa saber vem no seu brief ou na linha do quadro.")
    if papel in ("revisor", "destruidor"):
        aspas_neutras = re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", " TEXTO ", comando)  # o que se procura não esconde a pasta
        sem_o_que_e_dele = re.sub(r"\b[a-z][a-z0-9+.-]*://\S+", " ", cru, flags=re.IGNORECASE)  # endereço na rede: o site publicado, não a pasta
        if papel == "destruidor":
            # As regras do produto são dele (o caminho sem `..`); o relato da cópia de ataque, só pela caixa (`relato-da-copia`).
            sem_o_que_e_dele = re.sub(r"\.delta-11/regras(?:/[\w./-]*)?", lambda m: m.group(0) if ".." in m.group(0) else " ", sem_o_que_e_dele)
            if le_so_amostras(comando, forma_da_caixa(mapa, comando, base, raiz), base):
                sem_o_que_e_dele = re.sub(r"(?<!\S)" + AMOSTRA.pattern + r"(?!\S)", " ", sem_o_que_e_dele)
        if LE_O_QUE_NAO_E_DELE.search(sem_o_que_e_dele) or busca_ampla(aspas_neutras, raiz):
            barrar(f"o {papel} não lê pelo terminal o que conta como foi feito (.delta-11/, a história do git, busca em tudo): busque com o caminho de uma pasta do código (ex.: grep -rn texto src/).")
        if GIT_QUE_MOSTRA_HISTORIA.search(cru):
            barrar(f"o {papel} não lê a história do git (ela conta como foi feito).")


def rotas_de(mapa: dict, papel: str, chamado: str) -> list[str]:
    return [r["jeito"] for r in mapa["rotas"] if r["quem"] == papel and chamado in r["chama"]]


# Quem chama agentes: quem coordena (ATLAS, CRONOS) e o Selador, que chama o leitor do teste. As rotas orientam; não são lista de permissão.
QUEM_CHAMA = {"atlas", "cronos", "selador"}


def quadros_da_linha_dada(raiz: Path, chamado: str, mensagem: str) -> set[str]:
    """Os quadros da linha que a mensagem dá ao agente. A forma certa é `Sua linha: <caminho>` (rotas.md): entre as duas partes só cabem sinais, um
    parêntese e o começo do caminho. Sem ela, todas as linhas citadas: adivinhar pela frase sempre deixa uma forma de fora."""
    caminho = re.compile(r"\.delta-11[\\/]quadro[\\/]([A-Za-z0-9-]+)[\\/]linhas[\\/]" + re.escape(chamado), re.IGNORECASE)
    if raiz != raiz.parent:  # a pasta do produto pode ter espaço no nome
        mensagem = re.sub(re.escape(str(raiz)) + r"(?=[\\/])", "", mensagem)
    dados = set()
    for achada in re.finditer(r"sua linha\b", mensagem, re.IGNORECASE):
        trecho = mensagem[achada.end():achada.end() + 400]
        citado = caminho.search(trecho)
        if not citado:
            continue
        meio = trecho[:citado.start()]
        if meio.endswith(("/", "\\")):  # o começo do caminho: do último disco do Windows em diante, ou a última palavra
            discos = [d.start() for d in re.finditer(r"(?<!\w)[A-Za-z]:[\\/]", meio)]
            meio = meio[:discos[-1]] if discos else meio[:-len(meio.split()[-1])]
        meio = re.sub(r"\([^()]*\)|\[[^\[\]]*\](?=\($)", " ", meio)
        if not re.search(r"\w|[.!?;]\s", meio):
            dados.add(citado[1].lower())
    return dados or {q.lower() for q in caminho.findall(mensagem)}


def camada_da_pesquisa(raiz: Path, pedido: dict, chamado: str, mensagem: str) -> int:
    """A camada para a qual se chama: a da linha dada ao agente, se quem chama a conduz (um CRONOS pode conduzir junto uma reaberta) ou não tem registro
    (o ATLAS); senão, a dos quadros que o CRONOS conduz e ainda não fecharam (o registro dele guarda também os fechados). Com mais de uma possível vale
    a menor: na dúvida, o modelo mais forte. 0: não se sabe."""
    registro = reg.registro_do_cronos(pedido) or {}
    conduz = [q.lower() for q in (registro.get("quadro"), *registro.get("quadros", [])) if q]
    ditos = quadros_da_linha_dada(raiz, chamado, mensagem)
    quadro = {q: raiz / ".delta-11" / "quadro" / q / "quadro.md" for q in conduz}  # sem o arquivo, ou com ele vazio, nada diz que fechou
    por_fechar = [q for q in conduz if camada_aberta(raiz, q) or not (quadro[q].is_file() and quadro[q].stat().st_size)]
    possiveis = (ditos & set(conduz) if conduz else ditos) or por_fechar or conduz[:1]
    return min(filter(None, (camada_do_quadro(raiz, q) for q in possiveis)), default=0)


def camada_do_quadro(raiz: Path, quadro: str) -> int:
    """A camada de um quadro; a pasta antiga que junta camadas (`camada-4-5-r1`) vale pela mais alta, como em `conferencia.alcanca_a_quinta`. O pedido
    pequeno está na mais alta que o produto já abriu. 0: não se sabe."""
    if reg.QUADRO_DE_EQUIPE.fullmatch(quadro):
        return 5
    nomes, quadros = [quadro], raiz / ".delta-11" / "quadro"
    if quadro.startswith("pedido-"):
        nomes = [p.name.lower() for p in quadros.iterdir() if p.is_dir()] if quadros.is_dir() else []
    achados = [re.fullmatch(r"camada-([1-7](?:-[1-7])*)(?:-r[1-9][0-9]*)?", nome) for nome in nomes]
    return max((int(n) for m in achados if m for n in m[1].split("-")), default=0)


def acerto_do_modelo(mapa: dict, raiz: Path, pedido: dict, dados: dict, chamado: str) -> dict:
    """O PESQUISADOR roda num modelo até a Camada 4 e noutro da Camada 5 em diante (os pares vêm de agentes.md e do
    montador, pelo mapa). O arquivo do agente já diz o primeiro: até a 4 só se acerta a chamada que pede outra coisa. O CRONOS não precisa lembrar.
    Escolher o modelo é conveniência, não fronteira: sem saber a camada, ou com algo estragado, a chamada segue como veio."""
    try:
        pares = mapa.get("modelos_por_camada", {}).get(chamado)
        camada = camada_da_pesquisa(raiz, pedido, chamado, str(dados.get("prompt") or "")) if pares else 0
        if not camada:
            return {}
        certo = pares["da_5_em_diante"] if camada >= 5 else {campo: valor for campo, valor in pares["ate_a_4"].items() if dados.get(campo)}
        return {campo: valor for campo, valor in certo.items() if dados.get(campo) != valor}
    except Exception:
        return {}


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
    terceira = [p.name for p in quadros.iterdir() if p.is_dir() and re.fullmatch(r"camada-3(-r[1-9][0-9]*)?", p.name)] if quadros.is_dir() else []
    if isolamento and not any(camada_aberta(raiz, q) for q in terceira):
        barrar("cópia isolada só para as candidatas do coração, com a Camada 3 aberta.")
    if not pedido.get("chamada_assincrona"):  # o Codex só chama em segundo plano (quem espera é o wait_agent): não há run_in_background para acertar
        # O jeito é caminho, não fronteira: a trava o acerta em vez de recusar (o Claude Code aplica o `updatedInput` do vigia).
        segundo_plano = "segundo plano" in jeitos
        acertos, frases = {}, []
        if dados.get("run_in_background") is not segundo_plano:
            acertos["run_in_background"] = segundo_plano
            frases.append(f"em {'segundo' if segundo_plano else 'primeiro'} plano (run_in_background: {'true' if segundo_plano else 'false'})")
        do_modelo = acerto_do_modelo(mapa, raiz, pedido, dados, chamado)
        acertos.update(do_modelo)
        frases += [f"com {campo}: {valor}" for campo, valor in do_modelo.items()]
        if acertos:
            pedido["corrigir"] = acertos
            pedido["corrigir_frase"] = f"o {papel} chama o {chamado} {' e '.join(frases)}; chame de novo assim."
    if chamado == "cronos":
        conferir_um_cronos(dados, pedido)
    if chamado == "arquiteto":
        vivos = reg.arquitetos_trabalhando()
        if vivos:
            barrar(f"um ARQUITETO trabalha agora{' (agentId ' + vivos[0]['agente'] + ')' if vivos[0].get('agente') else ' (acabou de ser chamado)'}: "
                   "espere a resposta dele e chame depois, um por vez. Dois ARQUITETOS escrevendo as regras e a abertura ao mesmo tempo apagam a "
                   "decisão um do outro.")
        if not pedido.get("so_revisao"):  # a chamada que o Codex só revê não roda: nada a anotar
            reg.anotar_pedido_de_arquiteto(pedido["sessao"])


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
        if linha.startswith("pedido novo: "):  # linha antiga (hoje o pedido vai para o caderno de emendas): não declara o tamanho do produto
            continue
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
    if not re.fullmatch(r"camada-[1-6]-r[1-9][0-9]*", destino):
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


DECISAO_DE_REABERTURA = re.compile(r"^[\s>*`-]*Reabertura\s*:\s*`?([A-Za-z0-9-]+)\s*->\s*([A-Za-z0-9-]+)`?[\s*`.]*$", re.M)


def origem_da_reabertura_nova(raiz: Path, destino: str) -> str:
    """A reaberta cuja pasta ainda não existe (a partida no Codex, que cifra a mensagem; issues #2 e #4) só nasce da decisão
    registrada: `Reabertura: <origem> -> <destino>` numa linha de quem decide (o CRONOS no pequeno e no médio, o ARQUITETO no
    grande), dentro do quadro da origem ainda aberto (com tudo selado, na reaberta que acabou de selar; a camada aberta que muda de
    caminho decide na própria pasta). O destino é a próxima revisão livre da camada, ou a primeira de
    uma camada que só existe numa pasta antiga que junta camadas (`camada-4-5`), que a conferência manda reabrir pelo nome dela. Devolve a
    origem; vazio quando falta a decisão, quando o destino diverge ou quando há mais de uma origem para o mesmo destino."""
    camada = re.fullmatch(r"(camada-[1-6])-r([1-9][0-9]*)", destino)
    quadros = raiz / ".delta-11" / "quadro"
    if not camada or not quadros.is_dir() or (quadros / destino).exists():
        return ""
    revisoes: dict[int, list[Path]] = {}  # num disco que distingue a caixa das letras, a mesma revisão pode ter mais de uma pasta: valem todas
    for p in quadros.iterdir():
        if p.is_dir() and (m := re.fullmatch(re.escape(camada[1]) + r"(?:-r([1-9][0-9]*))?", p.name, re.IGNORECASE)):
            revisoes.setdefault(int(m[1] or 0), []).append(p)
    if int(camada[2]) != max(revisoes, default=0) + 1:
        return ""
    aberta_que_muda = set()  # tamanho.md: a camada aberta que muda de caminho vira a reaberta dela, e só ela decide isso
    if revisoes:
        if not all(re.search(r"\bSELADO\b", registro_da_reabertura(raiz, p / "selo.md") or "") for p in revisoes[max(revisoes)]):
            aberta_que_muda = {p.name.lower() for p in revisoes[max(revisoes)]}
    else:
        juntas = [re.fullmatch(r"camada-([1-7](?:-[1-7])+)(?:-r[1-9][0-9]*)?", p.name, re.IGNORECASE) for p in quadros.iterdir() if p.is_dir()]
        if not any(min(n) <= int(camada[1][-1]) <= max(n) for n in ([int(x) for x in j[1].split("-")] for j in juntas if j)):
            return ""
    luz = tamanho_da_abertura(registro_da_reabertura(raiz, raiz / ".delta-11" / "luz.md") or "")
    origens = set()
    pastas = sorted(p for p in quadros.iterdir() if p.is_dir() and p.name != destino)
    nada_aberto = not any(camada_aberta(raiz, p.name) for p in pastas)  # tudo selado: o decisor está na reaberta que acabou de selar
    for origem in pastas:
        if aberta_que_muda and origem.name.lower() not in aberta_que_muda:
            continue  # com a camada ainda aberta, outra origem não a reabre: ela se corrige nela mesma
        if not aberta_que_muda and not nada_aberto and not camada_aberta(raiz, origem.name):
            continue
        tamanho = tamanho_da_abertura(registro_da_reabertura(raiz, origem / "abertura.md") or "") or luz
        decisor = {"grande": "arquiteto", "pequeno": "cronos", "médio": "cronos"}.get(tamanho)
        for linha in sorted((origem / "linhas").glob(f"{decisor}-*.md")) if decisor else []:
            if re.fullmatch(decisor + r"-[1-9][0-9]*\.md", linha.name) and any(
                    m[1].lower() == origem.name.lower() and m[2].lower() == destino for m in DECISAO_DE_REABERTURA.finditer(registro_da_reabertura(raiz, linha) or "")):
                origens.add(origem.name)
    return origens.pop() if len(origens) == 1 else ""


def barrar_na_medicao(raiz: Path, quadro: str, mensagem: str, tarefa: str = "") -> None:
    for origem in sorted((raiz / ".delta-11" / "quadro").glob("camada-7*"), key=ordem_dos_nomes):
        ate = medindo(raiz, origem.name)
        if ate and not reabertura_decidida(raiz, origem.name, quadro, ate, mensagem, tarefa):
            barrar(f"a Camada 7 mede o produto sozinho até {ate} ({origem.name}): até lá nenhum CRONOS dela trabalha; o pedido do dono espera o fim da medição (diga a ele quando ela acaba; o produto fora do ar é do SCOUT). Passada a hora, o vigia chama o CRONOS.")


def conferir_um_cronos(dados: dict, pedido: dict) -> None:
    """Com um CRONOS ativo na camada, o recado segue por mensagem na mesma sessão e espera em outra sessão."""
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
                   f"ARQUITETO no grande) registra na linha dele, no quadro da origem ainda aberto (com tudo selado, no que acabou de selar; a camada aberta que muda de caminho, nela mesma), `Reabertura: <origem> -> {quadro}`, e o "
                   "destino é a próxima revisão livre da camada, ou a `-r1` de uma camada que só existe numa pasta antiga que junta camadas. Leve isso a quem decide; não crie a pasta à mão.")
    elif conduzido:
        quadro = conduzido
    elif conduzido is None:
        barrar("a mensagem que liga o CRONOS cita mais de uma pasta do quadro e não diz qual ele conduz: escreva 'Conduza .delta-11/quadro/<X>/' "
               "só para a que ele conduz (o estado da camada anterior ele lê em .delta-11/estado/).")
    else:
        complemento = " No Codex com mensagem cifrada, declare também task_name='quadro_<pasta_com_sublinhados>__<identificador>'." if pedido.get("motor") == "codex" else ""
        barrar("a mensagem que liga o CRONOS diz a pasta do quadro: 'Conduza .delta-11/quadro/<X>/'." + complemento)
    if quadro.lower().startswith("funcionalidade-"):
        barrar("o quadro de uma equipe de funcionalidade não tem CRONOS próprio: quem conduz todas as equipes é o CRONOS da camada "
               "(`Conduza .delta-11/quadro/camada-5/`).")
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


def conferir_powershell(mapa: dict, papel: str, comando: str, cwd: Path, raiz: Path, base: Path, pedido: dict | None = None) -> None:
    """O terminal do Windows (PowerShell): as conferências de texto do terminal de sempre (git, esteira, terminal vigiado) e, por cima, a lista
    de comandos e caminhos que o leitor oficial do PowerShell devolve: nome de programa montado na hora, outro interpretador, redirecionamento,
    mudar o que fica nas pastas protegidas (gravar, renomear, mover, apagar) e os nomes alternativos."""
    conferir_terminal(mapa, papel, comando, cwd, raiz, base, pedido)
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


# O pedido que não chegou (27/12): o CRONOS não fecha o quadro (`Situação: feito`/`feita`) nem chama o Selador com `PARA CRONOS:` sem destino
# na tabela "Pedidos dos agentes". A conta é a do fechamento (`conferencia.ao_fechar`); aqui só barra antes, em vez de só dizer depois.
def conferir_pedidos_antes_de_fechar(pedido: dict, raiz: Path, cwd: Path) -> None:
    if pedido["papel"] != "cronos":
        return
    ferramenta, dados = pedido["ferramenta"], pedido["dados"] if isinstance(pedido["dados"], dict) else {}
    texto_novo = str(dados.get("content") or "") + str(dados.get("new_string") or "") + json.dumps(dados.get("edits") or [], ensure_ascii=False)
    fecha = ferramenta in ("Write", "Edit", "MultiEdit") and re.search(r"situa[cç][aã]o\W*:\W*(selad|encerrad|feit|parada)", texto_novo, re.IGNORECASE)
    if not (fecha or (ferramenta == "Agent" and (dados.get("subagent_type") or "") == "selador")):
        return
    import conferencia  # só no fechamento e na chamada ao Selador; ela é instalada ao lado da trava (sem ela, a trava barra: nunca falha aberta)
    quadros = []
    if ferramenta in ("Write", "Edit", "MultiEdit"):
        for caminho in pedido["arquivos"] or []:
            alvo = Path(caminho).expanduser()
            alvo = (alvo if alvo.is_absolute() else cwd / alvo).resolve()
            achado = re.fullmatch(r"\.delta-11/quadro/([a-z0-9-]+)/quadro\.md", relativo(alvo, raiz).lower()) if dentro(alvo, raiz) else None
            if not achado:
                continue
            antes = conferencia.ler_o_registro(alvo)
            if ferramenta == "Write":
                depois = dados.get("content") or ""
            else:
                trocas = dados.get("edits") if ferramenta == "MultiEdit" else [dados]
                depois = antes
                for troca in trocas or []:
                    depois = depois.replace(troca.get("old_string") or "", troca.get("new_string") or "", 1) if troca.get("old_string") else depois
            if conferencia.equipe_fechou(depois) and not conferencia.equipe_fechou(antes):
                quadros.append(achado.group(1))
    elif ferramenta == "Agent" and (dados.get("subagent_type") or "") == "selador":
        quadros = re.findall(r"\.delta-11/quadro/([a-z0-9-]+)", str(dados.get("prompt") or "").lower())
        if not quadros:
            meu = reg.registro_do_cronos(pedido) or {}
            quadros = [meu["quadro"]] if isinstance(meu.get("quadro"), str) and meu.get("quadro") else []
    faltas = []
    for quadro in dict.fromkeys(quadros):
        if (raiz / ".delta-11" / "quadro" / quadro).is_dir():
            faltas += [f.removeprefix("FALTA: ") for f in conferencia.ao_fechar(raiz, quadro) if "PARA CRONOS" in f]
    if faltas:
        barrar("o quadro não fecha nem vai ao Selador com pedido sem destino. " + " ".join(faltas)
               + " Dê a cada pedido um destino na tabela \"Pedidos dos agentes\" do quadro e feche depois.")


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
    conferir_pedidos_antes_de_fechar(pedido, raiz, cwd)  # o pedido que não chegou (27/12)

    def resolver(caminho: str) -> Path:
        p = Path(caminho).expanduser()
        return (p if p.is_absolute() else cwd / p).resolve()

    if papel != "atlas" and (ferramenta in FERRAMENTAS_QUE_FALAM_COM_O_DONO
                             or (ferramenta == "Bash" and AVISO_NA_TELA_DO_DONO.search(dados.get("command", "")))):
        barrar("Porta única do dono: só o ATLAS fala com o dono. Escreva `PARA CRONOS:` na sua linha do quadro, e o pedido chega a ele pelo ATLAS.")
    if ferramenta in ("Write", "Edit", "NotebookEdit"):
        if not arquivos:
            barrar("pedido de escrita sem arquivo.")
        if papel == "cronos" and reg.registro_estragado(pedido):
            barrar("o registro deste CRONOS está estragado, e sem ele não se sabe que quadro você conduz: não escreva mais nada. Avise o ATLAS e "
                   "encerre; ele chama um CRONOS novo para o quadro.")
        for caminho in arquivos:  # todo arquivo que a ação escreve (no Claude Code, um só): um proibido barra a ação inteira
            alvo = resolver(caminho)
            conferir_escrita(mapa, papel, base, alvo, raiz, recem_criados, pedido)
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
        elif papel not in ("", "atlas") and pedido["agente_id"] and not pedido.get("so_revisao"):
            # um papel por agente, entre camadas (23/12): a própria linha numa camada original prende o agente a ela, como o CRONOS ao quadro dele
            for caminho in arquivos:
                alvo = resolver(caminho)
                casa = copias / relativo(alvo, copias).split("/")[0] if dentro(alvo, copias) and alvo != copias else raiz
                linha_propria = re.fullmatch(r"\.delta-11/quadro/([^/]+)/linhas/" + re.escape(papel) + r"-\d+\.md", relativo(alvo, casa).lower())
                if not linha_propria:
                    continue
                quadro_da_linha, nome_da_linha = linha_propria.group(1), alvo.stem.lower()
                if re.fullmatch(r"camada-\d+", quadro_da_linha) or (casa == raiz and reg.QUADRO_DE_EQUIPE.fullmatch(quadro_da_linha)):
                    motivo = reg.anotar_camada_do_agente(pedido, quadro_da_linha, nome_da_linha)  # a camada original e a equipe prendem o agente
                    if motivo:
                        barrar(motivo)
                else:
                    reg.anotar_nascimento(pedido, quadro_da_linha, nome_da_linha)  # todo agente fica anotado no quadro em que nasceu
    elif ferramenta == "Read":
        conferir_leitura(mapa, papel, raiz, resolver(dados.get("file_path") or ""), pasta=False)
        conferir_segredo_lido_direto(mapa, papel, raiz, Path(os.path.abspath(os.path.expanduser(dados.get("file_path") or ""))), busca=False)
    elif ferramenta in ("Grep", "Glob"):
        pasta = resolver(dados.get("path") or str(cwd))
        filtro = str(dados.get("glob") or "") if ferramenta == "Grep" else ""
        if filtro and any(l["fixo"] in SEGREDOS_DO_PRODUTO and not pode_ler(papel, l) for l in mapa["lugares"]) and any(
                ("env" in parte.lower() or "vars" in parte.lower()) and fnmatch.fnmatchcase(nome, re.sub(r"^(?:\*\*/)+", "", parte.strip().lower()))
                for parte in re.split(r"[{},]", filtro) for nome in (".env", ".env.local", ".env.production", ".dev.vars")):
            barrar(f"o {papel} não busca nos segredos do produto (o filtro `{filtro}` pega o `.env`): busque nos arquivos do código.")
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
        if ferramenta == "Grep" and pedido.get("motor") != "servidor":  # a busca do servidor confere cada arquivo achado (`pode_ler`) e omite o segredo
            conferir_segredo_lido_direto(mapa, papel, raiz, Path(os.path.abspath(os.path.expanduser(dados.get("path") or str(cwd)))), busca=True)
    elif ferramenta in ("Bash", "PowerShell") and mapa["agentes"][papel]["terminal"] not in ("livre", "vigiado"):
        # Quem não tem terminal (ARQUITETO, PESQUISADOR, Documentador): no Claude Code a lista de ferramentas já o tira; a trava barra do mesmo jeito.
        barrar(f"o {papel} não tem terminal: quem constrói roda o produto; o ATLAS e o CRONOS olham pelo terminal vigiado; os outros pedem a quem tem.")
    elif ferramenta == "Bash":
        if dados.get("dangerouslyDisableSandbox") and papel not in (mapa.get("ferramentas_de_fora") or {}).get("livres", []):
            barrar(f"o {papel} roda o terminal dentro da caixa de areia: fora dela, só o ATLAS (decisão de 2026-11-29).")
        conferir_terminal(mapa, papel, dados.get("command", ""), cwd, raiz, base, pedido)
    elif ferramenta == "PowerShell" and e_windows():  # o terminal do Windows (Etapa 3W): conferido pelo leitor oficial do PowerShell
        conferir_powershell(mapa, papel, dados.get("command", ""), cwd, raiz, base, pedido)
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
