"""Leitor restrito de cua_repl. Analisa texto; nunca executa JavaScript.

Aceita apenas chamadas diretas e `let/const nome = await chamada(...)`, com
argumentos literais. Referências CUA são imutáveis até js_reset. Sem DOM,
evaluate, propriedades calculadas, templates, funções, imports ou loops.
Apps: somente nomes exatos de uma lista pequena; caminhos, bundle IDs e
windowId não comprovam a identidade e são recusados. Navegadores: chrome,
edge e iab explícitos. getBrowser por URL/menção não comprova o navegador.
Contratos conferidos pela documentação real de cua.rewriteDocumentation:
click(id|[x,y]), drag([x,y],[x,y]), scroll(id|[x,y],direção,páginas?),
selectText/setValue/performSecondaryAction(id,texto). Sem opções extras.
App: typeText(texto,id?), typeCharacters/paste(texto), pressKey(tecla).
Tab: typeText/paste/pressKey(id|null,texto). Teclas são locais e simples.
O parser não determina a semântica de páginas ou menus alcançados por
cliques; o filtro de URLs não isola em geral código de navegador.

O gancho anterior à ferramenta reserva o nome, mas não o considera válido.
Só o evento posterior, ligado pelo tool_use_id, promove a referência se a
resposta comprovar sucesso. Erro ou resposta desconhecida não promove nada.
Um nome aprovado fica reservado mesmo se a ferramenta falhar. js_reset
revoga referências antes da operação e só permite reutilizar nomes depois
de sucesso comprovado; um reset falhado nunca faz um alvo antigo passar.
O estado fica em vivos/cua-repl, protegido pelas mesmas paredes dos ganchos.
Sua chave usa APENAS a identidade normalizada do evento do programa, nunca
campos fornecidos dentro dos argumentos da ferramenta.
"""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import time
from urllib.parse import urlsplit


class Recusa(ValueError):
    """O pedido não tem uma interpretação comprovadamente segura."""


APPS = {"Safari", "Google Chrome", "Microsoft Edge", "Calculator", "Calculadora"}
BROWSERS = {"chrome", "edge", "iab"}
LEITURAS = {"getAXState", "getScreenshot", "getAXStateAndScreenshot"}
ACOES = {"click", "drag", "scroll", "selectText", "setValue", "performSecondaryAction",
         "paste", "pressKey", "typeText", "typeCharacters"}
RESERVADOS = {"cua", "nodeRepl", "await", "let", "const", "var", "true", "false", "null",
              "undefined", "constructor", "prototype", "__proto__", "eval", "import", "require",
              "process", "globalThis", "global", "Object", "Function"}
LIMITE = 30_000


def exigir(condicao: bool, motivo: str) -> None:
    if not condicao:
        raise Recusa("cua_repl: " + motivo)


def tokens(codigo: str) -> list[tuple[str, object]]:
    """Comentários e literais são lidos como tais, nunca procurados como operações."""
    exigir(isinstance(codigo, str) and 0 < len(codigo) <= LIMITE, "código vazio ou grande demais.")
    resultado = []
    i = 0
    while i < len(codigo):
        c = codigo[i]
        if c.isspace():
            i += 1
            continue
        if codigo.startswith("//", i):
            i += 2
            while i < len(codigo) and codigo[i] not in "\r\n\u2028\u2029":
                i += 1
            continue
        if codigo.startswith("/*", i):
            fim = codigo.find("*/", i + 2)
            exigir(fim >= 0, "comentário sem fechamento.")
            i = fim + 2
            continue
        if c in "\"'":
            aspas, valor = c, []
            i += 1
            while i < len(codigo) and codigo[i] != aspas:
                c = codigo[i]
                exigir(ord(c) >= 32 and c not in "\u2028\u2029", "quebra de linha em literal.")
                if c == "\\":
                    i += 1
                    exigir(i < len(codigo), "escape incompleto.")
                    c = codigo[i]
                    simples = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "\\": "\\", "'": "'", '"': '"', "/": "/"}
                    if c == "u":
                        hexas = codigo[i + 1:i + 5]
                        exigir(bool(re.fullmatch(r"[0-9a-fA-F]{4}", hexas)), "escape Unicode fora do formato.")
                        valor.append(chr(int(hexas, 16)))
                        i += 4
                    else:
                        exigir(c in simples, "escape não aceito; use texto literal simples.")
                        valor.append(simples[c])
                else:
                    valor.append(c)
                i += 1
            exigir(i < len(codigo), "literal sem fechamento.")
            resultado.append(("literal", "".join(valor)))
            i += 1
        elif c in "().,;={}:[]":
            resultado.append((c, c))
            i += 1
        else:
            nome = re.match(r"[A-Za-z_$][A-Za-z0-9_$]*", codigo[i:])
            numero = re.match(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", codigo[i:])
            exigir(bool(nome or numero), "sintaxe fora do subconjunto permitido (sem JavaScript dinâmico).")
            if nome:
                texto = nome.group()
                resultado.append(("nome", texto))
            else:
                texto = numero.group()
                resultado.append(("literal", json.loads(texto)))
            i += len(texto)
        exigir(len(resultado) <= 6000, "código com operações demais.")
    resultado.append(("fim", None))
    return resultado


@dataclass(frozen=True)
class Valor:
    tipo: str
    alvo: object = None


def literal(valor: Valor):
    exigir(valor.tipo == "literal", "argumentos de ações e seleções precisam ser literais, não referências ou chamadas.")
    return valor.alvo


def url_segura(valor) -> bool:
    if not isinstance(valor, str) or any(ord(c) <= 32 or c == "\\" for c in valor):
        return False
    try:
        url = urlsplit(valor)
        return url.scheme in {"https", "http"} and bool(url.hostname) and not url.username and not url.password
    except ValueError:
        return False


def indice(valor):
    return type(valor) is int and 0 <= valor <= 2**53 - 1


def coordenadas(valor):
    return isinstance(valor, list) and len(valor) == 2 and all(
        type(n) in {int, float} and 0 <= n <= 2**53 - 1 and math.isfinite(n) for n in valor)


class Leitor:
    def __init__(self, codigo: str, referencias: dict, proibidos: list[str], reservados=()):
        self.itens = tokens(codigo)
        self.pos = 0
        self.referencias = {k: Valor(*v) for k, v in referencias.items()}
        self.proibidos = proibidos
        self.reservados = set(reservados)
        self.mexe = False

    def tem(self, tipo, valor=None):
        item = self.itens[self.pos]
        return item[0] == tipo and (valor is None or item[1] == valor)

    def tirar(self, tipo, valor=None):
        exigir(self.tem(tipo, valor), "sintaxe fora do subconjunto permitido; use chamadas diretas separadas por ponto e vírgula.")
        item = self.itens[self.pos][1]
        self.pos += 1
        return item

    def ler(self):
        quantidade = 0
        while not self.tem("fim"):
            quantidade += 1
            if self.tem("nome", "let") or self.tem("nome", "const"):
                self.tirar("nome")
                nome = self.tirar("nome")
                exigir(nome not in RESERVADOS and nome not in self.referencias and nome not in self.reservados,
                       "referência reservada ou já usada; use outro nome ou js_reset.")
                self.tirar("=")
                valor = self.expressao()
                exigir(valor.tipo in {"app", "tab", "browser", "dados", "imagem"}, "só resultados de chamadas CUA podem criar referências.")
                self.referencias[nome] = valor
            else:
                self.expressao(so_chamada=True)
            if self.tem(";"):
                self.tirar(";")
            else:
                exigir(self.tem("fim"), "separe as chamadas com ponto e vírgula; continuação implícita não é aceita.")
        exigir(quantidade > 0, "nenhuma chamada no código.")
        return {k: [v.tipo, v.alvo] for k, v in self.referencias.items()}

    def expressao(self, profundidade=0, so_chamada=False):
        exigir(profundidade <= 20, "argumentos profundos demais.")
        espera = self.tem("nome", "await")
        if espera:
            self.tirar("nome", "await")
        if self.tem("literal"):
            exigir(not espera and not so_chamada, "era esperada uma chamada CUA.")
            return Valor("literal", self.tirar("literal"))
        if self.tem("{") or self.tem("["):
            exigir(not espera and not so_chamada, "era esperada uma chamada CUA.")
            objeto = self.tem("{")
            self.tirar("{" if objeto else "[")
            fim = "}" if objeto else "]"
            valor = {} if objeto else []
            while not self.tem(fim):
                if objeto:
                    chave = self.tirar("nome") if self.tem("nome") else self.tirar("literal")
                    exigir(isinstance(chave, str) and chave not in RESERVADOS and chave not in valor, "chave de objeto reservada ou repetida.")
                    self.tirar(":")
                filho = literal(self.expressao(profundidade + 1))
                if objeto:
                    valor[chave] = filho
                else:
                    valor.append(filho)
                if not self.tem(","):
                    break
                self.tirar(",")
            self.tirar(fim)
            return Valor("literal", valor)
        nome = self.tirar("nome")
        if nome in {"true", "false", "null"}:
            exigir(not espera and not so_chamada, "era esperada uma chamada CUA.")
            return Valor("literal", {"true": True, "false": False, "null": None}[nome])
        if not self.tem("."):
            exigir(not espera and not so_chamada and nome in self.referencias, "referência desconhecida nesta sessão/agente.")
            return self.referencias[nome]
        self.tirar(".")
        metodo = self.tirar("nome")
        self.tirar("(")
        argumentos = []
        while not self.tem(")"):
            argumentos.append(self.expressao(profundidade + 1))
            if not self.tem(","):
                break
            self.tirar(",")
        self.tirar(")")
        exigir(espera or (nome == "nodeRepl" and metodo == "write"), "aguarde cada chamada com await; write pode ser direto.")
        return self.chamada(nome, metodo, argumentos)

    def chamada(self, nome, metodo, argumentos):
        if nome == "nodeRepl":
            exigir(len(argumentos) == 1, "a saída recebe um único resultado.")
            if metodo == "write":
                exigir(argumentos[0].tipo in {"literal", "dados"}, "write só recebe constante ou resultado de observação CUA.")
            elif metodo == "emitImage":
                exigir(argumentos[0].tipo == "imagem", "emitImage só recebe imagem obtida pelo CUA; arquivos e URLs são recusados.")
            else:
                raise Recusa("cua_repl: função de nodeRepl não permitida.")
            return Valor("saida")
        args = [literal(a) for a in argumentos]
        if nome == "cua":
            return self.cua(metodo, args)
        exigir(nome in self.referencias, "referência desconhecida nesta sessão/agente; selecione o app/aba explicitamente.")
        alvo = self.referencias[nome]
        if alvo.tipo == "browser":
            exigir(metodo == "documentation" and not args, "browser só expõe documentation neste subconjunto.")
            return Valor("dados")
        exigir(alvo.tipo in {"app", "tab"}, "o resultado observado não pode ser executado nem usado como objeto CUA.")
        if metodo in LEITURAS:
            campos = {"emit"} if metodo == "getScreenshot" else {"emit", "disableDiffing"}
            exigir(not args or (len(args) == 1 and isinstance(args[0], dict) and set(args[0]) <= campos
                               and all(isinstance(v, bool) for v in args[0].values())), "opções de observação desconhecidas.")
            return Valor("imagem" if metodo == "getScreenshot" else "dados")
        if metodo in ACOES:
            exigir(1 <= len(args) <= 3, "ação requer argumentos literais explícitos.")
            if metodo == "click":
                exigir(len(args) == 1 and (indice(args[0]) or coordenadas(args[0])),
                       "click recebe ID inteiro ou [x,y] deste alvo, sem opções extras.")
            elif metodo == "drag":
                exigir(len(args) == 2 and all(coordenadas(a) for a in args), "drag recebe somente duas coordenadas [x,y].")
            elif metodo == "scroll":
                exigir(len(args) in {2, 3} and (indice(args[0]) or coordenadas(args[0]))
                       and isinstance(args[1], str) and args[1] in {"up", "down", "left", "right", "u", "d", "l", "r"}
                       and (len(args) == 2 or (type(args[2]) in {int, float} and 0 < args[2] <= 2**53 - 1 and math.isfinite(args[2]))),
                       "scroll recebe ID/[x,y], direção literal e número positivo de páginas opcional.")
            elif metodo in {"selectText", "setValue", "performSecondaryAction"}:
                exigir(len(args) == 2 and indice(args[0]) and isinstance(args[1], str),
                       "esta ação recebe somente ID inteiro e texto literal, sem opções extras.")
            elif metodo == "pressKey":
                locais = {"ENTER", "RETURN", "TAB", "ESC", "ESCAPE", "BACKSPACE", "DELETE", "SPACE",
                          "ARROWUP", "ARROWDOWN", "ARROWLEFT", "ARROWRIGHT", "UP", "DOWN", "LEFT", "RIGHT",
                          "HOME", "END", "PAGEUP", "PAGEDOWN"}
                if alvo.tipo == "tab":
                    exigir(len(args) == 2 and (args[0] is None or indice(args[0])), "pressKey de Tab recebe (ID|null, tecla).")
                    tecla = args[1]
                else:
                    exigir(len(args) == 1, "pressKey de App recebe somente a tecla.")
                    tecla = args[0]
                exigir(isinstance(tecla, str) and (tecla.upper() in locais or bool(re.fullmatch(r"[a-zA-Z0-9]", tecla))),
                       "pressKey só aceita uma tecla local simples; atalhos globais, devtools e modificadores ficam de fora.")
            elif metodo in {"typeText", "typeCharacters", "paste"}:
                if alvo.tipo == "tab":
                    exigir(metodo != "typeCharacters" and len(args) == 2 and (args[0] is None or indice(args[0]))
                           and isinstance(args[1], str), "digitação de Tab recebe (ID|null, texto); typeCharacters não consta do contrato de Tab.")
                else:
                    exigir(isinstance(args[0], str) and (len(args) == 1 or
                           (metodo == "typeText" and len(args) == 2 and indice(args[1]))),
                           "digitação de App recebe texto; somente typeText permite ID inteiro opcional depois do texto.")
            def textos(v):
                if isinstance(v, str):
                    return [v]
                if isinstance(v, (list, dict)):
                    return [s for filho in (v.values() if isinstance(v, dict) else v) for s in textos(filho)]
                return []
            for texto in textos(args):
                exigir(not re.match(r"\s*(?:javascript|vbscript|data|file|chrome|edge|devtools|vscode|cursor|orca):", texto, re.I),
                       "endereços que executam código, abrem arquivos ou programas não entram pela interação de tela.")
            self.mexe = True
            return Valor("dados")
        if alvo.tipo == "tab" and metodo in {"goto", "back", "forward", "reload", "close", "markDeliverable", "markHandoff"}:
            exigir((len(args) == 1 and url_segura(args[0])) if metodo == "goto" else not args, "navegação só aceita URL http/https literal; demais ações não recebem argumentos.")
            self.mexe = True
            return Valor("dados")
        raise Recusa("cua_repl: método não permitido; DOM, evaluate e operações desconhecidas são recusados.")

    def cua(self, metodo, args):
        if metodo in {"getState", "listApps", "listBrowsers", "rewriteDocumentation"}:
            exigir(not args, "inventário/documentação não recebe argumentos neste subconjunto.")
            return Valor("dados")
        if metodo == "listTabs":
            exigir(not args or (len(args) == 1 and isinstance(args[0], dict) and set(args[0]) <= {"browser", "emit"}
                               and ("browser" not in args[0] or args[0]["browser"] in BROWSERS)
                               and ("emit" not in args[0] or isinstance(args[0]["emit"], bool))), "listTabs só recebe browser conhecido e emit booleano.")
            return Valor("dados")
        if metodo == "getApp":
            exigir(len(args) == 1 and isinstance(args[0], str), "getApp precisa do nome literal; IDs de janela não provam o programa.")
            programa = args[0]
            proibido = any(n.casefold() == programa.casefold() for n in self.proibidos)
            exigir(programa in APPS and not proibido, "terminal, editor de código, Orca e programas sem identidade comprovada ficam de fora; use um nome exato aprovado (Safari, Google Chrome, Microsoft Edge, Calculator ou Calculadora).")
            self.mexe = True  # getApp pode lançar o programa, mesmo quando parece apenas selecionar.
            return Valor("app", programa)
        if metodo == "getBrowser":
            exigir(len(args) == 1 and isinstance(args[0], dict) and set(args[0]) == {"id"}
                   and args[0]["id"] in BROWSERS, "getBrowser exige id literal chrome, edge ou iab; URL, aliases e outros browsers não comprovam o alvo.")
            return Valor("browser", args[0]["id"])
        if metodo == "getTab":
            exigir(len(args) == 2 and isinstance(args[1], dict) and set(args[1]) == {"browser"}
                   and args[1]["browser"] in BROWSERS, "getTab exige browser explícito chrome, edge ou iab.")
            alvo = args[0]
            exigir((isinstance(alvo, str) and bool(re.fullmatch(r"[A-Za-z0-9_-]+", alvo))) or
                   (isinstance(alvo, dict) and set(alvo) == {"url"} and url_segura(alvo["url"])), "getTab só aceita ID literal ou URL http/https com browser conhecido; menções não são aceitas.")
            return Valor("tab", args[1]["browser"])
        if metodo == "createBrowserTab":
            exigir(2 <= len(args) <= 3 and isinstance(args[0], str) and args[0] in BROWSERS and url_segura(args[1]), "aba nova exige browser conhecido e URL http/https.")
            if len(args) == 3:
                exigir(isinstance(args[2], dict) and set(args[2]) <= {"visible", "sessionName"}
                       and ("visible" not in args[2] or isinstance(args[2]["visible"], bool))
                       and ("sessionName" not in args[2] or isinstance(args[2]["sessionName"], str)), "opções de aba nova desconhecidas.")
            self.mexe = True
            return Valor("tab", args[0])
        raise Recusa("cua_repl: chamada CUA desconhecida; o subconjunto precisa de prova antes de ser ampliado.")


def identidade(pedido, raiz):
    exigir(isinstance(pedido, dict) and isinstance(pedido.get("sessao"), str) and bool(pedido["sessao"])
           and isinstance(pedido.get("agente_id", ""), str), "falta identidade confiável da sessão/agente no evento do programa.")
    return hashlib.sha256(json.dumps([str(raiz.resolve()), pedido["sessao"], pedido.get("agente_id", ""), pedido.get("papel")],
                                    ensure_ascii=True).encode()).hexdigest()


def nomes_validos(nomes):
    return isinstance(nomes, list) and len(nomes) <= 1000 and len(nomes) == len(set(nomes)) and all(
        isinstance(n, str) and re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*", n) and n not in RESERVADOS for n in nomes)


def referencias_validas(referencias):
    if not isinstance(referencias, dict) or not nomes_validos(list(referencias)):
        return False
    return all(isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and
               ((v[0] == "app" and isinstance(v[1], str) and v[1] in APPS) or
                (v[0] in {"tab", "browser"} and isinstance(v[1], str) and v[1] in BROWSERS) or
                (v[0] in {"dados", "imagem"} and v[1] is None)) for v in referencias.values())


def estado_vazio():
    return {"versao": 1, "referencias": {}, "reservados": [], "pendente": None, "reset_incerto": False}


@contextmanager
def estado_guardado(pasta, chave):
    # `pasta` é fornecida pelo gancho, sob AQUI/vivos; jamais por dados do pedido.
    exigir(pasta.absolute() == pasta.resolve(), "pasta de referências não pode conter links simbólicos.")
    pasta.mkdir(parents=True, exist_ok=True, mode=0o700)
    arquivo = pasta / (chave + ".json")
    tranca = pasta / (chave + ".lock")
    # O_EXCL evita dois ganchos aprovando simultaneamente o mesmo nome. Uma
    # interrupção deixa a tranca fechada em vez de adivinhar o estado do REPL.
    try:
        trava_fd = os.open(tranca, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as erro:
        raise Recusa("cua_repl: sessão ocupada ou validação interrompida; não é seguro adivinhar referências.") from erro
    try:
        os.close(trava_fd)
        estado = estado_vazio()
        if arquivo.exists() or arquivo.is_symlink():
            info = arquivo.lstat()
            exigir(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= LIMITE * 4,
                   "arquivo de referências inválido ou com mais de um nome.")
            estado = json.loads(arquivo.read_text(encoding="utf-8"))
            exigir(isinstance(estado, dict) and set(estado) == set(estado_vazio()) and estado["versao"] == 1
                   and referencias_validas(estado["referencias"]) and nomes_validos(estado["reservados"])
                   and set(estado["referencias"]) <= set(estado["reservados"]) and type(estado["reset_incerto"]) is bool,
                   "estado de referências inválido.")
            pendente = estado["pendente"]
            if pendente is not None:
                exigir(isinstance(pendente, dict) and set(pendente) == {"id", "dados", "nome", "novas", "quando"}
                       and isinstance(pendente["id"], str) and isinstance(pendente["dados"], str)
                       and pendente["nome"] in {"js", "js_reset"} and referencias_validas(pendente["novas"])
                       and type(pendente["quando"]) in {int, float}, "estado pendente inválido.")
        yield estado
        # Escrita atômica; o arquivo temporário também fica na área protegida.
        temporario = pasta / (chave + ".tmp")
        fd = os.open(temporario, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fluxo:
            json.dump(estado, fluxo, ensure_ascii=True)
        os.replace(temporario, arquivo)
    finally:
        tranca.unlink()


def resumo_dados(dados):
    return hashlib.sha256(json.dumps(dados, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def conferir(nome: str, dados: dict, pedido: dict | None, raiz: Path, pasta: Path,
             programas_proibidos: list[str], pode_mexer) -> None:
    """Pre: valida todo o bloco e reserva nomes, sem presumir execução bem sucedida."""
    exigir(nome in {"js", "js_reset"}, "ferramenta desconhecida.")
    chave = identidade(pedido, raiz)
    exigir(isinstance(dados, dict), "argumentos precisam ser objeto.")
    if nome == "js_reset":
        exigir(not dados, "js_reset não recebe argumentos.")
    else:
        exigir(set(dados) <= {"code", "title", "timeout_ms", "completion_summary"}, "campo desconhecido nos argumentos (identidade nunca vem do código/argumentos).")
        for campo in ("title", "completion_summary"):
            exigir(campo not in dados or isinstance(dados[campo], str), "metadados de texto inválidos.")
        exigir("timeout_ms" not in dados or (type(dados["timeout_ms"]) is int and dados["timeout_ms"] > 0), "timeout inválido.")
        if "code" not in dados:
            exigir(bool(dados.get("completion_summary")), "js precisa de code ou completion_summary.")
            return
        exigir(isinstance(dados["code"], str), "code precisa ser texto.")
    chamada = pedido.get("tool_use_id")
    exigir(isinstance(chamada, str) and bool(chamada), "falta tool_use_id confiável para conferir o resultado da chamada.")
    with estado_guardado(pasta, chave) as estado:
        if nome == "js_reset":
            estado["referencias"] = {}  # revogar antes; limpar nomes somente depois do reset confirmado
            estado["reset_incerto"] = True
            novas = {}
        else:
            leitor = Leitor(dados["code"], estado["referencias"], programas_proibidos, estado["reservados"])
            todas = leitor.ler()
            if leitor.mexe:
                exigir(pode_mexer(raiz), "a Camada 1 já selou: mexer exige a hora do dono em `.delta-11/tela-liberada.md`, ainda válida. Observar continua liberado.")
            novas = {k: v for k, v in todas.items() if k not in estado["referencias"]}
            if novas:
                exigir(not estado["reset_incerto"], "reset ainda não confirmado pelo programa; referências continuam revogadas.")
                exigir(estado["pendente"] is None, "há chamada sem resultado confirmado; use js_reset antes de tentar novas referências.")
            estado["reservados"] = sorted(set(estado["reservados"]) | set(novas))
        if novas or nome == "js_reset":
            estado["pendente"] = {"id": chamada, "dados": resumo_dados(dados), "nome": nome, "novas": novas, "quando": time.time()}


def resultado_comprova_sucesso(resposta):
    """MCP com isError explicitamente falso; formato desconhecido nunca confirma.

Texto que anuncia erro também não confirma, mesmo que um transporte o
embrulhe como sucesso. Ausência de prova só exige reselecionar/resetar.
"""
    if not isinstance(resposta, dict) or resposta.get("isError") is not False or "error" in resposta:
        return False
    conteudos = resposta.get("content")
    if not isinstance(conteudos, list) or not conteudos:
        return False
    for bloco in conteudos:
        if not isinstance(bloco, dict) or bloco.get("type") not in {"text", "image"}:
            return False
        if bloco["type"] == "text":
            if not isinstance(bloco.get("text"), str) or re.search(r"(?:^|\n)\s*(?:Error\b|[A-Za-z]*Error:|Exception\b|Traceback\b|Tool execution failed)", bloco["text"], re.I):
                return False
    return True


def registrar_resultado(pedido: dict, raiz: Path, aqui: Path) -> None:
    """PostToolUse oficial: confirma apenas o mesmo pedido pendente, sem reexecutar JS."""
    if pedido.get("evento") != "depois" or pedido.get("ferramenta") not in {"mcp__cua_repl__js", "mcp__cua_repl__js_reset"}:
        return
    chave = identidade(pedido, raiz)
    with estado_guardado(aqui / "vivos" / "cua-repl", chave) as estado:
        pendente = estado["pendente"]
        if not pendente or not isinstance(pedido.get("dados"), dict):
            return
        if (pedido.get("tool_use_id") != pendente["id"] or resumo_dados(pedido["dados"]) != pendente["dados"]
                or pedido["ferramenta"] != "mcp__cua_repl__" + pendente["nome"]):
            return
        idade = time.time() - pendente["quando"]
        if 0 <= idade <= 600 and resultado_comprova_sucesso(pedido.get("tool_response")):
            if pendente["nome"] == "js_reset":
                estado.update(estado_vazio())
            else:
                estado["referencias"].update(pendente["novas"])
        estado["pendente"] = None
