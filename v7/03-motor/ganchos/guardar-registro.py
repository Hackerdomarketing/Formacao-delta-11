#!/usr/bin/env python3
"""Guarda no git o que foi escrito em .delta-11/ (gancho de fim do Documentador e do CRONOS: um pedido não chama o Documentador). Não bloqueia nada.

Junta só .delta-11/, nunca o código (que só entra pela esteira). O cofre, o teste guardado e o que o leitor leu ficam
fora: o .gitignore já os deixa de fora, e, se algum tiver entrado por engano, ele sai do commit aqui.
19/12: uma anotação com um segredo dentro (um valor do cofre ou do .env, ou uma chave num formato conhecido) também fica fora do
commit (a versão de antes fica), e o motivo vai para .delta-11/esteira/registro-sem-segredo.txt, sem o segredo; antes de enviar,
o que iria ao remoto é conferido pela mesma procura da esteira (segredos.py): com segredo, ou sem a procura, nada é enviado.
Com repositório remoto, antes de enviar traz o que entrou lá (alarmes, correções do SCOUT pela automação), para os dois
não se separarem: se os commits só daqui mexem só em .delta-11/, o remoto entra e o registro é juntado por cima, sem
tocar no trabalho pela metade de nenhum agente. Código daqui ainda não enviado, um choque, ou um arquivo que o remoto
mudou e que está mudado na pasta: não junta (a próxima entrega pela esteira cuida, como o contrato dela diz).
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

FORA = [".delta-11/cofre", ".delta-11/teste-guardado", ".delta-11/leitor"]
AQUI = Path(__file__).resolve().parent
SEM_SEGREDO = ".delta-11/esteira/registro-sem-segredo.txt"


def carregar_segredos():
    """A procura de segredos da esteira (segredos.py, ao lado deste programa); sem ela, None."""
    arquivo = AQUI / "segredos.py"
    if not arquivo.is_file():
        return None
    try:
        especificacao = importlib.util.spec_from_file_location("segredos_do_registro", arquivo)
        modulo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)
        return modulo
    except Exception:
        return None


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", timeout=60)


def juntar_o_remoto() -> bool:
    """Deixa a pasta com o remoto dentro. Devolve se dá para enviar."""
    git("fetch", "-q")
    if git("merge-base", "--is-ancestor", "@{u}", "HEAD").returncode == 0:
        return True  # nada novo lá
    antes = git("rev-parse", "HEAD").stdout.strip()
    if git("merge-base", "--is-ancestor", "HEAD", "@{u}").returncode == 0:
        junto = git("rev-parse", "@{u}").stdout.strip()  # só avanço
    else:
        base = git("merge-base", "HEAD", "@{u}").stdout.strip()
        daqui = git("diff", "--name-only", "-z", base, "HEAD").stdout.split("\0")
        if any(a and not a.startswith(".delta-11/") for a in daqui):
            return False  # código daqui que o remoto não tem: a esteira junta
        arvore = git("merge-tree", "--write-tree", "HEAD", "@{u}")
        if arvore.returncode != 0:
            return False  # choque
        junto = git("commit-tree", arvore.stdout.split()[0], "-p", "HEAD", "-p", "@{u}",
                    "-m", "registro do Delta-11: junta o repositório remoto").stdout.strip()
    mudados = [a for a in git("diff", "--name-only", "-z", "HEAD", junto).stdout.split("\0") if a]
    if mudados and git("status", "--porcelain", "-z", "--", *mudados).stdout.strip("\0"):
        return False  # um agente está mexendo num arquivo que o remoto mudou
    if git("update-ref", "HEAD", junto, antes).returncode != 0:
        return False  # a esteira entrou no meio
    git("reset", "-q")
    existem = set(git("ls-tree", "-r", "--name-only", "-z", "HEAD", "--", *mudados).stdout.split("\0")) if mudados else set()
    if existem - {""}:
        git("checkout", "-q", "HEAD", "--", *sorted(existem - {""}))
    for apagado in set(mudados) - existem:
        Path(apagado).unlink(missing_ok=True)
    return True


def tirar_os_segredos(aqui, antes: str, segredos) -> None:
    """Cada anotação mudada com um segredo dentro volta, no índice à parte, para a versão do último commit (ou sai, se é nova)."""
    if segredos is None:
        return
    valores = segredos.valores_do_produto(Path.cwd())
    procurados = segredos.pedacos(valores)
    liberadas = segredos.avais_de_todos_os_quadros(Path.cwd())
    mudados = [a for a in aqui("diff-index", "--cached", "--name-only", "--no-renames", "-z", antes, "--", ".delta-11").stdout.split("\0") if a]
    achados = []
    for arquivo in mudados:
        bruto = subprocess.run(["git", "show", ":" + arquivo], capture_output=True, timeout=60, env=aqui.ambiente)
        dados = bruto.stdout
        if bruto.returncode != 0 or len(dados) > segredos.TAMANHO_MAX or b"\0" in dados[:8000] or segredos.impressao(dados) in liberadas:
            continue
        for linha, tipo in segredos.achar_com_a_regra_fina(dados.decode("utf-8", "replace"), procurados=procurados)[:1]:
            achados.append("%s, linha %d, tem %s: ficou fora do registro (a versão de antes ficou); tire o segredo da anotação (o ATLAS o põe "
                           "no cofre)" % (arquivo, linha, tipo))
            if aqui("cat-file", "-e", "%s:%s" % (antes, arquivo)).returncode == 0:
                aqui("reset", "-q", antes, "--", arquivo)
            else:
                aqui("rm", "-q", "--cached", "--", arquivo)
    if achados:
        caminho = Path(SEM_SEGREDO)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        with caminho.open("a", encoding="utf-8") as saida:
            saida.write("".join(linha + "\n" for linha in achados))


def guardar() -> None:
    """O commit de .delta-11/ é montado num índice à parte, a partir do último commit: o que estiver no índice de verdade
    (código de uma esteira interrompida no meio, por exemplo) não vai junto nem é desfeito."""
    antes = git("rev-parse", "-q", "--verify", "HEAD").stdout.strip()
    if not antes:
        return
    with tempfile.TemporaryDirectory() as pasta:
        ambiente = {**os.environ, "GIT_INDEX_FILE": str(Path(pasta) / "indice")}
        aqui = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env=ambiente)
        aqui.ambiente = ambiente
        aqui("read-tree", antes)
        if aqui("add", "-A", "--", ".delta-11").returncode != 0:
            return
        aqui("rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", *FORA)  # se um segredo tinha entrado no git por engano, ele sai
        tirar_os_segredos(aqui, antes, carregar_segredos())
        arvore = aqui("write-tree").stdout.strip()
        if not arvore or arvore == git("rev-parse", antes + "^{tree}").stdout.strip():
            return
        novo = aqui("commit-tree", arvore, "-p", antes, "-m", "registro do Delta-11").stdout.strip()
    if novo and git("update-ref", "HEAD", novo, antes).returncode == 0:  # a esteira entrou no meio: fica para a próxima vez
        git("reset", "-q", "--", ".delta-11")  # o índice de verdade fica com o registro (e sem os segredos); o resto, como estava


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import motor
    os.chdir(motor.raiz())  # a pasta do produto, pelo tradutor do programa dito no comando (sem ela, não guarda nada)
    guardar()
    if git("rev-parse", "--abbrev-ref", "@{u}").returncode == 0 and juntar_o_remoto() and sem_segredo_no_envio():
        git("push", "-q")


def sem_segredo_no_envio() -> bool:
    """O que iria ao remoto, pela mesma procura da esteira. Com segredo, ou sem a procura, não envia: a próxima entrega pela esteira
    confere de novo e diz ao ATLAS o arquivo e a linha."""
    segredos = carregar_segredos()
    if segredos is None:
        return False
    try:
        raiz = Path.cwd()
        return not segredos.no_envio(raiz, "HEAD", segredos.valores_do_produto(raiz), segredos.avais_de_todos_os_quadros(raiz), contra="--remotes")
    except Exception:
        return False


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    try:
        main()
    except Exception:
        pass
    try:  # o SubagentStop do Codex exige JSON na saída (texto simples é inválido): `{}`; o Claude Code não quer nada
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import motor
        vazia = motor.resposta_vazia()
        if vazia:
            print(vazia)
    except Exception:
        pass
    sys.exit(0)
