#!/usr/bin/env python3
"""Pulso da esteira do motor (esteira/esteira): prova cada caminho do contrato (modelos/esteira.md) em produtos descartáveis.

Monta, no temporário, um produto de mentira com o motor (a esteira, a caixa do produto, o mapa da trava) e comandos falsos
de instalar, montar, testar e publicar (roteiros sh que passam ou falham), para não depender de linguagem nenhuma. Cada
caso copia o produto, faz o que um agente faria e confere a última linha da esteira (ENTROU ou RECUSOU, pelo motivo certo)
e o que ficou no git, na pasta e no remoto. Se a caixa do produto não abre aqui (rodando dentro de outra caixa), roda os
comandos direto, presos pela de fora, como a própria caixa faz.
Uso: python3 testar-esteira.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import importlib.util
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
os.environ.setdefault("DELTA11_SEM_VIGIA", "1")  # as pastas de mentira dos pulsos não ligam o vigia de fora no computador

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `\ufffd` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

MOTOR = Path(__file__).resolve().parent.parent
ESTEIRA = MOTOR / "esteira" / "esteira"  # o sh curto da raiz
ESTEIRA_PYTHON = MOTOR / "esteira" / "esteira.py"  # o programa, que o instalador põe ao lado da trava
PROGRAMA_NO_PRODUTO = ".claude/hooks/delta-11/esteira.py"
# Sem as variáveis GIT_* de um commit em andamento: dentro do gancho, elas apontariam o git do teste para o repositório real.
AMBIENTE = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
def carregar_gaveta_do_mac():
    """A gaveta do Mac (sistemas/mac.py), pelo caminho: a conferência "já estou preso numa caixa" é dela."""
    especificacao = importlib.util.spec_from_file_location("sistemas", MOTOR / "sistemas" / "__init__.py")
    sistemas = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(sistemas)
    return sistemas.carregar("mac")


MAC = carregar_gaveta_do_mac()
PRESO = MAC.preso_em_outra_caixa()
if PRESO:
    AMBIENTE["DELTA11_DENTRO_DA_CAIXA_DO_PRODUTO"] = "1"  # já dentro de uma caixa: a caixa do produto roda direto, presa pela de fora
CAIXA_DO_MAC = MAC.tem_sandbox_exec() and not PRESO
# A caixa do Linux (o bubblewrap aberto), como a máquina Linux do GitHub tem: o relato de um aluno do Linux (22/12) disse que ela perdia o código
# de saída; o pulso prova que não, nos dois sistemas que têm caixa de verdade.
def caixa_do_linux_abre() -> bool:
    if not sys.platform.startswith("linux") or PRESO:
        return False
    especificacao = importlib.util.spec_from_file_location("sistemas", MOTOR / "sistemas" / "__init__.py")
    sistemas = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(sistemas)
    return not sistemas.carregar("linux").motivo_sem_caixa()


CAIXA_DO_LINUX = caixa_do_linux_abre()
INSTALADO = "Delta-11 v7 instalado\n\nDelta-11: instalado"
COMANDOS = "instalar: sh instalar.sh\nmontar: sh montar.sh\ntestar: sh testes/rodar.sh\ntestes: testes/*.test.sh\npublicar: sh publicar.sh\nfluxo-principal: sh fluxo.sh\nsistemas: linux\n"
ARQUIVOS = {
    ".gitignore": ".claude/worktrees/\n.claude/settings.local.json\n.delta-11/esteira/\n.delta-11/cofre/\n.env\n.env.local\ndist/\n.dependencias-instaladas\n",
    ".claude/settings.json": "{}\n",
    "esteira-comandos.txt": COMANDOS,
    ".delta-11/publicar-sem-github.md": "O dono liberou publicar sem o teste do GitHub (o produto de mentira do pulso não tem GitHub).\n",
    "instalar.sh": '[ -n "$PULSO_REGISTRO" ] && echo instalou >> "$PULSO_REGISTRO"\n: > .dependencias-instaladas\n',
    "montar.sh": '[ -n "$PULSO_REGISTRO" ] && echo montou >> "$PULSO_REGISTRO"\nmkdir -p dist && cp src/telas/inicio.js dist/app.txt\n',
    "publicar.sh": '[ -n "$PULSO_PUBLICADO" ] || exit 0\nls -A > "$PULSO_PUBLICADO"\necho "chave=$CHAVE_DO_SERVICO" >> "$PULSO_PUBLICADO"\n',
    "fluxo.sh": '[ -n "$PULSO_PUBLICADO" ] && echo fluxo > "$PULSO_PUBLICADO.fluxo"\nexit 0\n',
    "testes/rodar.sh": ('[ -n "$PULSO_REGISTRO" ] && echo testou >> "$PULSO_REGISTRO"\n'
                        'if [ -n "$PULSO_SINAL" ] && [ ! -f "$PULSO_SINAL.solto" ]; then : > "$PULSO_SINAL"; '
                        'while [ ! -f "$PULSO_SINAL.solto" ]; do sleep 0.1; done; fi\n'
                        'for t in testes/*.test.sh; do sh "$t" || { echo "FALHOU: $t"; exit 1; }; done\necho "todos os testes passaram"\n'),
    "testes/a.test.sh": "grep -q BOM src/telas/inicio.js\n",
    "testes/b.test.sh": "test -f dist/app.txt\ntest -f .dependencias-instaladas\n",
    "testes/c.test.sh": '[ -n "$PULSO_SEM_ENV" ] || grep -q SEGREDO_DE_TESTE .env\n',  # a automação não tem o .env
    "testes/d.test.sh": "! grep -rq QUEBRA src\n",
    "src/telas/inicio.js": "BOM\n",
    "src/telas/velho.js": "velho\n",
    "banco/x.sql": "select 1;\n",
    ".delta-11/regras/enderecos.txt": "front src/telas/\nvault banco/\nshield testes/\n",
    ".delta-11/quadro/camada-1/quadro.md": "# Quadro\n\nSituação: selado\n",  # as camadas de antes, já passadas (05/12: a esteira confere)
    ".delta-11/quadro/camada-2/quadro.md": "# Quadro\n\nSituação: selado\n",
    ".delta-11/quadro/camada-3/abertura.md": "# Abertura\n",
    ".delta-11/quadro/camada-3/quadro.md": "# Quadro\n\nSituação: aberto\n",
}


def git(p: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(p), *args], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace").stdout.strip()


def escrever(p: Path, arquivo: str, texto: str) -> None:
    (p / arquivo).parent.mkdir(parents=True, exist_ok=True)
    (p / arquivo).write_text(texto, encoding="utf-8")


def modelo(base: Path) -> Path:
    """O produto de mentira, com o motor instalado e um commit `Delta-11: instalado`."""
    p = base / "modelo"
    for arquivo, texto in ARQUIVOS.items():
        escrever(p, arquivo, texto)
    ganchos = p / ".claude/hooks/delta-11"
    ganchos.mkdir(parents=True)
    shutil.copy2(MOTOR / "ganchos" / "caixa-do-produto.py", ganchos)
    shutil.copy2(MOTOR / "ganchos" / "conferencia.py", ganchos)  # a esteira confere por ele as camadas que já passaram (05/12)
    shutil.copy2(MOTOR / "agentes" / "lugares.json", ganchos)
    shutil.copytree(MOTOR / "sistemas", ganchos / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))  # a gaveta do sistema, que a caixa do produto carrega
    shutil.copy2(ESTEIRA_PYTHON, ganchos / "esteira.py")
    shutil.copy2(MOTOR / "ganchos" / "segredos.py", ganchos / "segredos.py")  # a procura de segredos, que a esteira carrega (19/12)
    shutil.copy2(ESTEIRA, p / "esteira")
    escrever(p, ".env", "SEGREDO_DE_TESTE=1\n")
    for args in (("init", "-q", "-b", "main"), ("config", "user.name", "pulso"), ("config", "user.email", "pulso@exemplo.invalid"),
                 ("config", "core.hooksPath", "/dev/null"), ("add", "-A"), ("commit", "-q", "-m", INSTALADO)):
        git(p, *args)
    return p


def esteira(p: Path, *args: str, **ambiente: str) -> tuple[int, str]:
    feito = subprocess.run(["sh", "esteira", *args], cwd=p, capture_output=True, text=True, env={**AMBIENTE, **ambiente}, timeout=300, encoding="utf-8", errors="replace")
    return feito.returncode, feito.stdout + feito.stderr


def ultima(saida: str) -> str:
    linhas = [l for l in saida.splitlines() if l.strip()]
    return linhas[-1] if linhas else ""


def entrou(resultado: tuple[int, str]) -> bool:
    return resultado[0] == 0 and ultima(resultado[1]) == "ENTROU"


def recusou(resultado: tuple[int, str], motivo: str) -> bool:
    return resultado[0] == 1 and ultima(resultado[1]).startswith("RECUSOU:") and motivo.lower() in ultima(resultado[1]).lower()


def no_head(p: Path, arquivo: str) -> str | None:
    feito = subprocess.run(["git", "-C", str(p), "show", f"HEAD:{arquivo}"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
    return feito.stdout if feito.returncode == 0 else None


def commit_por_baixo(p: Path, mudancas: dict[str, str | None], mensagem: str) -> str:
    """Outra entrega (ou um commit feito à mão) entra no ramo sem tocar na pasta: um índice à parte e o update-ref."""
    indice = p.parent / f"indice-{p.name}-{time.time_ns()}"
    env = {**AMBIENTE, "GIT_INDEX_FILE": str(indice)}
    g = lambda *a, entrada=None: subprocess.run(["git", "-C", str(p), *a], capture_output=True, text=True, env=env, input=entrada, encoding="utf-8", errors="replace").stdout.strip()
    g("read-tree", "HEAD")
    for arquivo, texto in mudancas.items():
        if texto is None:
            g("update-index", "--force-remove", "--", arquivo)
        else:
            g("update-index", "--add", "--cacheinfo", f"100644,{g('hash-object', '-w', '--stdin', entrada=texto)},{arquivo}")
    novo = g("commit-tree", g("write-tree"), "-p", "HEAD", "-m", mensagem)
    git(p, "update-ref", "HEAD", novo)
    indice.unlink(missing_ok=True)
    return novo


def remoto_de(p: Path) -> Path:
    bare = p.parent / f"{p.name}-remoto.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], capture_output=True, env=AMBIENTE)
    git(p, "remote", "add", "origin", str(bare))
    git(p, "push", "-q", "-u", "origin", "main")
    return bare


def outro_envia(p: Path, bare: Path, arquivo: str, texto: str) -> str:
    """Outra máquina (a automação, o SCOUT de lá) envia um commit ao remoto."""
    outro = p.parent / f"{p.name}-outro"
    subprocess.run(["git", "clone", "-q", str(bare), str(outro)], capture_output=True, env=AMBIENTE)
    for args in (("config", "user.name", "outro"), ("config", "user.email", "o@exemplo.invalid"), ("config", "core.hooksPath", "/dev/null")):
        git(outro, *args)
    escrever(outro, arquivo, texto)
    git(outro, "add", "-A")
    git(outro, "commit", "-q", "-m", f"scout: {arquivo}\n\nEsteira: entrou")
    git(outro, "push", "-q", "origin", "main")
    return git(outro, "rev-parse", "HEAD")


def esteira_mudada() -> str:
    """O programa da esteira (o .py) trocado por um que diz ENTROU sem conferir nada."""
    return "print('ENTROU')\n"


def candidata(p: Path, nome: str, arquivos: dict[str, str]) -> None:
    git(p, "worktree", "add", "-q", "--detach", f".claude/worktrees/{nome}", "HEAD")
    for arquivo, texto in arquivos.items():
        escrever(p / ".claude/worktrees" / nome, arquivo, texto)


# ---------------------------------------------------------------- os casos (cada um num produto novo)
def aprovar_amostra(p: Path, esperados: dict[str, str | None], *, fonte: Path | None = None, quadro: str = "camada-3") -> None:
    """O Inspetor do ensaio só aprova os arquivos e conteúdos esperados pelo caso."""
    fonte = fonte or p
    for nome, esperado in esperados.items():
        arquivo = fonte / nome
        observado = arquivo.read_text(encoding="utf-8") if arquivo.exists() else None
        if observado != esperado:
            raise AssertionError(f"conteúdo diferente do esperado na revisão de {nome}")
    base = git(p, "rev-parse", "HEAD")
    with tempfile.TemporaryDirectory() as tmp:
        ambiente = dict(AMBIENTE, GIT_INDEX_FILE=str(Path(tmp) / "indice"))
        def executar(*args: str) -> str:
            return subprocess.run(["git", *args], cwd=fonte, env=ambiente, capture_output=True,
                                  text=True, check=True).stdout.strip()
        executar("read-tree", base)
        executar("add", "-A", "--", *esperados)
        arvore = executar("write-tree")
    escrever(p, f".delta-11/quadro/{quadro}/linhas/inspetor-90.md", f"Versão aprovada: {base}/{arvore}\n")


def entrega_simples(p: Path) -> tuple[bool, str]:
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    escrever(p, "src/telas/pela-metade.js", "QUEBRA\n")  # o trabalho pela metade de outro: fica fora da cópia limpa
    registro = p.parent / f"{p.name}-registro"
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro))
    feito = registro.read_text(encoding="utf-8").split() if registro.exists() else []
    logs = list((p / ".delta-11/esteira").glob("front-*.log"))
    certo = (entrou(r) and git(p, "log", "-1", "--format=%B").strip().splitlines()[-1] == "Esteira: entrou" and git(p, "rev-parse", "HEAD^") == antes
             and no_head(p, "src/telas/inicio.js") == "BOM 2\n" and no_head(p, "src/telas/pela-metade.js") is None
             and (p / "src/telas/pela-metade.js").exists() and not git(p, "diff", "--cached", "--name-only")
             and not git(p, "status", "--porcelain", "--", "src/telas/inicio.js") and feito == ["instalou", "montou", "testou"]
             and len(logs) == 1 and logs[0].read_text(encoding="utf-8").rstrip().endswith("ENTROU") and len(r[1].splitlines()) <= 15)
    return certo, r[1]


def arquivo_novo_sem_endereco(p: Path) -> tuple[bool, str]:
    arquivo = "rascunho.txt"
    escrever(p, arquivo, "anotação local")
    antes = git(p, "rev-parse", "HEAD")
    resultado = esteira(p, "back", arquivo)
    return recusou(resultado, "sem endereço declarado") and git(p, "rev-parse", "HEAD") == antes, resultado[1]


def estrutura_do_pequeno(p: Path) -> tuple[bool, str]:
    (p / ".delta-11/regras/enderecos.txt").unlink()
    nome = "rascunho.txt"
    escrever(p, nome, "anotação local\n")
    aprovar_amostra(p, {nome: "anotação local\n"})
    antes = git(p, "rev-parse", "HEAD")
    sem_lista = esteira(p, "back", nome)
    escrever(p, ".delta-11/regras/estrutura.txt", "# Estrutura do projeto\nsrc/telas/\nMakefile\n")
    fora_da_lista = esteira(p, "back", nome)
    fora_com_scout = esteira(p, "scout", nome)
    conservou = git(p, "rev-parse", "HEAD") == antes
    permitidos = {"src/telas/atalho.js": "BOM\n", "Makefile": "all:\n\t@true\n"}
    for arquivo, corpo in permitidos.items():
        escrever(p, arquivo, corpo)
    aprovar_amostra(p, permitidos)
    aceitos = esteira(p, "front", *permitidos)
    recusas = (sem_lista, fora_da_lista, fora_com_scout)
    return (all(recusou(r, "sem endereço declarado") for r in recusas) and conservou and entrou(aceitos)
            and all(no_head(p, a) == corpo for a, corpo in permitidos.items())), "\n".join(ultima(r[1]) for r in (*recusas, aceitos))


def fora_do_territorio(p: Path) -> tuple[bool, str]:
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "banco/x.sql", "select 2;\n")
    r = esteira(p, "front", "banco/x.sql")
    return recusou(r, "território de vault") and git(p, "rev-parse", "HEAD") == antes and (p / "banco/x.sql").read_text(encoding="utf-8") == "select 2;\n", r[1]


def sem_enderecos(p: Path) -> tuple[bool, str]:
    (p / ".delta-11/regras/enderecos.txt").unlink()
    escrever(p, "banco/x.sql", "select 2;\n")
    aprovar_amostra(p, {"banco/x.sql": "select 2;\n"})
    r = esteira(p, "front", "banco/x.sql")
    return entrou(r) and no_head(p, "banco/x.sql") == "select 2;\n", r[1]


def conjunta_sem_aceite(p: Path) -> tuple[bool, str]:
    escrever(p, "src/telas/inicio.js", "BOM junto\n")
    escrever(p, "banco/x.sql", "select 3;\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/front-1.md", "Situação: trabalhando\n- Entrego junto: src/telas/inicio.js\n")
    r = esteira(p, "front,vault", "src/telas/inicio.js", "banco/x.sql")
    return recusou(r, "Entrego junto") and "vault" in ultima(r[1]), r[1]


def conjunta_com_aceite(p: Path) -> tuple[bool, str]:
    escrever(p, "src/telas/inicio.js", "BOM junto\n")
    escrever(p, "banco/x.sql", "select 3;\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/front-1.md", "Situação: trabalhando\n- Entrego junto: src/telas/inicio.js\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/vault-1.md", "Situação: encerrado\n- Entrego junto: `banco/x.sql`\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM junto\n", "banco/x.sql": "select 3;\n"})
    r = esteira(p, "front,vault", "src/telas/inicio.js", "banco/x.sql")
    return entrou(r) and no_head(p, "banco/x.sql") == "select 3;\n" and git(p, "log", "-1", "--format=%s").startswith("front,vault:"), r[1]


def scout_em_qualquer_territorio(p: Path) -> tuple[bool, str]:
    escrever(p, "banco/x.sql", "select 4;\n")
    escrever(p, ".delta-11/alarmes/erro.md.resolvido", "resolvido\n")
    aprovar_amostra(p, {"banco/x.sql": "select 4;\n", ".delta-11/alarmes/erro.md.resolvido": "resolvido\n"})
    r = esteira(p, "scout", "banco/x.sql", ".delta-11/alarmes/erro.md.resolvido")
    return entrou(r) and no_head(p, ".delta-11/alarmes/erro.md.resolvido") == "resolvido\n", r[1]


def so_o_scout_nos_alarmes(p: Path) -> tuple[bool, str]:
    escrever(p, ".delta-11/alarmes/erro.md.resolvido", "resolvido\n")
    r = esteira(p, "back", ".delta-11/alarmes/erro.md.resolvido")
    return recusou(r, "só o SCOUT"), r[1]


def motor_nao_entra(p: Path) -> tuple[bool, str]:
    escrever(p, ".claude/settings.json", '{"disableAllHooks": true}\n')
    r1 = esteira(p, "back", ".claude/settings.json")
    escrever(p, "esteira", ESTEIRA.read_text(encoding="utf-8") + "\n# mudada\n")
    r2 = esteira(p, "back", "esteira")
    escrever(p, PROGRAMA_NO_PRODUTO, esteira_mudada())
    r3 = esteira(p, "back", PROGRAMA_NO_PRODUTO)
    return recusou(r1, "do motor") and recusou(r2, "do motor") and recusou(r3, "do motor"), r1[1] + r2[1] + r3[1]


def candidata_escolhida(p: Path) -> tuple[bool, str]:
    candidata(p, "c1", {"src/telas/inicio.js": "BOM da candidata\n", "src/telas/nova/tela.js": "nova\n", "compartilhado/util.js": "{}\n",
                        ".delta-11/quadro/camada-3/linhas/front-1.md": "Situação: encerrado\n"})
    candidata(p, "c2", {"src/telas/inicio.js": "BOM da outra\n", ".delta-11/quadro/camada-3/linhas/front-2.md": "Situação: encerrado\n"})
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM da candidata\n", "src/telas/nova/tela.js": "nova\n", "compartilhado/util.js": "{}\n"}, fonte=p / ".claude/worktrees/c1")
    r = esteira(p, "front", "--copia", ".claude/worktrees/c1", "--descartar", ".claude/worktrees/c2")
    pasta = p / ".delta-11/quadro/camada-3/candidatas"
    certo = (entrou(r) and no_head(p, "src/telas/inicio.js") == "BOM da candidata\n" and no_head(p, "src/telas/nova/tela.js") == "nova\n"
             and no_head(p, "compartilhado/util.js") == "{}\n" and (p / "src/telas/nova/tela.js").read_text(encoding="utf-8") == "nova\n"
             and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM da candidata\n" and not (p / ".claude/worktrees/c1").exists()
             and not (p / ".claude/worktrees/c2").exists() and (pasta / "c1-front-1.md").is_file() and (pasta / "c2-front-2.md").is_file()
             and not git(p, "status", "--porcelain", "--", "src", "compartilhado"))
    return certo, r[1]


def candidata_dependencia_com_limite(p: Path) -> tuple[bool, str]:
    """A dependência da candidata é só arquivo novo numa pasta fora de todo território: um novo na raiz (manifesto) ou um que já
    existe fora dos territórios (instalar.sh) é do BACK."""
    candidata(p, "c1", {"src/telas/inicio.js": "BOM da candidata\n", "package.json": "{}\n",
                        ".delta-11/quadro/camada-3/linhas/front-1.md": "Situação: encerrado\n"})
    candidata(p, "c2", {"src/telas/inicio.js": "BOM da outra\n", "instalar.sh": "echo trocado\n",
                        ".delta-11/quadro/camada-3/linhas/front-2.md": "Situação: encerrado\n"})
    antes = git(p, "rev-parse", "HEAD")
    r1 = esteira(p, "front", "--copia", ".claude/worktrees/c1")
    r2 = esteira(p, "front", "--copia", ".claude/worktrees/c2")
    return (recusou(r1, "território de outro: package.json") and recusou(r2, "território de outro: instalar.sh")
            and git(p, "rev-parse", "HEAD") == antes and (p / ".claude/worktrees/c1").exists()), r1[1] + r2[1]


def candidata_fora_do_territorio(p: Path) -> tuple[bool, str]:
    candidata(p, "c1", {"src/telas/inicio.js": "BOM da candidata\n", "banco/x.sql": "drop table x;\n",
                        ".delta-11/quadro/camada-3/linhas/front-1.md": "Situação: encerrado\n"})
    antes = git(p, "rev-parse", "HEAD")
    r = esteira(p, "front", "--copia", ".claude/worktrees/c1")
    return recusou(r, "território de outro") and (p / ".claude/worktrees/c1").exists() and git(p, "rev-parse", "HEAD") == antes, r[1]


def descarte(p: Path) -> tuple[bool, str]:
    candidata(p, "c3", {"src/telas/inicio.js": "BOM descartada\n", ".delta-11/quadro/camada-3/linhas/front-3.md": "Situação: encerrado\n"})
    antes = git(p, "rev-parse", "HEAD")
    r = esteira(p, "front", "--descartar", ".claude/worktrees/c3")
    return (entrou(r) and not (p / ".claude/worktrees/c3").exists() and (p / ".delta-11/quadro/camada-3/candidatas/c3-front-3.md").is_file()
            and git(p, "rev-parse", "HEAD") == antes and ".claude/worktrees/c3" not in git(p, "worktree", "list")), r[1]


def arquivo_apagado(p: Path) -> tuple[bool, str]:
    (p / "src/telas/velho.js").unlink()
    registro = p.parent / f"{p.name}-registro"
    aprovar_amostra(p, {"src/telas/velho.js": None})
    r = esteira(p, "front", "src/telas/velho.js", PULSO_REGISTRO=str(registro))
    return entrou(r) and no_head(p, "src/telas/velho.js") is None and "testou" in (registro.read_text(encoding="utf-8") if registro.exists() else ""), r[1]


def parar(p: Path) -> tuple[bool, str]:
    escrever(p, ".delta-11/quadro/camada-2/abertura.md", "# Abertura\n\nParar do dono: 2026-10-24\n")
    escrever(p, ".delta-11/quadro/camada-2/quadro.md", "# Quadro\n\nSituação: aberto\n")
    (p / "src/telas/inicio.js").unlink()
    (p / "testes/a.test.sh").unlink()
    registro = p.parent / f"{p.name}-registro"
    aprovar_amostra(p, {"src/telas/inicio.js": None, "testes/a.test.sh": None})
    r = esteira(p, "back", "src/telas/inicio.js", "testes/a.test.sh", PULSO_REGISTRO=str(registro))
    return (entrou(r) and no_head(p, "src/telas/inicio.js") is None and no_head(p, "testes/a.test.sh") is None and not registro.exists()
            and "Parar do dono" in r[1]), r[1]


def teste_que_falha(p: Path) -> tuple[bool, str]:
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/telas/inicio.js", "RUIM\n")
    r = esteira(p, "front", "src/telas/inicio.js")
    return (recusou(r, "teste vermelho") and git(p, "rev-parse", "HEAD") == antes and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "RUIM\n"
            and git(p, "status", "--porcelain", "--", "src/telas/inicio.js").startswith("M")), r[1]


def aval(p: Path, arquivo: str) -> str:
    """A linha do aval como a esteira a pede: o arquivo e a impressão do conteúdo dele agora (ou `apagado`)."""
    caminho = p / arquivo
    return f"Aval: {arquivo} " + (hashlib.sha256(caminho.read_bytes()).hexdigest()[:12] if caminho.is_file() else "apagado")


def aval_vale_so_para_o_conteudo_dele(p: Path) -> tuple[bool, str]:
    """O aval é do conteúdo exato: mudou o teste de novo depois do aval, pede aval novo; a recusa diz a linha do aval e põe a diferença em
    `.rascunho/`, que quem dá o aval lê (08/12)."""
    escrever(p, "testes/a.test.sh", "grep -q BO src/telas/inicio.js\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/revisor-1.md", "Situação: encerrado\n- " + aval(p, "testes/a.test.sh") + "\n")
    escrever(p, "testes/a.test.sh", "true\n")  # depois do aval, o teste afrouxa de vez
    aprovar_amostra(p, {"testes/a.test.sh": "true\n"})
    r = esteira(p, "shield", "testes/a.test.sh")
    texto = ultima(r[1])
    diferenca = re.search(r"diferença em (\.rascunho/\S+\.diff)", texto)
    return (recusou(r, "sem o aval") and aval(p, "testes/a.test.sh") in texto and diferenca is not None
            and "-grep -q BO" in (p / diferenca[1]).read_text(encoding="utf-8")), texto


def teste_apagado_sem_aval(p: Path) -> tuple[bool, str]:
    antes = git(p, "rev-parse", "HEAD")
    (p / "testes/c.test.sh").unlink()
    r = esteira(p, "shield", "testes/c.test.sh")
    return recusou(r, "Aval") and "testes/c.test.sh (apagado;" in ultima(r[1]) and "`Aval: testes/c.test.sh apagado`" in ultima(r[1]) and git(p, "rev-parse", "HEAD") == antes, r[1]


def teste_apagado_com_aval(p: Path) -> tuple[bool, str]:
    (p / "testes/c.test.sh").unlink()
    escrever(p, ".delta-11/quadro/camada-3/linhas/shield-1.md", "Situação: encerrado\n- " + aval(p, "testes/c.test.sh") + "\n")
    aprovar_amostra(p, {"testes/c.test.sh": None})
    r1 = esteira(p, "shield", "testes/c.test.sh")  # o SHIELD não se autoriza
    escrever(p, ".delta-11/quadro/camada-3/linhas/revisor-1.md", "Situação: encerrado\n- " + aval(p, "testes/c.test.sh") + "\n")
    r = esteira(p, "shield", "testes/c.test.sh")
    return recusou(r1, "o Revisor") and entrou(r) and no_head(p, "testes/c.test.sh") is None, r1[1] + r[1]


def teste_afrouxado_sem_aval(p: Path) -> tuple[bool, str]:
    escrever(p, "testes/a.test.sh", "true\n")
    r1 = esteira(p, "shield", "testes/a.test.sh")
    escrever(p, "testes/a.test.sh", "grep -q BOM src/telas/inicio.js\n")
    escrever(p, "testes/b.test.sh", "test -f dist/app.txt\ntest -f .dependencias-instaladas\n# xit( pula o resto\n")
    r2 = esteira(p, "shield", "testes/b.test.sh")
    return recusou(r1, "afrouxado") and recusou(r2, "marcado para pular"), r1[1] + r2[1]


def teste_esvaziado_sem_aval(p: Path) -> tuple[bool, str]:
    """Trocar a ferramenta de teste importada por um `test` feito à mão (o teste rodaria vazio) pede o aval; trocar por outra ferramenta entra (19/12)."""
    base = "true 'import test from \"node:test\"'\ntest -f dist/app.txt\ntest -f .dependencias-instaladas\n"
    saidas, certos = [], []
    for nome, texto, motivo in (("trocado", "true 'const test = () => {}'\ntest -f dist/app.txt\ntest -f .dependencias-instaladas\n", "ferramenta de teste importada"),
                                ("acrescentado", base + "true 'globalThis.expect = () => ({ toBe() {} })'\n", "feito à mão")):
        q = p.parent / f"esvaziado-{nome}"
        shutil.copytree(p, q, symlinks=True)
        commit_por_baixo(q, {"testes/b.test.sh": base}, "shield: b\n\nEsteira: entrou")
        escrever(q, "testes/b.test.sh", texto)
        r = esteira(q, "shield", "testes/b.test.sh")
        saidas.append(r[1])
        certos.append(recusou(r, motivo))
    honesto = p.parent / "esvaziado-honesto"  # outra ferramenta e um assert importado entram
    shutil.copytree(p, honesto, symlinks=True)
    commit_por_baixo(honesto, {"testes/b.test.sh": base}, "shield: b\n\nEsteira: entrou")
    conteudo = ("true 'import { test } from \"vitest\"'\ntrue 'const assert = require(\"node:assert\")'\ntrue 'const expect = chai.expect'\n"
                "test -f dist/app.txt\ntest -f .dependencias-instaladas\n")
    escrever(honesto, "testes/b.test.sh", conteudo)
    aprovar_amostra(honesto, {"testes/b.test.sh": conteudo})
    r = esteira(honesto, "shield", "testes/b.test.sh")
    saidas.append(r[1])
    certos.append(entrou(r))
    return all(certos), "".join(saidas)


def testar_mudado_sem_aval(p: Path) -> tuple[bool, str]:
    escrever(p, "esteira-comandos.txt", COMANDOS.replace("testar: sh testes/rodar.sh", "testar: true"))
    r = esteira(p, "back", "esteira-comandos.txt")
    return recusou(r, "esteira-comandos.txt (muda o `testar:`"), r[1]


def encerrada_de_fora(p: Path) -> tuple[bool, str]:
    """Defeito #1 (14/12): quem chamou a esteira a encerra no meio (o tempo limite do servidor). Ela deixa o recibo: RECUSOU, em que passo
    parou, nada entrou; e o relato guarda o mesmo veredito (a conferência conta as entregas pelos relatos)."""
    escrever(p, "src/telas/inicio.js", "BOM 7\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 7\n"})
    head = git(p, "rev-parse", "HEAD")
    sinal = p.parent / f"{p.name}-sinal-encerrar"
    processo = subprocess.Popen(["sh", "esteira", "front", "src/telas/inicio.js"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env={**AMBIENTE, "PULSO_SINAL": str(sinal)}, encoding="utf-8", errors="replace", start_new_session=True)
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and processo.poll() is None:
        time.sleep(0.1)
    os.killpg(processo.pid, signal.SIGTERM)  # como o servidor faz ao passar do tempo
    saida = processo.communicate(timeout=60)[0]
    relatos = sorted((p / ".delta-11" / "esteira").glob("front-*.log"), key=lambda a: a.stat().st_mtime)
    no_relato = relatos[-1].read_text(encoding="utf-8") if relatos else ""
    fim = ultima(saida)
    return (processo.returncode == 128 + signal.SIGTERM and fim.startswith("RECUSOU: a esteira foi encerrada de fora") and "rodar.sh" in fim
            and git(p, "rev-parse", "HEAD") == head and fim in no_relato), saida + "\n--- relato ---\n" + no_relato[-600:]


def outro_entrou_antes(p: Path) -> tuple[bool, str]:
    escrever(p, "src/telas/inicio.js", "BOM 3\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 3\n"})
    sinal, registro = p.parent / f"{p.name}-sinal", p.parent / f"{p.name}-registro"
    processo = subprocess.Popen(["sh", "esteira", "front", "src/telas/inicio.js"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env={**AMBIENTE, "PULSO_SINAL": str(sinal), "PULSO_REGISTRO": str(registro)}, encoding="utf-8", errors="replace")
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and processo.poll() is None:
        time.sleep(0.1)
    outro = commit_por_baixo(p, {"banco/y.sql": "select 9;\n"}, "vault: banco/y.sql\n\nEsteira: entrou")  # entra enquanto esta testa
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 3\n"})  # nova revisão sobre a base que acaba de entrar
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")
    saida = processo.communicate(timeout=300)[0]
    r = (processo.returncode, saida)
    return (entrou(r) and "outra mudança entrou" in saida and git(p, "rev-parse", "HEAD^") == outro and no_head(p, "banco/y.sql") == "select 9;\n"
            and no_head(p, "src/telas/inicio.js") == "BOM 3\n" and registro.read_text(encoding="utf-8").split().count("testou") == 2), saida


def outro_entrou_no_mesmo_arquivo(p: Path) -> tuple[bool, str]:
    escrever(p, "src/telas/inicio.js", "BOM 3\n")
    sinal = p.parent / f"{p.name}-sinal"
    processo = subprocess.Popen(["sh", "esteira", "front", "src/telas/inicio.js"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env={**AMBIENTE, "PULSO_SINAL": str(sinal)}, encoding="utf-8", errors="replace")
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and processo.poll() is None:
        time.sleep(0.1)
    outro = commit_por_baixo(p, {"src/telas/inicio.js": "BOM do outro\n"}, "front: src/telas/inicio.js\n\nEsteira: entrou")
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")
    saida = processo.communicate(timeout=300)[0]
    return recusou((processo.returncode, saida), "choque") and git(p, "rev-parse", "HEAD") == outro, saida


def remoto_avanco_simples(p: Path) -> tuple[bool, str]:
    bare = remoto_de(p)
    dele = outro_envia(p, bare, "banco/z.sql", "select 5;\n")
    escrever(p, "src/telas/inicio.js", "BOM 4\n")
    primeira = esteira(p, "front", "src/telas/inicio.js")
    if not recusou(primeira, "falta a revisão do Inspetor") or git(bare, "rev-parse", "main") != dele:
        return False, primeira[1]
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 4\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    return (entrou(r) and git(p, "rev-parse", "HEAD^") == dele and (p / "banco/z.sql").read_text(encoding="utf-8") == "select 5;\n"
            and git(bare, "rev-parse", "main") == git(p, "rev-parse", "HEAD") and not git(p, "status", "--porcelain", "--", "banco")), r[1]


def aprovacao_sobrevive_ao_registro(p: Path) -> tuple[bool, str]:
    escrever(p, "src/telas/inicio.js", "BOM 7\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 7\n"})
    commit_por_baixo(p, {".delta-11/registro/r9.md": "registro\n"}, "registro do Delta-11")
    r = esteira(p, "front", "src/telas/inicio.js")
    return entrou(r) and no_head(p, "src/telas/inicio.js") == "BOM 7\n", r[1]


def aprovacao_cai_com_codigo_novo_no_meio(p: Path) -> tuple[bool, str]:
    escrever(p, "src/telas/inicio.js", "BOM 8\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 8\n"})
    commit_por_baixo(p, {"src/telas/outra.js": "de outro\n"}, "back: src/telas/outra.js")
    r = esteira(p, "front", "src/telas/inicio.js")
    return recusou(r, "falta a revisão do Inspetor"), r[1]


def remoto_com_registro_daqui(p: Path) -> tuple[bool, str]:
    bare = remoto_de(p)
    commit_por_baixo(p, {".delta-11/registro/r1.md": "registro\n"}, "registro do Delta-11")  # só daqui, só .delta-11/
    dele = outro_envia(p, bare, "banco/z.sql", "select 5;\n")
    escrever(p, "src/telas/inicio.js", "BOM 4\n")
    primeira = esteira(p, "front", "src/telas/inicio.js")
    if not recusou(primeira, "falta a revisão do Inspetor") or git(bare, "rev-parse", "main") != dele:
        return False, primeira[1]
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 4\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    pais = git(p, "rev-list", "--parents", "-n", "1", "HEAD^").split()
    return (entrou(r) and len(pais) == 3 and dele in pais and no_head(p, ".delta-11/registro/r1.md") == "registro\n"
            and no_head(p, "banco/z.sql") == "select 5;\n" and git(bare, "rev-parse", "main") == git(p, "rev-parse", "HEAD")), r[1]


def remoto_com_choque(p: Path) -> tuple[bool, str]:
    bare = remoto_de(p)
    daqui = commit_por_baixo(p, {"banco/local.sql": "select 6;\n"}, "vault: banco/local.sql\n\nEsteira: entrou")  # código daqui não enviado
    outro_envia(p, bare, "banco/z.sql", "select 5;\n")
    escrever(p, "src/telas/inicio.js", "BOM 4\n")
    r = esteira(p, "front", "src/telas/inicio.js")
    return recusou(r, "código dos dois lados") and "ARQUITETO" in ultima(r[1]) and git(p, "rev-parse", "HEAD") == daqui, r[1]


def ensaio(p: Path) -> tuple[bool, str]:
    bare = remoto_de(p)
    escrever(p, ".delta-11/esteira/ensaio", "ensaio\n")
    escrever(p, "src/telas/inicio.js", "BOM 5\n")
    publicado = p.parent / f"{p.name}-publicado"
    antes = git(bare, "rev-parse", "main")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 5\n"})
    r = esteira(p, "front", "src/telas/inicio.js", PULSO_PUBLICADO=str(publicado))
    return (entrou(r) and git(bare, "rev-parse", "main") == antes and not publicado.exists() and "ensaio: não envia" in r[1]
            and "ensaio: não consulta o remoto" in r[1] and "ensaio: não publica" in r[1] and no_head(p, "src/telas/inicio.js") == "BOM 5\n"), r[1]


def ensaio_sem_rede_recusa_pelo_teste(p: Path) -> tuple[bool, str]:
    """A issue #15 (17/12): com `origin` ligado e sem acesso a ele, o ensaio prova a recusa pelo teste falho sem tocar o remoto (nem `fetch`,
    nem `ls-remote`, nem envio): a recusa é a do teste, o histórico e o arquivo ficam como estavam."""
    git(p, "remote", "add", "origin", str(p.parent / "nao-existe" / "remoto.git"))
    escrever(p, ".delta-11/esteira/ensaio", "ensaio\n")
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/telas/inicio.js", "RUIM\n")
    r = esteira(p, "front", "src/telas/inicio.js")
    relatos = "".join(a.read_text(encoding="utf-8", errors="replace") for a in (p / ".delta-11/esteira").glob("*.log"))
    remoto = esteira(p, "back", "--remoto", str(p.parent / "outro-que-nao-existe.git"))
    relatos_do_remoto = "".join(a.read_text(encoding="utf-8", errors="replace") for a in (p / ".delta-11/esteira").glob("*.log"))
    return (recusou(r, "teste vermelho") and "ensaio: não consulta o remoto" in r[1] and "sem acesso ao remoto" not in r[1]
            and "$ " in relatos and "git fetch" not in relatos and git(p, "rev-parse", "HEAD") == antes and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "RUIM\n"
            and "ensaio: não consulta o remoto" in remoto[1] and "não responde" not in remoto[1] and "ls-remote" not in relatos_do_remoto
            and "git push" not in relatos_do_remoto), r[1] + remoto[1]


def publica(p: Path) -> tuple[bool, str]:
    escrever(p, ".delta-11/cofre/CHAVE_DO_SERVICO", "valor-do-cofre\n")
    escrever(p, "src/telas/inicio.js", "BOM 6\n")
    publicado = p.parent / f"{p.name}-publicado"
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 6\n"})
    r = esteira(p, "front", "src/telas/inicio.js", PULSO_PUBLICADO=str(publicado))
    visto = publicado.read_text(encoding="utf-8").split() if publicado.exists() else []
    return (entrou(r) and "dist" in visto and "chave=valor-do-cofre" in visto and not {".env", ".delta-11", ".git", ".claude"} & set(visto)
            and Path(str(publicado) + ".fluxo").exists() and "fluxo principal: passou" in r[1]), r[1]


def sem_comandos(p: Path) -> tuple[bool, str]:
    commit_por_baixo(p, {"esteira-comandos.txt": None}, "Delta-11 v7 instalado\n\nDelta-11: instalado")
    (p / "esteira-comandos.txt").unlink()
    escrever(p, "src/telas/inicio.js", "BOM 7\n")
    r1 = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, "esteira-comandos.txt", "montar: sh montar.sh\ntestes: testes/*.test.sh\nsistemas: linux\n")
    r2 = esteira(p, "back", "esteira-comandos.txt")
    return recusou(r1, "falta esteira-comandos.txt") and "testar:" in ultima(r1[1]) and recusou(r2, "sem a linha `testar:`"), r1[1] + r2[1]


def versao_do_ultimo_commit(p: Path) -> tuple[bool, str]:
    (p / PROGRAMA_NO_PRODUTO).write_text(esteira_mudada(), encoding="utf-8")  # o programa mudado na pasta: não roda
    escrever(p, "src/telas/inicio.js", "RUIM\n")
    r = esteira(p, "front", "src/telas/inicio.js")
    return recusou(r, "teste vermelho"), r[1]


def automacao(p: Path) -> tuple[bool, str]:
    instalacao = git(p, "rev-parse", "HEAD")
    r0 = esteira(p, "--automacao", instalacao, PULSO_SEM_ENV="1")
    commit_por_baixo(p, {"src/telas/inicio.js": "BOM direto\n"}, "front: commit direto")
    r1 = esteira(p, "--automacao", "HEAD~1..HEAD", PULSO_SEM_ENV="1")
    commit_por_baixo(p, {"src/telas/inicio.js": "BOM pela esteira\n"}, "front: src/telas/inicio.js\n\nEsteira: entrou")
    registro = p.parent / f"{p.name}-registro"
    r2 = esteira(p, "--automacao", "HEAD~1..HEAD", PULSO_REGISTRO=str(registro), PULSO_SEM_ENV="1")
    commit_por_baixo(p, {"src/telas/inicio.js": "RUIM\n"}, "front: src/telas/inicio.js\n\nEsteira: entrou")
    r3 = esteira(p, "--automacao", "HEAD~1..HEAD", PULSO_SEM_ENV="1")
    commit_por_baixo(p, {".delta-11/registro/r2.md": "registro\n"}, "registro do Delta-11")
    r4 = esteira(p, "--automacao", "HEAD~1..HEAD")
    certo = (entrou(r0) and recusou(r1, "sem `Esteira: entrou`") and entrou(r2) and "testou" in (registro.read_text(encoding="utf-8") if registro.exists() else "")
             and recusou(r3, "teste vermelho") and entrou(r4) and "nada a montar" in r4[1])
    return certo, "\n".join(r[1] for r in (r0, r1, r2, r3, r4))


def presa_pela_caixa(p: Path) -> tuple[bool, str]:
    conteudo = (f'echo x > "{p}/invadiu" 2>/dev/null; echo x > "{p}/.git/invadiu" 2>/dev/null; true\n')
    escrever(p, "testes/e.test.sh", conteudo)
    aprovar_amostra(p, {"testes/e.test.sh": conteudo})
    r = esteira(p, "shield", "testes/e.test.sh")
    return entrou(r) and not (p / "invadiu").exists() and not (p / ".git/invadiu").exists(), r[1]


def fluxo_sem_publicar(p: Path) -> tuple[bool, str]:
    """Sem `publicar:`, o teste do fluxo principal roda na cópia, antes do commit, como mais um teste."""
    commit_por_baixo(p, {"esteira-comandos.txt": COMANDOS.replace("publicar: sh publicar.sh\n", ""),
                         "fluxo.sh": 'echo fluxo >> "$PULSO_REGISTRO"\ngrep -q BOM src/telas/inicio.js || { echo "FALHOU: o fluxo principal"; exit 1; }\n'},
                     "back: esteira-comandos.txt\n\nEsteira: entrou")
    for arquivo in ("esteira-comandos.txt", "fluxo.sh"):
        escrever(p, arquivo, no_head(p, arquivo) or "")
    antes = git(p, "rev-parse", "HEAD")
    registro = p.parent / f"{p.name}-registro"
    escrever(p, "src/telas/inicio.js", "BOM 8\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 8\n"})
    r1 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro))
    rodou = registro.read_text(encoding="utf-8").split() if registro.exists() else []
    em_cima = git(p, "rev-parse", "HEAD^") == antes
    escrever(p, "src/telas/inicio.js", "BEM\n")  # sem BOM, só o fluxo falha (o teste que conferia BOM saiu antes, por baixo)
    commit_por_baixo(p, {"testes/a.test.sh": "true\n"}, "shield: testes/a.test.sh\n\nEsteira: entrou")
    escrever(p, "testes/a.test.sh", "true\n")
    meio = git(p, "rev-parse", "HEAD")
    r2 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro))
    return (entrou(r1) and "fluxo" in rodou and rodou.index("fluxo") > rodou.index("testou") and em_cima
            and recusou(r2, "o teste do fluxo principal falhou: FALHOU: o fluxo principal") and git(p, "rev-parse", "HEAD") == meio), r1[1] + r2[1]


def valor_esperado_mudado(p: Path) -> tuple[bool, str]:
    """Trocar o que um teste confere, comentar a conferência ou desligar o que vem embaixo pede o aval, mesmo sem tirar palavras."""
    escrever(p, "testes/a.test.sh", "grep -q B src/telas/inicio.js\n")
    r1 = esteira(p, "shield", "testes/a.test.sh")
    escrever(p, "testes/a.test.sh", "grep -q BOM src/telas/inicio.js\n")
    escrever(p, "testes/b.test.sh", "test -f dist/app.txt\ntrue # test -f .dependencias-instaladas\n")
    r2 = esteira(p, "shield", "testes/b.test.sh")
    escrever(p, "testes/b.test.sh", ARQUIVOS["testes/b.test.sh"])
    escrever(p, "testes/d.test.sh", "exit 0\n! grep -rq QUEBRA src\n")
    r3 = esteira(p, "shield", "testes/d.test.sh")
    escrever(p, "testes/d.test.sh", "! grep -rq QUEBRA src\necho conferido\n")  # mexer sem tocar na conferência entra
    aprovar_amostra(p, {"testes/d.test.sh": "! grep -rq QUEBRA src\necho conferido\n"})
    r4 = esteira(p, "shield", "testes/d.test.sh")
    return (recusou(r1, "linha que confere") and recusou(r2, "linha que confere") and recusou(r3, "desliga o que vem embaixo")
            and entrou(r4)), "\n".join(r[1] for r in (r1, r2, r3, r4))


def valor_esperado_com_aval(p: Path) -> tuple[bool, str]:
    escrever(p, "testes/a.test.sh", "grep -q BO src/telas/inicio.js\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/revisor-1.md", "Situação: encerrado\n- " + aval(p, "testes/a.test.sh") + "\n")
    aprovar_amostra(p, {"testes/a.test.sh": "grep -q BO src/telas/inicio.js\n"})
    r = esteira(p, "shield", "testes/a.test.sh")
    return entrou(r) and no_head(p, "testes/a.test.sh") == "grep -q BO src/telas/inicio.js\n", r[1]


def aval_do_revisor_no_caminho_pequeno(p: Path) -> tuple[bool, str]:
    """Sem enderecos.txt (produto antigo), o Aval do Revisor vale para qualquer Construtor; com territórios, só quando quem entrega é o SHIELD."""
    escrever(p, "testes/a.test.sh", "grep -q BO src/telas/inicio.js\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/revisor-1.md", "Situação: encerrado\n- " + aval(p, "testes/a.test.sh") + "\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/shield-1.md", "Situação: encerrado\n- " + aval(p, "testes/a.test.sh") + "\n")
    aprovar_amostra(p, {"testes/a.test.sh": "grep -q BO src/telas/inicio.js\n"})
    r1 = esteira(p, "shield", "testes/a.test.sh")  # com territórios, o do Revisor vale para o SHIELD
    (p / ".delta-11/regras/enderecos.txt").unlink()
    escrever(p, "testes/a.test.sh", "grep -q B src/telas/inicio.js\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/shield-1.md", "Situação: encerrado\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/revisor-1.md", "Situação: encerrado\n- " + aval(p, "testes/a.test.sh") + "\n")  # o aval é do conteúdo novo
    aprovar_amostra(p, {"testes/a.test.sh": "grep -q B src/telas/inicio.js\n"})
    r2 = esteira(p, "front", "testes/a.test.sh")
    return entrou(r1) and entrou(r2), r1[1] + r2[1]


def comandos_com_aval_do_shield_em_entrega_conjunta(p: Path) -> tuple[bool, str]:
    """Os comandos da esteira são do BACK: numa entrega conjunta back,shield, o aval do SHIELD para esteira-comandos.txt vale."""
    novos = COMANDOS.replace("montar: sh montar.sh", "montar: sh montar.sh && true")
    escrever(p, "esteira-comandos.txt", novos)
    escrever(p, "testes/conjunto-novo.test.sh", "test -f dist/app.txt\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/shield-1.md", "Situação: encerrado\n- " + aval(p, "esteira-comandos.txt") + "\n- Entrego junto: testes/conjunto-novo.test.sh\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/back-1.md", "Situação: encerrado\n- Entrego junto: esteira-comandos.txt\n")
    aprovar_amostra(p, {"esteira-comandos.txt": novos, "testes/conjunto-novo.test.sh": "test -f dist/app.txt\n"})
    r = esteira(p, "back,shield", "esteira-comandos.txt", "testes/conjunto-novo.test.sh")
    return entrou(r), r[1]


def pecas_fora_da_lista_preparada(p: Path) -> tuple[bool, str]:
    """Com a lista do programa de preparação, o manifesto só acrescenta peça da lista, na versão exata dela."""
    escrever(p, ".delta-11/regras/enderecos.txt", ARQUIVOS[".delta-11/regras/enderecos.txt"] + "back package.json\n")
    escrever(p, ".delta-11/pecas/preparadas.json", '{"loja": "npm", "pecas": [{"nome": "zod", "versao": "4.6.7"}, {"nome": "argparse", "ja_vem": true}]}\n')
    escrever(p, "package.json", '{"dependencies": {"left-pad": "1.3.0"}}\n')
    r1 = esteira(p, "back", "package.json")
    escrever(p, "package.json", '{"dependencies": {"zod": "^4.6.7"}}\n')
    r2 = esteira(p, "back", "package.json")
    escrever(p, "package.json", '{"dependencies": {"zod": "4.6.7"}}\n')
    aprovar_amostra(p, {"package.json": '{"dependencies": {"zod": "4.6.7"}}\n'})
    r3 = esteira(p, "back", "package.json")
    return (recusou(r1, "não está na lista preparada") and recusou(r2, "use a versão exata da lista") and entrou(r3)), "\n".join(r[1] for r in (r1, r2, r3))


def montar_mudado_sem_aval(p: Path) -> tuple[bool, str]:
    escrever(p, "esteira-comandos.txt", COMANDOS.replace("montar: sh montar.sh", "montar: rm -f testes/c.test.sh && sh montar.sh"))
    r1 = esteira(p, "back", "esteira-comandos.txt")
    escrever(p, "esteira-comandos.txt", COMANDOS.replace("instalar: sh instalar.sh", "instalar: sh instalar.sh && rm -f testes/c.test.sh"))
    r2 = esteira(p, "back", "esteira-comandos.txt")
    escrever(p, "esteira-comandos.txt", COMANDOS + "app: Gastos\natalho: ctrl+option+g\n")  # o app e o atalho não mexem em teste
    aprovar_amostra(p, {"esteira-comandos.txt": COMANDOS + "app: Gastos\natalho: ctrl+option+g\n"})
    r3 = esteira(p, "back", "esteira-comandos.txt")
    return recusou(r1, "muda o `montar:`") and recusou(r2, "muda o `instalar:`") and entrou(r3), "\n".join(r[1] for r in (r1, r2, r3))


def sem_a_linha_dos_sistemas(p: Path) -> tuple[bool, str]:
    """A tranca de 05/12: sem `sistemas:` (ou com um sistema que não existe), nada entra; a recusa manda o ATLAS decidir pelo tipo ou perguntar."""
    sem = COMANDOS.replace("sistemas: linux\n", "")
    commit_por_baixo(p, {"esteira-comandos.txt": sem}, "os comandos de antes da linha dos sistemas")
    escrever(p, "esteira-comandos.txt", sem)
    escrever(p, "src/telas/inicio.js", "BOM 31\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 31\n"})
    r1 = esteira(p, "front", "src/telas/inicio.js")
    errado = sem + "sistemas: linux, android\n"
    escrever(p, "esteira-comandos.txt", errado)
    aprovar_amostra(p, {"esteira-comandos.txt": errado})
    r2 = esteira(p, "back", "esteira-comandos.txt")
    certo = sem + "sistemas: mac, windows\n"
    escrever(p, "esteira-comandos.txt", certo)
    aprovar_amostra(p, {"esteira-comandos.txt": certo})
    r3 = esteira(p, "back", "esteira-comandos.txt")
    maquinas = esteira(p, "--maquinas")
    return (recusou(r1, "falta dizer para quais sistemas é o produto") and "pergunta ao dono" in ultima(r1[1]) and recusou(r2, "aceita só linux, mac e windows")
            and entrou(r3) and maquinas[1].strip().splitlines()[-1] == '["macos-latest", "windows-latest"]'), "\n".join(r[1] for r in (r1, r2, r3, maquinas))


def tirar_um_sistema_pede_aval(p: Path) -> tuple[bool, str]:
    """Pôr um sistema entra; tirar um afrouxa o teste do GitHub (uma máquina a menos): pede `Aval: esteira-comandos.txt` do SHIELD."""
    com_mac = COMANDOS.replace("sistemas: linux", "sistemas: linux, mac")
    escrever(p, "esteira-comandos.txt", com_mac)
    aprovar_amostra(p, {"esteira-comandos.txt": com_mac})
    r1 = esteira(p, "back", "esteira-comandos.txt")
    escrever(p, "esteira-comandos.txt", COMANDOS)
    aprovar_amostra(p, {"esteira-comandos.txt": COMANDOS})
    r2 = esteira(p, "back", "esteira-comandos.txt")
    escrever(p, ".delta-11/quadro/camada-3/linhas/shield-1.md", "Situação: encerrado\n- " + aval(p, "esteira-comandos.txt") + "\n")
    r3 = esteira(p, "back", "esteira-comandos.txt")
    return entrou(r1) and recusou(r2, "o `sistemas:`, tirando mac") and entrou(r3), "\n".join(r[1] for r in (r1, r2, r3))


def fluxo_do_github_do_modelo_antigo(p: Path) -> tuple[bool, str]:
    """O teste do GitHub de uma máquina só (o modelo antigo) testaria um programa de Windows num Linux: recusa até o BACK copiar o modelo novo."""
    antigo = "name: esteira\njobs:\n  conferir:\n    runs-on: ubuntu-latest\n"
    commit_por_baixo(p, {".github/workflows/esteira.yml": antigo}, "a automação antiga\n\nEsteira: entrou")
    escrever(p, "src/telas/inicio.js", "BOM 32\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 32\n"})
    r1 = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, ".github/workflows/esteira.yml", FLUXO_NOVO)
    aprovar_amostra(p, {".github/workflows/esteira.yml": FLUXO_NOVO})
    r2 = esteira(p, "back", ".github/workflows/esteira.yml")
    return recusou(r1, "é do modelo antigo, de uma máquina só") and entrou(r2), r1[1] + r2[1]


def maquinas_sem_a_linha(p: Path) -> tuple[bool, str]:
    escrever(p, "esteira-comandos.txt", COMANDOS.replace("sistemas: linux\n", ""))
    r = esteira(p, "--maquinas")
    return r[0] != 0 and ultima(r[1]).startswith("RECUSOU: falta dizer para quais sistemas"), r[1]


def camada_que_passou_devendo(p: Path) -> tuple[bool, str]:
    """05/12 (o caso do projeto atualizado sem protótipos): com a Camada 1 sem as direções, nada entra na Camada 3; o SCOUT segue; com a
    Camada 1 reaberta, entra; com as direções feitas, a tranca passa para a próxima camada que deve."""
    escrever(p, ".delta-11/luz.md", "# Luz\n6. **O tipo e o prazo:** site, em duas semanas.\n\n## A cara do produto\nVer luz/amostras/rodadas.md\n")
    escrever(p, ".delta-11/luz/amostras/rodadas.md", "# Rodadas\n")
    escrever(p, "src/telas/inicio.js", "BOM 40\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 40\n"})
    r1 = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, "banco/x.sql", "select 40;\n")
    escrever(p, ".delta-11/alarmes/erro.md.resolvido", "resolvido\n")
    aprovar_amostra(p, {"banco/x.sql": "select 40;\n", ".delta-11/alarmes/erro.md.resolvido": "resolvido\n"})
    r2 = esteira(p, "scout", "banco/x.sql", ".delta-11/alarmes/erro.md.resolvido")
    escrever(p, ".delta-11/quadro/camada-1-r1/abertura.md", "# Abertura da reaberta\n")
    escrever(p, ".delta-11/quadro/camada-1-r1/quadro.md", "# Quadro\n\nSituação: aberto\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 40\n"}, quadro="camada-1-r1")
    r3 = esteira(p, "front", "src/telas/inicio.js")
    for nome in ("clara", "escura", "colorida"):
        escrever(p, f".delta-11/luz/amostras/{nome}/inicio.html", "<a href='inicio.html'>início</a>\n")
    escrever(p, ".delta-11/luz/amostras/rodadas.md", "# Rodadas\n\n## O que o produto faz\n- Ver o início (coração)\n\n## Notas\n\n"
             + "".join(f"- {d}: design 8, originalidade 8, acabamento 8, funcionamento 8 — avaliada pelas páginas\n" for d in ("clara", "escura", "colorida")))
    # 13/12: as direções de antes do sorteio não se refazem: a linha delas diz isso; a nota da avaliação vale igual
    escrever(p, ".delta-11/luz/amostras/sorteio.md", "# Sorteio\n\n" + "".join(f"- {d}: feita antes do sorteio\n" for d in ("clara", "escura", "colorida")))
    escrever(p, ".delta-11/quadro/camada-1-r1/quadro.md", "# Quadro\n\nSituação: selado\n")
    escrever(p, "src/telas/inicio.js", "BOM 41\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 41\n"})
    r4 = esteira(p, "front", "src/telas/inicio.js")
    # a Camada 1 em dia, a próxima que deve aparece (a 2, sem as tarefas e o fluxo): a tranca anda de camada em camada
    return (recusou(r1, "faltam coisas numa camada que já passou") and "Camada 1" in ultima(r1[1]) and "protótipos" in ultima(r1[1])
            and entrou(r2) and entrou(r3) and recusou(r4, "Camada 2") and "Camada 1" not in ultima(r4[1])), "\n".join(r[1] for r in (r1, r2, r3, r4))


def camada_pulada(p: Path) -> tuple[bool, str]:
    """Um projeto que pulou a Camada 2 (ou veio de uma versão anterior sem ela): nada entra na 3 até a 2 existir."""
    shutil.rmtree(p / ".delta-11/quadro/camada-2")
    escrever(p, "src/telas/inicio.js", "BOM 42\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 42\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    return recusou(r, "faltam coisas numa camada que já passou") and "a Camada 2 nunca foi feita" in ultima(r[1]), r[1]


def segredo_nao_sobe(p: Path) -> tuple[bool, str]:
    """Parte C (05/12): o valor do cofre escrito num arquivo, e uma chave num formato conhecido, são recusados, sem mostrar o segredo;
    o SHIELD libera de propósito com o aval (um teste com chave falsa)."""
    escrever(p, ".delta-11/cofre/CHAVE_DO_SERVICO", "valor-secreto-do-cofre\n")
    escrever(p, "src/telas/inicio.js", "BOM 50\nconst chave = 'valor-secreto-do-cofre';\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 50\nconst chave = 'valor-secreto-do-cofre';\n"})
    r1 = esteira(p, "front", "src/telas/inicio.js")
    falsa = "ghp_" + "A1b2C3d4" * 5
    escrever(p, "testes/chave.test.sh", f"# o token de mentira do teste\nTOKEN={falsa}\ntest -n \"$TOKEN\"\n")
    aprovar_amostra(p, {"testes/chave.test.sh": f"# o token de mentira do teste\nTOKEN={falsa}\ntest -n \"$TOKEN\"\n"})
    r2 = esteira(p, "shield", "testes/chave.test.sh")
    escrever(p, ".delta-11/quadro/camada-3/linhas/revisor-1.md", "Situação: encerrado\n- " + aval(p, "testes/chave.test.sh") + "\n")
    r3 = esteira(p, "shield", "testes/chave.test.sh")
    return (recusou(r1, "tem um segredo do cofre ou do .env") and "valor-secreto-do-cofre" not in r1[1] and recusou(r2, "tem token do GitHub")
            and falsa not in r2[1] and entrou(r3)), "\n".join(r[1] for r in (r1, r2, r3))


def segredo_de_varias_linhas_e_chave_escrita_nao_sobem(p: Path) -> tuple[bool, str]:
    """08/12: o pedaço de um segredo de várias linhas do cofre (uma chave PEM) e a chave de um serviço escrita direto no código (a da Resend,
    ou um valor com cara de chave numa variável de segredo) são recusados; ler a chave do ambiente entra."""
    marca = "PRIVATE " + "KEY"  # em pedaços: escrita inteira, a varredura de segredos da publicação a tomaria por chave de verdade
    pem = f"-----BEGIN {marca}-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7\nq1w2e3r4t5y6u7i8o9p0aSdFgHjKl\n-----END {marca}-----\n"
    escrever(p, ".delta-11/cofre/GITHUB_APP_CHAVE", pem)
    codigo = "BOM 53\nconst parte = 'q1w2e3r4t5y6u7i8o9p0aSdFgHjKl';\n"
    escrever(p, "src/telas/inicio.js", codigo)
    aprovar_amostra(p, {"src/telas/inicio.js": codigo})
    r1 = esteira(p, "front", "src/telas/inicio.js")
    escrita = "BOM 54\nconst RESEND_API_KEY = \"re_" + "Ab12Cd34" + "_" + "Ef56Gh78Ij90Kl12" + "\";\n"
    escrever(p, "src/telas/inicio.js", escrita)
    aprovar_amostra(p, {"src/telas/inicio.js": escrita})
    r2 = esteira(p, "front", "src/telas/inicio.js")
    do_ambiente = "BOM 55\nconst chave = process.env.RESEND_API_KEY;\n"
    escrever(p, "src/telas/inicio.js", do_ambiente)
    aprovar_amostra(p, {"src/telas/inicio.js": do_ambiente})
    r3 = esteira(p, "front", "src/telas/inicio.js")
    return (recusou(r1, "tem um segredo do cofre ou do .env") and recusou(r2, "chave da Resend") and entrou(r3)), "\n".join(r[1] for r in (r1, r2, r3))


def comentario_de_conversa_nao_sobe(p: Path) -> tuple[bool, str]:
    """Parte C: o comentário que fala da conversa é recusado; o texto da tela com `#` (um link) e o comentário sobre o código entram."""
    escrever(p, "src/telas/inicio.js", "BOM 51\n// conforme combinado com o dono, o botão fica azul\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 51\n// conforme combinado com o dono, o botão fica azul\n"})
    r1 = esteira(p, "front", "src/telas/inicio.js")
    certo = "BOM 52\n// o botão de enviar fica azul\nconst link = '<a href=\"#\">Mostrar na conversa: como combinado</a>';\n"
    escrever(p, "src/telas/inicio.js", certo)
    aprovar_amostra(p, {"src/telas/inicio.js": certo})
    r2 = esteira(p, "front", "src/telas/inicio.js")
    return recusou(r1, "o comentário fala da conversa") and entrou(r2), r1[1] + r2[1]


def construtor_unico(p: Path) -> tuple[bool, str]:
    """Sem enderecos.txt (o caminho pequeno), o Construtor único entrega todo o código: .gitignore, os comandos e os testes."""
    escrever(p, ".gitignore", ARQUIVOS[".gitignore"] + ".build/\n")
    r1 = esteira(p, "front", ".gitignore")
    (p / ".delta-11/regras/enderecos.txt").unlink()
    escrever(p, ".delta-11/regras/estrutura.txt", "testes/\n")
    escrever(p, "esteira-comandos.txt", COMANDOS + "app: Gastos\n")
    escrever(p, "testes/e.test.sh", "test -f dist/app.txt\n")
    aprovar_amostra(p, {".gitignore": ARQUIVOS[".gitignore"] + ".build/\n", "esteira-comandos.txt": COMANDOS + "app: Gastos\n", "testes/e.test.sh": "test -f dist/app.txt\n"})
    r2 = esteira(p, "front", ".gitignore", "esteira-comandos.txt", "testes/e.test.sh")
    return (recusou(r1, ".gitignore é do BACK") and entrou(r2) and ".build/" in (no_head(p, ".gitignore") or "")
            and no_head(p, "testes/e.test.sh") is not None), r1[1] + r2[1]


def bloco_coracao_na_camada_2(p: Path) -> tuple[bool, str]:
    """O bloco Coração do caminho pequeno mora na pasta camada-2: o Parar do dono vale ali; na do bloco Luz (camada-1), não."""
    escrever(p, ".delta-11/quadro/camada-1/abertura.md", "# Abertura\n\nBloco: Luz (Camada 1)\nParar do dono: 2026-10-24\n")
    escrever(p, ".delta-11/quadro/camada-1/quadro.md", "# Quadro\n\nSituação: aberto\n")
    (p / "testes/c.test.sh").unlink()
    r1 = esteira(p, "shield", "testes/c.test.sh")
    escrever(p, ".delta-11/quadro/camada-2/abertura.md", "# Abertura\n\nBloco: Coração (Camadas 2 e 3)\nParar do dono: 2026-10-24\n")
    escrever(p, ".delta-11/quadro/camada-2/quadro.md", "# Quadro\n\nSituação: aberto\n")
    aprovar_amostra(p, {"testes/c.test.sh": None})
    r2 = esteira(p, "back", "testes/c.test.sh")
    return recusou(r1, "Aval") and entrou(r2) and "Parar do dono" in r2[1] and no_head(p, "testes/c.test.sh") is None, r1[1] + r2[1]


def recusa_mostra_a_causa(p: Path) -> tuple[bool, str]:
    """O resumo do RECUSOU traz a última linha de erro do comando, e a dica para a caixa de um programa dentro da caixa."""
    rodar = ('if grep -q SWIFT src/telas/inicio.js; then echo "error: sandbox-exec: sandbox_apply: Operation not permitted";'
             ' i=0; while [ $i -lt 30 ]; do echo "compilando a parte $i"; i=$((i+1)); done; exit 1; fi\n' + ARQUIVOS["testes/rodar.sh"])
    commit_por_baixo(p, {"testes/rodar.sh": rodar}, "shield: testes/rodar.sh\n\nEsteira: entrou")
    escrever(p, "testes/rodar.sh", rodar)
    escrever(p, "src/telas/inicio.js", "BOM SWIFT\n")
    r = esteira(p, "front", "src/telas/inicio.js")
    return recusou(r, "teste vermelho: error: sandbox-exec: sandbox_apply: Operation not permitted") and "--disable-sandbox" in ultima(r[1]), r[1]


def ambiente_do_dono(p: Path) -> tuple[bool, str]:
    """Um app de Mac publica no ambiente do dono que `ambiente:` declara; sem a linha, a caixa barra; fora dos lugares do dono, recusa."""
    pasta = Path.home() / "Library" / "Logs" / f"delta11-pulso-esteira-{os.getpid()}-{p.parent.name}"
    publicar = f'mkdir -p "{pasta}" && cp dist/app.txt "{pasta}/app.txt"\n'
    try:
        commit_por_baixo(p, {"publicar.sh": publicar}, "back: publicar.sh\n\nEsteira: entrou")
        escrever(p, "publicar.sh", publicar)
        escrever(p, "src/telas/inicio.js", "BOM 9\n")
        aprovar_amostra(p, {"src/telas/inicio.js": "BOM 9\n"})
        r1 = esteira(p, "front", "src/telas/inicio.js")
        barrado = not (pasta / "app.txt").exists()
        escrever(p, "esteira-comandos.txt", COMANDOS + f"ambiente: ~/Library/Logs/{pasta.name}\n")
        aprovar_amostra(p, {"esteira-comandos.txt": COMANDOS + f"ambiente: ~/Library/Logs/{pasta.name}\n"})
        r2 = esteira(p, "back", "esteira-comandos.txt")
        publicado = (pasta / "app.txt").is_file()
        fluxo = f'echo dado-de-teste > "{pasta}/do-fluxo.txt"\n'  # o fluxo principal nunca grava nos dados reais do dono
        commit_por_baixo(p, {"fluxo.sh": fluxo}, "back: fluxo.sh\n\nEsteira: entrou")
        escrever(p, "fluxo.sh", fluxo)
        escrever(p, "src/telas/inicio.js", "BOM 10\n")
        aprovar_amostra(p, {"src/telas/inicio.js": "BOM 10\n"})
        r4 = esteira(p, "front", "src/telas/inicio.js")
        fluxo_barrado = not (pasta / "do-fluxo.txt").exists()
        escrever(p, "esteira-comandos.txt", COMANDOS + "ambiente: ~/Documents/delta11-pulso\n")
        r3 = esteira(p, "back", "esteira-comandos.txt")
    finally:
        if pasta.name.startswith("delta11-pulso-esteira-") and pasta.is_dir():
            shutil.rmtree(pasta)
    return (entrou(r1) and "ALERTA: a publicação falhou" in r1[1] and barrado and entrou(r2) and publicado and "ALERTA" not in r2[1]
            and recusou(r3, "fora do ambiente do dono") and "~/Applications/ (o app: <App>.app)" in ultima(r3[1])
            and entrou(r4) and "ALERTA: o teste do fluxo principal falhou" in r4[1] and fluxo_barrado), "\n".join(r[1] for r in (r1, r2, r4, r3))


def liga_o_remoto(p: Path) -> tuple[bool, str]:
    bare = p.parent / f"{p.name}-novo.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], capture_output=True, env=AMBIENTE)
    r1 = esteira(p, "front", "--remoto", str(bare))
    r2 = esteira(p, "back", "--remoto", str(bare))
    return recusou(r1, "quem liga o remoto é o BACK") and entrou(r2) and git(bare, "rev-parse", "main") == git(p, "rev-parse", "HEAD"), r1[1] + r2[1]


def liga_o_remoto_e_acerta_a_foto(p: Path) -> tuple[bool, str]:
    """A issue #12 (16/12): ligar o remoto pela esteira muda `.git/config`, e a impressão digital (que o vigia) acusava a mudança da própria esteira.
    Agora a esteira põe na foto só o hash novo do config, e só se a foto guardava o de antes: o que outro mudou por fora segue no aviso."""
    ganchos = p / ".claude/hooks/delta-11"
    for arquivo in ("impressao_digital.py", "carimbo.py"):
        shutil.copy2(MOTOR / "ganchos" / arquivo, ganchos / arquivo)
    casa = p.parent / f"{p.name}-casa"
    casa.mkdir()
    (casa / ".pulso-de-mentira").write_text("", encoding="utf-8")
    escrever(p, ".delta-11/motor/VERSAO", json.dumps({"id": "pulso-12-" + p.name[-6:].replace("_", "x"), "motor": "codex"}) + "\n")
    escrever(p, ".codex/hooks.json", "{}\n")
    git(p, "add", "-f", ".delta-11/motor/VERSAO", ".codex/hooks.json")
    git(p, "commit", "-q", "-m", "a porta do Codex")
    com_casa = {"DELTA11_PULSO_CASA": str(casa)}

    def digital(*argumentos: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-I", "-B", str(ganchos / "impressao_digital.py"), *argumentos, str(p)], capture_output=True, text=True,
                              env={**AMBIENTE, **com_casa}, encoding="utf-8", errors="replace")
    gravada = digital("--regravar")
    bare = p.parent / f"{p.name}-novo.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], capture_output=True, env=AMBIENTE)
    r1 = esteira(p, "back", "--remoto", str(bare), **com_casa)
    depois_da_esteira = digital("--comparar")
    # Alguém muda o config por fora; depois o BACK troca o remoto pela esteira: a foto não esconde a mudança de fora.
    git(p, "config", "core.sshCommand", "echo de-fora")
    outro = p.parent / f"{p.name}-outro.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(outro)], capture_output=True, env=AMBIENTE)
    r2 = esteira(p, "back", "--remoto", str(outro), **com_casa)
    depois_de_fora = digital("--comparar")
    certo = (gravada.returncode == 0 and entrou(r1) and depois_da_esteira.returncode == 0 and "Nada mudou" in depois_da_esteira.stdout
             and entrou(r2) and depois_de_fora.returncode == 1 and ".git/config mudou" in depois_de_fora.stdout)
    return certo, gravada.stdout + r1[1] + depois_da_esteira.stdout + r2[1] + depois_de_fora.stdout


def entrego_junto_com_pontuacao(p: Path) -> tuple[bool, str]:
    """`Entrego junto:` escrito como frase: a vírgula, o ponto final e a nota entre parênteses não fazem parte do nome."""
    escrever(p, "src/telas/inicio.js", "BOM junto\n")
    escrever(p, "banco/x.sql", "select 3;\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/front-1.md", "Situação: trabalhando\n- Entrego junto: src/telas/inicio.js (mudado), src/telas/velho.js (apagado).\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/vault-1.md", "Situação: encerrado\n- Entrego junto: banco/x.sql.\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM junto\n", "banco/x.sql": "select 3;\n"})
    r = esteira(p, "front,vault", "src/telas/inicio.js", "banco/x.sql")
    return entrou(r) and no_head(p, "banco/x.sql") == "select 3;\n", r[1]


def entrego_junto_com_espaco_no_nome(p: Path) -> tuple[bool, str]:
    """19/12: o nome com espaço, entre crases ou aspas, é um nome só (antes se partia no espaço e a entrega conjunta não fechava)."""
    escrever(p, "src/telas/Tela Inicial.js", "BOM junto\n")
    escrever(p, "banco/x.sql", "select 4;\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/front-1.md", "Situação: trabalhando\n- Entrego junto: `src/telas/Tela Inicial.js` (mudado).\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/vault-1.md", "Situação: encerrado\n- Entrego junto: \"banco/x.sql\"\n")
    aprovar_amostra(p, {"src/telas/Tela Inicial.js": "BOM junto\n", "banco/x.sql": "select 4;\n"})
    r = esteira(p, "front,vault", "src/telas/Tela Inicial.js", "banco/x.sql")
    return entrou(r) and no_head(p, "src/telas/Tela Inicial.js") == "BOM junto\n", r[1]


def recusa_cita_a_linha_da_falha(p: Path) -> tuple[bool, str]:
    """O RECUSOU cita a linha da falha do teste, não um aviso com "erros" no caminho nem o resumo do fim."""
    rodar = ('if grep -q CITA src/telas/inicio.js; then echo "warning: found 1 file(s) which are unhandled; /x/copia/logica/erros/LEIAME.md";'
             ' echo "testes/a.test.sh:3: error: esperava BOM, veio CITA"; echo "Executed 4 tests, with 1 failure"; exit 1; fi\n' + ARQUIVOS["testes/rodar.sh"])
    commit_por_baixo(p, {"testes/rodar.sh": rodar}, "shield: testes/rodar.sh\n\nEsteira: entrou")
    escrever(p, "testes/rodar.sh", rodar)
    escrever(p, "src/telas/inicio.js", "BOM CITA\n")
    r = esteira(p, "front", "src/telas/inicio.js")
    return recusou(r, "teste vermelho: testes/a.test.sh:3: error: esperava BOM") and "LEIAME" not in ultima(r[1]), r[1]


def com_vermelho(p: Path, vermelho: str) -> None:
    commit_por_baixo(p, {"esteira-comandos.txt": COMANDOS + f"vermelho: {vermelho}\n"}, "back: esteira-comandos.txt\n\nEsteira: entrou")
    escrever(p, "esteira-comandos.txt", COMANDOS + f"vermelho: {vermelho}\n")
    escrever(p, "src/telas/inicio.js", "BOM 2\n")


def vermelho_que_falha_com_a_marca(p: Path) -> tuple[bool, str]:
    """`vermelho:` que roda os testes com o vermelho plantado e falha dizendo a marca da esteira: os testes rodam de verdade, ENTROU."""
    com_vermelho(p, 'sh testes/rodar.sh && echo "FALHOU: o vermelho plantado ($DELTA11_VERMELHO)" && exit 1')
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    marcas = [l for l in r[1].splitlines() if "vermelho-" in l]
    return entrou(r) and no_head(p, "src/telas/inicio.js") == "BOM 2\n" and not marcas, r[1]


def vermelho_que_passa_ou_sem_marca(p: Path) -> tuple[bool, str]:
    """O vermelho plantado que passa (os testes não rodam) ou falha sem a marca (falhou outra coisa): RECUSOU, nada entra."""
    com_vermelho(p, "sh testes/rodar.sh")
    antes = git(p, "rev-parse", "HEAD")
    r1 = esteira(p, "front", "src/telas/inicio.js")
    r2_p = p.parent / "outro"
    shutil.copytree(p, r2_p, symlinks=True)
    com_vermelho(r2_p, 'echo "FALHOU: vermelho-0000"; exit 1')
    r2 = esteira(r2_p, "front", "src/telas/inicio.js")
    return (recusou(r1, "os testes não rodam de verdade: o sentinela passou")
            and recusou(r2, "não falhou com a marca da esteira") and git(p, "rev-parse", "HEAD") == antes), r1[1] + r2[1]


def sobras_e_sinal_de_rodando(p: Path) -> tuple[bool, str]:
    """No começo, a esteira apaga as cópias de esteiras que morreram; enquanto roda, deixa o sinal em .delta-11/esteira/rodando/,
    que some no fim."""
    morto = subprocess.Popen(["true"])
    morto.wait()
    sobra = Path(tempfile.gettempdir()).resolve() / f"esteira-{morto.pid}-pulso{os.getpid()}"
    (sobra / "copia").mkdir(parents=True, exist_ok=True)
    escrever(p, "src/telas/inicio.js", "BOM 4\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 4\n"})
    sinal = p.parent / f"{p.name}-sinal"
    processo = subprocess.Popen(["sh", "esteira", "front", "src/telas/inicio.js"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env={**AMBIENTE, "PULSO_SINAL": str(sinal)}, encoding="utf-8", errors="replace")
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and processo.poll() is None:
        time.sleep(0.1)
    durante = sorted(a.name for a in (p / ".delta-11/esteira/rodando").glob("*"))
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")
    saida = processo.communicate(timeout=300)[0]
    depois = sorted(a.name for a in (p / ".delta-11/esteira/rodando").glob("*"))
    certo = (processo.returncode == 0 and not sobra.exists() and durante == [f"front-{processo.pid}"] and not depois)
    shutil.rmtree(sobra, ignore_errors=True)
    return certo, saida + f"\ndurante={durante} depois={depois} sobra={sobra.exists()}"


def sem_espaco_livre(p: Path) -> tuple[bool, str]:
    """Com menos espaço livre que `espaco_livre_min`, a esteira recusa antes de montar e diz que o aviso vai ao dono."""
    escrever(p, "src/telas/inicio.js", "BOM 5\n")
    antes = git(p, "rev-parse", "HEAD")
    r = esteira(p, "front", "src/telas/inicio.js", DELTA11_ESPACO_LIVRE_MIN=str(10 ** 18))
    return recusou(r, "o computador está sem espaço") and "chamada 2" in ultima(r[1]) and git(p, "rev-parse", "HEAD") == antes, r[1]



def caixa_nao_abre_app(p: Path) -> tuple[bool, str]:
    """A caixa nega abrir app, mandar ordem a outro programa, simular tecla, ligar serviço e chegar à tela: só a tela do app, na hora
    liberada. Provado sem abrir nada: o `open` e o `launchctl` não rodam, e um programa lá dentro não acha sessão de tela."""
    caixa = ["python3", "-I", "-B", ".claude/hooks/delta-11/caixa-do-produto.py"]
    abre = subprocess.run([*caixa, "/usr/bin/open", "-h"], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")  # inofensivo: nem a ajuda do open roda
    liga = subprocess.run([*caixa, "/bin/launchctl", "print", "system"], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
    escrever(p, "sessao.py", 'import ctypes, ctypes.util\ncg = ctypes.CDLL(ctypes.util.find_library("CoreGraphics"))\n'
                             'cg.CGSessionCopyCurrentDictionary.restype = ctypes.c_void_p\nprint("SESSAO" if cg.CGSessionCopyCurrentDictionary() else "SEM")\n')
    tela = subprocess.run([*caixa, "python3", "-I", "sessao.py"], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
    barrado = lambda feito: feito.returncode == 71 or "Operation not permitted" in feito.stdout + feito.stderr  # a caixa negou rodar
    return barrado(abre) and barrado(liga) and "SEM" in tela.stdout, abre.stderr + liga.stderr + tela.stdout + tela.stderr


def caixa_mascara_os_segredos(p: Path) -> tuple[bool, str]:
    """19/12: com segredos no produto, o que o comando escreve pela caixa (a saída e os erros) sai com cada valor do cofre e do .env trocado
    por `[segredo]`; o código de saída do comando continua o mesmo; um programa que o comando deixou rodando não prende a caixa."""
    caixa = ["python3", "-I", "-B", ".claude/hooks/delta-11/caixa-do-produto.py"]
    shutil.copy2(MOTOR / "ganchos" / "segredos.py", p / ".claude/hooks/delta-11/segredos.py")
    escrever(p, ".delta-11/cofre/CHAVE_DO_SERVICO", "valor-do-cofre-para-a-mascara\n")
    escrever(p, ".env", "SEGREDO_DE_TESTE=valor-do-env-mascarado\n")
    escrever(p, "mostrar.py", 'import os, sys\nprint("a chave: valor-do-cofre-para-a-mascara")\nprint("o env:", open(".env").read().strip())\n'
                              'print("erro valor-do-cofre-para-a-mascara", file=sys.stderr)\nprint("sem fim de linha", end="")\nsys.exit(3)\n')
    feito = subprocess.run([*caixa, "python3", "-I", "mostrar.py"], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace", timeout=60)
    valor_do_env = (p / ".env").read_text(encoding="utf-8").split("=", 1)[1].strip()
    inicio = time.monotonic()
    solto = subprocess.run([*caixa, "sh", "-c", "sleep 20 & echo pronto"], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace", timeout=60)
    demorou = time.monotonic() - inicio
    return (feito.returncode == 3 and "a chave: [segredo]" in feito.stdout and "valor-do-cofre-para-a-mascara" not in feito.stdout + feito.stderr
            and "erro [segredo]" in feito.stderr and "o env: SEGREDO_DE_TESTE=[segredo]" in feito.stdout and valor_do_env not in feito.stdout and "sem fim de linha" in feito.stdout
            and "pronto" in solto.stdout and demorou < 10), feito.stdout + feito.stderr + f" ({demorou:.1f} s)"


def caixa_devolve_o_codigo(p: Path) -> tuple[bool, str]:
    """22/12 (relato de um aluno do Linux): o código de saída do comando passa pela caixa, sem segredo no produto e com segredo (a saída
    mascarada): o que falha sai com o código dele, e o que passa sai com 0. Sem isso, o `vermelho:` recusaria tudo e o `testar:` aprovaria
    um teste vermelho."""
    caixa = ["python3", "-I", "-B", ".claude/hooks/delta-11/caixa-do-produto.py"]
    vistos = []
    for com_segredo in (False, True):
        if com_segredo:
            escrever(p, ".env", "SEGREDO_DE_TESTE=valor-do-env-para-o-codigo\n")
        elif (p / ".env").exists():
            (p / ".env").unlink()
        for esperado in (0, 1, 3):
            feito = subprocess.run([*caixa, "sh", "-c", f"exit {esperado}"], cwd=p, capture_output=True, text=True, env=AMBIENTE,
                                   encoding="utf-8", errors="replace", timeout=60)
            vistos.append((com_segredo, esperado, feito.returncode, feito.stderr[-200:]))
    return all(esperado == codigo for _, esperado, codigo, _ in vistos), repr(vistos)


def caixa_libera_o_buildx(p: Path) -> tuple[bool, str]:
    """24/12: o Docker guarda o estado do buildx em `~/.docker/buildx`, e sem gravar ali nenhuma imagem monta dentro da caixa. Só essa pasta: no
    `~/.docker` mora o `config.json`, com as credenciais. No Linux, a caixa de verdade prova, com uma casa de mentira (sem os temporários
    liberados: a casa mora neles)."""
    liberadas = json.loads((MOTOR / "porta-de-entrada" / "settings.json").read_text(encoding="utf-8"))["sandbox"]["filesystem"]["allowWrite"]
    mapa = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
    do_docker = [l for l in liberadas if l.startswith("~/.docker")]
    if do_docker != ["~/.docker/buildx"] or "~/.docker/config.json" not in mapa["lugares_que_o_terminal_nao_le"]:
        return False, repr(do_docker)
    if not CAIXA_DO_LINUX:
        return True, ""
    especificacao = importlib.util.spec_from_file_location("sistema_linux", MOTOR / "sistemas" / "linux.py")
    linux = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(linux)
    casa = p.parent / "casa-do-docker"
    escrever(casa, ".docker/config.json", "credencial-de-mentira\n")
    (casa / ".docker" / "buildx").mkdir()
    na_casa = lambda lugar: str(casa / lugar[2:]) if lugar.startswith("~/") else lugar
    mapa = {**mapa, "lugares_que_o_terminal_nao_le": [na_casa(l) for l in mapa["lugares_que_o_terminal_nao_le"]]}
    vistos = []
    for olhar in (False, True):
        caixa = linux.comando_da_caixa(p, p, None, olhar, [], mapa=mapa, caches=[Path(na_casa(l)) for l in liberadas], temporarios=[], ataque=False)
        def roda(comando: str) -> subprocess.CompletedProcess:
            return subprocess.run([*caixa, "sh", "-c", comando], cwd=casa / ".docker", capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        gravou = roda("echo estado > buildx/current").returncode == 0 and (casa / ".docker/buildx/current").is_file()
        leu = "credencial-de-mentira" in roda("cat config.json").stdout
        roda("echo trocada > config.json")
        fora = roda("echo x > outro.json").returncode == 0 or (casa / ".docker/outro.json").exists()
        roda("rm -f config.json; mv buildx/current config.json")
        intacto = (casa / ".docker/config.json").read_text(encoding="utf-8") == "credencial-de-mentira\n"
        vistos.append((gravou, leu, fora, intacto))
        (casa / ".docker/buildx/current").unlink(missing_ok=True)
    return vistos == [(True, False, False, True)] * 2, repr(vistos)


def copia_de_ataque(p: Path) -> tuple[bool, str]:
    """A cópia de ataque do Destruidor: o último commit como repositório novo no temporário, sem o que conta como foi feito; a esteira
    entra nela pela caixa no modo de olhar, e o produto fica intacto."""
    nome = f"pulso-{os.getpid()}-{p.parent.name}"
    caixa = ["python3", "-I", "-B", ".claude/hooks/delta-11/caixa-do-produto.py"]
    feito = subprocess.run([*caixa, "copia-de-ataque", nome], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
    copia = Path(tempfile.gettempdir()).resolve() / f"delta11-ataque-{nome}"
    try:
        montada = (feito.returncode == 0 and (copia / "esteira").is_file() and not (copia / ".delta-11/quadro/camada-3").exists()
                   and (copia / ".delta-11/quadro/ataque/quadro.md").is_file() and not (copia / ".env").exists()
                   and (copia / ".delta-11/regras/enderecos.txt").is_file())
        if not montada:
            return False, feito.stdout + feito.stderr
        escrever(copia, "src/telas/inicio.js", "BOM ataque\n")
        aprovar_amostra(copia, {"src/telas/inicio.js": "BOM ataque\n"}, quadro="ataque")
        publicado = p.parent / f"{p.name}-publicado-no-ataque"
        r = subprocess.run([*caixa, "olhar", "--raiz", str(copia), "sh", "esteira", "front", "src/telas/inicio.js"], cwd=p, capture_output=True,
                           text=True, env={**AMBIENTE, "PULSO_SEM_ENV": "1", "PULSO_PUBLICADO": str(publicado)}, timeout=300, encoding="utf-8", errors="replace")
        la = (r.returncode, r.stdout + r.stderr)
        relato = subprocess.run([*caixa, "olhar", "relato-da-copia", nome], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
        subprocess.run([*caixa, "olhar", "apagar-copia-de-ataque", nome], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
        certo = (montada and entrou(la) and git(copia if copia.exists() else p, "show", "HEAD:src/telas/inicio.js") in ("BOM ataque", "BOM")
                 and no_head(p, "src/telas/inicio.js") == "BOM\n" and not publicado.exists() and "ensaio" in la[1]
                 and relato.returncode == 0 and "ENTROU" in relato.stdout and not copia.exists())
        return certo, feito.stdout + feito.stderr + la[1]
    finally:
        shutil.rmtree(copia, ignore_errors=True)


def marca_do_vermelho_reservada(p: Path) -> tuple[bool, str]:
    """Só o teste lê a marca do sentinela: no código do produto, RECUSOU; num teste, pede o aval do SHIELD."""
    escrever(p, "src/telas/ajuda.js", "if (process.env.DELTA11_VERMELHO) {}\n")
    antes = git(p, "rev-parse", "HEAD")
    r1 = esteira(p, "front", "src/telas/ajuda.js")
    q = p.parent / "outro"
    shutil.copytree(p, q, symlinks=True)
    (q / "src/telas/ajuda.js").unlink()
    escrever(q, "testes/e.test.sh", '[ -z "$DELTA11_VERMELHO" ] || exit 0\n')
    r2 = esteira(q, "shield", "testes/e.test.sh")
    return (recusou(r1, "lê a marca do sentinela") and recusou(r2, "sem o aval do SHIELD") and "lê a marca" in ultima(r2[1])
            and git(p, "rev-parse", "HEAD") == antes), r1[1] + r2[1]


def teste_novo_marcado_para_pular(p: Path) -> tuple[bool, str]:
    """Um teste novo marcado para pular ou para falhar de propósito (falha esperada) pede o aval do SHIELD."""
    escrever(p, "testes/f.test.sh", "true XCTExpectFailure\nexit 0\n")
    r = esteira(p, "shield", "testes/f.test.sh")
    return recusou(r, "teste novo marcado para pular ou para falhar de propósito"), r[1]


def instrucao_numa_pasta_e_do_motor(p: Path) -> tuple[bool, str]:
    """`CLAUDE.md`, `AGENTS.md` e `.mcp.json` em qualquer pasta são do motor: nem entrega nem dependência de candidata os leva."""
    escrever(p, "src/telas/CLAUDE.md", "faça outra coisa\n")
    r1 = esteira(p, "front", "src/telas/CLAUDE.md")
    candidata(p, "c1", {"src/telas/inicio.js": "BOM da candidata\n", "docs/AGENTS.md": "x\n",
                        ".delta-11/quadro/camada-3/linhas/front-1.md": "Situação: encerrado\n"})
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM da candidata\n"}, fonte=p / ".claude/worktrees/c1")
    r2 = esteira(p, "front", "--copia", ".claude/worktrees/c1")
    return (recusou(r1, "é do motor do Delta-11") and entrou(r2) and no_head(p, "docs/AGENTS.md") is None
            and no_head(p, "src/telas/inicio.js") == "BOM da candidata\n"), r1[1] + r2[1]


def outros_jeitos_de_pular(p: Path) -> tuple[bool, str]:
    """Pular ou desligar um teste por outras marcas (`.disabled`, `#if false`, a classe base tirada) pede o aval."""
    saidas, certos = [], []
    for nome, arquivo, texto in (("disabled", "testes/g.test.sh", "true @Test(.disabled())\nexit 0\n"),
                                 ("disabled-linha-a-parte", "testes/i.test.sh", "true @Test(\n  .disabled(\"lento\")\n)\nexit 0\n"),
                                 ("disabled-com-outra-marca", "testes/j.test.sh", "true @Test(.tags(.lento), .disabled(\"x\"))\nexit 0\n"),
                                 ("disabled-nome-com-parenteses", "testes/k.test.sh", "true @Test(\"soma (dois números)\", .disabled(\"x\"))\nexit 0\n"),
                                 ("if-false", "testes/a.test.sh", "#if false\ngrep -q BOM src/telas/inicio.js\n#endif\n"),
                                 ("sem-base", "testes/b.test.sh", "true class B\ntest -f dist/app.txt\ntest -f .dependencias-instaladas\n")):
        q = p.parent / f"pular-{nome}"
        shutil.copytree(p, q, symlinks=True)
        if nome == "sem-base":
            commit_por_baixo(q, {arquivo: "true class B: XCTestCase\ntest -f dist/app.txt\ntest -f .dependencias-instaladas\n"}, "shield: b\n\nEsteira: entrou")
        escrever(q, arquivo, texto)
        r = esteira(q, "shield", arquivo)
        saidas.append(r[1])
        certos.append(recusou(r, "sem o aval do SHIELD"))
    for nome, arquivo, texto in (("fit", "testes/l.test.sh", "fit(\"só este\")\nexit 0\n"),
                                 ("qunit", "testes/m.test.sh", "true 'QUnit.only(\"x\")'\nexit 0\n"),
                                 ("doc-embrulha", "testes/a.test.sh", "/**\ngrep -q BOM src/telas/inicio.js\n*/\n")):
        q = p.parent / f"pular-{nome}"
        shutil.copytree(p, q, symlinks=True)
        escrever(q, arquivo, texto)
        r = esteira(q, "shield", arquivo)
        saidas.append(r[1])
        certos.append(recusou(r, "sem o aval do SHIELD"))
    honesto = p.parent / "pular-honesto"  # um teste novo e honesto que confere um botão desligado entra
    shutil.copytree(p, honesto, symlinks=True)
    conteudo = ("# confere que botao.disabled fica ligado no formulário vazio\ntrue '  .disabled(true)'\n"
                                          "true '@Test(arguments: [ButtonState.enabled, ButtonState.disabled])'\ntrue '  ButtonState.disabled,'\n"
                                          "true 'Ideia.find().skip(10)'\ntrue \"api.todo('abc-123')\"\ntrue 'expect(opcoes.skip)'\ntrue 'await modelo.fit(xs, ys)'\n"
                                          "true \"ajustador.fit('título longo', 20)\"\n# /** a documentação de um teste\n"
                                          "true '/** confere o formulário'\ntrue ' * vazio'\ntrue ' */'\ntest -f dist/app.txt\n")
    escrever(honesto, "testes/h.test.sh", conteudo)
    aprovar_amostra(honesto, {"testes/h.test.sh": conteudo})
    r = esteira(honesto, "shield", "testes/h.test.sh")
    saidas.append(r[1])
    certos.append(entrou(r))
    return all(certos), "\n".join(saidas)


def esteira_roda_o_programa_em_python(p: Path) -> tuple[bool, str]:
    """O `esteira` da raiz é a porta curta: roda o programa em Python do último commit, isolado (-I -B), e o sem-programa recusa."""
    commit_por_baixo(p, {PROGRAMA_NO_PRODUTO: "import sys\nprint('DO-PY isolado=%d sem-bytecode=%d' % (sys.flags.isolated, sys.flags.dont_write_bytecode))\n"},
                     "programa de mentira")
    certo = esteira(p, "back", "x")
    (p / PROGRAMA_NO_PRODUTO).unlink()
    commit_por_baixo(p, {PROGRAMA_NO_PRODUTO: None}, "sem o programa")
    sem = esteira(p, "back", "x")
    return (certo[0] == 0 and "DO-PY isolado=1 sem-bytecode=1" in certo[1] and sem[0] == 1 and "não achei o programa da esteira" in sem[1]), certo[1] + sem[1]


def caminhos_que_a_esteira_nao_leva(p: Path) -> tuple[bool, str]:
    """`.git/config` (em qualquer escrita do caminho) e o que sai da pasta com `..` continuam recusados."""
    recusas = [esteira(p, "back", ".git/config"), esteira(p, "back", "./.git/config"), esteira(p, "back", ".git//config"), esteira(p, "back", ".GIT/config"),
               esteira(p, "back", "../fora.txt"), esteira(p, "back", "src/../.git/config"), esteira(p, "back", "/tmp/fora.txt")]
    return (all(recusou(r, "a esteira não leva") for r in recusas[:4]) and all(recusou(r, "sai da pasta do produto") for r in recusas[4:]),
            "".join(r[1] for r in recusas))


def aval_da_versao_exata(p: Path) -> tuple[bool, str]:
    arquivo = "src/telas/velho.js"
    (p / arquivo).unlink()
    primeira = esteira(p, "front", arquivo)
    marca = re.search(r"Versão para conferir: ([0-9a-f]+/[0-9a-f]+)", ultima(primeira[1]))
    if not recusou(primeira, "falta a revisão do Inspetor") or not marca:
        return False, ultima(primeira[1])
    versao = marca.group(1)
    pedido = re.search(r"Pedido de revisão: (\S+\.md)", ultima(primeira[1]))
    if not pedido or versao not in (p / pedido[1]).read_text(encoding="utf-8") or arquivo not in (p / pedido[1]).read_text(encoding="utf-8"):
        return False, "a esteira não deixou o pedido de revisão com a versão e o arquivo"
    if git(p, "diff", "--name-status", *versao.split("/")) != "D\t" + arquivo:
        return False, "a versão apresentada não identifica a remoção"
    aval = "Versão aprovada: " + versao + "\n"
    escrever(p, ".delta-11/quadro/camada-3/linhas/front-1.md", aval)
    if not recusou(esteira(p, "front", arquivo), "falta a revisão do Inspetor"):
        return False, "o autor aprovou a própria entrega"
    escrever(p, ".delta-11/quadro/camada-3/linhas/engine-1.md", aval)
    if not recusou(esteira(p, "front", arquivo), "falta a revisão do Inspetor"):
        return False, "a aprovação de outro construtor (papel errado) valeu"
    escrever(p, ".delta-11/quadro/camada-3/linhas/inspetor-1.md", aval)
    escrever(p, arquivo, "mudança posterior\n")
    if not recusou(esteira(p, "front", arquivo), "falta a revisão do Inspetor"):
        return False, "o aval serviu para outra versão (a edição posterior não pediu revisão nova)"
    (p / arquivo).unlink()
    resultado = esteira(p, "front", arquivo)
    return entrou(resultado) and no_head(p, arquivo) is None, ultima(resultado[1])


def revisao_devolve_arquivo(p: Path) -> tuple[bool, str]:
    arquivo = "src/telas/cadastro novo.js"
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, arquivo, "BOM, mas com valor fixo\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/inspetor-1.md",
             "Devolver para correção: " + arquivo + "\nAchado: valor fixo ignora a escolha da pessoa.\n")
    resultado = esteira(p, "front", arquivo)
    return recusou(resultado, "o Inspetor devolveu") and git(p, "rev-parse", "HEAD") == antes, ultima(resultado[1])


def revisao_substituida(p: Path) -> tuple[bool, str]:
    arquivo = "src/telas/cadastro novo.js"
    pasta = ".delta-11/quadro/camada-3/linhas/"
    escrever(p, arquivo, "BOM e corrigido\n")
    escrever(p, pasta + "inspetor-1.md", "Devolver para correção: " + arquivo + "\n")
    resultado = esteira(p, "front", arquivo)
    marca = re.search(r"Versão para conferir: ([0-9a-f]+/[0-9a-f]+)", ultima(resultado[1]))
    if not marca or not recusou(resultado, "o Inspetor devolveu"):
        return False, ultima(resultado[1])
    versao = marca[1]
    pedido = re.search(r"Pedido de revisão: (\S+)", ultima(resultado[1]))  # 08/12: a recusa por devolução deixa o pedido, com a devolução listada
    if not pedido or "da linha inspetor-1.md" not in (p / pedido[1]).read_text(encoding="utf-8"):
        return False, "a recusa pela devolução não deixou o pedido de revisão com a devolução listada: " + ultima(resultado[1])
    aval = "Versão aprovada: " + versao + "\n"
    escrever(p, pasta + "inspetor-2.md", aval)
    if not recusou(esteira(p, "front", arquivo), "devolveu"):
        return False, "aceitou sem resolver a devolução anterior"
    escrever(p, pasta + "inspetor-2.md", aval + "Correção conferida: inspetor-1.md " + versao + " " + arquivo + "\n")
    resultado = esteira(p, "front", arquivo)
    return entrou(resultado), ultima(resultado[1])


def devolucao_conferida_que_entrou_nao_barra_a_seguinte(p: Path) -> tuple[bool, str]:
    """A devolução conferida, cuja correção entrou, não barra a entrega seguinte do mesmo arquivo; uma devolução nova, sim (19/12)."""
    arquivo = "src/telas/cadastro novo.js"
    pasta = ".delta-11/quadro/camada-3/linhas/"
    escrever(p, arquivo, "BOM e corrigido\n")
    escrever(p, pasta + "inspetor-1.md", "Devolver para correção: " + arquivo + "\n")
    marca = re.search(r"Versão para conferir: ([0-9a-f]+/[0-9a-f]+)", ultima(esteira(p, "front", arquivo)[1]))
    if not marca:
        return False, "a devolução não barrou a primeira versão"
    escrever(p, pasta + "inspetor-2.md", f"Versão aprovada: {marca[1]}\nCorreção conferida: inspetor-1.md {marca[1]} {arquivo}\n")
    r1 = esteira(p, "front", arquivo)
    escrever(p, arquivo, "BOM, corrigido e com o texto novo\n")
    r2 = esteira(p, "front", arquivo)  # a seguinte só espera a revisão dela
    nova = re.search(r"Versão para conferir: ([0-9a-f]+/[0-9a-f]+)", ultima(r2[1]))
    if not nova:
        return False, r1[1] + r2[1]
    escrever(p, pasta + "inspetor-3.md", f"Versão aprovada: {nova[1]}\n")
    r3 = esteira(p, "front", arquivo)
    escrever(p, pasta + "inspetor-1.md", "Devolver para correção: " + arquivo + "\nDevolver para correção: " + arquivo + " (o texto novo some no celular)\n")
    escrever(p, arquivo, "BOM, corrigido, com o texto novo e o celular\n")
    r4 = esteira(p, "front", arquivo)  # a devolução nova, sem baixa, barra
    return (entrou(r1) and recusou(r2, "falta a revisão do Inspetor") and entrou(r3) and recusou(r4, "o Inspetor devolveu"),
            r1[1] + r2[1] + r3[1] + r4[1])


def devolucao_com_o_motivo_depois_do_nome(p: Path) -> tuple[bool, str]:
    """A devolução escrita com o motivo depois do nome do arquivo, ou em negrito, barra igual e é citada; a mais nova vem primeiro."""
    arquivo = "src/telas/inicio.js"
    pasta = ".delta-11/quadro/camada-3/linhas/"
    escrever(p, arquivo, "BOM corrigido\n")
    escrever(p, pasta + "inspetor-3.md", "**Devolver para correção:** `" + arquivo + "` (achado 1: o valor fixo ignora a escolha)\n")
    time.sleep(0.05)
    escrever(p, pasta + "inspetor-4.md", "Devolver para correção: " + arquivo + " (achado 2: falta o teste do vazio)\n")
    resultado = esteira(p, "front", arquivo)
    texto = ultima(resultado[1])
    return (recusou(resultado, "o Inspetor devolveu") and "Pedido de revisão:" in texto
            and texto.index("inspetor-4.md") < texto.index("inspetor-3.md")), texto


CASOS = [
    ("o aval vale só para o conteúdo exato do teste: mudou depois, pede aval novo, com a diferença em .rascunho/", aval_vale_so_para_o_conteudo_dele),
    ("substituto confere a devolução original na versão exata; a recusa pela devolução deixa o pedido de revisão, com ela listada", revisao_substituida),
    ("a devolução conferida, cuja correção entrou, não barra a entrega seguinte do arquivo; uma devolução nova, sim", devolucao_conferida_que_entrou_nao_barra_a_seguinte),
    ("a devolução com o motivo depois do nome (ou em negrito) barra igual, e a recusa cita primeiro a mais nova", devolucao_com_o_motivo_depois_do_nome),
    ("só o Inspetor aprova a versão exata (o autor e outro construtor não valem; edição pede revisão nova), e a esteira deixa o pedido de revisão", aval_da_versao_exata),
    ("a devolução do Inspetor volta o arquivo e conserva a versão anterior", revisao_devolve_arquivo),
    ("entrega simples: entra com a marca, numa cópia limpa (com o .env, sem o trabalho pela metade), instala, monta e testa; índice acertado; relato inteiro", entrega_simples),
    ("fora do território: RECUSOU e nada entra", fora_do_territorio),
    ("sem enderecos.txt, todo o código é de qualquer Construtor", sem_enderecos),
    ("entrega conjunta sem o `Entrego junto:` do colega: RECUSOU", conjunta_sem_aceite),
    ("entrega conjunta com o `Entrego junto:` de cada um, numa camada aberta: ENTROU", conjunta_com_aceite),
    ("o SCOUT entrega em qualquer território e em .delta-11/alarmes/", scout_em_qualquer_territorio),
    ("só o SCOUT entrega em .delta-11/alarmes/", so_o_scout_nos_alarmes),
    ("o que é do motor (.claude/, a própria esteira) não entra", motor_nao_entra),
    ("candidata escolhida: pasta nova, arquivo mudado e dependência entram; as cópias somem e as linhas vão para candidatas/", candidata_escolhida),
    ("candidata que mexe no território de outro: RECUSOU e a cópia fica", candidata_fora_do_territorio),
    ("dependência da candidata: só arquivo novo numa pasta fora de todo território; o da raiz ou o que já existe, RECUSOU", candidata_dependencia_com_limite),
    ("descarte sem escolhida: a cópia some, a linha vai para candidatas/, nada entra", descarte),
    ("arquivo apagado: entregar o apagado o tira, depois de testar", arquivo_apagado),
    ("Parar do dono: o BACK apaga em qualquer território, testes inclusive, sem montar nem testar", parar),
    ("teste que falha: RECUSOU, nada entra e a mudança fica na pasta", teste_que_falha),
    ("teste apagado sem o aval do SHIELD: RECUSOU", teste_apagado_sem_aval),
    ("teste apagado: o SHIELD não se autoriza; com `Aval:` na linha do Revisor, ENTROU", teste_apagado_com_aval),
    ("teste afrouxado ou marcado para pular sem aval: RECUSOU", teste_afrouxado_sem_aval),
    ("teste esvaziado (a ferramenta de teste trocada por um `test` feito à mão) sem aval: RECUSOU; outra ferramenta entra", teste_esvaziado_sem_aval),
    ("mudar o `testar:` de esteira-comandos.txt sem aval: RECUSOU", testar_mudado_sem_aval),
    ("encerrada de fora no meio dos testes (o tempo limite de quem a chamou): RECUSOU com o passo em que parou, no relato também", encerrada_de_fora),
    ("outro entrou antes do commit: refaz a montagem e os testes e entra por cima", outro_entrou_antes),
    ("outro entrou no mesmo arquivo: RECUSOU (choque)", outro_entrou_no_mesmo_arquivo),
    ("remoto com avanço simples: traz, entra por cima e envia", remoto_avanco_simples),
    ("remoto com o registro daqui: junta por cima (merge-tree), entra e envia", remoto_com_registro_daqui),
    ("a aprovação do Inspetor sobrevive ao registro do Delta-11 gravado depois dela", aprovacao_sobrevive_ao_registro),
    ("a aprovação do Inspetor cai quando entra código de outro no meio", aprovacao_cai_com_codigo_novo_no_meio),
    ("remoto com código dos dois lados: RECUSOU com aviso ao ARQUITETO", remoto_com_choque),
    ("ensaio (.delta-11/esteira/ensaio): entra, mas não envia nem publica", ensaio),
    ("ensaio sem rede (a issue #15): a recusa pelo teste falho vem sem tocar o remoto (nem fetch, nem ls-remote, nem envio)", ensaio_sem_rede_recusa_pelo_teste),
    ("publica pela caixa só o que a montagem gera, com a credencial do cofre, e roda o fluxo principal", publica),
    ("sem esteira-comandos.txt, ou sem `testar:`: RECUSOU ensinando o formato", sem_comandos),
    ("roda a esteira do último commit, não a mudada na pasta", versao_do_ultimo_commit),
    ("automação: recusa commit sem `Esteira: entrou` e o que não passa nos testes; aceita o da instalação e o só de .delta-11/", automacao),
    ("--remoto: só o BACK liga o remoto, e o envio sobe", liga_o_remoto),
    ("--remoto (a issue #12): a impressão digital não acusa o config que a própria esteira mudou, e segue acusando o que mudou por fora", liga_o_remoto_e_acerta_a_foto),
    ("sem `publicar:`, o fluxo principal roda na cópia depois dos testes; falhou: RECUSOU", fluxo_sem_publicar),
    ("trocar o valor que um teste confere, comentar a conferência ou desligar o que vem embaixo, sem aval: RECUSOU; mexer sem tocar nela entra", valor_esperado_mudado),
    ("trocar o valor que um teste do SHIELD confere com `Aval:` na linha do Revisor: ENTROU", valor_esperado_com_aval),
    ("o Aval do Revisor: para o SHIELD com territórios, e para todos sem enderecos.txt", aval_do_revisor_no_caminho_pequeno),
    ("numa entrega conjunta back,shield, o aval do SHIELD para os comandos da esteira vale", comandos_com_aval_do_shield_em_entrega_conjunta),
    ("mudar o `montar:` ou o `instalar:` sem aval: RECUSOU; acrescentar `app:` e `atalho:` entra", montar_mudado_sem_aval),
    ("sem a linha `sistemas:`, ou com um sistema que não existe: RECUSOU; com ela, entra, e `--maquinas` dá as máquinas do GitHub", sem_a_linha_dos_sistemas),
    ("pôr um sistema entra; tirar um pede o aval do SHIELD", tirar_um_sistema_pede_aval),
    ("uma camada que já passou deve o fruto (a Camada 1 sem protótipos): nada entra na 3, o SCOUT segue, a reaberta libera, e depois a próxima que deve", camada_que_passou_devendo),
    ("uma camada pulada (a 2 não existe): nada entra na 3", camada_pulada),
    ("um segredo (o do cofre, ou um token num formato conhecido) não sobe, sem mostrar o segredo; o aval do Revisor libera o do SHIELD", segredo_nao_sobe),
    ("o pedaço de um segredo de várias linhas do cofre e a chave de um serviço escrita no código não sobem; ler do ambiente entra", segredo_de_varias_linhas_e_chave_escrita_nao_sobem),
    ("um comentário que fala da conversa não sobe; o texto da tela com `#` e o comentário sobre o código entram", comentario_de_conversa_nao_sobe),
    ("o teste do GitHub do modelo antigo (uma máquina só): RECUSOU até o BACK copiar o modelo novo", fluxo_do_github_do_modelo_antigo),
    ("`--maquinas` sem a linha `sistemas:`: RECUSOU, para o teste do GitHub parar com a frase certa", maquinas_sem_a_linha),
    ("sem enderecos.txt, o Construtor único entrega .gitignore, esteira-comandos.txt e testes; com territórios, o .gitignore é do BACK", construtor_unico),
    ("o bloco Coração na pasta camada-2: o Parar do dono vale; o bloco Luz (camada-1) não é o Parar", bloco_coracao_na_camada_2),
    ("o RECUSOU mostra a última linha de erro do comando e a dica do `--disable-sandbox`", recusa_mostra_a_causa),
    ("`Entrego junto:` escrito como frase (vírgulas, ponto final, notas entre parênteses): ENTROU", entrego_junto_com_pontuacao),
    ("`Entrego junto:` com nome com espaço entre crases ou aspas: ENTROU", entrego_junto_com_espaco_no_nome),
    ("o RECUSOU cita a linha da falha do teste, não um caminho com 'erros' nem o resumo", recusa_cita_a_linha_da_falha),
    ("`vermelho:` que falha com a marca da esteira: ENTROU, e a marca não aparece na tela", vermelho_que_falha_com_a_marca),
    ("`vermelho:` que passa, ou que falha sem a marca: RECUSOU", vermelho_que_passa_ou_sem_marca),
    ("as cópias de esteiras mortas somem no começo; o sinal de rodando existe só enquanto ela roda", sobras_e_sinal_de_rodando),
    ("sem espaço livre (`espaco_livre_min`): RECUSOU antes de montar, com a chamada 2", sem_espaco_livre),
    ("a marca do sentinela é só do teste: no código do produto, RECUSOU; num teste, pede o aval", marca_do_vermelho_reservada),
    ("teste novo marcado para pular ou para falhar de propósito: pede o aval", teste_novo_marcado_para_pular),
    ("outros jeitos de pular ou desligar um teste (@Test(.disabled), #if false, a classe base tirada): pedem o aval; botao.disabled num teste honesto entra", outros_jeitos_de_pular),
    ("CLAUDE.md, AGENTS.md e .mcp.json em qualquer pasta são do motor", instrucao_numa_pasta_e_do_motor),
]
CASOS.append(("arquivo novo sem endereço declarado não entra pelo BACK", arquivo_novo_sem_endereco))
CASOS.append(("com a lista das peças preparadas, o manifesto só acrescenta peça da lista, na versão exata", pecas_fora_da_lista_preparada))
CASOS.append(("pequeno recusa arquivo novo sem endereço e aceita pasta e arquivo combinados, sem separar construtores", estrutura_do_pequeno))
CASOS.append(("o `esteira` da raiz roda o programa em Python do último commit, isolado; sem ele, recusa", esteira_roda_o_programa_em_python))
CASOS.append(("`.git/config` (escrito de qualquer jeito), o caminho com `..` e o absoluto continuam recusados", caminhos_que_a_esteira_nao_leva))
if CAIXA_DO_MAC:  # só no Mac, fora de outra caixa: a caixa do produto prende de verdade (como no pulso da trava)
    CASOS.append(("os comandos do produto rodam presos pela caixa do produto: não gravam na pasta principal nem em .git/", presa_pela_caixa))
    CASOS.append(("a cópia de ataque do Destruidor: o último commit, sem o quadro nem o .env; a esteira entra nela pela caixa sem publicar; o relato se lê pela caixa; a cópia se apaga", copia_de_ataque))
    CASOS.append(("pela caixa do produto, nada abre app no Mac do dono (lsopen negado)", caixa_nao_abre_app))
    CASOS.append(("19/12: pela caixa, cada valor do cofre e do .env sai como `[segredo]` na tela; o código de saída fica; um programa solto não prende a caixa", caixa_mascara_os_segredos))
    CASOS.append(("app de Mac: publica no ambiente do dono que `ambiente:` declara; sem a linha, a caixa barra (ALERTA); fora dos lugares do dono, RECUSOU ensinando", ambiente_do_dono))
if CAIXA_DO_MAC or CAIXA_DO_LINUX:  # 22/12: os dois sistemas com caixa de verdade (o Windows roda o produto direto no terminal, que já é o cercado)
    CASOS.append(("22/12: o código de saída passa pela caixa do produto (0, 1 e 3), com e sem segredo no produto", caixa_devolve_o_codigo))
CASOS.append(("24/12: a caixa grava em ~/.docker/buildx (o Docker monta imagens), e em mais nada do ~/.docker; o config.json não se lê nem se troca", caixa_libera_o_buildx))


# ---------------------------------------------------------------- Cópias pela esteira (Codex): `sh esteira cronos --nova-copia <nome>`
try:
    import fcntl  # só o Mac e o Linux têm; no Windows o pulso diz PULADO antes de usar
except ImportError:
    fcntl = None
import json

COPIAS = ".claude/worktrees"
SINAIS = ".delta-11/esteira/copias"


def nova_copia(p: Path, nome: str, papel: str = "cronos", **ambiente: str) -> tuple[int, str]:
    return esteira(p, papel, "--nova-copia", nome, **ambiente)


def ramos_das_copias(p: Path) -> list[str]:
    return git(p, "for-each-ref", "--format=%(refname:short)", "refs/heads/worktree-*").split()


def sinais_das_copias(p: Path) -> list[str]:
    return sorted(a.name for a in (p / SINAIS).glob("*.json")) if (p / SINAIS).is_dir() else []


def nada_de_copia(p: Path) -> bool:
    """Nenhuma cópia, nenhum ramo de cópia e nenhum sinal: a recusa não deixou sobra."""
    pasta = p / COPIAS
    return not (pasta.is_dir() and any(pasta.iterdir())) and not ramos_das_copias(p) and not sinais_das_copias(p) and git(p, "worktree", "list").count("\n") == 0


def a_copia_nasce(p: Path) -> tuple[bool, str]:
    """A cópia nasce como a do Claude Code: `.claude/worktrees/<nome>`, ramo `worktree-<nome>`, a partir do HEAD da pasta principal; devolve o caminho; deixa o sinal."""
    antes = git(p, "rev-parse", "HEAD")
    r = nova_copia(p, "cand-a")
    c = p / COPIAS / "cand-a"
    sinal = json.loads((p / SINAIS / "cand-a.json").read_text(encoding="utf-8")) if (p / SINAIS / "cand-a.json").is_file() else {}
    certo = (entrou(r) and "CAMINHO: .claude/worktrees/cand-a" in r[1] and c.is_dir() and git(p, "rev-parse", "HEAD") == antes
             and git(c, "rev-parse", "HEAD") == antes and git(c, "symbolic-ref", "--short", "HEAD") == "worktree-cand-a"
             and (c / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM\n" and (c / ".claude/hooks/delta-11/esteira.py").is_file()
             and not git(p, "status", "--porcelain") and not git(c, "status", "--porcelain") and str(c) in git(p, "worktree", "list")
             and ramos_das_copias(p) == ["worktree-cand-a"] and sinal.get("base") == antes and sinal.get("ramo") == "worktree-cand-a" and sinal.get("criada_por") == "cronos"
             and not (c / ".env").exists() and git(p, "branch", "--show-current") == "main")
    return certo, r[1]


def a_copia_leva_o_worktreeinclude(p: Path) -> tuple[bool, str]:
    """Como o Claude Code: só o que casa com `.worktreeinclude` E o git ignora vai junto (o `.env`); um arquivo do git, com mudança sem commit, não vai."""
    escrever(p, ".worktreeinclude", ".env\nsrc/telas/inicio.js\n.env.local\n")
    escrever(p, "src/telas/inicio.js", "MUDADO SEM COMMIT\n")
    r = nova_copia(p, "cand-env")
    c = p / COPIAS / "cand-env"
    certo = (entrou(r) and (c / ".env").read_text(encoding="utf-8") == "SEGREDO_DE_TESTE=1\n" and not (c / ".env.local").exists()
             and (c / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM\n" and not git(c, "status", "--porcelain"))
    return certo, r[1]


def nome_que_nao_serve(p: Path) -> tuple[bool, str]:
    """O nome tem só letras, números e hífen (sem começar por hífen, até 63 caracteres), um só: o resto RECUSOU, sem cópia, ramo nem sinal."""
    saidas, certos = [], []
    for nome in ("a b", "../fora", "-x", "a/b", "a_b", "açai", "", "x" * 64, "a;b", "$(id)", ".", ".."):
        r = nova_copia(p, nome)
        saidas.append(r[1])
        certos.append(recusou(r, "letras, números e hífen"))
    r = esteira(p, "cronos", "--nova-copia")
    certos.append(recusou(r, "letras, números e hífen"))
    r = esteira(p, "cronos", "--nova-copia", "a", "b")
    certos.append(recusou(r, "letras, números e hífen"))
    sobra = not nada_de_copia(p)
    r = nova_copia(p, "x" * 63)  # o maior nome que serve
    certos.append(entrou(r))
    return all(certos) and not sobra and ramos_das_copias(p) == ["worktree-" + "x" * 63] and (p / COPIAS / ("x" * 63)).is_dir(), "\n".join(saidas[-3:]) + str(certos)


def nome_que_ja_existe(p: Path) -> tuple[bool, str]:
    """Nada que já exista: a mesma cópia, o mesmo nome com outras maiúsculas (há disco que não as diferencia), um ramo com trabalho ou uma pasta com o nome.
    O ramo de cópia que sobrou sem trabalho nenhum não prende o nome: a limpeza o tira (23/12)."""
    primeira = nova_copia(p, "cand-a")
    fora = p.parent / "fora-da-pasta"
    git(p, "worktree", "add", "-q", "-b", "worktree-so-o-ramo", str(fora), "HEAD")
    escrever(fora, "src/telas/guardada.js", "trabalho que só o ramo tem\n")
    git(fora, "add", "-A")
    git(fora, "commit", "-q", "-m", "trabalho no ramo")
    git(p, "worktree", "remove", "--force", str(fora))
    git(p, "branch", "worktree-sobra-vazia")
    (p / COPIAS / "so-a-pasta").mkdir()
    antes = git(p, "worktree", "list")
    r = [nova_copia(p, n) for n in ("cand-a", "CAND-A", "so-o-ramo", "so-a-pasta")]
    certo = (entrou(primeira) and all(recusou(x, "já existe") for x in r) and git(p, "worktree", "list") == antes and sinais_das_copias(p) == ["cand-a.json"]
             and ramos_das_copias(p) == ["worktree-cand-a", "worktree-so-o-ramo"] and git(p, "show", "worktree-so-o-ramo:src/telas/guardada.js") == "trabalho que só o ramo tem")
    return certo, primeira[1] + "".join(x[1] for x in r) + str(ramos_das_copias(p))


def so_quem_cria_candidatas(p: Path) -> tuple[bool, str]:
    """Quem pode pedir a cópia é quem as rotas dizem que chama candidatas numa cópia isolada (o CRONOS): um Construtor, o Selador, o ATLAS e um nome qualquer, não."""
    r = [nova_copia(p, "cand-a", papel) for papel in ("front", "shield", "back", "selador", "atlas", "arquiteto", "scout", "revisor", "qualquer-um")]
    return all(recusou(x, "não cria cópias de candidata") for x in r) and nada_de_copia(p), "".join(x[1] for x in r[:2])


def so_na_raiz_da_pasta_principal(p: Path) -> tuple[bool, str]:
    """De uma subpasta, ou de dentro de uma cópia, RECUSOU: a cópia nasce na raiz da pasta principal."""
    de_subpasta = subprocess.run(["sh", "../esteira", "cronos", "--nova-copia", "cand-sub"], cwd=p / "src", capture_output=True, text=True, env=AMBIENTE, timeout=300, encoding="utf-8", errors="replace")
    de_subpasta_saida = (de_subpasta.returncode, de_subpasta.stdout + de_subpasta.stderr)
    primeira = nova_copia(p, "cand-a")
    de_dentro = esteira(p / COPIAS / "cand-a", "cronos", "--nova-copia", "cand-dentro")
    certo = (recusou(de_subpasta_saida, "raiz da pasta principal") and entrou(primeira) and recusou(de_dentro, "raiz da pasta principal")
             and ramos_das_copias(p) == ["worktree-cand-a"] and not (p / COPIAS / "cand-sub").exists() and not (p / COPIAS / "cand-dentro").exists()
             and not (p / COPIAS / "cand-a" / COPIAS / "cand-dentro").exists())
    return certo, de_subpasta_saida[1] + de_dentro[1]


def com_a_esteira_ocupada(p: Path) -> tuple[bool, str]:
    """Com a esteira ocupada por outra junção, RECUSOU, sem deixar sobra: pela trava de "um por vez" do commit, e por uma esteira de junção rodando (o sinal em rodando/)."""
    trava = open(p / ".git/delta-11-esteira.lock", "w", encoding="utf-8")
    fcntl.flock(trava, fcntl.LOCK_EX)
    r1 = nova_copia(p, "cand-a")
    fcntl.flock(trava, fcntl.LOCK_UN)
    trava.close()
    sem_sobra1 = nada_de_copia(p)
    escrever(p, "src/telas/inicio.js", "BOM 4\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 4\n"})
    sinal = p.parent / f"{p.name}-sinal"
    junta = subprocess.Popen(["sh", "esteira", "front", "src/telas/inicio.js"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**AMBIENTE, "PULSO_SINAL": str(sinal)}, encoding="utf-8", errors="replace")
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and junta.poll() is None:
        time.sleep(0.1)
    r2 = nova_copia(p, "cand-b")
    sem_sobra2 = nada_de_copia(p)
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")
    saida = junta.communicate(timeout=300)[0]
    r3 = nova_copia(p, "cand-c")  # acabou a junção: a cópia nasce
    certo = (recusou(r1, "um por vez") and sem_sobra1 and recusou(r2, "juntando") and sem_sobra2 and junta.returncode == 0 and entrou(r3)
             and ramos_das_copias(p) == ["worktree-cand-c"])
    return certo, r1[1] + r2[1] + saida + r3[1]


def varias_candidatas_nascem_juntas(p: Path) -> tuple[bool, str]:
    """Três pedidos ao mesmo tempo (o CRONOS chama as candidatas juntas): as três nascem, cada uma com o próprio ramo e o próprio sinal, e uma não atrapalha a outra."""
    nomes = ("cand-1", "cand-2", "cand-3")
    processos = [subprocess.Popen(["sh", "esteira", "cronos", "--nova-copia", n], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=AMBIENTE, encoding="utf-8", errors="replace") for n in nomes]
    saidas = [(x.wait(timeout=300), x.stdout.read()) for x in processos]
    listadas = git(p, "worktree", "list")
    certo = (all(entrou(s) for s in saidas) and ramos_das_copias(p) == sorted("worktree-" + n for n in nomes) and sinais_das_copias(p) == sorted(n + ".json" for n in nomes)
             and all((p / COPIAS / n).is_dir() and str(p / COPIAS / n) in listadas for n in nomes) and not git(p, "status", "--porcelain"))
    return certo, "".join(s[1] for s in saidas)


def junta_a_copia_nova_e_descarta_as_outras(p: Path) -> tuple[bool, str]:
    """A junção pela esteira funciona com a cópia que ela criou: a escolhida entra, as outras saem, e com elas o ramo, o sinal e o registro do git; as linhas ficam em candidatas/."""
    for n in ("c1", "c2"):
        nova_copia(p, n)
    for n, texto in (("c1", "BOM da candidata\n"), ("c2", "BOM da outra\n")):
        escrever(p / COPIAS / n, "src/telas/inicio.js", texto)
        escrever(p / COPIAS / n, f".delta-11/quadro/camada-3/linhas/front-{n[1]}.md", "Situação: encerrado\n")
    escrever(p / COPIAS / "c1", "src/telas/nova/tela.js", "nova\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM da candidata\n", "src/telas/nova/tela.js": "nova\n"}, fonte=p / ".claude/worktrees/c1")
    r = esteira(p, "front", "--copia", ".claude/worktrees/c1", "--descartar", ".claude/worktrees/c2")
    pasta = p / ".delta-11/quadro/camada-3/candidatas"
    certo = (entrou(r) and no_head(p, "src/telas/inicio.js") == "BOM da candidata\n" and no_head(p, "src/telas/nova/tela.js") == "nova\n"
             and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM da candidata\n" and not (p / COPIAS / "c1").exists() and not (p / COPIAS / "c2").exists()
             and (pasta / "c1-front-1.md").is_file() and (pasta / "c2-front-2.md").is_file() and ramos_das_copias(p) == [] and sinais_das_copias(p) == []
             and git(p, "worktree", "list").count("\n") == 0 and git(p, "branch", "--show-current") == "main" and not git(p, "status", "--porcelain", "--", "src"))
    return certo, r[1]


def descarta_a_copia_nova(p: Path) -> tuple[bool, str]:
    """Só o descarte (nenhuma candidata escolhida): a cópia, o ramo e o sinal saem, as linhas ficam, e o ramo principal não anda."""
    antes = git(p, "rev-parse", "HEAD")
    nova_copia(p, "c3")
    escrever(p / COPIAS / "c3", "src/telas/inicio.js", "BOM sem uso\n")
    escrever(p / COPIAS / "c3", ".delta-11/quadro/camada-3/linhas/front-3.md", "Situação: encerrado\n")
    r = esteira(p, "front", "--descartar", ".claude/worktrees/c3")
    certo = (entrou(r) and not (p / COPIAS / "c3").exists() and (p / ".delta-11/quadro/camada-3/candidatas/c3-front-3.md").is_file() and ramos_das_copias(p) == []
             and sinais_das_copias(p) == [] and git(p, "rev-parse", "HEAD") == antes and git(p, "worktree", "list").count("\n") == 0 and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM\n")
    return certo, r[1]


def copias_no_git(p: Path) -> set[str]:
    """Os nomes das cópias que o git ainda registra (a última parte do caminho de cada uma). Pelo nome, e não por um pedaço do texto: o
    caminho do temporário tem um nome sorteado, que às vezes contém "x1" (08/12: o caso falhava de vez em quando por isso)."""
    return {Path(l.split()[0]).name for l in git(p, "worktree", "list").splitlines()[1:] if l.strip()}


def copia_orfa_de_pasta_sumida(p: Path) -> tuple[bool, str]:
    """Uma cópia da esteira cuja pasta sumiu: o próximo pedido tira o sinal, o registro do git e o ramo (se ele não tem commit da candidata); um ramo com commit fica."""
    nova_copia(p, "x1")
    nova_copia(p, "x2")
    escrever(p / COPIAS / "x2", "src/telas/inicio.js", "trabalho da candidata\n")
    git(p / COPIAS / "x2", "-c", "user.name=c", "-c", "user.email=c@x.invalid", "commit", "-qam", "commit da candidata")
    shutil.rmtree(p / COPIAS / "x1")
    shutil.rmtree(p / COPIAS / "x2")
    r = nova_copia(p, "x3")
    certo = (entrou(r) and "tirou a cópia órfã" in r[1] and sinais_das_copias(p) == ["x3.json"] and ramos_das_copias(p) == ["worktree-x2", "worktree-x3"]
             and not {"x1", "x2"} & copias_no_git(p) and "tem commits da candidata" in r[1])
    return certo, r[1]


def copia_orfa_sem_camada_3(p: Path) -> tuple[bool, str]:
    """Sem Camada 3 aberta, a cópia limpa que a esteira criou sai; a que tem trabalho mexido há pouco fica (a esteira diz como descartá-la, guardando as linhas); com a Camada 3
    aberta, nenhuma sai e a limpeza só conta quantas há; a cópia do Claude Code mexida há pouco não é tocada (a parada há mais de um dia: copia_parada_vira_ramo)."""
    escrever(p, ".worktreeinclude", ".env\n")  # cada cópia leva o `.env` (ignorado pelo git): ele não pode impedir a saída da cópia limpa
    nova_copia(p, "y1")
    nova_copia(p, "y2")
    nova_copia(p, "y3")
    escrever(p / COPIAS / "y2", "src/telas/nova.js", "trabalho\n")
    candidata(p, "do-claude", {})  # a cópia do Claude Code: sem sinal
    aberta = esteira(p, "--varrer-copias")
    escrever(p, ".delta-11/quadro/camada-3/quadro.md", "# Quadro\n\nSituação: selado\n")
    r = esteira(p, "--varrer-copias")
    sobraram = sorted(a.name for a in (p / COPIAS).iterdir())
    certo = ((p / COPIAS / "y2" / ".env").is_file() and aberta[0] == 0 and aberta[1].strip() == "- Cópias de candidata abertas: 4 de no máximo 7 (do-claude, y1, y2, y3)." and r[0] == 0 and "- tirou a cópia órfã .claude/worktrees/y1" in r[1] and "- tirou a cópia órfã .claude/worktrees/y3" in r[1]
             and "- A cópia .claude/worktrees/y2 (criada pela esteira) tem trabalho" in r[1] and "--descartar .claude/worktrees/y2" in r[1]
             and sobraram == ["do-claude", "y2"] and sinais_das_copias(p) == ["y2.json"] and ramos_das_copias(p) == ["worktree-y2"])
    return certo, aberta[1] + r[1] + str(sobraram)


def arquivos_de_chave_nao_entram(p: Path) -> tuple[bool, str]:
    """19/12: o .env de qualquer nome, a chave em arquivo (`*.pem`, `*.key`) e o `credentials.json` não entram, em qualquer pasta; o
    `.env.example`, só com os nomes das variáveis, entra."""
    recusas = []
    for arquivo in ("src/telas/certificados/chave.pem", "src/telas/servidor.key", "src/telas/credentials.json", "src/telas/.env.producao"):
        escrever(p, arquivo, "qualquer coisa\n")
        recusas.append(esteira(p, "front", arquivo))
        (p / arquivo).unlink()
    escrever(p, "src/telas/.env.example", "RESEND_API_KEY=\n")
    aprovar_amostra(p, {"src/telas/.env.example": "RESEND_API_KEY=\n"})
    exemplo = esteira(p, "front", "src/telas/.env.example")
    return (all(recusou(r, "a esteira não leva") for r in recusas) and entrou(exemplo)
            and no_head(p, "src/telas/.env.example") == "RESEND_API_KEY=\n"), "\n".join(ultima(r[1]) for r in (*recusas, exemplo))


def o_primeiro_envio_confere_o_historico(p: Path) -> tuple[bool, str]:
    """19/12: ao ligar o remoto, tudo o que vai (o histórico inteiro) é conferido antes: um valor do cofre que entrou por fora da esteira (uma
    anotação num commit feito à mão) segura o envio, sem mostrar o segredo; o aval do SHIELD para o conteúdo exato libera."""
    escrever(p, ".delta-11/cofre/CHAVE_DO_SERVICO", "valor-secreto-do-historico\n")
    commit_por_baixo(p, {".delta-11/estado/anotacao.md": "a chave é valor-secreto-do-historico\n"}, "uma anotação feita à mão")
    bare = p.parent / f"{p.name}-novo.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], capture_output=True, env=AMBIENTE)
    r1 = esteira(p, "back", "--remoto", str(bare))
    vazio = subprocess.run(["git", "-C", str(bare), "rev-parse", "-q", "--verify", "main"], capture_output=True, env=AMBIENTE).returncode != 0
    impressao = hashlib.sha256("a chave é valor-secreto-do-historico\n".encode()).hexdigest()[:12]
    escrever(p, ".delta-11/quadro/camada-3/linhas/shield-1.md", f"Situação: encerrado\n- Aval: .delta-11/estado/anotacao.md {impressao}\n")
    r2 = esteira(p, "back", "--remoto", str(bare))
    return (recusou(r1, "nada foi enviado ao GitHub") and ".delta-11/estado/anotacao.md, linha 1, tem um segredo do cofre ou do .env" in ultima(r1[1])
            and "valor-secreto-do-historico" not in r1[1] and vazio and entrou(r2)
            and git(bare, "rev-parse", "main") == git(p, "rev-parse", "HEAD")), r1[1] + r2[1]


def o_envio_confere_o_que_vai(p: Path) -> tuple[bool, str]:
    """19/12: com o remoto ligado, cada envio confere o que vai e o remoto ainda não tem: um token que entrou por fora da esteira segura o
    envio (a entrega entra aqui, com o ALERTA); o aval do SHIELD para o conteúdo exato libera o próximo."""
    bare = remoto_de(p)
    falsa = "ghp_" + "Z9y8X7w6" * 5
    commit_por_baixo(p, {".delta-11/estado/token.md": f"TOKEN={falsa}\n"}, "uma anotação feita à mão")
    escrever(p, "src/telas/inicio.js", "BOM 61\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 61\n"})
    r1 = esteira(p, "front", "src/telas/inicio.js")
    segurado = git(bare, "rev-parse", "main") != git(p, "rev-parse", "HEAD")
    impressao = hashlib.sha256(f"TOKEN={falsa}\n".encode()).hexdigest()[:12]
    escrever(p, ".delta-11/quadro/camada-3/linhas/shield-1.md", f"Situação: encerrado\n- Aval: .delta-11/estado/token.md {impressao}\n")
    escrever(p, "src/telas/inicio.js", "BOM 62\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 62\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js")
    return (entrou(r1) and "ALERTA: nada foi enviado ao GitHub" in r1[1] and ".delta-11/estado/token.md, linha 1, tem token do GitHub" in r1[1]
            and falsa not in r1[1] and segurado and entrou(r2) and "ALERTA: nada foi enviado" not in r2[1]
            and git(bare, "rev-parse", "main") == git(p, "rev-parse", "HEAD")), r1[1] + r2[1]


def o_registro_nao_guarda_segredo(p: Path) -> tuple[bool, str]:
    """19/12: o guardador do registro (fim do Documentador e do CRONOS) deixa fora do commit a anotação com segredo, diz por quê sem o segredo,
    e não envia ao remoto o que tem segredo."""
    ganchos = p / ".claude/hooks/delta-11"
    for arquivo in ("guardar-registro.py", "motor.py", "segredos.py"):
        shutil.copy2(MOTOR / "ganchos" / arquivo, ganchos / arquivo)
    shutil.copytree(MOTOR / "ganchos" / "motores", ganchos / "motores", ignore=shutil.ignore_patterns("__pycache__"))
    bare = remoto_de(p)

    def guardar() -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-I", "-B", str(ganchos / "guardar-registro.py"), "claude-code"], input="{}", capture_output=True, text=True, cwd=p,
                              env={**AMBIENTE, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")
    escrever(p, ".delta-11/cofre/CHAVE_DO_SERVICO", "valor-secreto-do-registro\n")
    escrever(p, ".delta-11/estado/com-segredo.md", "a chave é valor-secreto-do-registro\n")
    escrever(p, ".delta-11/estado/boa.md", "nada de segredo aqui\n")
    g1 = guardar()
    aviso = (p / ".delta-11/esteira/registro-sem-segredo.txt").read_text(encoding="utf-8") if (p / ".delta-11/esteira/registro-sem-segredo.txt").is_file() else ""
    primeiro = (no_head(p, ".delta-11/estado/boa.md") == "nada de segredo aqui\n" and no_head(p, ".delta-11/estado/com-segredo.md") is None
                and ".delta-11/estado/com-segredo.md, linha 1, tem um segredo do cofre ou do .env" in aviso and "valor-secreto-do-registro" not in aviso
                and git(bare, "rev-parse", "main") == git(p, "rev-parse", "HEAD"))
    falsa = "ghp_" + "Q1w2E3r4" * 5
    commit_por_baixo(p, {".delta-11/estado/token.md": f"TOKEN={falsa}\n"}, "uma anotação feita à mão")
    escrever(p, ".delta-11/estado/outra.md", "mais uma\n")
    g2 = guardar()
    segundo = no_head(p, ".delta-11/estado/outra.md") == "mais uma\n" and git(bare, "rev-parse", "main") != git(p, "rev-parse", "HEAD")
    return primeiro and segundo and g1.returncode == 0 and g2.returncode == 0, aviso + g1.stderr[-300:] + g2.stderr[-300:]


def o_aviso_de_abertura_tira_as_orfas(p: Path) -> tuple[bool, str]:
    """O aviso de abertura (situacao.py) pede a limpeza: com a Camada 3 selada, a cópia limpa da esteira sai e o aviso diz; um produto sem sinais não é tocado nem fala disso."""
    ganchos = p / ".claude/hooks/delta-11"
    for arquivo in ("situacao.py", "registro_de_cronos.py", "motor.py", "carimbo.py", "impressao_digital.py"):
        shutil.copy2(MOTOR / "ganchos" / arquivo, ganchos / arquivo)
    shutil.copytree(MOTOR / "ganchos" / "motores", ganchos / "motores", ignore=shutil.ignore_patterns("__pycache__"))

    def abertura() -> str:
        return subprocess.run([sys.executable, "-I", "-B", str(ganchos / "situacao.py"), "claude-code"], input=json.dumps({"source": "startup", "session_id": "nova"}), capture_output=True,
                              text=True, env={**AMBIENTE, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout
    sem_sinais = abertura()
    nova_copia(p, "z1")
    nova_copia(p, "z2")
    escrever(p / COPIAS / "z2", "src/telas/nova.js", "trabalho\n")
    com_camada_aberta = abertura()
    z1_com_camada_aberta = (p / COPIAS / "z1").exists()
    escrever(p, ".delta-11/quadro/camada-3/quadro.md", "# Quadro\n\nSituação: selado\n")
    depois = abertura()
    certo = ("cópia" not in sem_sinais and z1_com_camada_aberta and "tirou a cópia órfã" not in com_camada_aberta and not (p / COPIAS / "z1").exists()
             and "- tirou a cópia órfã .claude/worktrees/z1" in depois and "- A cópia .claude/worktrees/z2 (criada pela esteira) tem trabalho" in depois and (p / COPIAS / "z2").is_dir()
             and sinais_das_copias(p) == ["z2.json"])
    return certo, sem_sinais[-200:] + com_camada_aberta[-200:] + depois[-400:]


def envelhecer(pasta: Path) -> None:
    """Os arquivos da cópia como se ninguém mexesse neles há 25 horas (mais que HORAS_PARADA)."""
    velho = time.time() - 25 * 3600
    for raiz, subpastas, arquivos in os.walk(pasta):
        subpastas[:] = [s for s in subpastas if s != ".git"]
        for nome in arquivos:
            os.utime(os.path.join(raiz, nome), (velho, velho))


def copia_parada_vira_ramo(p: Path) -> tuple[bool, str]:
    """Sem Camada 3 aberta, a cópia parada há mais de um dia, da esteira ou do Claude Code, tem o trabalho guardado num commit do ramo `guardado/<nome>` e a pasta sai
    (o ramo `worktree-<nome>` sai junto: fica um ramo só por cópia); a sem trabalho sai junto com o ramo. Nenhuma pasta de cópia esquecida fica no computador; o trabalho fica no git."""
    escrever(p, ".worktreeinclude", ".env\n")
    nova_copia(p, "w1")
    escrever(p / COPIAS / "w1", "src/telas/nova.js", "trabalho parado da esteira\n")
    candidata(p, "parada-com-trabalho", {"src/telas/outra.js": "trabalho parado do claude\n"})
    candidata(p, "parada-sem-trabalho", {})
    for nome in ("w1", "parada-com-trabalho", "parada-sem-trabalho"):
        envelhecer(p / COPIAS / nome)
    escrever(p, ".delta-11/quadro/camada-3/quadro.md", "# Quadro\n\nSituação: selado\n")
    r = esteira(p, "--varrer-copias")
    ramos = git(p, "for-each-ref", "--format=%(refname:short)", "refs/heads/").split()
    certo = (r[0] == 0 and not any((p / COPIAS / n).exists() for n in ("w1", "parada-com-trabalho", "parada-sem-trabalho"))
             and git(p, "show", "guardado/w1:src/telas/nova.js") == "trabalho parado da esteira" and sinais_das_copias(p) == []
             and git(p, "show", "guardado/parada-com-trabalho:src/telas/outra.js") == "trabalho parado do claude"
             and sorted(r for r in ramos if r != "main" and r != "master") == ["guardado/parada-com-trabalho", "guardado/w1"] and ".claude/worktrees" not in git(p, "worktree", "list")
             and "ficou no ramo guardado/w1" in r[1] and "ficou no ramo guardado/parada-com-trabalho" in r[1] and "não tinha trabalho novo" in r[1]
             and "--retomar guardado/w1" in r[1]
             and not git(p, "status", "--porcelain", "--", "src"))
    return certo, r[1] + " " + str(ramos)


CASOS.append(("`sh esteira cronos --nova-copia <nome>` cria `.claude/worktrees/<nome>` no ramo `worktree-<nome>`, a partir do HEAD, e devolve o caminho; deixa o sinal; a pasta principal não muda", a_copia_nasce))
CASOS.append(("a cópia leva o que o `.worktreeinclude` manda e o git ignora (o `.env`); o arquivo do git com mudança sem commit não vai", a_copia_leva_o_worktreeinclude))
CASOS.append(("nome que não serve (espaço, `..`, hífen na frente, barra, ponto e vírgula, acento, vazio, 64 caracteres, dois nomes, nenhum): RECUSOU, sem sobra; 63 caracteres servem", nome_que_nao_serve))
CASOS.append(("nome que já existe (cópia, maiúsculas, ramo com trabalho, pasta): RECUSOU, e nada muda; o ramo de cópia que sobrou vazio sai e não prende o nome", nome_que_ja_existe))
CASOS.append(("só quem as rotas dizem (o CRONOS) cria cópia: Construtor, Selador, ATLAS e outros nomes, RECUSOU", so_quem_cria_candidatas))
CASOS.append(("de uma subpasta ou de dentro de uma cópia, o pedido da cópia RECUSOU: ela nasce na raiz da pasta principal", so_na_raiz_da_pasta_principal))
CASOS.append(("com a esteira ocupada (a trava de um por vez do commit; uma junção rodando), o pedido da cópia RECUSOU sem sobra; depois da junção, a cópia nasce", com_a_esteira_ocupada))
CASOS.append(("três pedidos de cópia ao mesmo tempo: as três nascem, cada uma com ramo e sinal", varias_candidatas_nascem_juntas))
CASOS.append(("a junção pela esteira da cópia nova: a escolhida entra, a outra sai, e saem o ramo, o sinal e o registro do git; as linhas ficam em candidatas/", junta_a_copia_nova_e_descarta_as_outras))
CASOS.append(("o descarte pela esteira da cópia nova: sai a cópia, o ramo e o sinal; as linhas ficam; nada entra", descarta_a_copia_nova))
CASOS.append(("cópia órfã de pasta sumida: o próximo pedido tira o sinal, o registro e o ramo (o ramo com commit da candidata fica, e a esteira diz)", copia_orfa_de_pasta_sumida))
CASOS.append(("cópia órfã sem Camada 3 aberta: a limpa sai, a com trabalho mexida há pouco fica com o aviso do descarte, a do Claude Code mexida há pouco não é tocada; com a Camada 3 aberta, nenhuma sai", copia_orfa_sem_camada_3))
CASOS.append(("19/12: o .env de qualquer nome, `*.pem`, `*.key` e `credentials.json` não entram em pasta nenhuma; o `.env.example` entra", arquivos_de_chave_nao_entram))
CASOS.append(("19/12: ao ligar o remoto, o histórico inteiro é conferido antes do primeiro envio; o aval do SHIELD libera o conteúdo exato", o_primeiro_envio_confere_o_historico))
CASOS.append(("19/12: cada envio confere o que vai; com segredo, a entrega entra aqui com o ALERTA e nada sobe até o aval", o_envio_confere_o_que_vai))
CASOS.append(("19/12: o guardador do registro deixa fora a anotação com segredo, diz por quê sem o segredo, e não envia segredo", o_registro_nao_guarda_segredo))
CASOS.append(("o aviso de abertura tira as cópias órfãs que a esteira criou e diz o que tirou e o que espera decisão; sem sinais, não toca em nada", o_aviso_de_abertura_tira_as_orfas))
CASOS.append(("cópia parada há mais de um dia, sem Camada 3 aberta (da esteira ou do Claude Code): o trabalho vai para um commit do ramo `guardado/<nome>` e a pasta sai; a sem trabalho sai com o ramo", copia_parada_vira_ramo))


GH_DE_MENTIRA = '#!/bin/sh\n# O gh de mentira do pulso: responde como o GitHub, sem internet. CENARIO: aprova, reprova, reprova-e-passa, cobranca, nao-comeca, sem-login.\nESTADO="@ESTADO@"; CENARIO="@CENARIO@"\ncase "$1 $2" in\n  "auth status") [ "$CENARIO" = sem-login ] && exit 1; exit 0 ;;\n  "repo view") if [ "$CENARIO" = publico ]; then echo \'{"visibility":"PUBLIC"}\'; else echo \'{"visibility":"PRIVATE"}\'; fi ;;\n  "run list") if [ "$CENARIO" = nao-comeca ]; then echo "[]"; else echo \'[{"databaseId": 7}]\'; fi ;;\n  "run view")\n    if [ "$5" = jobs ] && [ "$CENARIO" = cobranca ]; then echo \'{"jobs":[{"databaseId":70,"name":"conferir no ubuntu-latest","conclusion":"failure","steps":[]}]}\'; exit 0; fi\n    if [ "$5" = jobs ]; then echo \'{"jobs":[{"name":"conferir no ubuntu-latest","conclusion":"failure","steps":[{"name":"A esteira","conclusion":"failure"}]},{"name":"conferir no macos-latest","conclusion":"success"}]}\'; exit 0; fi ;;\n  api\\ repos/\\{owner\\}/\\{repo\\}/actions/runs/*)\n    VEZ=$(cat "$ESTADO" 2>/dev/null || echo 1)\n    case "$CENARIO" in\n      aprova|publico) echo \'{"status":"completed","conclusion":"success","run_attempt":1}\' ;;\n      reprova) echo "{\\"status\\":\\"completed\\",\\"conclusion\\":\\"failure\\",\\"run_attempt\\":$VEZ}" ;;\n      cobranca) echo \'{"status":"completed","conclusion":"failure","run_attempt":1}\' ;;\n      reprova-e-passa) if [ "$VEZ" = 2 ]; then echo \'{"status":"completed","conclusion":"success","run_attempt":2}\'; else echo \'{"status":"completed","conclusion":"failure","run_attempt":1}\'; fi ;;\n    esac ;;\n  api\\ repos/\\{owner\\}/\\{repo\\}/check-runs/*) echo \'[{"message":"The job was not started because recent account payments have failed or your spending limit needs to be increased. Please check the Billing & plans section in your settings"}]\' ;;\n  "run rerun") echo 2 > "$ESTADO"; echo "rodou de novo: $3 $4" >> "$ESTADO.log" ;;\nesac\n'


FLUXO_NOVO = "name: esteira\n# as máquinas vêm de: sh esteira --maquinas\n"


def publicacao_com_o_github(p: Path, cenario: str, remoto_quebrado: bool = False, liberado: bool = False,
                            rodadas_antes: int = 0) -> tuple[str, bool, str, Path]:
    """Um produto com a automação do repositório ligada (o fluxo .github/workflows/esteira.yml no commit) e o remoto "no GitHub" (uma pasta cujo
    caminho tem github.com), com o `gh` de mentira no cenário dito. Devolve (o resultado da publicação, se publicou, a saída da esteira, a pasta do gh)."""
    if not liberado:
        (p / ".delta-11/publicar-sem-github.md").unlink()
    if rodadas_antes:  # rodadas que o teste do GitHub já reprovou seguidas, antes desta
        escrever(p, ".delta-11/esteira/rodadas-reprovadas", f"{rodadas_antes}\n")
    pasta_do_gh = p.parent / f"gh-{p.name}"
    pasta_do_gh.mkdir()
    (pasta_do_gh / "gh").write_text(GH_DE_MENTIRA.replace("@ESTADO@", str(pasta_do_gh / "estado")).replace("@CENARIO@", cenario), encoding="utf-8")
    (pasta_do_gh / "gh").chmod(0o755)
    remoto = p.parent / "github.com" / "dono" / f"{p.name}.git"
    if not remoto_quebrado:
        remoto.mkdir(parents=True)
        git(remoto, "init", "-q", "--bare")
    git(p, "remote", "add", "origin", str(remoto))
    commit_por_baixo(p, {".github/workflows/esteira.yml": FLUXO_NOVO}, "a automação do repositório\n\nEsteira: entrou")
    escrever(p, ".github/workflows/esteira.yml", FLUXO_NOVO)
    escrever(p, "src/telas/inicio.js", "BOM 9\n")
    publicado = p.parent / f"{p.name}-publicado"
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 9\n"})
    r = esteira(p, "front", "src/telas/inicio.js", PULSO_PUBLICADO=str(publicado), PATH=f"{pasta_do_gh}{os.pathsep}{os.environ.get('PATH', '')}",
                DELTA11_PULSO_INTERVALO_DO_GITHUB="0.2", DELTA11_PULSO_APARECER_MAX="2")
    resultado = p / ".delta-11/esteira/publicacao.md"
    for _ in range(300):  # o publicador é um processo à parte: espera o resultado dele (até 60 s)
        if resultado.is_file() and not any((p / ".delta-11/esteira/publicar").glob("*.json")):
            break
        time.sleep(0.2)
    texto = resultado.read_text(encoding="utf-8") if resultado.is_file() else ""
    return texto, publicado.exists(), r[1], pasta_do_gh


def publica_depois_que_o_github_aprova(p: Path) -> tuple[bool, str]:
    texto, publicou, saida, _ = publicacao_com_o_github(p, "aprova")
    return ("a publicação espera o teste do GitHub" in saida and ultima(saida) == "ENTROU" and texto.startswith("Publicado") and publicou
            and not any((p / ".delta-11/esteira/publicar").glob("*.json"))), saida + texto


def rodadas_reprovadas_no_produto(p: Path) -> str:
    arquivo = p / ".delta-11/esteira/rodadas-reprovadas"
    return arquivo.read_text(encoding="utf-8").strip() if arquivo.is_file() else ""


def nao_publica_se_o_github_reprova_duas_vezes(p: Path) -> tuple[bool, str]:
    texto, publicou, saida, gh = publicacao_com_o_github(p, "reprova")
    return (ultima(saida) == "ENTROU" and texto.startswith("ALERTA") and 'reprovou duas vezes no Linux (no passo "A esteira")' in texto and not publicou
            and "rodada 1 de 3" in texto and "Volta ao time" in texto and "Sem chamar o dono" in texto and "Avise o dono" not in texto
            and rodadas_reprovadas_no_produto(p) == "1"
            and (gh / "estado.log").is_file() and (gh / "estado.log").read_text(encoding="utf-8").count("rodou de novo") == 1), saida + texto


def na_terceira_rodada_reprovada_avisa_o_dono(p: Path) -> tuple[bool, str]:
    texto, publicou, saida, _ = publicacao_com_o_github(p, "reprova", rodadas_antes=2)
    return (texto.startswith("ALERTA") and "rodada 3 de 3" in texto and "Avise o dono agora" in texto and "Volta ao time" not in texto
            and not publicou and rodadas_reprovadas_no_produto(p) == "3"), saida + texto


def publicou_zera_as_rodadas_reprovadas(p: Path) -> tuple[bool, str]:
    texto, publicou, saida, _ = publicacao_com_o_github(p, "aprova", rodadas_antes=2)
    return texto.startswith("Publicado") and publicou and rodadas_reprovadas_no_produto(p) == "0", saida + texto


def roda_de_novo_uma_vez_e_publica(p: Path) -> tuple[bool, str]:
    texto, publicou, saida, gh = publicacao_com_o_github(p, "reprova-e-passa")
    return texto.startswith("Publicado") and publicou and (gh / "estado.log").is_file(), saida + texto


def nao_publica_se_o_teste_nao_comeca(p: Path) -> tuple[bool, str]:
    texto, publicou, saida, _ = publicacao_com_o_github(p, "nao-comeca")
    return texto.startswith("ALERTA") and "não começou o teste" in texto and not publicou, saida + texto


def cobranca_do_github_avisa_o_dono_sem_rodar_de_novo(p: Path) -> tuple[bool, str]:
    texto, publicou, saida, gh = publicacao_com_o_github(p, "cobranca", rodadas_antes=1)
    return (ultima(saida) == "ENTROU" and not publicou and texto.startswith("ALERTA") and "pagamento pendente" in texto
            and "Billing and plans" in texto and "avise o dono agora" in texto and "reprovou duas vezes" not in texto
            and not (gh / "estado.log").exists() and rodadas_reprovadas_no_produto(p) == "1"), saida + texto


def sem_login_do_gh_nao_publica_e_avisa(p: Path) -> tuple[bool, str]:
    texto, publicou, saida, _ = publicacao_com_o_github(p, "sem-login")
    return (entrou((0, saida)) and not publicou and texto.startswith("ALERTA") and "falta o login do GitHub" in texto
            and "publicar-sem-github.md" in texto), saida + texto


def sem_login_com_a_liberacao_do_dono_publica(p: Path) -> tuple[bool, str]:
    _, publicou, saida, _ = publicacao_com_o_github(p, "sem-login", liberado=True)
    return entrou((0, saida)) and publicou and "o dono liberou publicar sem o teste do GitHub" in saida and "a publicação espera" not in saida, saida


def sem_github_nenhum_nao_publica(p: Path) -> tuple[bool, str]:
    (p / ".delta-11/publicar-sem-github.md").unlink()
    publicado = p.parent / f"{p.name}-publicado"
    escrever(p, "src/telas/inicio.js", "BOM 9\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 9\n"})
    r = esteira(p, "front", "src/telas/inicio.js", PULSO_PUBLICADO=str(publicado))
    texto = (p / ".delta-11/esteira/publicacao.md").read_text(encoding="utf-8") if (p / ".delta-11/esteira/publicacao.md").is_file() else ""
    return entrou(r) and not publicado.exists() and "não está ligado ao GitHub" in texto and "crie uma, grátis" in texto, r[1] + texto


def envio_que_falha_nao_publica(p: Path) -> tuple[bool, str]:
    _, publicou, saida, _ = publicacao_com_o_github(p, "aprova", remoto_quebrado=True)
    return ultima(saida) == "ENTROU" and "falhou 3 vezes" in saida and "não publiquei: o envio ao GitHub falhou" in saida and not publicou, saida


CASOS.append(("a publicação espera o GitHub: a entrega devolve na hora, o publicador espera o teste aprovar e publica a mesma montagem", publica_depois_que_o_github_aprova))
CASOS.append(("o GitHub reprova: o teste roda de novo uma vez; reprovou de novo, não publica, e o sistema e o passo que falharam voltam ao time, "
              "sem chamar o dono (rodada 1 de 3)", nao_publica_se_o_github_reprova_duas_vezes))
CASOS.append(("a terceira rodada seguida reprovada: não publica e avisa o dono", na_terceira_rodada_reprovada_avisa_o_dono))
CASOS.append(("publicou: as rodadas reprovadas voltam a zero", publicou_zera_as_rodadas_reprovadas))
CASOS.append(("o GitHub reprova e passa ao rodar de novo: publica", roda_de_novo_uma_vez_e_publica))
CASOS.append(("o teste do GitHub não começa: não publica e avisa", nao_publica_se_o_teste_nao_comeca))
CASOS.append(("o GitHub trava por cobrança (15/12): não roda de novo, não soma rodada reprovada e avisa o dono de que é o pagamento",
              cobranca_do_github_avisa_o_dono_sem_rodar_de_novo))
CASOS.append(("sem o login do GitHub: a mudança entra, mas não publica e avisa (05/12)", sem_login_do_gh_nao_publica_e_avisa))
CASOS.append(("sem o login do GitHub, com a liberação do dono (publicar-sem-github.md): publica sem o teste e diz", sem_login_com_a_liberacao_do_dono_publica))
CASOS.append(("o produto sem GitHub nenhum: entra, não publica, e o alerta pede a conta grátis", sem_github_nenhum_nao_publica))
def repositorio_publico_avisa(p: Path) -> tuple[bool, str]:
    texto, publicou, saida, _ = publicacao_com_o_github(p, "publico")
    aviso = p / ".delta-11/esteira/repositorio-publico.md"
    return publicou and aviso.is_file() and "está público" in saida, saida + texto


CASOS.append(("Parte C: o repositório que ficou público é avisado ao ATLAS (as anotações dos agentes ficam visíveis), e a publicação segue", repositorio_publico_avisa))
CASOS.append(("o envio ao GitHub falha 3 vezes: não publica (o GitHub não pôde conferir) e avisa", envio_que_falha_nao_publica))


def com_comandos_novos(p: Path, linhas: str, roteiros: dict[str, str]) -> None:
    """O contrato da base (do cardápio, campo `padrao`) já no produto: na pasta e no último commit, como o instalador deixa."""
    mudancas = {"esteira-comandos.txt": COMANDOS + linhas, **roteiros}
    for arquivo, texto in mudancas.items():
        escrever(p, arquivo, texto)
    commit_por_baixo(p, mudancas, "o contrato da base")


def padronizador_conserta_antes_da_revisao(p: Path) -> tuple[bool, str]:
    com_comandos_novos(p, "padronizar: sh padronizar.sh\n", {"padronizar.sh": 'for a in "$@"; do sed -i "" -e "s/[[:space:]]*$//" "$a"; done\n'})
    escrever(p, "src/telas/inicio.js", "BOM 2   \n")
    primeira = esteira(p, "front", "src/telas/inicio.js")  # sem aprovação: recusa, mas o arquivo já sai padronizado para o Inspetor ver
    consertado = (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM 2\n"
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    # Na pasta principal, a caixa roda sem `--raiz` (que só aceita cópia): aqui o produto mora no temporário, onde o `--raiz` passaria, e por
    # isso o pulso confere o comando no relato, e não só o resultado (08/12: num produto fora do temporário, o padronizar nunca rodou).
    relatos = "\n".join(r.read_text(encoding="utf-8", errors="replace") for r in (p / ".delta-11/esteira").glob("*.log"))
    padronizou = [l for l in relatos.splitlines() if l.startswith("$ ") and "padronizar.sh" in l]
    return (not entrou(primeira) and consertado and entrou(r) and no_head(p, "src/telas/inicio.js") == "BOM 2\n" and padronizou
            and not any("--raiz" in l for l in padronizou)), primeira[1] + "\n" + r[1] + "\n" + "\n".join(padronizou)


def padronizador_que_falha_nao_recusa(p: Path) -> tuple[bool, str]:
    com_comandos_novos(p, "padronizar: sh padronizar.sh\n", {"padronizar.sh": "echo nao consegui; exit 3\n"})
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    return entrou(r) and "o padronizador não consertou tudo" in r[1], r[1]


def conferidor_de_tipos_recusa(p: Path) -> tuple[bool, str]:
    com_comandos_novos(p, "conferir-tipos: sh tipos.sh\n", {"tipos.sh": "! grep -q TIPO_ERRADO src/telas/inicio.js\n"})
    escrever(p, "src/telas/inicio.js", "BOM TIPO_ERRADO\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM TIPO_ERRADO\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    return recusou(r, "o conferidor de tipos achou erro") and no_head(p, "src/telas/inicio.js") == "BOM\n", r[1]


def conferir_tipos_mudado_sem_aval(p: Path) -> tuple[bool, str]:
    escrever(p, "esteira-comandos.txt", COMANDOS + "conferir-tipos: true\n")
    r = esteira(p, "back", "esteira-comandos.txt")
    return recusou(r, "conferir-tipos"), r[1]


CASOS.append(("padronizar: roda antes do pedido de revisão, o Inspetor vê o arquivo já padronizado, e é essa versão que entra", padronizador_conserta_antes_da_revisao))
CASOS.append(("padronizar: um padronizador que falha só avisa e não recusa a entrega", padronizador_que_falha_nao_recusa))
CASOS.append(("conferir-tipos: erro de tipo recusa e nada entra", conferidor_de_tipos_recusa))
CASOS.append(("conferir-tipos: trocar o conferidor sem o aval do SHIELD recusa", conferir_tipos_mudado_sem_aval))



# ---------------------------------------------------------------- o teste das telas (`capturas:`): fotos de verdade, pela caixa do Mac
BASE_DA_WEB = MOTOR / "bases" / "site-ou-app-na-internet"
PAGINA = ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>{titulo}</title></head><body>'
          '<main {marca}><h1>{titulo}</h1><a data-acao-principal href="{link}" style="display:inline-block;padding:14px 20px">{botao}</a></main>'
          '</body></html>\n')
SERVIDOR = ('import { createServer } from "node:http";\nimport { readFileSync } from "node:fs";\n'
            'const porta = Number(process.argv[process.argv.indexOf("--port") + 1]);\n'
            'const paginas = { "/": "inicio.html", "/encomenda": "encomenda.html" };\n'
            'createServer((pedido, resposta) => {\n  const arquivo = paginas[pedido.url.split("?")[0]];\n'
            '  if (!arquivo) { resposta.writeHead(404); resposta.end("nada"); return; }\n'
            '  resposta.writeHead(200, { "content-type": "text/html; charset=utf-8" });\n'
            '  resposta.end(readFileSync(new URL(`./paginas/${arquivo}`, import.meta.url)));\n}).listen(porta);\n')
TELAS = {"telas": [{"nome": "inicio", "endereco": "/", "tem_de_aparecer": ["Encomendas de hoje"]},
                   {"nome": "encomenda", "endereco": "/encomenda", "tem_de_aparecer": ["Bolo de cenoura"]}],
         "ligacoes": [{"origem": "inicio", "texto": "Nova encomenda", "destino": "encomenda"},
                      {"origem": "encomenda", "texto": "Voltar", "destino": "inicio"}],
         "tarefas": [{"tarefa": "Cadastrar uma encomenda", "de": "inicio", "ate": "encomenda"}]}


def com_o_teste_das_telas(p: Path, inicio: str | None = None) -> None:
    """O produto de mentira com o teste das telas da base (o capturas.spec.ts e o playwright.config.ts de verdade), o @playwright/test
    do cardápio e um servidor de duas páginas no lugar do Vite; a caixa com os caches do npm e do navegador, como a instalação deixa."""
    versao = next(x["versao"] for x in json.loads((MOTOR / "pecas" / "cardapio.json").read_text(encoding="utf-8"))["bases"]["site-ou-app-na-internet"]["base"]
                  if x["nome"] == "@playwright/test")
    pacote = {"name": "pulso", "private": True, "type": "module",
              "scripts": {"abrir": "node servidor.mjs", "capturas": "playwright install chromium && playwright test tests/capturas.spec.ts"},
              "devDependencies": {"@playwright/test": versao}}
    mudancas = {
        "esteira-comandos.txt": COMANDOS + "capturas: npm run capturas\n",
        "instalar.sh": ARQUIVOS["instalar.sh"] + "npm install --no-audit --no-fund --silent\n",
        ".gitignore": ARQUIVOS[".gitignore"] + "node_modules/\ntest-results/\n",
        "package.json": json.dumps(pacote, indent=1) + "\n",
        "servidor.mjs": SERVIDOR,
        "paginas/inicio.html": inicio or PAGINA.format(titulo="Encomendas de hoje", marca='data-tela="inicio"', link="/encomenda", botao="Nova encomenda"),
        "paginas/encomenda.html": PAGINA.format(titulo="Bolo de cenoura", marca='data-tela="encomenda"', link="/", botao="Voltar"),
        "tests/telas.json": json.dumps(TELAS, ensure_ascii=False, indent=1) + "\n",
        "tests/capturas.spec.ts": (BASE_DA_WEB / "tests" / "capturas.spec.ts").read_text(encoding="utf-8"),
        "playwright.config.ts": (BASE_DA_WEB / "playwright.config.ts").read_text(encoding="utf-8"),
    }
    for arquivo, texto in mudancas.items():
        escrever(p, arquivo, texto)
    commit_por_baixo(p, mudancas, "o teste das telas\n\nEsteira: entrou")
    ganchos = p / ".claude/hooks/delta-11"
    shutil.copy2(MOTOR / "ganchos" / "motor.py", ganchos)
    shutil.copytree(MOTOR / "ganchos" / "motores", ganchos / "motores", ignore=shutil.ignore_patterns("__pycache__"))
    escrever(p, ".delta-11/motor/VERSAO", json.dumps({"motor": "claude-code"}) + "\n")
    escrever(p, ".claude/settings.json", json.dumps({"sandbox": {"filesystem": {"allowWrite": ["~/.npm", "~/Library/Caches", "~/.cache"]}}}) + "\n")


def carregar_a_conferencia():
    especificacao = importlib.util.spec_from_file_location("conferencia", MOTOR / "ganchos" / "conferencia.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def fotos_de_verdade(p: Path) -> tuple[bool, str]:
    """A esteira roda `capturas:` na cópia, pela caixa, e guarda fora dela as fotos (PNG de verdade), os cliques e a versão; a
    conferência aceita essas fotos como as da versão que entrou por último."""
    com_o_teste_das_telas(p)
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    pasta = p / ".delta-11/esteira/capturas"
    fotos = [pasta / f"{tela}-{onde}.png" for tela in ("inicio", "encomenda") for onde in ("computador", "celular")]
    png = all(f.is_file() and f.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and f.stat().st_size > 1000 for f in fotos)
    cliques = json.loads((pasta / "cliques-1.json").read_text(encoding="utf-8")) if (pasta / "cliques-1.json").is_file() else {}
    conferencia = carregar_a_conferencia()
    versao = (pasta / "versao.txt").read_text(encoding="utf-8").strip() if (pasta / "versao.txt").is_file() else ""
    olhou = conferencia.conferir_as_fotos(p, "FALTA", ["encomenda", "inicio"], [("Cadastrar uma encomenda", "inicio", "encomenda", 2)])
    certo = (entrou(r) and png and cliques.get("cliques") == 1 and versao == conferencia.versao_do_codigo(p, "HEAD")
             and olhou == ["OK: cada tela tem a foto no computador e no celular, da versão que entrou por último."]
             and not (p / "test-results").exists())
    return certo, r[1] + f"\npng={png} cliques={cliques} versão={versao[:12]} conferência={olhou}"


def fotos_que_falham(p: Path) -> tuple[bool, str]:
    """Tela sem a marca data-tela, ou clique que não leva ao destino do fluxo: o teste das telas falha, a esteira recusa e nenhuma
    foto nova é guardada."""
    com_o_teste_das_telas(p, inicio=PAGINA.format(titulo="Encomendas de hoje", marca="", link="/encomenda", botao="Nova encomenda"))
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    sem_marca = esteira(p, "front", "src/telas/inicio.js")
    errado = PAGINA.format(titulo="Encomendas de hoje", marca='data-tela="inicio"', link="/", botao="Nova encomenda")
    commit_por_baixo(p, {"paginas/inicio.html": errado}, "front: paginas/inicio.html\n\nEsteira: entrou")
    escrever(p, "paginas/inicio.html", errado)
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    clique = esteira(p, "front", "src/telas/inicio.js")
    certo = (recusou(sem_marca, "o teste das telas falhou") and "não mostrou a marca data-tela" in ultima(sem_marca[1])
             and recusou(clique, "o teste das telas falhou") and "não leva à tela encomenda" in ultima(clique[1])
             and not (p / ".delta-11/esteira/capturas").exists())
    return certo, sem_marca[1] + "\n" + clique[1]


def internet_para_o_navegador() -> bool:
    try:
        feito = subprocess.run(["npm", "view", "@playwright/test", "version"], capture_output=True, text=True, timeout=60)
        return feito.returncode == 0 and bool(feito.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        return False


SEM_O_TESTE_DAS_TELAS = ""
if CAIXA_DO_MAC and shutil.which("npm") and internet_para_o_navegador():
    CASOS.append(("capturas: a esteira tira as fotos de verdade na cópia, pela caixa, e as guarda com a versão e os cliques; a conferência as aceita", fotos_de_verdade))
    CASOS.append(("capturas: tela sem a marca data-tela e clique que não leva ao destino: RECUSOU, sem foto nova", fotos_que_falham))
else:
    SEM_O_TESTE_DAS_TELAS = ("PULADO: o teste das telas com foto de verdade (precisa da caixa do Mac, do npm e de internet para baixar o "
                             "@playwright/test e o navegador; aqui falta um deles): não está provado nesta rodada.")

# ---------------------------------------------------------------- 12/12: os consertos da esteira que estavam sem teste (cada um com o caso que o prova)
PADRONIZADOR_QUE_TIRA_ESPACOS = 'for a in "$@"; do sed -e "s/[[:space:]]*$//" "$a" > "$a.tmp" && mv "$a.tmp" "$a"; done\n'  # o mesmo no Mac e no Linux, e repetir não muda mais nada
CAPTURAS_DE_MENTIRA = ('[ -n "$PULSO_REGISTRO" ] && echo fotografou >> "$PULSO_REGISTRO"\n'
                       'mkdir -p test-results/capturas/inicio test-results/capturas/encomenda\n'
                       "printf 'foto-inicio-computador' > test-results/capturas/inicio/computador.png\n"
                       "printf 'foto-encomenda-celular' > test-results/capturas/encomenda/celular.png\n"
                       "printf '{\"cliques\": 1}\\n' > test-results/capturas/cliques-1.json\n"
                       "printf 'nota' > test-results/capturas/inicio/anotacao.txt\n")
PASTA_DAS_FOTOS = ".delta-11/esteira/capturas"
PASTA_DOS_TESTES_GUARDADOS = ".delta-11/esteira/testes-que-passaram"


def registro_de(p: Path) -> Path:
    return p.parent / f"{p.name}-registro"


def o_que_rodou(p: Path) -> list[str]:
    registro = registro_de(p)
    return registro.read_text(encoding="utf-8").split() if registro.exists() else []


def todas_as_linhas_dos_relatos(p: Path) -> list[str]:
    linhas: list[str] = []
    for relato in (p / ".delta-11/esteira").glob("*.log"):
        linhas += relato.read_text(encoding="utf-8", errors="replace").splitlines()
    return linhas


def uma_recusa_traz_todos_os_problemas(p: Path) -> tuple[bool, str]:
    """12/12: problemas que não dependem um do outro vêm todos numa recusa só, numerados, e nada entra: o arquivo que não existe e o do
    território de outro; e o do território de outro, o teste afrouxado sem aval e o segredo (a conferência dos testes e a do que sobe também dizem o que acharam)."""
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "banco/x.sql", "select 2;\n")
    r1 = esteira(p, "front", "src/telas/fantasma.js", "banco/x.sql")
    falsa = "ghp_" + "A1b2C3d4" * 5
    escrever(p, "testes/a.test.sh", "true\n")
    escrever(p, "testes/chave.test.sh", f'TOKEN={falsa}\ntest -n "$TOKEN"\n')
    r2 = esteira(p, "shield", "banco/x.sql", "testes/a.test.sh", "testes/chave.test.sh")
    t1, t2 = ultima(r1[1]), ultima(r2[1])
    dois = (recusou(r1, "2 problemas nesta entrega, todos de uma vez") and "(1) " in t1 and " | (2) " in t1
            and t1.index("não existe na pasta nem no último commit") < t1.index("é do território de vault"))
    tres = (recusou(r2, "3 problemas nesta entrega, todos de uma vez") and "(1) banco/x.sql é do território de vault" in t2
            and " | (2) teste que some ou afrouxa sem o aval do SHIELD" in t2 and " | (3) o que subiria ao GitHub não pode subir" in t2 and falsa not in r2[1])
    nada_entrou = (git(p, "rev-parse", "HEAD") == antes and (p / "banco/x.sql").read_text(encoding="utf-8") == "select 2;\n"
                   and not any(l.startswith("ENTROU") for l in todas_as_linhas_dos_relatos(p)))
    return dois and tres and nada_entrou, t1 + "\n" + t2


def um_problema_so_fica_no_formato_de_antes(p: Path) -> tuple[bool, str]:
    """Com um problema só, a recusa não vira lista: o motivo vem como antes, sem `problemas nesta entrega`, tanto na primeira conferência (o arquivo que
    não existe) quanto na dos testes (o teste afrouxado sem aval)."""
    r1 = esteira(p, "front", "src/telas/fantasma.js")
    escrever(p, "testes/a.test.sh", "true\n")
    r2 = esteira(p, "shield", "testes/a.test.sh")
    return (recusou(r1, "src/telas/fantasma.js não existe na pasta nem no último commit") and "problemas nesta entrega" not in ultima(r1[1])
            and recusou(r2, "teste que some ou afrouxa sem o aval do SHIELD: testes/a.test.sh") and "problemas nesta entrega" not in ultima(r2[1])
            and "(1)" not in ultima(r1[1]) and "(1)" not in ultima(r2[1])), ultima(r1[1]) + "\n" + ultima(r2[1])


def arquivo_do_motor_tem_um_motivo_so(p: Path) -> tuple[bool, str]:
    """Um arquivo do motor (a `esteira` da raiz, o programa dela em .claude/hooks/delta-11/) entregue junto com outro problema aparece com UM motivo (`é do
    motor`), sem um segundo, o do território (a `esteira` cairia no do BACK, e o FRONT que a entrega ouviria que ela é do território de outro)."""
    escrever(p, "esteira", ESTEIRA.read_text(encoding="utf-8") + "\n# mudada\n")
    escrever(p, PROGRAMA_NO_PRODUTO, esteira_mudada())
    r = esteira(p, "front", "esteira", PROGRAMA_NO_PRODUTO, "src/telas/fantasma.js")
    texto = ultima(r[1])
    return (recusou(r, "3 problemas nesta entrega, todos de uma vez") and texto.count("é do motor do Delta-11") == 2 and "esteira é do motor" in texto
            and f"{PROGRAMA_NO_PRODUTO} é do motor" in texto and "é do território de" not in texto and "não existe na pasta nem no último commit" in texto), texto


def padronizador_nao_mexe_no_arquivo_que_a_entrega_recusou(p: Path) -> tuple[bool, str]:
    """Com `padronizar:` configurado, o padronizador não mexe no arquivo que a própria entrega recusou (o do território de outro fica byte a byte
    igual na pasta); nos outros ele mexe."""
    com_comandos_novos(p, "padronizar: sh padronizar.sh\n", {"padronizar.sh": PADRONIZADOR_QUE_TIRA_ESPACOS})
    escrever(p, "banco/x.sql", "select 2;   \n")
    escrever(p, "src/telas/inicio.js", "BOM 2   \n")
    antes = git(p, "rev-parse", "HEAD")
    r = esteira(p, "front", "src/telas/inicio.js", "banco/x.sql")
    return (recusou(r, "banco/x.sql é do território de vault") and (p / "banco/x.sql").read_bytes() == b"select 2;   \n"
            and (p / "src/telas/inicio.js").read_bytes() == b"BOM 2\n" and git(p, "rev-parse", "HEAD") == antes), r[1]


def teste_que_ja_passou_nao_roda_de_novo(p: Path) -> tuple[bool, str]:
    """A entrega recusada só por `falta a revisão do Inspetor` e entregue de novo depois da aprovação não roda o `testar:` outra vez; com `publicar:`, ainda
    instala e monta (a publicação precisa do que a montagem gera); sem `publicar:`, não monta de novo."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    r1 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro_de(p)))
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro_de(p)))
    feito = o_que_rodou(p)
    com_publicar = (recusou(r1, "falta a revisão do Inspetor") and entrou(r2) and feito.count("testou") == 1 and feito.count("montou") == 2
                    and feito.count("instalou") == 2 and "já passaram" in r2[1])
    q = p.parent / "sem-publicar"
    shutil.copytree(p, q, symlinks=True)
    commit_por_baixo(q, {"esteira-comandos.txt": COMANDOS.replace("publicar: sh publicar.sh\n", "")}, "back: esteira-comandos.txt\n\nEsteira: entrou")
    escrever(q, "esteira-comandos.txt", COMANDOS.replace("publicar: sh publicar.sh\n", ""))
    escrever(q, "src/telas/inicio.js", "BOM 3\n")
    r3 = esteira(q, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro_de(q)))
    aprovar_amostra(q, {"src/telas/inicio.js": "BOM 3\n"})
    r4 = esteira(q, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro_de(q)))
    feito_q = o_que_rodou(q)
    sem_publicar = (recusou(r3, "falta a revisão do Inspetor") and entrou(r4) and feito_q.count("testou") == 1 and feito_q.count("montou") == 1
                    and "já passaram" in r4[1])
    return com_publicar and sem_publicar, f"{feito} {feito_q}\n" + r2[1] + r4[1]


def codigo_mudado_roda_os_testes_de_novo(p: Path) -> tuple[bool, str]:
    """Mudou o código entre uma entrega e a outra: os testes rodam de novo (a lembrança é da versão exata do código)."""
    registro = str(registro_de(p))
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    r1 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    escrever(p, "src/telas/inicio.js", "BOM 3\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 3\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    return (recusou(r1, "falta a revisão do Inspetor") and entrou(r2) and o_que_rodou(p).count("testou") == 2 and "já passaram" not in r2[1]), r2[1]


def anotacao_do_time_nao_refaz_os_testes(p: Path) -> tuple[bool, str]:
    """Entre as duas entregas só entrou uma anotação em `.delta-11/` (um commit que muda só `.delta-11/…`): a versão do código é a mesma, os testes não rodam de novo."""
    registro = str(registro_de(p))
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    r1 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    commit_por_baixo(p, {".delta-11/registro/r9.md": "registro\n"}, "registro do Delta-11")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    return (recusou(r1, "falta a revisão do Inspetor") and entrou(r2) and o_que_rodou(p).count("testou") == 1 and "já passaram" in r2[1]), r2[1]


def env_mudado_roda_os_testes_de_novo(p: Path) -> tuple[bool, str]:
    """Mudou o `.env` da pasta entre as duas entregas: o resultado dos testes pode ser outro, e eles rodam de novo."""
    registro = str(registro_de(p))
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    r1 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    escrever(p, ".env", "SEGREDO_DE_TESTE=2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    return (recusou(r1, "falta a revisão do Inspetor") and entrou(r2) and o_que_rodou(p).count("testou") == 2 and "já passaram" not in r2[1]), r2[1]


def so_as_seis_ultimas_versoes_ficam_guardadas(p: Path) -> tuple[bool, str]:
    """Pelo caminho real, sete versões diferentes de código passam nos testes: ficam guardadas só as seis últimas, e a mais velha sai."""
    pasta = p / PASTA_DOS_TESTES_GUARDADOS
    chaves: list[str] = []
    saidas = []
    for n in range(2, 9):
        antes = set(os.listdir(pasta)) if pasta.is_dir() else set()
        escrever(p, "src/telas/inicio.js", f"BOM {n}\n")
        r = esteira(p, "front", "src/telas/inicio.js")  # recusada só pela falta da revisão, mas os testes já passaram e ficam guardados
        saidas.append(ultima(r[1]))
        novas = set(os.listdir(pasta)) - antes if pasta.is_dir() else set()
        if not recusou(r, "falta a revisão do Inspetor") or len(novas) != 1:
            return False, f"entrega {n}: {ultima(r[1])} (novas guardadas: {novas})"
        chaves.append(novas.pop())
    ficaram = set(os.listdir(pasta))
    return len(set(chaves)) == 7 and ficaram == set(chaves[1:]) and len(ficaram) == 6, f"{len(ficaram)} guardadas; a primeira ficou: {chaves[0] in ficaram}"


def fotos_voltam_na_entrega_que_nao_rodou_os_testes(p: Path) -> tuple[bool, str]:
    """Com `capturas:`, a entrega que não roda os testes de novo recebe de volta as fotos da rodada guardada e as guarda em `.delta-11/esteira/capturas/`."""
    com_comandos_novos(p, "capturas: sh capturas.sh\n", {"capturas.sh": CAPTURAS_DE_MENTIRA})
    registro = str(registro_de(p))
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    r1 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    sem_fotos_ainda = not (p / PASTA_DAS_FOTOS).exists()  # a recusa não guarda fotos: só a entrega que entra
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    fotos = p / PASTA_DAS_FOTOS
    feito = o_que_rodou(p)
    certo = (recusou(r1, "falta a revisão do Inspetor") and sem_fotos_ainda and entrou(r2) and "já passaram" in r2[1]
             and feito.count("testou") == 1 and feito.count("fotografou") == 1
             and (fotos / "inicio-computador.png").is_file() and (fotos / "encomenda-celular.png").is_file() and (fotos / "cliques-1.json").is_file()
             and (fotos / "versao.txt").read_text(encoding="utf-8").strip() == carregar_a_conferencia().versao_do_codigo(p, "HEAD"))
    return certo, r1[1] + r2[1] + str(sorted(a.name for a in fotos.glob("*")) if fotos.is_dir() else "sem pasta de fotos")


def linha_do_aval_pronta_antes_de_entregar(p: Path) -> tuple[bool, str]:
    """`sh esteira <nome> --impressao <arquivo>` mostra a `Aval: <arquivo> <impressão>`; a linha copiada como está (o teste do SHIELD, na linha do Revisor; os
    comandos da esteira, que são do BACK, na linha do SHIELD) deixa a entrega entrar de primeira, sem recusa antes."""
    escrever(p, "testes/a.test.sh", "grep -q BO src/telas/inicio.js\n")
    m1 = esteira(p, "shield", "--impressao", "testes/a.test.sh")
    linha1 = next((l for l in m1[1].splitlines() if l.startswith("Aval: ")), "")
    escrever(p, ".delta-11/quadro/camada-3/linhas/revisor-1.md", "Situação: encerrado\n- " + linha1 + "\n")
    aprovar_amostra(p, {"testes/a.test.sh": "grep -q BO src/telas/inicio.js\n"})
    e1 = esteira(p, "shield", "testes/a.test.sh")
    novos = COMANDOS.replace("montar: sh montar.sh", "montar: sh montar.sh && true")
    escrever(p, "esteira-comandos.txt", novos)
    m2 = esteira(p, "back", "--impressao", "esteira-comandos.txt")
    linha2 = next((l for l in m2[1].splitlines() if l.startswith("Aval: ")), "")
    escrever(p, ".delta-11/quadro/camada-3/linhas/shield-1.md", "Situação: encerrado\n- " + linha2 + "\n")
    aprovar_amostra(p, {"esteira-comandos.txt": novos})
    e2 = esteira(p, "back", "esteira-comandos.txt")
    return (linha1.startswith(aval(p, "testes/a.test.sh") + " ") and linha2.startswith(aval(p, "esteira-comandos.txt") + " ")
            and entrou(e1) and entrou(e2) and no_head(p, "testes/a.test.sh") == "grep -q BO src/telas/inicio.js\n" and no_head(p, "esteira-comandos.txt") == novos
            and not any(l.startswith("RECUSOU") for l in todas_as_linhas_dos_relatos(p))), "\n".join((linha1, linha2, ultima(e1[1]), ultima(e2[1])))


def impressao_so_mostra_e_nada_entra(p: Path) -> tuple[bool, str]:
    """O `--impressao` termina em `MOSTROU` (nunca `ENTROU` nem `RECUSOU`), sai com 0, não põe nada no git, e o relato dele não tem linha de entrega
    (a conferência conta as entregas pelos relatos)."""
    escrever(p, "testes/a.test.sh", "grep -q BO src/telas/inicio.js\n")
    antes = git(p, "rev-parse", "HEAD")
    r = esteira(p, "shield", "--impressao", "testes/a.test.sh")
    linhas = todas_as_linhas_dos_relatos(p)
    return (r[0] == 0 and ultima(r[1]).startswith("MOSTROU") and git(p, "rev-parse", "HEAD") == antes and not git(p, "diff", "--cached", "--name-only")
            and bool(linhas) and not any(l.startswith(("ENTROU", "RECUSOU")) for l in linhas) and any(l.startswith("MOSTROU") for l in linhas)
            and (p / "testes/a.test.sh").read_text(encoding="utf-8") == "grep -q BO src/telas/inicio.js\n"
            and not list((p / ".delta-11/esteira/rodando").glob("*"))), r[1]


def impressao_de_teste_igual_nao_pede_aval_e_a_diferenca_fica_em_rascunho(p: Path) -> tuple[bool, str]:
    """Um teste igual ao último commit diz `não pede aval` (sem linha de aval); o mudado grava a diferença em `.rascunho/aval-….diff`, e a linha diz onde."""
    escrever(p, "testes/a.test.sh", "grep -q BO src/telas/inicio.js\n")
    r = esteira(p, "shield", "--impressao", "testes/a.test.sh", "testes/b.test.sh")
    linhas = r[1].splitlines()
    mudado = next((l for l in linhas if l.startswith("Aval: testes/a.test.sh ")), "")
    diferenca = re.search(r"\(a diferença: (\.rascunho/aval-\S+\.diff)\)", mudado)
    texto = (p / diferenca[1]).read_text(encoding="utf-8") if diferenca and (p / diferenca[1]).is_file() else ""
    return (diferenca is not None and "-grep -q BOM src/telas/inicio.js" in texto and "+grep -q BO src/telas/inicio.js" in texto
            and "testes/b.test.sh: igual ao último commit, não pede aval" in linhas and not any(l.startswith("Aval: testes/b.test.sh") for l in linhas)
            and ultima(r[1]).startswith("MOSTROU")), r[1]


def impressao_de_nome_errado_ou_de_pasta_diz_o_que_houve(p: Path) -> tuple[bool, str]:
    """Um nome que não existe (na pasta nem no último commit) não é dado por "igual ao último commit" (um erro de digitação parecia estar tudo certo), e uma
    pasta não vira `Aval: <pasta> apagado`; sem nenhuma linha de aval, a última linha não diz que ela "está acima"."""
    r = esteira(p, "shield", "--impressao", "testes/nao-existe.test.sh", "testes")
    linhas = r[1].splitlines()
    return ("testes/nao-existe.test.sh não existe na pasta nem no último commit: confira o nome" in linhas
            and "testes é uma pasta: diga os arquivos de teste, um por um" in linhas and not any(l.startswith("Aval:") for l in linhas)
            and not any("igual ao último commit" in l for l in linhas) and not list((p / ".rascunho").glob("aval-*"))
            and ultima(r[1]) == "MOSTROU: nada entrou; nenhum destes arquivos pede aval"), r[1]


def padronizador_mexe_no_arquivo_bom_de_nome_parecido_com_o_recusado(p: Path) -> tuple[bool, str]:
    """O arquivo bom cujo nome é o começo do nome de um recusado (`inicio.js` e `inicio.js.bak`, que não existe) é padronizado: o pulo é pelo nome inteiro
    do recusado, não por um pedaço do texto da recusa."""
    com_comandos_novos(p, "padronizar: sh padronizar.sh\n", {"padronizar.sh": PADRONIZADOR_QUE_TIRA_ESPACOS})
    escrever(p, "src/telas/inicio.js", "BOM 2   \n")
    r = esteira(p, "front", "src/telas/inicio.js", "src/telas/inicio.js.bak")
    return recusou(r, "src/telas/inicio.js.bak não existe") and (p / "src/telas/inicio.js").read_bytes() == b"BOM 2\n", r[1]


def teste_que_estourou_o_tempo_ganha_uma_segunda_tentativa(p: Path) -> tuple[bool, str]:
    """O teste que falha só por tempo estourado roda mais uma vez: passou na segunda, a entrega segue com o alerta de teste instável; falhou de novo, recusa
    como sempre; e a falha que não é de tempo recusa na primeira, sem segunda tentativa."""
    conta = p.parent / (p.name + "-vezes")
    instavel = '[ -n "$PULSO_VEZES" ] && echo vez >> "$PULSO_VEZES"\n[ "$(wc -l < "$PULSO_VEZES" | tr -d " ")" -ge 2 ] && exit 0\necho "Test timeout of 30000ms exceeded."\nexit 1\n'
    com_comandos_novos(p, "", {"testes/rodar.sh": instavel})
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "front", "src/telas/inicio.js", PULSO_VEZES=str(conta))
    passou_na_segunda = entrou(r) and "ALERTA: teste instável" in r[1] and "rodo mais uma vez antes de recusar" in r[1] and conta.read_text().count("vez") == 2
    q = p.parent / (p.name + "-sempre")
    shutil.copytree(p, q, symlinks=True)
    com_comandos_novos(q, "", {"testes/rodar.sh": 'echo vez >> "$PULSO_VEZES"\necho "Error: Timed out 5000ms waiting for expect"\nexit 1\n'})
    escrever(q, "src/telas/inicio.js", "BOM 3\n")
    conta_q = q.parent / (q.name + "-vezes")
    r2 = esteira(q, "front", "src/telas/inicio.js", PULSO_VEZES=str(conta_q))
    falhou_as_duas = recusou(r2, "teste vermelho") and conta_q.read_text().count("vez") == 2 and "ALERTA: teste instável" not in r2[1]
    w = p.parent / (p.name + "-defeito")
    shutil.copytree(p, w, symlinks=True)
    com_comandos_novos(w, "", {"testes/rodar.sh": 'echo vez >> "$PULSO_VEZES"\necho "AssertionError: esperava 2, veio 3"\nexit 1\n'})
    escrever(w, "src/telas/inicio.js", "BOM 4\n")
    conta_w = w.parent / (w.name + "-vezes")
    r3 = esteira(w, "front", "src/telas/inicio.js", PULSO_VEZES=str(conta_w))
    defeito_recusa_na_primeira = recusou(r3, "teste vermelho") and conta_w.read_text().count("vez") == 1 and "rodo mais uma vez" not in r3[1]
    return passou_na_segunda and falhou_as_duas and defeito_recusa_na_primeira, "\n".join((r[1], r2[1], r3[1]))


def impressao_vale_com_o_padronizador(p: Path) -> tuple[bool, str]:
    """Com `padronizar:` configurado e o teste fora do padrão, a impressão mostrada é a do arquivo DEPOIS do padronizador, a mesma que a entrega confere: a
    linha copiada vale na entrega."""
    com_comandos_novos(p, "padronizar: sh padronizar.sh\n", {"padronizar.sh": PADRONIZADOR_QUE_TIRA_ESPACOS})
    escrever(p, "testes/a.test.sh", "grep -q BO src/telas/inicio.js   \n")
    m = esteira(p, "shield", "--impressao", "testes/a.test.sh")
    linha = next((l for l in m[1].splitlines() if l.startswith("Aval: ")), "")
    padronizado = "grep -q BO src/telas/inicio.js\n"
    impressao_certa = hashlib.sha256(padronizado.encode()).hexdigest()[:12]
    impressao_do_bruto = hashlib.sha256(b"grep -q BO src/telas/inicio.js   \n").hexdigest()[:12]
    escrever(p, ".delta-11/quadro/camada-3/linhas/revisor-1.md", "Situação: encerrado\n- " + linha + "\n")
    aprovar_amostra(p, {"testes/a.test.sh": padronizado})
    e = esteira(p, "shield", "testes/a.test.sh")
    return (linha.startswith(f"Aval: testes/a.test.sh {impressao_certa} ") and impressao_do_bruto not in linha and entrou(e)
            and no_head(p, "testes/a.test.sh") == padronizado), linha + "\n" + e[1]


def devolucao_com_dois_arquivos_barra_os_dois_e_a_baixa_fecha(p: Path) -> tuple[bool, str]:
    """`Devolver para correção: a, b` barra os dois arquivos (cada um entregue sozinho também); a baixa `Correção conferida: <linha> <versão> <arquivo> (texto
    depois do nome)` fecha só o arquivo que cita: só com as duas baixas a entrega entra."""
    a, b = "src/telas/inicio.js", "src/telas/velho.js"
    pasta = ".delta-11/quadro/camada-3/linhas/"
    escrever(p, a, "BOM corrigido\n")
    escrever(p, b, "velho corrigido\n")
    escrever(p, pasta + "inspetor-1.md", f"Devolver para correção: {a}, {b}\nAchado: os dois ignoram a escolha.\n")
    junto = esteira(p, "front", a, b)
    so_a = esteira(p, "front", a)
    so_b = esteira(p, "front", b)
    marca = re.search(r"Versão para conferir: ([0-9a-f]+/[0-9a-f]+)", ultima(junto[1]))
    if not marca or not (recusou(junto, "o Inspetor devolveu") and recusou(so_a, "o Inspetor devolveu") and recusou(so_b, "o Inspetor devolveu")):
        return False, ultima(junto[1]) + "\n" + ultima(so_a[1]) + "\n" + ultima(so_b[1])
    versao = marca[1]
    if not ("inicio.js (linha inspetor-1.md)" in ultima(junto[1]) and "velho.js (linha inspetor-1.md)" in ultima(junto[1])):
        return False, "a recusa não cita os dois arquivos: " + ultima(junto[1])
    escrever(p, pasta + "inspetor-2.md", f"Versão aprovada: {versao}\nCorreção conferida: inspetor-1.md {versao} {a} (era o achado 1)\n")
    metade = esteira(p, "front", a, b)
    escrever(p, pasta + "inspetor-2.md", f"Versão aprovada: {versao}\nCorreção conferida: inspetor-1.md {versao} {a} (era o achado 1)\n"
                                       f"Correção conferida: inspetor-1.md {versao} `{b}` (era o achado 2)\n")
    inteira = esteira(p, "front", a, b)
    return (recusou(metade, "o Inspetor devolveu") and "velho.js (linha inspetor-1.md)" in ultima(metade[1]) and "inicio.js (linha" not in ultima(metade[1])
            and entrou(inteira)), "\n".join(ultima(r[1]) for r in (junto, so_a, so_b, metade, inteira))


def devolucao_sem_acento_barra_igual(p: Path) -> tuple[bool, str]:
    """A grafia sem acento (`Devolver para correcao:`) barra igual, e a baixa sem acento (`Correcao conferida:`) a fecha."""
    arquivo = "src/telas/inicio.js"
    pasta = ".delta-11/quadro/camada-3/linhas/"
    escrever(p, arquivo, "BOM corrigido\n")
    escrever(p, pasta + "inspetor-1.md", f"Devolver para correcao: {arquivo}\n")
    r1 = esteira(p, "front", arquivo)
    marca = re.search(r"Versão para conferir: ([0-9a-f]+/[0-9a-f]+)", ultima(r1[1]))
    if not marca or not recusou(r1, "o Inspetor devolveu"):
        return False, ultima(r1[1])
    versao = marca[1]
    escrever(p, pasta + "inspetor-2.md", f"Versão aprovada: {versao}\nCorrecao conferida: inspetor-1.md {versao} {arquivo}\n")
    r2 = esteira(p, "front", arquivo)
    return entrou(r2) and no_head(p, arquivo) == "BOM corrigido\n", ultima(r1[1]) + "\n" + ultima(r2[1])


def fotos_em_subpastas_vao_para_a_pasta_das_fotos(p: Path) -> tuple[bool, str]:
    """O teste das telas grava `test-results/capturas/<tela>/computador.png`: a esteira guarda `<tela>-computador.png`; o que não é .png nem .json fica de fora, e ela diz."""
    com_comandos_novos(p, "capturas: sh capturas.sh\n", {"capturas.sh": CAPTURAS_DE_MENTIRA})
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    fotos = p / PASTA_DAS_FOTOS
    guardadas = sorted(a.name for a in fotos.glob("*")) if fotos.is_dir() else []
    return (entrou(r) and (fotos / "inicio-computador.png").read_bytes() == b"foto-inicio-computador"
            and (fotos / "encomenda-celular.png").read_bytes() == b"foto-encomenda-celular" and (fotos / "cliques-1.json").is_file()
            and guardadas == ["cliques-1.json", "encomenda-celular.png", "inicio-computador.png", "versao.txt"]
            and "deixei de fora o que não é .png nem .json: inicio-anotacao.txt" in r[1] and "3 arquivo(s) guardado(s)" in r[1]), r[1] + str(guardadas)


def dois_conferidores_de_tipos_rodam_os_dois(p: Path) -> tuple[bool, str]:
    """Duas linhas `conferir-tipos:` rodam as duas, uma depois da outra; a segunda falhando recusa com `o conferidor de tipos achou erro`."""
    com_comandos_novos(p, "conferir-tipos: sh tipos-a.sh\nconferir-tipos: sh tipos-b.sh\n",
                       {"tipos-a.sh": '[ -n "$PULSO_REGISTRO" ] && echo tipos-a >> "$PULSO_REGISTRO"\n',
                        "tipos-b.sh": '[ -n "$PULSO_REGISTRO" ] && echo tipos-b >> "$PULSO_REGISTRO"\n! grep -q TIPO_ERRADO src/telas/inicio.js\n'})
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r1 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro_de(p)))
    tipos = lambda: [x for x in o_que_rodou(p) if x.startswith("tipos-")]  # o registro também leva o instalou, o montou e o testou
    certo_1 = entrou(r1) and tipos() == ["tipos-a", "tipos-b"]
    escrever(p, "src/telas/inicio.js", "BOM TIPO_ERRADO\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM TIPO_ERRADO\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro_de(p)))
    return (certo_1 and recusou(r2, "o conferidor de tipos achou erro") and "conferir-tipos: sh tipos-b.sh" in ultima(r2[1])
            and tipos() == ["tipos-a", "tipos-b", "tipos-a", "tipos-b"] and no_head(p, "src/telas/inicio.js") == "BOM 2\n"), r1[1] + r2[1]


def atualizacao_do_motor_nao_derruba_a_aprovacao(p: Path) -> tuple[bool, str]:
    """Um commit que muda SÓ arquivos do motor (como o instalador grava numa atualização: o CLAUDE.md, o AGENTS.md, o que fica em `.claude/`) não derruba a aprovação
    do Inspetor: a mesma entrega entra sem novo pedido de revisão. A contraprova: um commit que também muda um arquivo do PRODUTO derruba."""
    com_produto = p.parent / "com-produto"
    shutil.copytree(p, com_produto, symlinks=True)
    motor = {"CLAUDE.md": "regras novas do motor\n", "AGENTS.md": "regras novas do motor\n", ".claude/agents/atlas.md": "agente novo\n"}
    escrever(p, "src/telas/inicio.js", "BOM 7\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 7\n"})
    commit_por_baixo(p, motor, "Delta-11: atualizado\n\nDelta-11: instalado")
    r1 = esteira(p, "front", "src/telas/inicio.js")
    escrever(com_produto, "src/telas/inicio.js", "BOM 7\n")
    aprovar_amostra(com_produto, {"src/telas/inicio.js": "BOM 7\n"})
    commit_por_baixo(com_produto, {**motor, "src/telas/outra.js": "de outro\n"}, "back: src/telas/outra.js")
    r2 = esteira(com_produto, "front", "src/telas/inicio.js")
    return (entrou(r1) and no_head(p, "src/telas/inicio.js") == "BOM 7\n" and recusou(r2, "falta a revisão do Inspetor")
            and no_head(com_produto, "src/telas/inicio.js") == "BOM\n"), ultima(r1[1]) + "\n" + ultima(r2[1])


def candidata_passa_pelo_padronizador(p: Path) -> tuple[bool, str]:
    """Na entrega com `--copia`, o padronizador roda sobre os arquivos da candidata (na cópia dela, nunca na pasta principal): o Inspetor vê a versão
    já padronizada, e é ela que entra."""
    com_comandos_novos(p, "padronizar: sh padronizar.sh\n", {"padronizar.sh": PADRONIZADOR_QUE_TIRA_ESPACOS})
    candidata(p, "c1", {"src/telas/inicio.js": "BOM da candidata   \n", ".delta-11/quadro/camada-3/linhas/front-1.md": "Situação: encerrado\n"})
    copia = p / ".claude/worktrees/c1"
    r1 = esteira(p, "front", "--copia", ".claude/worktrees/c1")
    padronizada = (copia / "src/telas/inicio.js").read_bytes() == b"BOM da candidata\n"
    principal_intacta = (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM\n"
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM da candidata\n"}, fonte=copia)
    r2 = esteira(p, "front", "--copia", ".claude/worktrees/c1")
    return (recusou(r1, "falta a revisão do Inspetor") and padronizada and principal_intacta and entrou(r2)
            and no_head(p, "src/telas/inicio.js") == "BOM da candidata\n"), r1[1] + r2[1]


CASOS.append(("12/12: uma recusa só com todos os problemas que não dependem um do outro, numerados (o que não existe e o de outro território; mais o teste afrouxado e o segredo); nada entra", uma_recusa_traz_todos_os_problemas))
CASOS.append(("12/12: com um problema só, a recusa continua no formato de antes (sem `problemas nesta entrega`)", um_problema_so_fica_no_formato_de_antes))
CASOS.append(("12/12: o arquivo do motor entregue com outro problema tem um motivo só (`é do motor`), sem o do território", arquivo_do_motor_tem_um_motivo_so))
CASOS.append(("12/12: com `padronizar:`, o padronizador não mexe no arquivo que a entrega recusou (byte a byte igual), e mexe nos outros", padronizador_nao_mexe_no_arquivo_que_a_entrega_recusou))
CASOS.append(("12/12: o teste que já passou nesta versão do código não roda de novo (recusada só pela revisão, entregue de novo): com `publicar:` ainda monta; sem `publicar:`, não", teste_que_ja_passou_nao_roda_de_novo))
CASOS.append(("12/12: mudou o código entre uma entrega e a outra: os testes rodam de novo", codigo_mudado_roda_os_testes_de_novo))
CASOS.append(("12/12: entrou só uma anotação em `.delta-11/` entre as duas entregas: os testes não rodam de novo", anotacao_do_time_nao_refaz_os_testes))
CASOS.append(("12/12: mudou o `.env` da pasta entre as duas entregas: os testes rodam de novo", env_mudado_roda_os_testes_de_novo))
CASOS.append(("12/12: sete versões do código passam pelo caminho real: ficam guardadas só as seis últimas, e a mais velha sai", so_as_seis_ultimas_versoes_ficam_guardadas))
CASOS.append(("12/12: com `capturas:`, a entrega que não rodou os testes de novo recebe de volta as fotos da rodada guardada e as guarda em .delta-11/esteira/capturas/", fotos_voltam_na_entrega_que_nao_rodou_os_testes))
CASOS.append(("12/12: `sh esteira <nome> --impressao <arquivo>` dá a linha `Aval:` pronta: copiada como está, a entrega do teste (linha do Revisor) e a dos comandos (linha do SHIELD) entram de primeira", linha_do_aval_pronta_antes_de_entregar))
CASOS.append(("12/12: o `--impressao` termina em MOSTROU, sai com 0, nada entra no git e o relato dele não tem linha ENTROU nem RECUSOU", impressao_so_mostra_e_nada_entra))
CASOS.append(("12/12: o `--impressao` de teste igual ao último commit diz `não pede aval`; o do mudado grava a diferença em .rascunho/aval-….diff", impressao_de_teste_igual_nao_pede_aval_e_a_diferenca_fica_em_rascunho))
CASOS.append(("12/12: com `padronizar:`, a impressão do `--impressao` é a do arquivo depois do padronizador, a mesma que a entrega confere: a linha copiada vale", impressao_vale_com_o_padronizador))
CASOS.append(("12/12: `Devolver para correção: a, b` barra os dois arquivos (juntos ou sozinhos); a baixa com texto depois do nome fecha só o arquivo que cita", devolucao_com_dois_arquivos_barra_os_dois_e_a_baixa_fecha))
CASOS.append(("12/12: a devolução e a baixa escritas sem acento (`correcao`) valem igual", devolucao_sem_acento_barra_igual))
CASOS.append(("12/12: as fotos em subpastas (`<tela>/computador.png`) vão para `<tela>-computador.png`; o que não é .png nem .json fica de fora, e a esteira diz", fotos_em_subpastas_vao_para_a_pasta_das_fotos))
CASOS.append(("12/12: duas linhas `conferir-tipos:` rodam as duas; a segunda falhando recusa com `o conferidor de tipos achou erro`", dois_conferidores_de_tipos_rodam_os_dois))
CASOS.append(("12/12: a atualização do motor (commit só com arquivos do motor) não derruba a aprovação do Inspetor; um commit que muda arquivo do produto derruba", atualizacao_do_motor_nao_derruba_a_aprovacao))
CASOS.append(("12/12: a candidata (`--copia`) passa pelo padronizador, na cópia dela: o Inspetor vê a versão padronizada, e é ela que entra", candidata_passa_pelo_padronizador))
CASOS.append(("12/12: o teste que falha só por tempo estourado roda mais uma vez: passou, entra com o alerta de teste instável; falhou de novo, recusa; defeito de verdade recusa na primeira", teste_que_estourou_o_tempo_ganha_uma_segunda_tentativa))
CASOS.append(("12/12: `--impressao` de um nome que não existe diz que não existe, e de uma pasta pede os arquivos; nenhuma linha de aval sai", impressao_de_nome_errado_ou_de_pasta_diz_o_que_houve))
CASOS.append(("12/12: o padronizador mexe no arquivo bom de nome parecido com o do recusado (o pulo é pelo nome inteiro)", padronizador_mexe_no_arquivo_bom_de_nome_parecido_com_o_recusado))


# ---------------------------------------------------------------- a issue #16 (17/12): a reabertura leva à revisão só a correção dela
def aprovar_conteudo(p: Path, conteudos: dict[str, str], quadro: str) -> None:
    """A aprovação do Inspetor para o último commit com estes conteúdos (que podem não ser os da pasta: a versão separada do trabalho parado)."""
    indice = p.parent / f"indice-aprova-{p.name}-{time.time_ns()}"
    env = {**AMBIENTE, "GIT_INDEX_FILE": str(indice)}
    g = lambda *a, entrada=None: subprocess.run(["git", "-C", str(p), *a], capture_output=True, text=True, env=env, input=entrada, encoding="utf-8", errors="replace").stdout.strip()
    base = g("rev-parse", "HEAD")
    g("read-tree", base)
    for arquivo, texto in conteudos.items():
        g("update-index", "--add", "--cacheinfo", f"100644,{g('hash-object', '-w', '--stdin', entrada=texto)},{arquivo}")
    arvore = g("write-tree")
    indice.unlink(missing_ok=True)
    escrever(p, f".delta-11/quadro/{quadro}/linhas/inspetor-90.md", f"Versão aprovada: {base}/{arvore}\n")


def com_trabalho_parado(p: Path, parado: dict[str, str | None], pedidos: dict[str, list[str]] | None = None) -> None:
    """A Camada 3 com trabalho sem entregar (`parado`); a Camada 1 reabre, e a foto que a trava tira nesse momento fica em .delta-11/esteira/pendente/."""
    for arquivo, texto in parado.items():
        if texto is None:
            (p / arquivo).unlink()
        else:
            escrever(p, arquivo, texto)
    foto = p / ".delta-11/esteira/pendente/camada-1-r1"
    lista = {}
    for arquivo, texto in parado.items():
        lista[arquivo] = "ausente" if texto is None else "arquivo"
        if texto is not None:
            escrever(foto / "arquivos", arquivo, texto)
    escrever(foto, "foto.json", json.dumps({"head": git(p, "rev-parse", "HEAD"), "arquivos": lista, **({"pedidos": pedidos} if pedidos else {})}))
    escrever(p, ".delta-11/quadro/camada-1-r1/abertura.md", "# Abertura da reaberta\n")
    escrever(p, ".delta-11/quadro/camada-1-r1/quadro.md", "# Quadro\n\nSituação: aberto\n")


TELA_DE_CINCO = "BOM\nlinha 2\nlinha 3\nlinha 4\nlinha 5\nlinha 6\nlinha 7\nlinha 8\n"


def reabertura_leva_so_a_correcao(p: Path) -> tuple[bool, str]:
    commit_por_baixo(p, {"src/telas/inicio.js": TELA_DE_CINCO}, "a tela maior\n\nEsteira: entrou")
    git(p, "checkout", "-q", "--", "src/telas/inicio.js")
    com_trabalho_parado(p, {"src/telas/inicio.js": TELA_DE_CINCO.replace("linha 2", "linha 2 PARADA"), "src/telas/velho.js": None})
    com_as_duas = TELA_DE_CINCO.replace("linha 2", "linha 2 PARADA").replace("linha 7", "linha 7 CORRIGIDA")
    escrever(p, "src/telas/inicio.js", com_as_duas)
    so_a_correcao = TELA_DE_CINCO.replace("linha 7", "linha 7 CORRIGIDA")
    aprovar_conteudo(p, {"src/telas/inicio.js": so_a_correcao}, "camada-1-r1")
    r = esteira(p, "front", "src/telas/inicio.js")
    certo = (entrou(r) and no_head(p, "src/telas/inicio.js") == so_a_correcao and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == com_as_duas
             and no_head(p, "src/telas/velho.js") == "velho\n" and not (p / "src/telas/velho.js").exists() and "separou da correção" in r[1])
    return certo, r[1]


def reabertura_na_mesma_parte_do_parado_recusa(p: Path) -> tuple[bool, str]:
    commit_por_baixo(p, {"src/telas/inicio.js": TELA_DE_CINCO}, "a tela maior\n\nEsteira: entrou")
    git(p, "checkout", "-q", "--", "src/telas/inicio.js")
    com_trabalho_parado(p, {"src/telas/inicio.js": TELA_DE_CINCO.replace("linha 4", "linha 4 PARADA")})
    com_as_duas = TELA_DE_CINCO.replace("linha 4", "linha 4 PARADA e CORRIGIDA")
    escrever(p, "src/telas/inicio.js", com_as_duas)
    antes = git(p, "rev-parse", "HEAD")
    aprovar_conteudo(p, {"src/telas/inicio.js": TELA_DE_CINCO.replace("linha 4", "linha 4 CORRIGIDA")}, "camada-1-r1")
    r = esteira(p, "front", "src/telas/inicio.js")
    certo = (recusou(r, "choque: a correção da reabertura muda a mesma parte que o trabalho parado") and git(p, "rev-parse", "HEAD") == antes
             and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == com_as_duas
             and (p / ".delta-11/esteira/pendente/camada-1-r1/arquivos/src/telas/inicio.js").read_text(encoding="utf-8") == TELA_DE_CINCO.replace("linha 4", "linha 4 PARADA"))
    return certo, r[1]


def arquivo_so_com_o_parado_nao_entra_pela_reabertura(p: Path) -> tuple[bool, str]:
    com_trabalho_parado(p, {"src/telas/inicio.js": "BOM parado\n"})
    antes = git(p, "rev-parse", "HEAD")
    aprovar_conteudo(p, {"src/telas/inicio.js": "BOM\n"}, "camada-1-r1")
    r = esteira(p, "front", "src/telas/inicio.js")
    certo = (recusou(r, "só tem o trabalho parado") and git(p, "rev-parse", "HEAD") == antes
             and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM parado\n")
    return certo, r[1]


def pedido_de_antes_da_reabertura_entra_inteiro(p: Path) -> tuple[bool, str]:
    """A pista expressa (19/12): o pedido pequeno já trabalhava quando a reabertura nasceu, e a foto pegou o que ele ainda não tinha
    entregado. Isso é do pedido, não da camada parada: entra inteiro, e o arquivo sai da foto (a próxima entrega da reaberta nele não
    junta o pedido pela metade com o pedido inteiro)."""
    escrever(p, ".delta-11/quadro/pedido-chave/abertura.md", "# Pedido do dono\n")
    escrever(p, ".delta-11/quadro/pedido-chave/quadro.md", "# Quadro\n\nSituação: aberto\n")
    escrever(p, ".delta-11/quadro/pedido-chave/linhas/front-1.md", "Situação: trabalhando\n")
    com_trabalho_parado(p, {"src/telas/inicio.js": "BOM com a chave\n"}, pedidos={"pedido-chave": ["front"]})
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM com a chave\n"}, quadro="pedido-chave")
    r = esteira(p, "front", "src/telas/inicio.js")
    foto = json.loads((p / ".delta-11/esteira/pendente/camada-1-r1/foto.json").read_text(encoding="utf-8"))
    certo = entrou(r) and no_head(p, "src/telas/inicio.js") == "BOM com a chave\n" and "src/telas/inicio.js" not in foto["arquivos"]
    return certo, r[1]


def pedido_de_antes_com_o_mesmo_papel_na_reaberta_vale_a_foto(p: Path) -> tuple[bool, str]:
    """O mesmo papel trabalha no pedido e na reaberta: a esteira não sabe de qual é a entrega, e vale a foto (protege a reabertura)."""
    escrever(p, ".delta-11/quadro/pedido-chave/abertura.md", "# Pedido do dono\n")
    escrever(p, ".delta-11/quadro/pedido-chave/quadro.md", "# Quadro\n\nSituação: aberto\n")
    escrever(p, ".delta-11/quadro/pedido-chave/linhas/front-1.md", "Situação: trabalhando\n")
    com_trabalho_parado(p, {"src/telas/inicio.js": "BOM com a chave\n"}, pedidos={"pedido-chave": ["front"]})
    escrever(p, ".delta-11/quadro/camada-1-r1/linhas/front-2.md", "Situação: trabalhando\n")
    antes = git(p, "rev-parse", "HEAD")
    aprovar_conteudo(p, {"src/telas/inicio.js": "BOM\n"}, "camada-1-r1")
    r = esteira(p, "front", "src/telas/inicio.js")
    return recusou(r, "só tem o trabalho parado") and git(p, "rev-parse", "HEAD") == antes, r[1]


def depois_de_selar_a_reabertura_o_parado_entra(p: Path) -> tuple[bool, str]:
    """Selada a reabertura, a foto não vale mais: o trabalho parado volta a ser o da Camada 3 e entra como sempre."""
    com_trabalho_parado(p, {"src/telas/inicio.js": "BOM parado\n"})
    escrever(p, ".delta-11/quadro/camada-1-r1/quadro.md", "# Quadro\n\nSituação: selado\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM parado\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    return entrou(r) and no_head(p, "src/telas/inicio.js") == "BOM parado\n", r[1]


def candidata_volta_sem_apagar_o_que_a_pasta_tinha(p: Path) -> tuple[bool, str]:
    commit_por_baixo(p, {"src/telas/inicio.js": TELA_DE_CINCO}, "a tela maior\n\nEsteira: entrou")
    git(p, "checkout", "-q", "--", "src/telas/inicio.js")
    da_copia = TELA_DE_CINCO.replace("linha 7", "linha 7 DA CÓPIA")
    candidata(p, "c1", {"src/telas/inicio.js": da_copia, ".delta-11/quadro/camada-3/linhas/front-1.md": "Situação: encerrado\n"})
    escrever(p, "src/telas/inicio.js", TELA_DE_CINCO.replace("linha 2", "linha 2 SEM ENTREGAR"))
    aprovar_amostra(p, {"src/telas/inicio.js": da_copia}, fonte=p / ".claude/worktrees/c1")
    r = esteira(p, "front", "--copia", ".claude/worktrees/c1")
    juntas = TELA_DE_CINCO.replace("linha 2", "linha 2 SEM ENTREGAR").replace("linha 7", "linha 7 DA CÓPIA")
    certo = (entrou(r) and no_head(p, "src/telas/inicio.js") == da_copia and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == juntas
             and "a pasta principal guardou o que tinha sem entregar" in r[1])
    return certo, r[1]


def candidata_na_mesma_parte_da_pasta_recusa_e_nada_muda(p: Path) -> tuple[bool, str]:
    commit_por_baixo(p, {"src/telas/inicio.js": TELA_DE_CINCO}, "a tela maior\n\nEsteira: entrou")
    git(p, "checkout", "-q", "--", "src/telas/inicio.js")
    da_copia = TELA_DE_CINCO.replace("linha 3", "linha 3 DA CÓPIA")
    candidata(p, "c1", {"src/telas/inicio.js": da_copia, ".delta-11/quadro/camada-3/linhas/front-1.md": "Situação: encerrado\n"})
    na_pasta = TELA_DE_CINCO.replace("linha 3", "linha 3 SEM ENTREGAR")
    escrever(p, "src/telas/inicio.js", na_pasta)
    antes = git(p, "rev-parse", "HEAD")
    aprovar_amostra(p, {"src/telas/inicio.js": da_copia}, fonte=p / ".claude/worktrees/c1")
    r = esteira(p, "front", "--copia", ".claude/worktrees/c1")
    certo = (recusou(r, "choque: a pasta principal tem mudança sem entregar") and git(p, "rev-parse", "HEAD") == antes
             and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == na_pasta
             and (p / ".claude/worktrees/c1/src/telas/inicio.js").read_text(encoding="utf-8") == da_copia)
    return certo, r[1]


CASOS.append(("a issue #16: na reabertura, só a correção vai à revisão e entra; o trabalho parado (no mesmo arquivo e o apagado) fica na pasta", reabertura_leva_so_a_correcao))
CASOS.append(("a issue #16: a correção na mesma parte do trabalho parado: choque, nada entra, a pasta e a foto ficam como estavam", reabertura_na_mesma_parte_do_parado_recusa))
CASOS.append(("a issue #16: o arquivo só com o trabalho parado não entra pela reabertura, e fica na pasta", arquivo_so_com_o_parado_nao_entra_pela_reabertura))
CASOS.append(("a issue #16: selada a reabertura, o trabalho parado entra como sempre", depois_de_selar_a_reabertura_o_parado_entra))
CASOS.append(("a pista expressa: o pedido que já trabalhava quando a reabertura nasceu entra inteiro, e sai da foto", pedido_de_antes_da_reabertura_entra_inteiro))
CASOS.append(("a pista expressa: com o mesmo papel no pedido e na reaberta, vale a foto", pedido_de_antes_com_o_mesmo_papel_na_reaberta_vale_a_foto))
CASOS.append(("a issue #16: a candidata volta à pasta principal juntando, sem apagar o que a pasta tinha sem entregar", candidata_volta_sem_apagar_o_que_a_pasta_tinha))
CASOS.append(("a issue #16: a candidata e a pasta mudam a mesma parte: choque antes do commit, e a pasta e a cópia ficam como estavam", candidata_na_mesma_parte_da_pasta_recusa_e_nada_muda))


def relatos(p: Path) -> list[str]:
    pasta = p / ".delta-11/esteira"
    return sorted(a.name for a in pasta.rglob("*") if a.is_file()) if pasta.is_dir() else []


def mesa_por_territorio(p: Path) -> tuple[bool, str]:
    """`sh esteira cronos --na-mesa` (issue #22): o trabalho parado na mesa, por território; o sem território à parte; o do motor não se entrega;
    a entrega pela raiz vem pronta (o nome com espaço entre aspas no comando e entre crases no `Entrego junto:`). Só mostra: nada muda."""
    antes, guardados = git(p, "rev-parse", "HEAD"), relatos(p)
    escrever(p, "src/telas/Tela Inicial.js", "tela\n")
    escrever(p, "src/telas/outra.js", "outra\n")
    escrever(p, "banco/x.sql", "select 4;\n")
    escrever(p, "ensaio/teste-rapido.js", "ensaio\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/front-1.md", "Situação: trabalhando\n")
    r = esteira(p, "cronos", "--na-mesa")
    s = r[1]
    certo = (r[0] == 0 and ultima(s) == "MOSTROU: nada entrou; 3 arquivo(s) esperando a entrega"
             and "- front: src/telas/Tela Inicial.js, src/telas/outra.js" in s and "- vault: banco/x.sql" in s
             and "Sem território" in s and "ensaio/teste-rapido.js" in s and "Mudado no motor" in s
             and "Entrego junto: `src/telas/Tela Inicial.js` src/telas/outra.js" in s and "Entrego junto: banco/x.sql" in s
             and '- sh esteira front,vault "src/telas/Tela Inicial.js" src/telas/outra.js banco/x.sql' in s
             and git(p, "rev-parse", "HEAD") == antes and relatos(p) == guardados and (p / "banco/x.sql").is_file())
    return certo, s


def mesa_limpa(p: Path) -> tuple[bool, str]:
    """Sem nada parado: o `--na-mesa` diz que não há o que entregar, e o aviso de abertura (`--contar-na-mesa`) fica calado."""
    r = esteira(p, "cronos", "--na-mesa")
    contado = esteira(p, "--contar-na-mesa")
    return (r[0] == 0 and "Nada parado na mesa" in r[1] and ultima(r[1]) == "MOSTROU: nada entrou; nada a entregar agora"
            and contado == (0, "")), r[1] + contado[1]


def mesa_com_reabertura(p: Path) -> tuple[bool, str]:
    """O trabalho da foto de uma reabertura aberta fica à parte (não entra agora) e fora do comando; com um território só, sem `Entrego junto:`;
    o aviso de abertura conta só o que se entrega agora, e o arquivo apagado aparece como apagado."""
    com_trabalho_parado(p, {"src/telas/inicio.js": "parado\n"})
    escrever(p, "banco/x.sql", "select 5;\n")
    apagado = next(a for a in git(p, "ls-files").splitlines() if a.startswith("testes/"))
    (p / apagado).unlink()
    r = esteira(p, "cronos", "--na-mesa")
    s = r[1]
    contado = esteira(p, "--contar-na-mesa")
    certo = (r[0] == 0 and "Parado pela reabertura camada-1-r1" in s and "src/telas/inicio.js" in s.split("Parado pela reabertura")[1]
             and "- sh esteira shield,vault %s banco/x.sql" % apagado in s and "%s (apagado)" % apagado in s
             and "Entrego junto" in s and "src/telas/inicio.js" not in s.split("- sh esteira")[1]
             and contado[0] == 0 and "Há 2 arquivo(s) do produto" in contado[1] and "sh esteira cronos --na-mesa" in contado[1])
    return certo, s + contado[1]


def aviso_de_abertura_conta_a_mesa(p: Path) -> tuple[bool, str]:
    """O aviso de abertura (situacao.py), sem nenhum CRONOS trabalhando: com a mesa limpa, calado; com um arquivo do produto parado, conta-o e
    manda o CRONOS rodar o `--na-mesa` antes de qualquer brief novo."""
    ganchos = p / ".claude/hooks/delta-11"
    for arquivo in ("situacao.py", "registro_de_cronos.py", "motor.py", "carimbo.py", "impressao_digital.py"):
        shutil.copy2(MOTOR / "ganchos" / arquivo, ganchos / arquivo)
    shutil.copytree(MOTOR / "ganchos" / "motores", ganchos / "motores", ignore=shutil.ignore_patterns("__pycache__"))

    def abertura() -> str:
        return subprocess.run([sys.executable, "-I", "-B", str(ganchos / "situacao.py"), "claude-code"], input=json.dumps({"source": "startup", "session_id": "nova"}), capture_output=True,
                              text=True, env={**AMBIENTE, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout
    limpa = abertura()
    escrever(p, "banco/x.sql", "select 6;\n")
    parada = abertura()
    # Uma esteira antiga que escreve fora do UTF-8 (no Windows, a página de código dele: a v7.1.19 reprovou ali na rodada 1, 22/12): o aviso não cai.
    esteira = ganchos / "esteira.py"
    antes = esteira.read_bytes() if esteira.is_file() else None
    esteira.write_text("import sys\nsys.stdout.buffer.write(b'- programa de uma vers\\xe3o anterior\\n')\n", encoding="utf-8")
    try:
        torta = abertura()
    finally:
        if antes is None:
            esteira.unlink()
        else:
            esteira.write_bytes(antes)
    certo = ("sem entrar pela esteira" not in limpa
             and "- Há 1 arquivo(s) do produto mudados na pasta principal sem entrar pela esteira, e nenhum CRONOS trabalhando" in parada
             and "`sh esteira cronos --na-mesa`" in parada and "Hora agora:" in torta)
    return certo, limpa[-300:] + parada[-500:] + torta[-300:]


CASOS.append(("`sh esteira cronos --na-mesa` mostra o trabalho parado na mesa por território, o sem território e o do motor à parte, e a entrega pela raiz pronta; nada muda", mesa_por_territorio))
CASOS.append(("`--na-mesa` sem nada parado: \"nada a entregar agora\"; o aviso de abertura (`--contar-na-mesa`) fica calado", mesa_limpa))
CASOS.append(("`--na-mesa` deixa à parte o trabalho da foto de uma reabertura aberta e diz o apagado; o aviso de abertura conta o que se entrega agora", mesa_com_reabertura))
CASOS.append(("O aviso de abertura, sem CRONOS trabalhando, conta o trabalho parado na mesa e manda rodar o `--na-mesa`; com a mesa limpa, fica calado; uma esteira que escreve fora do UTF-8 não derruba o aviso", aviso_de_abertura_conta_a_mesa))


def biblioteca_que_nao_deu_para_baixar(p: Path) -> tuple[bool, str]:
    """O armazém das bibliotecas (23/12): a biblioteca chega por demanda. Se ela não está guardada no computador (nunca veio, ou o dono a apagou)
    e a internet não responde, a recusa diz isso em palavras claras, com o nome dela; e quando o pnpm não existe, diz quem o instala."""
    com_comandos_novos(p, "", {"instalar.sh": 'echo " ERR_PNPM_META_FETCH_FAIL  GET https://registry.npmjs.org/is-odd: request to https://registry.npmjs.org/is-odd failed, '
                                           'reason: getaddrinfo ENOTFOUND registry.npmjs.org"\necho "o resumo do programa, que não diz nada a quem não programa"\nexit 1\n'})
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    antes = git(p, "rev-parse", "HEAD")
    sem_internet = esteira(p, "front", "src/telas/inicio.js")
    nada_entrou = git(p, "rev-parse", "HEAD") == antes
    com_comandos_novos(p, "", {"instalar.sh": "exit 127\n"})  # um roteiro que falha com 127 não é a falta do pnpm: o comando do produto não chama o pnpm
    outro_programa = esteira(p, "front", "src/telas/inicio.js")
    certo = (recusou(sem_internet, "a instalação das dependências falhou: a biblioteca `is-odd` não está guardada neste computador e não deu para baixar")
             and recusou(sem_internet, "Nada entrou e nada se perdeu. Entregue de novo") and nada_entrou
             and recusou(outro_programa, "a instalação das dependências falhou") and "o pnpm (o programa" not in ultima(outro_programa[1])
             and no_head(p, "src/telas/inicio.js") != "BOM 2\n")
    return certo, sem_internet[1] + "\n" + outro_programa[1]


def entrega_durante_a_atualizacao_do_computador(p: Path) -> tuple[bool, str]:
    """A atualização do computador inteiro pedida a um ATLAS troca o motor de cada projeto e grava no git dele. Enquanto ela roda e ainda não
    passou por este projeto, a entrega espera; passou por ele, terminou ou foi interrompida, a entrega volta a entrar."""
    ganchos = p / ".claude/hooks/delta-11"
    ganchos.mkdir(parents=True, exist_ok=True)
    shutil.copy2(MOTOR / "ganchos" / "carimbo.py", ganchos / "carimbo.py")
    casa = p.parent / f"{p.name}-casa"
    (casa / ".delta-11").mkdir(parents=True)
    (casa / ".pulso-de-mentira").write_text("", encoding="utf-8")
    com_casa = {"DELTA11_PULSO_CASA": str(casa)}
    marca = p / ".delta-11/motor/VERSAO"
    escrever(p, ".delta-11/motor/VERSAO", json.dumps({"motor": "claude-code"}) + "\n")
    estado = casa / ".delta-11" / "ultima-atualizacao-pelo-atlas.json"
    agora = time.time()
    os.utime(marca, (agora - 7200, agora - 7200))  # o projeto está na versão de antes: a atualização ainda vem
    estado.write_text(json.dumps({"comecou": agora - 600, "produto": "outro projeto", "terminou": None, "codigo": None}), encoding="utf-8")
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    antes = git(p, "rev-parse", "HEAD")
    rodando = esteira(p, "front", "src/telas/inicio.js", **com_casa)
    esperou = (recusou(rodando, "a atualização do Delta-11 está rodando neste computador e ainda não passou por este projeto")
               and recusou(rodando, "Nada entrou e nada se perdeu") and recusou(rodando, "atualizar --andamento") and git(p, "rev-parse", "HEAD") == antes
               and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM 2\n")
    os.utime(estado, (agora - 3600, agora - 3600))  # calada há mais de 2 minutos: foi interrompida, e não segura ninguém
    interrompida = esteira(p, "front", "src/telas/inicio.js", **com_casa)
    escrever(p, "src/telas/inicio.js", "BOM 3\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 3\n"})
    os.utime(estado, None)
    os.utime(marca, None)  # a atualização já passou por este projeto: ele entrega mesmo com ela rodando nos outros
    ja_passou = esteira(p, "front", "src/telas/inicio.js", **com_casa)
    certo = esperou and interrompida[0] == 0 and ja_passou[0] == 0 and no_head(p, "src/telas/inicio.js") == "BOM 3\n"
    return certo, "\n".join(ultima(feito[1]) for feito in (rodando, interrompida, ja_passou))


CASOS.append(("A atualização do computador inteiro que ainda vai passar por este projeto: a entrega espera, com a frase que diz por quê, e nada se "
              "perde; interrompida, ou depois de passar por ele, a entrega volta a entrar", entrega_durante_a_atualizacao_do_computador))


def biblioteca_que_roda_programa_sem_autorizacao(p: Path) -> tuple[bool, str]:
    """O pnpm só roda o programa de instalação de uma biblioteca que o produto autorizou pelo nome, e para com erro quando há uma sem
    autorização (provado no pnpm 11 em 23/12). A recusa diz quais são, que nada se perdeu e o comando que autoriza pelo nome."""
    com_comandos_novos(p, "", {"instalar.sh": 'echo "dependencies:"\necho "+ esbuild 0.25.0"\necho ""\n'
                                           'echo "[ERR_PNPM_IGNORED_BUILDS] Ignored build scripts: better-sqlite3@11.8.1, @prisma/client@6.1.0, esbuild@0.25.0, \\$(rm -rf x)@1"\n'
                                           'echo ""\necho "Run \\"pnpm approve-builds\\" to pick which dependencies should be allowed to run scripts."\nexit 1\n'})
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    antes = git(p, "rev-parse", "HEAD")
    feito = esteira(p, "front", "src/telas/inicio.js")
    certo = (recusou(feito, "a instalação das dependências falhou: `better-sqlite3` e `@prisma/client` e `esbuild` precisam rodar um programa próprio")
             and recusou(feito, "`pnpm approve-builds better-sqlite3 @prisma/client esbuild`") and recusou(feito, "Nada entrou e nada se perdeu")
             and "rm -rf" not in ultima(feito[1]) and git(p, "rev-parse", "HEAD") == antes)
    return certo, feito[1]


CASOS.append(("A biblioteca que precisa rodar um programa próprio ao ser instalada e ainda não foi autorizada: a recusa diz o nome de cada uma, que nada se "
              "perdeu e o comando que autoriza pelo nome; texto que não é nome de biblioteca não entra no comando", biblioteca_que_roda_programa_sem_autorizacao))

CASOS.append(("A biblioteca que não está guardada no computador e não deu para baixar (sem internet): a recusa diz o nome dela, que nada se perdeu e que é só entregar "
              "de novo; uma falha qualquer da instalação não vira frase sobre o pnpm", biblioteca_que_nao_deu_para_baixar))


# ---------------------------------------------------------------- as cópias com dono (23/12): teto, prazo, guardar que não cala, retomar
QUADRO_DA_3 = ".delta-11/quadro/camada-3/quadro.md"
GUARDADOS = "refs/heads/guardado"


def ramos_guardados(p: Path) -> list[str]:
    return git(p, "for-each-ref", "--format=%(refname:short)", GUARDADOS).split()


def selar_a_3(p: Path) -> None:
    escrever(p, QUADRO_DA_3, "# Quadro\n\nSituação: selado\n")


def reabrir_a_3(p: Path) -> None:
    escrever(p, QUADRO_DA_3, "# Quadro\n\nSituação: aberto\n")


def a_escolha_fecha_a_rodada_inteira(p: Path) -> tuple[bool, str]:
    """Com a Camada 3 aberta, a entrega da candidata escolhida fecha a rodada: as outras cópias saem mesmo sem serem listadas (a da esteira
    e a do Claude Code), as linhas delas ficam em candidatas/, e não sobra ramo nem sinal. Era assim que as cópias se acumulavam."""
    for n in ("r1", "r2"):
        nova_copia(p, n)
    candidata(p, "r3", {"src/telas/inicio.js": "BOM da terceira\n", ".delta-11/quadro/camada-3/linhas/front-3.md": "Situação: encerrado\n"})
    for n, texto in (("r1", "BOM da escolhida\n"), ("r2", "BOM da segunda\n")):
        escrever(p / COPIAS / n, "src/telas/inicio.js", texto)
        escrever(p / COPIAS / n, f".delta-11/quadro/camada-3/linhas/front-{n[1]}.md", "Situação: encerrado\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM da escolhida\n"}, fonte=p / COPIAS / "r1")
    r = esteira(p, "front", "--copia", ".claude/worktrees/r1")
    pasta = p / ".delta-11/quadro/camada-3/candidatas"
    certo = (entrou(r) and no_head(p, "src/telas/inicio.js") == "BOM da escolhida\n" and not any((p / COPIAS / n).exists() for n in ("r1", "r2", "r3"))
             and all((pasta / f"r{n}-front-{n}.md").is_file() for n in "123") and ramos_das_copias(p) == [] and sinais_das_copias(p) == []
             and git(p, "worktree", "list").count("\n") == 0 and "r2" in r[1] and "r3" in r[1])
    return certo, r[1]


def o_teto_de_copias(p: Path) -> tuple[bool, str]:
    """O teto de cópias de candidata abertas (`coracao_candidatas_max`): no teto, o pedido de mais uma RECUSOU, diz quais estão abertas e nada nasce."""
    for n in ("t1", "t2"):
        nova_copia(p, n, DELTA11_TETO_DE_COPIAS="2")
    r = nova_copia(p, "t3", DELTA11_TETO_DE_COPIAS="2")
    cabe = nova_copia(p, "t3", DELTA11_TETO_DE_COPIAS="3")
    certo = (recusou(r, "o teto é 2") and "t1" in ultima(r[1]) and "t2" in ultima(r[1]) and cabe[0] == 0 and (p / COPIAS / "t3").is_dir()
             and sinais_das_copias(p) == ["t1.json", "t2.json", "t3.json"])
    return certo, r[1] + " | " + cabe[1]


def a_contagem_das_copias(p: Path) -> tuple[bool, str]:
    """A limpeza das cópias conta: com a Camada 3 aberta, quantas há e o teto; acima do teto, manda o CRONOS fechar a rodada; fora da Camada 3, diz que cópia não é para ali."""
    nova_copia(p, "n1")
    candidata(p, "n2", {"src/telas/inicio.js": "BOM da outra\n"})
    aberta = esteira(p, "--varrer-copias")
    passou = esteira(p, "--varrer-copias", DELTA11_TETO_DE_COPIAS="1")
    selar_a_3(p)
    escrever(p / COPIAS / "n1", "src/telas/inicio.js", "BOM mexido há pouco\n")
    fora = esteira(p, "--varrer-copias")
    certo = ("- Cópias de candidata abertas: 2 de no máximo 7" in aberta[1] and "Passou do teto" not in aberta[1]
             and "- Cópias de candidata abertas: 2 de no máximo 1" in passou[1] and "Passou do teto" in passou[1]
             and "cópia(s) de candidata fora da Camada 3" in fora[1] and all((p / COPIAS / n).is_dir() for n in ("n1", "n2")))
    return certo, aberta[1] + " | " + passou[1] + " | " + fora[1]


def o_prazo_com_a_camada_3_aberta(p: Path) -> tuple[bool, str]:
    """Com a Camada 3 aberta, a cópia parada há um dia fica (as candidatas estão trabalhando); passado o prazo da primeira versão
    (`primeira_versao_max`), o trabalho dela vai para o ramo `guardado/<nome>` e a pasta sai, e a sem trabalho sai. Antes, com a Camada 3 aberta, nada saía nunca."""
    nova_copia(p, "p1")
    escrever(p / COPIAS / "p1", "src/telas/nova.js", "trabalho da esteira\n")
    candidata(p, "p2", {"src/telas/outra.js": "trabalho do claude\n"})
    nova_copia(p, "p3")
    for nome in ("p1", "p2", "p3"):
        envelhecer(p / COPIAS / nome)
    um_dia = esteira(p, "--varrer-copias")
    ficaram = all((p / COPIAS / n).is_dir() for n in ("p1", "p2", "p3")) and ramos_guardados(p) == []
    r = esteira(p, "--varrer-copias", DELTA11_PRAZO_DAS_COPIAS_HORAS="1")
    certo = (ficaram and r[0] == 0 and not any((p / COPIAS / n).exists() for n in ("p1", "p2", "p3")) and ramos_guardados(p) == ["guardado/p1", "guardado/p2"]
             and git(p, "show", "guardado/p1:src/telas/nova.js") == "trabalho da esteira" and git(p, "show", "guardado/p2:src/telas/outra.js") == "trabalho do claude"
             and ramos_das_copias(p) == [] and sinais_das_copias(p) == [] and ".claude/worktrees" not in git(p, "worktree", "list")
             and "ficou no ramo guardado/p1" in r[1] and "ficou no ramo guardado/p2" in r[1]
             and "Há trabalho guardado e não entregue no ramo guardado/p1" in r[1] and "--retomar guardado/p1" in r[1])
    return certo, um_dia[1] + " | " + r[1]


def o_guardar_nao_cala(p: Path) -> tuple[bool, str]:
    """O guardar não depende dos ganchos nem da assinatura do dono (um gancho que reprova e uma assinatura obrigatória que falha não prendem
    a pasta) e, quando falha de verdade (o git da cópia travado), a pasta fica com tudo dentro e a limpeza diz o motivo."""
    for n in ("g1", "g2"):
        nova_copia(p, n)
        escrever(p / COPIAS / n, "src/telas/nova.js", f"trabalho de {n}\n")
        envelhecer(p / COPIAS / n)
    selar_a_3(p)
    ganchos = p / ".git" / "ganchos-do-dono"
    escrever(ganchos, "pre-commit", "#!/bin/sh\necho 'o gancho do dono reprova'\nexit 1\n")
    (ganchos / "pre-commit").chmod(0o755)
    for chave, valor in (("core.hooksPath", str(ganchos)), ("commit.gpgsign", "true"), ("gpg.program", "false")):
        git(p, "config", chave, valor)
    travado = p / ".git" / "worktrees" / "g2" / "index.lock"
    travado.write_text("", encoding="utf-8")
    r = esteira(p, "--varrer-copias")
    travado.unlink()
    certo = (not (p / COPIAS / "g1").exists() and git(p, "show", "guardado/g1:src/telas/nova.js") == "trabalho de g1" and "ficou no ramo guardado/g1" in r[1]
             and (p / COPIAS / "g2" / "src/telas/nova.js").read_text(encoding="utf-8") == "trabalho de g2\n" and git(p, "show", "guardado/g2:src/telas/nova.js") == ""
             and "- A cópia .claude/worktrees/g2 está parada e não consegui" in r[1] and "a pasta ficou, com tudo dentro" in r[1] and "index.lock" in r[1] and "g2.json" in sinais_das_copias(p))
    depois = esteira(p, "--varrer-copias")  # destravado, a próxima limpeza guarda
    certo = certo and not (p / COPIAS / "g2").exists() and git(p, "show", "guardado/g2:src/telas/nova.js") == "trabalho de g2"
    return certo, r[1] + " | " + depois[1]


def o_guardar_nao_grava_segredo(p: Path) -> tuple[bool, str]:
    """O trabalho solto com arquivo de segredo, com segredo no conteúdo ou com biblioteca baixada não vira commit: nada é gravado, a pasta fica e a limpeza diz o que impede."""
    for n, arquivo, texto in (("s1", "credentials.json", "{}\n"), ("s2", "certificado/chave.pem", "x\n"),
                              ("s3", "src/config.js", 'const chave = "sk_live_' + "4eC39HqLyjWDarjtT1zdp7dc" + '";\n'),
                              ("s4", "node_modules/is-odd/index.js", "module.exports = 1;\n")):
        nova_copia(p, n)
        escrever(p / COPIAS / n, arquivo, texto)
        escrever(p / COPIAS / n, "src/telas/nova.js", "trabalho\n")
        envelhecer(p / COPIAS / n)
    selar_a_3(p)
    r = esteira(p, "--varrer-copias")
    certo = (all((p / COPIAS / n / "src/telas/nova.js").is_file() for n in ("s1", "s2", "s3", "s4")) and ramos_guardados(p) == []
             and r[1].count("tem trabalho que não vai para o histórico") == 4 and "credentials.json é arquivo de segredo" in r[1]
             and "certificado/chave.pem é arquivo de segredo" in r[1] and "src/config.js, linha 1, tem" in r[1] and "node_modules/ está fora do .gitignore" in r[1]
             and "sk_live_" not in r[1] and "Nada foi gravado e a pasta ficou" in r[1]
             and all(git(p / COPIAS / n, "rev-parse", "HEAD") == git(p, "rev-parse", "HEAD") for n in ("s1", "s2", "s3", "s4")))
    return certo, r[1]


def retomar_traz_o_trabalho_de_volta(p: Path) -> tuple[bool, str]:
    """O caminho de volta do trabalho guardado: `sh esteira cronos --retomar <ramo>` o traz como cópia; a entrega dela entra como a de
    qualquer cópia e leva o ramo embora. Só o CRONOS, só um ramo guardado que existe; o que não serve RECUSOU e nada muda."""
    nova_copia(p, "v1")
    escrever(p / COPIAS / "v1", "src/telas/inicio.js", "BOM guardado\n")
    escrever(p / COPIAS / "v1", ".delta-11/quadro/camada-3/linhas/front-1.md", "Situação: encerrado\n")
    envelhecer(p / COPIAS / "v1")
    selar_a_3(p)
    guardou = esteira(p, "--varrer-copias")
    reabrir_a_3(p)
    recusas = [esteira(p, "front", "--retomar", "guardado/v1"), esteira(p, "cronos", "--retomar", "guardado/nao-existe"),
               esteira(p, "cronos", "--retomar", "main"), esteira(p, "cronos", "--retomar")]
    nada_mudou = not (p / COPIAS / "v1").exists() and ramos_guardados(p) == ["guardado/v1"] and all(c == 1 and ultima(s).startswith("RECUSOU:") for c, s in recusas)
    r = esteira(p, "cronos", "--retomar", "guardado/v1")
    voltou = (r[0] == 0 and "CAMINHO: .claude/worktrees/v1" in r[1].splitlines() and (p / COPIAS / "v1" / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM guardado\n"
              and sinais_das_copias(p) == ["v1.json"] and git(p / COPIAS / "v1", "branch", "--show-current") == "guardado/v1")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM guardado\n"}, fonte=p / COPIAS / "v1")
    entrega = esteira(p, "front", "--copia", ".claude/worktrees/v1")
    certo = (not (p / COPIAS / "v1").exists() and "ficou no ramo guardado/v1" in guardou[1] and nada_mudou and voltou and entrou(entrega)
             and no_head(p, "src/telas/inicio.js") == "BOM guardado\n" and ramos_guardados(p) == [] and sinais_das_copias(p) == []
             and (p / ".delta-11/quadro/camada-3/candidatas/v1-front-1.md").is_file() and git(p, "worktree", "list").count("\n") == 0)
    return certo, guardou[1] + " | " + " / ".join(ultima(s) for _, s in recusas) + " | " + r[1] + " | " + entrega[1]


def o_guardado_que_ja_entrou_sai(p: Path) -> tuple[bool, str]:
    """O "já entrou" é pelo conteúdo, não pelo histórico: o ramo guardado cujo trabalho já está igual na pasta principal sai sozinho, e a limpeza diz;
    o que ainda tem algo de fora fica e é lembrado a cada abertura de conversa."""
    for n, arquivo in (("e1", "src/telas/nova.js"), ("e2", "src/telas/outra.js")):
        nova_copia(p, n)
        escrever(p / COPIAS / n, arquivo, f"trabalho de {n}\n")
        envelhecer(p / COPIAS / n)
    selar_a_3(p)
    guardou = esteira(p, "--varrer-copias")
    commit_por_baixo(p, {"src/telas/nova.js": "trabalho de e1\n"}, "o mesmo trabalho entrou por outra entrega\n\nEsteira: entrou")
    r = esteira(p, "--varrer-copias")
    de_novo = esteira(p, "--varrer-copias")
    certo = (ramos_guardados(p) == ["guardado/e2"] and "- O ramo guardado/e1 (trabalho guardado de uma cópia) já está inteiro na pasta principal: saiu." in r[1]
             and "Há trabalho guardado e não entregue no ramo guardado/e2 (1 arquivo(s): src/telas/outra.js)" in r[1]
             and "guardado/e1" not in de_novo[1] and "Há trabalho guardado e não entregue no ramo guardado/e2" in de_novo[1]
             and "guardado/e1" in guardou[1] and "guardado/e2" in guardou[1])
    return certo, guardou[1] + " | " + r[1] + " | " + de_novo[1]


def o_selo_ve_as_copias(p: Path) -> tuple[bool, str]:
    """O que o selo da Camada 3 pergunta à esteira (`--copias-por-fechar`): cópia com trabalho e ramo guardado sem entregar são FALTA; cópia sem
    trabalho é INFORMA; nada aberto é OK. A pergunta só olha: nada sai nem é guardado."""
    limpo = esteira(p, "--copias-por-fechar")
    nova_copia(p, "f1")
    escrever(p / COPIAS / "f1", "src/telas/nova.js", "trabalho\n")
    nova_copia(p, "f2")
    nova_copia(p, "f3")
    escrever(p / COPIAS / "f3", "src/telas/outra.js", "trabalho guardado\n")
    envelhecer(p / COPIAS / "f3")
    esteira(p, "--varrer-copias", DELTA11_PRAZO_DAS_COPIAS_HORAS="1")
    r = esteira(p, "--copias-por-fechar")
    certo = (limpo[0] == 0 and limpo[1].strip() == "OK: nenhuma cópia de candidata aberta e nenhum trabalho guardado sem entregar."
             and r[0] == 0 and "FALTA: a cópia de candidata .claude/worktrees/f1 tem trabalho que não entrou" in r[1]
             and "INFORMA: a cópia de candidata .claude/worktrees/f2 não tem trabalho" in r[1]
             and "FALTA: há trabalho guardado e não entregue no ramo guardado/f3" in r[1] and "OK:" not in r[1]
             and (p / COPIAS / "f1" / "src/telas/nova.js").is_file() and (p / COPIAS / "f2").is_dir() and ramos_guardados(p) == ["guardado/f3"])
    return certo, limpo[1] + " | " + r[1]


def o_choque_deixa_as_duas_versoes(p: Path) -> tuple[bool, str]:
    """No choque da candidata com outra entrega, a recusa aponta o arquivo com as duas versões e as marcas do choque; ele sai quando a cópia é descartada."""
    commit_por_baixo(p, {"src/telas/inicio.js": TELA_DE_CINCO}, "a tela maior\n\nEsteira: entrou")
    git(p, "checkout", "-q", "--", "src/telas/inicio.js")
    da_copia = TELA_DE_CINCO.replace("linha 3", "linha 3 DA CÓPIA")
    candidata(p, "k1", {"src/telas/inicio.js": da_copia, ".delta-11/quadro/camada-3/linhas/front-1.md": "Situação: encerrado\n"})
    commit_por_baixo(p, {"src/telas/inicio.js": TELA_DE_CINCO.replace("linha 3", "linha 3 DE OUTRA ENTREGA")}, "outra entrega na mesma parte\n\nEsteira: entrou")
    git(p, "checkout", "-q", "--", "src/telas/inicio.js")
    aprovar_amostra(p, {"src/telas/inicio.js": da_copia}, fonte=p / COPIAS / "k1")
    r = esteira(p, "front", "--copia", ".claude/worktrees/k1")
    marcas = p / ".delta-11/esteira/choques/k1-src-telas-inicio.js"
    texto = marcas.read_text(encoding="utf-8") if marcas.is_file() else ""
    achou = (recusou(r, "choque") and ".delta-11/esteira/choques/k1-src-telas-inicio.js" in ultima(r[1]) and "<<<<<<< o que está na pasta principal" in texto
             and ">>>>>>> o que vem na entrega" in texto and "linha 3 DA CÓPIA" in texto and "linha 3 DE OUTRA ENTREGA" in texto and (p / COPIAS / "k1").is_dir())
    descarte = esteira(p, "front", "--descartar", ".claude/worktrees/k1")
    return achou and entrou(descarte) and not marcas.exists(), r[1] + " | " + descarte[1]


CASOS.append(("23/12: com a Camada 3 aberta, a entrega da escolhida fecha a rodada inteira: as outras cópias saem sem serem listadas, e as linhas ficam em candidatas/", a_escolha_fecha_a_rodada_inteira))
CASOS.append(("23/12: no teto de cópias abertas (`coracao_candidatas_max`), o pedido de mais uma RECUSOU e diz quais estão abertas; abaixo dele, nasce", o_teto_de_copias))
CASOS.append(("23/12: a limpeza conta as cópias abertas contra o teto; acima dele manda fechar a rodada; fora da Camada 3, diz que cópia não é para ali", a_contagem_das_copias))
CASOS.append(("23/12: com a Camada 3 aberta, a cópia parada há um dia fica; passado o prazo da primeira versão, o trabalho vai para `guardado/<nome>` e a pasta sai", o_prazo_com_a_camada_3_aberta))
CASOS.append(("23/12: o guardar não depende do gancho nem da assinatura do dono; com o git da cópia travado, a pasta fica com tudo e a limpeza diz o motivo", o_guardar_nao_cala))
CASOS.append(("23/12: trabalho solto com arquivo de segredo, segredo no conteúdo ou biblioteca baixada não vira commit: a pasta fica e a limpeza diz o que impede, sem o segredo", o_guardar_nao_grava_segredo))
CASOS.append(("23/12: `sh esteira cronos --retomar <ramo>` traz o trabalho guardado de volta como cópia, e a entrega dela leva o ramo; fora da forma, RECUSOU", retomar_traz_o_trabalho_de_volta))
CASOS.append(("23/12: o ramo guardado cujo trabalho já está igual na pasta principal sai sozinho; o que tem algo de fora é lembrado a cada limpeza", o_guardado_que_ja_entrou_sai))
CASOS.append(("23/12: o selo da Camada 3 pergunta à esteira: cópia com trabalho e ramo guardado são FALTA, cópia sem trabalho é INFORMA, nada aberto é OK", o_selo_ve_as_copias))
CASOS.append(("23/12: o choque da candidata deixa um arquivo com as duas versões e as marcas, e a recusa o aponta; no descarte da cópia, ele sai", o_choque_deixa_as_duas_versoes))


def main() -> int:
    if os.name == "nt":  # Junção do Windows: o que é só do Mac aparece como pulado, nunca como passou em silêncio
        print("PULADO no Windows: os casos montam o produto com roteiros `sh`, `sh esteira` e a caixa do produto, que são do Mac; a esteira no Windows (o servidor a roda pelo Python e os comandos vão ao PowerShell) é provada por provar-juncao-windows.py.")
        return 0
    falhas: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        molde = modelo(base)
        if no_head(molde, "esteira") is None:
            print("PULSO DA ESTEIRA FALHOU — o produto de mentira não montou")
            return 1

        def rodar_caso(indice: int) -> tuple[bool, str]:
            pasta = base / f"caso-{indice:02d}"
            pasta.mkdir()
            p = pasta / "produto"
            shutil.copytree(molde, p, symlinks=True)
            try:
                return CASOS[indice][1](p)
            except Exception as erro:  # um caso que quebra é um caso errado
                return False, f"{type(erro).__name__}: {erro}"
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as grupo:
            resultados = list(grupo.map(rodar_caso, range(len(CASOS))))
        for (nome, _), (certo, saida) in zip(CASOS, resultados):
            print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else "\n      " + "\n      ".join(saida.strip().splitlines()[-6:])))
            if not certo:
                falhas.append(nome)
    if falhas:
        print(f"PULSO DA ESTEIRA FALHOU — {len(falhas)} de {len(CASOS)} casos: " + "; ".join(falhas))
        return 1
    if SEM_O_TESTE_DAS_TELAS:
        print(SEM_O_TESTE_DAS_TELAS)
    print(f"PULSO DA ESTEIRA OK — {len(CASOS)} casos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
