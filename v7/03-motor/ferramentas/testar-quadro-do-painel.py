#!/usr/bin/env python3
"""Pulso do quadro novo do painel: o quadro do Ramifica, só de leitura, com os briefs inteiros, no lugar da prévia feita à mão.

O que o código tem de cumprir (escrito antes do código, 28/12; os testes reprovam até o construtor fazer):

1. Dados — `ganchos/painel.py`, a mesma entrada de hoje: `gravar(raiz, achados=None, agora=None, medidas=None)`. Além dos arquivos
   de hoje (o `kanban-data.js` fica igual), grava `.delta-11/painel/quadro-data.js` com `window.QUADRO_DADOS = {...};` no formato
   do painel: nome do produto em projeto, `camada_atual` (número de 1 a 7) e `mapas`, um por quadro aberto: `camada-1` ... `camada-7` e, na
   Camada 5, mais um por pasta `funcionalidade-*` aberta (o `titulo` sem o começo `funcionalidade-`). Cada mapa:
   `{id, titulo, versaoLida, naLixeira:false, mapa:{kind:"board", title, tags:[], sections:[5 colunas], cards:[...]}}`.
   As colunas: a_fazer, fazendo, revisao, bloqueado, concluido, todas com `collapsed:false`, `limit:null`, `autos:[]`.
   Cada cartão: `id` (o nome do brief, como no kanban), `section` (a coluna do kanban), `order` (a posição na tabela),
   `own.text`, `own.owner`, `own.note` e os outros campos do ponto 4; `activity` (`{by, text, at}`, `at` em milissegundos e nunca
   maior que a hora da gravação, a mais nova primeiro, até 50). A marcação HTML do brief fica como letras; os segredos viram
   `[segredo]` (ponto 4). O texto vai inteiro: nada do corte de 240 letras do kanban.
2. Página — `painel/quadro.html` (instalada em `.delta-11/painel/`, ao lado do `quadro-data.js`, que ela lê da própria pasta e
   relê a cada 5 s). Tudo o que ela carrega fica em `painel/quadro/`: o React 18.3.1 (os dois arquivos com o sha256 do estudo
   e as duas licenças), o `quadro-junto.js` e os estilos. Ganchos para os testes, que o código tem de ter:
   - sem arrastar (decisão final do dono, 28/12): `acesso:false` puro, nenhum elemento com `draggable="true"`; clicar no
     cartão abre a janela com um campo expansível para o brief ou registro, os comentários e as etiquetas;
   - nenhuma gravação ao abrir, ler e arrastar um cartão, nem alteração do arquivo do quadro;
   - o `painel.html` de hoje (o centro de comando com as animações) ganha um botão visível que abre o `quadro.html`
     ("Abrir o quadro"). O quadro volta ao painel por "Voltar ao painel";
   - a barra #abas só aparece na Camada 5 com equipes. "Todas as equipes" e um botão [data-equipe] por equipe;
   - o botão #botao-tema troca o tema da página entre claro e escuro;
   - o logo: um elemento visível no alto da página com "Δ-11" e "Centro de comando" (no texto, no `aria-label` ou no `alt`),
     na tela larga e na estreita (até 900 px); a marca "Ramifica" não aparece.
3. O código juntado — `painel/quadro/juntar-quadro.py`, sem rodar nada ao ser importado, com `FONTE` (a pasta da cópia do
   Ramifica, dentro de `painel/quadro/`) e `juntar(fonte) -> str` (o texto do `quadro-junto.js`); numa forma de `import` que não
   conhece, levanta erro em vez de seguir.

4. Campos próprios do cartão, conforme a prévia aprovada em 28/12:
   - `own.text` = a 1ª linha de "O que produzir"; `own.owner` = o nome da linha (`linhas/engine-1.md` → "ENGINE 1"; sem linha,
     o "Quem faz" da tabela); `own.start` = AAAA-MM-DD do Começou; `own.due` só quando o "Até quando" do plano de tarefas
     (`plano-de-tarefas.md`, "## 5. Tarefas") é data pura AAAA-MM-DD, senão '';
   - o cartão e a janela mostram o percentual da tarefa. O critério vai inteiro no texto, sem lista de marcação;
   - `own.comments` = um `{id:"<cartão>-c<n>", by, text, at}` por campo preenchido da linha (Palpites, O que fiz, Como conferi,
     Onde está, O que ficou sem fazer, O que a esteira respondeu), `at` = a hora do arquivo da linha em milissegundos;
   - `own.time`: null sem começar; "entrou" → `{total: Acabou − Começou}`; fazendo → `{runStart: Começou}`, nunca no futuro;
   - `tags` = [papel, "onda-N"]; `relations` = `{type:"blockedBy", cardId}` por brief do "Depende de" e `blocks` no outro
     cartão, todo cardId no mesmo mapa (dependência que não é brief fica no texto do note);
   - vazios: priority '', subtasks [], watchers [], `by` "CRONOS", `createdAt` em ms, `ref` null, `archived` false,
     `progressManual` false, `prevProgress` null (no cartão ou no own);
   - `own.note`: texto puro, sem `##` nem `**` crus, nesta ordem: "TRAVADO: <motivo> · Precisa de: <quem>" (se travado);
     "Quem faz: ENGINE 1 · Quem confere: Inspetor"; as partes do brief com o título em maiúsculas, na ordem do brief (O que
     produzir sem a 1ª linha, Critério inteiro). Brief antigo, sem lista: o texto inteiro no note;
   - segurança: uma limpeza só, logo antes de gravar, em todo texto, ANTES de qualquer corte: os formatos do segredos.py, o nome
     de segredo com valor, os valores do produto (cofre e .env), os de defeitos_do_delta_11.py (eyJ…, sb[ps]_, Bearer) e
     `usuario:senha@` viram `[segredo]`; se `valores_do_produto` der erro, o cartão vai só com o título e a coluna;
   - na Camada 5, um mapa por funcionalidade; o `kanban-data.js` não muda.

Partes: os dados (sem navegador, rápidos) e a página (Chrome sem janela, aberto do disco, com a internet bloqueada; o Chrome vem
da variável CHROME ou do lugar de sempre de cada sistema).

Uso: python3 -I -B 03-motor/ferramentas/testar-quadro-do-painel.py [--so-dados | --navegador] [--painel PASTA]
  --dados ou --so-dados   só os dados; --navegador  só a página e o código juntado; --painel  outra pasta no lugar de 03-motor/painel
"""
from __future__ import annotations

import base64
import datetime
import hashlib
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.parse
import urllib.request
from pathlib import Path
from unittest.mock import patch

MOTOR = Path(__file__).resolve().parent.parent
PAINEL = MOTOR / "painel"
REACT = {  # React 18.3.1 (o estudo de 28/12): o tamanho e o sha256 de cada arquivo
    "react.production.min.js": "d949f1c3687aedadcedac85261865f29b17cd273997e7f6b2bfc53b2f9d4c4dd",
    "react-dom.production.min.js": "35f4f974f4b2bcd44da73963347f8952e341f83909e4498227d4e26b98f66f0d",
}
COLUNAS = ["a_fazer", "fazendo", "revisao", "bloqueado", "concluido"]
NOMES_DAS_COLUNAS = {"a_fazer": "A fazer", "fazendo": "Fazendo", "revisao": "Revisão", "bloqueado": "Travado", "concluido": "Concluído"}


class Pulado(Exception):
    """O caso não roda ainda, com o motivo: não conta como aprovado nem como reprovado."""


class Falta(Exception):
    """O que o construtor ainda não fez (o arquivo, a função, a gravação): o motivo certo de reprovar."""


def escrever(arquivo: Path, texto: str) -> None:
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(texto, encoding="utf-8")


def carregar(pasta: Path, nome: str, arquivo: str):
    sys.path.insert(0, str(pasta))
    especificacao = importlib.util.spec_from_file_location(nome, pasta / arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


# ---------------------------------------------------------------------------------------------------------------------------------------
# Parte A: os dados (o painel.py grava o quadro-data.js)

BRIEF_LONGO = "# Brief back-1 — camada-3 (as leis do lembrete)\n\n## Por que fazer\n" + "".join(
    f"Linha {i} do brief inteiro: o lembrete toca na hora marcada e repete se o dono não marcar como visto.\n" for i in range(1, 31)
) + "\n## Como saber que ficou pronto\nO teste do lembrete passa.\n"  # bem mais que as 240 letras do kanban
CHAVE_DO_RESEND = "re_" + "Ab12Cd34Ef56Gh78Ij90KlMn"
CHAVE_DO_STRIPE = "sk_test_" + "4eC39HqLyjWDarjtT1zdp7dc"
BRIEF_COM_SEGREDO = ("# Brief shield-1 — camada-3 (a chave do envio)\n\n## Por que fazer\nO envio de e-mail usa a chave abaixo.\n"
                     f'RESEND_API_KEY = "{CHAVE_DO_RESEND}"\nE a de teste do pagamento: {CHAVE_DO_STRIPE}\n')
BRIEF_COM_HTML = ('# Brief front-1 — camada-3 (a tela do lembrete)\n\n## Por que fazer\nA tela mostra <b data-xss="1">negrito</b> e '
                  '<img src=x onerror="window.QUADRO_XSS=1"> como letras.\n')
CABECA_DA_TABELA = "| Brief | Território | Quem faz (linha) | Depende de | Começou | Acabou | Situação |\n|---|---|---|---|---|---|---|\n"


def tabela(linhas: list[tuple[str, str, str, str]]) -> str:
    """Cada linha: (brief, quem faz, acabou, situação)."""
    return CABECA_DA_TABELA + "".join(f"| briefs/{b}.md | — | {q} | — | | {a} | {s} |\n" for b, q, a, s in linhas)


def quadro(pasta: Path, situacao: str, linhas: list[tuple[str, str, str, str]], briefs: dict[str, str]) -> None:
    escrever(pasta / "abertura.md", f"# Abertura de {pasta.name}\n")
    escrever(pasta / "quadro.md", f"# Quadro de {pasta.name}\n\nSituação: {situacao}\n\n" + tabela(linhas))
    for nome, texto in briefs.items():
        escrever(pasta / "briefs" / f"{nome}.md", texto)


def produto_sem_camada(base: Path) -> Path:
    raiz = base / "produto"
    escrever(raiz / ".delta-11" / "painel" / "painel.html", "<!doctype html>\n")  # o painel só grava onde está instalado
    escrever(raiz / ".delta-11" / "motor" / "VERSAO", json.dumps({"delta11": "v7", "motor": "claude-code"}))
    for n in range(1, 8):
        (raiz / ".delta-11" / "quadro" / f"camada-{n}").mkdir(parents=True)
    return raiz


def produto_da_camada_1(base: Path) -> Path:
    raiz = produto_sem_camada(base)
    pasta = raiz / ".delta-11" / "quadro" / "camada-1"
    escrever(pasta / "abertura.md", "# Abertura da camada 1\n")
    for i in (1, 2):
        escrever(pasta / "linhas" / f"pixel-{i}.md",
                 f"# Linha de pixel-{i} — camada-1\n\nSituação: trabalhando\n\n## Aviso de produto\n- O que fiz: Desenhei a opção {i}.\n")
    return raiz


def produto(base: Path) -> Path:
    raiz = produto_sem_camada(base)
    selada = raiz / ".delta-11" / "quadro" / "camada-1"
    escrever(selada / "abertura.md", "# Abertura\n")
    escrever(selada / "quadro.md", "# Quadro\n\nSituação: selada\n\n" + tabela([("back-9", "BACK", "2026-12-20 10:00", "encerrado")]))
    escrever(selada / "selo.md", "Decisão: SELADO\n")
    escrever(selada / "briefs" / "back-9.md", "# Brief back-9 — camada-1 (da camada selada)\n")
    return raiz


def produto_da_camada_3(base: Path, situacao_do_back: str = "trabalhando") -> Path:
    raiz = produto(base)
    quadro(raiz / ".delta-11" / "quadro" / "camada-3", "trabalhando", [
        ("back-1", "BACK", "", situacao_do_back),
        ("front-1", "FRONT", "", "esperando"),
        ("shield-1", "SHIELD", "", "bloqueado: falta a chave de teste do dono"),
        ("pixel-1", "PIXEL", "2026-12-28 10:00", "encerrado"),
    ], {"back-1": BRIEF_LONGO, "front-1": BRIEF_COM_HTML, "shield-1": BRIEF_COM_SEGREDO,
        "pixel-1": "# Brief pixel-1 — camada-3 (as cores do lembrete)\n\n## Por que fazer\nAs cores.\n"})
    return raiz


def produto_da_camada_5(base: Path) -> Path:
    raiz = produto(base)
    q = raiz / ".delta-11" / "quadro"
    for n in (2, 3, 4):
        escrever(q / f"camada-{n}" / "abertura.md", "# Abertura\n")
        escrever(q / f"camada-{n}" / "quadro.md", "# Quadro\n\nSituação: selada\n")
        escrever(q / f"camada-{n}" / "selo.md", "Decisão: SELADO\n")
    quadro(q / "camada-5", "trabalhando", [("arquiteto-1", "ARQUITETO", "", "trabalhando")],
           {"arquiteto-1": "# Brief arquiteto-1 — camada-5 (as equipes)\n\nUma equipe por funcionalidade.\n"})
    quadro(q / "funcionalidade-lembretes", "trabalhando", [("back-2", "BACK", "", "trabalhando")],
           {"back-2": "# Brief back-2 — funcionalidade-lembretes (o lembrete que repete)\n\nO lembrete repete.\n"})
    quadro(q / "funcionalidade-pagamento-pix", "trabalhando", [("engine-1", "ENGINE", "", "esperando")],
           {"engine-1": "# Brief engine-1 — funcionalidade-pagamento-pix (o Pix)\n\nO pagamento pelo Pix.\n"})
    quadro(q / "funcionalidade-relatorio", "encerrado", [("form-1", "FORM", "2026-12-27 09:00", "encerrado")],
           {"form-1": "# Brief form-1 — funcionalidade-relatorio (fechada)\n\nJá fechou.\n"})
    return raiz


class Dados:
    """O painel.py carregado de uma cópia dos ganchos numa pasta temporária (o de verdade não é tocado)."""
    painel = None

    @classmethod
    def gravar(cls, raiz: Path, agora: float | None = None) -> None:
        cls.painel.gravar(raiz, agora=agora)

    @staticmethod
    def ler_js(arquivo: Path, variavel: str):
        if not arquivo.is_file():
            raise Falta(f"o painel.gravar não escreveu {arquivo.relative_to(arquivo.parents[2])}")
        texto = arquivo.read_text(encoding="utf-8")
        m = re.search(r"window\." + variavel + r"\s*=\s*", texto)
        if not m:
            raise Falta(f"{arquivo.name} sem `window.{variavel} =`")
        return json.loads(texto[m.end():].strip().rstrip(";").strip())

    @classmethod
    def quadro(cls, raiz: Path) -> dict:
        return cls.ler_js(raiz / ".delta-11" / "painel" / "quadro-data.js", "QUADRO_DADOS")

    @classmethod
    def mapa(cls, dados: dict, ident: str) -> dict:
        achado = [m for m in dados.get("mapas", []) if m.get("id") == ident]
        if not achado:
            raise AssertionError(f"sem o mapa {ident}; há {[m.get('id') for m in dados.get('mapas', [])]}")
        return achado[0]

    @classmethod
    def cartao(cls, dados: dict, mapa: str, ident: str) -> dict:
        achado = [c for c in cls.mapa(dados, mapa)["mapa"].get("cards", []) if c.get("id") == ident]
        if not achado:
            raise AssertionError(f"sem o cartão {ident} no mapa {mapa}")
        return achado[0]


def com_produto(montar, *args):
    def decorador(funcao):
        def rodar():
            with tempfile.TemporaryDirectory() as pasta:
                raiz = montar(Path(pasta), *args)
                return funcao(raiz)
        return rodar
    return decorador


@com_produto(produto_sem_camada)
def dados_sem_camada(raiz):
    Dados.gravar(raiz)
    d = Dados.quadro(raiz)
    mapas = d.get("mapas")
    certo = isinstance(mapas, list) and len(mapas) <= 1 and all(m["mapa"]["cards"] == [] for m in mapas)
    return certo, f"antes de abrir a primeira camada, mapas={len(mapas or [])}"


@com_produto(produto_da_camada_1)
def dados_camada_1_sem_brief(raiz):
    Dados.gravar(raiz)
    d = Dados.quadro(raiz)
    cartoes = Dados.mapa(d, "camada-1")["mapa"]["cards"]
    donos = {c["own"]["owner"]: c for c in cartoes}
    certo = d.get("camada_atual") == 1 and len(cartoes) == 2 and len({c["id"] for c in cartoes}) == 2
    for i in (1, 2):
        c = donos.get(f"PIXEL {i}", {})
        texto = json.dumps(c.get("own"), ensure_ascii=False)
        certo = certo and c.get("section") == "fazendo" and c["own"].get("text") \
            and f"Desenhei a opção {i}" in texto and f"Desenhei a opção {3-i}" not in texto
    return bool(certo), f"cartões={len(cartoes)}, responsáveis={sorted(donos)}"


@com_produto(produto_da_camada_3)
def dados_formato_e_um_mapa_por_camada_aberta(raiz):
    escrever(raiz / ".delta-11" / "nome-do-produto.txt", "Lembrete da tarde")
    Dados.gravar(raiz)
    d = Dados.quadro(raiz)
    ids = [m.get("id") for m in d.get("mapas", [])]
    certo = d.get("projeto") == "Lembrete da tarde" and d.get("camada_atual") == 3 and ids == ["camada-3"]
    m = d["mapas"][0] if d.get("mapas") else {}
    certo = certo and m.get("naLixeira") is False and isinstance(m.get("versaoLida"), int) and m.get("mapa", {}).get("kind") == "board" \
        and m["mapa"].get("tags") == [] and isinstance(m["mapa"].get("cards"), list) and bool(m.get("titulo")) and bool(m["mapa"].get("title"))
    return certo, f"camada_atual={d.get('camada_atual')!r} mapas={ids} primeiro={json.dumps(m, ensure_ascii=False)[:300]}"


@com_produto(produto_da_camada_3)
def dados_cinco_colunas_abertas(raiz):
    Dados.gravar(raiz)
    secoes = Dados.mapa(Dados.quadro(raiz), "camada-3")["mapa"].get("sections", [])
    ids = [s.get("id") for s in secoes]
    certo = ids == COLUNAS and all(s.get("collapsed") is False and s.get("limit") is None and s.get("autos") == [] and s.get("name")
                                   for s in secoes) and [s.get("doneAt100") for s in secoes][-1] is True
    return certo, json.dumps(secoes, ensure_ascii=False)[:500]


@com_produto(produto_da_camada_3)
def dados_cartoes_nas_colunas_do_kanban(raiz):
    Dados.gravar(raiz)
    d = Dados.quadro(raiz)
    onde = {c["id"]: c.get("section") for c in Dados.mapa(d, "camada-3")["mapa"]["cards"]}
    esperado = {"back-1": "fazendo", "front-1": "a_fazer", "shield-1": "bloqueado", "pixel-1": "concluido"}
    # tags: a primeira é o papel (back-1 → "back"); a onda só vem com o plano de tarefas, que este produto não tem
    campos = all(c.get("archived") is False and (c.get("tags") or [])[:1] == [c["id"].split("-")[0]] and "ref" in c
                 and isinstance(c.get("order"), (int, float)) and isinstance(c.get("activity"), list) for c in Dados.mapa(d, "camada-3")["mapa"]["cards"])
    return onde == esperado and campos, f"colunas={onde}"


@com_produto(produto_da_camada_3)
def dados_nota_com_o_brief_inteiro_e_o_agente(raiz):
    # Brief do formato antigo (sem "O que produzir" nem lista no critério): o texto inteiro no note, em partes
    # com o título em maiúsculas, sem os ## crus (desenho do mapa, seção 2).
    Dados.gravar(raiz)
    c = Dados.cartao(Dados.quadro(raiz), "camada-3", "back-1")
    own = c.get("own", {})
    nota = own.get("note", "")
    linhas = [l for l in BRIEF_LONGO.splitlines() if l.startswith("Linha ")]
    faltam = [l for l in linhas if l not in nota]
    certo = not faltam and "POR QUE FAZER" in nota.splitlines() and "##" not in nota and "O teste do lembrete passa." in nota \
        and not own.get("checklist") and own.get("owner") == "BACK" and own.get("text") and own.get("text") != nota and len(nota) > 240
    return bool(certo), (f"owner={own.get('owner')!r} text={own.get('text')!r} checklist={own.get('checklist')!r} linhas que faltam={len(faltam)} "
                         f"'##' no note={'##' in nota} nota({len(nota)} letras)={nota[:160]!r}")


@com_produto(produto_da_camada_3)
def dados_segredo_trocado(raiz):
    Dados.gravar(raiz)
    arquivo = raiz / ".delta-11" / "painel" / "quadro-data.js"
    c = Dados.cartao(Dados.quadro(raiz), "camada-3", "shield-1")
    texto = arquivo.read_text(encoding="utf-8")
    nota = c.get("own", {}).get("note", "")
    certo = CHAVE_DO_RESEND not in texto and CHAVE_DO_STRIPE not in texto and nota.count("[segredo]") >= 2 and "O envio de e-mail usa a chave" in nota
    return certo, f"{nota.count('[segredo]')} valores ocultados no brief"


@com_produto(produto_da_camada_3)
def dados_html_como_letras(raiz):
    Dados.gravar(raiz)
    nota = Dados.cartao(Dados.quadro(raiz), "camada-3", "front-1").get("own", {}).get("note", "")
    return '<b data-xss="1">negrito</b>' in nota and 'onerror="window.QUADRO_XSS=1"' in nota, f"nota={nota[:300]!r}"


@com_produto(produto_da_camada_5)
def dados_camada_5_um_mapa_por_equipe(raiz):
    Dados.gravar(raiz)
    d = Dados.quadro(raiz)
    ids = sorted(m.get("id") for m in d.get("mapas", []))
    esperado = ["camada-5", "funcionalidade-lembretes", "funcionalidade-pagamento-pix"]  # a do relatório está encerrada
    titulos = {m.get("id"): m.get("titulo", "") for m in d.get("mapas", [])}
    sem_prefixo = all("funcionalidade" not in titulos.get(i, "funcionalidade").lower() for i in esperado[1:]) \
        and "lembretes" in titulos.get("funcionalidade-lembretes", "").lower() and "pix" in titulos.get("funcionalidade-pagamento-pix", "").lower()
    cada_um_o_seu = ids == esperado and [c["id"] for c in Dados.mapa(d, "funcionalidade-lembretes")["mapa"]["cards"]] == ["back-2"] \
        and [c["id"] for c in Dados.mapa(d, "funcionalidade-pagamento-pix")["mapa"]["cards"]] == ["engine-1"]
    return d.get("camada_atual") == 5 and sem_prefixo and cada_um_o_seu, f"camada_atual={d.get('camada_atual')!r} mapas={ids} titulos={titulos}"


@com_produto(produto_sem_camada)
def dados_da_abertura_ate_a_camada_2(raiz):
    q = raiz / ".delta-11" / "quadro"
    escrever(q / "camada-1" / "abertura.md", "# Abertura da camada 1\n")
    Dados.gravar(raiz)
    d = Dados.quadro(raiz)
    vazia = d.get("camada_atual") == 1 and Dados.mapa(d, "camada-1")["mapa"]["cards"] == []
    escrever(q / "camada-1" / "quadro.md", "Situação: selada\n")
    escrever(q / "camada-1" / "selo.md", "Decisão: SELADO\n")
    quadro(q / "camada-2", "trabalhando", [("arquiteto-1", "ARQUITETO", "", "trabalhando")],
           {"arquiteto-1": "# Brief arquiteto-1 — camada-2 (regras)\n\nDefinir as regras.\n"})
    Dados.gravar(raiz)
    d = Dados.quadro(raiz)
    atual = [m["id"] for m in d["mapas"]]
    certo = vazia and d.get("camada_atual") == 2 and atual == ["camada-2"] and \
        [c["id"] for c in Dados.mapa(d, "camada-2")["mapa"]["cards"]] == ["arquiteto-1"]
    return certo, f"abriu vazia={vazia}, mapas depois do selo={atual}"


@com_produto(produto_da_camada_3)
def dados_devolucao_e_troca_de_agente(raiz):
    pasta = raiz / ".delta-11" / "quadro" / "camada-3"
    devolvida = ("back-1", "linhas/back-1.md", "2026-12-20 10:00", "devolvido para ajustes")
    escrever(pasta / "linhas" / "back-1.md", "Situação: devolvido para ajustes\n")
    quadro(pasta, "trabalhando", [devolvida], {})
    Dados.gravar(raiz)
    def estados():
        k = Dados.ler_js(raiz / ".delta-11/painel/kanban-data.js", "KANBAN_DATA")
        linhas = [("a_fazer", c) for grupo in k["a_fazer"].values() for c in grupo]
        linhas += [(col, c) for col in COLUNAS[1:] for c in k[col]]
        return [col for col, c in linhas if c["id"] == "back-1"]
    antes = estados()
    quadro(pasta, "trabalhando", [devolvida, ("back-1", "linhas/back-2.md", "", "trabalhando")], {})
    escrever(pasta / "linhas" / "back-2.md", "Situação: trabalhando\n")
    Dados.gravar(raiz)
    depois = estados()
    if len(antes) != 1 or "concluido" in antes or depois != ["fazendo"]:
        return False, f"o painel contou o mesmo brief nas colunas {antes} na devolução e {depois} após a troca"
    cartoes = [c for c in Dados.mapa(Dados.quadro(raiz), "camada-3")["mapa"]["cards"] if c["id"] in ("back-1", "back-2")]
    um = len(cartoes) == 1 and cartoes[0]["id"] == "back-1" and cartoes[0]["section"] == "fazendo" \
        and cartoes[0]["own"]["owner"] == "BACK 2" and cartoes[0]["own"].get("progress") != 100
    return um, f"esperava um cartão do brief back-1 com BACK 2 trabalhando, há {len(cartoes)} cartão(ões)"


@com_produto(produto_da_camada_3)
def dados_rotulos_com_marcacao_e_sufixo(raiz):
    pasta = raiz / ".delta-11" / "quadro" / "camada-3"
    # Nenhum desses valores vem da configuração. O rótulo é a única pista.
    quadro(pasta, "trabalhando", [("back-1", "linhas/back-1.md", "", "trabalhando")],
           {"back-1": "# Brief back-1 — camada-3 (Resumo **Senha:** AmostraResumo)\n"
                      "## O que produzir\nTítulo **Senha:** AmostraTitulo\n"
                      "## Critério\nCorpo SENHA_DO_BANCO=AmostraCorpo\n"})
    escrever(pasta / "linhas/back-1.md", "Situação: trabalhando\n- O que fiz: Relato TOKEN_DE_ACESSO=AmostraRelato\n")
    Dados.gravar(raiz)
    d = Dados.quadro(raiz)
    k = Dados.ler_js(raiz / ".delta-11/painel/kanban-data.js", "KANBAN_DATA")
    own = Dados.cartao(d, "camada-3", "back-1")["own"]
    campos = {"Resumo": next(t["resumo_humano"] for t in k["fazendo"] if t["id"] == "back-1"),
              "Título": own["text"], "Corpo": own["note"], "Relato": own["comments"][0]["text"]}
    falhas = [nome for nome, texto in campos.items() if nome not in texto or "[segredo]" not in texto]
    vazou = [nome for nome, dados in (("kanban", k), ("quadro", d)) if "Amostra" in json.dumps(dados)]
    return not falhas and not vazou, f"sem contexto ou máscara={falhas}, vazou em={vazou}"


@com_produto(produto_da_camada_3)
def dados_mascara_preserva_colunas(raiz):
    escrever(raiz / ".env", "SENHA_DO_ENSAIO=concluido\n")
    escrever(raiz / ".delta-11/quadro/camada-3/briefs/pixel-1.md", "## O que produzir\nConferir concluido no relatório.\n")
    Dados.gravar(raiz)
    d = Dados.quadro(raiz)
    ids = [s["id"] for s in Dados.mapa(d, "camada-3")["mapa"]["sections"]]
    c = Dados.cartao(d, "camada-3", "pixel-1")
    certo = ids == COLUNAS and c["section"] == "concluido" and c["own"]["text"] == "Conferir [segredo] no relatório."
    return certo, f"colunas={ids}, coluna do cartão={c['section']}, título protegido={'[segredo]' in c['own']['text']}"


def atividade_do_back(raiz, hora):
    Dados.gravar(raiz, agora=ms_local("2026-12-20 " + hora) / 1000)
    return Dados.cartao(Dados.quadro(raiz), "camada-3", "back-1")["activity"]


@com_produto(produto_da_camada_3)
def dados_hora_real_de_conclusao(raiz):
    pasta = raiz / ".delta-11/quadro/camada-3"
    inicio = "Situação: trabalhando\n\n" + CABECA_DA_TABELA + "| briefs/back-1.md | — | linhas/back-1.md | — | 2026-12-20 09:00 |"
    escrever(pasta / "quadro.md", inicio + " | trabalhando |\n")
    antes = atividade_do_back(raiz, "09:30")
    escrever(pasta / "quadro.md", inicio + " 2026-12-20 10:00 | entrou |\n")
    depois = atividade_do_back(raiz, "11:00")
    fim = {"by": "BACK 1", "at": ms_local("2026-12-20 10:00"), "text": "concluiu a tarefa"}
    certo = depois == [fim, *antes] and atividade_do_back(raiz, "11:05") == depois
    return certo, f"antes={antes}, depois={depois}"


@com_produto(produto_da_camada_3)
def dados_devolucao_entre_leituras(raiz):
    pasta = raiz / ".delta-11/quadro/camada-3"
    inicio = "Situação: trabalhando\n\n" + CABECA_DA_TABELA + "| briefs/back-1.md | — | linhas/back-1.md | — | 2026-12-20 09:00 |"
    escrever(pasta / "quadro.md", inicio + " | trabalhando |\n")
    antes = atividade_do_back(raiz, "09:30")
    escrever(pasta / "quadro.md", inicio + " 2026-12-20 10:00 | devolvido para ajustes |\n"
             "| briefs/back-1.md | — | linhas/back-2.md | — | 2026-12-20 10:10 | | trabalhando |\n")
    depois = atividade_do_back(raiz, "11:00")
    devolveu = {"by": "BACK 1", "at": ms_local("2026-12-20 10:00"), "text": "teve a tarefa devolvida para ajustes"}
    retomou = {"by": "BACK 2", "at": ms_local("2026-12-20 10:10"), "text": "começou a tarefa"}
    certo = depois == [retomou, devolveu, *antes] and atividade_do_back(raiz, "11:05") == depois
    return certo, f"antes={antes}, depois={depois}"


@com_produto(produto_da_camada_3)
def dados_aprovacao_por_entrega(raiz):
    pasta = raiz / ".delta-11/quadro/camada-3"
    base, arvore = "a" * 40, "b" * 40
    versao, outra = f"{base}/{arvore}", f"{base}/{'c' * 40}"
    nomes = ("back-1", "back-2", "front-1")
    quadro(pasta, "trabalhando", [(n, f"linhas/{n}.md", "2026-12-20 10:00", "entrou") for n in nomes],
           {n: f"# Brief {n} — camada-3\n" for n in nomes})
    pedido = raiz / ".delta-11/esteira/revisao" / f"{base[:12]}-{arvore[:12]}.md"
    escrever(pedido, f"# Pedido de revisão do código\n\nVersão: {versao}\nAutor: back\nCamada: camada-3\n"
             "Bateria completa: passou nesta versão\nArquivos:\n- servidor/horas.ts\n")
    for nome in nomes:
        escrever(pasta / "linhas" / f"{nome}.md", "Situação: entrou\n")

    def entregar(nome, v):
        escrever(pasta / "linhas" / f"{nome}.md", f"Situação: entrou\n- O que a esteira respondeu: AGUARDANDO REVISÃO. "
                 f"Pedido de revisão: .delta-11/esteira/revisao/{v[:12]}-{v.split('/')[1][:12]}.md. Versão para conferir: {v}\n")

    def aprovacoes():
        Dados.gravar(raiz)
        d = Dados.quadro(raiz)
        return [(c["id"], a["by"]) for c in Dados.mapa(d, "camada-3")["mapa"]["cards"]
                for a in c["activity"] if a["text"] == "aprovou"]

    with patch.object(Dados.painel, "commit_de_agora", return_value=base):
        escrever(pasta.parent / "camada-1/linhas/inspetor-9.md", f"Versão aprovada: {versao}\n")
        escrever(pasta / "linhas/inspetor-2.md", f"Versão aprovada: {base}/{'d' * 40}\n")
        escrever(pasta / "linhas/inspetor-3.md", f"Achado: não escrevi Versão aprovada: {versao}\n")
        inspetor = pasta / "linhas/inspetor-1.md"
        decisao = f"Situação: encerrado\nVersão aprovada: {versao}\n"
        escrever(inspetor, decisao)
        sem_vinculo = aprovacoes()
        escrever(inspetor, "Situação: trabalhando\n")
        entregar("back-1", versao)
        entregar("back-2", outra)
        entregar("front-1", outra)
        antes = aprovacoes()
        escrever(inspetor, decisao)
        depois, releitura = aprovacoes(), aprovacoes()
    certo = not sem_vinculo and not antes and depois == releitura == [("back-1", "INSPETOR 1")]
    return certo, f"sem vínculo={sem_vinculo}, sem decisão válida={antes}, após a decisão={depois}, releitura={releitura}"


def dados_historico_da_mudanca_de_coluna():
    with tempfile.TemporaryDirectory() as pasta:
        raiz = produto_da_camada_3(Path(pasta))
        t = 1798400000.0
        Dados.gravar(raiz, agora=t)
        antes = Dados.cartao(Dados.quadro(raiz), "camada-3", "back-1").get("activity", [])
        quadro(raiz / ".delta-11" / "quadro" / "camada-3", "trabalhando", [("back-1", "BACK", "", "bloqueado: falta a chave de teste do dono")], {})
        Dados.gravar(raiz, agora=t + 60)
        c = Dados.cartao(Dados.quadro(raiz), "camada-3", "back-1")
        depois = c.get("activity", [])
        ok_campos = all({"by", "text", "at"} <= set(a) and isinstance(a["at"], (int, float)) and a["at"] > 1e12 for a in depois)
        mais_nova = depois[0] if depois else {}
        certo = c.get("section") == "bloqueado" and len(depois) == len(antes) + 1 and ok_campos \
            and all(depois[i]["at"] >= depois[i + 1]["at"] for i in range(len(depois) - 1)) \
            and re.search(r"travad|bloque", str(mais_nova.get("text", "")), re.IGNORECASE) is not None
        return certo, f"antes={antes} depois={depois[:3]}"


def dados_historico_ate_50():
    with tempfile.TemporaryDirectory() as pasta:
        raiz = produto_da_camada_3(Path(pasta))
        t = 1798400000.0
        for i in range(56):  # 55 mudanças de coluna depois da primeira gravação
            quadro(raiz / ".delta-11" / "quadro" / "camada-3", "trabalhando",
                   [("back-1", "BACK", "", "trabalhando" if i % 2 == 0 else "bloqueado: falta a chave")], {})
            Dados.gravar(raiz, agora=t + 60 * i)
        atividade = Dados.cartao(Dados.quadro(raiz), "camada-3", "back-1").get("activity", [])
        certo = len(atividade) == 50 and all(atividade[i]["at"] >= atividade[i + 1]["at"] for i in range(49)) \
            and atividade[0]["at"] > atividade[-1]["at"]
        return certo, f"{len(atividade)} registros; o mais novo={atividade[:1]}"


@com_produto(produto_da_camada_3)
def dados_kanban_de_hoje_igual(raiz):
    Dados.gravar(raiz)
    kanban = Dados.ler_js(raiz / ".delta-11" / "painel" / "kanban-data.js", "KANBAN_DATA")
    Dados.quadro(raiz)  # o quadro-data.js também tem de existir
    texto = (raiz / ".delta-11" / "painel" / "kanban-data.js").read_text(encoding="utf-8")
    chaves = {"projeto", "fase_atual", "ultima_atualizacao", "agente_atualizador", "mensagem_cronos", "a_fazer", "fazendo", "revisao", "concluido", "bloqueado"}
    certo = set(kanban) == chaves and [t["id"] for t in kanban["fazendo"]] == ["back-1"] and "QUADRO_DADOS" not in texto \
        and "Linha 12 do brief inteiro" not in texto and all(len(t.get("desc", "")) <= 240 for c in ("fazendo", "bloqueado", "concluido") for t in kanban[c])
    return certo, f"chaves={sorted(kanban)}"


CASOS_DOS_DADOS = [
    ("dados: protege rótulos formatados e com sufixo no quadro e no kanban", dados_rotulos_com_marcacao_e_sufixo),
    ("dados: o valor protegido no título não altera o código fixo da coluna", dados_mascara_preserva_colunas),
    ("dados: a conclusão usa Acabou mesmo quando lida mais tarde e não se duplica", dados_hora_real_de_conclusao),
    ("dados: devolução e troca entre leituras na mesma coluna entram uma vez no histórico", dados_devolucao_entre_leituras),
    ("dados: só a entrega da versão aprovada pelo Inspetor daquela camada ganha o evento", dados_aprovacao_por_entrega),
    ("dados: camada 1 aberta e vazia dá lugar às tarefas da 2", dados_da_abertura_ate_a_camada_2),
    ("dados: ao devolver o brief e trocar o agente a tarefa não se conclui nem se duplica no painel e no quadro", dados_devolucao_e_troca_de_agente),
    ("dados: instalação nova sem camada aberta não inventa tarefa", dados_sem_camada),
    ("dados: dois registros sem brief na Camada 1 aparecem separados com o texto de cada agente", dados_camada_1_sem_brief),
    ("dados: o quadro-data.js sai no formato do estudo, com um mapa só da camada aberta (a selada fica de fora) e a camada_atual certa", dados_formato_e_um_mapa_por_camada_aberta),
    ("dados: as cinco colunas (a fazer, fazendo, revisão, travado, concluído), todas abertas (collapsed:false)", dados_cinco_colunas_abertas),
    ("dados: cada cartão na mesma coluna que o kanban de hoje dá a ele", dados_cartoes_nas_colunas_do_kanban),
    ("dados: brief antigo com o texto inteiro e o agente em campo separado, sem lista de marcação", dados_nota_com_o_brief_inteiro_e_o_agente),
    ("dados (ficha de segurança): chave escrita no brief sai como [segredo]; o resto do texto fica", dados_segredo_trocado),
    ("dados (ficha de segurança): a marcação HTML do brief fica como letras no own.note", dados_html_como_letras),
    ("dados: na Camada 5, um mapa da camada e um por funcionalidade aberta, com o nome sem o começo funcionalidade-", dados_camada_5_um_mapa_por_equipe),
    ("dados: a mudança de coluna entra no activity, a mais nova primeiro", dados_historico_da_mudanca_de_coluna),
    ("dados: o activity guarda até 50 mudanças, a mais nova primeiro", dados_historico_ate_50),
    ("dados: o kanban-data.js de hoje continua igual (mesmas chaves, sem o brief inteiro) ao lado do quadro-data.js", dados_kanban_de_hoje_igual),
]


# ---------------------------------------------------------------------------------------------------------------------------------------
# Parte B: a página (o Chrome sem janela, pelo protocolo de depuração dele, sem nada instalado)

class Ligacao:
    """Um WebSocket mínimo (só o que o protocolo do Chrome usa), para não depender de nada de fora."""

    def __init__(self, endereco: str):
        u = urllib.parse.urlparse(endereco)
        self.s = socket.create_connection((u.hostname, u.port), timeout=60)
        chave = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {chave}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        resposta = b""
        while b"\r\n\r\n" not in resposta:
            parte = self.s.recv(4096)
            if not parte:
                raise ConnectionError("o Chrome fechou a ligação")
            resposta += parte
        cabeca, self.sobra = resposta.split(b"\r\n\r\n", 1)
        if b" 101 " not in cabeca.split(b"\r\n")[0] + b" ":
            raise ConnectionError(cabeca[:200].decode(errors="replace"))

    def enviar(self, texto: str) -> None:
        dados, mascara = texto.encode(), os.urandom(4)
        cabeca = bytearray([0x81])
        if len(dados) < 126:
            cabeca.append(0x80 | len(dados))
        elif len(dados) < 65536:
            cabeca += bytes([0x80 | 126]) + len(dados).to_bytes(2, "big")
        else:
            cabeca += bytes([0x80 | 127]) + len(dados).to_bytes(8, "big")
        self.s.sendall(bytes(cabeca) + mascara + bytes(b ^ mascara[i % 4] for i, b in enumerate(dados)))

    def _ler(self, n: int) -> bytes:
        while len(self.sobra) < n:
            parte = self.s.recv(1 << 16)
            if not parte:
                raise ConnectionError("o Chrome fechou a ligação")
            self.sobra += parte
        pedaco, self.sobra = self.sobra[:n], self.sobra[n:]
        return pedaco

    def receber(self) -> str:
        mensagem = b""
        while True:
            b0, b1 = self._ler(2)
            tamanho = b1 & 0x7F
            if tamanho == 126:
                tamanho = int.from_bytes(self._ler(2), "big")
            elif tamanho == 127:
                tamanho = int.from_bytes(self._ler(8), "big")
            mascara = self._ler(4) if b1 & 0x80 else b""
            dados = self._ler(tamanho)
            if mascara:
                dados = bytes(b ^ mascara[i % 4] for i, b in enumerate(dados))
            tipo = b0 & 0x0F
            if tipo == 8:
                raise ConnectionError("o Chrome fechou a ligação")
            if tipo in (9, 10):
                continue
            mensagem += dados
            if b0 & 0x80:
                return mensagem.decode("utf-8")


def achar_o_chrome() -> str | None:
    candidatos = [os.environ.get("CHROME", ""), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                  "/Applications/Chromium.app/Contents/MacOS/Chromium",
                  str(Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe"),
                  str(Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Google/Chrome/Application/chrome.exe"),
                  *(shutil.which(n) or "" for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"))]
    return next((c for c in candidatos if c and Path(c).is_file()), None)


class Navegador:
    def __init__(self, perfil: Path):
        chrome = achar_o_chrome()
        if not chrome:
            raise RuntimeError("não achei o Chrome (dê o caminho na variável CHROME)")
        self.processo = subprocess.Popen([chrome, "--headless=new", "--disable-gpu", "--disable-background-networking", "--no-first-run", "--no-default-browser-check",
                                          "--remote-debugging-port=0", f"--user-data-dir={perfil}", "--host-resolver-rules=MAP * ~NOTFOUND",
                                          "--window-size=1600,900", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        porta_arq = perfil / "DevToolsActivePort"
        limite = time.time() + 30
        while not porta_arq.is_file() or not porta_arq.read_text().strip():
            if time.time() > limite:
                raise RuntimeError("o Chrome não abriu a porta de depuração em 30 s")
            time.sleep(0.1)
        porta = porta_arq.read_text().split("\n")[0].strip()
        sem_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        alvos = json.loads(sem_proxy.open(f"http://127.0.0.1:{porta}/json/list", timeout=10).read())
        self.ws = Ligacao(next(a for a in alvos if a.get("type") == "page")["webSocketDebuggerUrl"])
        self.n, self.eventos, self.arrasto = 0, [], None
        self.erros: list[str] = []
        self.pedidos_para_fora: list[str] = []
        self.leituras: list[float] = []
        for metodo in ("Page.enable", "Runtime.enable", "Log.enable", "Network.enable"):
            self.chamar(metodo)
        self.chamar("Input.setInterceptDrags", {"enabled": True})

    def _evento(self, d: dict) -> None:
        metodo, p = d.get("method"), d.get("params", {})
        if metodo == "Input.dragIntercepted":
            self.arrasto = p["data"]
        elif metodo == "Runtime.exceptionThrown":
            det = p.get("exceptionDetails", {})
            self.erros.append(det.get("exception", {}).get("description") or det.get("text", "erro"))
        elif metodo == "Runtime.consoleAPICalled" and p.get("type") == "error":
            self.erros.append("console.error: " + " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", [])))
        elif metodo == "Log.entryAdded" and p.get("entry", {}).get("level") == "error":
            self.erros.append("log: " + p["entry"].get("text", "") + " " + p["entry"].get("url", ""))
        elif metodo == "Network.requestWillBeSent":
            url = p.get("request", {}).get("url", "")
            if url.startswith("file:") and urllib.parse.urlparse(url).path.endswith("/quadro-data.js"):
                self.leituras.append(p["timestamp"])
            if not url.startswith(("file:", "data:", "about:", "blob:")):
                self.pedidos_para_fora.append(url)
        elif metodo == "Page.loadEventFired":
            self.eventos.append(metodo)

    def chamar(self, metodo: str, params: dict | None = None) -> dict:
        self.n += 1
        ident = self.n
        self.ws.enviar(json.dumps({"id": ident, "method": metodo, "params": params or {}}))
        while True:
            d = json.loads(self.ws.receber())
            if d.get("id") == ident:
                if "error" in d:
                    raise RuntimeError(f"{metodo}: {d['error'].get('message')}")
                return d.get("result", {})
            self._evento(d)

    def js(self, expressao: str):
        r = self.chamar("Runtime.evaluate", {"expression": expressao, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in r:
            raise RuntimeError("o código do teste falhou na página: " + r["exceptionDetails"].get("exception", {}).get("description", r["exceptionDetails"].get("text", "")))
        return r.get("result", {}).get("value")

    def esperar(self, segundos: float) -> None:
        self.js(f"new Promise(f => setTimeout(f, {int(segundos * 1000)}))")

    def esperar_que(self, expressao: str, segundos: float) -> bool:
        limite = time.time() + segundos
        while time.time() < limite:
            if self.js(f"!!({expressao})"):
                return True
            self.esperar(0.1)
        return False

    def largura(self, px: int) -> None:
        self.chamar("Emulation.setDeviceMetricsOverride", {"width": px, "height": 900, "deviceScaleFactor": 1, "mobile": False})

    def abrir(self, pagina: Path, esperar_o_quadro: bool = True) -> None:
        self.eventos.clear()
        self.chamar("Page.navigate", {"url": pagina.resolve().as_uri()})
        limite = time.time() + 15
        while "Page.loadEventFired" not in self.eventos and time.time() < limite:
            self.chamar("Runtime.evaluate", {"expression": "1"})
            time.sleep(0.05)
        if esperar_o_quadro and not self.esperar_que(JS_PRONTO, 8):
            raise AssertionError("o quadro visível não apareceu em 8 s")

    def tecla(self, nome: str, codigo: int) -> None:
        for tipo in ("keyDown", "keyUp"):
            self.chamar("Input.dispatchKeyEvent", {"type": tipo, "key": nome, "code": nome, "windowsVirtualKeyCode": codigo})

    def mouse(self, tipo: str, p: dict, **extra) -> None:
        self.chamar("Input.dispatchMouseEvent", {"type": tipo, "x": p["x"], "y": p["y"], "button": "left",
                                                  "buttons": 0 if tipo == "mouseReleased" else 1, "clickCount": 1, **extra})

    def centro(self, seletor: str) -> dict:
        p = self.js(f"(()=>{{const e=document.querySelector({json.dumps(seletor)}); if(!e) return null; e.scrollIntoView({{block:'nearest'}});"
                    f" const r=e.getBoundingClientRect(); return {{x:r.x+r.width/2, y:r.y+Math.min(r.height/2,200)}}}})()")
        if not p:
            raise AssertionError(f"não achei {seletor} na página")
        return p

    def clicar(self, seletor: str) -> None:
        p = self.centro(seletor)
        self.mouse("mousePressed", p)
        self.mouse("mouseReleased", p)
        time.sleep(0.4)  # sem esperar pela página: o clique pode trocar de página

    def endereco(self, segundos: float, termina_em: str) -> str:
        """Espera o endereço da página terminar em `termina_em` (aguenta a troca de página no meio)."""
        limite, atual = time.time() + segundos, ""
        while time.time() < limite:
            try:
                atual = self.js("location.href") or ""
            except (RuntimeError, ConnectionError):
                atual = "(trocando de página)"
            if urllib.parse.urlparse(atual).path.endswith(termina_em):
                return atual
            time.sleep(0.1)
        return atual

    def marcar(self, procura_js: str) -> str | None:
        """Põe `data-alvo-do-teste` no primeiro elemento visível que a função JS `e => bool` aceitar; devolve o começo dele."""
        return self.js("(()=>{" + JS_VISIVEL + "document.querySelectorAll('[data-alvo-do-teste]').forEach(e=>e.removeAttribute('data-alvo-do-teste'));"
                       "const aceita=" + procura_js + ";const e=[...document.querySelectorAll('a,button,[role=button],[role=link]')].filter(vis).find(aceita);"
                       "if(!e)return null;e.setAttribute('data-alvo-do-teste','1');return e.outerHTML.slice(0,160)})()")

    def arrastar_com_o_mouse(self, seletor: str, ate: dict) -> bool:
        """Arrasto forçado de mouse de verdade: aperta no cartão, anda em 15 passos até o alvo e solta lá.
        Se o navegador começar um arrasto (algo arrastável), solta lá também. Devolve se houve arrasto."""
        self.arrasto = None
        de = self.centro(seletor)
        self.mouse("mousePressed", de)
        for i in range(1, 16):
            self.mouse("mouseMoved", {"x": de["x"] + (ate["x"] - de["x"]) * i / 15, "y": de["y"] + (ate["y"] - de["y"]) * i / 15})
        if self.arrasto:
            for tipo in ("dragEnter", "dragOver", "drop"):
                self.chamar("Input.dispatchDragEvent", {"type": tipo, "x": ate["x"], "y": ate["y"], "data": self.arrasto})
        self.mouse("mouseReleased", ate)
        return self.arrasto is not None

    def fechar(self) -> None:
        try:
            # Peça a saída normal antes de remover o perfil, inclusive os arquivos em uso no Windows.
            if self.processo.poll() is None:
                self.ws.enviar(json.dumps({"id": self.n + 1, "method": "Browser.close"}))
        except OSError:
            pass  # a conexão pode já ter sido fechada pelo Chrome
        finally:
            self.ws.s.close()
            try:
                self.processo.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.processo.kill()
                self.processo.wait(timeout=10)


JS_VISIVEL = ("const vis=e=>{if(!e)return false;const r=e.getBoundingClientRect();const s=getComputedStyle(e);"
              "return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'&&Number(s.opacity)>0.05};")
JS_PRONTO = "document.querySelector('#conteudo .coluna[data-coluna] .cartoes')?.getBoundingClientRect().width > 0"
CARTOES = "#conteudo .coluna[data-coluna] .cartoes article[data-cartao]"
JS_TITULOS = f"[...document.querySelectorAll('{CARTOES} .k-titulo')].map(x=>x.textContent.trim())"
JS_ONDE = """Object.fromEntries([...document.querySelectorAll('#conteudo .coluna[data-coluna]')].map(c=>
    [c.querySelector('.c-nome').textContent.trim(), [...c.querySelectorAll('article[data-cartao] .k-titulo')].map(x=>x.textContent.trim())]))"""
JS_EDITAR = "(()=>{" + JS_VISIVEL + r"""
    const campos=[...document.querySelectorAll('input,textarea,select,[contenteditable]:not([contenteditable=false]),[role=textbox],[role=checkbox],.jc-item,.atribuir,.bt-feito')]
        .filter(vis).map(e=>e.tagName+' '+e.className);
    const proibido=/criar|\bnov[oa]\b|adicionar|acrescentar|apagar|excluir|remover|lixeira|exportar|baixar|estilo|duplicar|arquivar|^\+$|editar|atribuir|conclu[ií]|reabrir|comentar|enviar|exemplo|checklist/i;
    const botoes=[...document.querySelectorAll('button,[role=button],a[href],summary')].filter(vis)
        .filter(b=>!b.matches('article[data-cartao]')).map(b=>((b.getAttribute('aria-label')||'')+' '+(b.title||'')+' '+b.textContent).trim()).filter(t=>proibido.test(t));
    return {campos, botoes}
})()"""
JS_EXEMPLO = "(()=>{" + JS_VISIVEL + """
    return [...document.querySelectorAll('summary,a,button,[role=button]')].some(e=>vis(e)&&/exemplo/i.test(
        e.textContent+' '+e.title+' '+e.getAttribute('aria-label')))
})()"""
JS_GRAVACOES = """Array.isArray(window.QUADRO_GRAVACOES)
    ? window.QUADRO_GRAVACOES.length : window.janelaDoRamifica?.gravacoes?.() ?? null"""
JS_LOGO = ("(()=>{" + JS_VISIVEL +
           "const txt=e=>((e.textContent||'')+' '+(e.getAttribute('aria-label')||'')+' '+(e.getAttribute('alt')||'')).replace(/\\s+/g,' ');"
           "const logo=[...document.querySelectorAll('body *')].filter(vis).filter(e=>e.getBoundingClientRect().top<120)"
           ".filter(e=>{const t=txt(e).toLowerCase();return t.includes('δ-11')&&t.includes('centro de comando')});"
           "const ramifica=[...document.querySelectorAll('body *')].filter(vis).filter(e=>/ramifica/i.test((e.getAttribute('aria-label')||'')+' '+(e.getAttribute('alt')||'')+' '+[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join(' ')));"
           "return {logo:logo.length, ramifica:ramifica.map(e=>e.outerHTML.slice(0,80))}})()")
JS_CORES = ("(()=>{" + JS_VISIVEL +
            "const lum=c=>{const v=c.match(/[\\d.]+/g).map(Number).slice(0,3).map(x=>{x/=255;return x<=0.03928?x/12.92:((x+0.055)/1.055)**2.4});return 0.2126*v[0]+0.7152*v[1]+0.0722*v[2]};"
            "const fundo=e=>{for(;e;e=e.parentElement){const m=getComputedStyle(e).backgroundColor.match(/[\\d.]+/g);if(m&&(m.length<4||Number(m[3])>0.5))return getComputedStyle(e).backgroundColor}return 'rgb(255,255,255)'};"
            "const medir=e=>{if(!e)return null;const c=getComputedStyle(e).color,f=fundo(e),a=lum(c),b=lum(f);return {cor:c,fundo:f,contraste:(Math.max(a,b)+0.05)/(Math.min(a,b)+0.05)}};"
            "const comTexto=(raiz,t)=>raiz?[...raiz.querySelectorAll('*')].filter(vis).find(e=>[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.includes(t))):null;"
            "const logo=[...document.querySelectorAll('body *')].filter(vis).filter(e=>e.getBoundingClientRect().top<120).find(e=>[...e.childNodes].some(n=>n.nodeType===3&&/centro de comando/i.test(n.textContent)));"
            "const area=document.querySelector('.area')||document.querySelector('[data-tela=\"quadro\"]');"
            "return {tema:document.documentElement.dataset.tema||'', area:area?lum(fundo(area)):null, barra:medir(logo),"
            "cartao:medir(comTexto(document.querySelector('#conteudo'),'Lembrete que repete')),"
            "janela:medir(document.querySelector('.jc .jc-titulo'))}})()")


def cartao_de_mentira(ident: str, secao: str, ordem: int, titulo: str, nota: str, dono: str, atividade=None, tags=None, **proprios) -> dict:
    own = {"text": titulo, "note": nota, "owner": dono, "due": "", "start": "", "priority": "", "progress": 0,
           "checklist": [], "comments": [], "subtasks": [], "time": None, "watchers": [], "progressManual": False, "prevProgress": None}
    own.update(proprios)
    return {"id": ident, "section": secao, "order": ordem, "archived": False, "tags": tags or [], "ref": None, "createdAt": 1798400000000, "by": "CRONOS",
            "relations": [], "activity": atividade or [{"by": dono, "text": "começou", "at": 1798400000000}], "own": own}


def mapa_de_mentira(ident: str, titulo: str, cartoes: list[dict]) -> dict:
    secoes = [{"id": c, "name": NOMES_DAS_COLUNAS[c], "color": "gray", "limit": None, "doneAt100": c == "concluido", "collapsed": False, "autos": []}
              for c in COLUNAS]
    return {"id": ident, "titulo": titulo, "versaoLida": 1, "naLixeira": False,
            "mapa": {"kind": "board", "title": titulo, "tags": [], "sections": secoes, "cards": cartoes}}


NOTA_LONGA = "".join(f"Linha {i} do brief: o lembrete toca na hora e repete.\n" for i in range(1, 41)) + \
    'Marcação: <b data-xss="1">negrito</b> <img src=x onerror="window.QUADRO_XSS=1">\n'


PROJETO = "Lembretes do dia"
NOTA_DO_T2 = ("Quem faz: FRONT 1 · Quem confere: Inspetor\n\nPOR QUE FAZER\n" + NOTA_LONGA +
              "\nCRITÉRIO\nA tela mostra a hora marcada.\nO lembrete repete a cada 5 minutos.\n\nLIMITES\nSó a tela do lembrete.\n")
COMENTARIOS_DO_T2 = [{"id": "T2-c0", "by": "FRONT 1", "text": "O que fiz: a tela com a hora em destaque.", "at": 1798400000000},
                     {"id": "T2-c1", "by": "FRONT 1", "text": "Onde está: telas/lembrete/mostrar-hora.tsx", "at": 1798400000000}]


def dados_principais(t1_em: str = "fazendo", nota_extra: str = "") -> dict:
    cartoes = [cartao_de_mentira("T1", t1_em, 1, "Leis do lembrete", "Brief do T1.", "BACK", progress=100 if t1_em == "concluido" else 0),
               cartao_de_mentira("T2", "a_fazer", 1, "Lembrete que repete", NOTA_DO_T2 + nota_extra, "FRONT 1", tags=["front", "onda-2"],
                                 progress=37, comments=COMENTARIOS_DO_T2, due="2026-12-30", start="2026-12-20"),
               cartao_de_mentira("T3", "bloqueado", 1, "Chave do envio", "Brief do T3.", "SHIELD"),
               cartao_de_mentira("T4", "concluido", 1, "Cores do lembrete", "Brief do T4.", "PIXEL", progress=100,
                                 atividade=[{"by": "INSPETOR 1", "text": "aprovou", "at": 1798400010000},
                                            {"by": "PIXEL", "text": "começou", "at": 1798400000000}])]
    cartoes += [cartao_de_mentira(f"E{i}", "a_fazer", i + 2, f"Cartão de enchimento {i}", f"Brief de enchimento {i}.", "FRONT") for i in range(1, 41)]
    return {"projeto": PROJETO, "camada_atual": 3, "mapas": [mapa_de_mentira("camada-3", "Camada 3 · Coração", cartoes)]}


def dados_de_abas(n: int) -> dict:
    mapas = [mapa_de_mentira(f"funcionalidade-equipe-{i}", f"Equipe número {i} com um nome comprido de verdade",
                             [cartao_de_mentira(f"Q{i}A", "fazendo", 1, f"cartao-da-equipe-{i}-a", "a", "BACK"),
                              cartao_de_mentira(f"Q{i}B", "a_fazer", 2, f"cartao-da-equipe-{i}-b", "b", "FRONT")]) for i in range(1, n + 1)]
    return {"projeto": PROJETO, "camada_atual": 5, "mapas": [mapa_de_mentira("camada-5", "Camada 5", []), *mapas]}


def dados_de_uma_camada(n: int) -> dict:
    return {"projeto": PROJETO, "camada_atual": n, "mapas": [mapa_de_mentira(f"camada-{n}", f"Camada {n}", [cartao_de_mentira(f"C{n}", "fazendo", 1, f"cartao-da-camada-{n}", "x", "BACK")])]}


class Pagina:
    """Uma pasta de painel de mentira (cópia de painel/), o Chrome aberto nela e a troca do quadro-data.js."""
    pasta: Path | None = None
    nav: Navegador | None = None
    painel: Path = PAINEL

    @classmethod
    def preparar(cls, base: Path) -> None:
        cls.pasta = base / "painel"
        shutil.copytree(cls.painel, cls.pasta, ignore=shutil.ignore_patterns("__pycache__"))
        # Evita tomar a tela de exemplo embutida como se fosse o painel instalado.
        for nome, variavel, valor in (("kanban", "KANBAN_DATA", {"projeto": PROJETO, "fase_atual": "Camada 3 · Coração"}),
                                      ("pulsos", "D11_PULSOS", {}), ("monitor", "D11_MONITOR", {"alertas": []}),
                                      ("medidas", "D11_MEDIDAS", {}), ("seladas", "D11_SELADAS", [1, 2])):
            escrever(cls.pasta / f"{nome}-data.js", f"window.{variavel} = {json.dumps(valor)};\n")
        cls.nav = Navegador(base / "perfil")

    @classmethod
    def dados(cls, dados: dict) -> None:
        provisorio = cls.pasta / ".quadro-data.js.tmp"
        provisorio.write_text("window.QUADRO_DADOS = " + json.dumps(dados, ensure_ascii=False) + ";\n", encoding="utf-8")
        os.replace(provisorio, cls.pasta / "quadro-data.js")

    @classmethod
    def abrir(cls, dados: dict, largura: int = 1600) -> Navegador:
        if not (cls.pasta / "quadro.html").is_file():
            raise Falta(f"falta {cls.painel / 'quadro.html'} (o construtor ainda não fez a página)")
        if not (cls.pasta / "quadro" / "quadro-junto.js").is_file():
            raise Falta(f"falta {cls.painel / 'quadro' / 'quadro-junto.js'} (o código juntado)")
        cls.dados(dados)
        cls.nav.largura(largura)
        cls.nav.abrir(cls.pasta / "quadro.html")
        return cls.nav


def marcar_cartao(nav, titulo):
    if not nav.marcar(f"e=>e.matches('{CARTOES}')&&e.querySelector('.k-titulo')?.textContent.trim()==={json.dumps(titulo)}"):
        raise AssertionError(f"cartão visível ausente: {titulo}")
    return "[data-alvo-do-teste]"


def abrir_cartao(nav, titulo):
    nav.clicar(marcar_cartao(nav, titulo))
    if not nav.esperar_que("document.querySelector('.jc .jc-titulo')?.textContent.trim()===" + json.dumps(titulo), 3):
        raise AssertionError(f"a janela de leitura não abriu para {titulo}")


def pagina_nada_arrasta_e_nada_de_editar():
    nav = Pagina.abrir(dados_principais())
    arrasto = nav.js("document.querySelectorAll('[draggable=true]').length")
    onde = nav.js(JS_ONDE)
    editar = nav.js(JS_EDITAR)
    certo = list(onde) == ["A fazer", "Fazendo", "Esperando o dono", "Conferindo", "Concluídas"] \
        and sum(map(len, onde.values())) == 44 and onde["Concluídas"] == ["Cores do lembrete"] \
        and not arrasto and not any(editar.values())
    return certo, f"colunas={[(c,len(t)) for c,t in onde.items()]} arrastáveis={arrasto} controles proibidos={editar}"


def pagina_arrasto_forcado_nao_move_nem_grava():
    nav = Pagina.abrir(dados_principais())
    arquivo = Pagina.pasta / "quadro-data.js"
    antes, onde = arquivo.read_bytes(), nav.js(JS_ONDE)
    alvo = nav.centro('#conteudo .coluna:last-child .cartoes')
    houve_arrasto = nav.arrastar_com_o_mouse(marcar_cartao(nav, "Leis do lembrete"), alvo)
    nav.esperar(1)
    sobras = nav.js("""document.querySelectorAll('#conteudo .coluna.destino,#conteudo .cai,#conteudo .cartao.saindo').length +
        [...document.querySelectorAll('#conteudo article[data-cartao]')].filter(x=>getComputedStyle(x).visibility==='hidden').length""")
    gravacoes = nav.js(JS_GRAVACOES)
    certo = not houve_arrasto and onde == nav.js(JS_ONDE) and "Leis do lembrete" in onde.get("Fazendo", []) \
        and gravacoes == 0 and arquivo.read_bytes() == antes and not sobras
    return certo, f"arrastou={houve_arrasto} gravações={gravacoes} sobras={sobras}"


def pagina_botao_no_centro_de_comando_abre_o_quadro():
    if not (Pagina.pasta / "painel.html").is_file():
        raise Falta(f"falta {Pagina.painel / 'painel.html'}")
    nav = Pagina.nav
    if (Pagina.pasta / "quadro.html").is_file():
        Pagina.dados(dados_principais())
    nav.largura(1600)
    nav.abrir(Pagina.pasta / "painel.html", esperar_o_quadro=False)
    nav.esperar(1.0)
    if nav.js(JS_EXEMPLO):
        return False, "o painel exibe o botão Exemplo"
    alvo = nav.marcar("e=>/abrir o quadro/i.test(e.textContent+' '+e.getAttribute('aria-label'))")
    if not alvo:
        return False, "falta o botão visível Abrir o quadro no painel"
    nav.clicar("[data-alvo-do-teste]")
    chegou = nav.endereco(8, "/quadro.html")
    abriu = urllib.parse.urlparse(chegou).path.endswith("/quadro.html") and nav.esperar_que(JS_PRONTO, 8)
    return abriu and not nav.pedidos_para_fora, f"abriu={abriu} pedidos para fora={len(nav.pedidos_para_fora)}"


def pagina_botao_voltar_ao_centro_de_comando():
    nav = Pagina.abrir(dados_principais())
    if not nav.marcar("e=>/voltar ao painel/i.test(e.textContent+' '+e.getAttribute('aria-label'))"):
        return False, "falta o botão visível Voltar ao painel"
    nav.clicar("[data-alvo-do-teste]")
    chegou = nav.endereco(8, "/painel.html")
    return urllib.parse.urlparse(chegou).path.endswith("/painel.html") and not nav.js(JS_EXEMPLO), "não voltou ao painel sem Exemplo"


def pagina_clique_mostra_o_brief_inteiro_como_texto():
    nav = Pagina.abrir(dados_principais())
    alvo = marcar_cartao(nav, "Lembrete que repete")
    cartao = nav.js("(()=>{" + JS_VISIVEL + """
        const c=document.querySelector('[data-alvo-do-teste]'), a=c.querySelector('.k-agente'), v=c.querySelector('.d11-avatar');
        return vis(a)&&vis(v)&&!a.contains(v)&&a.textContent.trim()==='FRONT 1'&&
          c.querySelector('.k-progresso')?.innerText.trim()==='37%'&&c.querySelector('.k-tags')?.innerText.includes('onda-2')
    })()""")
    nav.clicar(alvo)
    if not nav.esperar_que("document.querySelector('.jc .d11-brief[aria-expanded=false]')", 3):
        return False, "não abriu a janela com o botão para ler o brief"
    inicial = nav.js("""(()=>{
        const b=document.querySelector('.jc .d11-brief'), p=b.parentElement;
        window.__campo=p;
        return document.querySelectorAll('.jc .d11-brief').length===1&&/ver brief completo/i.test(b.textContent)&&
            (p.querySelector('.d11-continuacao')?.offsetHeight||0)===0 && p.offsetHeight
    })()""")
    nav.clicar(".jc .d11-brief")
    janela = nav.js("(()=>{" + JS_VISIVEL + """
        const j=document.querySelector('.jc'), b=j.querySelector('.d11-brief'), c=j.querySelector('.d11-continuacao');
        return {mesmo:b.parentElement===window.__campo&&window.__campo.contains(c)&&vis(c)&&b.getAttribute('aria-expanded')==='true',
            altura:b.parentElement.offsetHeight, texto:c?.innerText||'', historico:j.querySelector('.ativ')?.innerText||'',
            agente:vis(j.querySelector('.d11-quem .d11-avatar'))&&j.querySelector('.d11-quem').innerText.includes('FRONT 1'),
            progresso:j.querySelector('.prog')?.innerText.includes('37%'), tags:j.querySelector('.tagz')?.innerText.includes('onda-2'),
            lista:/checklist/i.test(j.innerText), html:window.QUADRO_XSS===1||!!document.querySelector('[data-xss]')}
    })()""")
    texto, historico = janela.pop("texto"), janela.pop("historico")
    sem_cortes = NOTA_DO_T2.strip() in texto
    registros = all(x["text"] in historico for x in COMENTARIOS_DO_T2) and "começou" in historico
    campos = nav.js(JS_EDITAR)
    nav.clicar(".jc .d11-brief")
    recolheu = nav.js("""document.querySelector('.jc .d11-brief[aria-expanded=false]')?.parentElement===window.__campo &&
        (window.__campo.querySelector('.d11-continuacao')?.offsetHeight||0)===0""")
    certo = cartao and inicial and janela["altura"] > inicial and janela["mesmo"] and sem_cortes and registros and recolheu \
        and janela["agente"] and janela.get("progresso") and janela.get("tags") and not janela["lista"] and not janela["html"] \
        and not any(campos.values()) and nav.js(JS_GRAVACOES) == 0
    return certo, f"cartão={cartao} inicial={inicial} janela={janela} texto inteiro={sem_cortes} registros={registros} recolheu={recolheu} controles={campos}"


def pagina_concluida_e_teclado():
    nav = Pagina.abrir(dados_principais())
    alvo = marcar_cartao(nav, "Cores do lembrete")
    nav.js(f"document.querySelector('{alvo}').focus()")
    nav.tecla("Enter", 13)
    if not nav.esperar_que("document.querySelector('.jc .d11-participantes')", 3):
        return False, "Enter não abriu a tarefa concluída com os participantes"
    pessoas = nav.js("(()=>{" + JS_VISIVEL + """
        return [...document.querySelectorAll('.jc .d11-pessoa')].filter(e=>vis(e.querySelector('.d11-avatar'))).map(e=>e.innerText)
    })()""")
    texto = nav.js("document.querySelector('.jc').innerText")
    campos = nav.js(JS_EDITAR)
    nav.tecla("Escape", 27)
    voltou = nav.esperar_que("!document.querySelector('.jc') && document.activeElement.matches('[data-alvo-do-teste]')", 2)
    certo = voltou and "100%" in texto and len(pessoas) == 2 and all(any(n in p for p in pessoas) for n in ("PIXEL", "INSPETOR 1")) \
        and not any(campos.values()) and nav.js(JS_GRAVACOES) == 0
    return certo, f"participantes={pessoas} voltou ao cartão={voltou} controles={campos}"


def pagina_rele_o_arquivo_sem_piscar():
    nav = Pagina.abrir(dados_principais())
    abrir_cartao(nav, "Lembrete que repete")
    nav.clicar(".jc .d11-brief")
    rolagem = nav.js("""(()=>{
        const e=[...document.querySelectorAll('#conteudo .cartoes')].find(x=>x.scrollHeight>x.clientHeight+150);
        if (!e) return 0;
        e.scrollTop=150;
        window.__sumiu=0;
        window.__vigia=setInterval(()=>{if(!document.querySelector('#conteudo article[data-cartao]')||!document.querySelector('.jc'))window.__sumiu++},20);
        return e.scrollTop
    })()""")
    Pagina.dados(dados_principais(t1_em="concluido", nota_extra="LINHA NOVA DA RELEITURA\n"))
    inicio = time.monotonic()
    andou = nav.esperar_que(f"({JS_ONDE})['Concluídas']?.includes('Leis do lembrete')", 8)
    tempo = time.monotonic() - inicio
    nav.esperar(0.5)
    depois = nav.js("""({
        sumiu:window.__sumiu,
        janela:document.querySelector('.jc .d11-continuacao')?.innerText.includes('LINHA NOVA DA RELEITURA'),
        aberta:!!document.querySelector('.jc .d11-brief[aria-expanded=true]'),
        rolagem:[...document.querySelectorAll('#conteudo .cartoes')].find(x=>x.scrollHeight>x.clientHeight+150)?.scrollTop
    })""")
    nav.js("clearInterval(window.__vigia)")
    certo = andou and depois.get("sumiu") == 0 and depois.get("aberta") and depois.get("janela") and rolagem > 0 \
        and abs((depois.get("rolagem") or 0) - rolagem) <= 3
    return certo, f"o cartão andou={andou} ({tempo:.1f} s) rolagem antes={rolagem} depois={depois}"


def pagina_vazia_registro_e_troca_de_camada():
    dados = {"projeto": PROJETO, "camada_atual": 1, "mapas": [mapa_de_mentira("camada-1", "Camada 1", [])]}
    nav = Pagina.abrir(dados)
    if nav.js(JS_TITULOS) or nav.js(JS_EXEMPLO) or not nav.js("document.querySelector('#conteudo').innerText.trim()"):
        return False, "a abertura da Camada 1 inventou cartões ou não mostrou o quadro vazio"
    registro = cartao_de_mentira("pixel-1", "fazendo", 1, "Desenhar a agenda", "Desenhei a primeira opção.", "PIXEL 1")
    registro["registro"] = True
    dados["mapas"][0]["mapa"]["cards"] = [registro]
    Pagina.dados(dados)
    if not nav.esperar_que(f"({JS_TITULOS}).includes('Desenhar a agenda')", 8):
        return False, "o registro sem brief não chegou à camada aberta"
    abrir_cartao(nav, "Desenhar a agenda")
    rotulo = nav.js("document.querySelector('.jc .d11-brief')?.innerText || ''")
    if "registro" not in rotulo.lower():
        return False, "faltou a opção de ler o registro sem brief"
    nav.clicar(".jc .d11-brief")
    leu = nav.js("document.querySelector('.jc .d11-continuacao')?.innerText.includes('Desenhei a primeira opção.')")
    nav.tecla("Escape", 27)
    Pagina.dados(dados_de_uma_camada(2))
    trocou = nav.esperar_que(f"({JS_TITULOS}).join() === 'cartao-da-camada-2' && /camada 2/i.test(document.querySelector('#barra').innerText)", 8)
    return leu and trocou, f"registro lido={leu} passagem para a 2={trocou}"


def escolher_aba(nav, nome):
    if not nav.marcar("e=>e.matches('#abas [data-equipe]')&&e.textContent.trim().startsWith(" + json.dumps(nome) + ")"):
        raise AssertionError("aba ausente: " + nome)
    nav.clicar("[data-alvo-do-teste]")
    return nav.js("""(()=>{
        const abas=document.querySelectorAll('#abas [data-equipe][aria-pressed=true]');
        if(abas.length!==1)return false;
        const r=abas[0].getBoundingClientRect(), b=document.querySelector('#abas').getBoundingClientRect();
        return r.left>=b.left-1 && r.right<=b.right+1 && r.right<=innerWidth && r.left>=0 && abas[0].textContent.trim().startsWith(""" +
        json.dumps(nome) + ")})()")


def pagina_abas(n: int):
    def caso():
        dados = dados_de_abas(n)
        nav = Pagina.abrir(dados)
        abas = nav.js("(()=>{" + JS_VISIVEL + """
            return [...document.querySelectorAll('#abas [data-equipe]')].filter(vis).map(a=>({
                texto:a.textContent.trim(), selecionada:a.getAttribute('aria-pressed'), topo:Math.round(a.getBoundingClientRect().top)}))
        })()""")
        todas = [m for m in abas if m["texto"].startswith("Todas as equipes") and m["selecionada"] == "true"]
        uma_linha = len({a["topo"] for a in abas}) == 1
        nomes = [m["titulo"] for m in dados["mapas"][1:]]
        todos = sorted(f"cartao-da-equipe-{i}-{s}" for i in range(1, n+1) for s in ("a", "b"))
        if len(abas) != n+1 or len(todas) != 1 or not uma_linha or sorted(nav.js(JS_TITULOS)) != todos \
                or not all(any(a["texto"].startswith(nome) for a in abas) for nome in nomes):
            return False, f"esperava Todas e {n} abas numa linha, achei {len(abas)}, Todas marcada={len(todas)}, uma linha={uma_linha}"
        for i in sorted({1, max(1, n // 2), n}):
            visivel = escolher_aba(nav, nomes[i-1])
            titulos = sorted(nav.js(JS_TITULOS))
            if not visivel or titulos != [f"cartao-da-equipe-{i}-a", f"cartao-da-equipe-{i}-b"]:
                return False, f"aba {i} visível={visivel}, títulos={titulos[:4]}"
        voltou = escolher_aba(nav, "Todas as equipes")
        return voltou and sorted(nav.js(JS_TITULOS)) == todos, "a volta para Todas não restaurou o conjunto"
    return caso


def pagina_ids_iguais_em_equipes():
    mapas = [mapa_de_mentira("camada-5", "Camada 5", [])]
    for nome in ("agenda", "pagamento"):
        c = cartao_de_mentira("back-1", "fazendo", 1, "Conferir o prazo", "Instrução da equipe " + nome, "BACK 1")
        mapas.append(mapa_de_mentira("funcionalidade-" + nome, nome, [c]))
    d = {"projeto": PROJETO, "camada_atual": 5, "mapas": mapas}
    nav = Pagina.abrir(d)
    if nav.js(JS_TITULOS) != ["Conferir o prazo"]*2:
        return False, "o quadro juntou cartões com o mesmo nome em equipes diferentes"
    for nome, outra in (("agenda", "pagamento"), ("pagamento", "agenda")):
        if not nav.marcar(f"e=>e.matches('{CARTOES}')&&e.innerText.toLowerCase().includes('{nome}')"):
            return False, f"cartão sem nome da equipe {nome}"
        nav.clicar("[data-alvo-do-teste]")
        if not nav.esperar_que("document.querySelector('.jc .d11-brief')", 2):
            return False, f"não abriu o brief da equipe {nome}"
        nav.clicar(".jc .d11-brief")
        texto = nav.js("document.querySelector('.jc .d11-continuacao')?.innerText || ''")
        quem = nav.js("document.querySelector('.jc .d11-quem')?.innerText.toLowerCase() || ''")
        if nome not in quem or nome not in texto or outra in texto:
            return False, f"o cartão de {nome} mostra instruções ou nome de outra equipe"
        nav.tecla("Escape", 27)
        if not nav.esperar_que("!document.querySelector('.jc')", 2):
            return False, "a janela não fechou"
    if not escolher_aba(nav, "agenda"):
        return False, "a equipe agenda não pôde ser selecionada"
    mapas[1]["mapa"]["cards"][0]["own"]["text"] = "Prazo renovado"
    Pagina.dados(d)
    manteve = nav.esperar_que(f"({JS_TITULOS}).join()==='Prazo renovado'", 8)
    return manteve, "a releitura perdeu a seleção da equipe ou não atualizou o título"


def pagina_abas_so_na_camada_5():
    falhas = []
    for n in range(1, 8):
        nav = Pagina.abrir(dados_de_uma_camada(n))
        abas = nav.js("(()=>{" + JS_VISIVEL + "return [...document.querySelectorAll('#abas,#abas [data-equipe]')].some(vis)})()")
        topo = nav.js("document.querySelector('#barra')?.innerText.toLowerCase() || ''")
        if abas or nav.js(JS_TITULOS) != [f"cartao-da-camada-{n}"] or PROJETO.lower() not in topo or f"camada {n}" not in topo:
            falhas.append(n)
    return not falhas, f"camadas com abas indevidas ou sem o projeto, camada ou tarefa certos no topo e no quadro={falhas}"


def pagina_temas_claro_e_escuro():
    nav = Pagina.abrir(dados_principais())
    medidas = {}
    for vez in range(2):
        if vez:
            nav.clicar("#botao-tema")
        abrir_cartao(nav, "Lembrete que repete")
        m = nav.js(JS_CORES)
        medidas[m["tema"]] = m
        nav.tecla("Escape", 27)
        if not nav.esperar_que("!document.querySelector('.jc')", 2):
            return False, "não fechou a janela para mudar o tema"
    escuro, claro = medidas.get("escuro"), medidas.get("claro")
    bons = lambda m: m and all(m.get(k) and m[k]["contraste"] >= 4.5 for k in ("barra", "cartao", "janela"))
    certo = bool(escuro and claro and escuro["area"] is not None and escuro["area"] < 0.05 and claro["area"] > 0.8 and bons(escuro) and bons(claro))
    return certo, json.dumps(medidas, ensure_ascii=False)[:700]


def pagina_logo_larga_e_estreita():
    achados = {}
    for largura in (1600, 800):
        nav = Pagina.abrir(dados_principais(), largura)
        achados[largura] = {**nav.js(JS_LOGO), "editar": nav.js(JS_EDITAR)}
    Pagina.nav.largura(1600)
    certo = all(a["logo"] >= 1 and not a["ramifica"] and not a["editar"]["campos"] and not a["editar"]["botoes"] for a in achados.values())
    return certo, json.dumps(achados, ensure_ascii=False)[:600]


def pagina_sem_erros_e_sem_pedidos_para_fora():
    Pagina.nav.leituras.clear()
    nav = Pagina.abrir(dados_principais())
    nav.esperar(6.5)
    fontes = nav.js("""document.fonts.ready.then(()=>[...document.fonts].filter(f=>f.status==='loaded').map(f=>f.family))""")
    locais = all(any(nome in f for f in fontes) for nome in ("Bebas Neue", "JetBrains Mono", "Chakra Petch"))
    leituras = nav.leituras
    intervalo = leituras[1]-leituras[0] if len(leituras) > 1 else 0
    certo = locais and 4.5 <= intervalo <= 6.5 and not nav.erros and not nav.pedidos_para_fora
    return certo, f"fontes carregadas={locais} intervalo={intervalo:.2f} s erros={nav.erros[:3]} pedidos para fora={len(nav.pedidos_para_fora)}"


def junto_sem_import_e_igual_ao_gerador():
    junto = Pagina.painel / "quadro" / "quadro-junto.js"
    gerador = Pagina.painel / "quadro" / "juntar-quadro.py"
    if not gerador.is_file():
        raise Falta(f"falta {gerador}")
    if not junto.is_file():
        raise Falta(f"falta {junto}")
    modulo = carregar(gerador.parent, "juntar_quadro", gerador.name)
    fonte = Path(getattr(modulo, "FONTE", ""))
    texto = junto.read_text(encoding="utf-8")
    sobra = re.findall(r"^\s*(?:import|export)[\s{*].{0,60}", texto, re.MULTILINE) + (["import.meta"] if "import.meta" in texto else [])
    dentro = fonte.is_dir() and fonte.resolve().is_relative_to((Pagina.painel / "quadro").resolve())
    igual = dentro and modulo.juntar(fonte) == texto
    return not sobra and dentro and igual, f"sobrou={sobra[:3]} FONTE={fonte} dentro de painel/quadro={dentro} igual ao gerado agora={igual}"


def junto_gerador_para_em_import_desconhecido():
    gerador = Pagina.painel / "quadro" / "juntar-quadro.py"
    if not gerador.is_file():
        raise Falta(f"falta {gerador}")
    modulo = carregar(gerador.parent, "juntar_quadro", gerador.name)
    with tempfile.TemporaryDirectory() as pasta:
        copia = Path(pasta) / "fonte"
        shutil.copytree(Path(modulo.FONTE), copia)
        alvo = next((a for a in sorted(copia.rglob("quadro.js")) if re.search(r"^import ", a.read_text(encoding="utf-8"), re.MULTILINE)), None)
        if not alvo:
            return False, "a FONTE não tem um quadro.js com import"
        texto = alvo.read_text(encoding="utf-8")
        alvo.write_text(re.sub(r"^(import .*)$", r"\1\nimport padrao, * as tudo from '../../lib/quadro-dados.js';", texto, count=1, flags=re.MULTILINE), encoding="utf-8")
        try:
            saida = modulo.juntar(copia)
        except BaseException as erro:  # SystemExit também vale: parou com erro
            return True, f"parou: {type(erro).__name__}: {erro}"
        return False, f"seguiu e devolveu {len(saida or '')} letras"


def junto_react_guardado_com_o_sha256():
    pasta = Pagina.painel / "quadro"
    if not pasta.is_dir():
        raise Falta(f"falta a pasta {pasta}")
    achados = {hashlib.sha256(a.read_bytes()).hexdigest(): a.name for a in pasta.rglob("*.js") if a.is_file()}
    faltam = [n for n, sha in REACT.items() if sha not in achados]
    licenca = all((pasta / nome).is_file() and "MIT License" in (pasta / nome).read_text(encoding="utf-8")
                  for nome in ("react-LICENSE", "react-dom-LICENSE"))
    return not faltam and licenca, f"faltam={faltam} licença={licenca}"


CASOS_DA_PAGINA = [
    ("página: cinco colunas sem arrastar, editar, concluir ou criar", pagina_nada_arrasta_e_nada_de_editar),
    ("página: arrasto forçado não move o cartão e não grava", pagina_arrasto_forcado_nao_move_nem_grava),
    ("página: um campo expansível com critério inteiro, agente, 37%, atividade e etiquetas, sem marcações nem HTML ativo", pagina_clique_mostra_o_brief_inteiro_como_texto),
    ("página: Enter e Escape abrem e fecham a tarefa concluída com participantes separados e sem ações de escrita", pagina_concluida_e_teclado),
    ("página: a releitura atualiza a janela sem perder o texto aberto nem a rolagem do quadro", pagina_rele_o_arquivo_sem_piscar),
    ("página: Camada 1 vazia, registro sem brief e passagem automática para a 2", pagina_vazia_registro_e_troca_de_camada),
    ("página: abas de 2 equipes, inclusive Todas as equipes", pagina_abas(2)),
    ("página: 10 equipes com nomes compridos", pagina_abas(10)),
    ("página: 20 equipes com nomes compridos", pagina_abas(20)),
    ("página: mesmo título e mesmo agente em equipes diferentes, sem perder a equipe na releitura", pagina_ids_iguais_em_equipes),
    ("página: da Camada 1 à 7 sem equipes, topo e cartões certos e nenhuma aba", pagina_abas_so_na_camada_5),
    ("página: claro e escuro com contraste de 4,5 ou mais na barra, no cartão e na janela", pagina_temas_claro_e_escuro),
    ("página: o logo Δ-11 · Centro de comando na barra larga e na estreita, sem Ramifica ou botão de editar", pagina_logo_larga_e_estreita),
    ("página: Abrir o quadro a partir do painel, sem Exemplo", pagina_botao_no_centro_de_comando_abre_o_quadro),
    ("página: Voltar ao painel, sem Exemplo", pagina_botao_voltar_ao_centro_de_comando),
    ("página: fontes locais e releitura a cada cinco segundos, sem erro nem chamada externa", pagina_sem_erros_e_sem_pedidos_para_fora),
]


# Campos do cartão. O critério inteiro fica em own.note, sem virar lista de marcação nem definir o progresso.

PARTES_DO_BRIEF = ["TRECHO DA LUZ E EMENDAS", "POR QUE FAZER", "O QUE PRODUZIR", "O RECORTE QUE LHE CABE", "CRITÉRIO", "PEÇAS PRONTAS",
                   "FICHA DE SEGURANÇA", "DEPENDÊNCIAS", "LIMITES", "ANEXOS"]
PRIMEIRA_DO_PRODUZIR = "Produzir o envio do lembrete na hora marcada, para quem marcou o compromisso, para que ninguém perca o prazo."
ITENS_DO_CRITERIO = ["Um lembrete marcado para daqui a um minuto chega uma vez, nunca duas.",
                     "Com o serviço de envio fora do ar, o lembrete fica para a próxima rodada.",  # no brief, em duas linhas
                     "sh esteira engine-1 --testar-quadro .delta-11/quadro/camada-5 responde PASSOU."]
NOME_COMPRIDO = "servidor/lembretes_enviar_na_hora_marcada_com_nova_tentativa_quando_o_servico_de_mensagens_nao_responde_a_primeira_chamada_do_dia_inteiro.py"
FIM_DO_BRIEF = "FIM DO BRIEF DE ENSAIO: esta frase fica bem depois das 240 letras do kanban."
# Os segredos plantados: o valor que não pode aparecer em lugar nenhum do quadro-data.js (nem um pedaço dele).
SEGREDO_ANTHROPIC = "sk-ant-" + "api03-Qx7Lm2Zp9Rt4Vb8Nc1Kd6Hs3Jf5Gw0Ye"
SEGREDO_BEARER = "Zx81Qw72Er63Ty54Ui45Op36"
SEGREDO_DO_ENDERECO = "Sup3rSenhaForte99"
SEGREDO_DO_TOKEN = "tk9f8e7d6c5b4a3210ffee"
SEGREDO_DA_SENHA = "Xy9!qwertyuiop12"
SEGREDO_DO_ENV = "Qw7pLm2Zx9Rt4VbHj6"  # só no .env do produto, sem formato nenhum: só os valores do produto acham
SEGREDO_NO_CORTE = "sk-ant-" + "api03-Cv5Bn6Mm7Ll8Kk9Jj0Hh1Gg2Ff3Dd4Ss"  # no motivo do travamento, passando das 160 letras do corte de hoje
SEGREDO_DA_LINHA = "Ab12Cd34Ef56Gh78Ij90Kl12"  # no "Como conferi" da linha
SEGREDOS = [SEGREDO_ANTHROPIC, SEGREDO_BEARER, SEGREDO_DO_ENDERECO, SEGREDO_DO_TOKEN, SEGREDO_DA_SENHA, SEGREDO_DO_ENV, SEGREDO_NO_CORTE, SEGREDO_DA_LINHA]
MOTIVO_COMPRIDO = ("falta a chave de teste do serviço de envio, que o dono ainda não trouxe; o CRONOS pediu duas vezes e a conversa da "
                   "abertura diz que vem hoje à tarde, então a tarefa espera; a de antes era ") + SEGREDO_NO_CORTE

BANCO_DE_ENSAIO = "postgres://" + f"admin:{SEGREDO_DO_ENDERECO}@banco.exemplo.com:5432/app"
BRIEF_NOVO_ENGINE = f"""# Brief engine-1 — camada-5

## Trecho da Luz e emendas
- "O lembrete chega na hora marcada, mesmo com o aplicativo fechado." (item 3)

## Por que fazer
Quem marca um compromisso precisa ser avisado na hora. **Já decidido:** o aviso sai pelo servidor. Precisa estar pronto em 30/12; quem espera é front-1.

## O que produzir
{PRIMEIRA_DO_PRODUZIR}

Escrever a rotina que roda a cada minuto e a que marca o lembrete como enviado.

## O recorte que lhe cabe
Só o envio. A tela do lembrete é de front-1.

## Critério
- {ITENS_DO_CRITERIO[0]}
- Com o serviço de envio fora do ar, o lembrete fica
  para a próxima rodada.
- `sh esteira engine-1 --testar-quadro .delta-11/quadro/camada-5` responde PASSOU.
Quem confere é o Inspetor.

## Peças prontas
Envio → `biblioteca-de-envio 4.1.0` → `enviar(destino, texto)`; o teste chama com `Authorization: Bearer {SEGREDO_BEARER}`.

## Ficha de segurança
Ficha de segurança: `.delta-11/motor/seguranca/segredos-e-chaves.md`. A chave do envio se lê do ambiente; nunca `API_KEY={SEGREDO_ANTHROPIC}` escrita no arquivo.

## Dependências
De vault-1: a tabela de lembretes (pronta), no banco {BANCO_DE_ENSAIO}. Acesso ao envio testado por cronos-1 em 20/12; senha={SEGREDO_DA_SENHA}
A senha do banco de ensaio, que só o .env do produto conhece: {SEGREDO_DO_ENV}

## Limites
Esta tarefa não é: desenhar tela nem mudar a tabela.
Cria `servidor/lembretes/enviar-lembretes-na-hora-marcada.ts` e o teste ao lado.

## Anexos
`.delta-11/experiencia/fluxo.md`, `{NOME_COMPRIDO}` e https://api.exemplo.com/v1/lembretes?token={SEGREDO_DO_TOKEN}
{FIM_DO_BRIEF}
"""


def brief_novo(nome: str, produzir: str, criterio: list[str]) -> str:
    return (f"# Brief {nome} — camada-5\n\n## Por que fazer\nO motivo de {nome}.\n\n## O que produzir\n{produzir}\n\n"
            "## Critério\n" + "".join(f"- {c}\n" for c in criterio) + "\n## Limites\nSó a parte de " + nome + ".\n")


LINHA_DO_ENGINE = f"""# Linha de engine-1 — camada-5

Situação: trabalhando
Atualizado: 2026-12-20 10:40

## Leitura da ordem (Construtor, antes do código)
- Palpites de direção, ou `nada falta`: nada falta

## Aviso de produto (Construtor, ao terminar ou encerrar)
- O que fiz: a rotina de envio e a marca de enviado.
- Como conferi cada item do critério (o que rodei e o que apareceu). Item sem prova vai em "O que ficou sem fazer": rodei o teste do envio único, 3 de 3 passaram; o curl com Authorization: Bearer {SEGREDO_DA_LINHA} respondeu 200.
- Onde está (arquivos): `servidor/lembretes/enviar-lembretes-na-hora-marcada.ts`
- O que ficou sem fazer: o caso do serviço fora do ar.
- O que a esteira respondeu (ENTROU, AGUARDANDO REVISÃO ou RECUSOU, com o motivo):
"""
COMENTARIOS_DO_ENGINE = ["nada falta", "a rotina de envio e a marca de enviado", "rodei o teste do envio único, 3 de 3 passaram",
                         "servidor/lembretes/enviar-lembretes-na-hora-marcada.ts", "o caso do serviço fora do ar"]
LINHA_DO_VAULT = "# Linha de vault-1 — camada-5\n\nSituação: entrou\n\n## Aviso de produto\n- O que fiz: a tabela de lembretes.\n"

PLANO_DE_TAREFAS = """# Plano de tarefas de camada-5 (do CRONOS)

## 5. Tarefas
(Onda 1: o que não espera ninguém.)

| Onda | Brief | O que tem de existir | Marco | Arquivos que cria ou altera | Depende de | Até quando | Como se prova |
|---|---|---|---|---|---|---|---|
| 1 | vault-1 | a tabela de lembretes | M1 | banco/lembretes.sql | — | 2026-12-21 18:00 | a tabela existe |
| 2 | engine-1 | o envio do lembrete | M2 | servidor/lembretes/ | vault-1 | 2026-12-30 | o lembrete chega |
| 3 | front-1 | a tela do lembrete | M3 | telas/lembrete/ | engine-1 | hoje, 20:50 | a tela mostra |
| 2 | back-3 | a repetição | M2 | servidor/repetir/ | — | 2026-12-31 | repete |
| 2 | shield-2 | a chave do envio | M2 | servidor/chaves/ | — | 2026-12-31 | a chave entra |
"""
COMECO_NO_FUTURO = "2099-12-31 23:00"


def produto_com_briefs_do_modelo(base: Path, env_quebrado: bool = False) -> Path:
    """Um produto na Camada 5 com briefs do modelo de hoje, linhas preenchidas, o plano de tarefas e uma equipe por funcionalidade."""
    raiz = produto(base)
    q = raiz / ".delta-11" / "quadro"
    for n in (2, 3, 4):
        escrever(q / f"camada-{n}" / "abertura.md", "# Abertura\n")
        escrever(q / f"camada-{n}" / "quadro.md", "# Quadro\n\nSituação: selada\n")
        escrever(q / f"camada-{n}" / "selo.md", "Decisão: SELADO\n")
    pasta = q / "camada-5"
    escrever(pasta / "abertura.md", "# Abertura de camada-5\n")
    escrever(pasta / "quadro.md", "# Quadro de camada-5\n\nSituação: trabalhando\n\n## Briefs\n" + CABECA_DA_TABELA +
             "| briefs/vault-1.md | Dados | linhas/vault-1.md | | 2026-12-20 09:00 | 2026-12-20 09:50 | entrou |\n"
             "| briefs/engine-1.md | Servidor | linhas/engine-1.md | vault-1 | 2026-12-20 10:05 | | trabalhando |\n"
             "| briefs/front-1.md | Estrutura da tela | linhas/front-1.md | engine-1, a chave do dono | | | a fazer |\n"
             f"| briefs/back-3.md | Servidor | linhas/back-3.md | | {COMECO_NO_FUTURO} | | trabalhando |\n"
             f"| briefs/shield-2.md | Segurança | linhas/shield-2.md | | 2026-12-20 11:00 | | bloqueado: {MOTIVO_COMPRIDO} |\n")
    escrever(pasta / "plano-de-tarefas.md", PLANO_DE_TAREFAS)
    escrever(pasta / "briefs" / "engine-1.md", BRIEF_NOVO_ENGINE)
    escrever(pasta / "briefs" / "vault-1.md", brief_novo("vault-1", "Produzir a tabela de lembretes, para o servidor, para que o lembrete fique guardado.",
                                                         ["A tabela guarda o lembrete.", "A tabela tem a hora marcada."]))
    escrever(pasta / "briefs" / "front-1.md", brief_novo("front-1", "Produzir a tela do lembrete, para quem marca, para que veja a hora.", ["A tela mostra a hora."]))
    escrever(pasta / "briefs" / "back-3.md", brief_novo("back-3", "Produzir a repetição do lembrete, para quem não viu, para que veja.", ["Repete a cada 5 minutos."]))
    escrever(pasta / "briefs" / "shield-2.md", brief_novo("shield-2", "Produzir a guarda da chave do envio, para o servidor, para que ela não vaze.", ["A chave não vaza."]))
    escrever(pasta / "linhas" / "engine-1.md", LINHA_DO_ENGINE)
    escrever(pasta / "linhas" / "vault-1.md", LINHA_DO_VAULT)
    equipe = q / "funcionalidade-lembretes"
    escrever(equipe / "abertura.md", "# Abertura\n")
    escrever(equipe / "quadro.md", "# Quadro de funcionalidade-lembretes\n\nSituação: trabalhando\n\n" + CABECA_DA_TABELA +
             "| briefs/back-2.md | Servidor | linhas/back-2.md | vault-1 | 2026-12-20 12:00 | | trabalhando |\n")
    escrever(equipe / "briefs" / "back-2.md", brief_novo("back-2", "Produzir o lembrete que repete, para a equipe dos lembretes, para que ninguém esqueça.",
                                                         ["O lembrete repete."]))
    antes = time.time() - 120  # a equipe mexeu antes: o time está na camada-5 (o kanban de hoje mostra o quadro mexido por último)
    for arquivo in equipe.rglob("*.md"):
        os.utime(arquivo, (antes, antes))
    if env_quebrado:
        (raiz / ".env").mkdir()  # um .env que é pasta: o segredos.valores_do_produto levanta OSError (não dá para saber o que guarda)
    else:
        escrever(raiz / ".env", f"SENHA_DO_BANCO_DE_ENSAIO={SEGREDO_DO_ENV}\n")
    return raiz


def ms_local(texto: str) -> float:
    return datetime.datetime.strptime(texto, "%Y-%m-%d %H:%M").timestamp() * 1000


class Campos:
    """O produto com os briefs do modelo, gravado uma vez por caso, com a hora da gravação guardada."""

    @staticmethod
    def gravar(base: Path, env_quebrado: bool = False):
        raiz = produto_com_briefs_do_modelo(base, env_quebrado)
        agora = time.time()
        Dados.gravar(raiz, agora=agora)
        return raiz, Dados.quadro(raiz), agora * 1000


def com_campos(funcao):
    def rodar():
        with tempfile.TemporaryDirectory() as pasta:
            return funcao(*Campos.gravar(Path(pasta)))
    return rodar


@com_campos
def campos_titulo_e_dono(raiz, d, agora_ms):
    c = Dados.cartao(d, "camada-5", "engine-1")
    own = c.get("own", {})
    nota = own.get("note", "")
    certo = own.get("text") == PRIMEIRA_DO_PRODUZIR and own.get("owner") == "ENGINE 1" and nota.startswith("Quem faz: ENGINE 1")
    return certo, f"text={own.get('text')!r} owner={own.get('owner')!r} começo do note={nota[:80]!r}"


@com_campos
def campos_criterio_no_texto(raiz, d, agora_ms):
    falhas = []
    for ident, itens in (("engine-1", ITENS_DO_CRITERIO), ("vault-1", ["A tabela guarda o lembrete.", "A tabela tem a hora marcada."])):
        own = Dados.cartao(d, "camada-5", ident)["own"]
        nota = " ".join(own.get("note", "").replace("`", "").split())
        posicoes = [nota.find(t) for t in ["CRITÉRIO", *itens, "PEÇAS PRONTAS" if ident == "engine-1" else "LIMITES"]]
        if own.get("checklist") or min(posicoes) < 0 or posicoes != sorted(posicoes) or any(nota.count(i) != 1 for i in itens):
            falhas.append((ident, posicoes))
    return not falhas, f"critério ausente, repetido, fora de ordem ou em marcações: {falhas}"


@com_campos
def campos_progresso_tempo_e_datas(raiz, d, agora_ms):
    cartoes = {c["id"]: c for c in Dados.mapa(d, "camada-5")["mapa"]["cards"]}
    own = {i: cartoes.get(i, {}).get("own", {}) for i in ("vault-1", "engine-1", "front-1", "back-3")}
    t_engine, t_vault, t_back = own["engine-1"].get("time") or {}, own["vault-1"].get("time") or {}, own["back-3"].get("time") or {}
    certo = own["vault-1"].get("progress") == 100 and own["engine-1"].get("progress") == 0 and own["front-1"].get("progress") == 0 \
        and t_vault.get("total") == 50 * 60 * 1000 and not t_vault.get("runStart") \
        and abs((t_engine.get("runStart") or 0) - ms_local("2026-12-20 10:05")) <= 60000 \
        and own["front-1"].get("time") is None \
        and isinstance(t_back.get("runStart"), (int, float)) and 1e12 < t_back["runStart"] <= agora_ms \
        and own["engine-1"].get("start") == "2026-12-20" and own["front-1"].get("start") == ""
    return certo, (f"progress vault-1/engine-1/front-1={[own[i].get('progress') for i in ('vault-1', 'engine-1', 'front-1')]} "
                   f"time vault-1={t_vault} engine-1={t_engine} front-1={own['front-1'].get('time')!r} back-3 (Começou {COMECO_NO_FUTURO})={t_back} "
                   f"agora={agora_ms:.0f} start engine-1={own['engine-1'].get('start')!r} front-1={own['front-1'].get('start')!r}")


@com_campos
def campos_prazo_so_com_data_pura(raiz, d, agora_ms):
    prazos = {i: Dados.cartao(d, "camada-5", i).get("own", {}).get("due") for i in ("engine-1", "front-1", "vault-1")}
    certo = prazos == {"engine-1": "2026-12-30", "front-1": "", "vault-1": ""}
    return certo, f"due={prazos} (no plano: 2026-12-30, \"hoje, 20:50\" e \"2026-12-21 18:00\")"


@com_campos
def campos_tags_papel_e_onda(raiz, d, agora_ms):
    tags = {i: Dados.cartao(d, "camada-5", i).get("tags") for i in ("vault-1", "engine-1", "front-1")}
    certo = tags == {"vault-1": ["vault", "onda-1"], "engine-1": ["engine", "onda-2"], "front-1": ["front", "onda-3"]}
    return certo, f"tags={tags}"


@com_campos
def campos_comentarios_um_por_campo_da_linha(raiz, d, agora_ms):
    comentarios = Dados.cartao(d, "camada-5", "engine-1").get("own", {}).get("comments") or []
    mudou = (raiz / ".delta-11" / "quadro" / "camada-5" / "linhas" / "engine-1.md").stat().st_mtime * 1000
    textos = [str(c.get("text", "")) for c in comentarios]
    cada_um = all(sum(1 for t in textos if esperado in t) == 1 for esperado in COMENTARIOS_DO_ENGINE)
    certo = len(comentarios) == 5 and cada_um and [c.get("id") for c in comentarios] == [f"engine-1-c{i}" for i in range(5)] \
        and all(c.get("by") == "ENGINE 1" and isinstance(c.get("at"), (int, float)) and abs(c["at"] - mudou) <= 1000 and c["at"] <= agora_ms
                for c in comentarios)
    return certo, f"{len(comentarios)} comentários: {json.dumps(comentarios, ensure_ascii=False)[:500]}"


@com_campos
def campos_atividade_em_ms_e_nunca_no_futuro(raiz, d, agora_ms):
    todos = [(m["id"], c) for m in d.get("mapas", []) for c in m["mapa"].get("cards", [])]
    ruins = [(i, a) for i, c in todos for a in c.get("activity", [])
             if not (isinstance(a.get("at"), (int, float)) and 1e12 < a["at"] <= agora_ms) or str(a.get("by", "")) in str(a.get("text", ""))]
    datas = [(i, c.get("createdAt")) for i, c in todos if not (isinstance(c.get("createdAt"), (int, float)) and 1e12 < c["createdAt"] <= agora_ms)]
    engine = Dados.cartao(d, "camada-5", "engine-1").get("activity", [])
    comecou = [a for a in engine if a.get("by") == "ENGINE 1" and re.search(r"come[cç]ou", str(a.get("text", "")), re.IGNORECASE)]
    em_ordem = all(engine[i]["at"] >= engine[i + 1]["at"] for i in range(len(engine) - 1))
    escreveu = [a for a in engine if a.get("by") == "CRONOS" and re.search(r"brief", str(a.get("text", "")), re.IGNORECASE)]
    certo = not ruins and not datas and bool(comecou) and bool(escreveu) and em_ordem
    return certo, f"fora da regra={ruins[:3]} createdAt ruins={datas[:3]} activity do engine-1={engine[:4]} agora={agora_ms:.0f}"


@com_campos
def campos_relacoes_nos_dois_lados(raiz, d, agora_ms):
    rel = {c["id"]: sorted((r.get("type"), r.get("cardId")) for r in c.get("relations", []) or []) for c in Dados.mapa(d, "camada-5")["mapa"]["cards"]}
    sem_dono = [(m["id"], c["id"], r) for m in d.get("mapas", []) for c in m["mapa"].get("cards", []) for r in c.get("relations", []) or []
                if r.get("cardId") not in {x["id"] for x in m["mapa"]["cards"]}]
    equipe = Dados.cartao(d, "funcionalidade-lembretes", "back-2")
    nota_do_front = Dados.cartao(d, "camada-5", "front-1").get("own", {}).get("note", "")
    certo = rel.get("vault-1") == [("blocks", "engine-1")] and rel.get("engine-1") == [("blockedBy", "vault-1"), ("blocks", "front-1")] \
        and rel.get("front-1") == [("blockedBy", "engine-1")] and not sem_dono and not equipe.get("relations") \
        and "a chave do dono" in nota_do_front
    return certo, f"relations={ {k: v for k, v in rel.items() if k in ('vault-1', 'engine-1', 'front-1')} } cardId sem cartão={sem_dono[:3]} " \
                  f"back-2 (depende de vault-1, de outro mapa)={equipe.get('relations')!r} 'a chave do dono' no note do front-1={'a chave do dono' in nota_do_front}"


@com_campos
def campos_nota_em_ordem_sem_marcas(raiz, d, agora_ms):
    nota = Dados.cartao(d, "camada-5", "engine-1").get("own", {}).get("note", "")
    linhas = [l.strip() for l in nota.splitlines()]
    lugares = [linhas.index(p) if p in linhas else -1 for p in PARTES_DO_BRIEF]
    certo = all(x >= 0 for x in lugares) and lugares == sorted(lugares) and "##" not in nota and "**" not in nota \
        and "Já decidido:" in nota and "Escrever a rotina que roda a cada minuto" in nota and PRIMEIRA_DO_PRODUZIR not in nota \
        and "Quem confere é o Inspetor." in nota and all(i in " ".join(nota.replace("`", "").split()) for i in ITENS_DO_CRITERIO) \
        and nota.startswith("Quem faz: ENGINE 1")
    return certo, f"lugar de cada parte (linha do note; -1 = falta)={dict(zip(PARTES_DO_BRIEF, lugares))} '##' no note={'##' in nota} '**' no note={'**' in nota} começo={nota[:120]!r}"


@com_campos
def campos_travado_no_comeco_do_note(raiz, d, agora_ms):
    nota = Dados.cartao(d, "camada-5", "shield-2").get("own", {}).get("note", "")
    primeira = nota.splitlines()[0] if nota else ""
    certo = primeira.startswith("TRAVADO: falta a chave de teste do serviço de envio") and "Precisa de:" in primeira \
        and "então a tarefa espera" in primeira and "Quem faz: SHIELD 2" in nota
    return certo, f"primeira linha do note={primeira[:240]!r}"


@com_campos
def campos_texto_inteiro_sem_corte(raiz, d, agora_ms):
    engine = Dados.cartao(d, "camada-5", "engine-1").get("own", {})
    nota = re.sub("[\u200b\u00ad]", "", engine.get("note", ""))
    comentarios = " ".join(str(c.get("text", "")) for c in engine.get("comments") or [])
    certo = len(nota) > 240 and FIM_DO_BRIEF in nota and NOME_COMPRIDO in nota and "3 de 3 passaram; o curl com Authorization:" in comentarios \
        and "respondeu 200" in comentarios
    return certo, f"note com {len(nota)} letras; fim do brief no note={FIM_DO_BRIEF in nota}; nome comprido inteiro={NOME_COMPRIDO in nota}; " \
                  f"fim do 'Como conferi' nos comentários={'respondeu 200' in comentarios}"


@com_campos
def campos_segredos_trocados_antes_do_corte(raiz, d, agora_ms):
    texto = (raiz / ".delta-11" / "painel" / "quadro-data.js").read_text(encoding="utf-8")
    vazou = [n for n, s in enumerate(SEGREDOS) if any(s[i:i + 10] in texto for i in range(len(s) - 9))]
    engine = Dados.cartao(d, "camada-5", "engine-1").get("own", {})
    nota, travado = engine.get("note", ""), Dados.cartao(d, "camada-5", "shield-2").get("own", {}).get("note", "")
    comentarios = " ".join(str(c.get("text", "")) for c in engine.get("comments") or [])
    certo = not vazou and nota.count("[segredo]") >= 6 and "[segredo]" in comentarios and "[segredo]" in travado \
        and "banco.exemplo.com:5432/app" in nota and "api.exemplo.com/v1/lembretes" in nota and "respondeu 200" in comentarios
    return certo, f"pedaços de segredo no quadro-data.js={vazou} [segredo] no note={nota.count('[segredo]')} nos comentários={comentarios.count('[segredo]')} no travado={travado.count('[segredo]')}"


@com_produto(produto_da_camada_1)
def campos_segredos_no_titulo_criterio_e_registro(raiz):
    # Valores fictícios conhecidos só pelo produto de ensaio.
    valor = "AmostraPrivada" + "902174"
    escrever(raiz / ".env", f"SENHA_DE_ENSAIO={valor}\n")
    pasta = raiz / ".delta-11" / "quadro" / "camada-1"
    quadro(pasta, "trabalhando", [("front-1", "FRONT", "", "trabalhando")],
           {"front-1": brief_novo("front-1", f"Testar acesso {valor} com segurança.", [f"Ocultar {valor} na tela."])})
    escrever(pasta / "linhas" / "pixel-1.md", f"Situação: trabalhando\n\n## Aviso de produto\n- O que fiz: Protegi {valor}.\n")
    Dados.gravar(raiz)
    d = Dados.quadro(raiz)
    own = Dados.cartao(d, "camada-1", "front-1")["own"]
    pixel = next(c["own"] for c in Dados.mapa(d, "camada-1")["mapa"]["cards"] if c["own"].get("owner") == "PIXEL 1")
    certo = valor not in json.dumps(d) and "[segredo]" in own["text"] and "Ocultar [segredo] na tela." in own["note"] \
        and "Protegi [segredo]" in json.dumps(pixel, ensure_ascii=False)
    return certo, "o mesmo valor deve ser protegido também no título, no critério e na linha sem brief"


def campos_sem_ler_os_segredos_so_titulo_e_coluna():
    with tempfile.TemporaryDirectory() as pasta:
        raiz, d, agora_ms = Campos.gravar(Path(pasta), env_quebrado=True)
        texto = (raiz / ".delta-11" / "painel" / "quadro-data.js").read_text(encoding="utf-8")
        cartoes = [c for m in d.get("mapas", []) for c in m["mapa"].get("cards", [])]
        sobra = [(c["id"], k) for c in cartoes for k in ("note", "checklist", "comments") if c.get("own", {}).get(k)]
        brief = [p for p in ("Escrever a rotina que roda a cada minuto", "Quem confere é o Inspetor", FIM_DO_BRIEF, "nada falta") if p in texto]
        certo = bool(cartoes) and all(c.get("own", {}).get("text") and c.get("section") in COLUNAS for c in cartoes) and not sobra and not brief
        return certo, f"{len(cartoes)} cartões; com texto do brief ou da linha={sobra[:4]} trechos do brief no arquivo={brief}"


@com_campos
def campos_vazios_do_mapa(raiz, d, agora_ms):
    ruins = []
    for m in d.get("mapas", []):
        for c in m["mapa"].get("cards", []):
            own = c.get("own", {})
            if not (own.get("priority") == "" and own.get("subtasks") == [] and own.get("watchers") == [] and c.get("by") == "CRONOS"
                    and c.get("ref") is None and c.get("archived") is False and c.get("progressManual", own.get("progressManual")) is False
                    and "prevProgress" in {**c, **own} and c.get("prevProgress", own.get("prevProgress")) is None):
                ruins.append(c.get("id"))
    ordem = [c["id"] for c in sorted(Dados.mapa(d, "camada-5")["mapa"]["cards"], key=lambda c: c.get("order", 0))]
    certo = not ruins and ordem == ["vault-1", "engine-1", "front-1", "back-3", "shield-2"]
    return certo, f"cartões com campo vazio fora do mapa={ruins} ordem={ordem}"


@com_campos
def campos_um_mapa_por_funcionalidade(raiz, d, agora_ms):
    ids = sorted(m.get("id") for m in d.get("mapas", []))
    back = Dados.cartao(d, "funcionalidade-lembretes", "back-2")
    own = back.get("own", {})
    certo = ids == ["camada-5", "funcionalidade-lembretes"] and own.get("text", "").startswith("Produzir o lembrete que repete") \
        and own.get("owner") == "BACK 2" and not own.get("checklist") and "O lembrete repete." in own.get("note", "") \
        and "back-2" not in [c["id"] for c in Dados.mapa(d, "camada-5")["mapa"]["cards"]]
    return certo, f"mapas={ids} back-2 own={json.dumps(own, ensure_ascii=False)[:300]}"


@com_campos
def campos_kanban_de_hoje_nao_muda(raiz, d, agora_ms):
    """O kanban-data.js do mesmo produto, gravado pelo painel.py de hoje (28/12), não perde nada: as mesmas chaves (pode ganhar outras,
    como as `equipes` da primeira tela, feita por outro ajudante ao mesmo tempo), as tarefas da camada-5 na mesma coluna com os mesmos
    campos, e nenhum campo do cartão novo (own, note, checklist...) entra nele. As tarefas das equipes (`funcionalidade-.../`) ficam
    livres. Para refazer a foto: o gerar-kanban-de-hoje.py da pasta do relatório."""
    kanban = Dados.ler_js(raiz / ".delta-11" / "painel" / "kanban-data.js", "KANBAN_DATA")
    agora = resumo_do_kanban(kanban)
    da_camada = {c: v if c == "a_fazer" else [x for x in v if "/" not in x["id"]] for c, v in agora.items() if c != "chaves"}
    da_camada["a_fazer"] = {p: [x for x in v if "/" not in x["id"]] for p, v in agora.get("a_fazer", {}).items()}
    da_camada["a_fazer"] = {p: v for p, v in da_camada["a_fazer"].items() if v}
    foto = {c: v for c, v in KANBAN_DE_HOJE.items() if c != "chaves"}
    novos = {"own", "note", "checklist", "comments", "relations", "tags", "activity", "section", "order"}
    tarefas = [x for c in ("fazendo", "revisao", "concluido", "bloqueado") for x in kanban.get(c, [])] + \
              [x for v in kanban.get("a_fazer", {}).values() for x in v]
    vazou = sorted({k for x in tarefas for k in x if k in novos})
    certo = set(KANBAN_DE_HOJE["chaves"]) <= set(agora["chaves"]) and da_camada == foto and not vazou
    return certo, f"chaves que sumiram={sorted(set(KANBAN_DE_HOJE['chaves']) - set(agora['chaves']))} campos novos no kanban={vazou} " \
                  f"a camada-5 agora={json.dumps(da_camada, ensure_ascii=False)[:400]}"


def resumo_do_kanban(kanban: dict) -> dict:
    """O que o kanban-data.js diz de cada tarefa, sem as horas (que dependem da hora do teste)."""
    chaves = ("id", "desc", "resumo_humano", "agente", "por", "motivo", "precisa", "caiu")
    colunas = {c: [{k: t[k] for k in chaves if k in t} for t in kanban.get(c, [])] for c in ("fazendo", "revisao", "concluido", "bloqueado")}
    colunas["a_fazer"] = {p: [{k: t[k] for k in chaves if k in t} for t in v] for p, v in kanban.get("a_fazer", {}).items() if v}
    return {"chaves": sorted(kanban), **colunas}


CASOS_DOS_CAMPOS_DO_CARTAO = [
    ("campos: own.text = 1ª linha de \"O que produzir\"; own.owner = o nome da linha (ENGINE 1), repetido na 1ª linha do note (\"Quem faz: …\")", campos_titulo_e_dono),
    ("campos: critério inteiro em ordem no texto, inclusive continuações, com e sem conclusão", campos_criterio_no_texto),
    ("campos: progress 100 só quando \"entrou\"; time.total = Acabou − Começou; runStart = Começou e nunca no futuro (o -9:-8:-7); time null sem começar; start AAAA-MM-DD", campos_progresso_tempo_e_datas),
    ("campos: due só com data pura AAAA-MM-DD do \"Até quando\" do plano de tarefas", campos_prazo_so_com_data_pura),
    ("campos: tags = o papel e a onda do plano de tarefas", campos_tags_papel_e_onda),
    ("campos: comentários, um por campo preenchido da linha, com at = a hora do arquivo da linha, em milissegundos", campos_comentarios_um_por_campo_da_linha),
    ("campos: activity com at em milissegundos e nunca maior que a hora da gravação, texto sem o nome, a mais nova primeiro", campos_atividade_em_ms_e_nunca_no_futuro),
    ("campos: relations nos dois lados (blockedBy e blocks), todo cardId no mesmo mapa, dependência que não é brief no texto", campos_relacoes_nos_dois_lados),
    ("campos: texto sem ## nem ** crus, com os títulos em maiúsculas na ordem do brief e o critério completo", campos_nota_em_ordem_sem_marcas),
    ("campos: travado, a 1ª linha do note é \"TRAVADO: <motivo> · Precisa de: <quem>\", com o motivo inteiro", campos_travado_no_comeco_do_note),
    ("campos: texto inteiro, sem o corte de 240 letras (o fim do brief, o nome de arquivo comprido e o fim do \"Como conferi\")", campos_texto_inteiro_sem_corte),
    ("campos (ficha de segurança): sk-ant-, Bearer, usuario:senha@, ?token=, senha=, valor do .env e o segredo que passa do corte viram [segredo] no quadro-data.js, sem sobrar pedaço", campos_segredos_trocados_antes_do_corte),
    ("campos (ficha de segurança): se os valores do produto não se leem (o .env é uma pasta), o quadro grava só o título e a coluna", campos_sem_ler_os_segredos_so_titulo_e_coluna),
    ("campos (ficha de segurança): proteção no título, no critério e no registro sem brief", campos_segredos_no_titulo_criterio_e_registro),
    ("campos: os que ficam vazios (priority, subtasks, watchers, ref...) no valor do mapa, e a ordem da tabela de briefs", campos_vazios_do_mapa),
    ("campos: na Camada 5, um mapa por funcionalidade, cada um com os campos dos seus cartões", campos_um_mapa_por_funcionalidade),
    ("campos: o kanban-data.js não muda (o mesmo que o painel de hoje grava para este produto)", campos_kanban_de_hoje_nao_muda),
]

# O que o painel.py de hoje (28/12) grava no kanban-data.js para produto_com_briefs_do_modelo, sem as horas: o quadro novo
# não pode mudar nada disso (gerado rodando a cópia do painel.py de hoje sobre o produto de mentira).
KANBAN_DE_HOJE = json.loads('{"chaves": ["a_fazer", "agente_atualizador", "bloqueado", "concluido", "fase_atual", "fazendo", "mensagem_cronos", "projeto", "revisao", "ultima_atualizacao"], "fazendo": [{"id": "engine-1", "desc": "", "resumo_humano": "trabalhando", "agente": "ENGINE"}, {"id": "back-3", "desc": "", "resumo_humano": "trabalhando", "agente": "BACK"}], "revisao": [], "concluido": [{"id": "vault-1", "desc": "", "resumo_humano": "entrou", "por": "VAULT"}], "bloqueado": [{"id": "shield-2", "desc": "", "resumo_humano": "bloqueado: falta a chave de teste do serviço de envio, que o dono ainda não trouxe; o CRONOS pediu duas vezes e a conversa da abertura diz que vem hoje à tarde…", "agente": "SHIELD", "motivo": "bloqueado: falta a chave de teste do serviço de envio, que o dono ainda não trouxe; o CRONOS pediu duas vezes e a conversa da abertura diz que vem hoje à tarde…", "precisa": "ATLAS", "caiu": false}], "a_fazer": {"FRONT": [{"id": "front-1", "desc": "", "resumo_humano": "a fazer"}]}}')

CASOS_DO_JUNTADO = [
    ("código juntado (item 10): sem import nem export, e igual ao que o juntar-quadro.py gera agora da FONTE guardada em painel/quadro/", junto_sem_import_e_igual_ao_gerador),
    ("código juntado (item 10): o juntar-quadro.py para com erro numa forma de import que não conhece", junto_gerador_para_em_import_desconhecido),
    ("código juntado: o React 18.3.1 guardado em painel/quadro/ com o sha256 do estudo, e a licença junto", junto_react_guardado_com_o_sha256),
]


# ---------------------------------------------------------------------------------------------------------------------------------------

def rodar(casos, preparo=None) -> list[tuple[str, bool | None, str]]:
    resultados = []
    falta_no_preparo = None
    if preparo:
        try:
            preparo()
        except Falta as falta:
            falta_no_preparo = str(falta)
    for nome, funcao in casos:
        if falta_no_preparo:
            resultados.append((nome, False, "FALTA: " + falta_no_preparo))
            continue
        try:
            certo, detalhe = funcao()
        except Pulado as pulado:
            resultados.append((nome, None, str(pulado)))
            continue
        except Falta as falta:
            certo, detalhe = False, "FALTA: " + str(falta)
        except Exception as erro:  # um caso que quebra reprova, com o motivo
            linha = traceback.extract_tb(erro.__traceback__)[-1]
            certo, detalhe = False, f"{type(erro).__name__}: {erro} (linha {linha.lineno}, {linha.name})"
        resultados.append((nome, bool(certo), detalhe))  # None fica só para o pulado
    return resultados


def main(argumentos: list[str]) -> int:
    so_dados, so_navegador = "--so-dados" in argumentos or "--dados" in argumentos, "--navegador" in argumentos
    if "--painel" in argumentos:
        Pagina.painel = Path(argumentos[argumentos.index("--painel") + 1]).resolve()
    resultados = []
    with tempfile.TemporaryDirectory() as temporaria:
        base = Path(temporaria)
        if not so_navegador:
            inicio = time.time()
            ganchos = base / "ganchos"
            shutil.copytree(MOTOR / "ganchos", ganchos, ignore=shutil.ignore_patterns("__pycache__", "vivos"))
            Dados.painel = carregar(ganchos, "painel", "painel.py")
            resultados += rodar(CASOS_DOS_DADOS)
            resultados += rodar(CASOS_DOS_CAMPOS_DO_CARTAO)
            print(f"(os dados: {time.time() - inicio:.1f} s)")
        if not so_dados:
            inicio = time.time()
            resultados += rodar(CASOS_DO_JUNTADO)
            try:
                resultados += rodar(CASOS_DA_PAGINA, preparo=lambda: Pagina.preparar(base))
            finally:
                if Pagina.nav:
                    Pagina.nav.fechar()
            print(f"(a página e o código juntado: {time.time() - inicio:.1f} s)")
    for nome, certo, detalhe in resultados:
        estado = "PULADO" if certo is None else ("ok" if certo else "REPROVADO")
        print(f"  {estado} — {nome}" + ("" if certo else "\n      " + "\n      ".join(detalhe.strip().splitlines()[-4:])))
    aprovados = sum(1 for _, certo, _ in resultados if certo is True)
    reprovados = sum(1 for _, certo, _ in resultados if certo is False)
    pulados = sum(1 for _, certo, _ in resultados if certo is None)
    print(f"{aprovados} ok / {reprovados} reprovados / {pulados} pulados")
    return 1 if reprovados else 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
