#!/usr/bin/env python3
"""O sorteio de cada direção da Camada 1 (13/12): um estilo, uma paleta, um par de fontes e uma disposição, tirados ao acaso
antes de o PIXEL desenhar a direção. Sem sorteio, toda direção sai com a mesma cara "feita por IA" (a média do que o modelo já
viu); com ele, cada uma parte de um lugar diferente e o PIXEL o leva até o fim. A regra: `.delta-11/motor/modelos/design-de-interface.md`
(Produto novo e Clichês proibidos).

Roda pela caixa do produto, pelo ATLAS: `python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py olhar sorteio <direção>`.
Grava uma linha por direção em `.delta-11/luz/amostras/sorteio.md` e a mostra. Sem a direção, mostra o arquivo.
- A direção que já tem linha recebe a mesma de novo: não se sorteia duas vezes (o sorteio não é cardápio para escolher).
- Não repete, no mesmo projeto, o que já saiu para outra direção, até a lista acabar; aí recomeça.
- No produto que já existe (tem tela na raiz), a cara é a dele: sorteia só a disposição.
- Com a cara trazida pelo dono (a Luz a diz e o dono a confirmou), não há sorteio.
Só biblioteca padrão.
"""
from __future__ import annotations

import importlib.util
import random
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent

ESTILOS = [
    "editorial de revista", "suíço tipográfico", "brutalista cru", "retrô anos 70", "minimalista japonês", "orgânico e artesanal",
    "tecnológico de terminal", "luxo discreto", "lúdico e colorido", "industrial utilitário", "art déco geométrico", "cartaz construtivista",
]
# Cada paleta: a cor dominante, o acento, o fundo e o texto.
PALETAS = [
    ("terracota e creme", ("#C2562F", "#2F4858", "#F5EBDD", "#2A1E17")),
    ("verde-floresta e latão", ("#1F4D3A", "#C9A227", "#F2EFE6", "#14231C")),
    ("azul-noite e coral", ("#14213D", "#FF6B4A", "#F7F4EF", "#0B1222")),
    ("mostarda e grafite", ("#E0A526", "#2B2D31", "#FAF6EC", "#1C1D20")),
    ("vinho e rosa-antigo", ("#6D1A36", "#E8A5A0", "#FBF3F1", "#2B0B16")),
    ("oliva e laranja-queimado", ("#5B6236", "#E0662C", "#F4F1E4", "#22251A")),
    ("petróleo e menta", ("#0E4D5C", "#7ED6B5", "#EEF6F3", "#082A32")),
    ("preto e amarelo-sinal", ("#111111", "#FFD400", "#FFFFFF", "#111111")),
    ("areia e índigo", ("#D9C6A5", "#3A3F8F", "#FBF8F2", "#1E1F3A")),
    ("cobre e azul-ardósia", ("#B76E3C", "#3E5468", "#F3EEE8", "#1D2833")),
    ("cinza-lavanda e tomate", ("#7C7A9A", "#E2432B", "#F6F5F9", "#22212E")),
    ("verde-ácido e carvão", ("#B6E51E", "#1E1E1E", "#F4F6EF", "#151515")),
]
# Cada par: a fonte dos títulos e a do texto, todas do serviço de fontes do Google (nunca as do clichê: sistema, Arial, Roboto, Inter).
FONTES = [
    ("Fraunces", "Manrope"), ("DM Serif Display", "DM Sans"), ("Space Grotesk", "IBM Plex Mono"), ("Syne", "Karla"),
    ("Bricolage Grotesque", "Literata"), ("Instrument Serif", "Archivo"), ("Unbounded", "Nunito Sans"), ("Cormorant Garamond", "Mulish"),
    ("Chivo", "Chivo Mono"), ("Bebas Neue", "Lora"), ("Playfair Display", "Work Sans"), ("Zilla Slab", "Public Sans"),
]
DISPOSICOES = [
    "menu lateral fixo e área de trabalho larga", "barra no topo e uma coluna estreita de leitura", "duas colunas: lista à esquerda, detalhe à direita",
    "grade assimétrica com um bloco dominante", "abas no topo e conteúdo denso, como planilha", "passos em sequência, um por tela",
    "linha do tempo vertical", "mesa de blocos de tamanhos diferentes",
]
NOME_DA_DIRECAO = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
CABECALHO = ("# O sorteio das direções\n\nCada direção nasce da linha dela, tirada pelo programa `sorteio` da caixa do produto. "
             "Não se edita à mão: a direção leva o sorteio até o fim.\n\n")


def _conferencia():
    especificacao = importlib.util.spec_from_file_location("conferencia_do_delta11", AQUI / "conferencia.py")
    conferencia = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(conferencia)
    return conferencia


def _escolher(sorte: random.SystemRandom, opcoes: list, ja_sairam: set) -> object:
    """Uma opção que ainda não saiu neste projeto; com todas já usadas, qualquer uma."""
    livres = [o for o in opcoes if _rotulo(o) not in ja_sairam]
    return sorte.choice(livres or opcoes)


def _rotulo(opcao: object) -> str:
    if isinstance(opcao, tuple) and isinstance(opcao[1], tuple):
        return opcao[0]  # a paleta, pelo nome
    if isinstance(opcao, tuple):
        return f"{opcao[0]} + {opcao[1]}"  # o par de fontes
    return str(opcao)


def sortear(raiz: Path, direcao: str, sorte: random.SystemRandom | None = None) -> tuple[int, str]:
    """(código de saída, texto): a linha da direção, nova ou a que já existia, ou o motivo da recusa."""
    conferencia = _conferencia()
    if not NOME_DA_DIRECAO.fullmatch(direcao):
        return 2, "o nome da direção vai em letras minúsculas sem acento, números e hífen, até 40 (por exemplo: editorial-terracota)."
    luz = raiz / ".delta-11" / "luz.md"
    texto_da_luz = luz.read_text(encoding="utf-8", errors="replace") if luz.is_file() else ""
    trazida = conferencia.cara_trazida_pelo_dono(raiz, texto_da_luz)
    if trazida:
        return 1, f"sem sorteio: a cara foi trazida pelo dono ({trazida}) e confirmada por ele na Luz; a direção monta o visual dele."
    ja_feitas = conferencia.ler_o_sorteio(raiz)
    if direcao in ja_feitas:
        return 0, f"- {direcao}: {ja_feitas[direcao]}  (já sorteada: vale esta)"
    sorte = sorte or random.SystemRandom()
    usados = {chave: {partes.get(chave, "") for partes in map(conferencia.partes_do_sorteio, ja_feitas.values())}
              for chave in ("estilo", "paleta", "fontes", "disposição")}
    disposicao = _escolher(sorte, DISPOSICOES, usados["disposição"])
    if conferencia.entradas_da_tela(raiz):  # antes da direção entrar, só o produto que já existe tem tela na raiz
        resto = f"disposição {disposicao} (produto que já existe: a cara é a dele)"
    else:
        estilo = _escolher(sorte, ESTILOS, usados["estilo"])
        paleta = _escolher(sorte, PALETAS, usados["paleta"])
        titulos, texto = _escolher(sorte, FONTES, usados["fontes"])
        resto = (f"estilo {estilo} · paleta {paleta[0]} ({', '.join(paleta[1])}) · fontes {titulos} + {texto} · disposição {disposicao}")
    arquivo = raiz / ".delta-11" / "luz" / "amostras" / "sorteio.md"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    antes = arquivo.read_text(encoding="utf-8").rstrip("\n") + "\n" if arquivo.is_file() else CABECALHO
    arquivo.write_text(antes + f"- {direcao}: {resto}\n", encoding="utf-8")
    return 0, f"- {direcao}: {resto}"


def main(argumentos: list[str], raiz: Path) -> int:
    if len(argumentos) > 1:
        print("uso: sorteio <direção> (sem a direção, mostra o que já saiu)")
        return 2
    if not argumentos:
        arquivo = raiz / ".delta-11" / "luz" / "amostras" / "sorteio.md"
        print(arquivo.read_text(encoding="utf-8") if arquivo.is_file() else "nenhuma direção sorteada ainda.", end="")
        return 0
    codigo, texto = sortear(raiz, argumentos[0])
    print(texto)
    return codigo


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:], Path.cwd()))
