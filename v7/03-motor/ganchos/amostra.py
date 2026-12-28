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
import stat
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import NamedTuple

if str(Path(__file__).resolve().parent) not in sys.path:  # com `-I`, a pasta do programa não entra sozinha no caminho
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import segredos  # noqa: E402 — a função única que diz que arquivo é cada nome

NOME_DA_DIRECAO = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
LOTE_DO_REGISTRO = 10  # de quantos em quantos arquivos a foto da impressão digital é regravada durante a cópia
LIMITE_MB = 300  # uma direção é um protótipo: acima disso, quase sempre veio junto o que não devia (dependências, vídeos)
PULADAS = {".git", "node_modules"}
USO = ("uso: amostra <direção> <origem> [<destino>] — a origem é um arquivo ou pasta do produto ou do temporário, "
       "ou `<commit>:<caminho>` do git do produto.")


class Recusa(Exception):
    pass


def _temporarios() -> list[Path]:
    pastas = {Path(tempfile.gettempdir()).resolve(), Path("/private/tmp"), Path("/private/var/folders"), Path("/tmp").resolve()}
    return [p for p in pastas if p.exists()]


def _tem_segredo(p: tuple[str, ...]) -> str:
    """O motivo, se há um `.env` ou o cofre de um produto em qualquer lugar do caminho (também no temporário, numa cópia de outro produto)."""
    tem = any(n == ".env" or n.startswith(".env.") for n in p) or any(p[i:i + 2] == (".delta-11", "cofre") for i in range(len(p)))
    return "é segredo (.env ou cofre)" if tem else ""


def _motivo(p: tuple[str, ...]) -> str:
    """O motivo de um caminho (da pasta do produto para dentro) não sair dela, ou vazio. As amostras podem: uma direção nasce de outra."""
    if p[:2] == (".claude", "worktrees") and len(p) > 3:
        p = p[3:]  # a cópia de uma candidata: valem as mesmas regras dentro dela
    if not p or (p[:3] == (".delta-11", "luz", "amostras") and not _tem_segredo(p)):
        return ""
    if p[0] in (".git", ".claude", ".delta-11"):
        return f"{p[0]}/ é do motor"
    return "é segredo (.env)" if _tem_segredo(p) else ""


def proibido(partes: tuple[str, ...], padrao=_motivo, nomes_verdadeiros: bool = False) -> str:
    """O motivo da recusa pelo texto do caminho, ou vazio. Quem decide é a função única (`segredos.o_que_e`); aqui só fica o que esta cópia protege."""
    if not partes:
        return ""
    decisao = segredos.o_que_e("/".join(partes), padrao=padrao, nomes_verdadeiros=nomes_verdadeiros)
    return "" if decisao.resposta == segredos.LIVRE else decisao.qual or decisao.motivo


def segredo(partes: tuple[str, ...], nomes_verdadeiros: bool = False) -> bool:
    return bool(proibido(partes, _tem_segredo, nomes_verdadeiros))


def identidade(arquivo: Path) -> tuple[int, int] | None:
    """O arquivo de verdade no disco (atalho seguido), qualquer que seja o nome: link duro e atalho dão a mesma."""
    try:
        estado = arquivo.stat()
    except OSError:
        return None
    return (estado.st_dev, estado.st_ino) if estado.st_ino else None


class Secretos(NamedTuple):
    """Os segredos do produto pela identidade no disco. `completa` é falso quando alguma pasta não se deixou olhar."""
    identidades: set[tuple[int, int]]
    completa: bool


def arquivos_secretos(principal: Path) -> Secretos:
    """A identidade de cada segredo do produto (os `.env`, o cofre, `.git/config` e os ajustes do Claude), para recusá-lo com outro nome."""
    achados: set[tuple[int, int]] = set()
    sem_olhar: list[OSError] = []

    def anotar(erro: OSError) -> None:
        if segredos.nao_se_deixou_olhar(erro):
            sem_olhar.append(erro)

    visitadas: set[str] = set()
    fila = [(principal, ())]
    while fila:
        inicio, antes = fila.pop()
        for pasta, subpastas, nomes in os.walk(inicio, onerror=anotar):
            partes = antes + Path(pasta).relative_to(inicio).parts
            for nome in list(subpastas):
                caminho, daqui = Path(pasta) / nome, partes + (nome,)
                if segredos.partes_estritas((nome,)) == ("objects",) and ".git" in segredos.partes_estritas(partes):  # o armazém do git; uma pasta `objects` do produto se olha
                    subpastas.remove(nome)
                elif caminho.is_symlink() and segredo(daqui, nomes_verdadeiros=True) and os.path.realpath(caminho) not in visitadas:
                    visitadas.add(os.path.realpath(caminho))  # o cofre (ou um `.env/`) que é atalho: o que está do outro lado também é segredo
                    fila.append((caminho.resolve(), daqui))
            for nome in nomes:
                p = segredos.partes_estritas(partes + (nome,))
                if _tem_segredo(p) or p[-2:] == (".git", "config") or (p[-2:-1] == (".claude",) and p[-1].startswith("settings")):
                    try:
                        estado = (Path(pasta) / nome).stat()
                    except OSError as erro:
                        anotar(erro)
                        continue
                    if estado.st_ino:
                        achados.add((estado.st_dev, estado.st_ino))
    return Secretos(achados, not sem_olhar)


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


def que_arquivo_e(principal: Path, caminho: Path, secretos: Secretos, **mais) -> segredos.Decisao | None:
    """A decisão da função única para um arquivo do produto ou do temporário, com o que cada lugar protege; None fora dos dois."""
    real = caminho.resolve()
    if os.path.samefile(real, principal) or caminho_no_produto(principal, real) is not None:
        return segredos.o_que_e(caminho, principal, padrao=_motivo, identidades_secretas=secretos.identidades, lista_completa=secretos.completa, **mais)
    for temporario in _temporarios():
        if temporario == real or temporario in real.parents:
            return segredos.o_que_e(caminho, temporario, padrao=_tem_segredo, identidades_secretas=secretos.identidades, lista_completa=secretos.completa, **mais)
    return None


def recusar_o_protegido(texto: str, decisao: segredos.Decisao | None) -> None:
    if decisao is None:
        raise Recusa(f"`{texto}` está fora da pasta do produto e do temporário: baixe ou monte no temporário, ou guarde em `referencias/`.")
    if decisao.resposta == segredos.SEGREDO:  # sem motivo pelo nome, é o mesmo arquivo de um segredo: link duro, atalho ou outra escrita
        raise Recusa(f"`{texto}` não sai daqui: {decisao.qual or 'é segredo (o mesmo arquivo de um `.env`, do cofre ou dos ajustes)'}.")
    if decisao.resposta == segredos.NAO_SEI:
        raise Recusa(f"`{texto}` não sai daqui: não dá para saber se é segredo ({decisao.motivo}).")


def origem_no_disco(principal: Path, texto: str, secretos: Secretos) -> Path:
    caminho = Path(texto).expanduser()
    caminho = caminho if caminho.is_absolute() else Path.cwd() / caminho
    if caminho.is_symlink():
        raise Recusa(f"`{texto}` é um atalho: diga o arquivo ou a pasta de verdade.")
    if not caminho.resolve().exists():
        raise Recusa(f"`{texto}` não existe.")
    recusar_o_protegido(texto, que_arquivo_e(principal, caminho, secretos))
    return caminho.resolve()


def ler_a_origem(principal: Path, arquivo: Path, secretos: Secretos) -> bytes:
    """Os bytes do arquivo que foi conferido: abre, confere o que abriu e lê dali. Conferir o nome e ler depois deixava trocar o arquivo no meio.
    Abre sem esperar (`O_NONBLOCK`, que o Windows não tem nem precisa): abrir um cano em que ninguém escreve prenderia a cópia para sempre."""
    descritor = os.open(arquivo, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
    with os.fdopen(descritor, "rb") as aberto:
        if not stat.S_ISREG(os.fstat(descritor).st_mode):
            raise Recusa(f"`{arquivo.name}` não é um arquivo comum: não copio.")
        if arquivo.is_symlink():
            raise Recusa(f"`{arquivo.name}` virou um atalho durante a cópia: não copio por ele.")
        recusar_o_protegido(arquivo.name, que_arquivo_e(principal, arquivo, secretos, descritor=aberto.fileno(), nomes_verdadeiros=True))
        return aberto.read()


def arquivos_do_disco(origem: Path, principal: Path, secretos: Secretos) -> tuple[list[tuple[str, Path]], list[str]]:
    """[(caminho relativo à origem, arquivo)], [o que pulou e por quê]."""
    if origem.is_file():
        return [(origem.name, origem)], []
    if not origem.is_dir():
        raise Recusa(f"`{origem.name}` não é um arquivo comum nem uma pasta: não copio.")
    no_produto = "" if os.path.samefile(origem, principal) else caminho_no_produto(principal, origem)

    def recusado(caminho: Path) -> bool:
        partes = caminho.relative_to(origem).parts
        return caminho.is_symlink() or segredo((origem.name, *partes), nomes_verdadeiros=True) or \
            (no_produto is not None and bool(proibido((*PurePosixPath(no_produto).parts, *partes), nomes_verdadeiros=True)))

    lista, pulados = [], []
    for pasta, subpastas, nomes in os.walk(origem):
        aqui = Path(pasta)
        for nome in sorted(subpastas):
            if PULADAS & set(segredos.partes_estritas((nome,))) or recusado(aqui / nome):
                pulados.append(f"{(aqui / nome).relative_to(origem).as_posix()}/")
        subpastas[:] = sorted(n for n in subpastas if f"{(aqui / n).relative_to(origem).as_posix()}/" not in pulados)
        for nome in sorted(nomes):
            caminho = aqui / nome
            relativo = caminho.relative_to(origem).as_posix()
            if recusado(caminho) or identidade(caminho) in secretos.identidades or not caminho.is_file():  # cano, tomada e outros especiais
                pulados.append(relativo)
                continue
            if not secretos.completa and caminho.stat().st_nlink > 1:
                pulados.append(f"{relativo} (não dá para saber se é segredo)")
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
    motivo = proibido(PurePosixPath(caminho).parts, nomes_verdadeiros=True) if caminho else ""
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
        if tipo != "blob" or modo == "120000" or proibido(partes, nomes_verdadeiros=True) or set(segredos.partes_estritas(partes)) & PULADAS:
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


def caminho_no_produto(principal: Path, arquivo: Path) -> str | None:
    """O caminho de `arquivo` a partir da pasta do produto, ou None se está fora dela (também quando a pasta foi escrita com outra caixa de letra)."""
    for pasta in arquivo.parents:
        if pasta == principal or os.path.samefile(pasta, principal):
            return arquivo.relative_to(pasta).as_posix()
    return None


COMO_CURAR = ("Se o aviso continuar: copie por cima o original bom (de `referencias/` ou de um commit). Se o que está lá é o certo, peça ao ATLAS: "
              "ele conta ao dono o que mudou e, com o sim do dono, regrava a foto da impressão digital.")


class Registro:
    """O que a cópia grava e vai para a foto da impressão digital (sem isso o alarme acusa o próprio motor), em lotes pequenos. A regra: a cópia
    nunca transforma em "bom" um conteúdo que a foto acusa. Uma origem que está num lugar que a foto acompanha só leva marca boa ao destino se
    ela mesma bate com a sua; a de fora (e a do commit, que não seja o que está acusado no disco) registra o que gravou. E um destino acusado não
    se registra quando o que chega é o próprio conteúdo acusado, ou quando o arquivo foi tirado do lugar e volta pelo disco."""

    def __init__(self, principal: Path):
        self.principal, self.marcas, self.digital, self.falha = principal, None, None, ""
        self.presa = False  # já se esperou pela foto até o limite: não se espera outra vez nesta cópia
        self.pendentes: dict[Path, str] = {}
        self.acusadas: list[str] = []  # origens que a foto acusa
        self.sem_marca: list[str] = []  # origens fora da foto, por cima de um arquivo que está nela
        self.destinos: list[str] = []  # destinos acusados que seguem acusados
        self.sumidos: dict[Path, list[str]] = {}  # por destino, os sumidos da foto que o nome dele pode trazer de volta
        try:
            import impressao_digital
            self.digital = impressao_digital
            self.marcas = impressao_digital.marcas_da_foto(principal)
        except Exception as erro:
            self.falhou(erro)

    def falhou(self, erro: Exception) -> None:
        self.falha = (f"ATENÇÃO: não consegui registrar na impressão digital o que foi copiado ({type(erro).__name__}: {erro}). Os arquivos estão no lugar, "
                      f"mas o alarme pode acusá-los como mudados: rode o mesmo comando de novo (resolve para arquivo novo). {COMO_CURAR}")

    def julgar(self, origem: str | None, marca: str, do_commit: bool, alvo: Path) -> tuple[str, str | None]:
        """Chamar ANTES de gravar (a origem pode ser o próprio destino): (`boa`, `acusada`, `sem marca` ou `destino acusado`, a marca da origem na foto)."""
        if self.marcas is not None:
            self.sumidos[alvo] = self.digital.sumidos_com_outra_escrita(self.principal, self.marcas, alvo.relative_to(self.principal).as_posix())
            do_destino = self.marcas.get(self.digital.chave_na_foto(self.principal, self.marcas, alvo.relative_to(self.principal).as_posix()))
            if do_destino is not None and do_destino != marca:
                no_disco = self.digital.hash_de(alvo) if alvo.is_file() else None
                if no_disco != do_destino:  # só se registra por cima do que estava limpo: sumido ou já acusado, o aviso fica
                    return "destino acusado", None
        if self.marcas is None or not origem or not origem.casefold().startswith(self.digital.ONDE_SE_REGISTRA):
            return "boa", None
        da_foto = self.marcas.get(self.digital.chave_na_foto(self.principal, self.marcas, origem))
        if do_commit:  # o conteúdo vem do histórico: só não vale se é o mesmo que está no disco agora e a foto acusa
            no_disco = self.principal / origem
            acusada = da_foto is not None and da_foto != marca and no_disco.is_file() and self.digital.hash_de(no_disco) == marca
            return ("acusada" if acusada else "boa"), da_foto
        if da_foto is None:
            return "sem marca", None
        return ("boa" if da_foto == marca else "acusada"), da_foto

    def anotar(self, alvo: Path, marca: str, origem: str | None, julgamento: tuple[str, str | None]) -> None:
        """Depois de gravar e conferir `alvo`."""
        if self.marcas is None:
            return
        situacao, da_foto = julgamento
        chave = self.digital.chave_na_foto(self.principal, self.marcas, alvo.relative_to(self.principal).as_posix())
        voltou = any(self.marcas[c] != marca and (self.principal / c).is_file() and os.path.samefile(self.principal / c, alvo)
                     for c in self.sumidos.get(alvo, ()))  # neste disco, gravar este nome recriou um arquivo que a foto acusa que sumiu
        if situacao == "destino acusado" or voltou:
            self.destinos.append(alvo.relative_to(self.principal).as_posix())
        elif situacao == "boa":
            self.pendentes[alvo] = marca
        elif situacao == "acusada":
            self.acusadas.append(origem)
            if chave not in self.marcas:  # lugar novo: entra na foto com a marca boa da origem, e assim o alarme o acusa também
                self.pendentes[alvo] = da_foto
        elif self.marcas.get(chave, marca) != marca:
            self.sem_marca.append(origem)
        if len(self.pendentes) >= LOTE_DO_REGISTRO and not self.falha:  # outra conversa que compare no meio de uma cópia grande não acusa o que já passou
            self.despejar()

    def despejar(self) -> None:
        if not self.pendentes or self.presa:
            return
        try:
            self.digital.registrar_gravados_pelo_motor(self.principal, self.pendentes)
        except Exception as erro:
            self.presa = isinstance(erro, TimeoutError)
            self.falhou(erro)
        else:
            self.pendentes.clear()
            self.falha = ""

    def avisos(self) -> str:
        linhas = []
        for origens, motivo in ((self.acusadas, "a impressão digital acusa a origem (mudou fora do caminho oficial)"),
                                (self.sem_marca, "a origem não está na foto da impressão digital")):
            if origens:
                nomes = ", ".join(origens[:10]) + (" …" if len(origens) > 10 else "")
                linhas.append(f"ATENÇÃO: {motivo}: {nomes}. Copiei, mas não registrei o destino: o alarme vai acusá-lo (e a origem, se já a acusava).")
        if self.destinos:
            nomes = ", ".join(self.destinos[:10]) + (" …" if len(self.destinos) > 10 else "")
            linhas.append(f"ATENÇÃO: a impressão digital já acusa: {nomes}. Copiei, mas não registrei, e o aviso continua. {COMO_CURAR}")
        return "".join(f"\n{linha}" for linha in linhas)


def copiar(principal: Path, direcao: str, origem: str, destino: str = "") -> tuple[int, str]:
    """(código de saída, texto). Grava só dentro de `.delta-11/luz/amostras/<direção>/` e registra o que gravou na impressão digital."""
    registro = Registro(principal)
    try:
        codigo, texto = gravar_na_direcao(principal, direcao, origem, destino, registro)
    except BaseException:  # a cópia caiu no meio (disco cheio, por exemplo): o que já foi gravado entra na foto do mesmo jeito
        registro.despejar()
        if registro.falha:
            print(registro.falha, file=sys.stderr)
        raise
    registro.despejar()
    texto += registro.avisos()
    if registro.falha:
        return codigo or 1, f"{texto}\n{registro.falha}"
    return codigo, texto


def gravar_na_direcao(principal: Path, direcao: str, origem: str, destino: str, registro: Registro) -> tuple[int, str]:
    """A cópia em si; anota em `registro` cada arquivo que gravou e conferiu, com o hash dos bytes."""
    try:
        pasta = pasta_da_direcao(principal, direcao)
        do_commit = re.fullmatch(r"[^\s:/\\]+:.*", origem) and not Path(origem).exists() and not re.match(r"^[A-Za-z]:[\\/]", origem)
        if do_commit:
            itens, pulados, sozinho = arquivos_do_commit(principal, origem)
        else:
            secretos = arquivos_secretos(principal)
            caminho = origem_no_disco(principal, origem, secretos)
            itens, pulados = arquivos_do_disco(caminho, principal, secretos)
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
            dados = conteudo if isinstance(conteudo, bytes) else ler_a_origem(principal, conteudo, secretos)
            marca = hashlib.sha256(dados).hexdigest()
            if isinstance(conteudo, bytes):  # do commit: o caminho de origem é o do histórico
                no_commit = origem.partition(":")[2].strip("/")
                de_onde = no_commit if sozinho else f"{no_commit}/{relativo}".lstrip("/")
            else:
                de_onde = caminho_no_produto(principal, conteudo)
            julgamento = registro.julgar(de_onde, marca, isinstance(conteudo, bytes), alvo)
            (registro.digital.gravar_inteiro if registro.digital else Path.write_bytes)(alvo, dados)
            if hashlib.sha256(alvo.read_bytes()).digest() != hashlib.sha256(dados).digest():
                return 1, f"a cópia de {relativo} chegou diferente da origem: tente de novo."
            registro.anotar(alvo, marca, de_onde, julgamento)
    except Recusa as recusa:
        return 2, str(recusa)
    lugar = base.relative_to(principal).as_posix()
    texto = (f"copiei {len(itens)} arquivo{'s' if len(itens) > 1 else ''} ({resumo(tamanho)}) de `{origem}` para `{lugar}`, "
             f"cada um conferido byte a byte: idênticos à origem.")
    if pulados:
        texto += f"\nPulei (segredo, motor, dependências, atalho ou arquivo que não é comum): {', '.join(pulados[:20])}" + (" …" if len(pulados) > 20 else "") + "."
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
