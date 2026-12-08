#!/usr/bin/env python3
"""Monta a página de cada papel a partir das fontes (um fato, um lugar).

Cada página = fonte do papel + núcleo (+ o núcleo da condução, para quem conduz) + as fontes que a primeira linha do papel pede
(<!-- inclui: a.md b.md -->). Cada valor citado (`nome`) ganha o número ao lado, tirado de valores.md.
Uso: python3 gerar-paginas.py   (escreve só em paginas/; não aceita pasta de destino)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTES = RAIZ / "fontes"
PAPEIS = FONTES / "papeis"
CABECALHO = "<!-- GERADO por ferramentas/gerar-paginas.py a partir de fontes/. Não edite aqui: edite a fonte. -->\n\n"
INCLUI = re.compile(r"^<!-- inclui: (.*?) -->\s*$")
QUEM_CONDUZ = ("ATLAS", "CRONOS", "ARQUITETO", "DOCUMENTADOR")


def inclusoes(texto_papel: str) -> list[str]:
    primeira = texto_papel.splitlines()[0] if texto_papel else ""
    m = INCLUI.match(primeira)
    return m.group(1).split() if m else []


def sem_inclusoes(texto_papel: str) -> str:
    linhas = texto_papel.splitlines()
    if linhas and INCLUI.match(linhas[0]):
        linhas = linhas[1:]
    return "\n".join(linhas).strip()


def com_valores(corpo: str) -> str:
    for linha in (FONTES / "valores.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"- `([a-z_]+)`: (\d+ \S+) — ", linha)
        if m:
            corpo = corpo.replace(f"`{m.group(1)}`", f"`{m.group(1)}` ({m.group(2)})")
    return corpo


def montar(papel: str) -> str:
    texto_papel = (PAPEIS / f"{papel}.md").read_text(encoding="utf-8")
    extras = inclusoes(texto_papel)
    partes = [sem_inclusoes(texto_papel)]
    if "construtor.md" not in extras:
        partes.append((FONTES / "nucleo.md").read_text(encoding="utf-8").strip())
        if papel in QUEM_CONDUZ:  # o núcleo da condução só para quem conduz (C11 do PRD 2): quem confere lê só o que usa
            conducao = (FONTES / "conducao.md").read_text(encoding="utf-8").strip()
            if papel == "ATLAS":  # o ATLAS não divide nem constrói (Elon, 2026-11-29): sai da página dele o que é trabalho do CRONOS e dos Construtores
                conducao = "\n".join(l for l in conducao.splitlines() if not re.match(r"- \*\*(Território|Brief|Aviso de produto):\*\*|[23]\. ", l))
                conducao = conducao.replace("\n4. Descobertas", "\n2. Descobertas")
            partes.append(conducao)
    for extra in extras:
        fonte = (FONTES / extra).read_text(encoding="utf-8").strip()
        if extra == "carga.md" and papel != "CRONOS":  # cada papel lê só a própria linha da carga; o CRONOS, que chama todos, a lista inteira
            nome = papel.capitalize()
            linhas = fonte.splitlines()
            proprias = [linha for linha in linhas if linha.startswith(f"- **{nome}:**")]
            if len(proprias) != 1:
                raise ValueError(f"{papel}: esperada uma linha própria em carga.md")
            partes.append("\n\n".join([linhas[0], *[l for l in linhas[1:3] if l.strip()], proprias[0]]))
        elif extra == "territorios.md" and "construtor.md" in extras:
            linhas = [linha for linha in fonte.splitlines() if linha.startswith("|") and
                      len(linha.split("|")) == 5 and linha.split("|")[2].strip() == papel]
            if len(linhas) != 1:
                raise ValueError(f"{papel}: esperado um território de referência")
            partes.append("No modelo de sistema na internet, seu território inclui " +
                          linhas[0].split("|")[3].strip() + ".")
        else:
            partes.append(fonte)
    return CABECALHO + com_valores("\n\n---\n\n".join(partes)) + "\n"


def gerar(destino: Path) -> dict[str, str]:
    destino.mkdir(parents=True, exist_ok=True)
    paginas = {}
    for arquivo in sorted(PAPEIS.glob("*.md")):
        texto = montar(arquivo.stem)
        (destino / arquivo.name).write_text(texto, encoding="utf-8")
        paginas[arquivo.name] = texto
    return paginas


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    if len(sys.argv) > 1:
        print(__doc__)
        sys.exit(0 if sys.argv[1] in ("-h", "--help") else 2)
    for nome, texto in gerar(RAIZ / "paginas").items():
        palavras = len(texto.split())
        print(f"{nome:18s} {palavras:5d} palavras  ~{palavras / 500:.1f} páginas")
