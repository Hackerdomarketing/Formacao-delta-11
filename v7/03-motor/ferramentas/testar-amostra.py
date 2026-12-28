#!/usr/bin/env python3
"""Pulso da cópia para as amostras (ganchos/amostra.py, issue #6 da Formacao-delta-11, 16/12): num produto de mentira, prova que
imagens e arquivos grandes chegam idênticos a `.delta-11/luz/amostras/<direção>/`, vindos do produto, do temporário ou de um
commit; que o que ela grava entra na foto da impressão digital (e só isso: o alarme segue para o resto);
que nada sai do segredo nem do motor (`.env`, `.delta-11/` fora das amostras, `.git/`, `.claude/`), nem de fora do produto
e do temporário; que nada é gravado fora da pasta da direção (`..`, atalho no destino); e que a caixa do produto a chama.

Uso: python3 -I -B 03-motor/ferramentas/testar-amostra.py
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unicodedata
from pathlib import Path

MOTOR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MOTOR / "ganchos"))
sys.dont_write_bytecode = True
especificacao = importlib.util.spec_from_file_location("amostra", MOTOR / "ganchos" / "amostra.py")
amostra = importlib.util.module_from_spec(especificacao)
especificacao.loader.exec_module(amostra)

FALHAS: list[str] = []
SEM_GIT_DE_FORA = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def caso(nome: str, condicao: bool, detalhe: object = "") -> None:
    if not condicao:
        FALHAS.append(f"{nome}: {detalhe}")


def git(pasta: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(pasta), "-c", "user.email=teste@delta-11", "-c", "user.name=teste", *args], check=True,
                   capture_output=True, env=SEM_GIT_DE_FORA)


def montar(base: Path) -> tuple[Path, Path, bytes]:
    """O produto (com git, o visual do dono em `referencias/`, um segredo e o cofre) e uma pasta de montagem no temporário."""
    produto, montagem = base / "produto", base / "montagem"
    imagem = os.urandom(700_000)  # um arquivo grande e binário, como a foto e o HTML de 626 KB da issue
    (produto / "referencias" / "dono").mkdir(parents=True)
    (produto / "referencias" / "dono" / "inicio.html").write_text("<h1>oi</h1>\n", encoding="utf-8")
    (produto / "referencias" / "dono" / "foto.png").write_bytes(imagem)
    (produto / ".env").write_text("CHAVE=segredo\n", encoding="utf-8")
    (produto / ".delta-11" / "cofre").mkdir(parents=True)
    (produto / ".delta-11" / "cofre" / "chave").write_text("segredo\n", encoding="utf-8")
    git(produto, "init", "-q")
    git(produto, "add", "referencias", ".env")
    git(produto, "commit", "-q", "-m", "o visual do dono")
    (montagem / "node_modules").mkdir(parents=True)
    (montagem / "node_modules" / "peca.js").write_text("x\n", encoding="utf-8")
    (montagem / "captura.png").write_bytes(os.urandom(5_000))
    (montagem / ".env.local").write_text("CHAVE=segredo\n", encoding="utf-8")
    (montagem / "outro-produto" / ".delta-11" / "cofre").mkdir(parents=True)  # a cópia de outro produto no temporário: o cofre dela também não passa
    (montagem / "outro-produto" / ".delta-11" / "cofre" / "chave").write_text("segredo\n", encoding="utf-8")
    if os.name != "nt":  # no Windows, criar atalho pede permissão de administrador
        (montagem / "atalho").symlink_to(produto / ".env")
    return produto, montagem, imagem


def casos_da_impressao_digital() -> None:
    """A issue #26: o que a própria cópia grava entra na foto da impressão digital (senão o alarme acusa o motor), e só isso."""
    casa_de_antes = os.environ.get("DELTA11_PULSO_CASA")
    with tempfile.TemporaryDirectory(prefix="testar-amostra-digital-") as pasta:
        base = Path(pasta).resolve()
        casa = base / "casa-de-mentira"
        casa.mkdir()
        (casa / ".pulso-de-mentira").write_text("", encoding="utf-8")
        os.environ["DELTA11_PULSO_CASA"] = str(casa)
        produto, _, imagem = montar(base)
        (produto / ".delta-11" / "motor").mkdir()
        (produto / ".delta-11" / "motor" / "VERSAO").write_text(json.dumps({"id": "ensaio-da-amostra", "portas": ["claude-code", "codex"]}), encoding="utf-8")
        direcao = produto / ".delta-11" / "luz" / "amostras" / "clara"
        prefixo = ".delta-11/luz/amostras/clara/"
        antes = os.getcwd()
        os.chdir(produto)
        try:
            copiar = lambda *args: amostra.copiar(produto, *args)

            # Desligada (só o Claude Code, fora do Windows; no Windows, ainda sem foto): a cópia é a de sempre e nenhuma foto nasce.
            codigo, texto = copiar("clara", "referencias/dono/inicio.html")
            import impressao_digital as digital  # a mesma que a cópia usa
            caso("sem foto, a cópia funciona como antes", codigo == 0 and texto.startswith("copiei") and "impressão digital" not in texto, texto)
            caso("sem foto, a cópia não cria foto", not (casa / ".delta-11").exists(), list(casa.rglob("*")))

            # Ligada: a porta do Codex, e um arquivo da direção e um vizinho dele já na foto (como a trava os deixa).
            (produto / ".codex").mkdir()
            (produto / ".codex" / "hooks.json").write_text("{}\n", encoding="utf-8")
            (direcao / "vizinho.html").write_text("vizinho\n", encoding="utf-8")
            (direcao / "inicio.html").write_text("rascunho\n", encoding="utf-8")
            digital.gravar_base(produto)
            foto = digital.ler_registro(produto)
            for nome in ("inicio.html", "vizinho.html"):
                foto["arquivos"][prefixo + nome] = digital.hash_de(direcao / nome)
            digital.gravar_registro(produto, foto)
            caso("o ensaio começa sem aviso", digital.comparar(produto) == [], digital.comparar(produto))

            (direcao / "vizinho.html").write_text("mudado por fora\n", encoding="utf-8")
            so_o_vizinho = [prefixo + "vizinho.html mudou"]
            codigo, texto = copiar("clara", "referencias/dono/inicio.html")
            avisos = digital.comparar(produto)
            caso("um arquivo da foto, sobrescrito pela cópia, não é acusado", codigo == 0 and prefixo + "inicio.html mudou" not in avisos, avisos)
            caso("o vizinho mudado por fora continua acusado depois da cópia", avisos == so_o_vizinho, avisos)

            codigo, texto = copiar("clara", "referencias/dono/foto.png", "public/")
            marcas = digital.ler_registro(produto)["arquivos"]
            caso("um arquivo novo levado pela cópia entra na foto", codigo == 0 and
                 marcas.get(prefixo + "public/foto.png") == digital.hash_de(direcao / "public" / "foto.png"), sorted(marcas))
            caso("e não é acusado", digital.comparar(produto) == so_o_vizinho, digital.comparar(produto))
            (direcao / "public" / "foto.png").write_bytes(b"trocada por fora")
            caso("o arquivo novo, mudado por fora depois, é acusado", prefixo + "public/foto.png mudou" in digital.comparar(produto), digital.comparar(produto))
            copiar("clara", "referencias/dono/foto.png", "public/")

            # O mesmo arquivo dito com outra caixa (o disco do Mac e o do Windows não distinguem): a foto não fica com o hash velho.
            if (direcao / "INICIO.HTML").exists():
                (produto / "outro.html").write_text("outro\n", encoding="utf-8")
                codigo, texto = copiar("clara", "outro.html", "INICIO.HTML")
                caso("com outra caixa no nome, o mesmo arquivo não é acusado", codigo == 0 and digital.comparar(produto) == so_o_vizinho, digital.comparar(produto))

            # A cópia que para no meio: o que já foi gravado entra na foto.
            (produto / "lote").mkdir()
            (produto / "lote" / "a.txt").write_text("a\n", encoding="utf-8")
            (produto / "lote" / "b.txt").write_text("b\n", encoding="utf-8")
            (direcao / "lote" / "b.txt").mkdir(parents=True)
            codigo, texto = copiar("clara", "lote", "lote")
            marcas = digital.ler_registro(produto)["arquivos"]
            caso("a cópia que para no meio registra o que já gravou", codigo == 2 and prefixo + "lote/a.txt" in marcas
                 and prefixo + "lote/b.txt" not in marcas, f"{codigo} {texto} {sorted(marcas)}")

            # Pela caixa instalada, o comando de verdade.
            instalada = produto / ".claude" / "hooks" / "delta-11"
            shutil.copytree(MOTOR / "ganchos", instalada, ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(MOTOR / "sistemas", instalada / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))
            (produto / "referencias" / "dono" / "inicio.html").write_text("<h1>corrigido</h1>\n", encoding="utf-8")
            feito = subprocess.run([sys.executable, "-I", "-B", str(instalada / "caixa-do-produto.py"), "amostra", "clara", "referencias/dono"],
                                   cwd=produto, capture_output=True, text=True, encoding="utf-8",
                                   env={**SEM_GIT_DE_FORA, "DELTA11_PULSO_CASA": str(casa), "DELTA11_DENTRO_DA_CAIXA_DO_PRODUTO": ""})
            avisos = digital.comparar(produto)
            caso("pela caixa instalada, o que ela copia não é acusado", feito.returncode == 0 and avisos == so_o_vizinho,
                 f"{feito.stdout}{feito.stderr} {avisos}")

            # A foto ilegível: a cópia fica inteira e a falha é dita.
            digital.caminho_do_registro(produto).write_text("estragada", encoding="utf-8")
            codigo, texto = copiar("clara", "referencias/dono/foto.png", "nova/")
            caso("sem conseguir registrar, a cópia fica inteira", (direcao / "nova" / "foto.png").is_file()
                 and (direcao / "nova" / "foto.png").read_bytes() == imagem, texto)
            caso("sem conseguir registrar, sai com 1 e diz o que falhou", codigo == 1 and "copiei" in texto and "impressão digital" in texto, f"{codigo} {texto}")
        finally:
            os.chdir(antes)
            if casa_de_antes is None:
                os.environ.pop("DELTA11_PULSO_CASA", None)
            else:
                os.environ["DELTA11_PULSO_CASA"] = casa_de_antes


@contextlib.contextmanager
def produto_com_foto():
    """Um produto de mentira numa casa de mentira, com id, a porta do Codex e a foto gravada: (produto, imagem, digital)."""
    casa_de_antes, antes = os.environ.get("DELTA11_PULSO_CASA"), os.getcwd()
    with tempfile.TemporaryDirectory(prefix="testar-amostra-digital-") as pasta:
        base = Path(pasta).resolve()
        casa = base / "casa-de-mentira"
        casa.mkdir()
        (casa / ".pulso-de-mentira").write_text("", encoding="utf-8")
        os.environ["DELTA11_PULSO_CASA"] = str(casa)
        produto, _, imagem = montar(base)
        (produto / ".delta-11" / "motor").mkdir()
        (produto / ".delta-11" / "motor" / "VERSAO").write_text(json.dumps({"id": "ensaio-da-amostra", "portas": ["claude-code", "codex"]}), encoding="utf-8")
        (produto / ".codex").mkdir()
        (produto / ".codex" / "hooks.json").write_text("{}\n", encoding="utf-8")
        os.chdir(produto)
        try:
            sys.path.insert(0, str(MOTOR / "ganchos"))
            import impressao_digital as digital  # a mesma que a cópia usa
            digital.gravar_base(produto)
            yield produto, imagem, digital
        finally:
            os.chdir(antes)
            if casa_de_antes is None:
                os.environ.pop("DELTA11_PULSO_CASA", None)
            else:
                os.environ["DELTA11_PULSO_CASA"] = casa_de_antes


def casos_do_aviso_que_nao_se_cala() -> None:
    """Rodada de correção da issue #26: a cópia nunca transforma em "bom" um conteúdo que a foto acusa."""
    amostras = ".delta-11/luz/amostras/"

    def acusados(digital, produto) -> list[str]:
        return sorted(aviso.removeprefix(amostras) for aviso in digital.comparar(produto))

    def preparar(produto, *origens: str) -> None:
        """Duas direções (`clara` e `escura`) com `a.html` e `b.html`, levadas pela própria cópia (entram na foto)."""
        for direcao in ("clara", "escura"):
            for nome in ("a.html", "b.html"):
                (produto / "referencias" / f"{direcao}-{nome}").write_text(f"{direcao} {nome}\n", encoding="utf-8")
                amostra.copiar(produto, direcao, f"referencias/{direcao}-{nome}", nome)

    def estragar(produto, nome: str = "clara/a.html") -> Path:
        arquivo = produto / amostras / nome
        arquivo.write_text("ADULTERADO\n", encoding="utf-8")
        return arquivo

    with produto_com_foto() as (produto, _, digital):
        preparar(produto)
        estragar(produto)
        codigo, texto = amostra.copiar(produto, "clara", amostras + "clara/a.html")
        caso("(a) o adulterado copiado sobre si mesmo continua acusado", acusados(digital, produto) == ["clara/a.html mudou"], acusados(digital, produto))
        caso("(a) e a saída diz que não registrou", codigo == 0 and "não registrei" in texto and "clara/a.html" in texto, f"{codigo} {texto}")
        codigo, texto = amostra.copiar(produto, "clara", amostras + "clara")
        caso("(b) a direção inteira sobre ela mesma continua acusando o adulterado", acusados(digital, produto) == ["clara/a.html mudou"], acusados(digital, produto))

    with produto_com_foto() as (produto, _, digital):
        preparar(produto)
        estragar(produto)
        amostra.copiar(produto, "clara", amostras + "clara/a.html", "b.html")
        amostra.copiar(produto, "clara", amostras + "clara/b.html", "a.html")
        caso("(c) em dois passos (a para b, b para a), os dois acusados", acusados(digital, produto) == ["clara/a.html mudou", "clara/b.html mudou"],
             acusados(digital, produto))

    with produto_com_foto() as (produto, _, digital):
        preparar(produto)
        estragar(produto)
        amostra.copiar(produto, "nova", amostras + "clara/a.html")
        caso("o adulterado levado para um lugar novo é acusado lá também", acusados(digital, produto) == ["clara/a.html mudou", "nova/a.html mudou"],
             acusados(digital, produto))
        amostra.copiar(produto, "clara", amostras + "nova/a.html")
        caso("e a volta do lugar novo não cala o primeiro", "clara/a.html mudou" in acusados(digital, produto), acusados(digital, produto))

    with produto_com_foto() as (produto, _, digital):
        preparar(produto)
        codigo, texto = amostra.copiar(produto, "nova", amostras + "clara/a.html")
        caso("(d) origem boa de dentro das amostras vai para outra direção registrada", codigo == 0 and "não registrei" not in texto
             and amostras + "nova/a.html" in digital.ler_registro(produto)["arquivos"] and acusados(digital, produto) == [], f"{texto} {acusados(digital, produto)}")
        estragar(produto)
        codigo, texto = amostra.copiar(produto, "clara", "referencias/clara-a.html", "a.html")
        caso("(e) a origem de fora conserta o adulterado e registra", codigo == 0 and "não registrei" not in texto and acusados(digital, produto) == [],
             f"{texto} {acusados(digital, produto)}")

        # De dentro das amostras e fora da foto (escrito sem passar pela cópia nem pela trava): não se registra, e o aviso que isso deixa é dito.
        (produto / amostras / "clara" / "solto.html").write_text("sem marca\n", encoding="utf-8")
        codigo, texto = amostra.copiar(produto, "nova", amostras + "clara/solto.html")
        caso("origem fora da foto: o destino novo não é registrado", codigo == 0 and
             amostras + "nova/solto.html" not in digital.ler_registro(produto)["arquivos"] and acusados(digital, produto) == [], f"{texto} {acusados(digital, produto)}")
        codigo, texto = amostra.copiar(produto, "escura", amostras + "clara/solto.html", "a.html")
        caso("origem fora da foto por cima de um arquivo da foto: acusado, e a saída diz", acusados(digital, produto) == ["escura/a.html mudou"]
             and "não registrei" in texto, f"{texto} {acusados(digital, produto)}")

        # Do commit: o conteúdo vem do histórico (o conserto pelo git registra), mas não o que o disco tem e a foto acusa.
        git(produto, "add", "-f", amostras + "clara/a.html")
        git(produto, "commit", "-q", "-m", "a direção")
        estragar(produto)
        codigo, texto = amostra.copiar(produto, "clara", f"HEAD:{amostras}clara/a.html", "a.html")
        caso("o conserto pelo commit registra", "clara/a.html mudou" not in acusados(digital, produto), f"{texto} {acusados(digital, produto)}")
        estragar(produto)
        git(produto, "commit", "-q", "-a", "-m", "o adulterado no commit")
        codigo, texto = amostra.copiar(produto, "clara", f"HEAD:{amostras}clara/a.html", "a.html")
        caso("o adulterado que está no disco, trazido do commit, continua acusado", "clara/a.html mudou" in acusados(digital, produto), acusados(digital, produto))

    # Outra caixa de letra no caminho da origem (o disco do Mac e o do Windows não distinguem).
    with produto_com_foto() as (produto, _, digital):
        preparar(produto)
        estragar(produto)
        if (produto / ".DELTA-11").exists():
            amostra.copiar(produto, "clara", ".Delta-11/luz/amostras/clara/a.html")
            caso("a origem escrita com outra caixa não cala o aviso", acusados(digital, produto) == ["clara/a.html mudou"], acusados(digital, produto))

    # A queda por erro no meio: o que já foi gravado entra na foto.
    with produto_com_foto() as (produto, _, digital):
        (produto / "lote").mkdir()
        for nome in ("a.txt", "b.txt"):
            (produto / "lote" / nome).write_text(nome, encoding="utf-8")
        escrever_de_verdade = Path.write_bytes

        def disco_cheio(arquivo, dados):
            if arquivo.name == "b.txt":
                raise OSError("disco cheio")
            return escrever_de_verdade(arquivo, dados)

        Path.write_bytes = disco_cheio
        try:
            amostra.copiar(produto, "clara", "lote")
            erro = None
        except OSError as achado:
            erro = achado
        finally:
            Path.write_bytes = escrever_de_verdade
        marcas = digital.ler_registro(produto)["arquivos"]
        caso("a cópia que cai por erro registra o que já gravou", erro is not None and amostras + "clara/a.txt" in marcas
             and amostras + "clara/b.txt" not in marcas, f"{erro} {sorted(marcas)}")

    # Uma cópia grande registra em lotes: outra conversa que compara no meio não acusa o que já passou.
    with produto_com_foto() as (produto, _, digital):
        (produto / "lote").mkdir()
        for numero in range(25):
            (produto / "lote" / f"{numero:02d}.txt").write_text(str(numero), encoding="utf-8")
        digital.gravar_base(produto)
        escrever_de_verdade, no_meio = Path.write_bytes, []

        def olhar_no_meio(arquivo, dados):
            if arquivo.name == "24.txt":
                no_meio.extend(n for n in range(20) if amostras + f"clara/{n:02d}.txt" not in digital.ler_registro(produto)["arquivos"])
                no_meio.append("olhei")
            return escrever_de_verdade(arquivo, dados)

        Path.write_bytes = olhar_no_meio
        try:
            amostra.copiar(produto, "clara", "lote")
        finally:
            Path.write_bytes = escrever_de_verdade
        caso("no meio de uma cópia grande, os primeiros já estão registrados", no_meio == ["olhei"], no_meio)

    # Depois de uma falha de registro, o mesmo comando registra.
    with produto_com_foto() as (produto, _, digital):
        registrar_de_verdade = digital.registrar_gravados_pelo_motor

        def falhar(*_):
            raise TimeoutError("a foto da impressão digital está ocupada")

        digital.registrar_gravados_pelo_motor = falhar
        try:
            primeiro = amostra.copiar(produto, "clara", "referencias/dono/foto.png")
        finally:
            digital.registrar_gravados_pelo_motor = registrar_de_verdade
        segundo = amostra.copiar(produto, "clara", "referencias/dono/foto.png")
        caso("(f) depois de uma falha de registro, o mesmo comando registra", primeiro[0] == 1 and segundo[0] == 0 and
             amostras + "clara/foto.png" in digital.ler_registro(produto)["arquivos"], f"{primeiro} {segundo}")

    # A foto presa (tranca ocupada, ou pasta sem gravação, como dentro do cercado): a cópia grande espera por ela uma vez só.
    with produto_com_foto() as (produto, _, digital):
        (produto / "lote").mkdir()
        for numero in range(25):
            (produto / "lote" / f"{numero:02d}.txt").write_text(str(numero), encoding="utf-8")
        registrar_de_verdade, chamadas = digital.registrar_gravados_pelo_motor, []

        def presa(*_):
            chamadas.append(1)
            raise TimeoutError("a foto da impressão digital está ocupada")

        digital.registrar_gravados_pelo_motor = presa
        try:
            codigo, texto = amostra.copiar(produto, "clara", "lote")
        finally:
            digital.registrar_gravados_pelo_motor = registrar_de_verdade
        caso("com a foto presa, a cópia grande espera uma vez só e sai com 1 e a mensagem", len(chamadas) == 1 and codigo == 1
             and "não consegui registrar" in texto, f"{len(chamadas)} {codigo}")

    # A porta do Codex ativa, mas ainda sem foto: a cópia de sempre, sem falha e sem criar foto.
    with produto_com_foto() as (produto, _, digital):
        digital.caminho_do_registro(produto).unlink()
        codigo, texto = amostra.copiar(produto, "clara", "referencias/dono/foto.png")
        caso("com a porta do Codex e sem foto, a cópia sai com 0 e sem falha", codigo == 0 and "impressão digital" not in texto, f"{codigo} {texto}")
        arquivo = produto / ".delta-11" / "luz" / "amostras" / "clara" / "foto.png"
        try:
            digital.registrar_gravados_pelo_motor(produto, {arquivo: digital.hash_de(arquivo)})
            erro = None
        except Exception as achado:
            erro = achado
        caso("com a porta do Codex e sem foto, o registro em si não faz nada nem falha", erro is None, erro)
        caso("com a porta do Codex e sem foto, nenhuma foto nasce", not digital.caminho_do_registro(produto).exists())

    # Acento composto (NFC) contra decomposto (NFD): o Mac guarda como recebeu e acha pelas duas formas; o Linux distingue.
    nfc, nfd = unicodedata.normalize("NFC", "início.txt"), unicodedata.normalize("NFD", "início.txt")
    for na_foto, pedido, nome_do_caso in ((nfd, nfc, "foto em NFD e destino em NFC"), (nfc, nfd, "foto em NFC e destino em NFD")):
        with produto_com_foto() as (produto, _, digital):
            (produto / "referencias" / "velho.txt").write_text("velho\n", encoding="utf-8")
            (produto / "referencias" / "novo.txt").write_text("novo\n", encoding="utf-8")
            amostra.copiar(produto, "clara", "referencias/velho.txt", na_foto)
            if not (produto / amostras / "clara" / pedido).exists():
                print(f"(pulado, o disco distingue as duas formas do acento: {nome_do_caso})")
                continue
            amostra.copiar(produto, "clara", "referencias/novo.txt", pedido)
            caso(f"acento: {nome_do_caso}, sem alarme falso", digital.comparar(produto) == [], digital.comparar(produto))


def casos_da_volta_pela_copia() -> None:
    """Rodada 2: tirar o conteúdo estranho do lugar e trazê-lo de volta pela cópia não cala o aviso."""
    amostras = ".delta-11/luz/amostras/"
    alvo_rel = amostras + "clara/a.html"

    def acusados(digital, produto) -> list[str]:
        return sorted(aviso.removeprefix(amostras) for aviso in digital.comparar(produto))

    def preparar(produto) -> Path:
        (produto / "referencias" / "original.html").write_text("original\n", encoding="utf-8")
        amostra.copiar(produto, "clara", "referencias/original.html", "a.html")
        arquivo = produto / alvo_rel
        arquivo.write_text("ADULTERADO\n", encoding="utf-8")
        return arquivo

    def por_fora(produto, arquivo) -> str:
        shutil.copy(arquivo, produto.parent / "montagem" / "fora.html")
        return str(produto.parent / "montagem" / "fora.html")

    def por_referencias(produto, arquivo) -> str:
        shutil.copy(arquivo, produto / "referencias" / "x.html")
        return "referencias/x.html"

    def por_link_duro(produto, arquivo) -> str:
        os.link(arquivo, produto / "referencias" / "duro.html")
        return "referencias/duro.html"

    def por_copia_de_trabalho(produto, arquivo) -> str:
        pasta = produto / ".claude" / "worktrees" / "w"
        pasta.mkdir(parents=True)
        shutil.copy(arquivo, pasta / "a.html")
        return ".claude/worktrees/w/a.html"

    def por_commit_de_outro_caminho(produto, arquivo) -> str:
        shutil.copy(arquivo, produto / "referencias" / "x.html")
        git(produto, "add", "referencias/x.html")
        git(produto, "commit", "-q", "-m", "o adulterado por outro caminho")
        return "HEAD:referencias/x.html"

    def mudando_de_lugar(produto, arquivo) -> str:
        shutil.move(str(arquivo), str(produto.parent / "montagem" / "levado.html"))
        return str(produto.parent / "montagem" / "levado.html")

    for nome, levar in (("pasta de fora", por_fora), ("referencias/", por_referencias), ("link duro", por_link_duro),
                        (".claude/worktrees", por_copia_de_trabalho), ("commit por outro caminho", por_commit_de_outro_caminho),
                        ("tirado do lugar e trazido", mudando_de_lugar)):
        with produto_com_foto() as (produto, _, digital):
            arquivo = preparar(produto)
            codigo, texto = amostra.copiar(produto, "clara", levar(produto, arquivo), "a.html")
            caso(f"volta por {nome}: o aviso continua", acusados(digital, produto) == ["clara/a.html mudou"], f"{codigo} {texto} {acusados(digital, produto)}")
            caso(f"volta por {nome}: a saída diz o que fazer para curar", "não registrei" in texto and "ATLAS" in texto and "sim do dono" in texto, texto)
            codigo, texto = amostra.copiar(produto, "clara", "referencias/original.html", "a.html")
            caso(f"volta por {nome}: o original copiado por cima cura", codigo == 0 and acusados(digital, produto) == [], f"{texto} {acusados(digital, produto)}")

    # A foto só aceita a cópia por cima de um arquivo que estava limpo, ou que volta a ser o que ela já conhece (como nos conferidores de
    # integridade, em que a referência só muda por um ato explícito): sobre um arquivo já acusado, outro conteúdo não cala o aviso.
    def lixo_por_cima(produto, arquivo):
        (produto / "referencias" / "x.html").write_text("ADULTERADO\n", encoding="utf-8")
        arquivo.write_text("lixo qualquer\n", encoding="utf-8")
        return "referencias/x.html"

    def commit_e_disco_mudado_de_novo(produto, arquivo):
        arquivo.write_text("ADULTERADO\n", encoding="utf-8")
        git(produto, "add", "-f", amostras + "clara/a.html")
        git(produto, "commit", "-q", "-m", "o adulterado")
        arquivo.write_text("lixo qualquer\n", encoding="utf-8")
        return f"HEAD:{amostras}clara/a.html"

    def apagado_e_trazido_do_commit(produto, arquivo):
        arquivo.write_text("ADULTERADO\n", encoding="utf-8")
        git(produto, "add", "-f", amostras + "clara/a.html")
        git(produto, "commit", "-q", "-m", "o adulterado")
        arquivo.unlink()
        return f"HEAD:{amostras}clara/a.html"

    for nome, levar in (("lixo por cima", lixo_por_cima), ("commit com o disco mudado de novo", commit_e_disco_mudado_de_novo),
                        ("apagado e trazido do commit", apagado_e_trazido_do_commit)):
        with produto_com_foto() as (produto, _, digital):
            arquivo = preparar(produto)
            codigo, texto = amostra.copiar(produto, "clara", levar(produto, arquivo), "a.html")
            caso(f"{nome}: o aviso continua", acusados(digital, produto) == ["clara/a.html mudou"], f"{codigo} {texto} {acusados(digital, produto)}")
            caso(f"{nome}: a saída diz o que fazer para curar", "não registrei" in texto and "sim do dono" in texto, texto)
            codigo, texto = amostra.copiar(produto, "clara", "referencias/original.html", "a.html")
            caso(f"{nome}: o original copiado por cima cura", codigo == 0 and acusados(digital, produto) == [], f"{texto} {acusados(digital, produto)}")

    # O preço aceito: depois de uma falha de registro sobre um arquivo da foto, repetir não cura, e a mensagem diz o que fazer.
    with produto_com_foto() as (produto, _, digital):
        preparar(produto)
        amostra.copiar(produto, "clara", "referencias/original.html", "a.html")  # começa limpo: a falha é a da própria cópia
        (produto / "referencias" / "novo.html").write_text("versão nova\n", encoding="utf-8")
        registrar_de_verdade = digital.registrar_gravados_pelo_motor

        def falhar(*_):
            raise TimeoutError("a foto da impressão digital está ocupada")

        digital.registrar_gravados_pelo_motor = falhar
        try:
            primeiro = amostra.copiar(produto, "clara", "referencias/novo.html", "a.html")
        finally:
            digital.registrar_gravados_pelo_motor = registrar_de_verdade
        segundo = amostra.copiar(produto, "clara", "referencias/novo.html", "a.html")
        caso("a mensagem da falha de registro diz como curar", primeiro[0] == 1 and "sim do dono" in primeiro[1], primeiro)
        caso("repetir sobre arquivo da foto mantém o aviso e diz como curar", "sim do dono" in segundo[1] and acusados(digital, produto) == ["clara/a.html mudou"],
             f"{segundo} {acusados(digital, produto)}")

    # O nome que só difere na caixa não existe (disco que distingue maiúsculas): sem erro.
    with produto_com_foto() as (produto, _, digital):
        preparar(produto)
        marcas = digital.ler_registro(produto)["arquivos"]
        pedido = amostras + "clara/A.html"
        de_verdade = os.stat

        def nao_existe(caminho, *resto, **opcoes):
            if str(caminho).endswith("clara/A.html"):
                raise FileNotFoundError("só difere na caixa")
            return de_verdade(caminho, *resto, **opcoes)

        os.stat = nao_existe
        try:
            achado = digital.chave_na_foto(produto, marcas, pedido)
        except OSError as erro:
            achado = erro
        finally:
            os.stat = de_verdade
        caso("o nome que só difere na caixa e não existe não derruba a cópia", achado == pedido, repr(achado))


def casos_do_sumido_com_outro_nome() -> None:
    """Rodada 3: a foto acusa que um arquivo sumiu; recriar o nome em outra caixa ou com o acento na outra forma não cala o aviso. No disco que
    distingue a escrita, são dois arquivos: a cópia do nome novo entra normal na foto e o aviso do sumido fica."""
    amostras = ".delta-11/luz/amostras/clara/"
    nfc, nfd = unicodedata.normalize("NFC", "início.html"), unicodedata.normalize("NFD", "início.html")
    for rotulo, sumido, outro, sem_destino in (("caixa no destino", "a.html", "A.html", False), ("caixa na origem, sem destino", "a.html", "A.html", True),
                                               ("acento NFD por NFC", nfc, nfd, False), ("acento NFC por NFD", nfd, nfc, False)):
        with produto_com_foto() as (produto, _, digital):
            (produto / "referencias" / "certo.html").write_text("certo\n", encoding="utf-8")
            (produto / "referencias" / "troca").mkdir()
            (produto / "referencias" / "troca" / outro).write_text("outro\n", encoding="utf-8")
            amostra.copiar(produto, "clara", "referencias/certo.html", sumido)
            (produto / amostras / sumido).unlink()
            antes = digital.comparar(produto)
            codigo, texto = amostra.copiar(produto, "clara", f"referencias/troca/{outro}", "" if sem_destino else outro)
            depois = digital.comparar(produto)
            mesmo_arquivo = (produto / amostras / sumido).exists()  # o disco trata as duas escritas como o mesmo arquivo?
            caso(f"sumido, {rotulo}: o aviso continua", codigo == 0 and antes == [f"{amostras}{sumido} sumiu"] and bool(depois),
                 f"{codigo} {antes} {depois} {texto}")
            if mesmo_arquivo:
                caso(f"sumido, {rotulo}: a saída avisa", "não registrei" in texto, texto)
                amostra.copiar(produto, "clara", "referencias/certo.html", sumido)
                caso(f"sumido, {rotulo}: o original copiado por cima cura", digital.comparar(produto) == [], digital.comparar(produto))
            else:
                caso(f"sumido, {rotulo}: o nome novo entra normal na foto", depois == antes and "ATENÇÃO" not in texto, f"{depois} {texto}")
    with produto_com_foto() as (produto, _, digital):
        (produto / "referencias" / "certo.html").write_text("certo\n", encoding="utf-8")
        amostra.copiar(produto, "clara", "referencias/certo.html", "a.html")
        (produto / amostras / "a.html").unlink()
        codigo, texto = amostra.copiar(produto, "clara", "referencias/certo.html", "A.html")
        caso("sumido, o mesmo conteúdo de volta em outra caixa: sem aviso de recusa", codigo == 0 and "ATENÇÃO" not in texto, f"{texto} {digital.comparar(produto)}")


def casos_do_segredo_pelo_nome() -> None:
    """Rodada 2: o segredo e o motor não saem, seja qual for a escrita do nome (a cópia é a única barreira)."""
    # Pelo texto, nos três sistemas: as escritas que o Windows aceita para o mesmo arquivo.
    for partes in ((".ENV",), (".Env.Local",), (".env.",), (".env ",), (".env::$DATA",), (".env:fluxo",), ("ENV~1",), ("ENV~1.LOC",),
                   ("sub\\.env",), (".env.produc\u0327a\u0303o",), (".DELTA-11", "Cofre", "chave"), (".delta-11.", "cofre ", "chave"),
                   (".delta-11\\cofre\\chave",), ("DELTA-~1", "cofre", "chave"), (".GIT", "config"), (".git.", "config"), ("GIT~1", "config"),
                   (".CLAUDE", "settings.json"), ("CLAUDE~1", "settings.json"), (".delta-11", "luz", "amostras", "x", ".ENV"),
                   ("ENV~1.PRO",), ("ENV~2.DEV",), ("env~1.bak",)):
        caso(f"recusa o nome {'/'.join(partes)!r}", bool(amostra.proibido(partes)), "passou")
    for partes in (("env.png",), ("environment.css",), (".environment",), (".gitignore",), (".gitkeep",), ("meu.env",), ("a~1.png",),
                   ("referencias", "foto final.png"), ("env~1.png",), ("ENV~1.JPG",), ("git~1.png",),
                   ("claude~1.png",), ("env~2.woff2",), ("delta-~1.svg",), (".delta-11", "luz", "amostras", "clara", "a.html"), ("claude.md",), ("cofre", "chave")):
        caso(f"não recusa o nome legítimo {'/'.join(partes)!r}", not amostra.proibido(partes) and not amostra.segredo(partes), "recusado")

    with tempfile.TemporaryDirectory(prefix="testar-amostra-segredo-") as pasta:
        base = Path(pasta).resolve()
        produto, montagem, _ = montar(base)
        for rel, texto in ((".claude/settings.json", "{}\n"), ("sub/.ENV", "CHAVE=1\n"), ("legitimos/env.png", "a"), ("legitimos/a~1.png", "b"),
                           ("legitimos/environment.css", "c"), (".env.local", "CHAVE=2\n")):
            (produto / rel).parent.mkdir(parents=True, exist_ok=True)
            (produto / rel).write_text(texto, encoding="utf-8")
        antes = os.getcwd()
        os.chdir(produto)
        try:
            direcao = produto / ".delta-11" / "luz" / "amostras" / "clara"

            def recusado(origem: str, nome_do_caso: str) -> None:
                destino = f"r{len(list(direcao.glob('r*'))) if direcao.is_dir() else 0}/"
                codigo, texto = amostra.copiar(produto, "clara", origem, destino)
                caso(f"recusa {nome_do_caso}", codigo == 2 and not (direcao / destino).exists(), f"{codigo} {texto}")

            outras_escritas = [".ENV", ".Env.Local", ".DELTA-11/cofre/chave", ".Delta-11/cofre", ".GIT/config", ".CLAUDE/settings.json"]
            if os.name == "nt":
                outras_escritas += [".env.", ".env ", ".env::$DATA", "sub\\.ENV", ".git.\\config"]
                curto = subprocess.run(["cmd", "/c", f'for %I in ("{produto / ".env"}") do @echo %~sI'], capture_output=True, text=True).stdout.strip()
                if "~" in curto:
                    outras_escritas.append(curto)
            for origem in outras_escritas:
                if (produto / origem).exists():  # no disco que distingue maiúsculas, essa escrita é outro arquivo, que não existe
                    recusado(origem, f"`{origem}`")

            os.link(produto / ".env", produto / "referencias" / "inocente.txt")
            recusado("referencias/inocente.txt", "o link duro para o `.env`")
            os.link(produto / ".delta-11" / "cofre" / "chave", montagem / "nada.txt")
            recusado(str(montagem / "nada.txt"), "o link duro, no temporário, para o cofre")
            codigo, texto = amostra.copiar(produto, "duro", "referencias")
            caso("a pasta com link duro para o segredo vai sem ele", codigo == 0 and not (direcao.parent / "duro" / "inocente.txt").exists()
                 and (direcao.parent / "duro" / "dono" / "foto.png").is_file(), texto)
            for pasta_de_nome in ("objects", "node_modules"):
                (produto / "app" / pasta_de_nome).mkdir(parents=True)
                (produto / "app" / pasta_de_nome / ".env").write_text("CHAVE=4\n", encoding="utf-8")
                os.link(produto / "app" / pasta_de_nome / ".env", produto / "referencias" / f"de-{pasta_de_nome}.txt")
                recusado(f"referencias/de-{pasta_de_nome}.txt", f"o link duro para o `.env` dentro de uma pasta `{pasta_de_nome}`")
            if os.name != "nt":
                (produto / "config").mkdir()
                (produto / "config" / "producao.txt").write_text("CHAVE=3\n", encoding="utf-8")
                (produto / "sub" / ".env.producao").symlink_to(produto / "config" / "producao.txt")
                recusado("config/producao.txt", "o arquivo para onde um `.env` atalho aponta")

            codigo, texto = amostra.copiar(produto, "alheia", str(montagem / "outro-produto" / ".delta-11"))
            caso("a pasta `.delta-11` de outro produto no temporário vai sem o cofre", not (direcao.parent / "alheia" / "cofre").exists(), f"{codigo} {texto}")
            codigo, texto = amostra.copiar(produto, "legitima", "legitimos")
            caso("os nomes legítimos continuam passando", codigo == 0 and
                 sorted(p.name for p in (direcao.parent / "legitima").iterdir()) == ["a~1.png", "env.png", "environment.css"], texto)

            git(produto, "add", "-f", "sub/.ENV", ".claude/settings.json")
            git(produto, "commit", "-q", "-m", "segredo com outra caixa no histórico")
            codigo, texto = amostra.copiar(produto, "do-commit", "HEAD:sub")
            caso("do commit, o `.ENV` é pulado", not (direcao.parent / "do-commit" / ".ENV").exists(), texto)
            recusado("HEAD:.claude/settings.json", "o motor pelo commit")
        finally:
            os.chdir(antes)


def carregar_gancho(nome: str):
    especificacao = importlib.util.spec_from_file_location(nome.replace("-", "_") + "_do_ensaio", MOTOR / "ganchos" / f"{nome}.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def disco_distingue_a_caixa(pasta: Path) -> bool:
    """Pergunta ao disco, nunca ao nome do sistema: cria `a` e procura `A`."""
    (pasta / "prova-da-caixa").write_text("", encoding="utf-8")
    return not (pasta / "PROVA-DA-CAIXA").exists()


def casos_do_nome_e_do_apagar(caixa, produto: Path, copia: Path, nome: str, copias: list) -> None:
    """26/12: o nome diz sempre de que quadro e de que Destruidor é a cópia, e "apagada" só se diz da que saiu mesmo."""
    def chamar(funcao, dado: str) -> tuple[int, str]:
        tela, codigo = io.StringIO(), 0
        with contextlib.redirect_stdout(tela), contextlib.redirect_stderr(tela):
            try:
                funcao(produto, dado)
            except SystemExit as erro:
                codigo = erro.code if isinstance(erro.code, int) else 1
                tela.write("" if isinstance(erro.code, int) else str(erro.code))
        return codigo, tela.getvalue()

    numero = os.getpid()
    for ruim in (f"destruidor-{numero}", f"-destruidor-{numero}", "camada-6", "camada-6-destruidor", f"camada-6-front-{numero}", f"../camada-6-destruidor-{numero}",
                 "camada-6-destruidor-0", ""):
        codigo, texto = chamar(caixa.copia_de_ataque, ruim)
        caso(f"a cópia de ataque com o nome `{ruim}` é recusada, com o exemplo do nome certo", codigo != 0 and "camada-6-destruidor-3" in texto, texto)
    caso("o nome com maiúscula é o mesmo nome", caixa.pasta_da_copia_de_ataque(produto, nome.upper()) == copia, copia)
    comprida = "funcionalidade-" + "-".join(["recuperacao"] * 12)
    pastas = {caixa.pasta_da_copia_de_ataque(produto, f"{comprida}-destruidor-{n}").name for n in (1, 2)}
    caso("o quadro de nome comprido tem a cópia dele, com a pasta curta e sem dividir com o vizinho", len(pastas) == 2 and all(len(p) <= 90 for p in pastas), pastas)
    codigo, texto = chamar(caixa.apagar_copia_de_ataque, f"camada-5-destruidor-{numero}")
    caso("apagar uma cópia que não existe diz que ela não existe", codigo == 0 and "não há cópia de ataque" in texto and "apagada" not in texto, texto)

    # No Windows, o git grava os objetos só para leitura, e o sistema não os apaga assim. O ensaio põe a mesma recusa no `os.unlink`.
    apagar_de_verdade = os.unlink

    def apagar_como_o_windows(alvo, *, dir_fd=None):
        if not os.stat(alvo, dir_fd=dir_fd, follow_symlinks=False).st_mode & 0o200:
            raise PermissionError(13, "Access is denied", str(alvo))
        apagar_de_verdade(alvo, dir_fd=dir_fd) if dir_fd is not None else apagar_de_verdade(alvo)

    so_leitura = [a for a in (copia / ".git" / "objects").rglob("*") if a.is_file() and not a.stat().st_mode & 0o200]
    caso("o ensaio do Windows tem objetos do git só para leitura", bool(so_leitura), copia)
    os.unlink = apagar_como_o_windows
    try:
        codigo, texto = chamar(caixa.copia_de_ataque, nome)
        caso("montar de novo por cima da sua, com objetos só para leitura, funciona", codigo == 0 and (copia / "a.txt").is_file() and "pronta" in texto, texto)
        codigo, texto = chamar(caixa.apagar_copia_de_ataque, nome)
        caso("a cópia com objetos só para leitura é apagada", codigo == 0 and "apagada" in texto and not copia.exists(), texto)
    finally:
        os.unlink = apagar_de_verdade

    if os.name != "nt":  # as permissões de pasta e os atalhos do Mac e do Linux
        with tempfile.TemporaryDirectory(prefix="testar-apagar-") as fora:
            de_fora = Path(fora).resolve() / "de-fora.txt"
            de_fora.write_text("do dono\n", encoding="utf-8")
            de_fora.chmod(0o644)
            for o_que, alvo in (("um atalho para fora", de_fora), ("um atalho quebrado", de_fora.with_name("nao-existe"))):
                pasta = Path(fora).resolve() / "copia"
                (pasta / "so-leitura").mkdir(parents=True)
                (pasta / "so-leitura" / "atalho").symlink_to(alvo)
                (pasta / "so-leitura").chmod(0o500)
                saiu = caixa.apagar_pasta(pasta)
                caso(f"a cópia com {o_que} numa pasta só de leitura sai na primeira vez", saiu and not pasta.exists(), pasta)
                caso(f"apagar a cópia com {o_que} não muda a permissão do arquivo de fora",
                     de_fora.stat().st_mode & 0o777 == 0o644 and de_fora.read_text(encoding="utf-8") == "do dono\n", oct(de_fora.stat().st_mode))
            (pasta / "a" / "b" / "c").mkdir(parents=True)
            (pasta / "a" / "b" / "c" / "x.txt").write_text("x", encoding="utf-8")
            for fechada in (pasta / "a" / "b" / "c", pasta / "a" / "b", pasta / "a"):
                fechada.chmod(0)
            caso("a cópia com pastas fechadas umas dentro das outras sai na primeira vez", caixa.apagar_pasta(pasta) and not pasta.exists(), pasta)

            # A junção do Windows (o atalho de pasta) só aparece na marca do `lstat` antes do Python 3.12. O ensaio põe a marca numa pasta comum.
            class ComoJuncao:
                st_reparse_tag = 0xA0000003

                def __init__(self, st) -> None:
                    self.st = st

                def __getattr__(self, campo):
                    return getattr(self.st, campo)

            olhar_de_verdade, mudar_de_verdade, mexidas = os.lstat, os.chmod, []

            def olhar_como_o_windows(alvo, **mais):
                st = olhar_de_verdade(alvo, **mais)
                return ComoJuncao(st) if os.path.basename(os.fspath(alvo)) == "juncao" else st

            def mudar_e_contar(alvo, modo, **mais):
                mexidas.append(str(alvo))
                if os.path.basename(os.fspath(alvo)) == "de-outro-dono":
                    raise PermissionError(1, "Operation not permitted", str(alvo))
                mudar_de_verdade(alvo, modo, **mais)

            (pasta / "juncao" / "dentro").mkdir(parents=True)
            (pasta / "comum").mkdir()
            os.lstat, os.chmod = olhar_como_o_windows, mudar_e_contar
            try:
                saiu = caixa.apagar_pasta(pasta)
            finally:
                os.lstat, os.chmod = olhar_de_verdade, mudar_de_verdade
            caso("a limpeza não entra na junção do Windows nem muda a permissão dela", saiu and any("comum" in m for m in mexidas) and not any("juncao" in m for m in mexidas), mexidas)
            (pasta / "de-outro-dono").mkdir(parents=True)
            (pasta / "z" / "fechada").mkdir(parents=True)
            (pasta / "z" / "fechada" / "x.txt").write_text("x", encoding="utf-8")
            (pasta / "z" / "fechada").chmod(0)
            os.chmod = mudar_e_contar
            try:
                saiu = caixa.apagar_pasta(pasta)
            finally:
                os.chmod = mudar_de_verdade
            caso("a pasta que recusa a mudança de permissão não segura a limpeza do resto", saiu and not pasta.exists(), pasta)

    presa = copias[3][2]

    def nunca_apaga(alvo, *, dir_fd=None):
        raise PermissionError(13, "em uso", str(alvo))

    os.unlink = nunca_apaga
    try:
        for funcao, o_que in ((caixa.apagar_copia_de_ataque, "apagar"), (caixa.copia_de_ataque, "montar por cima de")):
            codigo, texto = chamar(funcao, copias[3][1])
            caso(f"{o_que} uma cópia presa por outro programa recusa e diz o que fazer", codigo != 0 and "feche" in texto and "apagada." not in texto and presa.exists(), texto)
    finally:
        os.unlink = apagar_de_verdade


def casos_dos_que_decidem_pelo_nome() -> None:
    """25/12: quem decide se um arquivo é de ambiente não pode errar por causa da caixa das letras, nem recusar à toa um nome legítimo."""
    segredos, caixa = carregar_gancho("segredos"), carregar_gancho("caixa-do-produto")
    for nomes in ((".ENV", ".Env.Local"), (".env", ".ENV.PRODUCTION")):
        with tempfile.TemporaryDirectory(prefix="testar-nomes-") as pasta:
            produto = Path(pasta).resolve() / "produto"
            produto.mkdir()
            for nome in nomes:
                (produto / nome).write_text(f"CHAVE_{len(nome)}=valor-de-mentira-{len(nome)}\n", encoding="utf-8")
            (produto / ".env.example").write_text("CHAVE=\n", encoding="utf-8")
            (produto / ".envrc").write_text("x\n", encoding="utf-8")
            achados = [a.name for a in segredos.arquivos_de_ambiente(produto)]
            caso(f"os arquivos de ambiente {nomes} são achados em qualquer caixa", sorted(achados) == sorted(nomes), achados)
            valores = segredos.valores_do_produto(produto)
            caso(f"os valores de {nomes} são mascarados", valores == {f"valor-de-mentira-{len(n)}" for n in nomes}, len(valores))
            sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            for passo in (["init", "-q"], ["add", "-A", "-f"], ["-c", "user.name=ensaio", "-c", "user.email=ensaio@exemplo.invalid", "commit", "-q", "-m", "x"]):
                subprocess.run(["git", "-C", str(produto), *passo], check=True, capture_output=True, env=sem_git)
            nome_da_copia = f"ensaio-{len(nomes[1])}-destruidor-{os.getpid()}"
            copia = caixa.pasta_da_copia_de_ataque(produto, nome_da_copia)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    caixa.copia_de_ataque(produto, nome_da_copia)
                ficaram = sorted(a.name for a in copia.iterdir() if a.name.lower().startswith(".env"))
            finally:
                caixa.apagar_pasta(copia)
            caso(f"a cópia de ataque não leva {nomes}, e leva o exemplo", ficaram == [".env.example", ".envrc"], ficaram)

    # A cópia de ataque fica no temporário do computador, que é um só: nem outro quadro nem outro produto apaga a de ninguém.
    with tempfile.TemporaryDirectory(prefix="testar-ataques-") as pasta:
        sem_git = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        produtos = [Path(pasta).resolve() / nome / "produto" for nome in ("um", "dois")]
        for produto in produtos:
            produto.mkdir(parents=True)
            (produto / "a.txt").write_text(produto.parent.name, encoding="utf-8")
            for passo in (["init", "-q"], ["add", "-A"], ["-c", "user.name=ensaio", "-c", "user.email=ensaio@exemplo.invalid", "commit", "-q", "-m", "x"]):
                subprocess.run(["git", "-C", str(produto), *passo], check=True, capture_output=True, env=sem_git)
        nomes_das_copias = (f"camada-6-destruidor-{os.getpid()}", f"funcionalidade-recuperacao-de-carrinho-destruidor-{os.getpid()}")
        copias = []
        try:
            for produto in produtos:
                for nome in nomes_das_copias:
                    tela = io.StringIO()
                    with contextlib.redirect_stdout(tela):
                        caixa.copia_de_ataque(produto, nome)
                    copias.append((produto, nome, Path(tela.getvalue().split(": ", 1)[1].split(" (rode", 1)[0])))
            caso("duas cópias de ataque nunca dividem a pasta, nem entre quadros nem entre produtos", len({c for *_, c in copias}) == 4, copias)
            caso("montar a de um não apaga a do outro", all((c / "a.txt").is_file() and (c / "a.txt").read_text(encoding="utf-8") == p.parent.name for p, _, c in copias), copias)
            caso("a caixa e a esteira reconhecem a pasta como cópia de ataque", all(caixa.e_copia_de_ataque(c) and c.name.startswith("delta11-ataque-") for *_, c in copias), copias)
            for i, (produto, nome, copia) in enumerate(copias):
                (copia / ".delta-11" / "esteira" / "x.log").write_text(f"relato-{i}\n", encoding="utf-8")
            lidos = []
            for produto, nome, _ in copias:
                tela = io.StringIO()
                with contextlib.redirect_stdout(tela):
                    caixa.relato_da_copia(produto, nome)
                lidos.append(tela.getvalue().split()[-1])
            caso("cada um lê o relato da sua", lidos == [f"relato-{i}" for i in range(4)], lidos)
            with contextlib.redirect_stdout(io.StringIO()):
                caixa.apagar_copia_de_ataque(produtos[0], nomes_das_copias[0])
            caso("apagar tira só a sua", [c.exists() for *_, c in copias] == [False, True, True, True], copias)
            casos_do_nome_e_do_apagar(caixa, produtos[1], copias[2][2], nomes_das_copias[0], copias)
        except (SystemExit, AttributeError) as erro:
            caso("as cópias de ataque de quadros e produtos diferentes convivem", False, repr(erro))
        finally:
            for *_, copia in copias:
                if caixa.e_copia_de_ataque(copia):
                    caixa.apagar_pasta(copia)

    # A issue da rodada 3: um nome com `~1` que a listagem da pasta mostra é o nome de verdade de um arquivo, não um nome curto do Windows.
    with tempfile.TemporaryDirectory(prefix="testar-til-") as pasta:
        produto, _, _ = montar(Path(pasta).resolve())
        (produto / "til").mkdir()
        legitimos = ("env~1.txt", "env~1.zip", "env~1.md", "env~2", "git~1", "env~1.png")
        for nome in legitimos:
            (produto / "til" / nome).write_text(nome, encoding="utf-8")
        (produto / "git~1.d").mkdir()
        (produto / "claude~1").mkdir()
        (produto / "claude~1" / "a.txt").write_text("a", encoding="utf-8")
        antes = os.getcwd()
        os.chdir(produto)
        try:
            for nome in legitimos:
                codigo, texto = amostra.copiar(produto, "til", f"til/{nome}")
                caso(f"copia `til/{nome}`, que a listagem da pasta mostra com este nome", codigo == 0, texto)
            codigo, texto = amostra.copiar(produto, "til-pasta", "til")
            caso("copia a pasta inteira sem pular nenhum", codigo == 0 and "Pulei" not in texto, texto)
            codigo, texto = amostra.copiar(produto, "til-raiz", "claude~1/a.txt")
            caso("uma pasta que se chama mesmo `claude~1` não é a do motor", codigo == 0, texto)
            for nome in ("ENV~1", "til/env~3.txt"):
                codigo, texto = amostra.copiar(produto, "til", nome)
                caso(f"`{nome}`, que não existe, segue recusado", codigo == 2, texto)
            (produto / "til" / "git~1").unlink()  # o próprio git recusa guardar este nome
            subprocess.run(["git", "-C", str(produto), "add", "-f", "til"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(produto), "-c", "user.name=ensaio", "-c", "user.email=ensaio@exemplo.invalid", "commit", "-q", "-m", "til"],
                           check=True, capture_output=True)
            codigo, texto = amostra.copiar(produto, "til-do-commit", "HEAD:til")
            caso("do commit, os nomes com `~1` também são os de verdade", codigo == 0 and "Pulei" not in texto, texto)
        finally:
            os.chdir(antes)
        # O nome curto de verdade não aparece na listagem: a recusa continua, mesmo que o disco o abra.
        listar_de_verdade = os.listdir
        os.listdir = lambda onde=".": [n for n in listar_de_verdade(onde) if n != "env~1.txt"]
        os.chdir(produto)
        try:
            codigo, texto = amostra.copiar(produto, "til-escondido", "til/env~1.txt")
        finally:
            os.listdir = listar_de_verdade
            os.chdir(antes)
        caso("o que abre com um nome `~1` que a listagem não mostra segue recusado", codigo == 2, texto)


def casos_da_troca_na_hora_da_leitura() -> None:
    """25/12: entre olhar que arquivo é e ler o conteúdo, o nome pode passar a ser outro arquivo. A cópia lê o arquivo que ela mesma conferiu."""
    if os.name == "nt":
        return  # criar atalho pede permissão de administrador
    with tempfile.TemporaryDirectory(prefix="testar-troca-") as pasta:
        produto, _, _ = montar(Path(pasta).resolve())
        (produto / "comum.txt").write_text("comum\n", encoding="utf-8")
        juntar_de_verdade = amostra.destino_dentro

        def trocar_no_meio(direcao, relativo):  # roda depois de a origem ser aceita e antes de ela ser lida
            (produto / "comum.txt").unlink()
            os.link(produto / ".env", produto / "comum.txt")
            return juntar_de_verdade(direcao, relativo)

        amostra.destino_dentro = trocar_no_meio
        antes = os.getcwd()
        os.chdir(produto)
        try:
            codigo, texto = amostra.copiar(produto, "troca", "comum.txt")
        finally:
            amostra.destino_dentro = juntar_de_verdade
            os.chdir(antes)
        chegou = produto / ".delta-11" / "luz" / "amostras" / "troca" / "comum.txt"
        caso("a origem trocada pelo `.env` depois de aceita não é copiada", codigo == 2 and not chegou.exists(), (codigo, chegou.exists()))


def copiar_com_limite(produto: Path, direcao: str, origem: str, cano: Path) -> tuple[int, str] | None:
    """A cópia com hora para acabar: None se ela ficou presa. `cano` é o arquivo especial que a prenderia; no fim ele é solto, para o teste não ficar preso junto."""
    resultado: list = []
    copia = threading.Thread(target=lambda: resultado.append(amostra.copiar(produto, direcao, origem)), daemon=True)
    copia.start()
    copia.join(5)
    if not copia.is_alive():
        return resultado[0] if resultado else (-1, "a cópia caiu")
    with contextlib.suppress(OSError):
        os.close(os.open(cano, os.O_WRONLY | os.O_NONBLOCK))
    copia.join(5)
    return None


def casos_do_arquivo_que_nao_e_comum() -> None:
    """25/12: abrir um cano (FIFO) em que ninguém escreve espera para sempre. A cópia só abre o que é arquivo comum, e nunca espera."""
    if not hasattr(os, "mkfifo"):
        return  # o Windows não tem cano dentro de uma pasta
    with tempfile.TemporaryDirectory(prefix="testar-cano-") as pasta:
        produto, _, _ = montar(Path(pasta).resolve())
        amostras = produto / ".delta-11" / "luz" / "amostras"
        antes = os.getcwd()
        os.chdir(produto)
        try:
            (produto / "com-cano").mkdir()
            (produto / "com-cano" / "comum.txt").write_text("comum\n", encoding="utf-8")
            cano = produto / "com-cano" / "cano.txt"
            os.mkfifo(cano)
            feito = copiar_com_limite(produto, "pasta-com-cano", "com-cano", cano)
            caso("uma pasta com um cano dentro não prende a cópia: o comum chega, e o cano é dito como não copiado",
                 feito is not None and feito[0] == 0 and (amostras / "pasta-com-cano/comum.txt").is_file() and "cano.txt" in feito[1]
                 and not (amostras / "pasta-com-cano/cano.txt").exists(), feito)
            os.mkfifo(produto / "sozinho.txt")
            feito = copiar_com_limite(produto, "so-o-cano", "sozinho.txt", produto / "sozinho.txt")
            caso("um cano pedido direto é recusado, sem prender", feito is not None and feito[0] == 2 and "arquivo comum" in feito[1], feito)
            trocado = produto / "trocado.txt"
            trocado.write_text("comum\n", encoding="utf-8")
            juntar_de_verdade = amostra.destino_dentro

            def trocar_por_um_cano(direcao, relativo):  # roda depois de a origem ser aceita e antes de ela ser lida
                trocado.unlink()
                os.mkfifo(trocado)
                return juntar_de_verdade(direcao, relativo)

            amostra.destino_dentro = trocar_por_um_cano
            try:
                feito = copiar_com_limite(produto, "trocado", "trocado.txt", trocado)
            finally:
                amostra.destino_dentro = juntar_de_verdade
            caso("o arquivo comum trocado por um cano na hora da leitura é recusado, sem prender", feito is not None and feito[0] == 2, feito)
        finally:
            os.chdir(antes)


def casos_da_amostra_gravada_inteira() -> None:
    """25/12: uma falha no meio da cópia não estraga a amostra que já estava lá."""
    with tempfile.TemporaryDirectory(prefix="testar-inteira-") as pasta:
        produto, _, _ = montar(Path(pasta).resolve())
        (produto / "folha.txt").write_text("a primeira\n", encoding="utf-8")
        chegou = produto / ".delta-11" / "luz" / "amostras" / "inteira" / "folha.txt"
        antes, gravar_de_verdade = os.getcwd(), Path.write_bytes
        os.chdir(produto)

        def disco_cheio(arquivo, dados):
            if arquivo.name == "folha.txt":
                gravar_de_verdade(arquivo, dados[: len(dados) // 2])
                raise OSError(28, "disco cheio")
            return gravar_de_verdade(arquivo, dados)

        try:
            amostra.copiar(produto, "inteira", "folha.txt")
            (produto / "folha.txt").write_text("a segunda, maior que a primeira\n", encoding="utf-8")
            Path.write_bytes = disco_cheio
            try:
                with contextlib.suppress(OSError):
                    amostra.copiar(produto, "inteira", "folha.txt")
            finally:
                Path.write_bytes = gravar_de_verdade
        finally:
            os.chdir(antes)
        caso("com o disco cheio no meio, a amostra de antes fica inteira", chegou.read_bytes() == b"a primeira" + os.linesep.encode(), chegou.read_bytes())


def casos_da_pasta_que_nao_se_deixa_olhar() -> None:
    """Uma pasta sem licença pode guardar um segredo que a cópia não viu: o arquivo de mais de um nome deixa de ser dado como livre. O resto não muda."""
    if os.name == "nt" or os.geteuid() == 0:
        print("(pulado, aqui a licença da pasta não fecha a leitura: a pasta que não se deixa olhar)")
        return
    with tempfile.TemporaryDirectory(prefix="testar-amostra-fechada-") as pasta:
        produto, montagem, _ = montar(Path(pasta).resolve())
        (produto / "referencias" / "gemeo.txt").write_text("comum\n", encoding="utf-8")
        os.link(produto / "referencias" / "gemeo.txt", produto / "referencias" / "outro-gemeo.txt")
        cofre = produto / ".delta-11" / "cofre"
        os.link(cofre / "chave", montagem / "nada.txt")
        antes = os.getcwd()
        os.chdir(produto)
        try:
            codigo, texto = amostra.copiar(produto, "aberta", "referencias")
            caso("com tudo legível, a cópia leva o arquivo comum de dois nomes", codigo == 0 and "gemeo.txt" not in texto, texto)
            for modo, qual in ((0o000, "que não se lista"), (0o400, "que se lista e não se abre")):
                cofre.chmod(modo)
                try:
                    do_cofre = amostra.copiar(produto, "clara", str(montagem / "nada.txt"))
                    comum = amostra.copiar(produto, "clara", "referencias/gemeo.txt")
                    de_um_nome = amostra.copiar(produto, "clara", "referencias/dono/inicio.html")
                    da_pasta = amostra.copiar(produto, f"pasta-{modo}", "referencias")
                finally:
                    cofre.chmod(0o700)
                caso(f"com o cofre {qual}, o segundo nome de um arquivo dele não sai", do_cofre[0] == 2 and "não dá para saber se é segredo" in do_cofre[1], do_cofre)
                caso(f"com o cofre {qual}, o arquivo de dois nomes não sai", comum[0] == 2 and "não dá para saber se é segredo" in comum[1], comum)
                caso(f"com o cofre {qual}, o arquivo de um nome só sai como sempre", de_um_nome[0] == 0, de_um_nome)
                copiados = produto / ".delta-11" / "luz" / "amostras" / f"pasta-{modo}"
                caso(f"com o cofre {qual}, a cópia de uma pasta pula os de dois nomes, diz por quê e leva o resto",
                     da_pasta[0] == 0 and "outro-gemeo.txt (não dá para saber se é segredo)" in da_pasta[1]
                     and not (copiados / "gemeo.txt").exists() and (copiados / "dono" / "foto.png").is_file(), da_pasta)
        finally:
            os.chdir(antes)


def casos_da_funcao_unica() -> None:
    """25/12: "que arquivo é este?" tem uma resposta só: SEGREDO, REGISTRADO, LIVRE ou NÃO SEI (que vale como recusa para quem protege)."""
    segredos = carregar_gancho("segredos")
    resposta = lambda entrada, raiz, **k: segredos.o_que_e(entrada, raiz, **k).resposta
    padrao = lambda partes: segredos.e_arquivo_de_segredo(partes) or segredos.e_do_git_ou_do_cofre(partes)
    with tempfile.TemporaryDirectory(prefix="testar-funcao-unica-") as pasta:
        raiz = Path(pasta).resolve() / "Produto"
        (raiz / "pag").mkdir(parents=True)
        (raiz / ".git").mkdir()
        (raiz / ".git" / "config").write_text("x", encoding="utf-8")
        (raiz / ".delta-11").mkdir()
        for nome in (".env", ".env.local", "ambiente.md", "env", "env.md", ".envrc", "nota 1.md", "Registro.md", "servidor.PEM"):
            (raiz / nome).write_text(nome, encoding="utf-8")
        distingue = disco_distingue_a_caixa(raiz)
        for entrada in (".env", "./.env", "pag/../.Env", str(raiz / ".ENV"), ".Env.Local", ".GIT/config", ".env.", ".env ", ".env::$DATA", ".env:x",
                        ".git./config", "pag\\..\\.env", ".g\u200cit/config", ".git/config", ".delta-11/COFRE/chave", ".env.nova", "servidor.PEM",
                        "pag/credentials.json", "pag/.env"):
            caso(f"função única: {entrada!r} é segredo", resposta(entrada, raiz, padrao=padrao) == segredos.SEGREDO, segredos.o_que_e(entrada, raiz, padrao=padrao))
        for entrada in ("ambiente.md", "env", "env.md", ".envrc", "nota 1.md", ".env.example", "pag", "não-existe.md", "pag/nova/página.html"):
            caso(f"função única: {entrada!r} é livre", resposta(entrada, raiz, padrao=padrao) == segredos.LIVRE, segredos.o_que_e(entrada, raiz, padrao=padrao))
        for entrada in ("", "a\0b", None, 3):
            caso(f"função única: {entrada!r} não tem resposta", resposta(entrada, raiz) == segredos.NAO_SEI, segredos.o_que_e(entrada, raiz))
        for entrada, certa in ((".ENV", segredos.SEGREDO), ("a.md", segredos.LIVRE), ("ENV~1.LOC", segredos.NAO_SEI), ("sub\\.env", segredos.SEGREDO)):
            caso(f"função única, só pelo texto: {entrada!r}", resposta(entrada, None) == certa, segredos.o_que_e(entrada))
        caso("função única: numa listagem, `env~1.txt` é o nome de verdade", resposta("env~1.txt", None, nomes_verdadeiros=True) == segredos.LIVRE)

        dito = segredos.o_que_e("Registro.md", raiz, registrados=["Registro.md"])
        caso("função única: o registrado, pelo nome dele", dito[:2] == (segredos.REGISTRADO, "Registro.md"), dito)
        dito = segredos.o_que_e("REGISTRO.md", raiz, registrados=["Registro.md"])
        caso("função única: o registrado, com outra caixa, é o que o disco diz", dito.resposta == (segredos.LIVRE if distingue else segredos.REGISTRADO)
             and dito.qual == (None if distingue else "Registro.md"), dito)
        dito = segredos.o_que_e("SUMIU.md", raiz, registrados=["sumiu.md"])
        caso("função única: o registrado que sumiu, com outra caixa", dito.resposta == (segredos.LIVRE if distingue else segredos.REGISTRADO), dito)
        vazia = Path(pasta).resolve() / "vazia"
        vazia.mkdir()
        caso("função única: a pasta vazia não diz se distingue a caixa", resposta("SUMIU.md", vazia, registrados=["sumiu.md"]) == segredos.NAO_SEI)
        caso("função única: na pasta vazia, o mesmo texto é o registrado", resposta("sumiu.md", vazia, registrados=["sumiu.md"]) == segredos.REGISTRADO)

        if os.name != "nt":  # atalho no Windows pede permissão de administrador
            (raiz / "atalho.md").symlink_to(raiz / ".env")
            (raiz / "pasta-atalho").symlink_to(raiz / ".git")
            (raiz / "bom.md").symlink_to(raiz / "Registro.md")
            (raiz / "volta").symlink_to(raiz / "volta")
            (raiz / "quebrado.md").symlink_to(raiz / ".env.que-nao-existe")
            for entrada, certa in (("atalho.md", segredos.SEGREDO), ("pasta-atalho/config", segredos.SEGREDO), ("bom.md", segredos.REGISTRADO),
                                   ("volta", segredos.NAO_SEI), ("quebrado.md", segredos.SEGREDO)):
                dito = segredos.o_que_e(entrada, raiz, padrao=padrao, registrados=["Registro.md"])
                caso(f"função única: o atalho {entrada}", dito.resposta == certa, dito)
        os.link(raiz / ".env", raiz / "inocente.md")
        do_env = (raiz / ".env").stat()
        (raiz / "duas-vezes.txt").write_text("comum\n", encoding="utf-8")
        os.link(raiz / "duas-vezes.txt", raiz / "a-outra-vez.txt")
        caso("função única: o segundo nome do `.env` é SEGREDO mesmo para quem não passou a lista dos segredos",
             segredos.o_que_e("inocente.md", raiz).resposta == segredos.SEGREDO, segredos.o_que_e("inocente.md", raiz))
        caso("função única: um arquivo comum com dois nomes continua LIVRE", segredos.o_que_e("a-outra-vez.txt", raiz).resposta == segredos.LIVRE, segredos.o_que_e("a-outra-vez.txt", raiz))
        cofre = raiz / ".delta-11" / "cofre"
        cofre.mkdir(parents=True, exist_ok=True)
        (cofre / "do-pulso").write_text("de-mentira\n", encoding="utf-8")
        os.link(cofre / "do-pulso", raiz / "do-cofre.md")
        dito = segredos.o_que_e("do-cofre.md", raiz, padrao=segredos.e_do_git_ou_do_cofre)
        caso("função única: o segundo nome de um arquivo do cofre é SEGREDO para quem só protege o cofre", dito.resposta == segredos.SEGREDO, dito)
        if os.name != "nt" and os.geteuid() != 0:
            fechada = raiz / "fechada"
            fechada.mkdir()
            os.link(raiz / ".env", fechada / ".env.la-dentro")
            for modo, qual in ((0o000, "que não se lista"), (0o400, "que se lista e não se abre")):
                fechada.chmod(modo)
                try:
                    duvida, certeza = segredos.o_que_e("a-outra-vez.txt", raiz), segredos.o_que_e("inocente.md", raiz)
                    com_a_lista = segredos.o_que_e("a-outra-vez.txt", raiz, identidades_secretas=())
                    com_meia_lista = [segredos.o_que_e(nome, raiz, identidades_secretas=(), lista_completa=False).resposta for nome in ("a-outra-vez.txt", "ambiente.md")]
                    de_um_nome = segredos.o_que_e("ambiente.md", raiz)
                    da_pasta = segredos.o_que_e(".", raiz), segredos.o_que_e(".", raiz, identidades_secretas=(), lista_completa=False)
                finally:
                    fechada.chmod(0o700)
                caso(f"função única: com uma pasta {qual}, o arquivo de dois nomes é NÃO SEI", duvida.resposta == segredos.NAO_SEI, duvida)
                caso(f"função única: com uma pasta {qual}, o segundo nome do `.env` segue SEGREDO", certeza.resposta == segredos.SEGREDO, certeza)
                caso(f"função única: com uma pasta {qual}, quem passou a lista e o arquivo de um nome só não mudam",
                     (com_a_lista.resposta, de_um_nome.resposta) == (segredos.LIVRE, segredos.LIVRE), (com_a_lista, de_um_nome))
                caso(f"função única: com uma pasta {qual}, a lista que se diz incompleta deixa em dúvida só o arquivo de dois nomes",
                     com_meia_lista == [segredos.NAO_SEI, segredos.LIVRE], com_meia_lista)
                caso(f"função única: com uma pasta {qual}, uma pasta comum não vira dúvida (as pastas de dentro contam como nomes dela)",
                     [d.resposta for d in da_pasta] == [segredos.LIVRE, segredos.LIVRE], da_pasta)
            shutil.rmtree(fechada)
        dito = segredos.o_que_e("inocente.md", raiz, identidades_secretas={(do_env.st_dev, do_env.st_ino)})
        caso("função única: o link duro de um segredo é segredo", dito.resposta == segredos.SEGREDO, dito)
        with open(raiz / ".env", "rb") as aberto:
            dito = segredos.o_que_e("ambiente.md", raiz, descritor=aberto.fileno())
        caso("função única: o arquivo aberto não é o do nome", dito.resposta in (segredos.SEGREDO, segredos.NAO_SEI), dito)
        with open(raiz / "ambiente.md", "rb") as aberto:
            dito = segredos.o_que_e("ambiente.md", raiz, descritor=aberto.fileno())
        caso("função única: o arquivo aberto é o do nome", dito.resposta == segredos.LIVRE, dito)
        # A pasta de cima do produto pode ter qualquer nome: só conta da raiz para dentro.
        dentro_do_git = raiz / ".git" / "copia"
        dentro_do_git.mkdir()
        (dentro_do_git / "a.md").write_text("a", encoding="utf-8")
        caso("função única: o nome da pasta de cima da raiz não conta", resposta("a.md", dentro_do_git, padrao=padrao) == segredos.LIVRE)
        # As regras que só valem no Windows, com o sistema trocado de mentira (o disco é o desta máquina).
        sistema_de_verdade = segredos.no_windows
        segredos.no_windows = lambda: True
        try:
            for entrada in ("pagina.html:fluxo", "NOTAS~1.MD"):
                caso(f"função única, no Windows: {entrada!r} não tem resposta", resposta(entrada, raiz) == segredos.NAO_SEI, segredos.o_que_e(entrada, raiz))
        finally:
            segredos.no_windows = sistema_de_verdade


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="testar-amostra-") as pasta:
        produto, montagem, imagem = montar(Path(pasta).resolve())
        direcao = produto / ".delta-11" / "luz" / "amostras" / "dono"
        antes = os.getcwd()
        os.chdir(produto)
        try:
            copiar = lambda *args: amostra.copiar(produto, *args)

            codigo, texto = copiar("dono", "HEAD:referencias/dono")
            caso("do commit, a pasta inteira vai para a raiz da direção", codigo == 0 and (direcao / "inicio.html").is_file(), texto)
            caso("do commit, a imagem chega idêntica", (direcao / "foto.png").read_bytes() == imagem if (direcao / "foto.png").exists() else False)
            caso("a resposta diz que conferiu byte a byte", "byte a byte" in texto, texto)

            codigo, texto = copiar("dono", "referencias/dono/foto.png", "public/fotos/")
            caso("um arquivo do produto, para uma pasta da direção, com o mesmo nome", codigo == 0 and
                 (direcao / "public" / "fotos" / "foto.png").read_bytes() == imagem, texto)

            codigo, texto = copiar("dono", "HEAD:referencias/dono/inicio.html", "pagina.html")
            caso("um arquivo do commit, com outro nome", codigo == 0 and (direcao / "pagina.html").read_text(encoding="utf-8") == "<h1>oi</h1>\n", texto)

            codigo, texto = copiar("dono", str(montagem), "referencias")
            caso("a pasta do temporário entra, sem dependências, segredo e atalho", codigo == 0 and (direcao / "referencias" / "captura.png").is_file()
                 and not (direcao / "referencias" / "node_modules").exists() and not (direcao / "referencias" / ".env.local").exists()
                 and not (direcao / "referencias" / "atalho").exists(), texto)
            caso("e diz o que pulou", "node_modules/" in texto and ".env.local" in texto, texto)
            caso("o cofre de outro produto no temporário não passa", not (direcao / "referencias" / "outro-produto" / ".delta-11").exists(), texto)
            codigo, texto = copiar("dono", str(montagem / ".env.local"))
            caso("um `.env` do temporário, sozinho, não sai", codigo == 2 and "segredo" in texto and not (direcao / ".env.local").exists(), texto)
            codigo, texto = copiar("dono", str(montagem / "outro-produto" / ".delta-11" / "cofre" / "chave"))
            caso("o cofre de outro produto no temporário, sozinho, não sai", codigo == 2 and "segredo" in texto, texto)

            codigo, texto = copiar("mistura", ".delta-11/luz/amostras/dono")
            caso("uma direção nasce de outra (a mistura que o dono pede)", codigo == 0 and
                 (produto / ".delta-11/luz/amostras/mistura/foto.png").read_bytes() == imagem, texto)

            for origem, motivo in ((".env", "segredo"), ("HEAD:.env", "segredo"), (".delta-11/cofre/chave", "do motor"),
                                   (".delta-11/cofre", "do motor"), (".git/config", "do motor"), ("HEAD:", None)):
                codigo, texto = copiar("cofre", origem)
                if motivo:
                    caso(f"`{origem}` não sai: {motivo}", codigo == 2 and motivo in texto, texto)
            caso("o commit inteiro entra sem o `.env` que estava nele", not (produto / ".delta-11/luz/amostras/cofre/.env").exists()
                 and (produto / ".delta-11/luz/amostras/cofre/referencias/dono/foto.png").is_file())

            # De fora: um arquivo numa pasta vizinha, com o temporário aceito reduzido à pasta deste teste. Um arquivo de verdade fora do
            # temporário não serve: no gancho de commit, até este teste roda de uma cópia no temporário (16/12).
            with tempfile.TemporaryDirectory(prefix="testar-amostra-fora-") as vizinha:
                fora = Path(vizinha).resolve() / "fora.txt"
                fora.write_text("de fora\n", encoding="utf-8")
                temporarios_de_verdade = amostra._temporarios
                amostra._temporarios = lambda: [Path(pasta).resolve()]
                try:
                    codigo, texto = copiar("dono", str(fora))
                finally:
                    amostra._temporarios = temporarios_de_verdade
            caso("de fora do produto e do temporário, não", codigo == 2 and "fora da pasta do produto e do temporário" in texto, texto)
            codigo, texto = copiar("dono", "referencias/dono/inicio.html", "../../../fora.html")
            caso("o destino não sai da pasta da direção", codigo == 2 and not (produto / ".delta-11" / "fora.html").exists(), texto)
            codigo, texto = copiar("Dono Novo", "referencias/dono/inicio.html")
            caso("o nome da direção é conferido", codigo == 2 and "minúsculas" in texto, texto)
            codigo, texto = copiar("dono", "naoexiste:x")
            caso("commit que não existe, recusado com o motivo", codigo == 2 and "não existe" in texto, texto)
            if os.name != "nt":
                (direcao / "saida").symlink_to(produto / "referencias")
                codigo, texto = copiar("dono", "referencias/dono/inicio.html", "saida/novo.html")
                caso("atalho no destino, recusado", codigo == 2 and not (produto / "referencias" / "novo.html").exists(), texto)
                (produto / ".delta-11" / "luz" / "amostras" / "torta").symlink_to(produto / "referencias")
                codigo, texto = copiar("torta", "referencias/dono/inicio.html")
                caso("a pasta da direção que é atalho, recusada", codigo == 2 and "atalho" in texto, texto)

            # Pela caixa do produto instalada (como o instalador põe: a pasta ganchos inteira e a gaveta do sistema), do jeito que o PIXEL chama.
            instalada = produto / ".claude" / "hooks" / "delta-11"
            shutil.copytree(MOTOR / "ganchos", instalada, ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(MOTOR / "sistemas", instalada / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))
            pela_caixa = lambda *args: subprocess.run([sys.executable, "-I", "-B", str(instalada / "caixa-do-produto.py"), *args], cwd=produto,
                                                      capture_output=True, text=True, encoding="utf-8", env={**SEM_GIT_DE_FORA, "DELTA11_DENTRO_DA_CAIXA_DO_PRODUTO": ""})
            feito = pela_caixa("amostra", "pela-caixa", "HEAD:referencias/dono/foto.png", "fotos/")
            caso("pela caixa instalada, a foto do commit chega idêntica", feito.returncode == 0 and
                 (produto / ".delta-11/luz/amostras/pela-caixa/fotos/foto.png").read_bytes() == imagem, feito.stdout + feito.stderr)
            for origem in (".env", str(montagem / ".env.local")):
                feito = pela_caixa("amostra", "pela-caixa", origem)
                caso(f"pela caixa instalada, `{Path(origem).name}` é recusado", feito.returncode == 2 and "segredo" in feito.stderr, feito.stdout + feito.stderr)
            caso("pela caixa instalada, nada de segredo na pasta da direção",
                 not any(p.name.startswith(".env") for p in (produto / ".delta-11/luz/amostras/pela-caixa").rglob("*")))
        finally:
            os.chdir(antes)

    casos_da_impressao_digital()
    casos_do_aviso_que_nao_se_cala()
    casos_da_volta_pela_copia()
    casos_do_segredo_pelo_nome()
    casos_do_sumido_com_outro_nome()
    casos_dos_que_decidem_pelo_nome()
    casos_da_troca_na_hora_da_leitura()
    casos_do_arquivo_que_nao_e_comum()
    casos_da_amostra_gravada_inteira()
    casos_da_pasta_que_nao_se_deixa_olhar()
    casos_da_funcao_unica()

    caixa = (MOTOR / "ganchos" / "caixa-do-produto.py").read_text(encoding="utf-8")
    caso("a caixa do produto chama a cópia pelo nome `amostra`", 'args[:1] == ["amostra"]' in caixa and '"amostra.py"' in caixa)

    if FALHAS:
        print("FALHOU — a cópia para as amostras:")
        for falha in FALHAS:
            print(f"  - {falha}")
        return 1
    print("OK — a cópia para as amostras passou em todos os casos (a imagem chega idêntica; segredo, motor e fora não passam).")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
