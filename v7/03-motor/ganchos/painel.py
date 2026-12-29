#!/usr/bin/env python3
"""O painel do dono ("Δ-11 · Centro de comando", o do v6 de volta): traduz o que o v7 já grava para os arquivos que o painel lê.

Nenhum agente escreve nada a mais para isto: o painel só lê o que o time já deixa no quadro. Quem chama é o motor: o vigia de fora
(a cada rodada) e o aviso de abertura (antes de abrir o painel). Os arquivos ficam ao lado do painel, em `.delta-11/painel/`:

  kanban-data.js   (window.KANBAN_DATA)  a camada aberta, a situação do quadro (a "transmissão do gerente") e as tarefas de cada papel:
                   uma por linha da tabela de briefs do `quadro.md`, mais as linhas dos agentes que a tabela não cita;
  quadro-data.js   (window.QUADRO_DADOS) as mesmas tarefas por quadro aberto, com o brief ou o registro inteiro e as mudanças de coluna;
  pulsos-data.js   (window.D11_PULSOS)   o último sinal de cada agente que trabalha agora (a linha dele e a conversa dele, quando o motor a acha);
  monitor-data.js  (window.D11_MONITOR)  os alertas que o vigia de fora achou (quedas, agente travado, trabalho parado, espera do dono);
  medidas-data.js  (window.D11_MEDIDAS)  o gasto (estimativa em dólar por papel), a carga de cada agente ao nascer e o peso do processo contra o do produto,
                   como o vigia de fora os mede (medidas.py); só ele os manda, porque medir lê as conversas e a abertura da conversa não pode esperar por isso;
  seladas-data.js  (window.D11_SELADAS)  as camadas seladas agora (a torre e o "quanto já está feito" da tela).

Cada arquivo é gravado num temporário e trocado de uma vez: o painel nunca lê meio arquivo. Um estado que não dá para saber com
segurança fica de fora (melhor mostrar menos que inventar). Só biblioteca padrão, sem nada de um sistema só: vale no Mac, no Windows e no Linux.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import stat
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PASTA = Path(".delta-11") / "painel"
PAGINA = "painel.html"
MARCA_DE_ABERTURA = AQUI / "vivos" / "vigia" / "painel-aberto"  # a última vez que a conversa ou o vigia abriu o painel (como o `.painel-aberto` do v6)
ABRIR_DE_NOVO_EM = 8 * 3600
# O nome de cada camada, como está em 02-regras/fontes/nucleo.md. Este é o único lugar onde os nomes ficam escritos no motor.
NOMES_DAS_CAMADAS = {1: "Luz", 2: "Regras", 3: "Coração", 4: "Ritmo", 5: "Expansão", 6: "Consciência", 7: "Centro"}
PAPEIS = ("atlas", "cronos", "arquiteto", "front", "pixel", "form", "back", "engine", "vault", "shield", "pesquisador",
          "destruidor", "revisor", "inspetor", "selador", "documentador", "scout")
# No começo da situação. "Pronto para entregar" não é fim (08/12: aparecia como concluído sem ter entrado); "pronto às 20:29" é.
FINAL = re.compile(r"[`*_ ]*(encerrad|conclu[ií]d|feit[oa]\b|selad|aprovad|entrou|pront[oa]\b(?!\s+(?:para|pra)\b)|versão aprovada)", re.IGNORECASE)
DEVOLVIDO = re.compile(r"[`*_ ]*devolv", re.IGNORECASE)
ESPERA = re.compile(r"^(esperando|espera\b|na fila|por fazer|a fazer|aguardando|chamad[oa]\b)", re.IGNORECASE)
TRABALHO = re.compile(r"^(trabalhando|construindo|fazendo|em andamento|rodando|pront[oa]\s+(?:para|pra)\b)", re.IGNORECASE)  # as palavras livres do CRONOS
BLOQUEIO = re.compile(r"^(bloquead|bloqueio|barrad|travad|parad[oa]\b)", re.IGNORECASE)


def comum(caminho: Path, pasta: bool = False, opcional: bool = False) -> bool:
    """Cada componente que o painel abre deve ser comum. Recusa também junções e arquivos ligados por outro nome."""
    try:
        dados = caminho.lstat()
    except FileNotFoundError:
        return opcional
    except OSError:
        return False
    if getattr(dados, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    return stat.S_ISDIR(dados.st_mode) if pasta else stat.S_ISREG(dados.st_mode) and dados.st_nlink == 1


def arquivos_md(pasta: Path, molde: str = "*.md") -> list[Path]:
    return [a for a in pasta.glob(molde) if comum(a)] if comum(pasta, pasta=True) else []


def ler(arquivo: Path) -> str:
    try:
        return arquivo.read_text(encoding="utf-8", errors="replace") if comum(arquivo) else ""
    except OSError:
        return ""


def iso(quando: float | None) -> str | None:
    if not quando:
        return None
    return datetime.datetime.fromtimestamp(quando).astimezone().isoformat(timespec="seconds")


def mudou_em(arquivo: Path) -> float:
    try:
        return arquivo.stat().st_mtime
    except OSError:
        return 0.0


def situacao(texto: str) -> str:
    """A primeira linha `Situação: ...` de um quadro ou de uma linha, como está escrita."""
    m = re.search(r"^\s*[*_]*situa[cç][aã]o[*_]*\s*:\s*(.+)$", texto, re.IGNORECASE | re.MULTILINE)
    return m.group(1).strip(" *_") if m else ""


def limpo(texto: str, tamanho: int = 160) -> str:
    """Sem crases, sem caminhos de brief e de linha, sem espaço sobrando; cortado numa frase curta."""
    texto = re.sub(r"(?:[\w.-]+/)*(?:briefs|linhas)/[\w.-]+\.md", "", texto)
    texto = re.sub(r"[;,]\s*\)", ")", re.sub(r"\s\(\s*[;,]?\s*\)", "", texto))  # o que sobra de um parêntese que só citava o arquivo
    texto = re.sub(r"\s+", " ", texto.replace("`", "").replace("**", "")).strip(" -—·:;,")
    if texto.startswith("(") and texto.endswith(")"):
        texto = texto[1:-1].strip()
    elif texto.count("(") > texto.count(")"):
        texto += ")"
    return texto if len(texto) <= tamanho else texto[: tamanho - 1].rstrip() + "…"


def primeira_frase(texto: str) -> str:
    texto = limpo(texto, 400)
    m = re.match(r"(.+?[.!?])(\s|$)", texto)
    return limpo(m.group(1) if m else texto)


# O território de cada Construtor (o "Sustenta:" de cada papel em 02-regras/fontes/papeis/): a coluna Território do quadro.
TERRITORIOS = {"estrutura da tela": "front", "experiência e aparência": "pixel", "aparência": "pixel", "formulários": "form", "leis do produto": "back", "servidor": "engine",
               "dados": "vault", "contratos, pulsos e provas": "shield"}


def papeis_de(texto: str) -> list[str]:
    """Os papéis do começo de um pedaço do quadro: `linhas/back-3.md`, `briefs/engine-1.md`, `vault-2 (...)`, `Inspetor`, um território
    (`Dados`) ou uma lista (`engine-2, form-1, pixel-1 (...)`). O que só aparece no meio do texto não conta (é citação, não dono)."""
    texto = texto.strip().strip("`*_ ")
    m = re.match(r"(?:[\w-]+/)?(?:linhas|briefs)/([a-z]+)-", texto)
    if m and m.group(1) in PAPEIS:
        return [m.group(1)]
    if texto.lower() in TERRITORIOS:
        return [TERRITORIOS[texto.lower()]]
    m = re.match(r"([A-Za-zÀ-ú]+(?:-\d+)?(?:\s*,\s*[A-Za-zÀ-ú]+(?:-\d+)?)*)(?=\s|\(|$)", texto)
    nomes = [re.sub(r"-\d+$", "", n.strip()).lower() for n in m.group(1).split(",")] if m else []
    return nomes if nomes and all(n in PAPEIS for n in nomes) else []


def papel_de(texto: str) -> str:
    achados = papeis_de(texto)
    return achados[0] if len(achados) == 1 else ""


def nome_da_camada(nome: str) -> str:
    m = re.fullmatch(r"camadas?-(\d+)(?:-(\d+))?(?:-r([1-9][0-9]*))?", nome)
    if m:
        primeira, ultima, reaberta = int(m.group(1)), int(m.group(2) or m.group(1)), m.group(3)
        if primeira == ultima:
            texto = f"Camada {primeira} · {NOMES_DAS_CAMADAS.get(primeira, '')}".rstrip(" ·")
        else:
            texto = f"Camadas {primeira} a {ultima}"
        return texto + (f" · reaberta {reaberta}x" if reaberta else "")
    m = re.fullmatch(r"pedido-(\d+)", nome)
    return f"Pedido {m.group(1)}" if m else nome


def pastas_de_quadro(raiz: Path) -> list[Path]:
    pasta = raiz / ".delta-11" / "quadro"
    if not comum(pasta, pasta=True):
        return []
    return [p for p in sorted(pasta.iterdir()) if comum(p, pasta=True) and comum(p / "quadro.md", opcional=True)
            and comum(p / "abertura.md", opcional=True)]


def quadros_abertos(raiz: Path, reg) -> list[Path]:
    return [p for p in pastas_de_quadro(raiz) if reg.quadro_aberto(raiz, p.name)]


def mexido_em(pasta: Path) -> float:
    return max([mudou_em(pasta / "quadro.md"), mudou_em(pasta / "abertura.md"), *(mudou_em(l) for l in arquivos_md(pasta / "linhas"))])


QUADRO_DE_EQUIPE = re.compile(r"funcionalidade-[a-z0-9]+(?:-[a-z0-9]+)*")


def nome_da_equipe(pasta: Path) -> str:
    """`funcionalidade-lembrete-do-horario` -> "lembrete do horario" (a pasta é sem acento, 02-regras/modelos/equipes-por-funcionalidade.md)."""
    return pasta.name[len("funcionalidade-"):].replace("-", " ")


def palavras_do_dono(texto: str) -> str:
    """O nome cru da pasta de uma equipe (`funcionalidade-agenda`) vira "equipe agenda" no que o dono lê."""
    return re.sub(r"\bfuncionalidade-([a-z0-9]+(?:-[a-z0-9]+)*)", lambda m: "equipe " + m.group(1).replace("-", " "), texto or "", flags=re.IGNORECASE)


def grupo_da_camada(raiz: Path, pasta: Path, reg) -> list[Path]:
    """Os quadros das equipes que andam junto com `pasta`: só quando ela alcança a Camada 5 (`reg.alcanca_a_quinta`). Na primeira passagem
    entram as equipes abertas e as fechadas (as fechadas contam como feitas); numa reaberta (`-rN`), só as abertas."""
    if not reg.alcanca_a_quinta(pasta.name):
        return []
    equipes = [p for p in pastas_de_quadro(raiz) if QUADRO_DE_EQUIPE.fullmatch(p.name)]
    if re.search(r"-r[1-9][0-9]*$", pasta.name):
        equipes = [p for p in equipes if reg.quadro_aberto(raiz, p.name)]
    return equipes


def camada_aberta(raiz: Path, reg) -> Path | None:
    """Onde o time está. Com uma reabertura aberta e sem selo, é ela (a da camada mais baixa), mesmo que outro quadro receba escrita
    depois: o recado atrasado de um agente de cima não muda o lugar do trabalho. Sem reabertura, o quadro aberto que o time mexeu por
    último (um quadro velho, que ficou sem selar, não passa na frente). Um quadro de equipe (`funcionalidade-*`) nunca é o lugar: ele anda
    com a camada que alcança a 5, e o "mexido por último" dela é o maior entre ela e as equipes abertas dela."""
    abertos = quadros_abertos(raiz, reg)
    reabertas = [(camada, pasta) for camada, (reabertura, pasta) in pasta_mais_nova_de_cada_camada(raiz).items()
                 if reabertura and pasta in abertos and not SELADO.search(ler(pasta / "selo.md"))]
    if reabertas:
        return min(reabertas)[1]
    equipes_abertas = [p for p in abertos if QUADRO_DE_EQUIPE.fullmatch(p.name)]
    lugares = [p for p in abertos if not QUADRO_DE_EQUIPE.fullmatch(p.name)]

    def ultimo_passo(pasta: Path) -> float:
        return max([mexido_em(pasta), *(mexido_em(e) for e in equipes_abertas if reg.alcanca_a_quinta(pasta.name))])
    return max(lugares, key=ultimo_passo) if lugares else None


def tabela_de_briefs(texto: str, outra_coluna: str = "situa") -> list[dict]:
    """Tabela do quadro (Brief e Situação) ou do plano (Brief e Onda), pelo nome da coluna em minúsculas."""
    linhas, cabeca = texto.splitlines(), None
    achadas = []
    for linha in linhas:
        if not linha.lstrip().startswith("|"):
            if cabeca and achadas:
                break
            cabeca = None
            continue
        campos = [c.strip() for c in re.split(r"(?<!\\)\|", linha.strip().strip("|"))]
        if cabeca is None:
            nomes = [c.lower() for c in campos]
            if any(n.startswith("brief") for n in nomes) and any(n.startswith(outra_coluna) for n in nomes):
                cabeca = nomes
            continue
        if all(re.fullmatch(r":?-{3,}:?", c) for c in campos if c):
            continue
        achadas.append({nome: (campos[i] if i < len(campos) else "") for i, nome in enumerate(cabeca)})
    return achadas


def coluna(linha: dict, comeco: str) -> str:
    return next((v for k, v in linha.items() if k.startswith(comeco)), "")


def hora(texto: str, referencia: float) -> str | None:
    """"2026-11-29 14:23" ou "14:23" (do dia da referência) em ISO com fuso; sem hora, nada."""
    m = re.search(r"(\d{4}-\d{2}-\d{2})?\s*(\d{1,2}):(\d{2})", texto or "")
    if not m:
        return None
    try:
        dia = datetime.date.fromisoformat(m.group(1)) if m.group(1) else datetime.date.fromtimestamp(referencia or time.time())
        return datetime.datetime(dia.year, dia.month, dia.day, int(m.group(2)), int(m.group(3))).astimezone().isoformat(timespec="seconds")
    except (ValueError, OverflowError, OSError):
        return None


def resumo_do_brief(pasta: Path, nome: str, proteger=str) -> str:
    """A primeira frase do brief: o título dele sem o "Brief <nome> — <camada>" do começo."""
    if not comum(pasta / "briefs", pasta=True):
        return ""
    titulo = next((l.lstrip("# ").strip() for l in ler(pasta / "briefs" / nome).splitlines() if l.startswith("#")), "")
    titulo = proteger(titulo)
    titulo = re.sub(r"^brief\s+\S+\s*[—–-]\s*\S+\s*", "", titulo, flags=re.IGNORECASE)
    return primeira_frase(titulo)


def estado_da_tarefa(da_tabela: str, da_linha: str, acabou: str, linha_viva: bool, tem_linha: bool, sem_sinal: bool = False) -> str:
    if sem_sinal:  # a linha diz trabalhando, mas não muda há mais de `travado_max`: travou ou caiu (08/12: aparecia "fazendo" para sempre)
        return "bloqueado"
    if linha_viva:
        return "fazendo"
    for texto in (da_linha, da_tabela):
        if BLOQUEIO.match(texto or ""):
            return "bloqueado"
    if DEVOLVIDO.match(da_linha) or DEVOLVIDO.match(da_tabela):
        return "a_fazer"  # Acabou encerra a tentativa devolvida. O trabalho ainda espera correção.
    if (tem_linha and FINAL.match(da_linha or "")) or FINAL.match(da_tabela or "") or acabou.strip():
        return "concluido"
    if TRABALHO.match(da_tabela or "") and not tem_linha:
        return "fazendo"
    if ESPERA.match(da_tabela or "") and (not tem_linha or not da_linha or ESPERA.match(da_linha)):  # 08/12: a linha que existe e espera também
        return "a_fazer"
    return ""  # pausado, substituído, sem situação: não dá para saber com segurança; fica de fora


def travado_max_segundos() -> float:
    """`travado_max` (valores.md, pelo mapa da trava ao lado deste programa)."""
    try:
        return float(json.loads(ler(AQUI / "lugares.json") or "{}").get("travado_max_minutos", 90)) * 60
    except ValueError:
        return 90 * 60


def sem_sinal(arquivo: Path | None, viva: bool, agora: float | None = None, reg=None, raiz: Path | None = None) -> bool:
    """Uma linha que diz trabalhando e não muda há mais de `travado_max`: o agente travou ou caiu, e ninguém escreve na linha de outro.
    A conta é a do vigia (`travados`, em registro_de_cronos.py): o tempo com o Mac acordado (o sono não conta) e a esteira rodando pelo
    papel da linha é sinal dele. 12/12: o painel contava pela hora de relógio e, depois de uma noite de sono, dizia "caiu" do que o vigia
    dava por vivo."""
    if not (viva and arquivo):
        return False
    if reg is None:
        import registro_de_cronos as reg
    raiz = raiz or arquivo.parents[4]  # .delta-11/quadro/<quadro>/linhas/<linha>.md
    if reg.acordado_desde(mudou_em(arquivo), agora) <= travado_max_segundos():
        return False
    return not reg.roda_por_ela(arquivo, reg.esteiras_rodando(raiz))


def linhas_vivas(pasta: Path, reg) -> set[str]:
    """As linhas "trabalhando" que valem: depois da conclusão da última vez do quadro e, do CRONOS, só a mais nova (a outra ficou velha)."""
    linhas = pasta / "linhas"
    if not comum(linhas, pasta=True):
        return set()
    conclusao = reg.conclusao_do_quadro(pasta) if all(comum(a) for a in linhas.glob("cronos-*.md")) else 0
    vivas = {l.name for l in arquivos_md(linhas) if reg.trabalhando_na_linha(l) and mudou_em(l) > conclusao}
    cronos = sorted((n for n in vivas if re.fullmatch(r"cronos-\d+\.md", n)), key=lambda n: int(re.findall(r"\d+", n)[0]))
    return vivas - set(cronos[:-1])


def devolvida_ao_autor(pedido: Path, versao: str, arquivos: list[str], devolucoes: list[tuple[float, str]]) -> bool:
    """Como na esteira, só a nova devolução de um arquivo do pedido tira da fila a versão que aguarda revisão."""
    quando = []
    for hora, texto in devolucoes:
        citados = []
        for arquivo in sorted(arquivos, key=len, reverse=True):  # arquivos_devolvidos da esteira: nome inteiro, com ou sem motivo
            if re.search(r"(?:^|[\s,;(*_`])" + re.escape(arquivo) + r"`?(?=$|[\s,;:.)(*_`—–-])", texto):
                if not any(arquivo in maior for maior in citados):
                    citados.append(arquivo)
                    quando.append(hora)
    if not quando:
        return False
    # Ao receber uma correção, a esteira guarda a contagem antiga. Ela continua na linha do Inspetor.
    try:
        entrega = json.loads(ler(pedido.with_suffix(".entrega.json")) or "{}")
    except ValueError:
        entrega = {}
    if isinstance(entrega, dict) and entrega.get("versao") == versao and isinstance(entrega.get("devolucoes"), int):
        return len(quando) > entrega["devolucoes"]
    return max(quando) >= mudou_em(pedido)  # pedido sem a contagem guardada


def revisoes_pendentes(raiz: Path, pasta: Path, do_grupo: list[Path] | None = None) -> list[dict]:
    """Os pedidos de revisão da esteira para esta camada, sobre a base de agora (o HEAD), que nenhum Inspetor dela aprovou nem devolveu."""
    pedidos = raiz / ".delta-11" / "esteira" / "revisao"
    cabeca = commit_de_agora(raiz)
    if not cabeca or not comum(pedidos.parent, pasta=True) or not comum(pedidos, pasta=True):
        return []
    # Só a decisão na linha do Inspetor. O comentário sobre a versão não é a aprovação.
    aprovadas, devolucoes = set(), []
    for quadro in do_grupo or [pasta]:
        for ficha in arquivos_md(quadro / "linhas", "inspetor-*.md"):
            if not re.fullmatch(r"inspetor-\d+\.md", ficha.name):
                continue
            for linha in ler(ficha).splitlines():
                aprovou = re.match(r"^\W*versão aprovada\s*:(.*)$", linha.strip(), re.I)
                if aprovou:
                    aprovadas.add((quadro.name, aprovou[1].strip().strip("`")))
                devolveu = re.match(r"^\W*devolver para corre[cç][aã]o[\s*_]*:(.*)$", linha.strip(), re.I)
                if devolveu:
                    devolucoes.append((quadro.name, mudou_em(ficha), devolveu[1].strip()))
    achados = []
    for pedido in sorted(arquivos_md(pedidos), key=mudou_em):
        texto = ler(pedido)
        versao = re.search(r"^Versão:\s*(\S+)", texto, re.MULTILINE)
        camadas = re.search(r"^Camada:\s*(.+)$", texto, re.MULTILINE)
        autor = re.search(r"^Autor:\s*(.+)$", texto, re.MULTILINE)
        if not (versao and camadas and autor):
            continue
        citadas = {c.strip() for c in camadas.group(1).split(",")}
        if pasta.name not in citadas or not versao[1].startswith(cabeca + "/"):
            continue
        if any((q, versao[1]) in aprovadas for q in citadas):
            continue
        arquivos = re.findall(r"^- (.+)$", texto.partition("\nDevoluções de pé")[0], re.MULTILINE)
        if devolvida_ao_autor(pedido, versao[1], arquivos, [(hora, t) for q, hora, t in devolucoes if q in citadas]):
            continue
        for nome in [a.strip() for a in autor.group(1).split(",") if a.strip()]:
            achados.append({"id": pedido.stem, "desc": f"Revisão do código: {len(arquivos)} arquivo(s)", "por": nome.upper(), "revisor": "INSPETOR",
                            "resumo_humano": f"Entrega pronta, esperando o Inspetor revisar ({len(arquivos)} arquivo(s))"})
    return achados


def commit_de_agora(raiz: Path) -> str:
    """O HEAD do git do produto, lido do disco (sem rodar o git): a ponta do ramo, solta ou no `packed-refs`."""
    git = raiz / ".git"
    if not comum(git, pasta=True):
        return ""
    cabeca = ler(git / "HEAD").strip()
    if not cabeca.startswith("ref:"):
        return cabeca if re.fullmatch(r"[0-9a-f]{40}", cabeca) else ""
    ramo = cabeca[4:].strip()
    if not ramo.startswith("refs/") or ".." in ramo or "\\" in ramo or ":" in ramo:
        return ""
    pasta = git
    for parte in ramo.split("/")[:-1]:
        pasta /= parte
        if not comum(pasta, pasta=True, opcional=True):
            return ""
    solto = ler(git / ramo).strip()
    if solto:
        return solto
    for linha in ler(git / "packed-refs").splitlines():
        if linha.endswith(" " + ramo):
            return linha.split()[0]
    return ""


def tarefas(raiz: Path, pasta: Path, reg, ultimo_passo: float | None = None, do_grupo: list[Path] | None = None, quadro=None) -> dict:
    """As colunas do painel (a_fazer por papel, fazendo, revisao, concluido, bloqueado) a partir do quadro e das linhas da camada.
    `ultimo_passo`: o passo mais recente do grupo da Camada 5 (o quadro dela e os das equipes), o começo do CRONOS que conduz a camada."""
    a_fazer: dict[str, list] = {p.upper(): [] for p in PAPEIS}
    colunas: dict[str, list] = {"fazendo": [], "revisao": [], "concluido": [], "bloqueado": []}
    texto = ler(pasta / "quadro.md")
    referencia = mudou_em(pasta / "quadro.md")
    proteger = quadro.proteger if quadro else str
    if quadro and pasta in (do_grupo or [pasta]):
        titulo = nome_da_equipe(pasta) if QUADRO_DE_EQUIPE.fullmatch(pasta.name) else nome_da_camada(pasta.name)
        plano = tabela_de_briefs(ler(pasta / "plano-de-tarefas.md"), "onda")
        quadro.abrir(pasta.name, titulo, situacao(texto), plano)
    vivas = linhas_vivas(pasta, reg)
    citadas: set[str] = set()
    ultima_que_cita: dict[str, int] = {}
    ultima_tentativa: dict[str, int] = {}
    entregues_a_outro: set[str] = set()
    tabela = tabela_de_briefs(texto)

    def linha_citada(quem: str):
        nome = re.fullmatch(r"([a-z]+)[ -](\d+)(?:\.md)?", quem.strip(" `*_"), re.I)
        if nome:
            quem = f"linhas/{nome[1].lower()}-{nome[2]}.md"
        return re.search(r"((?:[\w-]+/)?linhas/([a-z]+-\d+)\.md)", quem)

    for i, linha in enumerate(tabela):
        m = linha_citada(coluna(linha, "quem"))
        if m:
            ultima_que_cita[m.group(1)] = i
        nome = re.search(r"briefs/([\w.-]+\.md)", coluna(linha, "brief"))
        if nome:
            ultima_tentativa[nome[1]] = i
    for i, linha in enumerate(tabela):
        brief, quem, acabou = coluna(linha, "brief"), coluna(linha, "quem"), coluna(linha, "acabou")
        da_tabela = coluna(linha, "situa")
        m = linha_citada(quem)
        arquivo_da_linha = None
        if m:
            arquivo_da_linha = (pasta.parent / m.group(1)) if "/" in m.group(1).split("linhas/")[0] else (pasta / m.group(1))
        tem_linha = bool(arquivo_da_linha and arquivo_da_linha.parent.parent in (do_grupo or [pasta])
                         and comum(arquivo_da_linha.parent, pasta=True) and comum(arquivo_da_linha) and ultima_que_cita.get(m.group(1)) == i)
        if arquivo_da_linha and arquivo_da_linha.parent.parent == pasta:
            citadas.add(arquivo_da_linha.name)
        nome_do_brief = re.search(r"briefs/([\w.-]+\.md)", brief)
        if nome_do_brief and ultima_tentativa[nome_do_brief[1]] != i:
            if quadro and m and DEVOLVIDO.match(da_tabela):
                quadro.devolucao(pasta, nome_do_brief[1][:-3], m[2], hora(acabou, referencia))
            continue  # a linha da tentativa antiga já foi contada como citada, mas só vale a tentativa atual do brief
        if nome_do_brief and m and m[2] + ".md" != nome_do_brief[1]:
            entregues_a_outro.add(nome_do_brief[1])
        varios = papeis_de(brief) if not m else []
        papel = papel_de(quem) or papel_de(brief) or papel_de(coluna(linha, "territ")) or (varios[0] if len(varios) > 1 else "")
        if not papel:
            continue  # sem saber de quem é a tarefa, ela fica de fora
        registro = ler(arquivo_da_linha) if tem_linha else ""
        da_linha = situacao(registro)
        viva = tem_linha and arquivo_da_linha.parent.parent == pasta and arquivo_da_linha.name in vivas
        calado = sem_sinal(arquivo_da_linha, viva, reg=reg, raiz=raiz) and papel_de(quem) != "cronos"
        if calado and reg.substituida(arquivo_da_linha):
            continue  # o CRONOS já pôs outro no lugar: a tarefa aparece pela linha nova
        estado = estado_da_tarefa(da_tabela, da_linha, acabou, viva, tem_linha, calado)
        if calado:
            da_linha = f"sem mudar a linha desde {datetime.datetime.fromtimestamp(mudou_em(arquivo_da_linha)):%d/%m %H:%M}: travou ou caiu; o CRONOS põe outro no lugar"
        if not estado:
            continue
        resumo = (resumo_do_brief(pasta, nome_do_brief[1], proteger) if nome_do_brief else "") or primeira_frase(proteger(brief)) or primeira_frase(proteger(da_tabela))
        ident = (nome_do_brief.group(1)[:-3] if nome_do_brief else "") or (m.group(2) if m else "") or f"linha-{i + 1}"
        tarefa = {"id": ident, "desc": limpo(proteger(brief), 240), "resumo_humano": resumo}
        comecou = hora(coluna(linha, "começ") or coluna(linha, "comec"), referencia)
        motivo = da_linha if calado or BLOQUEIO.match(da_linha) or DEVOLVIDO.match(da_linha) else da_tabela or da_linha
        if quadro:
            quadro.anotar(pasta, ident, nome_do_brief[1] if nome_do_brief else "", registro, mudou_em(arquivo_da_linha) if tem_linha else 0,
                          ordem=i, tabela=linha, comecou=comecou, acabou=hora(acabou, referencia), motivo=motivo, agente=m[2] if m else "")
        if estado == "fazendo":
            inicio = comecou or iso(mudou_em(arquivo_da_linha) if tem_linha else referencia)
            colunas["fazendo"].append({**tarefa, "agente": papel.upper(), "inicio": inicio, "linha": arquivo_da_linha.relative_to(raiz).as_posix() if tem_linha else ""})
        elif estado == "concluido":
            quando = hora(acabou, referencia) or iso(mudou_em(arquivo_da_linha) if tem_linha else referencia)
            colunas["concluido"].append({**tarefa, "por": papel.upper(), "data": quando})
        elif estado == "bloqueado":
            colunas["bloqueado"].append({**tarefa, "agente": papel.upper(), "motivo": limpo(proteger(motivo)), "precisa": "CRONOS" if calado else "ATLAS", "caiu": calado})
        else:
            for um in (varios if len(varios) > 1 else [papel]):  # uma linha do quadro para vários papéis: um "a fazer" para cada um
                a_fazer[um.upper()].append(tarefa)
    sem_tabela = {a.name: a for a in sorted(arquivos_md(pasta / "briefs")) if f"briefs/{a.name}" not in texto}
    for arquivo in sorted(arquivos_md(pasta / "linhas")):  # as linhas que a tabela não cita: quem trabalha agora e o que já acabou
        papel = reg.papel_da_linha(arquivo)
        if arquivo.name in citadas or papel not in PAPEIS:
            continue
        registro = ler(arquivo)
        da_linha = situacao(registro)
        calado = papel != "cronos" and sem_sinal(arquivo, arquivo.name in vivas, reg=reg, raiz=raiz)
        if calado and reg.substituida(arquivo):
            continue
        estado = estado_da_tarefa("", da_linha, "", arquivo.name in vivas, True, calado)
        if calado:
            da_linha = f"sem mudar a linha desde {datetime.datetime.fromtimestamp(mudou_em(arquivo)):%d/%m %H:%M}: travou ou caiu; o CRONOS põe outro no lugar"
        if estado not in ("fazendo", "concluido", "bloqueado"):
            continue
        if arquivo.name in entregues_a_outro and estado == "concluido":
            continue  # o CRONOS trocou o agente na própria linha da tabela, deixando a linha encerrada do anterior
        # Um registro avulso ainda vivo não pode sobrescrever a tarefa de outro agente com o mesmo identificador.
        ident = "registro-" + arquivo.stem if arquivo.name in ultima_tentativa else arquivo.stem
        brief = sem_tabela.pop(arquivo.name, None)
        if quadro:
            quadro.anotar(pasta, ident, brief.name if brief else "", registro, mudou_em(arquivo), motivo=da_linha, agente=arquivo.stem)
        da_linha = proteger(da_linha)
        fiz = re.search(r"^\W*o que fiz[ \t]*:[ \t]*(.+)$", registro, re.IGNORECASE | re.MULTILINE)
        resumo = primeira_frase(proteger(fiz.group(1))) if fiz else f"{arquivo.stem}: {primeira_frase(da_linha)}".rstrip(": ")
        if papel == "cronos":
            resumo = f"Conduz a {pasta.name}: {primeira_frase(da_linha)}"
        tarefa = {"id": ident, "desc": limpo(da_linha, 240), "resumo_humano": resumo}
        if estado == "fazendo":  # o CRONOS conduz a camada inteira: o começo dele é o último passo do time (o quadro ou uma linha que mudou)
            inicio = max(mexido_em(pasta), ultimo_passo or 0) if papel == "cronos" else mudou_em(arquivo)
            colunas["fazendo"].append({**tarefa, "agente": papel.upper(), "inicio": iso(inicio), "linha": arquivo.relative_to(raiz).as_posix()})
        elif estado == "bloqueado":
            colunas["bloqueado"].append({**tarefa, "agente": papel.upper(), "motivo": limpo(da_linha), "precisa": "CRONOS" if calado else "ATLAS", "caiu": calado})
        else:
            colunas["concluido"].append({**tarefa, "por": papel.upper(), "data": iso(mudou_em(arquivo))})
    for brief in sem_tabela.values():  # brief escrito que nenhuma linha da tabela cita: ainda sem agente
        papel = papel_de(f"briefs/{brief.name}")
        if papel:
            if quadro:
                quadro.anotar(pasta, brief.stem, brief.name, "", 0)
            a_fazer[papel.upper()].append({"id": brief.stem, "desc": f"briefs/{brief.name}", "resumo_humano": resumo_do_brief(pasta, brief.name, proteger) or brief.stem})
    colunas["revisao"] = revisoes_pendentes(raiz, pasta, do_grupo)
    return {"a_fazer": a_fazer, **colunas}


def vista_do_grupo(raiz: Path, pasta: Path, equipes: list[Path], reg, quadro=None) -> dict:
    """As colunas da camada e as das equipes dela numa vista só. Cada cartão de equipe leva `equipe` (o nome sem o prefixo) e um `id` com o
    nome do quadro na frente (dois `back-1` de equipes diferentes são dois cartões). De equipe fechada só vale o que acabou. Uma linha citada
    em dois quadros vira um cartão só: o do quadro dono do arquivo. O nome cru da pasta de uma equipe vira "equipe x" no que o dono lê."""
    abertos = [pasta, *(e for e in equipes if reg.quadro_aberto(raiz, e.name))]
    ultimo_passo = max(mexido_em(p) for p in abertos)
    vista = tarefas(raiz, pasta, reg, ultimo_passo, abertos, quadro)
    for equipe in equipes:
        dela = tarefas(raiz, equipe, reg, do_grupo=abertos, quadro=quadro)
        aberta = equipe in abertos
        nome = nome_da_equipe(equipe)

        def marcar(cartao: dict) -> dict:
            return {**cartao, "id": f"{equipe.name}/{cartao.get('id')}", "equipe": nome}
        if aberta:
            for papel, lista in dela["a_fazer"].items():
                vista["a_fazer"].setdefault(papel, []).extend(marcar(c) for c in lista)
            for coluna_do_painel in ("fazendo", "revisao", "bloqueado"):
                vista[coluna_do_painel].extend(marcar(c) for c in dela[coluna_do_painel])
        vista["concluido"].extend(marcar(c) for c in dela["concluido"])
    def quadro_do_cartao(cartao: dict) -> str:
        primeiro = str(cartao.get("id") or "").split("/", 1)[0]
        return primeiro if cartao.get("equipe") else pasta.name

    def dono_da_linha(linha: str) -> str:  # .delta-11/quadro/<quadro>/linhas/<linha>.md
        partes = linha.split("/")
        return partes[2] if len(partes) > 3 else ""
    for coluna_do_painel in ("fazendo", "revisao"):
        unicos: list[dict] = []
        por_chave: dict[tuple, int] = {}
        for cartao in vista[coluna_do_painel]:
            linha = cartao.get("linha") or ""
            chave = ("linha", linha) if linha else ("revisao", cartao.get("id", "").rsplit("/", 1)[-1], cartao.get("por")) if coluna_do_painel == "revisao" else None
            if chave is None or chave not in por_chave:
                if chave is not None:
                    por_chave[chave] = len(unicos)
                unicos.append(cartao)
            elif linha and quadro_do_cartao(cartao) == dono_da_linha(linha):
                unicos[por_chave[chave]] = cartao  # vale o cartão do quadro dono do arquivo da linha
        vista[coluna_do_painel] = unicos
    if equipes:
        for coluna_do_painel, lista in vista.items():
            cartoes = [c for l in lista.values() for c in l] if isinstance(lista, dict) else lista
            for cartao in cartoes:
                for campo in ("desc", "resumo_humano", "motivo"):
                    if isinstance(cartao.get(campo), str):
                        cartao[campo] = palavras_do_dono(cartao[campo])
    return vista


def sinais(raiz: Path, reg, fazendo: list[dict]) -> dict:
    """O último sinal de cada agente que trabalha agora: a linha dele, a conversa dele no Claude Code (quando o motor a acha)
    e, do CRONOS, o registro do motor. O ATLAS: a conversa principal."""
    agentes: dict[str, dict] = {}

    def anotar(papel: str, quando: float, ferramenta: str) -> None:
        if quando and quando > agentes.get(papel, {}).get("_quando", 0):
            agentes[papel] = {"_quando": quando, "ultimo_sinal": iso(quando), "ferramenta": ferramenta}

    ativos = {t["agente"] for t in fazendo}
    for t in fazendo:
        if t.get("linha"):
            anotar(t["agente"], mudou_em(raiz / t["linha"]), f"linha {Path(t['linha']).stem}")
    try:
        import medidas
        conversas = medidas.pasta_das_conversas(raiz)
    except Exception:
        conversas = None
    if conversas:
        principais = list(conversas.glob("*.jsonl"))
        if principais:
            anotar("ATLAS", max(mudou_em(c) for c in principais), "conversa com você")
        for meta in conversas.glob("*/subagents/*.meta.json"):
            try:
                papel = str(json.loads(meta.read_text(encoding="utf-8")).get("agentType") or "").upper()
            except (OSError, ValueError):
                continue
            if papel in ativos:
                anotar(papel, mudou_em(meta.with_name(meta.name[: -len(".meta.json")] + ".jsonl")), "conversa do agente")
    for r in reg.registros():
        if r.get("trabalhando") and reg.conversa_roda(r):
            quando = max(float(r.get("ultimo_sinal") or 0), float(r.get("mudou") or 0), mudou_em(Path(r.get("conversa_do_agente") or "")))
            anotar("CRONOS", quando, f"conduz {r.get('quadro') or '?'}")
    return {"atualizado_em": iso(time.time()), "agentes": {p: {k: v for k, v in d.items() if not k.startswith("_")} for p, d in agentes.items()}}


def alertas(achados: dict[str, str], agora: float, reg=None) -> list[dict]:
    """Os fatos do vigia de fora (pela chave dele: queda, travado, parado, dono) no formato que o painel entende. O silêncio de um travado
    se conta com o Mac acordado, como o vigia o contou (uma noite de sono não é silêncio do agente)."""
    if reg is None:
        import registro_de_cronos as reg
    lista = []
    for chave, frase in achados.items():
        tipo, _, resto = chave.partition(":")
        if tipo == "queda":
            motivo = ("a conversa do time fechou" if "fechou" in frase else "caiu no erro da API" if "erro da API" in frase
                      else "foi parado" if "foi parado" in frase else "ficou sem dar sinal")
            lista.append({"tipo": "morte", "agente": "CRONOS", "motivo": motivo, "quando": iso(agora), "mensagem": frase})
        elif tipo == "travado":
            linha = resto.rsplit(":", 1)[0]
            papel = re.sub(r"-\d+\.md$", "", linha.rsplit("/", 1)[-1]).upper()
            try:
                carimbo = float(resto.rsplit(":", 1)[1])
            except (IndexError, ValueError):
                carimbo = agora
            alerta = {"tipo": "travado", "agente": papel, "silencio_min": int(max(0, reg.acordado_desde(carimbo, agora)) / 60), "mensagem": frase}
            quadro = linha.partition("/")[0]
            if QUADRO_DE_EQUIPE.fullmatch(quadro):
                alerta["equipe"] = nome_da_equipe(Path(quadro))
            lista.append(alerta)
        elif tipo == "parado":
            m = re.search(r":\s*([a-z]+)-\d+\.md", frase)
            lista.append({"tipo": "orfa", "agente": m.group(1).upper() if m else "", "mensagem": frase})
        else:
            lista.append({"tipo": "dono", "agente": "ATLAS", "mensagem": frase.rstrip(".")})
    return lista


def gravar_js(arquivo: Path, variavel: str, dado) -> None:
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    # Criação exclusiva na pasta do painel. Até um atalho no nome do arquivo antigo será substituído, nunca seguido.
    provisorio = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=arquivo.parent, prefix=f".{arquivo.name}.", suffix=".tmp", delete=False)
    try:
        with provisorio:
            provisorio.write("// Gravado pelo motor do Delta-11 (ganchos/painel.py). Não editar: a próxima rodada do vigia o refaz.\n")
            provisorio.write(f"window.{variavel} = {json.dumps(dado, ensure_ascii=False, indent=1)};\n")
        os.replace(provisorio.name, arquivo)
    except BaseException:
        Path(provisorio.name).unlink(missing_ok=True)
        raise


NOME_CURTO_MAXIMO = 48


def projeto(raiz: Path, proteger=str) -> str:
    """O nome no topo do painel. Primeiro, o nome curto que o ATLAS escreve em `.delta-11/nome-do-produto.txt` (primeira linha); sem ele, o
    título da Luz cortado antes do primeiro " — ", ":", " (" ou " - " e com no máximo 48 letras; sem Luz, o nome da pasta. Assim, mudar a Luz
    (que reabre a Camada 1) nunca é o preço de trocar o nome do topo."""
    escrito = next((l.strip(" `*_#\t") for l in ler(raiz / ".delta-11" / "nome-do-produto.txt").splitlines() if l.strip(" `*_#\t")), "")
    if escrito:
        return limpo(proteger(escrito), 80)
    titulo = next((l.lstrip("# ").strip() for l in ler(raiz / ".delta-11" / "luz.md").splitlines() if l.startswith("# ")), "")
    titulo = proteger(titulo)
    titulo = re.sub(r"^luz( do produto)?\s*[:—–-]\s*", "", titulo, flags=re.IGNORECASE)
    titulo = re.split(r" [—–-] |:| \(", titulo, maxsplit=1)[0].strip(" -—–·,;")
    if len(titulo) > NOME_CURTO_MAXIMO:
        corte = titulo[: NOME_CURTO_MAXIMO - 1]
        if titulo[NOME_CURTO_MAXIMO - 1] != " " and " " in corte:
            corte = corte.rsplit(" ", 1)[0]
        titulo = corte.rstrip(" ,;:-—–") + "…"
    return titulo or proteger(raiz.name)


def resumo_das_medidas(medidas: dict) -> dict:
    """O que o painel mostra das medidas que o vigia de fora já fez (medidas.medir): o gasto total e por papel, a carga ao nascer e o peso.
    A conta é a do medidas.py; aqui só se escolhe o que mostrar, nada se recalcula."""
    gasto = medidas.get("gasto") or {}
    resumo: dict = {"medido_em": iso(time.time()), "programa": medidas.get("programa") or "", "peso": medidas.get("peso") or {}}
    if gasto.get("informado"):
        papeis = sorted(gasto["por_papel"].items(), key=lambda par: -par[1]["gasto"])
        resumo["gasto"] = {"informado": True, "total": gasto["gasto_total"], "partidas": gasto["partidas"],
                           "por_papel": [{"papel": papel, "vezes": v["vezes"], "gasto": v["gasto"], "sem_preco": bool(v.get("sem_preco")),
                                          "maior_carga_ao_nascer": v["maior_carga_ao_nascer"]} for papel, v in papeis]}
    else:
        resumo["gasto"] = {"informado": False, "motivo": gasto.get("motivo") or "ainda não medido"}
    return resumo


CAMADA = re.compile(r"camadas?-(\d+)(?:-(\d+))?(?:-r([1-9][0-9]*))?")
SELADO = re.compile(r"\bSELADO\b|^\s*[*_]*(?i:decis[aã]o)[*_]*\s*:\s*[*_ ]*(?i:selad[oa])\b", re.MULTILINE)


def pasta_mais_nova_de_cada_camada(raiz: Path) -> dict[int, tuple[int, Path]]:
    """De cada camada com quadro, o número da reabertura mais nova (0: a original) e a pasta dela."""
    mais_nova: dict[int, tuple[int, Path]] = {}
    # no empate de reabertura, a pasta de uma camada só vale mais que a antiga que junta camadas: por isso essas vêm primeiro
    juntas_primeiro = lambda p: (not re.match(r"camadas?-\d+-\d+-r", p.name), p.name)
    for pasta in sorted(pastas_de_quadro(raiz), key=juntas_primeiro):
        m = CAMADA.fullmatch(pasta.name)
        if not m or int(m[1]) not in NOMES_DAS_CAMADAS or (m[2] and int(m[2]) not in NOMES_DAS_CAMADAS):
            continue
        reabertura = int(m.group(3) or 0)
        for camada in range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1):
            if camada not in mais_nova or reabertura >= mais_nova[camada][0]:
                mais_nova[camada] = (reabertura, pasta)
    return mais_nova


def camadas_seladas(raiz: Path) -> list[int]:
    """As camadas seladas agora. De cada camada vale a pasta mais nova (a reabertura de número maior): selada se o `selo.md` dela diz
    SELADO. Uma reabertura ainda aberta tira o selo das camadas de cima dela, porque o time vai conferi-las de novo."""
    mais_nova = pasta_mais_nova_de_cada_camada(raiz)
    seladas = {camada for camada, (_, pasta) in mais_nova.items() if SELADO.search(ler(pasta / "selo.md"))}
    reabertas = [camada for camada, (reabertura, _) in mais_nova.items() if reabertura and camada not in seladas]
    if reabertas:
        seladas = {camada for camada in seladas if camada < min(reabertas)}
    return sorted(camada for camada in seladas if camada in NOMES_DAS_CAMADAS)


def pagina(raiz: Path) -> Path:
    return raiz / PASTA / PAGINA


def gravar(raiz: Path, achados: dict[str, str] | None = None, agora: float | None = None, medidas: dict | None = None) -> Path | None:
    """Refaz os arquivos do painel (só onde o painel está instalado). `achados` são os fatos do vigia de fora e `medidas`, as medidas
    que ele fez; sem eles (o aviso de abertura), o `monitor-data.js` e o `medidas-data.js` de antes ficam. Devolve a página do painel, ou nada sem ela."""
    if not comum(raiz / ".delta-11", pasta=True) or not comum(raiz / PASTA, pasta=True) or not comum(pagina(raiz)):
        return None
    import registro_de_cronos as reg
    from quadro_do_painel import Quadro
    agora = agora or time.time()
    pasta = camada_aberta(raiz, reg)
    camada = CAMADA.fullmatch(pasta.name) if pasta else None
    numero = int(camada[1]) if camada else 0
    if pasta and reg.alcanca_a_quinta(pasta.name):
        numero = 5
    quadro = Quadro(raiz, agora, numero)
    texto = ler(pasta / "quadro.md") if pasta else ""
    fala = situacao(texto)
    equipes = grupo_da_camada(raiz, pasta, reg) if pasta else []
    colunas = vista_do_grupo(raiz, pasta, equipes, reg, quadro) if pasta else {"a_fazer": {p.upper(): [] for p in PAPEIS}, "fazendo": [], "revisao": [], "concluido": [], "bloqueado": []}
    perguntas = [fala] if fala.lower().startswith("esperando o dono") else []
    for equipe in equipes:  # a pergunta ao dono de cada equipe aberta também aparece, com o nome dela
        dela = situacao(ler(equipe / "quadro.md"))
        if dela.lower().startswith("esperando o dono") and reg.quadro_aberto(raiz, equipe.name):
            perguntas.append(f"equipe {nome_da_equipe(equipe)}: {dela}")
    kanban = {
        "projeto": projeto(raiz, quadro.proteger),
        "fase_atual": nome_da_camada(pasta.name) if pasta else "Nenhuma camada aberta",
        "ultima_atualizacao": iso(agora),
        "agente_atualizador": "motor do Delta-11 (o vigia de fora)",
        "mensagem_cronos": {"texto": f"Situação: {fala}" if fala else "",
                            "timestamp": iso(max(mudou_em(p / "quadro.md") for p in [pasta, *equipes])) if pasta else None,
                            "precisa_comandante": palavras_do_dono(" · ".join(perguntas)) or None},
        **colunas,
    }
    if equipes:
        kanban["equipes"] = [nome_da_equipe(e) for e in equipes]
    destino = raiz / PASTA
    gravar_js(destino / "kanban-data.js", "KANBAN_DATA", quadro.proteger.dados(kanban))
    arquivo = destino / "quadro-data.js"
    dados = quadro.montar(kanban["projeto"], colunas, ler(arquivo))
    gravar_js(arquivo, "QUADRO_DADOS", dados)
    gravar_js(destino / "pulsos-data.js", "D11_PULSOS", quadro.proteger.dados(sinais(raiz, reg, colunas["fazendo"])))
    gravar_js(destino / "seladas-data.js", "D11_SELADAS", camadas_seladas(raiz))
    if achados is not None or not (destino / "monitor-data.js").is_file():
        gravar_js(destino / "monitor-data.js", "D11_MONITOR", {"verificado_em": iso(agora), "alertas": quadro.proteger.dados(alertas(achados or {}, agora, reg))})
    if medidas or not (destino / "medidas-data.js").is_file():  # medida que falhou não apaga a de antes; sem nenhuma, o painel diz que ainda não mediu
        gravar_js(destino / "medidas-data.js", "D11_MEDIDAS", quadro.proteger.dados(resumo_das_medidas(medidas or {})))
    return pagina(raiz)


def abrir_se_nao_abriu_ha_pouco(destino: Path | None, gaveta) -> bool:
    """Abre a página no máximo uma vez a cada 8 horas por produto, peça a conversa ou o vigia (como o v6): o sistema abre uma
    aba nova a cada pedido, e a aba já aberta se atualiza sozinha."""
    if time.time() - mudou_em(MARCA_DE_ABERTURA) < ABRIR_DE_NOVO_EM:
        return False
    abrir = getattr(gaveta, "abrir_a_pagina", None)
    if not destino or not destino.is_file() or not abrir or not abrir(destino):
        return False
    MARCA_DE_ABERTURA.parent.mkdir(parents=True, exist_ok=True)
    MARCA_DE_ABERTURA.write_text(iso(time.time()) or "", encoding="utf-8")
    return True


def abrir_na_conversa(raiz: Path, gaveta) -> bool:
    """O aviso de abertura abre o painel (uma vez a cada 8 horas). Nunca falha a conversa."""
    try:
        return not os.environ.get("DELTA11_SEM_VIGIA") and abrir_se_nao_abriu_ha_pouco(gravar(raiz), gaveta)
    except Exception:
        return False


if __name__ == "__main__":
    import sys
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema (o Windows escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(AQUI))
    if len(sys.argv) != 3:
        print("Uso: python3 -I -B .claude/hooks/delta-11/painel.py <programa> <pasta do produto>   (refaz os arquivos do painel)")
        sys.exit(2)
    import motor
    motor.PROGRAMA_DITO = sys.argv[1]
    feito = gravar(Path(sys.argv[2]))
    print(f"Painel refeito: {feito}" if feito else "Este produto não tem o painel instalado (.delta-11/painel/painel.html).")
