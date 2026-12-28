#!/usr/bin/env python3
"""Defeitos do próprio Delta-11 (motor, instruções dos agentes e regras; nunca do produto): anotados em silêncio, perguntados ao dono
uma vez por dia e, só com o "sim" dele, enviados como pedido de correção ("Issue") ao repositório público dos criadores.

Como funciona, em cinco linhas:
  1. Quando o time acha um defeito do Delta-11, o agente escreve um arquivo em `.delta-11/registro/defeitos-do-delta-11/`, um por defeito,
     chamado `<AAAA-MM-DD>-<nome-curto>.md`, em texto simples. Linhas que começam por `Título:`, `Parte:` (motor, instrução de agente
     ou regra), `O que aconteceu:`, `O que prova:` (os números), `Arquivo do Delta-11:` (opcional) e `Situação:`. O agente escreve só
     as quatro primeiras (e o arquivo, se souber); sem `Situação:`, vale `não perguntado`.
     As situações possíveis: `não perguntado`, `enviado <endereço>`, `aberto no navegador <data>`, `o dono disse não`,
     `não enviado (o dono escolheu nunca)`.
  2. A escolha do dono fica em `escolha.txt`, na mesma pasta: `Escolha: perguntar|sempre|nunca` (sem o arquivo: perguntar) e
     `Última pergunta: <AAAA-MM-DD>`. Quando um envio automático não conseguiu sair, o programa acrescenta `Envio parado: <data>`
     (para não repetir o aviso o dia todo).
  3. Os ganchos do Claude Code chamam este programa (na raiz do produto):
         python3 -I -B .claude/hooks/delta-11/defeitos_do_delta_11.py <comando>
     `aviso` (início da sessão e cada mensagem do dono) e `segurar` (fim da resposta do ATLAS) obrigam a pergunta a acontecer, no
     máximo uma vez por dia e só se houver defeito novo. Nada sai do computador sem o sim do dono (ou o "sempre sim" dado antes).
  4. Antes de sair, o texto é limpo (o repositório é público): caminho da pasta do usuário, caminho e nome da pasta do produto,
     e-mails e qualquer segredo são trocados por `<pasta>`, `<produto>`, `<e-mail>` e `<segredo tirado>`.
  5. O envio usa o `gh` (o programa oficial do GitHub) se ele estiver instalado e com login; senão, monta o endereço da página
     "novo pedido" e, se o dono respondeu agora, abre o navegador. Funciona igual no Mac, no Windows e no Linux.

Comandos:
  pendentes                  lista os `não perguntado` e a contagem. Sai 0.
  hora-de-perguntar          sai 0 e imprime a pergunta pronta (ou, com a escolha `sempre`, a ordem de enviar sem perguntar) quando
                             é a hora; senão sai 1, sem imprimir nada.
  perguntado                 grava `Última pergunta: <hoje>`.
  resposta sim|nao|sempre|nunca   aplica a resposta do dono (e grava `perguntado`).
  previa                     mostra o texto limpo que sairia de cada pendente (não envia nada, não muda nada).
  aviso                      para o gancho de cada mensagem do dono e o de início de sessão; lê o JSON da entrada padrão.
  segurar                    para o gancho de fim de resposta (Stop); lê o JSON da entrada padrão.
Opção: `--raiz <pasta>` (a raiz do produto; sem ela, sobe a partir da pasta atual até achar `.delta-11/`).
Variáveis de ambiente (para os testes): DELTA11_GH (o programa do gh, como DELTA11_NPM em pecas.py), DELTA11_SEM_NAVEGADOR (não abre
o navegador), DELTA11_HOJE (a data de hoje, AAAA-MM-DD).
"""
from __future__ import annotations

import argparse
import io
import ast
import datetime
import json
import os
import platform
import re
import shlex
import subprocess
import sys
import unicodedata
import urllib.parse
import webbrowser
from pathlib import Path

REPOSITORIO_OFICIAL = "Hackerdomarketing/Formacao-delta-11"
ETIQUETA = "vindo-do-delta-11"
PASTA_DOS_DEFEITOS = Path(".delta-11") / "registro" / "defeitos-do-delta-11"
COMANDO_DO_PROGRAMA = "python3 -I -B .claude/hooks/delta-11/defeitos_do_delta_11.py"
LETRAS_MAX_DO_ENDERECO = 7000  # o endereço da página "novo pedido" precisa caber nos navegadores e nos servidores
LETRAS_MAX_DO_CORPO = 12000  # o corpo que vai ao gh; a linha de comando do Windows é curta
AQUI = Path(__file__).resolve().parent

NAO_PERGUNTADO = "não perguntado"
PERGUNTADO = "perguntado"  # a pergunta foi posta diante do ATLAS; o dono ainda não respondeu
# Com uma destas, o defeito saiu da fila para sempre. Outro texto qualquer depois de `Situação:` (uma frase solta na narrativa do agente) não tira.
SITUACOES_QUE_FECHAM = ("enviado", "aberto no navegador", "endereco mostrado", "o dono disse nao", "nao enviado")
LETRAS_MAX_POR_CAMPO = 4000  # cada campo é cortado antes da limpeza (um texto enorme sem espaços deixava a limpeza minutos parada)
LETRAS_MAX_NA_PERGUNTA = 1500  # o texto de cada pedido, como o dono o lê na pergunta
ROTULOS = {"titulo": "Título", "parte": "Parte", "oqueaconteceu": "O que aconteceu", "oqueprova": "O que prova",
           "arquivododelta11": "Arquivo do Delta-11", "situacao": "Situação"}
# Nomes de pasta comuns demais: trocá-los por <produto> estragaria o texto sem esconder nada.
NOMES_GENERICOS = {"app", "site", "api", "src", "test", "teste", "projeto", "produto", "web", "delta-11", "delta11", "motor", "meu-app", "meu-site"}
# Se a esteira não for achada ao lado deste programa, estes formatos mínimos valem (a lista de verdade é a da esteira).
# Formatos que a esteira não procura (ela olha código; aqui é texto de agente): ficha de acesso, chave do Supabase, cabeçalho de autorização.
FORMATOS_A_MAIS = [("ficha de acesso", r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}"), ("chave do Supabase", r"\bsb[ps]_[A-Za-z0-9_]{20,}"),
                   ("autorização", r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}")]
FORMATOS_MINIMOS = [("chave da Anthropic", r"sk-ant-[A-Za-z0-9_-]{20,}"), ("chave da OpenAI", r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,}"),
                    ("token do GitHub", r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})"),
                    ("chave da AWS", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), ("chave privada", r"-----BEGIN [A-Z ]*PRIVATE KEY-----")]


# ---------------------------------------------------------------- pequenas ajudas

def hoje() -> str:
    return os.environ.get("DELTA11_HOJE") or datetime.date.today().isoformat()


def sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def rotulo_normal(texto: str) -> str:
    return re.sub(r"[^a-z0-9]", "", sem_acento(texto).lower())


def achar_raiz(dita: str | None) -> Path | None:
    """A raiz do produto: a dita em `--raiz`; senão, a primeira pasta com `.delta-11/` subindo da pasta atual (e, por último, da pasta
    que o Claude Code diz em CLAUDE_PROJECT_DIR)."""
    if dita:
        return Path(dita).expanduser().resolve()
    for inicio in (Path.cwd(), Path(os.environ.get("CLAUDE_PROJECT_DIR") or "/nenhuma-pasta")):
        try:
            for pasta in (inicio.resolve(), *inicio.resolve().parents):
                if (pasta / ".delta-11").is_dir():
                    return pasta
        except OSError:
            continue
    return None


def nome_do_sistema() -> str:
    return {"darwin": "mac", "windows": "windows", "linux": "linux"}.get(platform.system().lower(), platform.system().lower() or "desconhecido")


def ler_versao(raiz: Path) -> str:
    """A versão do motor no produto: o instalador grava `.delta-11/motor/VERSAO` (campos `delta11` e `motor_commit`)."""
    try:
        marca = json.loads((raiz / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8"))
        partes = [str(marca.get("delta11") or "").strip(), str(marca.get("motor_commit") or "").strip()]
        achada = " ".join(p for p in partes if p)
        return achada or "versão desconhecida"
    except (OSError, ValueError, AttributeError):
        return "versão desconhecida"


# ---------------------------------------------------------------- os arquivos de defeito

def campos_do_texto(texto: str) -> dict[str, str]:
    """Lê as linhas `Rótulo: valor` (sem importar acento, caixa, negrito ou marcador de lista). Um valor pode seguir por várias linhas,
    até o próximo rótulo conhecido."""
    achados: dict[str, str] = {}
    atual = None
    for linha in texto.splitlines():
        m = re.match(r"^[\s>*#_-]*([^:\n]{1,40}?)[\s*_]*:[\s*_]*(.*)$", linha)
        chave = rotulo_normal(m.group(1)) if m else ""
        if m and chave in ROTULOS:
            atual = chave
            achados[chave] = m.group(2).strip().strip("*_ ").strip()
        elif atual and linha.strip():
            achados[atual] = (achados[atual] + " " + linha.strip()).strip()
    return achados


def situacao_pendente(situacao: str) -> bool:
    """Sem resposta do dono: nunca perguntado, ou perguntado e ainda sem resposta."""
    limpa = sem_acento(situacao).lower().strip()
    return not limpa.startswith(SITUACOES_QUE_FECHAM)


def situacao_perguntada(situacao: str) -> bool:
    return sem_acento(situacao).lower().strip().startswith(PERGUNTADO)


def gravar_inteiro(arquivo: Path, texto: str) -> None:
    """Grava inteiro ou não toca, pela mesma gravação do resto do motor: quem lê no meio (outro gancho rodando junto) nunca acha o arquivo vazio."""
    ganchos = str(Path(__file__).resolve().parent)
    if ganchos not in sys.path:  # com `-I`, a pasta do programa não entra sozinha no caminho
        sys.path.insert(0, ganchos)
    import impressao_digital
    impressao_digital.gravar_inteiro(arquivo, texto.replace("\n", os.linesep).encode("utf-8"))


def defeitos(raiz: Path | None) -> list[dict]:
    """Todos os defeitos anotados (um por arquivo `.md` da pasta), do mais antigo ao mais novo."""
    if raiz is None:
        return []
    pasta = raiz / PASTA_DOS_DEFEITOS
    if not pasta.is_dir():
        return []
    achados = []
    for arquivo in sorted(pasta.glob("*.md")):
        try:
            campos = campos_do_texto(arquivo.read_text(encoding="utf-8", errors="replace")[:200000])
        except OSError:
            continue
        if not campos.get("oqueaconteceu", "").strip():
            continue  # vazio, binário ou sem dizer o que aconteceu: não é um defeito anotado, e não vira pergunta ao dono
        achados.append({"arquivo": arquivo, "titulo": campos.get("titulo") or arquivo.stem, "parte": campos.get("parte", ""),
                        "aconteceu": campos.get("oqueaconteceu", ""), "prova": campos.get("oqueprova", ""),
                        "arquivo_do_delta": campos.get("arquivododelta11", ""), "situacao": campos.get("situacao", ""),
                        "pendente": situacao_pendente(campos.get("situacao", "")),
                        "perguntado": situacao_pendente(campos.get("situacao", "")) and situacao_perguntada(campos.get("situacao", ""))})
    return achados


def pendentes(raiz: Path | None) -> list[dict]:
    return [d for d in defeitos(raiz) if d["pendente"]]


def novos(lista: list[dict]) -> list[dict]:
    """Os que o dono ainda não viu numa pergunta: só eles fazem a pergunta acontecer."""
    return [d for d in lista if not d["perguntado"]]


def marcar_como_perguntados(raiz: Path, lista: list[dict]) -> None:
    """A pergunta foi posta diante do ATLAS com estes defeitos: a resposta do dono vale só para eles (um defeito anotado depois da pergunta
    espera a pergunta seguinte), e a pergunta de hoje está feita."""
    for d in novos(lista):
        marcar(d, f"{PERGUNTADO} {hoje()}", fecha=False)
    gravar_escolha(raiz, ultima=hoje())


def marcar(defeito: dict, situacao: str, fecha: bool = True) -> None:
    """Escreve a `Situação:` do defeito: troca a linha que já existe ou acrescenta uma no fim."""
    arquivo: Path = defeito["arquivo"]
    linhas = arquivo.read_text(encoding="utf-8", errors="replace").splitlines()
    feito = False
    for n, linha in enumerate(linhas):
        m = re.match(r"^[\s>*#_-]*([^:\n]{1,40}?)[\s*_]*:", linha)
        if m and rotulo_normal(m.group(1)) == "situacao":
            linhas[n] = f"Situação: {situacao}"
            feito = True
            break
    if not feito:
        linhas.append(f"Situação: {situacao}")
    gravar_inteiro(arquivo, "\n".join(linhas) + "\n")
    defeito["situacao"], defeito["pendente"], defeito["perguntado"] = situacao, not fecha, not fecha


# ---------------------------------------------------------------- a escolha do dono

def ler_escolha(raiz: Path | None) -> dict[str, str]:
    escolha = {"escolha": "perguntar", "ultima": "", "parado": "", "outras": ""}
    if raiz is None:
        return escolha
    arquivo = raiz / PASTA_DOS_DEFEITOS / "escolha.txt"
    try:
        texto = arquivo.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return escolha
    outras = []
    for linha in texto.splitlines():
        m = re.match(r"^\s*([^:\n]{1,40}):\s*(.*)$", linha)
        chave = rotulo_normal(m.group(1)) if m else ""
        valor = m.group(2).strip() if m else ""
        if chave == "escolha" and sem_acento(valor).lower() in ("perguntar", "sempre", "nunca"):
            escolha["escolha"] = sem_acento(valor).lower()
        elif chave == "ultimapergunta":
            escolha["ultima"] = valor
        elif chave == "envioparado":
            escolha["parado"] = valor
        elif linha.strip():
            outras.append(linha)
    escolha["outras"] = "\n".join(outras)
    return escolha


def gravar_escolha(raiz: Path, **mudancas: str) -> None:
    atual = ler_escolha(raiz)
    atual.update(mudancas)
    linhas = [f"Escolha: {atual['escolha']}"]
    if atual["ultima"]:
        linhas.append(f"Última pergunta: {atual['ultima']}")
    if atual["parado"]:
        linhas.append(f"Envio parado: {atual['parado']}")
    if atual["outras"]:
        linhas.append(atual["outras"])
    pasta = raiz / PASTA_DOS_DEFEITOS
    pasta.mkdir(parents=True, exist_ok=True)
    gravar_inteiro(pasta / "escolha.txt", "\n".join(linhas) + "\n")


# ---------------------------------------------------------------- limpeza do texto que sai

def formatos_de_segredo() -> list[tuple[str, str]]:
    """Os formatos de chave (um lugar só: FORMATOS_DE_SEGREDO, no segredos.py ao lado deste programa desde 19/12), lidos como texto, sem
    rodar nada. Um produto ainda não atualizado tem a lista na esteira (ao lado; na oficina, em ../esteira/)."""
    for candidato in (AQUI / "segredos.py", AQUI / "esteira.py", AQUI.parent / "esteira" / "esteira.py"):
        try:
            arvore = ast.parse(candidato.read_text(encoding="utf-8"))
            for no in arvore.body:
                if isinstance(no, ast.Assign) and any(getattr(alvo, "id", "") == "FORMATOS_DE_SEGREDO" for alvo in no.targets):
                    return list(ast.literal_eval(no.value))
        except (OSError, SyntaxError, ValueError):
            continue
    return FORMATOS_MINIMOS


def variantes_do_caminho(caminho: Path) -> set[str]:
    achadas = set()
    for forma in (caminho, caminho.resolve()):
        texto = str(forma)
        achadas.update({texto, texto.replace("\\", "/"), texto.replace("/", "\\"), forma.as_posix()})
        if texto.startswith("/private/"):  # no Mac, /var e /tmp são atalhos para /private/var e /private/tmp
            achadas.add(texto[len("/private"):])
    return {a for a in achadas if len(a) > 3}


def limpar(texto: str, raiz: Path | None) -> str:
    """Tira do texto tudo o que identifica o dono ou o produto, porque o pedido fica à vista de qualquer pessoa na internet."""
    for _tipo, formato in [*formatos_de_segredo(), *FORMATOS_A_MAIS]:
        try:
            texto = re.sub(formato, "<segredo tirado>", texto)
        except re.error:
            continue
    if raiz is not None:
        for caminho in sorted(variantes_do_caminho(raiz), key=len, reverse=True):
            texto = texto.replace(caminho, "<pasta>")
    try:
        casa = Path.home()
        for caminho in sorted(variantes_do_caminho(casa), key=len, reverse=True):
            texto = texto.replace(caminho, "<pasta>")
    except (RuntimeError, OSError):
        pass
    texto = re.sub(r"(?:/Users|/home)/[^/\s'\"`]+", "<pasta>", texto)
    # No Windows, o nome da pasta do usuário pode ter espaço ("Maria Souza"): vale até a próxima barra, se houver uma.
    texto = re.sub(r"[A-Za-z]:[\\/]+Users[\\/]+(?:[^\\/\r\n'\"`]+(?=[\\/])|[^\\/\s'\"`]+)", "<pasta>", texto, flags=re.IGNORECASE)
    # O que vem depois de <pasta> também identifica (`<pasta>/clientes/<nome do cliente>/src/...`): fica só o caminho de dentro do Delta-11.
    texto = re.sub(r"<pasta>((?:[\\/][^\\/\s'\"`<>]+)+)", lambda m: "<pasta>" + so_o_que_e_do_delta_11(m.group(1)), texto)
    for nome in nomes_do_produto(raiz):
        texto = re.sub(r"(?<![\w-])" + re.escape(nome) + r"(?![\w-])", "<produto>", texto, flags=re.IGNORECASE)
    return re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<e-mail>", texto)


def so_o_que_e_do_delta_11(resto: str) -> str:
    """De um caminho dentro da pasta do dono, fica só o trecho que é do Delta-11 (`.delta-11/`, `.claude/`, a `esteira`); o resto some."""
    partes = [p for p in re.split(r"[\\/]", resto) if p]
    for n, parte in enumerate(partes):
        if parte in (".delta-11", ".claude", "esteira", "esteira-comandos.txt"):
            return "/" + "/".join(partes[n:])
    return "/…"


def nomes_do_produto(raiz: Path | None) -> list[str]:
    """Os nomes que identificam o produto: o da pasta, o que o ATLAS escreveu para o painel (`.delta-11/nome-do-produto.txt`) e o título da
    Luz. Nome curto demais ou comum demais não entra: trocá-lo estragaria o texto sem esconder nada."""
    if raiz is None:
        return []
    achados = [raiz.resolve().name]
    try:
        achados += (raiz / ".delta-11" / "nome-do-produto.txt").read_text(encoding="utf-8", errors="replace").splitlines()[:1]
    except OSError:
        pass
    try:
        titulo = next((l for l in (raiz / ".delta-11" / "luz.md").read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("# ")), "")
        titulo = re.sub(r"^#\s*(?:Luz do produto|Luz)\W*", "", titulo, flags=re.IGNORECASE)
        achados.append(re.split(r" — |: | \(", titulo)[0])
    except OSError:
        pass
    limpos = []
    for nome in (a.strip() for a in achados):
        if len(nome) >= 3 and nome.lower() not in NOMES_GENERICOS and nome not in limpos:
            limpos.append(nome)
    return sorted(limpos, key=len, reverse=True)


def data_do_defeito(defeito: dict) -> str:
    """O dia em que o time anotou o defeito: o começo do nome do arquivo (`<AAAA-MM-DD>-<nome-curto>.md`); sem ele, hoje."""
    achado = re.match(r"(\d{4}-\d{2}-\d{2})(?!\d)", Path(defeito.get("arquivo", "")).name)
    return achado.group(1) if achado else hoje()


def sem_prefixo_de_versao(titulo: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"^\s*\[Delta-11[^\]]*\]\s*", "", titulo)).strip().casefold()


def montar_pedido(defeito: dict, raiz: Path) -> tuple[str, str, str, str, str]:
    """O pedido pronto e limpo: (título curto, título completo, corpo, versão, sistema)."""
    versao, sistema = ler_versao(raiz), nome_do_sistema()
    defeito = {chave: (valor[:LETRAS_MAX_POR_CAMPO] if isinstance(valor, str) else valor) for chave, valor in defeito.items()}
    curto = re.sub(r"\s+", " ", limpar(defeito["titulo"], raiz)).strip()[:200]
    linhas = [f"**Parte do Delta-11:** {limpar(defeito['parte'], raiz) or 'não informada'}", "",
              f"**O que aconteceu:** {limpar(defeito['aconteceu'], raiz) or 'não informado'}", "",
              f"**O que prova:** {limpar(defeito['prova'], raiz) or 'não informado'}", ""]
    if defeito["arquivo_do_delta"]:
        linhas += [f"**Arquivo do Delta-11:** {limpar(defeito['arquivo_do_delta'], raiz)}", ""]
    if data_do_defeito(defeito) != hoje():  # a versão é a do envio; quem lê precisa saber quando o defeito aconteceu (issue #3)
        linhas += [f"**Anotado em:** {data_do_defeito(defeito)}"]
    linhas += [f"**Versão:** {versao}", f"**Sistema:** {sistema}", "", "_Pedido enviado pelo próprio Delta-11, com a permissão do dono do computador._"]
    corpo = limpar("\n".join(linhas), raiz)[:LETRAS_MAX_DO_CORPO]
    return curto, f"[Delta-11 {versao}] {curto}", corpo, versao, sistema


# ---------------------------------------------------------------- o envio

def comando(variavel: str, padrao: list[str]) -> list[str]:
    valor = os.environ.get(variavel)
    return shlex.split(valor, posix=os.name != "nt") if valor else padrao  # no Windows, as barras do caminho ficam


def rodar_gh(*argumentos: str, espera: int = 60) -> tuple[int, str, str]:
    try:
        feito = subprocess.run([*comando("DELTA11_GH", ["gh"]), *argumentos], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=espera, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError, ValueError) as erro:
        return 1, "", str(erro)
    return feito.returncode, feito.stdout, feito.stderr


def gh_pronto() -> bool:
    """O `gh` está instalado e com login."""
    return rodar_gh("auth", "status", espera=30)[0] == 0


def enviar_pelo_gh(curto: str, completo: str, corpo: str, versao: str, sistema: str, anotado_em: str = "") -> tuple[str, str] | None:
    """Cria o pedido (ou comenta no que já existe igual). Devolve (endereço, como saiu: `novo`, `comentado` ou `já corrigido`), ou None se o
    gh não conseguiu. Procura o igual também entre os fechados (issue #3): o defeito anotado até o dia em que o igual fechou é prova antiga do
    que já foi corrigido e vira comentário nele; o anotado depois é o defeito que voltou, e abre um pedido novo que aponta o antigo."""
    abertos, fechados = [], []
    busca = curto.replace('"', " ")
    codigo, saida, _ = rodar_gh("issue", "list", "-R", REPOSITORIO_OFICIAL, "--state", "all", "--search", f"{busca} in:title",
                                "--json", "number,title,state,closedAt")
    if codigo == 0:
        try:
            for p in json.loads(saida or "[]"):
                if sem_prefixo_de_versao(str(p.get("title", ""))) == sem_prefixo_de_versao(curto):
                    (fechados if str(p.get("state", "open")).lower() == "closed" else abertos).append(p)
        except (ValueError, AttributeError, TypeError):
            abertos, fechados = [], []
    anotado_em = anotado_em or hoje()
    fechado = max(fechados, key=lambda p: str(p.get("closedAt") or ""), default=None)
    fechado_em = str((fechado or {}).get("closedAt") or "")[:10]
    if abertos or (fechado and anotado_em <= fechado_em):
        pedido, como = (abertos[0], "comentado") if abertos else (fechado, "já corrigido")
        numero = str(pedido["number"])
        nota = (f"Aconteceu de novo: versão {versao}, sistema {sistema}, {hoje()}" if abertos else
                f"Visto também antes desta correção (anotado em {anotado_em}; enviado da versão {versao}, sistema {sistema}, {hoje()}).")
        codigo, _, _ = rodar_gh("issue", "comment", numero, "-R", REPOSITORIO_OFICIAL, "--body", nota)
        return (f"https://github.com/{REPOSITORIO_OFICIAL}/issues/{numero}", como) if codigo == 0 else None
    if fechado:
        corpo = f"**Voltou depois da correção:** igual ao #{fechado['number']}, fechado em {fechado_em}.\n\n" + corpo
    codigo, saida, _ = rodar_gh("issue", "create", "-R", REPOSITORIO_OFICIAL, "--title", completo, "--body", corpo, "--label", ETIQUETA)
    if codigo != 0:  # a etiqueta pode não existir no repositório: tenta sem ela
        codigo, saida, _ = rodar_gh("issue", "create", "-R", REPOSITORIO_OFICIAL, "--title", completo, "--body", corpo)
    if codigo != 0:
        return None
    enderecos = [l.strip() for l in saida.splitlines() if l.strip().startswith("http")]
    return (enderecos[-1] if enderecos else f"https://github.com/{REPOSITORIO_OFICIAL}/issues"), "novo"


def endereco_do_navegador(completo: str, corpo: str) -> str:
    """O endereço da página "novo pedido" já preenchida; o corpo é cortado até o endereço caber."""
    def montar(parte: str) -> str:
        return (f"https://github.com/{REPOSITORIO_OFICIAL}/issues/new?title={urllib.parse.quote(completo, safe='')}"
                f"&body={urllib.parse.quote(parte, safe='')}&labels={ETIQUETA}")
    corpo_cortado = corpo
    endereco = montar(corpo_cortado)
    while len(endereco) > LETRAS_MAX_DO_ENDERECO and corpo_cortado:
        excesso = len(endereco) - LETRAS_MAX_DO_ENDERECO
        corpo_cortado = corpo_cortado[:max(0, len(corpo_cortado) - max(excesso // 3, 20))]
        endereco = montar(corpo_cortado + ("…" if corpo_cortado else ""))
    return endereco


def abrir_no_navegador(endereco: str) -> bool:
    """Abre a página no navegador do dono; False se este computador não tem um (ou não deixou abrir)."""
    if os.environ.get("DELTA11_SEM_NAVEGADOR"):
        return os.environ["DELTA11_SEM_NAVEGADOR"] != "falha"  # nos testes: `1` finge que abriu, `falha` finge o computador sem navegador
    try:
        return bool(webbrowser.open(endereco))
    except Exception:
        return False


def enviar(raiz: Path, lista: list[dict], dono_respondeu_agora: bool) -> list[str]:
    """Envia cada defeito da lista. Devolve as linhas que o ATLAS conta ao dono. O que não saiu continua `não perguntado`."""
    saidas: list[str] = []
    com_gh = gh_pronto() if lista else False
    for defeito in lista:
        curto, completo, corpo, versao, sistema = montar_pedido(defeito, raiz)
        saiu = enviar_pelo_gh(curto, completo, corpo, versao, sistema, data_do_defeito(defeito)) if com_gh else None
        if saiu:
            endereco, como = saiu
            marcar(defeito, f"enviado {endereco}")
            saidas.append(f"Já corrigido numa versão do Delta-11 (a anotação foi juntada ao pedido fechado; atualize se ainda não atualizou): {curto} -> {endereco}"
                          if como == "já corrigido" else f"Enviado: {curto} -> {endereco}")
            continue
        pagina = endereco_do_navegador(completo, corpo)
        if dono_respondeu_agora and abrir_no_navegador(pagina):
            marcar(defeito, f"aberto no navegador {hoje()}")
            saidas.append(f"Aberto no navegador (o dono só confirma no botão verde de enviar; precisa de uma conta do GitHub): {curto}\n{pagina}")
        elif dono_respondeu_agora:  # sem navegador: o dono recebe o texto e o endereço, para copiar
            marcar(defeito, f"endereço mostrado ao dono {hoje()}")
            saidas.append(f"Não consegui abrir o navegador neste computador. Mostre ao dono o texto e o endereço, para ele copiar: {curto}\n"
                          f"{corpo}\nO endereço, já preenchido: {pagina}")
        else:
            saidas.append(f"Não deu para enviar sozinho (o gh não está pronto): {curto}. Mostre o endereço ao dono na próxima pausa:\n{pagina}")
    return saidas


# ---------------------------------------------------------------- as frases

def frase_da_pergunta(lista: list[dict], raiz: Path | None = None) -> str:
    """A pergunta única, com o texto exato de cada pedido como ele sairia (o repositório é público: o dono lê antes de dizer sim)."""
    n = len(lista)
    achou = "O time achou 1 problema" if n == 1 else f"O time achou {n} problemas"
    linhas = [f"{achou} do próprio Delta-11 (o sistema, não o seu produto). O texto exato que sairia:"]
    for d in lista:
        if raiz is None:
            linhas.append(f"- {d['titulo']}")
            continue
        _curto, completo, corpo, _v, _s = montar_pedido(d, raiz)
        cortado = corpo if len(corpo) <= LETRAS_MAX_NA_PERGUNTA else corpo[:LETRAS_MAX_NA_PERGUNTA] + f"… (o resto: `{COMANDO_DO_PROGRAMA} previa`)"
        linhas += [f"--- {completo}", cortado, "---"]
    linhas += ["Posso enviar uma solicitação de correção ao repositório oficial do Delta-11, para que ninguém mais passe por isso? Ele é público: "
               "qualquer pessoa lê o pedido. O texto sai limpo: sem o seu nome, sem o nome do seu produto, sem os caminhos do seu computador e sem "
               "segredos. Você escolhe:",
               "  Sim: envio agora;", "  Não: não envio;", "  Sempre sim: envio este e os próximos sozinho, sem perguntar;",
               "  Nunca: não pergunto mais e nada sai."]
    return "\n".join(linhas)


def decidir(raiz: Path | None) -> tuple[str | None, list[dict]]:
    """("perguntar" | "enviar" | None, os pendentes). Com a escolha `nunca`, os pendentes que chegaram são marcados e nada se pergunta."""
    if raiz is None:
        return None, []
    escolha, lista = ler_escolha(raiz), pendentes(raiz)
    if escolha["escolha"] == "nunca":
        for d in lista:
            marcar(d, "não enviado (o dono escolheu nunca)")
        return None, []
    if not lista:
        return None, []
    if escolha["escolha"] == "sempre":
        return (None if escolha["parado"] == hoje() else "enviar"), lista
    # Só um defeito que o dono ainda não viu faz a pergunta acontecer, e no máximo uma vez por dia; os já perguntados e sem resposta vão juntos.
    return ("perguntar" if novos(lista) and escolha["ultima"] != hoje() else None), lista


def ordem_dada(raiz: Path, modo: str, lista: list[dict]) -> None:
    """A ordem foi ao ATLAS: não se repete hoje. Na pergunta, os defeitos mostrados ficam marcados; no envio sozinho (`Sempre sim`), o dia fica
    marcado, e o envio que não sair espera a pausa de amanhã (antes, a ordem voltava a cada mensagem do dono e a cada fim de resposta)."""
    if modo == "perguntar":
        marcar_como_perguntados(raiz, lista)
    else:
        gravar_escolha(raiz, parado=hoje())


def frase_de_enviar_sem_perguntar() -> str:
    return f"Envie sem perguntar: `{COMANDO_DO_PROGRAMA} resposta sim`"


def ordem_ao_atlas(modo: str, lista: list[dict], na_hora_de_encerrar: bool, raiz: Path | None = None) -> str:
    n = len(lista)
    quantos = "1 defeito" if n == 1 else f"{n} defeitos"
    if modo == "enviar":
        return (f"Há {quantos} do Delta-11 sem envio. O dono escolheu `Sempre sim`: " + ("antes de encerrar, " if na_hora_de_encerrar else "")
                + f"envie agora, sem perguntar, rodando fora da caixa de areia `{COMANDO_DO_PROGRAMA} resposta sim`, e conte a ele em uma linha o que foi enviado.")
    if na_hora_de_encerrar:
        comeco = f"Há {quantos} do Delta-11 (problemas do próprio sistema, não do produto) sem a pergunta ao dono. Antes de encerrar, faça"
    else:
        comeco = f"Há {quantos} do Delta-11 sem a pergunta ao dono; faça"
    return (f"{comeco} ao dono a pergunta única, com as 4 respostas, na sua resposta de agora (Sim / Não / Sempre sim / Nunca), nestas palavras, "
            f"com o texto de cada pedido inteiro (ele lê o texto exato antes de responder):\n"
            f"{frase_da_pergunta(lista, raiz)}\n"
            f"Quando ele responder, rode `{COMANDO_DO_PROGRAMA} resposta sim`, `... resposta nao`, `... resposta sempre` ou `... resposta nunca`, "
            f"conforme a escolha dele (o comando grava em `.delta-11/`: rode-o fora da caixa de areia). A resposta vale só para os defeitos desta pergunta.")


# ---------------------------------------------------------------- os comandos

def comando_pendentes(raiz: Path | None) -> int:
    lista = pendentes(raiz)
    for d in lista:
        print(f"- {d['titulo']}")
    print(f"Pendentes: {len(lista)}")
    return 0


def comando_hora_de_perguntar(raiz: Path | None) -> int:
    modo, lista = decidir(raiz)
    if modo == "perguntar":
        print(frase_da_pergunta(lista, raiz))
        return 0
    if modo == "enviar":
        print(frase_de_enviar_sem_perguntar())
        return 0
    return 1


def comando_perguntado(raiz: Path | None) -> int:
    if raiz is not None:
        marcar_como_perguntados(raiz, pendentes(raiz))
    return 0


def comando_resposta(raiz: Path | None, resposta: str) -> int:
    if raiz is None:
        print("Não achei a pasta `.delta-11` do produto; rode na raiz do produto ou use --raiz.")
        return 2
    escolha_guardada = ler_escolha(raiz)["escolha"]
    lista = pendentes(raiz)
    # O `sim` e o `não` valem só para o que o dono viu na pergunta; o defeito anotado depois dela espera a pergunta seguinte. O `sempre` e o
    # `nunca` são escolhas para daqui em diante: valem para todos. Sob o `Sempre sim` já dado, o ATLAS envia tudo sem perguntar.
    if resposta in ("sim", "nao") and escolha_guardada != "sempre":
        lista = [d for d in lista if d["perguntado"]]
    saidas: list[str] = []
    if resposta == "nao":
        for d in lista:
            marcar(d, "o dono disse não")
        saidas.append(f"Registrado: o dono disse não ({len(lista)} defeito(s)); nada saiu do computador.")
    elif resposta == "nunca":
        gravar_escolha(raiz, escolha="nunca")
        for d in lista:
            marcar(d, "não enviado (o dono escolheu nunca)")
        saidas.append("Registrado: o dono escolheu nunca; não pergunto mais e nada sai do computador.")
    else:  # sim ou sempre
        if resposta == "sempre":
            gravar_escolha(raiz, escolha="sempre")
        # Quem rodou `resposta sim` sob a escolha `sempre` foi o ATLAS, não o dono: sem o gh, o navegador não se abre sozinho.
        dono_agora = resposta == "sempre" or escolha_guardada != "sempre"
        saidas += enviar(raiz, lista, dono_agora)
        if (resposta == "sempre" or escolha_guardada == "sempre"):
            gravar_escolha(raiz, parado=hoje() if pendentes(raiz) else "")
        if resposta == "sempre":
            saidas.append("Registrado: o dono escolheu sempre sim; os próximos defeitos saem sozinhos, sem perguntar.")
    gravar_escolha(raiz, ultima=hoje())
    print("\n".join(saidas))
    return 0


def comando_previa(raiz: Path | None) -> int:
    for d in pendentes(raiz):
        _curto, completo, corpo, _v, _s = montar_pedido(d, raiz)
        print(f"=== {completo}\n{corpo}\n")
    return 0


def ler_entrada() -> dict:
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return {}
        dados = json.loads(sys.stdin.read() or "{}")
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def comando_aviso(raiz: Path | None) -> int:
    try:
        entrada = ler_entrada()
        modo, lista = decidir(raiz)
        if modo:
            evento = str(entrada.get("hook_event_name") or "UserPromptSubmit")
            print(json.dumps({"hookSpecificOutput": {"hookEventName": evento, "additionalContext": ordem_ao_atlas(modo, lista, False, raiz)}}, ensure_ascii=False))
            ordem_dada(raiz, modo, lista)
    except Exception:
        pass  # um gancho que falha não pode travar a conversa
    return 0


def comando_segurar(raiz: Path | None) -> int:
    try:
        entrada = ler_entrada()
        if entrada.get("stop_hook_active"):
            return 0  # nunca prende duas vezes seguidas
        modo, lista = decidir(raiz)
        if modo:
            print(json.dumps({"decision": "block", "reason": ordem_ao_atlas(modo, lista, True, raiz)}, ensure_ascii=False))
            ordem_dada(raiz, modo, lista)  # assim prende no máximo uma vez por dia, na pergunta e no envio sozinho
    except Exception:
        pass
    return 0


PROGRAMAS_DE_AGENTES = ("claude-code", "codex")


def main(argumentos: list[str] | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr, sys.stdin):  # UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8)
        if fluxo is not None and hasattr(fluxo, "reconfigure"):
            try:
                fluxo.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass
    analisador = argparse.ArgumentParser(prog="defeitos_do_delta_11.py", description="Defeitos do próprio Delta-11: anota, pergunta ao dono e envia.")
    analisador.add_argument("--raiz", help="a raiz do produto (sem ela, sobe a partir da pasta atual até achar .delta-11)")
    analisador.add_argument("comando", choices=["pendentes", "hora-de-perguntar", "perguntado", "resposta", "previa", "aviso", "segurar"])
    analisador.add_argument("resposta", nargs="?", choices=["sim", "nao", "sempre", "nunca"], help="só para o comando `resposta`")
    argumentos = list(sys.argv[1:] if argumentos is None else argumentos)
    if argumentos and argumentos[-1] in PROGRAMAS_DE_AGENTES:  # nos ganchos, o motor põe o programa no fim do comando (o tradutor dele)
        argumentos = argumentos[:-1]
        if not [a for a in argumentos if not a.startswith("-")]:  # como gancho, sem comando: o evento que chegou diz qual (como na trava)
            entrada = sys.stdin.read() if sys.stdin is not None else ""
            try:
                evento = json.loads(entrada or "{}").get("hook_event_name", "")
            except ValueError:
                evento = ""
            sys.stdin = io.StringIO(entrada)
            argumentos = [*argumentos, "segurar" if evento in ("Stop", "SubagentStop") else "aviso"]
    dados = analisador.parse_args(argumentos)
    raiz = achar_raiz(dados.raiz)
    if dados.comando == "resposta" and not dados.resposta:
        analisador.error("o comando `resposta` pede sim, nao, sempre ou nunca")
    return {"pendentes": lambda: comando_pendentes(raiz), "hora-de-perguntar": lambda: comando_hora_de_perguntar(raiz),
            "perguntado": lambda: comando_perguntado(raiz), "resposta": lambda: comando_resposta(raiz, dados.resposta),
            "previa": lambda: comando_previa(raiz), "aviso": lambda: comando_aviso(raiz), "segurar": lambda: comando_segurar(raiz)}[dados.comando]()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as erro:  # um gancho que falha não pode travar a conversa; os comandos de mão mostram o erro
        if len(sys.argv) > 1 and sys.argv[-1] not in ("aviso", "segurar") and "aviso" not in sys.argv and "segurar" not in sys.argv:
            print(f"Erro em defeitos_do_delta_11.py: {type(erro).__name__}: {erro}", file=sys.stderr)
            sys.exit(1)
        sys.exit(0)
