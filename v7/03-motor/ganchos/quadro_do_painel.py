"""A segunda leitura das tarefas do painel. A situação é decidida uma só vez, em painel.tarefas.
Só os mapas abertos recebem os textos inteiros. Nenhuma marcação de critério ou operação de edição.
"""
from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

import segredos
from defeitos_do_delta_11 import FORMATOS_A_MAIS
from painel import PAPEIS, arquivos_md, coluna, comum, ler, mudou_em


COLUNAS = {
    "a_fazer": ("A fazer", "#a1a1aa"), "fazendo": ("Fazendo", "#2f6fdb"), "revisao": ("Revisão", "#7c3aed"),
    "bloqueado": ("Travado", "#d9a300"), "concluido": ("Concluído", "#2f9e44"),
}
SECOES = [{"id": chave, "name": nome, "color": cor, "limit": None, "doneAt100": chave == "concluido",
           "collapsed": False, "autos": []} for chave, (nome, cor) in COLUNAS.items()]
MUDOU = {chave: f"passou para {nome}" for chave, (nome, _) in COLUNAS.items()}
DEVOLUCAO = "teve a tarefa devolvida para ajustes"
EVENTOS = {*MUDOU.values(), "começou a tarefa", "escreveu o brief", "registrou a tarefa", "concluiu a tarefa", DEVOLUCAO}
CODIGOS_FIXOS = {"section": set(COLUNAS), "kind": {"board"}, "type": {"blocks", "blockedBy"}}

# Primeiro proteja o conteúdo de uma chave e o acesso em endereços. Assim a regra geral pode preservar o domínio.
CHAVE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----.*?(?:-----END [A-Z ]*PRIVATE KEY(?: BLOCK)?-----|\Z)", re.S)
ACESSO = re.compile(r"""(?<=://)[^\s/'"]+@""")
ATRIBUICAO = re.compile(
    r"""(?i)(?<![\w-])([\w.-]{0,64}?(?:api[-_]?key|access[-_]?key|secret(?:[-_]?key)?|token|password|passwd|pwd|senha|chave)"""
    r"""(?:[-_.][\w.-]+)?["']?(?:\*{1,2}|__|\x60)?[ \t]*[:=](?:(?:\*{1,2}|__|\x60)[ \t]+|[ \t]*))"""
    r"""(?:"[^"\n]*"|'[^'\n]*'|\x60[^\x60\n]*\x60|[^\s"\x60',;(){}<>]+)""")
CAMINHO = re.compile(r"""(?i)(?<![\w./<>])(?:file:/+|[a-z]:[/\\]|\\\\|~/|(?:\.\.[/\\])+|(?<!:)/)[^\s"'<>(),;\x60]+""")
FORMATOS = [padrao for _, padrao in segredos.COMPILADOS] + [re.compile(padrao) for _, padrao in FORMATOS_A_MAIS]


def valores_locais(raiz: Path) -> set[str]:
    """O leitor comum procura o cofre e todos os ambientes. Confere os nomes antes de lhe permitir abrir os arquivos."""
    cofre = raiz / ".delta-11" / "cofre"
    if not comum(cofre, pasta=True, opcional=True):
        raise OSError
    if cofre.is_dir() and any(not comum(a) for a in cofre.iterdir() if not a.name.startswith(".")):
        raise OSError
    for arquivo in segredos.todos_os_arquivos_de_ambiente(raiz):
        pasta = raiz
        for parte in arquivo.relative_to(raiz).parts[:-1]:
            pasta /= parte
            if not comum(pasta, pasta=True):
                raise OSError
        if not comum(arquivo):
            raise OSError
    return segredos.valores_do_produto(raiz)


class Protecao:
    """Uma máscara por gravação, inclusive para texto reutilizado. Nunca guarde os valores em disco."""

    def __init__(self, raiz):
        try:
            valores = valores_locais(raiz)
            self.completa = True
        except (OSError, ValueError):
            valores = set()
            self.completa = False
        pedacos = {l.strip() for valor in valores for l in valor.splitlines() if len(l.strip()) >= 4}
        self.valores = sorted(segredos.procurados_de(valores) | valores | pedacos, key=len, reverse=True)
        self.cache = {}

    def __call__(self, texto: str) -> str:
        if texto in self.cache:
            return self.cache[texto]
        original = texto
        texto = CHAVE.sub("[segredo]", texto)
        for valor in self.valores:
            texto = texto.replace(valor, "[segredo]")
        texto = ACESSO.sub("[segredo]@", texto)
        for padrao in FORMATOS:
            texto = padrao.sub("[segredo]", texto)
        texto = ATRIBUICAO.sub(r"\1[segredo]", texto)
        texto = CAMINHO.sub("[caminho]", texto)
        self.cache[original] = texto
        return texto

    def dados(self, valor):
        if valor is SECOES:
            return valor
        if isinstance(valor, dict):
            # Só os códigos fixos da janela ficam de fora. O mesmo texto num título ou registro é protegido.
            if valor.keys() == {"by", "text", "at"} and (valor["text"] in EVENTOS or valor["text"] == "aprovou"):
                return {**valor, "by": self(valor["by"])}
            return {k: v if isinstance(v, str) and v in CODIGOS_FIXOS.get(k, ()) else self.dados(v) for k, v in valor.items()}
        if isinstance(valor, list):
            return [self.dados(v) for v in valor]
        return self(valor) if isinstance(valor, str) else valor


def texto_plano(texto: str) -> str:
    return texto.replace("**", "").replace("\x60", "").strip()


def partes(texto: str) -> tuple[str, str]:
    """Título da tarefa e o restante do documento em ordem. Critério é uma seção como todas as outras."""
    titulo, linhas, produzir = "", [], ""
    for linha in texto.splitlines():
        cabecalho = re.match(r"^\s*#{1,6}\s+(.+)", linha)
        if cabecalho:
            nome = texto_plano(cabecalho[1])
            produzir = nome.upper() if not titulo and nome.casefold().rstrip(":") == "o que produzir" else ""
            if not produzir:
                linhas.append(nome.upper())
        elif produzir:
            if not linha.strip():
                continue
            if not titulo:
                titulo = texto_plano(linha)
                continue
            # A primeira linha já virou o título. Só mostre o cabeçalho se houver mais texto nesta seção.
            linhas.extend((produzir, texto_plano(linha)))
            produzir = ""
        else:
            linhas.append(texto_plano(linha))
    return titulo, "\n".join(linhas).strip()


CAMPOS = re.compile(r"^\W*(palpites|o que fiz|como conferi|onde est[aá]|o que ficou sem fazer|o que a esteira respondeu|"
                    r"arquivos e vers[aã]o examinados|crit[eé]rio conferido e prova|achado|decis[aã]o|devolver para corre[cç][aã]o|"
                    r"vers[aã]o aprovada|corre[cç][aã]o conferida|percorri|percorridos|linha atingida|caso|como d[aá] errado|como conferir|"
                    r"fora dos seis casos|para [\w -]+)\b[^:]*:\s*(.*)$", re.I)


def campos_da_linha(registro: str) -> list[list[str]]:
    campos = []
    atual = None
    for linha in registro.splitlines():
        m = CAMPOS.match(texto_plano(linha))
        if m:
            atual = [m[1], m[2]]
            campos.append(atual)
        elif atual and linha.startswith((" ", "\t")) and linha.strip():
            atual[1] += " " + texto_plano(linha)
        else:
            atual = None
    return campos


def comentarios(registro: str, ident: str, agente: str, quando: int) -> list[dict]:
    textos = [f"{nome}: {valor.strip()}" for nome, valor in campos_da_linha(registro) if valor.strip()]
    return [{"id": f"{ident}-c{i}", "by": agente, "text": texto, "at": quando} for i, texto in enumerate(textos)]


def versao_da_entrega(pasta: Path, registro: str, agente: str) -> str:
    """A resposta da esteira na própria tarefa precisa apontar para o pedido daquela versão, camada e autor."""
    respostas = [valor for nome, valor in campos_da_linha(registro) if nome.lower() == "o que a esteira respondeu"]
    if not respostas or not re.match(r"AGUARDANDO REVISÃO\b", respostas[-1].strip(), re.I):
        return ""
    versoes = re.findall(r"Versão para conferir:\s*([0-9a-f]{40,64})/([0-9a-f]{40,64})(?=\s|[.,;)]|$)", respostas[-1])
    if len(versoes) != 1:
        return ""
    base, arvore = versoes[0]
    if len(base) not in (40, 64) or len(base) != len(arvore):
        return ""
    versao = f"{base}/{arvore}"
    # O caminho vem dos dois códigos, nunca de um caminho livre copiado do texto.
    nome = f"{base[:12]}-{arvore[:12]}.md"
    pedidos = pasta.parent.parent / "esteira" / "revisao"
    citados = re.findall(r"Pedido de revisão:\s*(\S+)", respostas[-1])
    if len(citados) != 1 or citados[0].removesuffix(".") != f".delta-11/esteira/revisao/{nome}":
        return ""
    if not comum(pedidos.parent, pasta=True) or not comum(pedidos, pasta=True):
        return ""
    pedido = re.match(r"# Pedido de revisão do código\n\nVersão: (.+)\nAutor: (.+)\nCamada: (.+)\n", ler(pedidos / nome))
    if not pedido or pedido[1] != versao or pasta.name not in pedido[3].split(", "):
        return ""
    return versao if agente.partition("-")[0] in pedido[2].split(", ") else ""


def aprovacoes_da_camada(pasta: Path, agora: int) -> dict:
    """A decisão na linha do Inspetor, como a esteira a lê. O horário disponível é o da linha."""
    decisoes = {}
    for ficha in sorted(arquivos_md(pasta / "linhas", "inspetor-*.md"), key=mudou_em):
        if not re.fullmatch(r"inspetor-\d+\.md", ficha.name):
            continue
        quando = min(agora, int(mudou_em(ficha) * 1000))
        for linha in ler(ficha).splitlines():
            aprovou = re.match(r"^\W*versão aprovada\s*:(.*)$", linha.strip(), re.I)
            if aprovou and quando > 0:
                versao = aprovou[1].strip().strip("`")
                decisoes[versao] = {"by": ficha.stem.replace("-", " ").upper(), "text": "aprovou", "at": quando}
    return decisoes


def progresso(tabela: dict, registro: str, secao: str) -> int:
    if secao == "concluido":
        return 100
    declarado = re.search(r"^\W*(?:progresso|percentual)\s*:\s*(\d{1,3})\s*%?\s*$", registro, re.I | re.M)
    valor = (declarado[1] if declarado else coluna(tabela, "progresso") or coluna(tabela, "percentual")).strip(" %")
    if valor:
        return int(valor) if re.fullmatch(r"\d{1,3}", valor) and int(valor) <= 100 else 0
    linha = re.search(r"^\W*situa[cç][aã]o\s*:\s*(.+)$", registro, re.I | re.M)
    m = re.search(r"(?<![\d.,])(\d{1,3})\s*%", (linha[1] if linha else "") + " " + coluna(tabela, "situa"))
    return int(m[1]) if m and int(m[1]) <= 100 else 0


def prazo(plano: dict) -> str:
    texto = coluna(plano, "até quando") or coluna(plano, "ate quando")
    if re.fullmatch(r"\d{4}-\d\d-\d\d", texto):
        try:
            return datetime.date.fromisoformat(texto).isoformat()
        except ValueError:
            pass
    return ""


def milissegundos(texto: str | None) -> int:
    if texto:
        try:
            return int(datetime.datetime.fromisoformat(texto).timestamp() * 1000)
        except (OSError, OverflowError, ValueError):
            pass
    return 0


def historico_anterior(texto: str, projeto: str, camada: int) -> dict:
    """O arquivo antigo é só JSON depois da atribuição, jamais um programa. Ignore outra camada ou produto."""
    prefixo = re.match(r"\s*(?://[^\n]*\n\s*)?window\.QUADRO_DADOS\s*=\s*", texto)
    if not prefixo:
        return {}
    try:
        dados = json.loads(texto[prefixo.end():].strip().removesuffix(";"))
        if dados["projeto"] != projeto or dados["camada_atual"] != camada:
            return {}
        return {(m["id"], c["id"]): c for m in dados["mapas"] for c in m["mapa"]["cards"] if isinstance(c, dict)}
    except (KeyError, TypeError, ValueError, RecursionError):
        return {}


def atividade(anterior: dict, secao: str, agora: int, iniciais: list[dict]) -> list[dict]:
    # "aprovou" fica fora de EVENTOS. Essa decisão precisa da prova da versão atual em toda leitura.
    movimentos = []
    eventos = anterior.get("activity")
    for a in eventos[:50] if isinstance(eventos, list) else []:
        if not isinstance(a, dict) or not isinstance(a.get("text"), str) or a["text"] not in EVENTOS:
            continue
        por, quando = a.get("by"), a.get("at")
        if not isinstance(por, str) or not re.fullmatch(r"[A-Z]+(?: \d+)?", por) or por.split()[0].lower() not in PAPEIS:
            continue
        # Uma leitura anterior pode ter anotado a mudança de coluna ou um horário provisório antes de chegar "Acabou".
        if secao == anterior.get("section") == "concluido" and a["text"] in (MUDOU["concluido"], "concluiu a tarefa"):
            continue
        if isinstance(quando, int) and 0 < quando <= agora:
            movimentos.append({"by": por, "text": a["text"], "at": quando})
    # Pode haver uma devolução seguida de novo começo entre duas leituras da mesma coluna.
    novos = [a for a in iniciais if a not in movimentos]
    mudou = movimentos and anterior.get("section") in tuple(COLUNAS) and anterior["section"] != secao
    if mudou and secao != "concluido" and iniciais[0]["text"] != DEVOLUCAO:
        if secao != "fazendo" or not any(a["text"] == "começou a tarefa" for a in novos):
            novos.insert(0, {"by": "CRONOS", "text": MUDOU[secao], "at": agora})
    unicos = {(a["by"], a["text"], a["at"]): a for a in novos + movimentos}
    return sorted(unicos.values(), key=lambda a: a["at"], reverse=True)[:50]


def nome_de_brief(texto: str) -> str:
    return texto_plano(texto).removeprefix("briefs/").removesuffix(".md")


def ligar(cartoes: list[dict], dependencias: dict) -> None:
    """Ligações sempre recíprocas e no mapa de origem. O que não é um cartão permanece como texto."""
    por_id = {c["id"]: c for c in cartoes}
    for ident, dependencia in dependencias.items():
        tarefa = por_id[ident]
        outras = []
        for texto in re.split(r"[,;]", dependencia):
            nome = nome_de_brief(texto)
            if nome in por_id and nome != ident:
                relacao = {"type": "blockedBy", "cardId": nome}
                if relacao not in tarefa["relations"]:
                    tarefa["relations"].append(relacao)
                    por_id[nome]["relations"].append({"type": "blocks", "cardId": ident})
            elif nome and nome not in ("-", "—", "–"):
                outras.append(texto.strip())
        if outras:
            tarefa["own"]["note"] += "\n\nDepende de: " + ", ".join(outras)


class Quadro:
    """Guarda a fonte de cada cartão durante uma única passagem do painel, separada do resumo do kanban."""

    def __init__(self, raiz: Path, agora: float, camada: int):
        self.agora = int(agora * 1000)
        self.camada = camada
        self.proteger = Protecao(raiz)
        self.mapas = {}
        self.planos = {}
        self.fontes = {}
        self.devolucoes = {}
        self.aprovacoes = {}

    def abrir(self, nome: str, titulo: str, situacao: str, plano: list[dict]) -> None:
        aviso = situacao if situacao.lower().startswith("esperando o dono") else ""
        self.mapas[nome] = {"id": nome, "titulo": titulo, "versaoLida": 1, "naLixeira": False, "aviso": aviso,
                            "mapa": {"kind": "board", "title": titulo, "tags": [], "sections": SECOES, "cards": []}}
        self.planos[nome] = {nome_de_brief(coluna(l, "brief")): l for l in plano}

    def devolucao(self, pasta: Path, ident: str, agente: str, acabou: str | None) -> None:
        """Uma tentativa devolvida permanece no histórico, mesmo se o painel só abriu depois da troca."""
        fim = milissegundos(acabou)
        if fim and pasta.name in self.mapas and agente.partition("-")[0] in PAPEIS:
            self.devolucoes.setdefault((pasta.name, ident), []).append(
                {"by": agente.replace("-", " ").upper(), "text": DEVOLUCAO, "at": min(fim, self.agora)})

    def anotar(self, pasta: Path, ident: str, nome: str, registro: str, atualizado: float, **campos) -> None:
        if pasta.name not in self.mapas or not self.proteger.completa:
            return
        arquivo = pasta / "briefs" / nome
        brief = ler(arquivo) if nome and comum(arquivo.parent, pasta=True) else ""
        versao = versao_da_entrega(pasta, registro, campos.get("agente", "")) if registro else ""
        if versao and pasta not in self.aprovacoes:
            self.aprovacoes[pasta] = aprovacoes_da_camada(pasta, self.agora)
        self.fontes[pasta.name, ident] = {
            "brief": self.proteger(brief), "registro": self.proteger(registro),
            "aprovacao": self.aprovacoes.get(pasta, {}).get(versao) if versao else None,
            "modificado": min(self.agora, int(atualizado * 1000)),
            "criado": min(self.agora, int((mudou_em(arquivo) if brief else atualizado) * 1000)) or self.agora,
            **campos,
        }

    def cartao(self, nome: str, ident: str, papel: str, secao: str, tarefa: dict, anterior: dict, ordem: int) -> dict:
        fonte = self.fontes.get((nome, ident), {})
        tabela, plano = fonte.get("tabela", {}), self.planos[nome].get(ident, {})
        brief, registro = fonte.get("brief", ""), fonte.get("registro", "")
        agente = (fonte.get("agente") or papel).replace("-", " ").upper()
        titulo, corpo = partes(brief or registro)
        titulo = titulo or tarefa.get("resumo_humano") or tarefa.get("desc") or ident
        nota = f"Quem faz: {agente}"
        if secao == "revisao" or re.search(r"quem confere\s*(?:é|:)\s*(?:o\s+)?inspetor\b", brief, re.I):
            nota += " · Quem confere: Inspetor"
        if secao == "bloqueado":
            motivo = re.sub(r"^(?:bloquead[oa]|bloqueio|barrad[oa]|travad[oa]|parad[oa])\s*:?\s*", "", fonte.get("motivo", ""), flags=re.I)
            nota = f"TRAVADO: {motivo or tarefa.get('motivo', '')} · Precisa de: {tarefa['precisa']}\n{nota}"
        if corpo:
            nota += "\n\n" + corpo
        elif coluna(tabela, "brief"):
            nota += "\n\n" + coluna(tabela, "brief")
        inicio, fim = milissegundos(fonte.get("comecou")), milissegundos(fonte.get("acabou"))
        criado = min(fonte.get("criado", self.agora), inicio or self.agora, fim or self.agora)
        anteriores = self.devolucoes.get((nome, ident), [])
        if anteriores:
            criado = min(criado, min(a["at"] for a in anteriores))
        if isinstance(anterior.get("createdAt"), int) and 0 < anterior["createdAt"] < criado:
            criado = anterior["createdAt"]
        tempo = None
        eventos = [{"by": "CRONOS", "text": "escreveu o brief" if brief else "registrou a tarefa", "at": criado}, *anteriores]
        if inicio:
            eventos.insert(0, {"by": agente, "text": "começou a tarefa", "at": min(inicio, self.agora)})
            if secao == "fazendo":
                tempo = {"total": 0, "runStart": min(inicio, self.agora)}
            elif fim >= inicio:
                tempo = {"total": fim - inicio}
        if secao == "concluido":
            eventos.insert(0, {"by": agente, "text": "concluiu a tarefa", "at": min(fim or fonte.get("modificado") or criado, self.agora)})
            if fonte.get("aprovacao"):
                eventos.insert(0, fonte["aprovacao"])
        elif re.match("devolv", fonte.get("motivo", ""), re.I):
            eventos.insert(0, {"by": agente, "text": DEVOLUCAO, "at": min(fim or fonte.get("modificado") or criado, self.agora)})
        tags = [papel.lower().split("-")[0]]
        onda = coluna(plano, "onda")
        if onda.isdigit():
            tags.append("onda-" + onda)
        own = {"text": titulo, "note": nota, "owner": agente, "due": prazo(plano), "start": (fonte.get("comecou") or "")[:10],
               "priority": "", "progress": progresso(tabela, registro, secao), "progressManual": False, "prevProgress": None,
               "comments": comentarios(registro, ident, agente, fonte.get("modificado") or criado),
               "subtasks": [], "time": tempo, "watchers": []}
        return {"id": ident, "section": secao, "order": fonte.get("ordem", ordem), "archived": False, "tags": tags,
                "ref": None, "relations": [], "activity": atividade(anterior, secao, self.agora, eventos),
                "createdAt": criado, "by": "CRONOS", "registro": not brief, "own": own}

    def montar(self, projeto: str, colunas: dict, anterior: str) -> dict:
        dados = {"projeto": projeto, "camada_atual": self.camada, "mapas": list(self.mapas.values())}
        if not self.mapas:
            return self.proteger.dados(dados)
        camada = next(iter(self.mapas))
        antes = historico_anterior(anterior, projeto, self.camada)
        por_mapa = {nome: {} for nome in self.mapas}
        itens = [("a_fazer", papel, t) for papel, lista in colunas["a_fazer"].items() for t in lista]
        itens += [(c, t.get("agente") or t["por"], t) for c in ("fazendo", "bloqueado", "concluido", "revisao") for t in colunas[c]]
        for secao, papel, tarefa in itens:
            nome, ident = tarefa["id"].split("/", 1) if tarefa.get("equipe") else (camada, tarefa["id"])
            if nome not in por_mapa:
                continue  # o kanban também conta as concluídas de equipes já fechadas
            tarefas = por_mapa[nome]
            if secao == "revisao":
                # A esteira usa o ID do pedido. Só troque a coluna do brief se o autor indicar uma única tarefa.
                candidatas = [k for k, (c, p, _) in tarefas.items() if c in ("a_fazer", "fazendo", "concluido") and
                              (p == papel or self.fontes.get((nome, k), {}).get("agente") == papel.lower().replace(" ", "-"))]
                if len(candidatas) == 1:
                    k = candidatas[0]
                    tarefas[k] = (secao, papel, tarefas[k][2])
                    continue
            if ident in tarefas:
                ident += "-" + papel.lower()
            tarefas[ident] = (secao, papel, tarefa)
        for nome, tarefas in por_mapa.items():
            mapa = self.mapas[nome]
            cartoes, dependencias = mapa["mapa"]["cards"], {}
            for i, (ident, (secao, papel, tarefa)) in enumerate(tarefas.items()):
                if not self.proteger.completa:
                    cartoes.append({"id": f"tarefa-{i+1}", "section": secao, "order": i, "own": {"text": f"Tarefa {i+1}"}})
                    continue
                cartao = self.cartao(nome, ident, papel, secao, tarefa, antes.get((nome, ident), {}), len(tarefas) + i)
                cartoes.append(cartao)
                linha = self.fontes.get((nome, ident), {}).get("tabela", {})
                dependencias[ident] = coluna(linha, "depende") or coluna(self.planos[nome].get(ident, {}), "depende")
            ligar(cartoes, dependencias)
            cartoes.sort(key=lambda c: c["order"])
            if not self.proteger.completa:
                mapa["aviso"] = ""
        return self.proteger.dados(dados)
