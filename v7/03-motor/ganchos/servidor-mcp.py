#!/usr/bin/env python3
"""Servidor do Delta-11 v7 (MCP por stdio): as ferramentas de trabalho dos agentes, com a trava e a caixa do Delta-11 dentro.

O que protege o projeto não pode depender do vigia de cada programa de agentes (o do Codex deixa passar quando
quebram). Este servidor é a porta por onde o terminal e os arquivos passam: ele confere cada pedido na mesma trava dos
vigias (trava.py, a função `conferir`, com o mesmo lugares.json) e RECUSA o que ela não libera. A recusa volta como resultado
de ferramenta com `isError: true` e a mesma frase que a trava dá. Qualquer erro inesperado também recusa (falha fechada).

Protocolo: MCP, JSON-RPC 2.0, uma mensagem por linha na entrada e na saída (initialize, notifications/initialized, ping,
tools/list, tools/call). Só a biblioteca padrão do Python.

Ferramentas: ler, buscar, listar (conferidas como Read, Grep e Glob), escrever, editar (como Write e Edit), terminal (como
Bash; o comando roda dentro da caixa do papel), esteira (`sh esteira <argumentos>`, fora da caixa, como a trava confere),
caixa_do_produto, relogio e, só no Mac, tela_do_app.

Quem pede (o papel): `--carimbo`. Cada chamada traz o campo `carimbo` (carimbo.py): um código assinado pelo vigia com a chave
do produto, que o servidor lê uma vez, ao subir, de ~/.delta-11/chaves/<id-do-produto>. Cada carimbo vale uma vez só.
Sem papel confirmado, o servidor recusa tudo.
A pasta do produto é a de quem tem este arquivo (.claude/hooks/delta-11/ dentro dela); `--raiz <pasta>` só para os pulsos.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
NOME = "delta11"
VERSAO_DO_SERVIDOR = "0.1.0"
VERSOES_DO_PROTOCOLO = ("2025-06-18", "2025-03-26", "2024-11-05")
PROGRAMA_COMUM = "claude-code"  # o motor comum mora em .claude/hooks/delta-11/ e fala o pedido comum (os tradutores dos outros programas entram depois)
LIMITE_DA_LEITURA = 1_000_000  # bytes que `ler` e `editar` aceitam
LINHAS_POR_PADRAO = 2000
MAXIMO_DA_BUSCA = 500
ARQUIVOS_NA_BUSCA = 20000
SAIDA_MAXIMA = 60_000  # caracteres de saída de um comando que voltam ao agente
TEMPO_PADRAO, TEMPO_MAXIMO = 120, 600
# A esteira e a caixa do produto somam passos (tipos, milhares de testes, a sentinela, as fotos): num produto grande a soma passou de 600 s e o
# servidor encerrava a esteira no meio, sem recibo (defeito do Delta-11 #1, 14/12). O teto delas é o mesmo que o conector já dá (`tool_timeout_sec`).
TEMPO_DA_ESTEIRA = 3600
FOLGA_PARA_O_RECIBO = 20  # passado o tempo, o aviso de encerrar vem primeiro; só depois desta folga o processo é morto
# O terminal dos agentes nunca vê as chaves das IAs que estiverem no ambiente.
# Só as chaves de IA conhecidas saem; o resto do ambiente (inclusive as variáveis do próprio produto) fica como está.
CHAVES_DE_IA = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "MINIMAX_API_KEY", "MOONSHOT_API_KEY", "KIMI_API_KEY", "DEEPSEEK_API_KEY", "ZHIPU_API_KEY",
                "ZAI_API_KEY", "KILO_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "GOOGLE_GENERATIVE_AI_API_KEY", "MISTRAL_API_KEY", "GROQ_API_KEY", "XAI_API_KEY",
                "TOGETHER_API_KEY", "FIREWORKS_API_KEY", "CEREBRAS_API_KEY",
                "KIMI_MODEL_API_KEY")


def sem_chaves_de_ia(ambiente: dict) -> dict:
    return {nome: valor for nome, valor in ambiente.items() if nome not in CHAVES_DE_IA}


PASTAS_FORA_DA_BUSCA = {".git", "node_modules", "__pycache__"}


def carregar(nome: str, arquivo: Path):
    especificacao = importlib.util.spec_from_file_location(nome, arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def carregar_sistemas():
    for pasta in (AQUI / "sistemas", AQUI.parent / "sistemas"):
        if (pasta / "__init__.py").is_file():
            return carregar("sistemas", pasta / "__init__.py")
    raise FileNotFoundError("falta a gaveta do sistema (sistemas/) ao lado do servidor: o motor do Delta-11 não está instalado por inteiro")


trava = carregar("trava_do_servidor", AQUI / "trava.py")
carimbo = carregar("carimbo_do_servidor", AQUI / "carimbo.py")
trava.motor.PROGRAMA_DITO = PROGRAMA_COMUM  # a trava pergunta ao tradutor onde ficam as conversas gravadas, etc.: não há gancho para dizer
SISTEMAS = carregar_sistemas()
caixa = carregar("caixa_do_servidor", AQUI / "caixa-do-produto.py")


class Recusado(Exception):
    """O pedido não passa; o texto é a frase inteira que volta ao agente."""


def recusar(motivo: str) -> Recusado:
    return Recusado(trava.frase_da_recusa(motivo))


def texto_de(argumentos: dict, nome: str, obrigatorio: bool = True, padrao: str = "") -> str:
    valor = argumentos.get(nome, None)
    if valor is None:
        if obrigatorio:
            raise ValueError(f"falta o argumento `{nome}`")
        return padrao
    if not isinstance(valor, str):
        raise ValueError(f"o argumento `{nome}` é um texto")
    return valor


def inteiro_de(argumentos: dict, nome: str, padrao: int, minimo: int, maximo: int) -> int:
    valor = argumentos.get(nome, None)
    if valor is None:
        return padrao
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ValueError(f"o argumento `{nome}` é um número inteiro")
    return max(minimo, min(maximo, valor))


def lista_de_textos(argumentos: dict, nome: str) -> list[str]:
    valor = argumentos.get(nome, None)
    if valor is None:
        return []
    if not isinstance(valor, list) or not all(isinstance(x, str) for x in valor):
        raise ValueError(f"o argumento `{nome}` é uma lista de textos")
    return valor


def argumento_do_terminal(texto: str) -> str:
    """Um argumento no jeito que a trava aceita na linha da esteira, da caixa e da tela: solto, ou entre aspas simples."""
    if texto and re.fullmatch(r"[^\s;&|<>`$()'\"]+", texto):
        return texto
    if "'" in texto or "\n" in texto or "\0" in texto:
        raise ValueError(f"o argumento {texto[:40]!r} não cabe na linha que a trava confere (aspa simples ou quebra de linha)")
    return f"'{texto}'"


def esquema(propriedades: dict, obrigatorias: list[str]) -> dict:
    return {"type": "object", "properties": propriedades, "required": obrigatorias}


PASTA = {"type": "string", "description": "A pasta em que o pedido roda: a raiz do produto (padrão) ou a cópia de uma candidata (.claude/worktrees/<cópia>)."}
TEXTO_DO_CARIMBO = {"type": "string", "description": "Preenchido pelo vigia do programa de agentes. Não escreva."}


def ferramentas_do_servidor(com_carimbo: bool, no_mac: bool) -> list[dict]:
    so_le = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
    muda = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
    lista = [
        {"name": "ler", "description": "Lê um arquivo de texto do produto (a trava confere quem pode ler cada lugar).", "annotations": so_le,
         "inputSchema": esquema({"caminho": {"type": "string"}, "inicio": {"type": "integer", "description": "primeira linha (a partir de 1)"},
                                 "limite": {"type": "integer", "description": f"quantas linhas (padrão {LINHAS_POR_PADRAO})"}, "pasta": PASTA}, ["caminho"])},
        {"name": "buscar", "description": "Procura um texto (expressão regular) nos arquivos de uma pasta. Cada arquivo achado é conferido pela trava: o que o papel não lê não aparece.",
         "annotations": so_le,
         "inputSchema": esquema({"padrao": {"type": "string"}, "caminho": {"type": "string", "description": "pasta ou arquivo (padrão: a pasta do pedido)"},
                                 "glob": {"type": "string", "description": "só os arquivos com este nome (ex.: *.js)"}, "ignorar_maiusculas": {"type": "boolean"},
                                 "limite": {"type": "integer"}, "pasta": PASTA}, ["padrao"])},
        {"name": "listar", "description": "Lista arquivos por um padrão de nome (ex.: src/**/*.js). Cada resultado é conferido pela trava.", "annotations": so_le,
         "inputSchema": esquema({"padrao": {"type": "string"}, "caminho": {"type": "string"}, "pasta": PASTA}, ["padrao"])},
        {"name": "escrever", "description": "Escreve um arquivo inteiro (cria, ou troca o que existe). A trava confere em quais lugares o papel escreve.", "annotations": muda,
         "inputSchema": esquema({"caminho": {"type": "string"}, "conteudo": {"type": "string"}, "pasta": PASTA}, ["caminho", "conteudo"])},
        {"name": "editar", "description": "Troca um trecho de um arquivo que já existe: o texto antigo tem de aparecer uma vez só (ou use `todos`).", "annotations": muda,
         "inputSchema": esquema({"caminho": {"type": "string"}, "antigo": {"type": "string"}, "novo": {"type": "string"}, "todos": {"type": "boolean"},
                                 "pasta": PASTA}, ["caminho", "antigo", "novo"])},
        {"name": "terminal", "description": "Roda um comando no terminal, dentro da caixa do papel: grava só no produto, nunca em .git/, .delta-11/ nem .claude/, e não lê segredos. "
                                            "A trava confere o comando como confere o Bash.", "annotations": muda,
         "inputSchema": esquema({"comando": {"type": "string"}, "pasta": PASTA, "tempo_limite": {"type": "integer", "description": f"segundos (padrão {TEMPO_PADRAO}, no máximo {TEMPO_MAXIMO}; a esteira e a caixa do produto: até {TEMPO_DA_ESTEIRA})"}}, ["comando"])},
        {"name": "esteira", "description": "Entrega à esteira: roda `sh esteira <argumentos>` na raiz, fora da caixa. O primeiro argumento é o nome do papel; depois, os arquivos. "
                                         "O CRONOS a usa também para pedir a cópia de uma candidata: `[\"cronos\", \"--nova-copia\", \"<nome>\"]` devolve o caminho `.claude/worktrees/<nome>`; e para ver o trabalho parado na mesa, sem entregar nada: `[\"cronos\", \"--na-mesa\"]`; para pôr para dentro as entregas que o Inspetor aprovou: `[\"cronos\", \"--entrar-aprovadas\"]`; "
                                         "e, com a Camada 6 ou 7 aberta, para pedir a auditoria da camada: `[\"auditoria\"]`, sozinho.", "annotations": muda,
         "inputSchema": esquema({"argumentos": {"type": "array", "items": {"type": "string"}}, "pasta": PASTA, "tempo_limite": {"type": "integer"}}, ["argumentos"])},
        {"name": "caixa_do_produto", "description": "Roda o produto (testes, navegador de teste, servidor, banco) pela caixa do produto: `caixa-do-produto.py <argumentos>`. Quem tem o terminal vigiado começa por `olhar`.",
         "annotations": muda, "inputSchema": esquema({"argumentos": {"type": "array", "items": {"type": "string"}}, "pasta": PASTA, "tempo_limite": {"type": "integer"}}, ["argumentos"])},
        {"name": "relogio", "description": "A hora agora, a qualquer papel (a da linha Atualizado), e o que o relógio do motor diria a este papel: (ao ATLAS e ao CRONOS) o trabalho do time e o estado dos CRONOS.", "annotations": so_le,
         "inputSchema": esquema({"pasta": PASTA}, [])},
    ]
    if no_mac:
        lista.append({"name": "tela_do_app", "description": "Ver e usar a janela do app de Mac do produto (só o Revisor, na hora que o dono libera): `tela-do-app.py <ação> [texto]`.",
                      "annotations": muda, "inputSchema": esquema({"argumentos": {"type": "array", "items": {"type": "string"}}, "pasta": PASTA, "tempo_limite": {"type": "integer"}}, ["argumentos"])})
    if com_carimbo:
        for ferramenta in lista:
            ferramenta["inputSchema"]["properties"][carimbo.CAMPO] = TEXTO_DO_CARIMBO
    return lista


class Servidor:
    def __init__(self, raiz: Path, papel_fixo: str, por_carimbo: bool):
        self.raiz = raiz.resolve()
        self.papel_fixo = papel_fixo.lower()
        self.por_carimbo = por_carimbo
        self.usados: set = set()
        self.chave: bytes | None = None
        self.sem_chave = ""
        self.sessao = os.environ.get("DELTA11_SESSAO") or f"servidor-{os.getpid()}"
        self.sistema = SISTEMAS.qual()
        self.trancados: set = set()  # pastas com a tranca do Windows gravada na sessão atual
        self.armazens_prontos: set = set()  # armazéns de bibliotecas já criados e liberados à conta do cercado na sessão atual
        self.armazens_recusados: set = set()  # armazéns recusados na sessão atual. O terminal segue sem eles e avisa uma vez
        if por_carimbo:  # a chave é lida UMA vez, ao subir; nenhuma chamada a lê de novo
            try:
                self.chave = carimbo.ler_chave(carimbo.id_do_produto(self.raiz))
            except carimbo.ChaveIndisponivel as erro:
                self.sem_chave = str(erro)
                print(f"servidor do Delta-11: {erro}; todo pedido será recusado.", file=sys.stderr)
        self.ferramentas = ferramentas_do_servidor(por_carimbo, self.sistema == "mac")
        self.nomes = {f["name"] for f in self.ferramentas}

    # ---------- o protocolo ----------

    def tratar(self, mensagem: object) -> dict | None:
        """Uma mensagem JSON-RPC: a resposta, ou None (notificação, que não se responde)."""
        if not isinstance(mensagem, dict) or mensagem.get("jsonrpc") != "2.0":
            return {"jsonrpc": "2.0", "id": mensagem.get("id") if isinstance(mensagem, dict) else None, "error": {"code": -32600, "message": "pedido inválido"}}
        metodo, ident, parametros = mensagem.get("method"), mensagem.get("id"), mensagem.get("params") or {}
        if "id" not in mensagem:
            return None  # notificação (notifications/initialized, cancelamentos...): sem resposta
        if not isinstance(metodo, str) or not isinstance(parametros, dict):
            return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32600, "message": "pedido inválido"}}
        if metodo == "initialize":
            pedida = parametros.get("protocolVersion")
            return self.resposta(ident, {"protocolVersion": pedida if pedida in VERSOES_DO_PROTOCOLO else VERSOES_DO_PROTOCOLO[0],
                                         "capabilities": {"tools": {"listChanged": False}},
                                         "serverInfo": {"name": NOME, "version": VERSAO_DO_SERVIDOR},
                                         "instructions": "Ferramentas de trabalho do Delta-11: cada pedido passa pela trava; o que ela não libera volta como erro, com o motivo."})
        if metodo == "ping":
            return self.resposta(ident, {})
        if metodo == "tools/list":
            return self.resposta(ident, {"tools": self.ferramentas})
        if metodo == "tools/call":
            nome, argumentos = parametros.get("name"), parametros.get("arguments") or {}
            if nome not in self.nomes:
                return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32602, "message": f"ferramenta desconhecida: {nome}"}}
            return self.resposta(ident, self.chamar(nome, argumentos))
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"método desconhecido: {metodo}"}}

    @staticmethod
    def resposta(ident, resultado: dict) -> dict:
        return {"jsonrpc": "2.0", "id": ident, "result": resultado}

    @staticmethod
    def resultado(texto: str, erro: bool = False) -> dict:
        return {"content": [{"type": "text", "text": texto}], "isError": erro}

    def chamar(self, nome: str, argumentos: object) -> dict:
        """Uma chamada de ferramenta. Nunca levanta: recusa, erro de uso ou defeito voltam como resultado com isError."""
        try:
            if not isinstance(argumentos, dict):
                raise ValueError("os argumentos da ferramenta são um objeto")
            papel, limpos = self.confirmar_o_papel(nome, argumentos)
            try:
                trava.reg.anotar_sono()
            except OSError:
                pass
            return self.resultado(getattr(self, "ferramenta_" + nome)(papel, limpos) or "(sem saída)")
        except Recusado as recusa:
            return self.resultado(str(recusa), True)
        except ValueError as erro:
            return self.resultado(f"uso errado de {nome}: {erro}", True)
        except BaseException as erro:  # qualquer defeito recusa: o servidor nunca falha aberto
            if isinstance(erro, (KeyboardInterrupt, SystemExit)):
                raise
            return self.resultado(trava.frase_da_recusa(f"defeito no servidor do Delta-11 ({type(erro).__name__}: {erro})."), True)

    def confirmar_o_papel(self, ferramenta: str, argumentos: dict) -> tuple[str, dict]:
        """O papel de quem pede, ou Recusado. Sem papel confirmado, nada passa."""
        limpos = {k: v for k, v in argumentos.items() if k != carimbo.CAMPO}
        if self.papel_fixo:
            return self.papel_fixo, limpos
        if not self.por_carimbo:
            raise recusar("este servidor não sabe de qual papel é o pedido (sem --carimbo): sem papel confirmado, nada passa.")
        if self.chave is None:
            raise recusar(f"sem papel confirmado: o servidor não tem a chave do produto ({self.sem_chave}).")
        if carimbo.CAMPO not in argumentos:
            raise recusar("sem papel confirmado: o pedido não traz o carimbo do vigia. Sem o vigia rodando (pasta não confiável, vigias não aprovados), o servidor não trabalha.")
        try:
            return carimbo.conferir_carimbo(self.chave, argumentos[carimbo.CAMPO], ferramenta, limpos, self.usados), limpos
        except carimbo.CarimboInvalido as erro:
            raise recusar(f"sem papel confirmado: {erro}.")

    # ---------- a conferência (a trava dos vigias) ----------

    def pasta_do_pedido(self, argumentos: dict) -> Path:
        pasta = texto_de(argumentos, "pasta", obrigatorio=False)
        if not pasta:
            return self.raiz
        p = Path(pasta).expanduser()
        return (p if p.is_absolute() else self.raiz / p).resolve()

    def conferir(self, papel: str, ferramenta: str, dados: dict, arquivos: list[str], pasta: Path) -> None:
        """A trava dos vigias (trava.conferir): a mesma frase, devolvida como recusa."""
        pedido = {"motor": "servidor", "evento": "antes", "papel": papel, "agente_id": "", "sessao": self.sessao, "pasta": str(pasta),
                  "ferramenta": ferramenta, "dados": dados, "arquivos": arquivos, "origem": "", "conversa": "", "conversa_do_agente": ""}
        frase = trava.conferir(pedido, self.raiz)
        if frase:
            raise Recusado(frase)

    @staticmethod
    def resolver(caminho: str, pasta: Path) -> Path:
        """Como a trava resolve o caminho de um pedido (o que ela conferiu é o que o servidor abre)."""
        p = Path(caminho).expanduser()
        return (p if p.is_absolute() else pasta / p).resolve()

    # ---------- arquivos ----------

    def ferramenta_ler(self, papel: str, a: dict) -> str:
        caminho, pasta = texto_de(a, "caminho"), self.pasta_do_pedido(a)
        self.conferir(papel, "Read", {"file_path": caminho}, [], pasta)
        alvo = self.resolver(caminho, pasta)
        if alvo.is_dir():
            raise ValueError(f"{caminho} é uma pasta: use `listar`")
        if not alvo.is_file():
            raise ValueError(f"{caminho} não existe")
        if alvo.stat().st_size > LIMITE_DA_LEITURA * 20:
            raise ValueError(f"{caminho} é grande demais para ler de uma vez")
        bruto = alvo.read_bytes()
        if b"\0" in bruto[:8000]:
            raise ValueError(f"{caminho} não é um arquivo de texto")
        linhas = bruto.decode("utf-8", errors="replace").splitlines(keepends=True)
        inicio = inteiro_de(a, "inicio", 1, 1, 10**9)
        limite = inteiro_de(a, "limite", LINHAS_POR_PADRAO, 1, 20000)
        trecho = linhas[inicio - 1:inicio - 1 + limite]
        corpo = "".join(trecho)
        if len(corpo) > LIMITE_DA_LEITURA:
            corpo = corpo[:LIMITE_DA_LEITURA]
        if inicio - 1 + limite < len(linhas) or inicio > 1:
            corpo += f"\n[linhas {inicio} a {inicio - 1 + len(trecho)} de {len(linhas)}; use `inicio` e `limite` para ver o resto]"
        return corpo

    def ferramenta_escrever(self, papel: str, a: dict) -> str:
        caminho, conteudo, pasta = texto_de(a, "caminho"), texto_de(a, "conteudo"), self.pasta_do_pedido(a)
        self.conferir(papel, "Write", {"file_path": caminho, "content": conteudo}, [caminho], pasta)
        alvo = self.resolver(caminho, pasta)
        if alvo.is_dir():
            raise ValueError(f"{caminho} é uma pasta")
        alvo.parent.mkdir(parents=True, exist_ok=True)
        existia = alvo.exists()
        alvo.write_bytes(conteudo.encode("utf-8"))
        return f"{'arquivo trocado' if existia else 'arquivo criado'}: {caminho} ({len(conteudo.encode('utf-8'))} bytes)"

    def ferramenta_editar(self, papel: str, a: dict) -> str:
        caminho, antigo, novo, pasta = texto_de(a, "caminho"), texto_de(a, "antigo"), texto_de(a, "novo"), self.pasta_do_pedido(a)
        self.conferir(papel, "Edit", {"file_path": caminho, "old_string": antigo, "new_string": novo}, [caminho], pasta)
        alvo = self.resolver(caminho, pasta)
        if not alvo.is_file():
            raise ValueError(f"{caminho} não existe: para criar um arquivo, use `escrever`")
        if not antigo:
            raise ValueError("o texto antigo está vazio")
        if antigo == novo:
            raise ValueError("o texto novo é igual ao antigo")
        if alvo.stat().st_size > LIMITE_DA_LEITURA * 20:
            raise ValueError(f"{caminho} é grande demais para editar")
        conteudo = alvo.read_bytes().decode("utf-8")
        vezes = conteudo.count(antigo)
        if vezes == 0:
            raise ValueError(f"o texto antigo não aparece em {caminho}")
        if vezes > 1 and a.get("todos") is not True:
            raise ValueError(f"o texto antigo aparece {vezes} vezes em {caminho}: dê mais contexto, ou use `todos`")
        alvo.write_bytes(conteudo.replace(antigo, novo).encode("utf-8"))
        return f"arquivo editado: {caminho} ({vezes} troca{'s' if vezes > 1 else ''})"

    def pode_ler(self, papel: str, arquivo: Path, pasta: Path) -> bool:
        """O papel pode ler este arquivo? A mesma conferência da ferramenta de ler (cada arquivo achado passa por ela)."""
        pedido = {"motor": "servidor", "evento": "antes", "papel": papel, "agente_id": "", "sessao": self.sessao, "pasta": str(pasta),
                  "ferramenta": "Read", "dados": {"file_path": str(arquivo)}, "arquivos": [], "origem": "", "conversa": "", "conversa_do_agente": ""}
        return trava.conferir(pedido, self.raiz) is None

    def ferramenta_buscar(self, papel: str, a: dict) -> str:
        padrao, pasta = texto_de(a, "padrao"), self.pasta_do_pedido(a)
        caminho = texto_de(a, "caminho", obrigatorio=False)
        filtro = texto_de(a, "glob", obrigatorio=False)
        limite = inteiro_de(a, "limite", 200, 1, MAXIMO_DA_BUSCA)
        try:
            regex = re.compile(padrao, re.IGNORECASE if a.get("ignorar_maiusculas") is True else 0)
        except re.error as erro:
            raise ValueError(f"o padrão não é uma expressão regular: {erro}")
        dados = {"pattern": padrao}
        if caminho:
            dados["path"] = caminho
        self.conferir(papel, "Grep", dados, [], pasta)
        alvo = self.resolver(caminho, pasta) if caminho else pasta
        achados: list[str] = []
        omitidos = vistos = 0
        truncou = False
        for arquivo in self.arquivos_sob(alvo):
            if filtro and not (Path(arquivo).match(filtro) or Path(arquivo).name == filtro):
                continue
            vistos += 1
            if vistos > ARQUIVOS_NA_BUSCA:
                truncou = True
                break
            if not self.pode_ler(papel, arquivo, pasta):  # a busca não é um atalho para ler o que a trava proíbe
                omitidos += 1
                continue
            try:
                if arquivo.stat().st_size > LIMITE_DA_LEITURA * 5:
                    continue
                bruto = arquivo.read_bytes()
            except OSError:
                continue
            if b"\0" in bruto[:8000]:
                continue
            for n, linha in enumerate(bruto.decode("utf-8", errors="replace").splitlines(), 1):
                if regex.search(linha):
                    try:
                        nome = arquivo.relative_to(self.raiz).as_posix()
                    except ValueError:
                        nome = str(arquivo)
                    achados.append(f"{nome}:{n}:{linha[:300]}")
                    if len(achados) >= limite:
                        truncou = True
                        break
            if len(achados) >= limite:
                break
        rodape = []
        if truncou:
            rodape.append(f"[parei em {len(achados)} linhas ou {ARQUIVOS_NA_BUSCA} arquivos: busque numa pasta mais funda]")
        if omitidos:
            rodape.append(f"[{omitidos} arquivo(s) omitido(s): a trava não deixa este papel lê-los]")
        return "\n".join(achados + rodape) if achados or rodape else "nada encontrado"

    @staticmethod
    def arquivos_sob(alvo: Path):
        if alvo.is_file():
            yield alvo
            return
        for pasta, subpastas, nomes in os.walk(alvo, followlinks=False):
            subpastas[:] = sorted(s for s in subpastas if s not in PASTAS_FORA_DA_BUSCA)
            for nome in sorted(nomes):
                yield Path(pasta) / nome

    def ferramenta_listar(self, papel: str, a: dict) -> str:
        padrao, pasta = texto_de(a, "padrao"), self.pasta_do_pedido(a)
        caminho = texto_de(a, "caminho", obrigatorio=False)
        dados = {"pattern": padrao}
        if caminho:
            dados["path"] = caminho
        self.conferir(papel, "Glob", dados, [], pasta)
        alvo = self.resolver(caminho, pasta) if caminho else pasta
        if Path(padrao).is_absolute():
            raise ValueError("o padrão é relativo à pasta (sem / no começo)")
        try:
            achados = sorted(alvo.glob(padrao))
        except (NotImplementedError, ValueError) as erro:
            raise ValueError(f"o padrão não vale: {erro}")
        saida, omitidos = [], 0
        for arquivo in achados:
            if not self.pode_ler(papel, arquivo, pasta):
                omitidos += 1
                continue
            try:
                saida.append(arquivo.relative_to(self.raiz).as_posix())
            except ValueError:
                saida.append(str(arquivo))
            if len(saida) >= MAXIMO_DA_BUSCA:
                saida.append(f"[parei em {MAXIMO_DA_BUSCA}: use um padrão mais específico]")
                break
        if omitidos:
            saida.append(f"[{omitidos} resultado(s) omitido(s): a trava não deixa este papel lê-los]")
        return "\n".join(saida) if saida else "nenhum arquivo"

    # ---------- o terminal ----------

    def ferramenta_terminal(self, papel: str, a: dict) -> str:
        comando = texto_de(a, "comando")
        cru = trava.sem_marcas_de_aspas(comando)
        if trava.CHAMA_A_ESTEIRA.search(cru) or trava.CHAMA_A_CAIXA.search(cru) or trava.CHAMA_AS_PORTAS.search(cru):  # a esteira, a caixa e as portas do ATLAS pelo terminal têm o teto da ferramenta da esteira
            return self.rodar(papel, comando, self.pasta_do_pedido(a), inteiro_de(a, "tempo_limite", TEMPO_DA_ESTEIRA, 1, TEMPO_DA_ESTEIRA))
        return self.rodar(papel, comando, self.pasta_do_pedido(a), inteiro_de(a, "tempo_limite", TEMPO_PADRAO, 1, TEMPO_MAXIMO))

    def ferramenta_esteira(self, papel: str, a: dict) -> str:
        palavras = " ".join(argumento_do_terminal(x) for x in lista_de_textos(a, "argumentos"))
        return self.rodar(papel, "sh esteira " + palavras, self.pasta_do_pedido(a), inteiro_de(a, "tempo_limite", TEMPO_DA_ESTEIRA, 1, TEMPO_DA_ESTEIRA))

    def ferramenta_caixa_do_produto(self, papel: str, a: dict) -> str:
        palavras = " ".join(argumento_do_terminal(x) for x in lista_de_textos(a, "argumentos"))
        return self.rodar(papel, trava_caixa() + " " + palavras, self.pasta_do_pedido(a), inteiro_de(a, "tempo_limite", TEMPO_DA_ESTEIRA, 1, TEMPO_DA_ESTEIRA))

    def ferramenta_tela_do_app(self, papel: str, a: dict) -> str:
        if self.sistema != "mac":
            raise recusar("a tela do app só existe no Mac.")
        palavras = " ".join(argumento_do_terminal(x) for x in lista_de_textos(a, "argumentos"))
        return self.rodar(papel, trava_tela() + " " + palavras, self.pasta_do_pedido(a), inteiro_de(a, "tempo_limite", TEMPO_PADRAO, 1, TEMPO_MAXIMO))

    def ferramenta_relogio(self, papel: str, a: dict) -> str:
        pasta = self.pasta_do_pedido(a)
        if papel not in self.mapa()["agentes"]:  # um papel que o mapa não conhece nem chega ao relógio
            raise recusar(f"o papel '{papel}' não existe no mapa da trava.")
        evento = {"hook_event_name": "PostToolUse", "agent_type": papel, "agent_id": "", "session_id": self.sessao, "cwd": str(pasta),
                  "tool_name": "relogio", "tool_input": {}}
        ambiente = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.raiz)}
        feito = subprocess.run([sys.executable, "-I", "-B", str(AQUI / "relogio.py"), PROGRAMA_COMUM], input=json.dumps(evento), capture_output=True,
                               text=True, encoding="utf-8", env=ambiente, timeout=60)
        # A hora vai a qualquer papel, antes do aviso (a issue #13: quem tem terminal ficava sem hora quando a trava recusava o `date` no Windows).
        hora = "Hora agora (motor do Delta-11): " + time.strftime("%Y-%m-%d %H:%M")
        try:
            return hora + "\n\n" + json.loads(feito.stdout)["hookSpecificOutput"]["additionalContext"]
        except (ValueError, KeyError, TypeError):
            return hora

    def mapa(self) -> dict:
        return json.loads((AQUI / "lugares.json").read_text(encoding="utf-8"))

    def rodar(self, papel: str, comando: str, pasta: Path, tempo: int) -> str:
        """O terminal: a trava confere o comando como o Bash; a esteira, a caixa do produto e a tela do app rodam fora da caixa (como o
        Claude Code as põe fora da caixa de areia); o resto roda dentro da caixa do papel."""
        if self.sistema == "windows":  # Etapa 3W: no Windows o terminal é o PowerShell, dentro do cercado (srt)
            return self.rodar_no_windows(papel, comando, pasta, tempo)
        self.conferir(papel, "Bash", {"command": comando}, [], pasta)
        terminal = self.mapa()["agentes"][papel]["terminal"]
        nova_copia = bool(trava.NOVA_COPIA.fullmatch(comando.strip())) or comando.strip() == "sh esteira cronos --na-mesa"  # Cópias pela esteira e o trabalho parado na mesa (issue #22), no Codex: o CRONOS tem o terminal vigiado, que não chama a esteira; a trava acabou de conferir este pedido
        if terminal not in ("livre", "vigiado") and not nova_copia:
            raise recusar(f"o {papel} não tem terminal: quem constrói roda o produto; o ATLAS e o CRONOS olham pelo terminal vigiado; os outros pedem a quem tem.")
        cru = trava.sem_marcas_de_aspas(comando)
        copias = self.raiz / ".claude" / "worktrees"
        base = copias / trava.relativo(pasta, copias).split("/")[0] if trava.dentro(pasta, copias) and not trava.dentro(copias, pasta) else self.raiz
        principal, git = caixa.pasta_principal(self.raiz)
        self.conferir_o_sistema(principal)
        fora_da_caixa = None
        if trava.CHAMA_A_ESTEIRA.search(cru) and comando.strip() != "sh -n esteira":
            if not trava.ESTEIRA_SOZINHA.fullmatch(comando.strip()):
                raise recusar("rode a esteira sozinha na linha.")
            fora_da_caixa = shlex.split(comando.strip())
        elif trava.CHAMA_A_CAIXA.search(cru):
            if not re.fullmatch(re.escape(self.mapa()["caixa_do_produto"]) + r"(?: " + trava.ARGUMENTO + r")+", comando.strip()):
                raise recusar("rode a caixa do produto sozinha na linha.")
            fora_da_caixa = shlex.split(comando.strip())
            fora_da_caixa[0] = sys.executable
        elif trava.CHAMA_A_TELA.search(cru):
            if self.sistema != "mac" or not re.fullmatch(re.escape(self.mapa()["tela_do_app"]) + r"(?: " + trava.ARGUMENTO + r")+", comando.strip()):
                raise recusar("rode a tela do app sozinha na linha (e só no Mac).")
            fora_da_caixa = shlex.split(comando.strip())
            fora_da_caixa[0] = sys.executable
        elif trava.CHAMA_AS_PORTAS.search(cru):  # as portas do ATLAS: a trava acabou de conferir (só o ATLAS, sozinhas, na raiz, a do motor)
            fora_da_caixa = shlex.split(comando.strip())
            fora_da_caixa[0] = sys.executable
        ambiente = self.ambiente_do_comando()
        if fora_da_caixa is not None:
            return self.executar(fora_da_caixa, pasta, ambiente, tempo)
        return self.executar_na_caixa(comando, papel, terminal == "vigiado", pasta, base, principal, git, ambiente, tempo)

    def rodar_no_windows(self, papel: str, comando: str, pasta: Path, tempo: int) -> str:
        """O terminal do Windows (Etapa 3W): a trava confere o comando como PowerShell (o leitor oficial dele); o comando roda no PowerShell
        dentro do cercado (`srt`), com a tranca do `#840` gravada nas pastas protegidas e o temporário e os caches numa pasta liberada do
        produto, fora do git. A esteira roda fora do cercado (como o Claude Code a põe fora da caixa de areia); da caixa do produto, só os
        programas do motor (`CAIXA_NO_WINDOWS`: a conferência, o fruto...), também fora dele; a tela do app é do Mac. Sem o cercado, o
        terminal não roda (falha fechada)."""
        self.conferir(papel, "PowerShell", {"command": comando}, [], pasta)
        terminal = self.mapa()["agentes"][papel]["terminal"]
        nova_copia = bool(trava.NOVA_COPIA.fullmatch(comando.strip())) or comando.strip() == "sh esteira cronos --na-mesa"  # Cópias pela esteira e o trabalho parado na mesa (issue #22), no Codex: o CRONOS tem o terminal vigiado, que não chama a esteira; a trava acabou de conferir este pedido
        if terminal not in ("livre", "vigiado") and not nova_copia:
            raise recusar(f"o {papel} não tem terminal: quem constrói roda o produto; o ATLAS e o CRONOS olham pelo terminal vigiado; os outros pedem a quem tem.")
        cru = trava.sem_marcas_de_aspas(comando)
        copias = self.raiz / ".claude" / "worktrees"
        base = copias / trava.relativo(pasta, copias).split("/")[0] if trava.dentro(pasta, copias) and not trava.dentro(copias, pasta) else self.raiz
        principal, _git = caixa.pasta_principal(self.raiz)
        self.conferir_o_sistema(principal)
        ambiente = self.ambiente_do_comando()
        if trava.CHAMA_A_ESTEIRA.search(cru) and comando.strip() != "sh -n esteira":
            if not trava.ESTEIRA_SOZINHA.fullmatch(comando.strip()):
                raise recusar("rode a esteira sozinha na linha (`sh esteira ...`).")
            # O texto do pedido continua `sh esteira ...` (é o que a trava confere, igual nos três sistemas); o que roda é o Python direto: no Windows não há `sh`.
            argv, ambiente_da_esteira = self.esteira_pelo_python(shlex.split(comando.strip())[2:], pasta, ambiente)
            return self.executar(argv, pasta, ambiente_da_esteira, tempo)
        if trava.CHAMA_AS_PORTAS.search(cru):  # as portas do ATLAS rodam fora do cercado, como a esteira (a trava já conferiu)
            return self.executar([sys.executable, *shlex.split(comando.strip())[1:]], pasta, ambiente, tempo)
        if trava.CHAMA_A_CAIXA.search(cru):
            # A issue #7: as páginas mandam rodar `caixa-do-produto.py olhar conferencia <X>`, `olhar fruto <N>`... No Windows, os programas do motor
            # que só leem ou preparam (os mesmos que no Mac rodam antes da caixa, sem ela) rodam fora do cercado, como a esteira; o produto não: ele roda no terminal, que já é o cercado.
            if not re.fullmatch(re.escape(self.mapa()["caixa_do_produto"]) + r"(?: " + trava.ARGUMENTO + r")+", comando.strip()):
                raise recusar("rode a caixa do produto sozinha na linha.")
            partes = shlex.split(comando.strip())
            pedido = partes[len(shlex.split(self.mapa()["caixa_do_produto"])):]
            pedido = pedido[1:] if pedido[:1] == ["olhar"] else pedido
            while pedido[:1] == ["--raiz"]:
                pedido = pedido[2:]
            if pedido[:1] and pedido[0] in CAIXA_NO_WINDOWS:
                return self.executar([sys.executable, *partes[1:]], pasta, ambiente, tempo)
            raise recusar("no Windows a caixa do produto roda só os programas do motor (" + ", ".join(sorted(CAIXA_NO_WINDOWS)) + "): o produto "
                          "(testes, servidor, montagem) roda direto no terminal, que já é o cercado (por exemplo, `npm test`).")
        if trava.CHAMA_A_TELA.search(cru):
            raise recusar("a tela do app é do Mac: no Windows o terminal já roda dentro do cercado.")
        win = SISTEMAS.carregar("windows")
        mapa = self.mapa()
        temporario = base / win.PASTA_TEMPORARIA
        temporario.mkdir(exist_ok=True)
        if base not in self.trancados:
            falhas = [t for t in win.trancar(base, win.gravacao_proibida(mapa, base)) if not t["passou"]]
            if falhas:
                raise recusar("não consegui gravar a tranca das pastas protegidas (" + falhas[0]["saida"][:160] + "): sem ela o terminal não roda.")
            self.trancados.add(base)
        # as proteções que nasceram depois (uma `.claude` num subpacote) também ficam seguras: a alça aberta é do servidor e vale enquanto ele vive
        falhas = [t for t in win.segurar_pastas(win.pastas_a_segurar(win.gravacao_proibida(mapa, base))) if not t["passou"]]
        if falhas:
            raise recusar("não consegui segurar as pastas protegidas (" + falhas[0]["saida"][:160] + "): sem isso o terminal não roda.")
        # O armazém único das bibliotecas (23/12): a conta do cercado grava nele (a pasta entra na lista do que o cercado deixa gravar, e só
        # assim: nenhuma permissão posta à mão), e o pnpm recebe o endereço pelo próprio comando.
        armazem = caixa.armazem_de_bibliotecas()
        aviso_do_armazem = ""
        if armazem is not None and armazem not in self.armazens_prontos and armazem not in self.armazens_recusados:
            # Quem dá a gravação do armazém é o cercado, e ele pode recusar a pasta (a casa numa unidade de rede, uma permissão posta à mão). O
            # terminal NÃO para por isso (23/12, a bateria do Windows): uma prova curta, uma vez por conversa; recusado, o pnpm guarda no lugar padrão dele.
            motivo = win.preparar_o_armazem(armazem)["saida"] or self.o_cercado_recusa_o_armazem(win, mapa, base, temporario, pasta, ambiente, armazem, terminal)
            if motivo:
                self.armazens_recusados.add(armazem)
                aviso_do_armazem = ("\n[aviso do Delta-11: o cercado do Windows não aceitou a pasta do armazém das bibliotecas (" + motivo + "). Nada "
                                    "quebrou: nesta conversa o pnpm guarda as bibliotecas no lugar padrão dele, fora do armazém; funciona igual, só pode ocupar mais espaço.]")
            else:
                self.armazens_prontos.add(armazem)
        if armazem not in self.armazens_prontos:
            armazem = None
        configuracao = win.configuracao_do_cercado(mapa, base, temporario, dominios=list(win.DOMINIOS_DO_TERMINAL), olhar=terminal == "vigiado",
                                                   gravar_tambem=[armazem] if armazem else None)
        try:
            codigo, saida = win.rodar_no_cercado(win.comando_do_powershell(comando, temporario, armazem=armazem), configuracao, pasta, tempo, ambiente=ambiente)
        except RuntimeError as erro:  # sem o pacote do cercado
            raise recusar(str(erro)) from erro
        if len(saida) > SAIDA_MAXIMA:
            saida = saida[:SAIDA_MAXIMA // 2] + f"\n[... {len(saida) - SAIDA_MAXIMA} caracteres a menos ...]\n" + saida[-SAIDA_MAXIMA // 2:]
        if codigo is None:
            raise Recusado(saida + f"\n[passou do tempo limite de {tempo} s e foi encerrado]")
        if codigo != 0:
            raise Recusado(saida + f"\n[saiu com código {codigo}]" + aviso_do_armazem)
        return saida + aviso_do_armazem

    @staticmethod
    def o_cercado_recusa_o_armazem(win, mapa: dict, base: Path, temporario: Path, pasta: Path, ambiente: dict, armazem: Path, terminal: str) -> str:
        """Roda um comando vazio no cercado com o armazém na lista do que se grava. Devolve "" se o cercado aceitou, ou o fim do que ele disse."""
        configuracao = win.configuracao_do_cercado(mapa, base, temporario, dominios=list(win.DOMINIOS_DO_TERMINAL), olhar=terminal == "vigiado", gravar_tambem=[armazem])
        try:
            codigo, saida = win.rodar_no_cercado(win.comando_do_powershell("exit 0", temporario, armazem=armazem), configuracao, pasta, 120, ambiente=ambiente)
        except RuntimeError as erro:
            return str(erro)[-300:]
        return "" if codigo == 0 else (" ".join(saida.split())[-300:] or f"saiu com código {codigo}")

    @staticmethod
    def esteira_pelo_python(argumentos: list[str], pasta: Path, ambiente: dict) -> tuple[list[str], dict]:
        """A esteira no Windows, sem `sh`: o mesmo que o `esteira` da raiz faz (esteira/esteira), em Python. Roda a versão do ÚLTIMO COMMIT do programa
        (`.claude/hooks/delta-11/esteira.py`): copia-a para um arquivo temporário `esteira-programa-*` e o roda isolado (`-I -B`), avisando-o por
        `DELTA11_ESTEIRA_COPIA` (ele mesmo apaga a cópia na partida); sem o programa no último commit, roda o da pasta; sem nenhum dos dois, recusa."""
        programa = ".claude/hooks/delta-11/esteira.py"
        no_commit = subprocess.run(["git", "cat-file", "-e", f"HEAD:{programa}"], cwd=pasta, capture_output=True, env={k: v for k, v in ambiente.items() if not k.startswith("GIT_")})
        if no_commit.returncode == 0:
            do_commit = subprocess.run(["git", "show", f"HEAD:{programa}"], cwd=pasta, capture_output=True, env={k: v for k, v in ambiente.items() if not k.startswith("GIT_")})
            if do_commit.returncode != 0:
                raise recusar("não consegui ler o programa da esteira (o último commit).")
            descritor, copia = tempfile.mkstemp(prefix="esteira-programa-", suffix=".py")
            with os.fdopen(descritor, "wb") as arquivo:
                arquivo.write(do_commit.stdout)
            return [sys.executable, "-I", "-B", copia, *argumentos], {**ambiente, "DELTA11_ESTEIRA_COPIA": copia, "PYTHONUTF8": "1"}
        if not (pasta / programa).is_file():
            raise recusar(f"não achei o programa da esteira ({programa}): o motor do Delta-11 não está instalado por inteiro.")
        return [sys.executable, "-I", "-B", programa, *argumentos], {**ambiente, "PYTHONUTF8": "1"}

    def conferir_o_sistema(self, principal: Path) -> None:
        """A pasta foi instalada em outro sistema? A mesma conferência da caixa do produto (falha fechada)."""
        erro = io.StringIO()
        with contextlib.redirect_stderr(erro):
            try:
                caixa.conferir_o_sistema_da_pasta(principal)
            except SystemExit:
                raise recusar(erro.getvalue().strip().removeprefix("caixa do produto: ")) from None

    def ambiente_do_comando(self) -> dict:
        ambiente = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.raiz)}
        try:  # o caminho de busca do terminal do dono (o instalador o guarda para os agentes acharem o Node)
            local = json.loads((self.raiz / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
            if isinstance(local.get("env", {}).get("PATH"), str):
                ambiente["PATH"] = local["env"]["PATH"]
        except (OSError, ValueError, AttributeError):
            pass
        return sem_chaves_de_ia(ambiente)

    def executar_na_caixa(self, comando: str, papel: str, olhar: bool, pasta: Path, base: Path, principal: Path, git: Path | None, ambiente: dict, tempo: int) -> str:
        if self.sistema not in ("mac", "linux"):
            raise recusar(f"a caixa do terminal deste sistema ({self.sistema}) não existe: o Delta-11 v7 roda no Mac, no Windows e no Linux. Sem caixa, o terminal não roda.")
        ambiente = caixa.ambiente_com_o_armazem(ambiente)  # o endereço do armazém das bibliotecas para o pnpm, e a pasta criada antes de a caixa fechar
        arquivos_privados = ()
        if papel == "atlas":
            arquivos_privados = tuple(lugar["fixo"] for lugar in self.mapa()["lugares"]
                                     if lugar["fixo"] in (".env", ".env.local") and not trava.pode_ler(papel, lugar))
        if self.sistema == "linux":  # 05/12: a caixa do Linux, o bubblewrap, com o desenho da do Mac
            linux = SISTEMAS.carregar("linux")
            if linux.preso_em_outra_caixa():
                raise recusar(caixa.PRESO)
            motivo = linux.motivo_sem_caixa()
            if motivo:
                raise recusar(f"sem a caixa do Linux, o terminal não roda ({motivo}).")
            prefixo = linux.comando_da_caixa(base, principal, git, olhar, [], mapa=self.mapa(), caches=caixa.caches_liberados(principal),
                                             temporarios=caixa.temporarios(), ataque=caixa.e_copia_de_ataque(base), arquivos_privados=arquivos_privados)
            interprete = "/bin/bash" if Path("/bin/bash").exists() else "/bin/sh"
            return self.executar([*prefixo, interprete, "-c", comando], pasta, {**ambiente, caixa.DENTRO: "1"}, tempo)
        if caixa.MAC.preso_em_outra_caixa():
            raise recusar(caixa.PRESO)
        try:
            regras = caixa.perfil(base, principal, git, olhar, True, arquivos_privados=arquivos_privados)
        except SystemExit as erro:  # a caixa do produto recusa (um `ambiente:` fora do lugar, por exemplo) com o motivo na saída de erros
            raise recusar("a caixa do terminal recusou este produto: confira esteira-comandos.txt.") from erro
        with tempfile.NamedTemporaryFile("w", suffix=".sb", prefix="delta11-servidor-", delete=False, encoding="utf-8") as arquivo:
            arquivo.write(regras)
        try:
            interprete = "/bin/zsh" if Path("/bin/zsh").exists() else "/bin/sh"
            return self.executar(["sandbox-exec", "-f", arquivo.name, interprete, "-c", comando], pasta, {**ambiente, caixa.DENTRO: "1"}, tempo)
        finally:
            os.remove(arquivo.name)

    @staticmethod
    def executar(argv: list[str], pasta: Path, ambiente: dict, tempo: int) -> str:
        """Roda o comando num grupo de processos próprio (o tempo limite o encerra inteiro) e devolve o que ele disse e como saiu."""
        no_windows = os.name == "nt"  # Etapa 3W: lá não há sessão nem `killpg`; o grupo de processos e o `taskkill` fazem o mesmo
        grupo = {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)} if no_windows else {"start_new_session": True}
        processo = subprocess.Popen(argv, cwd=pasta, env=ambiente, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **grupo)
        try:
            saida, _ = processo.communicate(timeout=tempo)
            terminou = True
        except subprocess.TimeoutExpired:
            # Primeiro o aviso de encerrar (a esteira o recebe e escreve o recibo: em que passo parou e se a entrega entrou); só depois da
            # folga, a morte. Antes era a morte direto, e a esteira sumia sem recibo (defeito #1, 14/12).
            with contextlib.suppress(ProcessLookupError, PermissionError, AttributeError, OSError):
                if no_windows:
                    os.kill(processo.pid, signal.CTRL_BREAK_EVENT)  # o grupo de processos próprio recebe o SIGBREAK
                else:
                    os.killpg(processo.pid, signal.SIGTERM)
            try:
                saida, _ = processo.communicate(timeout=FOLGA_PARA_O_RECIBO)
            except subprocess.TimeoutExpired:
                if no_windows:
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(processo.pid)], capture_output=True)
                with contextlib.suppress(ProcessLookupError, PermissionError, AttributeError):
                    if not no_windows:
                        os.killpg(processo.pid, signal.SIGKILL)
                saida, _ = processo.communicate()
            terminou = False
        texto = saida.decode("utf-8", errors="replace")
        if len(texto) > SAIDA_MAXIMA:
            texto = texto[:SAIDA_MAXIMA // 2] + f"\n[... {len(texto) - SAIDA_MAXIMA} caracteres a menos ...]\n" + texto[-SAIDA_MAXIMA // 2:]
        if not terminou:
            raise Recusado(texto + f"\n[passou do tempo limite de {tempo} s e foi encerrado]")
        if processo.returncode != 0:
            raise Recusado(texto + f"\n[saiu com código {processo.returncode}]")
        return texto


# Da caixa do produto, o que roda no Windows (a issue #7): os programas do motor que só leem ou preparam, e que no Mac também rodam sem a caixa
# (antes dela, em `caixa-do-produto.py`). A cópia de ataque fica fora: rodar nela pede a caixa, que o Windows não tem.
CAIXA_NO_WINDOWS = frozenset({"conferencia", "fruto", "pecas", "sorteio", "amostra", "relato-da-copia"})


def trava_caixa() -> str:
    return json.loads((AQUI / "lugares.json").read_text(encoding="utf-8"))["caixa_do_produto"]


def trava_tela() -> str:
    return json.loads((AQUI / "lugares.json").read_text(encoding="utf-8"))["tela_do_app"]


def servir(servidor: Servidor, entrada, saida) -> None:
    for linha in entrada:
        linha = linha.strip()
        if not linha:
            continue
        try:
            mensagem = json.loads(linha.decode("utf-8"))
        except ValueError:
            resposta = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON inválido"}}
        else:
            if isinstance(mensagem, list):  # lote (versões antigas do protocolo)
                respostas = [r for r in (servidor.tratar(m) for m in mensagem) if r is not None]
                resposta = respostas or None
            else:
                resposta = servidor.tratar(mensagem)
        if resposta is not None:
            saida.write((json.dumps(resposta, ensure_ascii=False) + "\n").encode("utf-8"))
            saida.flush()


def main(argv: list[str]) -> int:
    por_carimbo, raiz = False, AQUI.parent.parent.parent
    i = 0
    while i < len(argv):
        if argv[i] == "--carimbo":
            por_carimbo, i = True, i + 1
        elif argv[i] == "--raiz" and i + 1 < len(argv):
            raiz, i = Path(argv[i + 1]), i + 2
        else:
            print("uso: servidor-mcp.py --carimbo [--raiz <pasta do produto>]", file=sys.stderr)
            return 2
    if not (Path(raiz) / ".delta-11").is_dir():
        print(f"servidor-mcp.py: {raiz} não é a pasta de um produto do Delta-11 (falta .delta-11/).", file=sys.stderr)
        return 2
    os.environ["CLAUDE_PROJECT_DIR"] = str(Path(raiz).resolve())  # o que os ganchos recebem: o motor comum a lê
    servidor = Servidor(Path(raiz), "", por_carimbo)
    servir(servidor, sys.stdin.buffer, sys.stdout.buffer)
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
