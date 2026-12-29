#!/usr/bin/env python3
"""Roda os pulsos do Delta-11 v7 (os testes de cada parte) ao mesmo tempo, cada um na sua saída, e diz quais falharam.

Quem chama: o gancho de commit e o de envio (numa cópia do que vai ser gravado ou enviado) e a bateria dos três sistemas no GitHub.

A memória (só nos ganchos): cada pulso que passa deixa anotada a impressão digital do que ele lê (todos os arquivos de v7/, menos os
outros testes que ele não lê; mais a versão do Python e o sistema). Com a mesma impressão, o pulso não roda de novo: são os mesmos
arquivos, letra por letra, e o resultado seria o mesmo. Qualquer letra mudada num arquivo que ele lê faz o pulso rodar. Só se anota o
que passou. A bateria do GitHub roda sem memória (--sem-memoria): é ela que pega o que muda fora dos arquivos (versões do node, do Codex).

Uso:
  python3 -I -B rodar-pulsos.py [--raiz PASTA] [--saidas PASTA] [--resumo ARQUIVO] [--memoria ARQUIVO | --sem-memoria]
                                [--pular NOME ...] [--linhas-novas ARQUIVO]
  --linhas-novas: a saída de `git diff -U0`; as linhas acrescentadas são varridas atrás de segredos (os formatos da esteira) antes dos pulsos.
Sai com 1 se algum pulso falhou (ou se há segredo nas linhas novas).
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

RAIZ_PADRAO = Path(__file__).resolve().parents[3]  # a pasta que tem v7/ dentro
TEMPO_MAXIMO = 1800  # segundos de um pulso; passou disso, conta como falha (um pulso preso não prende o commit para sempre)
GUARDADAS_POR_PULSO = 40  # quantas impressões aprovadas cada pulso guarda (ir e voltar entre ramos não faz rodar de novo)
SISTEMA = {"Darwin": "Mac", "Linux": "Linux", "Windows": "Windows"}.get(platform.system(), "Windows")
LINHAS_QUE_DIZEM_ONDE = re.compile(r"ERRADO|ERRO|RECUSOU|Traceback|Error")


@dataclass(frozen=True)
class Pulso:
    nome: str
    script: str  # a partir da raiz
    argumentos: tuple[str, ...] = ()
    so_no: str = ""  # roda só neste sistema
    fora_de: str = ""  # não roda neste sistema
    sozinho: bool = False  # roda depois dos outros, sem ninguém ao lado
    tempo_maximo: int = TEMPO_MAXIMO  # segundos; o do instalador é maior (ele instala dezenas de produtos de mentira)
    ambiente: tuple[tuple[str, str], ...] = ()  # variáveis a mais só para este pulso (o `testar-env` inteiro, com os casos longos)


# A lista de todos os pulsos: a mesma no commit, no envio e nos três sistemas do GitHub. Um pulso cujo script não existe na cópia é pulado
# (os testes do vigia montam repositórios só com as regras).
PULSOS = [
    Pulso("prova-da-juncao-do-windows", "v7/03-motor/ferramentas/provar-juncao-windows.py", so_no="Windows"),
    Pulso("prova-da-casa-cheia-do-windows", "v7/03-motor/ferramentas/provar-casa-cheia-windows.py", so_no="Windows"),
    Pulso("conferir-regras", "v7/02-regras/ferramentas/conferir-regras.py"),
    Pulso("montar-agentes", "v7/03-motor/ferramentas/montar-agentes.py", ("--conferir",)),
    Pulso("testar-trava", "v7/03-motor/ferramentas/testar-trava.py"),
    Pulso("testar-esteira", "v7/03-motor/ferramentas/testar-esteira.py"),
    Pulso("testar-testes-remotos", "v7/03-motor/ferramentas/testar-testes-remotos.py"),
    Pulso("testar-provedores-remotos", "v7/03-motor/ferramentas/testar-provedores-remotos.py"),
    Pulso("testar-publicar", "v7/03-motor/ferramentas/testar-publicar.py"),
    Pulso("testar-env", "v7/03-motor/ferramentas/testar-env.py", ambiente=(("DELTA11_ENV_COMPLETO", "1"),)),
    Pulso("testar-codigo-real-sem-recusa", "v7/03-motor/ferramentas/testar-codigo-real-sem-recusa.py"),
    Pulso("testar-trava-ataque", "v7/03-motor/ferramentas/testar-trava-ataque.py"),
    Pulso("provar-automacao", "v7/03-motor/ferramentas/provar-automacao.py"),
    Pulso("testar-instalador", "v7/03-motor/ferramentas/testar-instalador.py", tempo_maximo=3600),
    Pulso("testar-motores", "v7/03-motor/ferramentas/testar-motores.py"),
    Pulso("testar-agente-caido", "v7/03-motor/ferramentas/testar-agente-caido.py"),
    Pulso("testar-servidor", "v7/03-motor/ferramentas/testar-servidor.py"),
    Pulso("testar-passagem", "v7/03-motor/ferramentas/testar-passagem.py"),
    Pulso("testar-pecas", "v7/03-motor/ferramentas/testar-pecas.py", fora_de="Windows"),  # ainda não lê os caminhos do Windows (com "\")
    Pulso("testar-laudo", "v7/03-motor/ferramentas/testar-laudo.py"),
    Pulso("testar-amostra", "v7/03-motor/ferramentas/testar-amostra.py"),
    Pulso("testar-defeitos-do-delta-11", "v7/03-motor/ferramentas/testar-defeitos-do-delta-11.py"),
    Pulso("testar-cua-repl", "v7/03-motor/ferramentas/testar-cua-repl.py"),
    Pulso("testar-conferencia", "v7/03-motor/ferramentas/testar-conferencia.py"),
    Pulso("testar-codex", "v7/03-motor/ferramentas/testar-codex.py"),
    Pulso("testar-config-codex", "v7/03-motor/ferramentas/testar-config-codex.py"),
    Pulso("testar-codex-agentes", "v7/03-motor/ferramentas/testar-codex-agentes.py"),
    Pulso("testar-impressao-digital", "v7/03-motor/ferramentas/testar-impressao-digital.py"),
    Pulso("testar-portas-do-atlas", "v7/03-motor/ferramentas/testar-portas-do-atlas.py"),
    Pulso("testar-quadro-do-painel", "v7/03-motor/ferramentas/testar-quadro-do-painel.py"),
    Pulso("testar-tela-do-app", "v7/03-motor/ferramentas/testar-tela-do-app.py", ("--sem-janela",)),
    Pulso("testar-vigia-de-fora", "v7/03-motor/ferramentas/testar-vigia-de-fora.py", fora_de="Windows"),  # o vigia de fora do Windows não existe
    Pulso("testar-vigia", "v7/02-regras/ferramentas/testar-vigia.py"),
    Pulso("testar-rodar-pulsos", "v7/02-regras/ferramentas/testar-rodar-pulsos.py"),
]
LEEM_TODOS_OS_TESTES = {"conferir-regras", "testar-vigia"}  # a lei "Pulso" procura em todos os testes o caso que provoca cada lei


def vale_aqui(pulso: Pulso) -> bool:
    return (not pulso.so_no or pulso.so_no == SISTEMA) and pulso.fora_de != SISTEMA


def de_fora_que_o_pulso_le(pulso: Pulso, raiz: Path) -> list[Path]:
    """Os arquivos de fora de v7/ que mudam o resultado do pulso: entram na impressão digital dele."""
    if pulso.nome == "conferir-regras":  # os nomes de projeto que não podem aparecer nas regras
        return [Path(os.environ.get("DELTA11_REGISTRY", Path.home() / ".delta-11-registry.json")), Path.home() / ".delta-11-nomes-de-projeto.txt",
                *([Path(os.environ["DELTA11_NOMES_ARQUIVO"])] if os.environ.get("DELTA11_NOMES_ARQUIVO") else [])]
    if pulso.nome == "testar-passagem":  # o sincronizador antigo que ele põe à prova (o mesmo endereço que testar-passagem.py procura)
        fonte = raiz if (raiz / "sincronizar.sh").is_file() else Path.home() / "Documents" / "VSCODE" / "Formacao-delta-11"
        return [fonte / nome for nome in ("sincronizar.sh", "task-done.sh", "monitor-delta11.sh", "vigilante.sh", ".delta-11/removidos.txt")]
    return []


def resumo_dos_arquivos(raiz: Path) -> dict[str, str]:
    """{caminho a partir da raiz: sha256} de todos os arquivos de v7/ (sem __pycache__)."""
    resumos = {}
    for arquivo in sorted((raiz / "v7").rglob("*")):
        if arquivo.is_file() and "__pycache__" not in arquivo.parts:
            resumos[arquivo.relative_to(raiz).as_posix()] = hashlib.sha256(arquivo.read_bytes()).hexdigest()
    return resumos


def testes_que_cada_um_le(pulsos: list[Pulso], raiz: Path) -> dict[str, set[str]]:
    """{nome do pulso: scripts de outros pulsos que ele lê}: o nome do outro escrito no texto dele, e o que esse outro lê (em cadeia)."""
    textos = {p.nome: (raiz / p.script).read_text(encoding="utf-8", errors="replace") for p in pulsos if (raiz / p.script).is_file()}
    diretos = {p.nome: {o.script for o in pulsos if o is not p and Path(o.script).stem in textos.get(p.nome, "")} for p in pulsos}
    lidos = {}
    for p in pulsos:
        vistos, fila = set(), list(diretos[p.nome])
        while fila:
            script = fila.pop()
            if script not in vistos:
                vistos.add(script)
                fila += [s for o in pulsos if o.script == script for s in diretos[o.nome]]
        lidos[p.nome] = vistos
    return lidos


def impressao_digital(pulso: Pulso, raiz: Path, resumos: dict[str, str], lidos: set[str], todos: list[Pulso]) -> str:
    outros_testes = {o.script for o in todos if o is not pulso} - lidos
    if pulso.nome in LEEM_TODOS_OS_TESTES:
        outros_testes = set()
    h = hashlib.sha256()
    for nome in (pulso.nome, *pulso.argumentos, sys.version, platform.system(), platform.machine()):
        h.update(nome.encode("utf-8") + b"\0")
    for caminho, resumo in resumos.items():
        if caminho not in outros_testes:
            h.update(f"{caminho}\0{resumo}\0".encode("utf-8"))
    for arquivo in de_fora_que_o_pulso_le(pulso, raiz):
        h.update(f"{arquivo}\0".encode("utf-8") + (hashlib.sha256(arquivo.read_bytes()).hexdigest().encode() if arquivo.is_file() else b"-"))
    return h.hexdigest()


def ler_memoria(caminho: Path | None) -> dict:
    if caminho is None:
        return {"aprovados": {}, "duracao": {}}
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        return {"aprovados": dict(dados.get("aprovados", {})), "duracao": dict(dados.get("duracao", {}))}
    except (OSError, ValueError, AttributeError):
        return {"aprovados": {}, "duracao": {}}  # sem memória (ou estragada): roda tudo, que é o seguro


def gravar_memoria(caminho: Path, aprovados: dict[str, str], duracoes: dict[str, float]) -> None:
    """Relê a memória na hora de gravar (outro commit pode ter gravado no meio) e grava de uma vez (nunca um arquivo pela metade)."""
    memoria = ler_memoria(caminho)
    for nome, impressao in aprovados.items():
        lista = [i for i in memoria["aprovados"].get(nome, []) if i != impressao] + [impressao]
        memoria["aprovados"][nome] = lista[-GUARDADAS_POR_PULSO:]
    memoria["duracao"].update({nome: round(s, 1) for nome, s in duracoes.items()})
    try:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        provisorio = caminho.with_name(f"{caminho.name}.{os.getpid()}.novo")
        provisorio.write_text(json.dumps(memoria, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(provisorio, caminho)
    except OSError:
        pass  # sem gravar a memória, a próxima vez só roda de novo; nada trava por isso


def ambiente_dos_pulsos() -> dict[str, str]:
    """Sem nenhuma variável GIT_*: dentro de um gancho, o git as passa, e num worktree o GIT_DIR e o GIT_INDEX_FILE apontam o repositório de
    quem grava (e o `git -c` passa a configuração dele); com elas, um `git -C <produto de mentira>` dentro de um pulso olharia esse
    repositório, não o de mentira."""
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    # A esteira tem pulso próprio na mesma lista (roda ao lado, ou já passou com estes mesmos arquivos): o pulso do instalador não a roda de novo dentro dele.
    ambiente["DELTA11_ESTEIRA_TEM_PULSO_PROPRIO"] = "1"
    return ambiente


def rodar_um(pulso: Pulso, raiz: Path, saidas: Path, ambiente: dict[str, str]) -> tuple[bool, float]:
    inicio = time.monotonic()
    with open(saidas / f"{pulso.nome}.txt", "w", encoding="utf-8", errors="replace") as saida:
        try:
            feito = subprocess.run([sys.executable, "-I", "-B", "-u", str(raiz / pulso.script), *pulso.argumentos], cwd=raiz, env={**ambiente, **dict(pulso.ambiente)},
                                   stdin=subprocess.DEVNULL, stdout=saida, stderr=subprocess.STDOUT, timeout=pulso.tempo_maximo)
            passou = feito.returncode == 0
        except subprocess.TimeoutExpired:
            saida.seek(0, os.SEEK_END)  # no fim do que o pulso já escreveu (o `-u` o faz escrever linha a linha): fica à vista onde ele estava quando parou
            saida.write(f"\nERRO: o pulso passou de {pulso.tempo_maximo} s e foi parado.\n")
            passou = False
    return passou, time.monotonic() - inicio


def onde_quebrou(saida: Path) -> str:
    """As linhas que dizem o erro (até 40), e as 15 últimas; cada uma cortada em 400 letras."""
    linhas = saida.read_text(encoding="utf-8", errors="replace").splitlines() if saida.is_file() else []
    trecho = [l for l in linhas if LINHAS_QUE_DIZEM_ONDE.search(l)][:40] + ["..."] + linhas[-15:]
    return "\n".join(l[:400] for l in trecho)


def formatos_de_segredo(raiz: Path) -> list[tuple[str, str]]:
    """Os formatos de segredo (um lugar só para eles: o segredos.py desde 19/12; antes, a esteira), lidos sem rodar nada.
    Na esteira de hoje a linha só aponta para o segredos.py: não é a lista, e a leitura passa ao próximo."""
    motor = raiz / "v7" / "03-motor"
    for candidato in (motor / "ganchos" / "segredos.py", motor / "esteira" / "esteira.py"):
        try:
            arvore = ast.parse(candidato.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for no in arvore.body:
            if isinstance(no, ast.Assign) and any(getattr(alvo, "id", "") == "FORMATOS_DE_SEGREDO" for alvo in no.targets):
                try:
                    return list(ast.literal_eval(no.value))
                except ValueError:
                    break
    return []


def segredos_nas_linhas_novas(diferenca: str, formatos: list[tuple[str, str]]) -> list[str]:
    """[“arquivo, linha N: tipo”] para cada linha acrescentada com cara de segredo. Nunca devolve o segredo."""
    achados, arquivo, numero = [], "?", 0
    for linha in diferenca.splitlines():
        if linha.startswith("+++ "):
            arquivo = linha[6:] if linha.startswith("+++ b/") else linha[4:]
        elif linha.startswith("@@"):
            achado = re.search(r"\+(\d+)", linha)
            numero = int(achado.group(1)) if achado else 0
        elif linha.startswith("+"):
            tipo = next((t for t, formato in formatos if re.search(formato, linha[1:])), None)
            if tipo:
                achados.append(f"{arquivo}, linha {numero}: {tipo}")
            numero += 1
    return achados


def main() -> int:
    argumentos = argparse.ArgumentParser(description="Roda os pulsos do Delta-11 v7 ao mesmo tempo.")
    argumentos.add_argument("--raiz", type=Path, default=RAIZ_PADRAO)
    argumentos.add_argument("--saidas", type=Path)
    argumentos.add_argument("--resumo", default="")
    argumentos.add_argument("--memoria", type=Path)
    argumentos.add_argument("--sem-memoria", action="store_true")
    argumentos.add_argument("--pular", action="append", default=[])
    argumentos.add_argument("--linhas-novas", type=Path)
    opcoes = argumentos.parse_args()
    raiz = opcoes.raiz.resolve()
    memoria_em = None if opcoes.sem_memoria else opcoes.memoria

    if opcoes.linhas_novas:
        segredos = segredos_nas_linhas_novas(opcoes.linhas_novas.read_text(encoding="utf-8", errors="replace"), formatos_de_segredo(raiz))
        if segredos:
            print("RECUSOU: as linhas novas têm o formato de um segredo (o segredo não é mostrado aqui):")
            print("\n".join(f"  {s}" for s in segredos))
            print("Tire o segredo do arquivo. Uma chave falsa de teste vai escrita em pedaços (como em testar-esteira.py), nunca inteira.")
            return 1

    if opcoes.saidas:
        saidas = opcoes.saidas
        saidas.mkdir(parents=True, exist_ok=True)
    else:
        saidas = Path(tempfile.mkdtemp(prefix="saidas-dos-pulsos-"))
    # Um pulso cujo programa sumiu é falha, não pulo calado; só não conta onde a parte inteira não existe (um repositório só com as regras).
    pulsos = [p for p in PULSOS if vale_aqui(p) and (raiz / Path(p.script).parent.parent).is_dir() and p.nome not in opcoes.pular]
    sumidos = [p.nome for p in pulsos if not (raiz / p.script).is_file()]
    if sumidos:
        print(f"FALHARAM no {SISTEMA}: {' '.join(sumidos)}")
        print("O programa destes pulsos não existe mais; o pulso não pode sair sem tirá-lo da lista PULSOS de rodar-pulsos.py.")
        return 1
    memoria = ler_memoria(memoria_em)
    resumos = resumo_dos_arquivos(raiz)
    lidos = testes_que_cada_um_le(pulsos, raiz)
    impressoes = {p.nome: impressao_digital(p, raiz, resumos, lidos[p.nome], pulsos) for p in pulsos}
    da_memoria = {p.nome for p in pulsos if memoria_em is not None and impressoes[p.nome] in memoria["aprovados"].get(p.nome, [])}
    a_rodar = sorted((p for p in pulsos if p.nome not in da_memoria), key=lambda p: -float(memoria["duracao"].get(p.nome, 60)))
    ambiente = ambiente_dos_pulsos()
    resultados: dict[str, tuple[bool, float]] = {}
    inicio = time.monotonic()
    print(f"{len(pulsos)} pulsos no {SISTEMA}: {len(da_memoria)} já passaram com estes mesmos arquivos; {len(a_rodar)} rodam agora.", flush=True)

    def anotar(pulso: Pulso, passou: bool, segundos: float) -> None:
        resultados[pulso.nome] = (passou, segundos)
        print(f"  {'ok    ' if passou else 'FALHOU'} {pulso.nome} ({segundos:.0f} s)", flush=True)

    juntos = [p for p in a_rodar if not p.sozinho]
    with ThreadPoolExecutor(max_workers=max(1, os.cpu_count() or 1)) as fila:
        pendentes = {fila.submit(rodar_um, p, raiz, saidas, ambiente): p for p in juntos}
        for feito in as_completed(pendentes):
            anotar(pendentes[feito], *feito.result())
    for pulso in (p for p in a_rodar if p.sozinho):
        anotar(pulso, *rodar_um(pulso, raiz, saidas, ambiente))

    falharam = [p.nome for p in pulsos if p.nome in resultados and not resultados[p.nome][0]]
    if memoria_em is not None:
        gravar_memoria(memoria_em, {n: impressoes[n] for n, (passou, _) in resultados.items() if passou},
                       {n: s for n, (_, s) in resultados.items()})

    tabela = [f"## A bateria do Delta-11 v7 no {SISTEMA}", "", "| Pulso | Resultado | Tempo |", "|---|---|---|"]
    for p in pulsos:
        if p.nome in da_memoria:
            tabela.append(f"| `{p.nome}` | passou (já tinha passado com estes mesmos arquivos) | 0 s |")
        else:
            passou, segundos = resultados[p.nome]
            tabela.append(f"| `{p.nome}` | {'passou' if passou else 'FALHOU'} | {segundos:.0f} s |")
    if falharam:
        tabela += ["", "## Onde cada pulso que falhou quebrou"]
        for nome in falharam:
            tabela += ["", f"### {nome}", "```", onde_quebrou(saidas / f"{nome}.txt"), "```"]
    if opcoes.resumo:
        with open(opcoes.resumo, "a", encoding="utf-8") as resumo:
            resumo.write("\n".join(tabela) + "\n")
    elif falharam:
        print("\n".join(tabela[tabela.index("## Onde cada pulso que falhou quebrou"):]))

    if falharam:
        print(f"FALHARAM no {SISTEMA}: {' '.join(falharam)}")
        print(f"A saída inteira de cada pulso está em {saidas}")
        return 1
    print(f"Os {len(pulsos)} pulsos passaram no {SISTEMA} ({time.monotonic() - inicio:.0f} s).")
    return 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
