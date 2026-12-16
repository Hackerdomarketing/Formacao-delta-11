#!/usr/bin/env python3
"""A cópia para a pasta de uma direção da Camada 1 (16/12, issue #6 da Formacao-delta-11): imagens, fontes e arquivos grandes
que têm de chegar idênticos em `.delta-11/luz/amostras/<direção>/`.

A ferramenta de escrever só escreve texto, e o terminal de quem desenha não grava em `.delta-11/` (a caixa de areia o barra).
Este programa roda pela caixa do produto, que roda fora dela, e grava só dentro da pasta da direção, conferindo cada arquivo
byte a byte depois de copiar. Quem chama: o PIXEL e o ATLAS (a trava barra os outros).

Uso, sozinho na linha, na pasta do produto:
    python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py amostra <direção> <origem> [<destino>]
- `<origem>`: um arquivo ou uma pasta do produto (o `referencias/` do dono, outra direção) ou do temporário (onde se baixou
  ou montou), ou `<commit>:<caminho>` (do git do produto, como estava naquele commit; `<commit>:` sozinho é o commit inteiro).
- `<destino>`: um caminho dentro da pasta da direção. Sem ele, o arquivo vai com o mesmo nome para a raiz da direção, e o
  conteúdo da pasta (ou do caminho do commit) vai direto para a raiz da direção.
- Nunca copia o que é segredo ou do motor (`.env`, `.git/`, `.claude/`, `.delta-11/` fora das amostras), nem `node_modules/`
  e atalhos (links); o que pulou, diz.
Só biblioteca padrão.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

NOME_DA_DIRECAO = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
LIMITE_MB = 300  # uma direção é um protótipo: acima disso, quase sempre veio junto o que não devia (dependências, vídeos)
PULADAS = {".git", "node_modules"}
USO = ("uso: amostra <direção> <origem> [<destino>] — a origem é um arquivo ou pasta do produto ou do temporário, "
       "ou `<commit>:<caminho>` do git do produto.")


class Recusa(Exception):
    pass


def _temporarios() -> list[Path]:
    pastas = {Path(tempfile.gettempdir()).resolve(), Path("/private/tmp"), Path("/private/var/folders"), Path("/tmp").resolve()}
    return [p for p in pastas if p.exists()]


def segredo(partes: tuple[str, ...]) -> bool:
    """Um `.env` ou o cofre de um produto, em qualquer lugar (também no temporário, numa cópia de outro produto)."""
    return any(p == ".env" or p.startswith(".env.") for p in partes) or any(partes[i:i + 2] == (".delta-11", "cofre") for i in range(len(partes)))


def proibido(partes: tuple[str, ...]) -> str:
    """O motivo de um caminho (relativo à pasta do produto) não sair dela, ou vazio. As amostras podem: uma direção nasce de outra."""
    if partes[:2] == (".claude", "worktrees") and len(partes) > 3:
        partes = partes[3:]  # a cópia de uma candidata: valem as mesmas regras dentro dela
    if not partes:
        return ""
    if partes[:3] == (".delta-11", "luz", "amostras"):
        return ""
    if partes[0] in (".git", ".claude", ".delta-11"):
        return f"{partes[0]}/ é do motor"
    if any(p == ".env" or p.startswith(".env.") for p in partes):
        return "é segredo (.env)"
    return ""


def pasta_da_direcao(principal: Path, direcao: str) -> Path:
    if not NOME_DA_DIRECAO.fullmatch(direcao):
        raise Recusa("o nome da direção vai em letras minúsculas sem acento, números e hífen, até 40 (por exemplo: editorial-terracota).")
    amostras = principal / ".delta-11" / "luz" / "amostras"
    for pasta in (principal / ".delta-11", principal / ".delta-11" / "luz", amostras, amostras / direcao):
        if pasta.is_symlink():
            raise Recusa(f"{pasta.relative_to(principal).as_posix()} é um atalho: não copio por ele.")
    return amostras / direcao


def destino_dentro(direcao: Path, relativo: str) -> Path:
    """O caminho de chegada, sempre dentro da pasta da direção (nunca `..`, caminho absoluto nem atalho no meio)."""
    partes = PurePosixPath(relativo.replace("\\", "/")).parts
    if relativo and (PurePosixPath(relativo.replace("\\", "/")).is_absolute() or ".." in partes or re.match(r"^[A-Za-z]:", relativo)):
        raise Recusa(f"o destino `{relativo}` sai da pasta da direção: diga um caminho dentro dela, como `referencias/` ou `public/fotos/`.")
    alvo = direcao.joinpath(*partes) if partes else direcao
    atual = direcao
    for parte in partes:
        atual = atual / parte
        if atual.is_symlink():
            raise Recusa(f"no destino há um atalho ({parte}): não copio por ele.")
    return alvo


def origem_no_disco(principal: Path, texto: str) -> Path:
    caminho = Path(texto).expanduser()
    caminho = caminho if caminho.is_absolute() else Path.cwd() / caminho
    if caminho.is_symlink():
        raise Recusa(f"`{texto}` é um atalho: diga o arquivo ou a pasta de verdade.")
    real = caminho.resolve()
    if not real.exists():
        raise Recusa(f"`{texto}` não existe.")
    if real == principal or principal in real.parents:
        motivo = proibido(real.relative_to(principal).parts)
        if motivo:
            raise Recusa(f"`{texto}` não sai daqui: {motivo}.")
        return real
    for temporario in _temporarios():
        if temporario == real or temporario in real.parents:
            if segredo(real.relative_to(temporario).parts):
                raise Recusa(f"`{texto}` não sai daqui: é segredo (.env ou cofre).")
            return real
    raise Recusa(f"`{texto}` está fora da pasta do produto e do temporário: baixe ou monte no temporário, ou guarde em `referencias/`.")


def arquivos_do_disco(origem: Path, principal: Path) -> tuple[list[tuple[str, Path]], list[str]]:
    """[(caminho relativo à origem, arquivo)], [o que pulou e por quê]."""
    if origem.is_file():
        return [(origem.name, origem)], []
    lista, pulados = [], []
    for pasta, subpastas, nomes in os.walk(origem):
        aqui = Path(pasta)
        for nome in sorted(subpastas):
            caminho = aqui / nome
            if nome in PULADAS or caminho.is_symlink() or segredo(caminho.relative_to(origem).parts) or \
                    (principal in caminho.parents and proibido(caminho.relative_to(principal).parts)):
                pulados.append(f"{caminho.relative_to(origem).as_posix()}/")
        subpastas[:] = sorted(n for n in subpastas if f"{(aqui / n).relative_to(origem).as_posix()}/" not in pulados)
        for nome in sorted(nomes):
            caminho = aqui / nome
            relativo = caminho.relative_to(origem).as_posix()
            if caminho.is_symlink() or segredo(caminho.relative_to(origem).parts) or \
                    (principal in caminho.parents and proibido(caminho.relative_to(principal).parts)):
                pulados.append(relativo)
                continue
            lista.append((relativo, caminho))
    return lista, pulados


def _git(principal: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(principal), *args], capture_output=True,
                          env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})


def arquivos_do_commit(principal: Path, texto: str) -> tuple[list[tuple[str, bytes]], list[str], bool]:
    """De `<commit>:<caminho>`: [(caminho relativo ao caminho pedido, bytes)], [o que pulou], se o caminho é um arquivo só."""
    commit, _, caminho = texto.partition(":")
    caminho = caminho.strip("/")
    if not commit or _git(principal, "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}").returncode != 0:
        raise Recusa(f"o commit `{commit}` não existe no git do produto.")
    motivo = proibido(PurePosixPath(caminho).parts) if caminho else ""
    if motivo:
        raise Recusa(f"`{caminho}` não sai daqui: {motivo}.")
    arvore = _git(principal, "ls-tree", "-r", "-z", "--full-tree", commit, "--", *( [caminho] if caminho else []))
    if arvore.returncode != 0:
        raise Recusa(f"não consegui ler o commit `{commit}`: {arvore.stderr.decode('utf-8', 'replace').strip()}")
    lista, pulados, sozinho = [], [], False
    for linha in arvore.stdout.decode("utf-8", "surrogateescape").split("\0"):
        if not linha:
            continue
        cabeca, _, nome = linha.partition("\t")
        modo, tipo, objeto = cabeca.split()
        if caminho and nome != caminho and not nome.startswith(caminho + "/"):
            continue
        sozinho = sozinho or nome == caminho
        relativo = PurePosixPath(nome).name if nome == caminho else nome[len(caminho) + 1:] if caminho else nome
        partes = PurePosixPath(nome).parts
        if tipo != "blob" or modo == "120000" or proibido(partes) or set(partes) & PULADAS:
            pulados.append(relativo)
            continue
        conteudo = _git(principal, "cat-file", "blob", objeto)
        if conteudo.returncode != 0:
            raise Recusa(f"não consegui ler `{nome}` do commit `{commit}`.")
        lista.append((relativo, conteudo.stdout))
    if not lista and not pulados:
        raise Recusa(f"`{caminho or '(o commit inteiro)'}` não existe no commit `{commit}`.")
    return lista, pulados, sozinho and len(lista) == 1


def resumo(numero: float) -> str:
    return f"{numero / 1024:.0f} KB" if numero < 1024 * 1024 else f"{numero / 1024 / 1024:.1f} MB"


def copiar(principal: Path, direcao: str, origem: str, destino: str = "") -> tuple[int, str]:
    """(código de saída, texto). Grava só dentro de `.delta-11/luz/amostras/<direção>/`."""
    try:
        pasta = pasta_da_direcao(principal, direcao)
        do_commit = re.fullmatch(r"[^\s:/\\]+:.*", origem) and not Path(origem).exists() and not re.match(r"^[A-Za-z]:[\\/]", origem)
        if do_commit:
            itens, pulados, sozinho = arquivos_do_commit(principal, origem)
        else:
            caminho = origem_no_disco(principal, origem)
            itens, pulados = arquivos_do_disco(caminho, principal)
            sozinho = caminho.is_file()
        if not itens:
            raise Recusa(f"nada a copiar de `{origem}`" + (f" (pulei: {', '.join(pulados)})." if pulados else "."))
        tamanho = sum(len(c) if isinstance(c, bytes) else c.stat().st_size for _, c in itens)
        if tamanho > LIMITE_MB * 1024 * 1024:
            raise Recusa(f"`{origem}` tem {resumo(tamanho)}, acima de {LIMITE_MB} MB: copie só o que a direção usa.")
        base = destino_dentro(pasta, destino)
        if sozinho and (not destino or destino.endswith(("/", "\\")) or (base.is_dir() and not base.is_symlink())):
            base = base / itens[0][0]  # um arquivo só: com o nome dele, onde o destino diz (ou na raiz da direção)
        for relativo, conteudo in itens:
            alvo = base if sozinho else base.joinpath(*PurePosixPath(relativo).parts)
            atual = pasta
            for parte in alvo.relative_to(pasta).parts[:-1]:
                atual = atual / parte
                if atual.is_symlink() or (atual.exists() and not atual.is_dir()):
                    raise Recusa(f"no destino, {atual.relative_to(pasta).as_posix()} não é uma pasta: não copio por ali.")
            alvo.parent.mkdir(parents=True, exist_ok=True)
            if alvo.is_symlink() or alvo.is_dir():
                raise Recusa(f"no destino, {alvo.relative_to(pasta).as_posix()} é um atalho ou uma pasta: não escrevo por cima.")
            dados = conteudo if isinstance(conteudo, bytes) else conteudo.read_bytes()
            alvo.write_bytes(dados)
            if hashlib.sha256(alvo.read_bytes()).digest() != hashlib.sha256(dados).digest():
                return 1, f"a cópia de {relativo} chegou diferente da origem: tente de novo."
    except Recusa as recusa:
        return 2, str(recusa)
    lugar = base.relative_to(principal).as_posix()
    texto = (f"copiei {len(itens)} arquivo{'s' if len(itens) > 1 else ''} ({resumo(tamanho)}) de `{origem}` para `{lugar}`, "
             f"cada um conferido byte a byte: idênticos à origem.")
    if pulados:
        texto += f"\nPulei (segredo, motor, dependências ou atalho): {', '.join(pulados[:20])}" + (" …" if len(pulados) > 20 else "") + "."
    return 0, texto


def main(argumentos: list[str], principal: Path) -> int:
    if len(argumentos) not in (2, 3):
        print(USO)
        return 2
    codigo, texto = copiar(principal, *argumentos)
    print(texto, file=sys.stdout if codigo == 0 else sys.stderr)
    return codigo


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a resposta sai em UTF-8 em qualquer sistema
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:], Path.cwd()))
