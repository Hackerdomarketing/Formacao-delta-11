#!/usr/bin/env python3
"""Pulso da esteira do motor (esteira/esteira): prova cada caminho do contrato (modelos/esteira.md) em produtos descartáveis.

Monta, no temporário, um produto de mentira com o motor (a esteira, a caixa do produto, o mapa da trava) e comandos falsos
de instalar, montar, testar e publicar (roteiros sh que passam ou falham), para não depender de linguagem nenhuma. Cada
caso copia o produto, faz o que um agente faria e confere a última linha da esteira (ENTROU, AGUARDANDO REVISÃO ou RECUSOU, pelo motivo certo)
e o que ficou no git, na pasta e no remoto. Se a caixa do produto não abre aqui (rodando dentro de outra caixa), roda os
comandos direto, presos pela de fora, como a própria caixa faz.
Uso: python3 testar-esteira.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import threading
import shlex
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
# As variáveis PULSO_* não atravessam a caixa do produto: viajam num programinha posto no PATH (que está na lista fechada).
ESPIAR = 'eval "$(pulso-espiao 2>/dev/null)"\n'
ESPIOES = tempfile.TemporaryDirectory(prefix="delta11-espiao-")


def com_espiao(ambiente: dict) -> dict:
    espiadas = {k: v for k, v in ambiente.items() if k.startswith("PULSO_")}
    env = {**AMBIENTE, **{k: v for k, v in ambiente.items() if k not in espiadas}}
    if espiadas:
        texto = "#!/bin/sh\ncat <<'FIM_DO_ESPIAO'\n" + "".join(f"export {k}={shlex.quote(v)}\n" for k, v in sorted(espiadas.items())) + "FIM_DO_ESPIAO\n"
        pasta = Path(ESPIOES.name).resolve() / hashlib.sha256(texto.encode()).hexdigest()[:16]
        if not (pasta / "pulso-espiao").exists():
            pasta.mkdir(exist_ok=True)
            novo = pasta / f"novo-{os.getpid()}-{threading.get_ident()}"
            novo.write_text(texto, encoding="utf-8")
            novo.chmod(0o755)
            os.replace(novo, pasta / "pulso-espiao")
        env["PATH"] = f"{pasta}{os.pathsep}{env.get('PATH', '')}"
    return env


COMANDOS = "chave-de-publicar: CHAVE_DO_SERVICO\ninstalar: sh instalar.sh\nmontar: sh montar.sh\ntestar: sh testes/rodar.sh\ntestes: testes/*.test.sh\npublicar: sh publicar.sh\nfluxo-principal: sh fluxo.sh\nsistemas: linux\n"
ARQUIVOS = {
    ".gitignore": ".claude/worktrees/\n.claude/settings.local.json\n.delta-11/esteira/\n.delta-11/cofre/\n.env\n.env.local\ndist/\n.dependencias-instaladas\n",
    ".claude/settings.json": "{}\n",
    "esteira-comandos.txt": COMANDOS,
    ".delta-11/publicar-sem-github.md": "O dono liberou publicar sem o teste do GitHub (o produto de mentira do pulso não tem GitHub).\n",
    "instalar.sh": ESPIAR + '[ -n "$PULSO_REGISTRO" ] && echo instalou >> "$PULSO_REGISTRO"\n: > .dependencias-instaladas\n',
    "montar.sh": ESPIAR + '[ -n "$PULSO_REGISTRO" ] && echo montou >> "$PULSO_REGISTRO"\nmkdir -p dist && cp src/telas/inicio.js dist/app.txt\n',
    "publicar.sh": ESPIAR + '[ -n "$PULSO_PUBLICADO" ] || exit 0\nls -A > "$PULSO_PUBLICADO"\necho "chave=$CHAVE_DO_SERVICO" >> "$PULSO_PUBLICADO"\n',
    "fluxo.sh": ESPIAR + '[ -n "$PULSO_PUBLICADO" ] && echo fluxo > "$PULSO_PUBLICADO.fluxo"\nexit 0\n',
    "testes/rodar.sh": ESPIAR + ('[ -n "$PULSO_REGISTRO" ] && echo testou >> "$PULSO_REGISTRO"\n'
                        'if [ -n "$PULSO_SINAL" ] && [ ! -f "$PULSO_SINAL.solto" ]; then : > "$PULSO_SINAL"; '
                        'while [ ! -f "$PULSO_SINAL.solto" ]; do sleep 0.1; done; fi\n'
                        'for t in testes/*.test.sh; do sh "$t" || { echo "FALHOU: $t"; exit 1; }; done\necho "todos os testes passaram"\n'),
    "testes/a.test.sh": "grep -q BOM src/telas/inicio.js\n",
    "testes/b.test.sh": "test -f dist/app.txt\ntest -f .dependencias-instaladas\n",
    "testes/c.test.sh": ESPIAR + '[ -n "$PULSO_SEM_ENV" ] || grep -q SEGREDO_DE_TESTE .env\n',  # a automação não tem o .env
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
    shutil.copy2(MOTOR / "ganchos" / "laudo.py", ganchos / "laudo.py")  # o laudo de segurança, que o `sh esteira auditoria` carrega (25/12)
    shutil.copy2(ESTEIRA, p / "esteira")
    escrever(p, ".env", "SEGREDO_DE_TESTE=1\n")
    for args in (("init", "-q", "-b", "main"), ("config", "user.name", "pulso"), ("config", "user.email", "pulso@exemplo.invalid"),
                 ("config", "core.hooksPath", "/dev/null"), ("add", "-A"), ("commit", "-q", "-m", INSTALADO)):
        git(p, *args)
    return p


def esteira(p: Path, *args: str, limite_em_segundos: int = 300, **ambiente: str) -> tuple[int, str]:
    feito = subprocess.run(["sh", "esteira", *args], cwd=p, capture_output=True, text=True, env=com_espiao(ambiente), timeout=limite_em_segundos, encoding="utf-8", errors="replace")
    return feito.returncode, feito.stdout + feito.stderr


def ultima(saida: str) -> str:
    linhas = [l for l in saida.splitlines() if l.strip()]
    return linhas[-1] if linhas else ""


def entrou(resultado: tuple[int, str]) -> bool:
    return resultado[0] == 0 and ultima(resultado[1]) == "ENTROU"


def recusou(resultado: tuple[int, str], motivo: str) -> bool:
    return resultado[0] == 1 and ultima(resultado[1]).startswith("RECUSOU:") and motivo.lower() in ultima(resultado[1]).lower()


def aguardando(resultado: tuple[int, str]) -> bool:
    """A entrega que só espera o Inspetor (26/12): nada entrou (código 1), e a última linha diz isso, em vez de RECUSOU."""
    return (resultado[0] == 1 and ultima(resultado[1]).startswith("AGUARDANDO REVISÃO:")
            and "falta a revisão do Inspetor" in ultima(resultado[1]))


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


def abrir_equipes(p: Path, *nomes: str, situacao: str = "aberto", linha_reservada: str = "funcionalidades src/features/") -> None:
    """Abre o quadro de cada equipe de funcionalidade e declara a pasta delas na tabela de territórios (24/12)."""
    tabela = "front src/telas/\nvault banco/\nshield testes/\nback src/\n" + (linha_reservada + "\n" if linha_reservada else "")
    escrever(p, ".delta-11/regras/enderecos.txt", tabela)
    for nome in nomes:
        escrever(p, f".delta-11/quadro/funcionalidade-{nome}/abertura.md", "# Abertura\n")
        escrever(p, f".delta-11/quadro/funcionalidade-{nome}/quadro.md", f"# Quadro\n\nSituação: {situacao}\n")


def equipe_entrega_a_pasta_dela(p: Path) -> tuple[bool, str]:
    """Na pasta da equipe aberta o arquivo é de quem a equipe manda entregar, mesmo dentro do território de outro; a aprovação mora no quadro dela."""
    abrir_equipes(p, "pagamentos")
    escrever(p, "src/features/pagamentos/tela.js", "BOM\n")
    aprovar_amostra(p, {"src/features/pagamentos/tela.js": "BOM\n"}, quadro="funcionalidade-pagamentos")
    r = esteira(p, "front", "src/features/pagamentos/tela.js")
    return entrou(r) and no_head(p, "src/features/pagamentos/tela.js") == "BOM\n", r[1]


def equipe_fechada_volta_aos_territorios(p: Path) -> tuple[bool, str]:
    """O espelho do caso de cima: com a equipe fechada, a mesma entrega volta à regra dos territórios."""
    abrir_equipes(p, "pagamentos", situacao="feita")
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/features/pagamentos/tela.js", "BOM\n")
    r = esteira(p, "front", "src/features/pagamentos/tela.js")
    return recusou(r, "território de back") and git(p, "rev-parse", "HEAD") == antes, r[1]


def equipe_nao_leva_o_comum(p: Path) -> tuple[bool, str]:
    abrir_equipes(p, "pagamentos")
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/features/pagamentos/tela.js", "BOM\n")
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    r = esteira(p, "front", "src/features/pagamentos/tela.js", "src/telas/inicio.js")
    certo = (recusou(r, "src/telas/inicio.js fica fora de src/features/pagamentos/, a pasta da equipe de funcionalidade-pagamentos")
             and git(p, "rev-parse", "HEAD") == antes and no_head(p, "src/features/pagamentos/tela.js") is None)
    return certo, r[1]


def duas_equipes_na_mesma_entrega(p: Path) -> tuple[bool, str]:
    abrir_equipes(p, "pagamentos", "loja")
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/features/pagamentos/tela.js", "BOM\n")
    escrever(p, "src/features/loja/tela.js", "BOM\n")
    r = esteira(p, "front", "src/features/pagamentos/tela.js", "src/features/loja/tela.js")
    return recusou(r, "a entrega mistura as pastas de 2 equipes abertas") and git(p, "rev-parse", "HEAD") == antes, r[1]


def equipe_aberta_sem_a_linha_reservada(p: Path) -> tuple[bool, str]:
    """Com equipe aberta, a linha reservada sumida (ou fora do formato: dentro do Delta-11, duas pastas) para qualquer entrega."""
    antes = git(p, "rev-parse", "HEAD")
    saidas = []
    certo = True
    for linha in ("", "funcionalidades .delta-11/quadro/", "funcionalidades src/features/ src/outra/", "funcionalidades src/../banco/"):
        abrir_equipes(p, "pagamentos", linha_reservada=linha)
        escrever(p, "src/telas/inicio.js", "BOM 2\n")
        r = esteira(p, "front", "src/telas/inicio.js")
        saidas.append(r[1])
        certo = certo and recusou(r, "falta em .delta-11/regras/enderecos.txt a linha `funcionalidades <pasta>/`") and git(p, "rev-parse", "HEAD") == antes
    return certo, "\n".join(saidas)


def o_comum_entra_com_equipe_aberta(p: Path) -> tuple[bool, str]:
    """A parede não fecha o comum: o dono do território entrega o que é dele com as equipes trabalhando."""
    abrir_equipes(p, "pagamentos", "loja")
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    return entrou(r) and no_head(p, "src/telas/inicio.js") == "BOM 2\n", r[1]


def pasta_de_funcionalidade_sem_equipe_aberta(p: Path) -> tuple[bool, str]:
    """Só a pasta de equipe ABERTA muda de dono: a de uma funcionalidade sem quadro aberto segue a tabela de territórios."""
    abrir_equipes(p, "pagamentos")
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/features/relatorios/tela.js", "BOM\n")
    r = esteira(p, "front", "src/features/relatorios/tela.js")
    return recusou(r, "território de back") and git(p, "rev-parse", "HEAD") == antes, r[1]


def pasta_parecida_nao_e_a_da_equipe(p: Path) -> tuple[bool, str]:
    """`pagamentos-antigos/` não é a pasta da equipe de `pagamentos`: o nome confere pela pasta inteira, com a barra."""
    abrir_equipes(p, "pagamentos")
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/features/pagamentos-antigos/tela.js", "BOM\n")
    r = esteira(p, "front", "src/features/pagamentos-antigos/tela.js")
    return recusou(r, "território de back") and git(p, "rev-parse", "HEAD") == antes, r[1]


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
                                env=com_espiao({"PULSO_SINAL": str(sinal)}), encoding="utf-8", errors="replace", start_new_session=True)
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
                                env=com_espiao({"PULSO_SINAL": str(sinal), "PULSO_REGISTRO": str(registro)}), encoding="utf-8", errors="replace")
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
                                env=com_espiao({"PULSO_SINAL": str(sinal)}), encoding="utf-8", errors="replace")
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
    if not aguardando(primeira) or git(bare, "rev-parse", "main") != dele:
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
    return aguardando(r), r[1]


def remoto_com_registro_daqui(p: Path) -> tuple[bool, str]:
    bare = remoto_de(p)
    commit_por_baixo(p, {".delta-11/registro/r1.md": "registro\n"}, "registro do Delta-11")  # só daqui, só .delta-11/
    dele = outro_envia(p, bare, "banco/z.sql", "select 5;\n")
    escrever(p, "src/telas/inicio.js", "BOM 4\n")
    primeira = esteira(p, "front", "src/telas/inicio.js")
    if not aguardando(primeira) or git(bare, "rev-parse", "main") != dele:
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
    escrever(p, ".ENV.LOCAL", "OUTRO=2\n")  # em maiúsculas é o mesmo arquivo de ambiente
    escrever(p, "src/telas/inicio.js", "BOM 6\n")
    publicado = p.parent / f"{p.name}-publicado"
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 6\n"})
    r = esteira(p, "front", "src/telas/inicio.js", PULSO_PUBLICADO=str(publicado))
    visto = publicado.read_text(encoding="utf-8").split() if publicado.exists() else []
    return (entrou(r) and "dist" in visto and "chave=valor-do-cofre" in visto and not {".env", ".env.local", ".delta-11", ".git", ".claude"} & {nome.lower() for nome in visto}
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
                         "fluxo.sh": ESPIAR + 'echo fluxo >> "$PULSO_REGISTRO"\ngrep -q BOM src/telas/inicio.js || { echo "FALHOU: o fluxo principal"; exit 1; }\n'},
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


def pasta_publicada_declarada(p: Path) -> tuple[bool, str]:
    """A linha `publicado:` (a pasta que vai ao ar, lida pela conferência da versão final) é do formato e pôr a linha não pede aval."""
    escrever(p, "esteira-comandos.txt", COMANDOS + "publicado: dist\n")
    aprovar_amostra(p, {"esteira-comandos.txt": COMANDOS + "publicado: dist\n"})  # só a revisão do Inspetor, sem Aval
    r = esteira(p, "back", "esteira-comandos.txt")
    return entrou(r) and "publicado: dist" in (no_head(p, "esteira-comandos.txt") or ""), r[1]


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


def formatos_de_chave_que_a_procura_de_segredos_reconhece(p: Path) -> tuple[bool, str]:
    """Os formatos de chave que entraram em 24/12 na procura de segredos, um por um: acha, dá o nome certo e nunca devolve a chave.
    As chaves são de mentira e montadas em pedaços: escritas inteiras, a varredura de segredos da publicação as tomaria por chaves de verdade."""
    molde = importlib.util.spec_from_file_location("segredos_do_teste", MOTOR / "ganchos" / "segredos.py")
    segredos = importlib.util.module_from_spec(molde)
    molde.loader.exec_module(segredos)
    h = "0123456789abcdef"
    acusa = [
        ("conta de serviço do Google", '  "private_key_' + 'id": "' + h * 2 + "01234567" + '",'),
        ("chave do Azure Storage", "CONEXAO=DefaultEndpointsProtocol=https;AccountName=contadeteste;Account" + "Key=" + "Ab1+" * 22 + ";EndpointSuffix=core.windows.net"),
        ("endereço de aviso do Slack", 'aviso = "https://hooks.slack' + ".com/services/T0123ABCD/B0123ABCD/" + "a1B2c3D4" * 3 + '"'),
        ("chave da Brevo", "xkeysib" + "-" + h * 4 + "-" + "A1b2C3d4E5f6G7h8"),
        ("chave da Mailgun", "auth=('api', 'key" + "-" + h * 2 + "')"),
        ("chave do Mailchimp", "mc = " + h * 2 + "-us" + "21"),
        ("chave da Twilio", "SK" + "0123456789ABCDEF" * 2),
        ("chave da Twilio", "SK" + h * 2),
        ("chave privada", "-----BEGIN PGP PRIVATE" + " KEY BLOCK-----"),
        ("chave privada", "-----BEGIN RSA PRIVATE" + " KEY-----"),
    ]
    limpas = [
        "SK" + "0123456789ABCDEG" * 2,  # não é hexadecimal
        "o aviso vai para https://hooks.slack.com/services/ (o endereço fica no cofre)",
        '"private_key_id": process.env.ID_DA_CHAVE,',
        "-----BEGIN PUBLIC KEY-----",
        h * 2 + "-usa",
        "monkey-" + h * 2,
        "DefaultEndpointsProtocol=https;AccountName=contadeteste;AccountKey=" + "${CHAVE_DA_CONTA}",
        "xkeysib-" + h * 2,
    ]
    erros = []
    for tipo, linha in acusa:
        achados = segredos.achar("uma linha comum\n" + linha + "\n")
        if achados != [(2, tipo)]:
            erros.append(f"esperava (2, {tipo}) e veio {achados}")
        if any(linha in str(parte) for achado in achados for parte in achado):
            erros.append(f"a procura devolveu a chave ({tipo})")
    for n, linha in enumerate(limpas, 1):
        achados = segredos.achar(linha)
        if achados:
            erros.append(f"a linha limpa {n} foi acusada: {achados}")
    nomes = [tipo for tipo, _ in segredos.FORMATOS_DE_SEGREDO]
    # 28/12 (v7.1.23): a regra genérica (nome de segredo recebendo um valor) só avisa. Sai da lista dos formatos, que barram (a lista também
    # é lida como texto pelo rodar-pulsos.py e pelo defeitos_do_delta_11.py), e vai para segredos.possiveis_segredos.
    if "valor escrito numa variável de segredo" in nomes:
        erros.append("a regra genérica ainda está em FORMATOS_DE_SEGREDO (barra): ela só avisa, pela possiveis_segredos")
    # 28/12 (seção 10 do plano): a senha dentro de um endereço é suspeita, não certeza; também sai da lista que barra e só avisa.
    if "senha dentro de um endereço" in nomes:
        erros.append("a senha dentro de um endereço ainda está em FORMATOS_DE_SEGREDO (barra): ela só avisa, pela possiveis_segredos")
    return not erros, "\n".join(erros)


def a_procura_de_segredos_nao_trava_em_texto_grande(p: Path) -> tuple[bool, str]:
    """Um pacote minificado é uma linha enorme: os formatos com repetidor sem limite levavam um tempo que cresce com o quadrado do tamanho."""
    molde = importlib.util.spec_from_file_location("segredos_do_tempo", MOTOR / "ganchos" / "segredos.py")
    segredos = importlib.util.module_from_spec(molde)
    molde.loader.exec_module(segredos)
    erros = []
    for rotulo, texto in (('"token" * 20000', "token" * 20000), ('"a." * 100000', "a." * 100000)):
        inicio = time.monotonic()
        segredos.achar(texto)
        levou = time.monotonic() - inicio
        if levou >= 5:
            erros.append(f"{rotulo} levou {levou:.1f} s")
    return not erros, "\n".join(erros)


def leitores_dos_manifestos_de_dependencias(p: Path) -> tuple[bool, str]:
    """Os leitores dos manifestos de dependências de cada registro de pacotes, rodados sozinhos (sem a fila): o que cada um lê,
    o que entra como item que a esteira não sabe ler e o que fica de fora de propósito."""
    import json

    class RecusaDoTeste(Exception):
        pass

    def recusar(motivo, limite=400):
        raise RecusaDoTeste(motivo)

    fonte = (MOTOR / "esteira" / "esteira.py").read_text(encoding="utf-8")
    trecho = "#" + fonte.split("# --- manifestos de dependências: início", 1)[1].split("# --- manifestos de dependências: fim", 1)[0]
    mundo = {"re": re, "json": json, "os": os, "hashlib": hashlib, "recusar": recusar}
    exec(compile(trecho, "manifestos-de-dependencias", "exec"), mundo)
    erros: list[str] = []

    def confere(nome, linhas, esperado, ilegiveis=0):
        try:
            lido = mundo["nomes_e_versoes"](nome, "\n".join(linhas) + "\n")
        except RecusaDoTeste as recusa:
            erros.append(f"{nome}: recusou ({recusa})")
            return
        pecas = {n: v for n, v in lido.items() if not n.startswith("?")}
        if pecas != esperado or len(lido) - len(pecas) != ilegiveis:
            erros.append(f"{nome}: leu {pecas} e {len(lido) - len(pecas)} que não sabe ler; o esperado era {esperado} e {ilegiveis}")

    def igual(o_que, veio, esperado):
        if veio != esperado:
            erros.append(f"{o_que}: veio {veio!r}; o esperado era {esperado!r}")

    def recusa(o_que, chamada, pedaco):
        try:
            chamada()
        except RecusaDoTeste as motivo:
            if pedaco not in str(motivo):
                erros.append(f"{o_que}: recusou com outra frase ({motivo})")
            return
        erros.append(f"{o_que}: não recusou")

    confere("package.json", ['{"dependencies": {"zod": "4.6.7"}, "devDependencies": {"vitest": "^2.0.0"}}'],
            {"zod": "4.6.7", "vitest": "^2.0.0"})
    confere("Cargo.toml", [
        '[package]', 'name = "exemplo"', 'version = "0.1.0"', '',
        '[dependencies]',
        'serde = "=1.0.200"',
        'tokio = { version = "1.38", features = ["full"] }',
        'local = { path = "../local" }',
        'doida = { git = "https://example.com/x.git" }',
        'rand.version = "0.8"',
        'comum = { workspace = true }',
        'renomeada = { package = "real", version = "=2.0.0" }', '',
        '[dev-dependencies.tempfile]', 'version = "3"', '',
        "[target.'cfg(unix)'.dependencies]", 'libc = "0.2"',
    ], {"serde": "=1.0.200", "tokio": "1.38", "doida": "(git)", "rand": "0.8", "comum": None, "real": "=2.0.0", "tempfile": "3", "libc": "0.2"})
    confere("sub/Cargo.toml", ['[dependencies]', 'serde = 1'], {}, 1)
    confere("pyproject.toml", [
        '[project]', 'name = "exemplo"', 'dependencies = [',
        '    "requests==2.32.0",',
        '    "rich>=13",  # a nota de quem escreveu',
        '    "pacote @ https://example.com/p.whl",',
        '''    "numpy==1.26.4 ; python_version < '3.13'",''',
        ']', '',
        '[project.optional-dependencies]', 'dev = ["pytest==8.2.0"]', '',
        '[dependency-groups]', 'teste = ["coverage==7.5.0", {include-group = "dev"}]', '',
        '[tool.poetry.dependencies]', 'python = "^3.11"', 'flask = "3.0.3"', 'django = { version = "5.0.6", extras = ["argon2"] }', '',
        '[build-system]', 'requires = ["setuptools"]',
    ], {"requests": "2.32.0", "rich": ">=13", "pacote": "(git)", "numpy": "1.26.4", "pytest": "8.2.0", "coverage": "7.5.0", "flask": "3.0.3", "django": "5.0.6"})
    confere("requirements.txt", [
        '# a lista das bibliotecas', '-r requirements-base.txt', 'requests==2.32.0 \\', '    --hash=sha256:abc',
        'Flask[async]==3.0.3  # nota', 'urllib3>=2', 'pacote @ git+https://example.com/x.git',
    ], {"requests": "2.32.0", "Flask": "3.0.3", "urllib3": ">=2", "pacote": "(git)"})
    confere("requirements-dev.txt", [
        '-r base.txt', '--index-url https://example.com/simple', '-e git+https://example.com/x.git', '-e .',
        'requests==2.32.0 --hash=sha256:abc',
    ], {"requests": "2.32.0"}, 3)
    confere("requirements.txt", ['a==1', 'a==2'], {"a": "1", "a ": "2"})
    confere("go.mod", [
        'module example.com/app', '', 'go 1.22', '',
        'require github.com/gin-gonic/gin v1.10.0', '',
        'require (', '\tgolang.org/x/text v0.16.0', '\tgithub.com/x/indireta v1.0.0 // indirect', ')', '',
        'replace github.com/a/b => github.com/c/d v1.2.3', 'replace github.com/e/f => ../f',
    ], {"github.com/gin-gonic/gin": "v1.10.0", "golang.org/x/text": "v0.16.0", "github.com/c/d": "v1.2.3"})
    pom = [
        '<project>', '  <groupId>com.exemplo</groupId>', '  <artifactId>app</artifactId>', '  <version>1.0.0</version>',
        '  <properties>', '    <jackson.version>2.17.1</jackson.version>', '  </properties>',
        '  <dependencies>',
        '    <!-- <dependency><groupId>org.velha</groupId><artifactId>comentada</artifactId><version>1.0</version></dependency> -->',
        '    <dependency>', '      <groupId>com.fasterxml.jackson.core</groupId>', '      <artifactId>jackson-databind</artifactId>',
        '      <version>${jackson.version}</version>',
        '      <exclusions><exclusion><groupId>org.fora</groupId><artifactId>excluida</artifactId></exclusion></exclusions>',
        '    </dependency>',
        '    <dependency><groupId>com.exemplo</groupId><artifactId>irmao</artifactId><version>${project.version}</version></dependency>',
        '    <dependency><groupId>org.outro</groupId><artifactId>esperta</artifactId><version>${project.version}</version></dependency>',
        '    <dependency><groupId>org.junit.jupiter</groupId><artifactId>junit-jupiter</artifactId></dependency>',
        '    <dependency><groupId>org.x</groupId><artifactId>y</artifactId><version>${nao.existe}</version></dependency>',
        '  </dependencies>',
    ]
    as_do_pom = {"com.fasterxml.jackson.core:jackson-databind": "2.17.1", "org.junit.jupiter:junit-jupiter": ""}
    confere("pom.xml", pom + ['</project>'], as_do_pom, 2)
    confere("modulo/pom.xml", pom + ['  <repositories><repository><id>fora</id><url>https://example.com/maven</url></repository></repositories>', '</project>'], as_do_pom, 3)
    confere("build.gradle", [
        "plugins { id 'java' }", 'repositories { mavenCentral() }', "def versao = '1.0'",
        'dependencies {',
        "    implementation 'com.google.guava:guava:33.2.1-jre'",
        '    implementation("org.slf4j:slf4j-api:2.0.13")',
        "    testImplementation group: 'junit', name: 'junit', version: '4.13.2'",
        '    implementation "org.x:y:$versao"',
        '    implementation libs.okhttp',
        "    implementation 'sem.versao:aqui'",
        "    // implementation 'org.velha:comentada:1.0'",
        "    implementation project(':nucleo')",
        '}',
    ], {"com.google.guava:guava": "33.2.1-jre", "org.slf4j:slf4j-api": "2.0.13", "junit:junit": "4.13.2", "sem.versao:aqui": ""}, 1)
    confere("gradle/libs.versions.toml", [
        '[versions]', 'okhttp = "4.12.0"', '',
        '[libraries]',
        'okhttp = { module = "com.squareup.okhttp3:okhttp", version.ref = "okhttp" }',
        'guava = "com.google.guava:guava:33.2.1-jre"',
        'junit = { group = "junit", name = "junit", version = "4.13.2" }',
        'perdida = { module = "a.b:c", version.ref = "nao-existe" }', '',
        '[plugins]', 'kotlin = { id = "org.jetbrains.kotlin.jvm", version = "2.0.0" }',
    ], {"com.squareup.okhttp3:okhttp": "4.12.0", "com.google.guava:guava": "33.2.1-jre", "junit:junit": "4.13.2"}, 1)
    confere("src/App.csproj", [
        '<Project Sdk="Microsoft.NET.Sdk">', '  <ItemGroup>',
        '    <PackageReference Include="Newtonsoft.Json" Version="13.0.3" />',
        '    <PackageReference Include="Serilog"><Version>4.0.0</Version></PackageReference>',
        '    <PackageReference Include="SemVersao" />',
        '    <PackageReference Include="Variavel" Version="$(VersaoX)" />',
        '    <!-- <PackageReference Include="Comentada" Version="1.0.0" /> -->',
        '  </ItemGroup>', '</Project>',
    ], {"Newtonsoft.Json": "13.0.3", "Serilog": "4.0.0", "SemVersao": None}, 1)
    confere("packages.config", ['<packages>', '  <package id="X" version="1.0" />', '</packages>'], {"X": "1.0"})
    confere("Gemfile", [
        'source "https://rubygems.org"', '',
        'gem "rails", "7.1.3"',
        "gem 'pg', '~> 1.5', '>= 1.5.4'",
        'gem "local", path: "../local"',
        'gem "dogit", git: "https://example.com/x.git"',
        'gem "semversao"',
        'gem "grupo", "1.0.0", group: :test',
        '# gem "comentada", "1.0.0"',
    ], {"rails": "7.1.3", "pg": "~> 1.5, >= 1.5.4", "dogit": "(git)", "semversao": "", "grupo": "1.0.0"})
    confere("Gemfile", ['source "https://gems.example.com"', 'gem "rails", "7.1.3"'], {"rails": "7.1.3"}, 1)
    confere("exemplo.gemspec", ['Gem::Specification.new do |spec|', '  spec.add_dependency "nokogiri", "1.16.5"', 'end'], {"nokogiri": "1.16.5"})
    confere("composer.json", ['{"require": {"php": ">=8.2", "monolog/monolog": "3.6.0", "ext-json": "*"}, "require-dev": {"phpunit/phpunit": "11.1.3"}}'],
            {"monolog/monolog": "3.6.0", "phpunit/phpunit": "11.1.3"})
    confere("composer.json", ['{"repositories": [{"type": "vcs", "url": "https://example.com/x"}], "require": {"monolog/monolog": "3.6.0"}}'],
            {"monolog/monolog": "3.6.0"}, 1)
    recusa("composer.json que não é um objeto", lambda: mundo["nomes_e_versoes"]("composer.json", "[1]\n"), "não é JSON válido")
    confere("pubspec.yaml", [
        'name: exemplo', 'environment:', '  sdk: ">=3.0.0 <4.0.0"',
        'dependencies:',
        '  flutter:', '    sdk: flutter',
        '  http: 1.2.1',
        '  provider: ^6.1.2',
        '  doida:', '    git:', '      url: https://example.com/x.git',
        '  hospedada:', '    hosted: https://pub.example.com', '    version: 1.0.0',
        '  local:', '    path: ../local',
        '  comversao:', '    version: "2.0.0"',
        '  mapa: {git: "https://example.com/y.git"}',
        'dev_dependencies:', '  test: any',
    ], {"http": "1.2.1", "provider": "^6.1.2", "doida": "(git)", "hospedada": "(git)", "comversao": "2.0.0", "mapa": "(git)", "test": "any"})

    for caminho, registro in (("sub/Cargo.toml", "cargo"), ("App.CSPROJ", "nuget"), ("requirements-dev.txt", "pypi"),
                              ("x/BUILD.gradle.kts", "maven"), ("leia.md", None)):
        igual("o registro de " + caminho, mundo["registro_do_manifesto"](caminho), registro)
    for registro, versao, esperada in (("cargo", "=1.0.200", "1.0.200"), ("cargo", "1.0.200", None), ("go", "v1.10.0", "1.10.0"),
                                       ("go", "v2.0.0+incompatible", "2.0.0"), ("maven", "[1.2.3]", "1.2.3"), ("npm", "=4.6.7", "4.6.7"),
                                       ("pypi", "==2.0", "2.0")):
        igual(f"a versão pedida {versao} em {registro}", mundo["versao_pedida"](registro, versao), esperada)
    igual("o texto que vai para a tela", mundo["para_a_tela"]("a\nb`c"), "a?b?c")

    grande = p / "grande-Cargo.toml"
    grande.write_text("# " + "x" * (512 * 1024) + "\n", encoding="utf-8")
    recusa("o manifesto maior que 512 KB", lambda: mundo["ler_manifesto"](str(grande), "Cargo.toml"), "passa de 512 KB")
    try:
        os.symlink(grande, p / "atalho-Cargo.toml")
    except OSError:  # o sistema sem a permissão de criar atalho: o resto do caso vale
        pass
    else:
        recusa("o manifesto que é um atalho", lambda: mundo["ler_manifesto"](str(p / "atalho-Cargo.toml"), "Cargo.toml"), "atalho (link)")
    return not erros, "\n".join(erros)


def manifesto_do_rust_na_fila(p: Path) -> tuple[bool, str]:
    """O manifesto de dependências do Rust (Cargo.toml) passa pela mesma conferência do package.json: só peça da lista, na versão exata."""
    escrever(p, ".delta-11/regras/enderecos.txt", ARQUIVOS[".delta-11/regras/enderecos.txt"] + "back Cargo.toml\n")
    escrever(p, ".delta-11/pecas/preparadas.json", '{"loja": "cargo", "base": "", "pecas": [{"nome": "serde", "versao": "1.0.200", "registro": "cargo"}]}\n')
    cabeca = '[package]\nname = "exemplo"\nversion = "0.1.0"\n\n[dependencies]\n'
    escrever(p, "Cargo.toml", cabeca + 'rand = "=0.8.5"\n')
    r1 = esteira(p, "back", "Cargo.toml")
    escrever(p, "Cargo.toml", cabeca + 'serde = "1.0.200"\n')
    r2 = esteira(p, "back", "Cargo.toml")
    escrever(p, "Cargo.toml", cabeca + 'serde = "=1.0.200"\n')
    aprovar_amostra(p, {"Cargo.toml": cabeca + 'serde = "=1.0.200"\n'})
    r3 = esteira(p, "back", "Cargo.toml")
    return (recusou(r1, "não está na lista preparada") and recusou(r2, "use a versão exata da lista") and recusou(r2, "sinal de igual")
            and entrou(r3)), "\n".join(r[1] for r in (r1, r2, r3))


def manifesto_com_peca_de_fora_do_registro(p: Path) -> tuple[bool, str]:
    """A peça preparada para outro registro de pacotes, o item que a esteira não sabe ler e a peça buscada por git são recusados às claras."""
    escrever(p, ".delta-11/regras/enderecos.txt", ARQUIVOS[".delta-11/regras/enderecos.txt"] + "back Cargo.toml\n")
    escrever(p, ".delta-11/pecas/preparadas.json", '{"loja": "cargo", "base": "", "pecas": [{"nome": "serde", "versao": "1.0.200", "registro": "cargo"}, '
                                                    '{"nome": "requests", "versao": "2.32.0", "registro": "pypi"}]}\n')
    cabeca = '[package]\nname = "exemplo"\nversion = "0.1.0"\n\n[dependencies]\n'
    escrever(p, "Cargo.toml", cabeca + 'requests = "=2.32.0"\n')
    r1 = esteira(p, "back", "Cargo.toml")
    escrever(p, "Cargo.toml", cabeca + 'serde = 1\n')
    r2 = esteira(p, "back", "Cargo.toml")
    escrever(p, "Cargo.toml", cabeca + 'serde = { git = "https://example.com/serde.git" }\n')
    r3 = esteira(p, "back", "Cargo.toml")
    return (recusou(r1, "outro registro de pacotes") and recusou(r2, "não sabe ler") and recusou(r3, "fora do registro")), "\n".join(r[1] for r in (r1, r2, r3))


def lista_antiga_sem_o_registro_de_cada_peca(p: Path) -> tuple[bool, str]:
    """A lista preparada antes desta regra não diz o registro de cada peça: vale o registro da loja dela."""
    escrever(p, ".delta-11/regras/enderecos.txt", ARQUIVOS[".delta-11/regras/enderecos.txt"] + "back pyproject.toml\n")
    escrever(p, ".delta-11/pecas/preparadas.json", '{"loja": "pypi", "pecas": [{"nome": "requests", "versao": "2.32.0"}]}\n')
    cabeca = '[project]\nname = "exemplo"\nversion = "0.1.0"\n'
    escrever(p, "pyproject.toml", cabeca + 'dependencies = ["requests>=2"]\n')
    r1 = esteira(p, "back", "pyproject.toml")
    escrever(p, "pyproject.toml", cabeca + 'dependencies = ["Requests==2.32.0"]\n')
    aprovar_amostra(p, {"pyproject.toml": cabeca + 'dependencies = ["Requests==2.32.0"]\n'})
    r2 = esteira(p, "back", "pyproject.toml")
    return (recusou(r1, "use a versão exata da lista") and entrou(r2)), "\n".join(r[1] for r in (r1, r2))


def manifestos_de_varios_registros_na_mesma_entrega(p: Path) -> tuple[bool, str]:
    """Uma entrega com manifestos de três registros de pacotes: cada um é conferido contra as peças do registro dele."""
    escrever(p, ".delta-11/regras/enderecos.txt", ARQUIVOS[".delta-11/regras/enderecos.txt"] + "back go.mod\nback pom.xml\nback pubspec.yaml\n")
    escrever(p, ".delta-11/pecas/preparadas.json", '{"loja": "npm", "base": "", "pecas": ['
                                                    '{"nome": "github.com/gin-gonic/gin", "versao": "1.10.0", "registro": "go"}, '
                                                    '{"nome": "com.google.guava:guava", "versao": "33.2.1-jre", "registro": "maven"}, '
                                                    '{"nome": "http", "versao": "1.2.1", "registro": "pub"}]}\n')
    do_go = 'module example.com/app\n\ngo 1.22\n\nrequire github.com/gin-gonic/gin v1.10.0\n'
    do_maven = ('<project>\n  <groupId>com.exemplo</groupId>\n  <artifactId>app</artifactId>\n  <version>1.0.0</version>\n  <dependencies>\n'
                '    <dependency><groupId>com.google.guava</groupId><artifactId>guava</artifactId><version>33.2.1-jre</version></dependency>\n'
                '  </dependencies>\n</project>\n')
    do_dart = 'name: exemplo\ndependencies:\n  http: 1.2.1\n'
    escrever(p, "go.mod", do_go)
    escrever(p, "pom.xml", do_maven)
    escrever(p, "pubspec.yaml", do_dart.replace("http: 1.2.1", "http: ^1.2.1"))
    r1 = esteira(p, "back", "go.mod", "pom.xml", "pubspec.yaml")
    escrever(p, "pubspec.yaml", do_dart)
    aprovar_amostra(p, {"go.mod": do_go, "pom.xml": do_maven, "pubspec.yaml": do_dart})
    r2 = esteira(p, "back", "go.mod", "pom.xml", "pubspec.yaml")
    return (recusou(r1, "pubspec.yaml pede http") and recusou(r1, "use a versão exata da lista") and entrou(r2)), "\n".join(r[1] for r in (r1, r2))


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
    com_pasta = COMANDOS + "publicado: dist\n"  # só `dist/` vai ao ar: o teste com o token de mentira fica fora do site
    commit_por_baixo(p, {"esteira-comandos.txt": com_pasta}, "back: esteira-comandos.txt\n\nEsteira: entrou")
    escrever(p, "esteira-comandos.txt", com_pasta)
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
                                env=com_espiao({"PULSO_SINAL": str(sinal)}), encoding="utf-8", errors="replace")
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


def quadros_no_sinal(p: Path, arquivo: str, quadro: str) -> tuple[bool, list[str], str]:
    """Entrega `arquivo` com as equipes de pagamentos e agenda abertas e lê a primeira linha do sinal enquanto a esteira testa."""
    abrir_equipes(p, "pagamentos", "agenda")
    escrever(p, arquivo, "BOM 7\n")
    aprovar_amostra(p, {arquivo: "BOM 7\n"}, quadro=quadro)
    sinal = p.parent / f"{p.name}-sinal"
    processo = subprocess.Popen(["sh", "esteira", "front", arquivo], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env=com_espiao({"PULSO_SINAL": str(sinal)}), encoding="utf-8", errors="replace")
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and processo.poll() is None:
        time.sleep(0.1)
    abertos = [c for a in (p / ".delta-11/esteira/rodando").glob("*") for c in a.read_text(encoding="utf-8").split("\n")[0].split()]
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")
    saida = processo.communicate(timeout=300)[0]
    depois = list((p / ".delta-11/esteira/rodando").glob("*"))
    return processo.returncode == 0 and not depois, sorted(abertos), saida + f"\nsinal={sorted(abertos)} depois={depois}"


def o_sinal_leva_so_a_equipe_da_entrega(p: Path) -> tuple[bool, str]:
    entrou_bem, abertos, saida = quadros_no_sinal(p, "src/features/pagamentos/tela.js", "funcionalidade-pagamentos")
    return entrou_bem and abertos == ["camada-3", "funcionalidade-pagamentos"], saida


def o_sinal_da_entrega_comum_nao_leva_equipe(p: Path) -> tuple[bool, str]:
    entrou_bem, abertos, saida = quadros_no_sinal(p, "src/telas/inicio.js", "camada-3")
    return entrou_bem and abertos == ["camada-3"], saida


def sinal_do_testar_quadro(quadro: str, esperado: list[str]):
    """O `--testar-quadro` também grava o sinal: lê os quadros dele enquanto o teste está parado, com as equipes carrinho e agenda abertas."""
    def caso(p: Path) -> tuple[bool, str]:
        registro = com_pasta_mexida(p)
        abrir_equipes(p, "carrinho", "agenda", linha_reservada="funcionalidades testes/")
        escrever(p, "testes/rodar-pasta.sh", ESPIAR + 'if [ -n "$PULSO_SINAL" ]; then : > "$PULSO_SINAL"; while [ ! -f "$PULSO_SINAL.solto" ]; do sleep 0.1; done; fi\n')
        escrever(p, "dist/app.txt", "BOM\n")
        escrever(p, ".dependencias-instaladas", "")
        endereco = com_quadro(p, quadro)
        sinal = p.parent / f"{p.name}-sinal"
        processo = subprocess.Popen(["sh", "esteira", "front", "--testar-quadro", endereco], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, env=com_espiao({"PULSO_SINAL": str(sinal), "PULSO_REGISTRO": registro}), encoding="utf-8", errors="replace")
        limite = time.time() + 120
        while not sinal.exists() and time.time() < limite and processo.poll() is None:
            time.sleep(0.1)
        abertos = sorted(c for a in (p / ".delta-11/esteira/rodando").glob("*") for c in a.read_text(encoding="utf-8").split("\n")[0].split())
        Path(str(sinal) + ".solto").write_text("", encoding="utf-8")
        saida = processo.communicate(timeout=300)[0]
        return processo.returncode == 0 and abertos == esperado, saida + f"\nsinal={abertos}"
    return caso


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


def pasta_dita_da_copia(saida: str, nome: str) -> Path:
    """A pasta que o programa disse ter montado; sem ela, uma que não existe (o caso acusa em vez de olhar outra pasta)."""
    dita = re.search(r"^cópia de ataque pronta: (.+?) \(rode nela", saida, re.M)
    return Path(dita[1]) if dita else Path(tempfile.gettempdir()).resolve() / f"delta11-ataque-nao-montada-{nome}"


def nome_da_copia_de_ataque(quadro: str, p: Path) -> str:
    """O nome que a caixa aceita (`<quadro>-destruidor-<n>`); cada produto do ensaio tem a própria marca, e o número separa os pulsos."""
    return f"{quadro}-destruidor-{os.getpid()}"


def copia_de_ataque(p: Path) -> tuple[bool, str]:
    """A cópia de ataque do Destruidor: o último commit como repositório novo no temporário, sem o que conta como foi feito; a esteira
    entra nela pela caixa no modo de olhar, e o produto fica intacto."""
    nome = nome_da_copia_de_ataque("camada-6", p)
    caixa = ["python3", "-I", "-B", ".claude/hooks/delta-11/caixa-do-produto.py"]
    feito = subprocess.run([*caixa, "copia-de-ataque", nome], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
    copia = pasta_dita_da_copia(feito.stdout, nome)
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
                           text=True, env=com_espiao({"PULSO_SEM_ENV": "1", "PULSO_PUBLICADO": str(publicado)}), timeout=300, encoding="utf-8", errors="replace")
        la = (r.returncode, r.stdout + r.stderr)
        relato = subprocess.run([*caixa, "olhar", "relato-da-copia", nome], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
        subprocess.run([*caixa, "olhar", "apagar-copia-de-ataque", nome], cwd=p, capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
        certo = (montada and entrou(la) and git(copia if copia.exists() else p, "show", "HEAD:src/telas/inicio.js") in ("BOM ataque", "BOM")
                 and no_head(p, "src/telas/inicio.js") == "BOM\n" and not publicado.exists() and "ensaio" in la[1]
                 and relato.returncode == 0 and "ENTROU" in relato.stdout and not copia.exists())
        return certo, feito.stdout + feito.stderr + la[1]
    finally:
        shutil.rmtree(copia, ignore_errors=True)


def copia_de_ataque_sem_o_laudo(p: Path) -> tuple[bool, str]:
    """O laudo de segurança não é lido por quem ataca: mesmo posto à força no commit (um `.gitignore` mexido, um `git add -f`), ele
    não chega à cópia de ataque. Montar a cópia não usa a caixa: o caso vale também no Linux."""
    laudo = ".delta-11/laudo-de-seguranca/achados/inspetor-1.md"
    escrever(p, laudo, "achado sigiloso\n")
    git(p, "add", "-f", "--", laudo)
    git(p, "commit", "-q", "-m", "o laudo entrou no commit")
    if no_head(p, laudo) is None:
        return False, "o laudo de teste não entrou no commit: o caso não provaria nada"
    nome = nome_da_copia_de_ataque("camada-5", p)
    feito = subprocess.run(["python3", "-I", "-B", ".claude/hooks/delta-11/caixa-do-produto.py", "copia-de-ataque", nome], cwd=p,
                           capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
    copia = pasta_dita_da_copia(feito.stdout, nome)
    try:
        montada = feito.returncode == 0 and (copia / "esteira").is_file()
        levou = (copia / ".delta-11/laudo-de-seguranca").exists()
        return montada and not levou, feito.stdout + feito.stderr + ("o laudo de segurança chegou à cópia de ataque" if levou else "")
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
    if not aguardando(primeira) or not marca:
        return False, ultima(primeira[1])
    versao = marca.group(1)
    pedido = re.search(r"Pedido de revisão: (\S+\.md)", ultima(primeira[1]))
    if not pedido or versao not in (p / pedido[1]).read_text(encoding="utf-8") or arquivo not in (p / pedido[1]).read_text(encoding="utf-8"):
        return False, "a esteira não deixou o pedido de revisão com a versão e o arquivo"
    if git(p, "diff", "--name-status", *versao.split("/")) != "D\t" + arquivo:
        return False, "a versão apresentada não identifica a remoção"
    aval = "Versão aprovada: " + versao + "\n"
    escrever(p, ".delta-11/quadro/camada-3/linhas/front-1.md", aval)
    if not aguardando(esteira(p, "front", arquivo)):
        return False, "o autor aprovou a própria entrega"
    escrever(p, ".delta-11/quadro/camada-3/linhas/engine-1.md", aval)
    if not aguardando(esteira(p, "front", arquivo)):
        return False, "a aprovação de outro construtor (papel errado) valeu"
    escrever(p, ".delta-11/quadro/camada-3/linhas/inspetor-1.md", aval)
    escrever(p, arquivo, "mudança posterior\n")
    if not aguardando(esteira(p, "front", arquivo)):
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
    return (entrou(r1) and aguardando(r2) and entrou(r3) and recusou(r4, "o Inspetor devolveu"),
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
    ("equipe de funcionalidade aberta: a entrega só da pasta dela ENTROU, com a aprovação no quadro da equipe (24/12)", equipe_entrega_a_pasta_dela),
    ("equipe fechada: a mesma entrega volta à regra dos territórios e RECUSOU (24/12)", equipe_fechada_volta_aos_territorios),
    ("a entrega de uma equipe não leva o que é comum: RECUSOU e nada entra (24/12)", equipe_nao_leva_o_comum),
    ("duas equipes na mesma entrega: RECUSOU (24/12)", duas_equipes_na_mesma_entrega),
    ("equipe aberta sem a linha reservada das funcionalidades (sumida, dentro do Delta-11, com duas pastas ou com `..`): RECUSOU (24/12)", equipe_aberta_sem_a_linha_reservada),
    ("com equipes abertas, o dono do comum entrega o que é dele: ENTROU (24/12)", o_comum_entra_com_equipe_aberta),
    ("pasta de funcionalidade sem equipe aberta segue a tabela de territórios: RECUSOU (24/12)", pasta_de_funcionalidade_sem_equipe_aberta),
    ("pasta de nome parecido não é a pasta da equipe: RECUSOU (24/12)", pasta_parecida_nao_e_a_da_equipe),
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
CASOS.append(("24/12: os leitores dos manifestos de dependências de cada registro de pacotes (Rust, Go, Java, .NET, Ruby, PHP, Dart, Python e JavaScript) leem as peças, e o que não sabem ler vira item recusado", leitores_dos_manifestos_de_dependencias))
CASOS.append(("24/12: a procura de segredos reconhece os formatos de chave que faltavam (conta de serviço do Google, Azure Storage, endereço de aviso do Slack, Brevo, Mailgun, Mailchimp, Twilio com maiúsculas e chave privada em bloco), dá o nome certo e nunca devolve a chave", formatos_de_chave_que_a_procura_de_segredos_reconhece))
CASOS.append(("25/12: a procura de segredos não trava num texto grande sem quebra de linha", a_procura_de_segredos_nao_trava_em_texto_grande))
CASOS.append(("24/12: o manifesto do Rust só acrescenta peça da lista preparada, na versão exata (com o sinal de igual)", manifesto_do_rust_na_fila))
CASOS.append(("24/12: peça preparada para outro registro de pacotes, item que a esteira não sabe ler e peça buscada por git são recusados às claras", manifesto_com_peca_de_fora_do_registro))
CASOS.append(("24/12: a lista preparada antiga, sem o registro de cada peça, vale pelo registro da loja dela", lista_antiga_sem_o_registro_de_cada_peca))
CASOS.append(("24/12: manifestos de três registros de pacotes na mesma entrega são conferidos cada um contra o registro dele", manifestos_de_varios_registros_na_mesma_entrega))
CASOS.append(("pequeno recusa arquivo novo sem endereço e aceita pasta e arquivo combinados, sem separar construtores", estrutura_do_pequeno))
CASOS.append(("o `esteira` da raiz roda o programa em Python do último commit, isolado; sem ele, recusa", esteira_roda_o_programa_em_python))
CASOS.append(("`.git/config` (escrito de qualquer jeito), o caminho com `..` e o absoluto continuam recusados", caminhos_que_a_esteira_nao_leva))
CASOS.append(("o laudo de segurança posto à força no commit não chega à cópia de ataque do Destruidor", copia_de_ataque_sem_o_laudo))
CASOS.append(("a linha `publicado:` (a pasta que vai ao ar) é do formato de esteira-comandos.txt, e pô-la não pede aval", pasta_publicada_declarada))
if CAIXA_DO_MAC:  # só no Mac, fora de outra caixa: a caixa do produto prende de verdade (como no pulso da trava)
    CASOS.append(("os comandos do produto rodam presos pela caixa do produto: não gravam na pasta principal nem em .git/", presa_pela_caixa))
    CASOS.append(("a cópia de ataque do Destruidor: o último commit, sem o quadro nem o .env; a esteira entra nela pela caixa sem publicar; o relato se lê pela caixa; a cópia se apaga", copia_de_ataque))
    CASOS.append(("pela caixa do produto, nada abre app no Mac do dono (lsopen negado)", caixa_nao_abre_app))
    CASOS.append(("19/12: pela caixa, cada valor do cofre e do .env sai como `[segredo]` na tela; o código de saída fica; um programa solto não prende a caixa", caixa_mascara_os_segredos))
    CASOS.append(("app de Mac: publica no ambiente do dono que `ambiente:` declara; sem a linha, a caixa barra (ALERTA); fora dos lugares do dono, RECUSOU ensinando", ambiente_do_dono))
if CAIXA_DO_MAC or CAIXA_DO_LINUX:  # 22/12: os dois sistemas com caixa de verdade (o Windows roda o produto direto no terminal, que já é o cercado)
    CASOS.append(("22/12: o código de saída passa pela caixa do produto (0, 1 e 3), com e sem segredo no produto", caixa_devolve_o_codigo))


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
    junta = subprocess.Popen(["sh", "esteira", "front", "src/telas/inicio.js"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=com_espiao({"PULSO_SINAL": str(sinal)}), encoding="utf-8", errors="replace")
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
    for arquivo in ("src/telas/certificados/chave.pem", "src/telas/servidor.key", "src/telas/credentials.json", "src/telas/.env.producao",
                    "src/telas/servidor.pem.", "src/telas/.env "):  # o Windows ignora o ponto e o espaço do fim: ali são o `servidor.pem` e o `.env`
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


# ---------------------------------------------------------------- 28/12: na base de site, todo teste que `testes:` conta tem um comando que o roda
SPECS_DO_PLAYWRIGHT = ("tests/capturas.spec.ts", "tests/ponta-a-ponta.spec.ts")  # cada um com o seu comando: `capturas:` e `fluxo-principal:`
LUGARES_DE_TESTE = ("falha", "src/falha", "src/features/loja/falha", "tests/falha", "tests/loja/falha", "scripts/falha", "supabase/functions/aviso/falha")


def base_de_site_sem_teste_que_ninguem_roda(p: Path) -> tuple[bool, str]:
    """Um `*.spec.ts` em src/ ou em tests/ contava como teste e nenhum rodador o rodava: PASSOU com teste sem rodar (28/12)."""
    fonte = ESTEIRA_PYTHON.read_text(encoding="utf-8")  # as duas funções da esteira que decidem o que é teste, pelo texto dela
    mundo = {"re": re}
    exec(compile(fonte[fonte.index("def em_regex("):fonte.index("# ---------------------------------------------------------------- territórios, camadas, linhas")],
                 "o-que-e-teste", "exec"), mundo)
    padroes = re.search(r"(?m)^testes:(.*)$", (BASE_DA_WEB / "esteira-comandos.txt").read_text(encoding="utf-8"))[1].split()
    vite = (BASE_DA_WEB / "vite.config.ts").read_text(encoding="utf-8")
    listas = {}
    for chave in ("include", "exclude"):
        achada = re.search(r"\b%s: \[(.*?)\]" % chave, vite, re.S)
        listas[chave] = [mundo["em_regex"](g) for g in re.findall(r'"([^"]+)"', achada[1] if achada else "")]
    casa = lambda chave, arquivo: any(re.fullmatch(g, arquivo) for g in listas[chave])
    faltas = []
    for arquivo in [lugar + fim for lugar in LUGARES_DE_TESTE for fim in (".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx")] + list(SPECS_DO_PLAYWRIGHT):
        conta = mundo["e_teste"](arquivo, padroes)
        roda = arquivo in SPECS_DO_PLAYWRIGHT or (casa("include", arquivo) and not casa("exclude", arquivo))
        if not (conta and roda):
            faltas.append("%s (conta: %s, roda: %s)" % (arquivo, "sim" if conta else "não", "sim" if roda else "não"))
    return not faltas, "; ".join(faltas)


CASOS.append(("28/12: na base de site, todo `*.test` e `*.spec`, em qualquer pasta, conta como teste e tem um comando que o roda", base_de_site_sem_teste_que_ninguem_roda))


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
    r = esteira(p, "front", "src/telas/inicio.js", limite_em_segundos=900)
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
    sem_marca = esteira(p, "front", "src/telas/inicio.js", limite_em_segundos=900)
    errado = PAGINA.format(titulo="Encomendas de hoje", marca='data-tela="inicio"', link="/", botao="Nova encomenda")
    commit_por_baixo(p, {"paginas/inicio.html": errado}, "front: paginas/inicio.html\n\nEsteira: entrou")
    escrever(p, "paginas/inicio.html", errado)
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    clique = esteira(p, "front", "src/telas/inicio.js", limite_em_segundos=900)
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
CAPTURAS_DE_MENTIRA = ESPIAR + ('[ -n "$PULSO_REGISTRO" ] && echo fotografou >> "$PULSO_REGISTRO"\n'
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
    com_publicar = (aguardando(r1) and entrou(r2) and feito.count("testou") == 1 and feito.count("montou") == 2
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
    sem_publicar = (aguardando(r3) and entrou(r4) and feito_q.count("testou") == 1 and feito_q.count("montou") == 1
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
    return (aguardando(r1) and entrou(r2) and o_que_rodou(p).count("testou") == 2 and "já passaram" not in r2[1]), r2[1]


def anotacao_do_time_nao_refaz_os_testes(p: Path) -> tuple[bool, str]:
    """Entre as duas entregas só entrou uma anotação em `.delta-11/` (um commit que muda só `.delta-11/…`): a versão do código é a mesma, os testes não rodam de novo."""
    registro = str(registro_de(p))
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    r1 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    commit_por_baixo(p, {".delta-11/registro/r9.md": "registro\n"}, "registro do Delta-11")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    return (aguardando(r1) and entrou(r2) and o_que_rodou(p).count("testou") == 1 and "já passaram" in r2[1]), r2[1]


def env_mudado_roda_os_testes_de_novo(p: Path) -> tuple[bool, str]:
    """Mudou o `.env` da pasta entre as duas entregas: o resultado dos testes pode ser outro, e eles rodam de novo."""
    registro = str(registro_de(p))
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    r1 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    escrever(p, ".env", "SEGREDO_DE_TESTE=2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=registro)
    return (aguardando(r1) and entrou(r2) and o_que_rodou(p).count("testou") == 2 and "já passaram" not in r2[1]), r2[1]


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
        if not aguardando(r) or len(novas) != 1:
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
    certo = (aguardando(r1) and sem_fotos_ainda and entrou(r2) and "já passaram" in r2[1]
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
    instavel = ESPIAR + '[ -n "$PULSO_VEZES" ] && echo vez >> "$PULSO_VEZES"\n[ "$(wc -l < "$PULSO_VEZES" | tr -d " ")" -ge 2 ] && exit 0\necho "Test timeout of 30000ms exceeded."\nexit 1\n'
    com_comandos_novos(p, "", {"testes/rodar.sh": instavel})
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "front", "src/telas/inicio.js", PULSO_VEZES=str(conta))
    passou_na_segunda = entrou(r) and "ALERTA: teste instável" in r[1] and "rodo mais uma vez antes de recusar" in r[1] and conta.read_text().count("vez") == 2
    q = p.parent / (p.name + "-sempre")
    shutil.copytree(p, q, symlinks=True)
    com_comandos_novos(q, "", {"testes/rodar.sh": ESPIAR + 'echo vez >> "$PULSO_VEZES"\necho "Error: Timed out 5000ms waiting for expect"\nexit 1\n'})
    escrever(q, "src/telas/inicio.js", "BOM 3\n")
    conta_q = q.parent / (q.name + "-vezes")
    r2 = esteira(q, "front", "src/telas/inicio.js", PULSO_VEZES=str(conta_q))
    falhou_as_duas = recusou(r2, "teste vermelho") and conta_q.read_text().count("vez") == 2 and "ALERTA: teste instável" not in r2[1]
    w = p.parent / (p.name + "-defeito")
    shutil.copytree(p, w, symlinks=True)
    com_comandos_novos(w, "", {"testes/rodar.sh": ESPIAR + 'echo vez >> "$PULSO_VEZES"\necho "AssertionError: esperava 2, veio 3"\nexit 1\n'})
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
                       {"tipos-a.sh": ESPIAR + '[ -n "$PULSO_REGISTRO" ] && echo tipos-a >> "$PULSO_REGISTRO"\n',
                        "tipos-b.sh": ESPIAR + '[ -n "$PULSO_REGISTRO" ] && echo tipos-b >> "$PULSO_REGISTRO"\n! grep -q TIPO_ERRADO src/telas/inicio.js\n'})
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
    return (entrou(r1) and no_head(p, "src/telas/inicio.js") == "BOM 7\n" and aguardando(r2)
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
    return (aguardando(r1) and padronizada and principal_intacta and entrou(r2)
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
                              ("s4", "node_modules/is-odd/index.js", "module.exports = 1;\n"), ("s5", "certificado/CHAVE.PEM", "x\n")):
        nova_copia(p, n)
        escrever(p / COPIAS / n, arquivo, texto)
        escrever(p / COPIAS / n, "src/telas/nova.js", "trabalho\n")
        envelhecer(p / COPIAS / n)
    selar_a_3(p)
    r = esteira(p, "--varrer-copias")
    certo = (all((p / COPIAS / n / "src/telas/nova.js").is_file() for n in ("s1", "s2", "s3", "s4", "s5")) and ramos_guardados(p) == []
             and r[1].count("tem trabalho que não vai para o histórico") == 5 and "certificado/CHAVE.PEM é arquivo de segredo" in r[1] and "credentials.json é arquivo de segredo" in r[1]
             and "certificado/chave.pem é arquivo de segredo" in r[1] and "src/config.js, linha 1, tem" in r[1] and "node_modules/ está fora do .gitignore" in r[1]
             and "sk_live_" not in r[1] and "Nada foi gravado e a pasta ficou" in r[1]
             and all(git(p / COPIAS / n, "rev-parse", "HEAD") == git(p, "rev-parse", "HEAD") for n in ("s1", "s2", "s3", "s4", "s5")))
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


# ---------------------------------------------------------------- 24/12: só os testes da pasta da funcionalidade (`--testar-pasta`)
COMANDOS_COM_TESTAR_PASTA = (COMANDOS.replace("testes: testes/*.test.sh", "testes: testes/*.test.sh testes/**/*.test.sh")
                             + "testar-pasta: sh testes/rodar-pasta.sh\n")
RODAR_PASTA = ESPIAR + ('[ -n "$PULSO_REGISTRO" ] && echo testou-pasta >> "$PULSO_REGISTRO"\n'
               'for t in "$1"/*.test.sh; do sh "$t" || { echo "FALHOU: $t"; exit 1; }; done\necho "os testes de $1 passaram"\n')


def com_testar_pasta(p: Path) -> str:
    """O produto com a linha `testar-pasta:` e uma funcionalidade com o teste dela na própria pasta."""
    escrever(p, "esteira-comandos.txt", COMANDOS_COM_TESTAR_PASTA)
    escrever(p, "testes/rodar-pasta.sh", RODAR_PASTA)
    escrever(p, "testes/carrinho/soma.test.sh", "grep -q BOM src/telas/inicio.js\n")
    return str(registro_de(p))


def passou(resultado: tuple[int, str]) -> bool:
    return resultado[0] == 0 and ultima(resultado[1]).startswith("PASSOU:")


def reprovou(resultado: tuple[int, str], motivo: str) -> bool:
    return resultado[0] == 1 and ultima(resultado[1]).startswith("REPROVOU:") and motivo.lower() in ultima(resultado[1]).lower()


def relatos_de(p: Path, nome: str) -> list[str]:
    return [log.read_text(encoding="utf-8").rstrip().splitlines()[-1] for log in (p / ".delta-11/esteira").glob(f"{nome}-*.log")]


def testar_pasta_saiu(p: Path) -> tuple[bool, str]:
    """27/12 (conferente 1, achado 1): o `--testar-pasta` saiu da entrada; quem o chama recebe REPROVOU com o comando que ficou no lugar
    (`--testar-quadro`), sem rodar nada, e o relato não conta como entrega."""
    registro = com_testar_pasta(p)
    antes = git(p, "rev-parse", "HEAD")
    r = esteira(p, "front", "--testar-pasta", "testes/carrinho", PULSO_REGISTRO=registro)
    relatos = relatos_de(p, "front")
    certo = (reprovou(r, "o `--testar-pasta` saiu") and "--testar-quadro" in ultima(r[1]) and o_que_rodou(p) == [] and git(p, "rev-parse", "HEAD") == antes
             and len(relatos) == 1 and relatos[0].startswith("REPROVOU:") and "RECUSOU" not in r[1])
    return certo, r[1]


def bateria_uma_vez_por_funcionalidade(p: Path) -> tuple[bool, str]:
    """A medição do plano (24/12): três partes entregues em separado rodam a bateria completa três vezes; a funcionalidade inteira, entregue
    junta, roda uma vez só."""
    registro = str(registro_de(p))
    partes = (("front", "src/telas/inicio.js", "BOM 2\n"), ("front", "src/telas/velho.js", "velho 2\n"), ("vault", "banco/x.sql", "select 2;\n"))
    for nome, arquivo, texto in partes:
        escrever(p, arquivo, texto)
        aprovar_amostra(p, {arquivo: texto})
        r = esteira(p, nome, arquivo, PULSO_REGISTRO=registro)
        if not entrou(r):
            return False, r[1]
    em_separado = o_que_rodou(p).count("testou")
    registro_de(p).unlink()
    juntas = {"src/telas/inicio.js": "BOM 3\n", "src/telas/velho.js": "velho 3\n", "banco/x.sql": "select 3;\n"}
    for arquivo, texto in juntas.items():
        escrever(p, arquivo, texto)
    escrever(p, ".delta-11/quadro/camada-3/linhas/front-1.md", "Situação: trabalhando\n- Entrego junto: src/telas/inicio.js src/telas/velho.js\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/vault-1.md", "Situação: encerrado\n- Entrego junto: `banco/x.sql`\n")
    aprovar_amostra(p, juntas)
    r = esteira(p, "front,vault", *juntas, PULSO_REGISTRO=registro)
    junta = o_que_rodou(p).count("testou")
    return entrou(r) and em_separado == 3 and junta == 1, f"em separado: {em_separado}; junta: {junta}\n{r[1]}"


def pedido_de_revisao_conta_a_bateria(p: Path) -> tuple[bool, str]:
    """O Inspetor lê no pedido que a bateria completa passou na cópia limpa; no Parar do dono (a entrega que só apaga, sem testar), o pedido diz que não rodou."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    r1 = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro_de(p)))
    pedido = re.search(r"Pedido de revisão: (\S+\.md)", ultima(r1[1]))
    if not aguardando(r1) or not pedido:
        return False, r1[1]
    texto = (p / pedido[1]).read_text(encoding="utf-8")
    git(p, "checkout", "--", "src/telas/inicio.js")
    escrever(p, ".delta-11/quadro/camada-2/abertura.md", "# Abertura\n\nParar do dono: 2026-10-24\n")  # só o Parar do dono pula a bateria
    escrever(p, ".delta-11/quadro/camada-2/quadro.md", "# Quadro\n\nSituação: aberto\n")
    (p / "src/telas/velho.js").unlink()
    r2 = esteira(p, "back", "src/telas/velho.js", PULSO_REGISTRO=str(registro_de(p)))
    pedido_que_apaga = re.search(r"Pedido de revisão: (\S+\.md)", ultima(r2[1]))
    if not aguardando(r2) or not pedido_que_apaga:
        return False, r2[1]
    apaga = (p / pedido_que_apaga[1]).read_text(encoding="utf-8")
    certo = (re.search(r"^Bateria completa: passou nesta versão, na cópia limpa da esteira \(\d\d/\d\d \d\d:\d\d\): rode os testes na pasta do produto, sempre pela caixa \(`olhar <comando>`\)$", texto, re.M)
             and o_que_rodou(p).count("testou") == 1 and "Bateria completa: não rodou (a entrega só apaga arquivos): rode os testes na pasta do produto, sempre pela caixa (`olhar <comando>`)\n" in apaga)
    return bool(certo), texto + apaga


RODE = "rode os testes na pasta do produto, sempre pela caixa (`olhar <comando>`)"
NAO_RODE = "não rode a bateria de novo; pela caixa (`olhar <comando>`), só o caso de um defeito"


def pedido_de_revisao_diz_quem_roda_os_testes(p: Path) -> tuple[bool, str]:
    """A regra do Inspetor (24/12): até a Camada 4 ele roda os testes na pasta do produto; no pedido pequeno e da Camada 5 em diante, só o caso
    de um defeito. Com quadros dos dois tipos abertos, o pedido dá a condição: a esteira não sabe de qual deles é a entrega."""
    achados = []
    dos_dois = "se a entrega é de camada-3, %s; se é de outro quadro, %s" % (RODE, NAO_RODE)
    for numero, (quadros, diz) in enumerate(((["camada-3"], RODE), (["pedido-cor-do-botao"], NAO_RODE), ([], NAO_RODE), (["camada-3", "pedido-cor-do-botao"], dos_dois))):
        for quadro in quadros:
            escrever(p, f".delta-11/quadro/{quadro}/abertura.md", "# Abertura\n")
            escrever(p, f".delta-11/quadro/{quadro}/quadro.md", "# Quadro\n\nSituação: aberto\n")
        escrever(p, "src/telas/inicio.js", f"BOM {numero + 2}\n")
        r = esteira(p, "front", "src/telas/inicio.js", PULSO_REGISTRO=str(registro_de(p)))
        pedido = re.search(r"Pedido de revisão: (\S+\.md)", ultima(r[1]))
        linha = re.search(r"^Bateria completa: .*$", (p / pedido[1]).read_text(encoding="utf-8"), re.M)[0] if pedido else r[1]
        achados.append(f"{'ok' if linha.endswith('): ' + diz) else 'ERRADO'} {quadros}: {linha}")
        for quadro in quadros:
            shutil.rmtree(p / ".delta-11/quadro" / quadro)
    fonte = ESTEIRA_PYTHON.read_text(encoding="utf-8")  # a esteira é um programa (importada, ela entrega): a decisão roda sozinha, pelo texto dela
    decisao = re.search(r"^def o_inspetor_roda_os_testes\(.*?(?=^\S)", fonte, re.M | re.S)
    if not decisao:
        return False, "a esteira não tem a decisão o_inspetor_roda_os_testes"
    lugar: dict = {"re": re}
    exec(decisao[0], lugar)
    for nomes, da_base in ((["camada-1"], "tudo"), (["camada-2-r3"], "tudo"), (["camada-4-r1"], "tudo"), (["camada-3-4"], "tudo"), (["camada-3-4-r2"], "tudo"),
                           (["camada-5"], ""), (["camada-5-r1", "funcionalidade-agenda"], ""), (["camada-6"], ""), (["camada-7"], ""), (["camada-12"], ""),
                           (["camada-4-5"], ""), (["camada-3-6"], ""), (["camada-4-5-r1"], ""),
                           (["camada-4", "camada-5"], "camada-4"), (["camada-6", "camada-4-r1"], "camada-4-r1"), (["camada-2-r1", "camada-4-r1", "camada-6"], "camada-2-r1 ou camada-4-r1"),
                           (["camada-4-r1", "camada-5", "funcionalidade-a"], "camada-4-r1"), (["camada-4-5", "camada-3"], "camada-3")):
        certa = RODE if da_base == "tudo" else NAO_RODE if not da_base else "se a entrega é de %s, %s; se é de outro quadro, %s" % (da_base, RODE, NAO_RODE)
        disse = lugar["o_inspetor_roda_os_testes"](nomes)
        achados.append(f"{'ok' if disse == certa else 'ERRADO'} pelo nome {nomes}: {disse}")
    return all(a.startswith("ok") for a in achados), "\n".join(achados)


CASOS.append(("27/12: o `--testar-pasta` saiu: quem o chama recebe REPROVOU com o `--testar-quadro` no lugar, sem rodar nada, e o relato não conta como entrega", testar_pasta_saiu))
CASOS.append(("24/12 (a medição): três partes entregues em separado rodam a bateria completa três vezes; a funcionalidade inteira entregue junta roda uma", bateria_uma_vez_por_funcionalidade))
CASOS.append(("26/12: com camada de 1 a 4 aberta, o pedido manda o Inspetor rodar os testes; no pedido pequeno e da Camada 5 em diante, só o caso de um defeito; com os dois tipos abertos, dá a condição", pedido_de_revisao_diz_quem_roda_os_testes))
CASOS.append(("24/12: o pedido de revisão conta ao Inspetor que a bateria completa passou na cópia limpa (e quando); no Parar do dono (a entrega que só apaga, sem testar), diz que não rodou", pedido_de_revisao_conta_a_bateria))


# ---------------------------------------------------------------- 27/12: o programa escolhe os testes pelo quadro do brief (`--testar-quadro`)
def com_quadro(p: Path, quadro: str, linha_de: str = "front") -> str:
    """O quadro do brief, aberto, com a linha do agente; devolve o endereço que vai no comando."""
    escrever(p, f".delta-11/quadro/{quadro}/abertura.md", "# Abertura\n")
    escrever(p, f".delta-11/quadro/{quadro}/quadro.md", "# Quadro\n\nSituação: aberto\n")
    escrever(p, f".delta-11/quadro/{quadro}/linhas/{linha_de}-1.md", "Situação: trabalhando\nnada falta\n")
    return f".delta-11/quadro/{quadro}"


def com_pasta_mexida(p: Path) -> str:
    """O produto com a linha `testar-pasta:`, já guardado no git, mais um teste de outra pasta que falharia; a mudança sem entregar é só a
    pasta testes/carrinho. Devolve o registro do que rodou."""
    registro = com_testar_pasta(p)
    escrever(p, "testes/parada/quebrado.test.sh", "exit 1\n")
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", "a linha testar-pasta e os testes de antes")
    escrever(p, "testes/carrinho/soma.test.sh", "grep -q BOM src/telas/inicio.js\ntrue\n")
    return registro


def testar_quadro_roda_todos(quadro: str, tambem_abertos: tuple[str, ...] = ()):
    """Camada 1 a 4, também reaberta, e a reaberta que junta uma camada até a 4 com outra de cima: todos os testes (o `testar:`), nada entra."""
    def caso(p: Path) -> tuple[bool, str]:
        registro = com_pasta_mexida(p)
        escrever(p, "dist/app.txt", "BOM\n")  # o produto já montado na pasta dele (quem constrói o roda pela caixa a cada mudança)
        escrever(p, ".dependencias-instaladas", "")
        for aberto in tambem_abertos:
            com_quadro(p, aberto, linha_de="vault")
        endereco = com_quadro(p, quadro)
        antes = git(p, "rev-parse", "HEAD")
        r = esteira(p, "front", "--testar-quadro", endereco, PULSO_REGISTRO=registro)
        relatos = relatos_de(p, "front")
        certo = (passou(r) and o_que_rodou(p) == ["testou"] and git(p, "rev-parse", "HEAD") == antes and "todos os testes" in ultima(r[1])
                 and len(relatos) == 1 and relatos[0].startswith("PASSOU:") and "ENTROU" not in r[1])
        return certo, r[1]
    return caso


def testar_quadro_roda_a_pasta_mexida(quadro: str):
    """Camada 5 em diante, `funcionalidade-<nome>` e `pedido-<nome>`: só os testes da pasta mexida (o que mudou e não entrou), pela linha `testar-pasta:`."""
    def caso(p: Path) -> tuple[bool, str]:
        registro = com_pasta_mexida(p)
        if quadro.startswith("funcionalidade-"):  # a pasta da equipe: `funcionalidades testes/` + carrinho
            escrever(p, ".delta-11/regras/enderecos.txt", "funcionalidades testes/\n")
        endereco = com_quadro(p, quadro)
        antes = git(p, "rev-parse", "HEAD")
        r = esteira(p, "front", "--testar-quadro", endereco, PULSO_REGISTRO=registro)
        certo = (passou(r) and o_que_rodou(p) == ["testou-pasta"] and "testes/carrinho" in ultima(r[1]) and git(p, "rev-parse", "HEAD") == antes)
        return certo, r[1]
    return caso


def testar_quadro_conta_so_o_que_rodou(p: Path) -> tuple[bool, str]:
    """28/12: o teste de navegador que o `testar-pasta:` deixa de fora não conta como rodado, e o PASSOU diz qual foi; o que ele roda conta."""
    com_testar_pasta(p)
    escrever(p, "esteira-comandos.txt", COMANDOS_COM_TESTAR_PASTA.replace("testes/**/*.test.sh", "testes/**/*.test.sh testes/**/*.spec.ts testes/"))
    escrever(p, "testes/rodar-pasta.sh", 'case "$1" in *roda-tambem.spec.ts) exit 0;; esac\n' + RODAR_PASTA)
    for nome in ("telas.spec.ts", "roda-tambem.spec.ts"):
        escrever(p, f"testes/carrinho/{nome}", 'import { test } from "@playwright/test";\n')
    escrever(p, "testes/carrinho/dados.json", "{}\n")  # mora na pasta dos testes (`testes/`), mas não é teste: não conta
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", "os testes de antes")
    escrever(p, "testes/carrinho/soma.test.sh", "grep -q BOM src/telas/inicio.js\ntrue\n")
    escrever(p, "dist/app.txt", "BOM\n")
    escrever(p, ".dependencias-instaladas", "")
    por_pasta = esteira(p, "front", "--testar-quadro", com_quadro(p, "camada-5"))
    todos = esteira(p, "front", "--testar-quadro", com_quadro(p, "camada-3"))
    fim_pasta, fim_todos = ultima(por_pasta[1]), ultima(todos[1])
    certo = (passou(por_pasta) and passou(todos) and "2 arquivos de teste)" in fim_pasta and "todos os testes" not in fim_todos
             and all("NÃO rodou aqui e não conta: testes/carrinho/telas.spec.ts (" in f for f in (fim_pasta, fim_todos)))
    return certo, fim_pasta + "\n" + fim_todos


CASOS.append(("28/12: o --testar-quadro não conta como rodado o teste de navegador que o `testar-pasta:` deixa de fora, e diz qual", testar_quadro_conta_so_o_que_rodou))


def testar_quadro_sem_a_linha_reprova(p: Path) -> tuple[bool, str]:
    """O produto sem a linha `testar-pasta:` continua recusado no pedido pequeno, com o pedido ao BACK; até a Camada 4 roda o `testar:`."""
    escrever(p, "testes/carrinho/soma.test.sh", "true\n")
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "pedido-cor-do-botao"), PULSO_REGISTRO=str(registro_de(p)))
    return reprovou(r, "sem a linha `testar-pasta:`") and "BACK" in ultima(r[1]) and o_que_rodou(p) == [], r[1]


def testar_quadro_inexistente_reprova(p: Path) -> tuple[bool, str]:
    registro = com_pasta_mexida(p)
    r = esteira(p, "front", "--testar-quadro", ".delta-11/quadro/camada-4", PULSO_REGISTRO=registro)
    if not reprovou(r, "não existe") or o_que_rodou(p):
        return False, r[1]
    for endereco in ("../outro/.delta-11/quadro/camada-3", "/tmp/camada-3", "src/telas", ".delta-11/quadro/camada-3/../camada-3", ".delta-11/quadro"):
        r = esteira(p, "front", "--testar-quadro", endereco, PULSO_REGISTRO=registro)
        if not reprovou(r, "") or o_que_rodou(p):
            return False, f"{endereco}: {r[1]}"
    escrever(p, ".delta-11/quadro/auditoria-1/quadro.md", "# Quadro\n")
    escrever(p, ".delta-11/quadro/auditoria-1/linhas/front-1.md", "nada falta\n")
    r = esteira(p, "front", "--testar-quadro", ".delta-11/quadro/auditoria-1", PULSO_REGISTRO=registro)
    sem_uso = esteira(p, "front", "--testar-quadro", PULSO_REGISTRO=registro)
    return reprovou(r, "não é quadro de brief") and reprovou(sem_uso, "uso: sh esteira") and o_que_rodou(p) == [], r[1]


def testar_quadro_que_junta_camadas_sem_reabrir_reprova(p: Path) -> tuple[bool, str]:
    """Só a reaberta (o `-r`) que junta uma camada até a 4 com outra de cima roda todos: `camada-4-5` (sem reabrir), `camada-4-4` e
    `camada-4-4-r1` (a mesma camada duas vezes) não são quadro de brief e REPROVAM sem rodar nada; `camada-4-5-r1` roda todos."""
    registro = com_pasta_mexida(p)
    escrever(p, "dist/app.txt", "BOM\n")
    escrever(p, ".dependencias-instaladas", "")
    for quadro in ("camada-4-5", "camada-4-4", "camada-4-4-r1"):
        r = esteira(p, "front", "--testar-quadro", com_quadro(p, quadro), PULSO_REGISTRO=registro)
        if not reprovou(r, "não é quadro de brief") or o_que_rodou(p):
            return False, f"{quadro}: {r[1]}"
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "camada-4-5-r1"), PULSO_REGISTRO=registro)
    return passou(r) and o_que_rodou(p) == ["testou"] and "todos os testes" in ultima(r[1]), r[1]


def testar_quadro_que_falha_reprova(p: Path) -> tuple[bool, str]:
    """O teste da pasta mexida que falha REPROVA (código 1), e o relato não conta como entrega recusada (o caso que era do `--testar-pasta`)."""
    registro = com_pasta_mexida(p)
    escrever(p, "testes/carrinho/soma.test.sh", "grep -q NAO-ESTA-LA src/telas/inicio.js\n")
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "pedido-cor-do-botao"), PULSO_REGISTRO=registro)
    relatos = relatos_de(p, "front")
    certo = (reprovou(r, "os testes da pasta testes/carrinho falharam") and o_que_rodou(p) == ["testou-pasta"]
             and len(relatos) == 1 and relatos[0].startswith("REPROVOU:") and "RECUSOU" not in r[1])
    return certo, r[1]


def testar_quadro_da_equipe_so_a_pasta_dela(p: Path) -> tuple[bool, str]:
    """27/12 (conferente 2, achado 2): no quadro `funcionalidade-<nome>`, só as pastas mexidas de dentro da pasta da equipe rodam; o trabalho
    pela metade de outra equipe (o teste que falha em testes/loja) e o de fora (testes/carrinho) ficam de fora. Sem a linha
    `funcionalidades <pasta>/`, REPROVA e diz o que falta, sem rodar nada."""
    registro = com_pasta_mexida(p)
    escrever(p, "testes/agenda/marca.test.sh", "true\n")
    escrever(p, "testes/loja/pela-metade.test.sh", "exit 1\n")
    endereco = com_quadro(p, "funcionalidade-agenda")
    sem_linha = esteira(p, "front", "--testar-quadro", endereco, PULSO_REGISTRO=registro)
    if not reprovou(sem_linha, "funcionalidades <pasta>/") or o_que_rodou(p):
        return False, sem_linha[1]
    escrever(p, ".delta-11/regras/enderecos.txt", "funcionalidades testes/\n")
    r = esteira(p, "front", "--testar-quadro", endereco, PULSO_REGISTRO=registro)
    certo = passou(r) and o_que_rodou(p) == ["testou-pasta"] and "testes/agenda" in ultima(r[1]) and "carrinho" not in ultima(r[1])
    return certo, r[1]


def testar_quadro_pasta_de_nome_invalido_reprova(p: Path) -> tuple[bool, str]:
    """27/12 (conferente 2, achado 3), invertido em 28/12: a pasta mexida com um sinal que a linha de comando não aceita
    nunca fica de fora num PASSOU, mesmo com outra pasta que passa; o teste dela não rodaria."""
    registro = com_pasta_mexida(p)
    escrever(p, "testes/com'aspa/x.test.sh", "exit 1\n")
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "pedido-cor-do-botao"), PULSO_REGISTRO=registro)
    return reprovou(r, "nome que a linha de comando não aceita"), r[1]


def testar_quadro_de_outro_agente_reprova(p: Path) -> tuple[bool, str]:
    registro = com_pasta_mexida(p)
    endereco = com_quadro(p, "pedido-cor-do-botao", linha_de="vault")
    r = esteira(p, "front", "--testar-quadro", endereco, PULSO_REGISTRO=registro)
    sem_linha = esteira(p, "front", "--testar-quadro", ".delta-11/quadro/camada-3", PULSO_REGISTRO=registro)
    outro = esteira(p, "inspetor", "--testar-quadro", ".delta-11/quadro/camada-3", PULSO_REGISTRO=registro)
    certo = (reprovou(r, "não é do front") and reprovou(sem_linha, "não é do front") and reprovou(outro, "quem constrói") and o_que_rodou(p) == [])
    return certo, r[1] + sem_linha[1]


CASOS.append(("27/12: `--testar-quadro` com o quadro de uma camada de 1 a 4 (camada-3) roda todos os testes, e nada entra", testar_quadro_roda_todos("camada-3")))
CASOS.append(("27/12: `--testar-quadro` com uma camada de 1 a 4 reaberta (camada-2-r1), com a Camada 5 aberta, roda todos os testes", testar_quadro_roda_todos("camada-2-r1", ("camada-5",))))
CASOS.append(("27/12: `--testar-quadro` com a reaberta que junta uma camada até a 4 com outra de cima (camada-4-5-r1) roda todos os testes", testar_quadro_roda_todos("camada-4-5-r1")))
CASOS.append(("27/12: `--testar-quadro` com a Camada 5 em diante (camada-5) roda só os testes da pasta mexida", testar_quadro_roda_a_pasta_mexida("camada-5")))
CASOS.append(("27/12: `--testar-quadro` com o quadro de uma equipe (funcionalidade-carrinho) roda só os testes da pasta mexida", testar_quadro_roda_a_pasta_mexida("funcionalidade-carrinho")))
CASOS.append(("27/12: `--testar-quadro` com um pedido pequeno (pedido-cor-do-botao) roda só os testes da pasta mexida", testar_quadro_roda_a_pasta_mexida("pedido-cor-do-botao")))
CASOS.append(("27/12: `--testar-quadro` no pedido pequeno sem a linha `testar-pasta:` REPROVA e manda pedir ao BACK", testar_quadro_sem_a_linha_reprova))
CASOS.append(("27/12: `--testar-quadro` com o teste da pasta mexida que falha REPROVA (código 1), e o relato não conta como entrega recusada", testar_quadro_que_falha_reprova))
CASOS.append(("27/12: `--testar-quadro` no quadro de uma equipe roda só as pastas mexidas de dentro da pasta dela; sem a linha `funcionalidades`, REPROVA sem rodar nada", testar_quadro_da_equipe_so_a_pasta_dela))
CASOS.append(("27/12, invertido em 28/12: `--testar-quadro` REPROVA a pasta mexida de nome que a linha de comando não aceita, mesmo com outra pasta que passa", testar_quadro_pasta_de_nome_invalido_reprova))
CASOS.append(("27/12: `--testar-quadro` com quadro inexistente, endereço fora de .delta-11/quadro/, quadro que não é de brief ou sem endereço: REPROVA, sem rodar nada", testar_quadro_inexistente_reprova))
CASOS.append(("27/12: `--testar-quadro` com camadas juntas sem reabrir (camada-4-5) ou com a mesma camada duas vezes (camada-4-4, camada-4-4-r1): REPROVA, sem rodar nada; a reaberta camada-4-5-r1 roda todos", testar_quadro_que_junta_camadas_sem_reabrir_reprova))
CASOS.append(("27/12: `--testar-quadro` com o quadro de outro agente (sem a linha de quem chama) ou chamado por quem não constrói: REPROVA, sem rodar nada", testar_quadro_de_outro_agente_reprova))


# ---------------------------------------------------------------- 28/12: os dois defeitos do `--testar-quadro` no modo "pasta mexida"
# Comando de testar pasta que desce nas subpastas, como os programas de teste de verdade fazem.
RODAR_PASTA_E_SUBPASTAS = ESPIAR + ('[ -e "$1" ] || { echo "não existe: $1"; exit 4; }\n'
                                    '[ -n "$PULSO_REGISTRO" ] && echo testou-pasta >> "$PULSO_REGISTRO"\n'
                                    'for t in $(find "$1" -name "*.test.sh" | sort); do sh "$t" || { echo "FALHOU: $t"; exit 1; }; done\n'
                                    'echo "os testes de $1 passaram"\n')


def com_tudo_guardado(p: Path, *, rodar: str = RODAR_PASTA) -> str:
    """O produto com a linha `testar-pasta:` e a mesa limpa (tudo no git). Devolve o registro do que rodou."""
    registro = com_testar_pasta(p)
    escrever(p, "testes/rodar-pasta.sh", rodar)
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", "a linha testar-pasta")
    return registro


def com_equipe_pela_metade(p: Path) -> None:
    """A equipe da loja aberta, com um teste dela que ainda falha, na mesma pasta principal."""
    escrever(p, ".delta-11/regras/enderecos.txt", "funcionalidades testes/\n")
    com_quadro(p, "funcionalidade-loja", linha_de="vault")
    escrever(p, "testes/loja/pela-metade.test.sh", "exit 1\n")


def testar_quadro_nao_roda_a_equipe_aberta(quadro: str):
    def caso(p: Path) -> tuple[bool, str]:
        registro = com_pasta_mexida(p)
        com_equipe_pela_metade(p)
        r = esteira(p, "front", "--testar-quadro", com_quadro(p, quadro), PULSO_REGISTRO=registro)
        certo = passou(r) and o_que_rodou(p) == ["testou-pasta"] and "testes/carrinho" in ultima(r[1]) and "loja" not in ultima(r[1])
        return certo, r[1]
    return caso


def testar_quadro_pasta_rasa_nao_arrasta_a_equipe(p: Path) -> tuple[bool, str]:
    """O arquivo comum mexido na pasta que guarda as equipes: rodam as pastas de fora das equipes abertas, nunca a pasta inteira."""
    registro = com_tudo_guardado(p, rodar=RODAR_PASTA_E_SUBPASTAS)
    com_equipe_pela_metade(p)
    escrever(p, "testes/apoio.txt", "comum\n")
    escrever(p, "dist/app.txt", "BOM\n")  # o teste solto b.test.sh pede o produto montado
    escrever(p, ".dependencias-instaladas", "")
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "camada-5"), PULSO_REGISTRO=registro)
    return passou(r) and o_que_rodou(p) == ["testou-pasta"] * 5 and "testes/carrinho" in ultima(r[1]) and "loja" not in ultima(r[1]), r[1]


def testar_quadro_sem_teste_no_que_mudou(quadro: str, *mudados: str):
    """O produto tem testes, mas nada do que mudou está numa pasta com teste: PASSOU, dizendo que nenhum teste rodou."""
    def caso(p: Path) -> tuple[bool, str]:
        registro = com_tudo_guardado(p)
        for arquivo in mudados:
            escrever(p, arquivo, "mudou\n")
        r = esteira(p, "front", "--testar-quadro", com_quadro(p, quadro), PULSO_REGISTRO=registro)
        return passou(r) and o_que_rodou(p) == [] and "nenhum teste rodou" in ultima(r[1]), r[1]
    return caso


def testar_quadro_produto_sem_teste_nenhum_reprova(p: Path) -> tuple[bool, str]:
    registro = com_testar_pasta(p)
    escrever(p, "esteira-comandos.txt", COMANDOS_COM_TESTAR_PASTA.replace("testes: testes/*.test.sh testes/**/*.test.sh", "testes: provas/*.prova"))
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", "nenhum arquivo do produto é teste")
    escrever(p, "src/telas/nova.js", "novo\n")
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "pedido-cor-do-botao"), PULSO_REGISTRO=registro)
    return reprovou(r, "escreva os testes") and o_que_rodou(p) == [], r[1]


def testar_quadro_so_pasta_com_teste_de_nome_invalido_reprova(p: Path) -> tuple[bool, str]:
    """Há teste no que mudou, mas ele não pôde rodar: isso nunca vira PASSOU."""
    registro = com_tudo_guardado(p)
    escrever(p, "testes/com'aspa/x.test.sh", "exit 1\n")
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "pedido-cor-do-botao"), PULSO_REGISTRO=registro)
    return reprovou(r, "") and o_que_rodou(p) == [], r[1]


def testar_quadro_da_equipe_com_o_codigo_numa_subpasta(p: Path) -> tuple[bool, str]:
    """O teste mora na pasta da equipe e o código mudado, numa subpasta sem teste: os testes da equipe rodam (e pegam o defeito)."""
    registro = com_testar_pasta(p)
    escrever(p, "testes/agenda/marca.test.sh", "grep -q CERTO testes/agenda/telas/nova.js\n")
    git(p, "add", "-A")
    git(p, "commit", "-q", "-m", "o teste da equipe")
    escrever(p, ".delta-11/regras/enderecos.txt", "funcionalidades testes/\n")
    escrever(p, "testes/agenda/telas/nova.js", "ERRADO\n")
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "funcionalidade-agenda"), PULSO_REGISTRO=registro)
    return reprovou(r, "os testes da pasta testes/agenda falharam") and o_que_rodou(p) == ["testou-pasta"], r[1]


def testar_quadro_da_equipe_sem_teste_nenhum_reprova(p: Path) -> tuple[bool, str]:
    registro = com_tudo_guardado(p)
    escrever(p, ".delta-11/regras/enderecos.txt", "funcionalidades testes/\n")
    escrever(p, "testes/agenda/telas/nova.js", "novo\n")
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "funcionalidade-agenda"), PULSO_REGISTRO=registro)
    return reprovou(r, "escreva os testes") and o_que_rodou(p) == [], r[1]


CASOS.append(("28/12: `--testar-quadro` na camada-5 não roda o teste pela metade de uma equipe aberta", testar_quadro_nao_roda_a_equipe_aberta("camada-5")))
CASOS.append(("28/12: `--testar-quadro` no pedido pequeno não roda o teste pela metade de uma equipe aberta", testar_quadro_nao_roda_a_equipe_aberta("pedido-cor-do-botao")))
CASOS.append(("28/12: `--testar-quadro` com arquivo comum na pasta que guarda as equipes não arrasta os testes da equipe aberta", testar_quadro_pasta_rasa_nao_arrasta_a_equipe))
CASOS.append(("28/12: `--testar-quadro` com só arquivo da raiz mudado (pedido) PASSOU dizendo que nenhum teste rodou", testar_quadro_sem_teste_no_que_mudou("pedido-cor-do-botao", "package.json")))
CASOS.append(("28/12: `--testar-quadro` com só arquivo da raiz mudado (camada-5) PASSOU dizendo que nenhum teste rodou", testar_quadro_sem_teste_no_que_mudou("camada-5", "package.json")))
CASOS.append(("28/12: `--testar-quadro` com só pasta sem teste mudada PASSOU dizendo que nenhum teste rodou", testar_quadro_sem_teste_no_que_mudou("pedido-cor-do-botao", "documentos/notas.md")))
CASOS.append(("28/12: `--testar-quadro` com a mesa limpa (já entregou) PASSOU dizendo que nenhum teste rodou", testar_quadro_sem_teste_no_que_mudou("pedido-cor-do-botao")))
CASOS.append(("28/12: `--testar-quadro` no produto sem teste nenhum continua REPROVANDO", testar_quadro_produto_sem_teste_nenhum_reprova))
CASOS.append(("28/12: `--testar-quadro` com o único teste mexido numa pasta de nome que a linha não aceita continua REPROVANDO", testar_quadro_so_pasta_com_teste_de_nome_invalido_reprova))
CASOS.append(("28/12: `--testar-quadro` da equipe com o código mudado numa subpasta roda os testes da pasta da equipe", testar_quadro_da_equipe_com_o_codigo_numa_subpasta))
CASOS.append(("28/12: `--testar-quadro` da equipe cuja pasta não tem teste nenhum continua REPROVANDO", testar_quadro_da_equipe_sem_teste_nenhum_reprova))


# ---------------------------------------------------------------- 28/12: o teste solto da pasta mexida nunca fica sem rodar num PASSOU (defeito A1)
MARCA_O_SOLTO = '[ -n "$PULSO_REGISTRO" ] && echo rodou-o-solto >> "$PULSO_REGISTRO"\n'


def com_solto(p: Path, teste: str, *, guardado: bool, outra_pasta: bool, rodar: str = RODAR_PASTA_E_SUBPASTAS) -> tuple[tuple[int, str], str]:
    """Equipe `loja` aberta em testes/, um arquivo comum mexido ao lado do teste solto testes/apoio.test.sh; `guardado` põe o teste no git antes."""
    registro = com_tudo_guardado(p, rodar=rodar)
    escrever(p, "dist/app.txt", "BOM\n")  # o produto montado: os testes antigos soltos em testes/ passam
    escrever(p, ".dependencias-instaladas", "")
    if not outra_pasta:
        shutil.rmtree(p / "testes/carrinho")
        git(p, "add", "-A")
        git(p, "commit", "-q", "-m", "sem o carrinho")
    if guardado:
        escrever(p, "testes/apoio.test.sh", teste)
        git(p, "add", "testes/apoio.test.sh")
        git(p, "commit", "-q", "-m", "o teste solto de antes")
    com_equipe_pela_metade(p)
    escrever(p, "testes/apoio.js", "ERRADO\n")
    if not guardado:
        escrever(p, "testes/apoio.test.sh", teste)
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "pedido-cor-do-botao"), PULSO_REGISTRO=registro)
    return r, r[1]


def testar_quadro_solto_que_falha(guardado: bool, outra_pasta: bool):
    def caso(p: Path) -> tuple[bool, str]:
        r, saida = com_solto(p, "grep -q CERTO testes/apoio.js\n", guardado=guardado, outra_pasta=outra_pasta)
        return reprovou(r, "testes/apoio.test.sh"), saida
    return caso


def testar_quadro_solto_que_passa_nunca_passa_sem_rodar(p: Path) -> tuple[bool, str]:
    r, saida = com_solto(p, MARCA_O_SOLTO, guardado=False, outra_pasta=True)
    return passou(r) and "rodou-o-solto" in o_que_rodou(p) and "loja" not in ultima(r[1]), saida


def testar_quadro_solto_com_comando_que_aceita_qualquer_caminho(p: Path) -> tuple[bool, str]:
    """O `testar-pasta:` que sai 0 sem achar nada não prova que rodou o arquivo: nunca vira PASSOU."""
    r, saida = com_solto(p, MARCA_O_SOLTO, guardado=False, outra_pasta=True, rodar=ESPIAR + "exit 0\n")
    return reprovou(r, "não roda sozinho"), saida


def testar_quadro_solto_de_nome_invalido_reprova(p: Path) -> tuple[bool, str]:
    registro = com_tudo_guardado(p, rodar=RODAR_PASTA_E_SUBPASTAS)
    com_equipe_pela_metade(p)
    escrever(p, "testes/apo'io.test.sh", "exit 1\n")
    r = esteira(p, "front", "--testar-quadro", com_quadro(p, "pedido-cor-do-botao"), PULSO_REGISTRO=registro)
    return reprovou(r, "Renomeie"), r[1]


CASOS.append(("28/12: `--testar-quadro` REPROVA pelo teste solto novo que falha, sem outra pasta com teste", testar_quadro_solto_que_falha(False, False)))
CASOS.append(("28/12: `--testar-quadro` REPROVA pelo teste solto novo que falha, com outra pasta que passa", testar_quadro_solto_que_falha(False, True)))
CASOS.append(("28/12: `--testar-quadro` REPROVA pelo teste solto já guardado que o arquivo mexido quebrou", testar_quadro_solto_que_falha(True, True)))
CASOS.append(("28/12: `--testar-quadro` roda o teste solto da pasta mexida antes de dizer PASSOU", testar_quadro_solto_que_passa_nunca_passa_sem_rodar))
CASOS.append(("28/12: `--testar-quadro` não dá PASSOU pelo teste solto com o `testar-pasta:` que aceita qualquer caminho", testar_quadro_solto_com_comando_que_aceita_qualquer_caminho))
CASOS.append(("28/12: `--testar-quadro` REPROVA o teste solto de nome que a linha de comando não aceita", testar_quadro_solto_de_nome_invalido_reprova))


# ---------------------------------------------------------------- o pedido de auditoria da camada (`sh esteira auditoria`, 25/12)
FRASE_DA_AUDITORIA = ("Leia o código inteiro em passadas por assunto (.delta-11/motor/seguranca/indice.md). "
                      "Escreva cada achado em .delta-11/laudo-de-seguranca/achados/<pasta do quadro>-<sua linha>.md (a camada-5-r1 e o inspetor-1: camada-5-r1-inspetor-1.md). Quem audita nunca corrige.")
FRASE_DO_QUE_MUDOU = ("Leia inteiro o código que mudou desde a última auditoria (git diff %s %s), em passadas por assunto (.delta-11/motor/seguranca/indice.md). "
                      "Escreva cada achado em .delta-11/laudo-de-seguranca/achados/<pasta do quadro>-<sua linha>.md (a camada-5-r1 e o inspetor-1: camada-5-r1-inspetor-1.md). Quem audita nunca corrige.")
FORA_DA_CAMADA = ("o pedido de auditoria da camada só vale com a Camada 6 ou a 7 aberta, ou numa camada reaberta depois que a Camada 6 selou "
                  "(uma camada por pasta: camada-<N> ou camada-<N>-r<n>), ou com um quadro de auditoria avulsa aberto (auditoria-<n>)")
PASTA_DOS_PEDIDOS = ".delta-11/esteira/revisao"
FOTO_DA_AUDITORIA = ".delta-11/laudo-de-seguranca/versao-auditada.json"
ACHADO_DO_INSPETOR = ".delta-11/laudo-de-seguranca/achados/inspetor-1.md"


def gravar_no_git(p: Path, mudancas: dict[str, str], mensagem: str) -> None:
    """Um commit feito com os arquivos na pasta: a mesa fica limpa."""
    for arquivo, texto in mudancas.items():
        escrever(p, arquivo, texto)
    git(p, "add", "-f", "--", *mudancas)
    git(p, "commit", "-q", "-m", mensagem)


def laudo_do_motor():
    especificacao = importlib.util.spec_from_file_location("laudo_do_pulso", MOTOR / "ganchos" / "laudo.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def quadro_com(p: Path, *abertos: str, selados: tuple[str, ...] = ()) -> None:
    """O quadro de mentira da auditoria: a Camada 3 sai, ficam abertos só os `abertos` e com o `selo.md` os `selados`."""
    escrever(p, ".delta-11/quadro/camada-3/quadro.md", "Situação: selado\n")
    (p / ".delta-11/quadro/camada-3/abertura.md").unlink(missing_ok=True)
    for pasta in (p / ".delta-11/quadro").iterdir():
        if pasta.name not in ("camada-1", "camada-2", "camada-3"):
            shutil.rmtree(pasta)
        elif (pasta / "selo.md").exists():
            (pasta / "selo.md").unlink()
    for nome in abertos:
        escrever(p, ".delta-11/quadro/%s/quadro.md" % nome, "Situação: aberto\n")
    for nome in selados:
        escrever(p, ".delta-11/quadro/%s/selo.md" % nome, "SELADO\n")


def pedidos_de_auditoria(p: Path) -> list[str]:
    return sorted(a.name for a in (p / PASTA_DOS_PEDIDOS).glob("auditoria-*.md"))


def nada_gravado(p: Path) -> bool:
    return pedidos_de_auditoria(p) == [] and not (p / FOTO_DA_AUDITORIA).exists()


def ler_o_pedido(p: Path) -> str:
    """O texto do pedido da conta de agora."""
    conta = laudo_do_motor().versao_do_produto(p, "HEAD")
    return (p / PASTA_DOS_PEDIDOS / ("auditoria-%s.md" % conta[:12])).read_text(encoding="utf-8")


def lista_do_pedido(texto: str) -> list[str]:
    return [linha[2:] for linha in texto.splitlines() if linha.startswith("- ")]


def auditoria_grava_o_pedido(p: Path) -> tuple[bool, str]:
    quadro_com(p, "camada-6")
    escrever(p, ACHADO_DO_INSPETOR, "nada achei\n")
    cabeca, antes = git(p, "rev-parse", "HEAD"), git(p, "status", "--porcelain")
    codigo, s = esteira(p, "auditoria")
    conta = laudo_do_motor().versao_do_produto(p, "HEAD")
    relativo = "%s/auditoria-%s.md" % (PASTA_DOS_PEDIDOS, conta[:12])
    if codigo != 0 or ultima(s) != "MOSTROU: nada entrou; pedido de auditoria em " + relativo:
        return False, s
    texto = ler_o_pedido(p)
    lista = lista_do_pedido(texto)
    produto = [a for a in git(p, "ls-tree", "-r", "--name-only", "HEAD").splitlines()
               if not a.startswith((".delta-11/", ".claude/")) and a not in ("CLAUDE.md", "esteira", ".gitignore")]
    foto = json.loads((p / FOTO_DA_AUDITORIA).read_text(encoding="utf-8"))
    certo = (texto == "# Pedido de auditoria da camada\n\nVersão: %s\nArquivos:\n%s\n\n%s\n" % (
                 cabeca, "\n".join("- " + a for a in lista), FRASE_DA_AUDITORIA)
             and set(produto) <= set(lista) and "esteira-comandos.txt" in lista and "src/telas/inicio.js" in lista
             and not [a for a in lista if a.startswith((".delta-11/", ".claude/")) or a in ("CLAUDE.md", "esteira", ".gitignore")]
             and git(p, "rev-parse", "HEAD") == cabeca and git(p, "status", "--porcelain") == antes
             and foto["versao"] == conta and "achados/inspetor-1.md" in foto["achados_no_pedido"])
    return certo, s + texto + json.dumps(foto)


def auditoria_na_mesma_versao(p: Path) -> tuple[bool, str]:
    """Mesma conta: o mesmo arquivo de pedido (com o commit de agora) e a foto do primeiro; conta nova: pedido e foto novos."""
    quadro_com(p, "camada-6")
    esteira(p, "auditoria")
    conta = laudo_do_motor().versao_do_produto(p, "HEAD")
    foto = (p / FOTO_DA_AUDITORIA).read_text(encoding="utf-8")
    pedidos = pedidos_de_auditoria(p)
    escrever(p, ACHADO_DO_INSPETOR, "achado depois do pedido\n")
    segundo = esteira(p, "auditoria")
    igual = segundo[0] == 0 and pedidos_de_auditoria(p) == pedidos and (p / FOTO_DA_AUDITORIA).read_text(encoding="utf-8") == foto
    gravar_no_git(p, {".claude/hooks/delta-11/nota.txt": "motor novo\n", "CLAUDE.md": "outro\n"}, "motor")
    terceiro = esteira(p, "auditoria")
    so_motor = (terceiro[0] == 0 and pedidos_de_auditoria(p) == pedidos and (p / FOTO_DA_AUDITORIA).read_text(encoding="utf-8") == foto
                and "Versão: %s\n" % git(p, "rev-parse", "HEAD") in ler_o_pedido(p))
    gravar_no_git(p, {"src/telas/inicio.js": "outra versão\n"}, "produto")
    quarto = esteira(p, "auditoria")
    nova = laudo_do_motor().versao_do_produto(p, "HEAD")
    dado = json.loads((p / FOTO_DA_AUDITORIA).read_text(encoding="utf-8"))
    mudou = (quarto[0] == 0 and nova != conta and len(pedidos_de_auditoria(p)) == 2 and "auditoria-%s.md" % nova[:12] in pedidos_de_auditoria(p)
             and dado["versao"] == nova and "achados/inspetor-1.md" in dado["achados_no_pedido"])
    return igual and so_motor and mudou, "%s %s %s\n%s%s%s" % (igual, so_motor, mudou, segundo[1], terceiro[1], quarto[1])


def auditoria_com_mudanca_nao_entregue(p: Path) -> tuple[bool, str]:
    quadro_com(p, "camada-6")
    escrever(p, "src/telas/inicio.js", "mudado e não entregue\n")
    escrever(p, "src/telas/nova.js", "nova\n")
    r = esteira(p, "auditoria")
    certo = (recusou(r, "há mudança do produto ainda não entregue (2 arquivo(s)); veja com `sh esteira cronos --na-mesa` e entregue antes de pedir a auditoria")
             and nada_gravado(p))
    return certo, r[1]


def auditoria_so_com_mudanca_de_fora_do_produto(p: Path) -> tuple[bool, str]:
    quadro_com(p, "camada-6")
    escrever(p, ".claude/hooks/delta-11/__pycache__/x.pyc", "x\n")
    escrever(p, ".mcp.json", "{}\n")
    escrever(p, "referencias/print.txt", "x\n")
    escrever(p, ".agents/nota.md", "x\n")
    escrever(p, ".gitignore", ARQUIVOS[".gitignore"] + "outra/\n")
    r = esteira(p, "auditoria")
    return r[0] == 0 and len(pedidos_de_auditoria(p)) == 1, r[1]


def auditoria_sem_o_programa_do_laudo(p: Path) -> tuple[bool, str]:
    quadro_com(p, "camada-6")
    git(p, "rm", "-q", ".claude/hooks/delta-11/laudo.py")
    git(p, "commit", "-q", "-m", "sem o laudo")
    r = esteira(p, "auditoria")
    mesa = esteira(p, "cronos", "--na-mesa")
    certo = recusou(r, "falta o programa do laudo (.claude/hooks/delta-11/laudo.py)") and "instalar.py --atualizar <pasta do produto>" in r[1] and nada_gravado(p) and mesa[0] == 0
    return certo, r[1] + mesa[1]


def aceita_a_auditoria(abertos: tuple[str, ...], selados: tuple[str, ...]):
    def caso(p: Path) -> tuple[bool, str]:
        quadro_com(p, *abertos, selados=selados)
        r = esteira(p, "auditoria")
        return r[0] == 0 and ultima(r[1]).startswith("MOSTROU: nada entrou; pedido de auditoria em " + PASTA_DOS_PEDIDOS + "/auditoria-") and len(pedidos_de_auditoria(p)) == 1, r[1]
    return caso


def recusa_a_auditoria(abertos: tuple[str, ...], selados: tuple[str, ...]):
    def caso(p: Path) -> tuple[bool, str]:
        quadro_com(p, *abertos, selados=selados)
        r = esteira(p, "auditoria")
        return recusou(r, FORA_DA_CAMADA) and nada_gravado(p), r[1]
    return caso


def auditoria_sem_commit_e_com_palavra_a_mais(p: Path) -> tuple[bool, str]:
    quadro_com(p, "camada-6")
    a_mais = esteira(p, "auditoria", "x")
    certo = recusou(a_mais, "uso: sh esteira auditoria (sozinho, na raiz)") and nada_gravado(p)
    shutil.rmtree(p / ".git")
    git(p, "init", "-q", "-b", "main")
    sem = esteira(p, "auditoria")
    certo = certo and recusou(sem, "não há versão entregue para auditar") and "o repositório não tem commit" not in sem[1] and nada_gravado(p)
    return certo, a_mais[1] + sem[1]


def auditoria_sem_poder_tirar_a_foto(p: Path) -> tuple[bool, str]:
    if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
        return True, "pulado neste sistema: não dá para tirar a permissão de leitura de uma pasta"
    quadro_com(p, "camada-6")
    achados = p / ".delta-11/laudo-de-seguranca/achados"
    achados.mkdir(parents=True)
    achados.chmod(0)
    try:
        r = esteira(p, "auditoria")
    finally:
        achados.chmod(0o755)
    certo = recusou(r, "não consegui gravar o pedido de auditoria (PermissionError: ") and "Traceback" not in r[1] and nada_gravado(p)
    return certo, r[1]


def depois_do_lancamento(p: Path) -> str:
    """O primeiro pedido (antes do lançamento), o laudo dele escrito à mão, o lançamento (6 e 7 seladas, 7 reaberta) e a entrega do que mudou.
    Devolve o commit da primeira auditoria."""
    quadro_com(p, "camada-6")
    gravar_no_git(p, {"src/telas/velha.js": "velha\n", "src/telas/igual.js": "igual\n"}, "antes da auditoria")
    antigo = git(p, "rev-parse", "HEAD")
    esteira(p, "auditoria")
    escrever(p, ".delta-11/laudo-de-seguranca/laudo.json", json.dumps({"versao": laudo_do_motor().versao_do_produto(p, "HEAD")}))
    quadro_com(p, "camada-7-r1", selados=("camada-6", "camada-7"))
    git(p, "rm", "-q", "src/telas/velha.js")
    gravar_no_git(p, {"src/telas/inicio.js": "mudado\n", "src/telas/criada.js": "criada\n", ".claude/hooks/delta-11/nota.txt": "motor\n"}, "depois do lançamento")
    return antigo


def auditoria_do_que_mudou(p: Path) -> tuple[bool, str]:
    antigo = depois_do_lancamento(p)
    r = esteira(p, "auditoria")
    cabeca = git(p, "rev-parse", "HEAD")
    texto = ler_o_pedido(p) if r[0] == 0 else ""
    esperado = "# Pedido de auditoria da camada\n\nVersão: %s\nDesde: %s\nArquivos:\n- src/telas/criada.js\n- src/telas/inicio.js\n\n%s\n" % (
        cabeca, antigo, FRASE_DO_QUE_MUDOU % (antigo, cabeca))
    return texto == esperado, r[1] + texto


def pedido_inteiro_depois(mexer):
    """Falta uma das quatro peças (`mexer` a tira): o pedido volta a ser o inteiro, sem `Desde:`, sem erro."""
    def caso(p: Path) -> tuple[bool, str]:
        depois_do_lancamento(p)
        mexer(p)
        r = esteira(p, "auditoria")
        texto = ler_o_pedido(p) if r[0] == 0 else ""
        certo = (r[0] == 0 and "Traceback" not in r[1] and "Desde:" not in texto and FRASE_DA_AUDITORIA in texto
                 and {"src/telas/igual.js", "src/telas/inicio.js", "src/telas/criada.js", "esteira-comandos.txt"} <= set(lista_do_pedido(texto)))
        return certo, r[1] + texto
    return caso


def escrever_o_laudo(texto: str):
    return lambda p: escrever(p, ".delta-11/laudo-de-seguranca/laudo.json", texto)


def mexer_no_pedido_velho(p: Path, apagar: bool) -> None:
    for velho in (p / PASTA_DOS_PEDIDOS).glob("auditoria-*.md"):
        if apagar:
            velho.unlink()
        else:
            velho.write_text(re.sub(r"Versão: [0-9a-f]{40}", "Versão: " + "f" * 40, velho.read_text(encoding="utf-8")), encoding="utf-8")


def auditoria_so_com_arquivo_apagado(p: Path) -> tuple[bool, str]:
    quadro_com(p, "camada-6")
    gravar_no_git(p, {"src/telas/velha.js": "velha\n"}, "antes")
    esteira(p, "auditoria")
    escrever(p, ".delta-11/laudo-de-seguranca/laudo.json", json.dumps({"versao": laudo_do_motor().versao_do_produto(p, "HEAD")}))
    quadro_com(p, "camada-7-r1", selados=("camada-6", "camada-7"))
    git(p, "rm", "-q", "src/telas/velha.js")
    git(p, "commit", "-q", "-m", "apagado")
    r = esteira(p, "auditoria")
    texto = ler_o_pedido(p) if r[0] == 0 else ""
    return "Desde:" not in texto and FRASE_DA_AUDITORIA in texto and "src/telas/inicio.js" in lista_do_pedido(texto), r[1] + texto


def auditoria_com_o_laudo_da_versao_de_agora(p: Path) -> tuple[bool, str]:
    quadro_com(p, "camada-7-r1", selados=("camada-6", "camada-7"))
    esteira(p, "auditoria")
    escrever(p, ".delta-11/laudo-de-seguranca/laudo.json", json.dumps({"versao": laudo_do_motor().versao_do_produto(p, "HEAD")}))
    r = esteira(p, "auditoria")
    texto = ler_o_pedido(p) if r[0] == 0 else ""
    return "Desde:" not in texto and FRASE_DA_AUDITORIA in texto, r[1] + texto


# O git de mentira da entrega no meio (rodada de correção 1, 25/12): passa tudo ao git de verdade e, uma vez só, no `git status` da mesa (que vem
# depois da conta da versão), entrega por baixo um arquivo do produto, como um Construtor que entra enquanto a esteira confere.
GIT_QUE_ENTREGA_NO_MEIO = ('#!/bin/sh\n'
                           'if [ "$1" = status ] && [ "$4" = --untracked-files=all ] && [ ! -f "@MARCA@" ]; then\n'
                           '  : > "@MARCA@"\n'
                           '  printf "entrou no meio\\n" > src/telas/inicio.js\n'
                           '  "@GIT@" add -- src/telas/inicio.js >/dev/null 2>&1\n'
                           '  "@GIT@" commit -q -m "uma entrega no meio" >/dev/null 2>&1\n'
                           'fi\n'
                           'exec "@GIT@" "$@"\n')


def auditoria_com_entrega_no_meio(p: Path) -> tuple[bool, str]:
    """Uma entrega entra depois da conta da versão e antes do pedido: a esteira recusa e não grava pedido (a foto pode ficar: sem pedido, não estraga)."""
    quadro_com(p, "camada-6")
    pasta_do_git = p.parent / f"git-{p.name}"
    pasta_do_git.mkdir()
    marca = pasta_do_git / "entregou"
    (pasta_do_git / "git").write_text(GIT_QUE_ENTREGA_NO_MEIO.replace("@MARCA@", str(marca)).replace("@GIT@", shutil.which("git") or "git"), encoding="utf-8")
    (pasta_do_git / "git").chmod(0o755)
    antes = git(p, "rev-parse", "HEAD")
    r = esteira(p, "auditoria", PATH=f"{pasta_do_git}{os.pathsep}{os.environ.get('PATH', '')}")
    certo = (recusou(r, "uma entrega entrou no meio do pedido de auditoria") and "rode `sh esteira auditoria` de novo" in r[1]
             and marca.is_file() and git(p, "rev-parse", "HEAD") != antes and pedidos_de_auditoria(p) == [])
    return certo, r[1]


def com_o_indice_quebrado(p: Path) -> None:
    """O `.git/index` com lixo: o `git status` sai 128 (o `ls-tree` do último commit não lê o índice, e a conta da versão segue)."""
    (p / ".git" / "index").write_bytes(b"lixo, nao e um indice do git\n")


def auditoria_com_o_git_status_quebrado(p: Path) -> tuple[bool, str]:
    quadro_com(p, "camada-6")
    com_o_indice_quebrado(p)
    r = esteira(p, "auditoria")
    return recusou(r, "a esteira não conseguiu ver a mesa: o `git status` falhou (") and nada_gravado(p), r[1]


def na_mesa_com_o_git_status_quebrado(p: Path) -> tuple[bool, str]:
    com_o_indice_quebrado(p)
    r = esteira(p, "cronos", "--na-mesa")
    return (recusou(r, "a esteira não conseguiu ver a mesa: o `git status` falhou (") and "Nada parado na mesa" not in r[1]
            and "não consegui ler a mesa (Recusa" not in r[1]), r[1]


def contar_na_mesa_com_o_git_status_quebrado(p: Path) -> tuple[bool, str]:
    com_o_indice_quebrado(p)
    r = esteira(p, "--contar-na-mesa")
    linhas = [l for l in r[1].splitlines() if l.strip()]
    certo = (len(linhas) == 1 and linhas[0].startswith("- A esteira não conseguiu ver a mesa: o `git status` falhou (")
             and linhas[0].endswith(". Se repetir, ATLAS, conte ao dono: é defeito do Delta-11, não do produto."))
    return certo, r[1]


def auditoria_com_arquivo_apagado_nao_entregue(p: Path) -> tuple[bool, str]:
    quadro_com(p, "camada-6")
    (p / "src/telas/inicio.js").unlink()
    r = esteira(p, "auditoria")
    return recusou(r, "há mudança do produto ainda não entregue (1 arquivo(s))") and nada_gravado(p), r[1]


def auditoria_com_trabalho_parado_por_reaberta(p: Path) -> tuple[bool, str]:
    """A Camada 6 selada e a Camada 1 reaberta, com o trabalho parado na foto dela: só a conta do `na_foto` o vê (nenhum território o pega)."""
    quadro_com(p, selados=("camada-6",))
    com_trabalho_parado(p, {"src/telas/inicio.js": "parado pela reaberta\n"})
    r = esteira(p, "auditoria")
    return recusou(r, "há mudança do produto ainda não entregue (1 arquivo(s))") and nada_gravado(p), r[1]


def auditoria_carrega_o_laudo_uma_vez(p: Path) -> tuple[bool, str]:
    """O `laudo.py` do produto anota cada vez que é carregado: um comando, uma carga."""
    quadro_com(p, "camada-6")
    contador = p.parent / f"cargas-{p.name}.txt"
    laudo = p / ".claude/hooks/delta-11/laudo.py"
    with open(laudo, "a", encoding="utf-8", newline="\n") as arquivo:
        arquivo.write("\nopen(%r, \"a\", encoding=\"utf-8\").write(\"carregado\\n\")\n" % str(contador))
    r = esteira(p, "auditoria")
    cargas = contador.read_text(encoding="utf-8").splitlines() if contador.is_file() else []
    return r[0] == 0 and cargas == ["carregado"], r[1] + "cargas: %d" % len(cargas)


CASOS.append(("`sh esteira auditoria` com a Camada 6 aberta grava o pedido com os arquivos do produto e fixa a versão auditada; nada entra no git", auditoria_grava_o_pedido))
CASOS.append(("Auditoria: na mesma conta, o mesmo pedido e a mesma foto (mudança só do motor não muda a conta); mudança do produto faz pedido e foto novos", auditoria_na_mesma_versao))
CASOS.append(("Auditoria recusada com mudança do produto não entregue; nada gravado", auditoria_com_mudanca_nao_entregue))
CASOS.append(("Auditoria aceita quando o que sobra na pasta é do motor, de referencias/, .agents/, .mcp.json ou .gitignore", auditoria_so_com_mudanca_de_fora_do_produto))
CASOS.append(("Auditoria sem o laudo.py instalado recusa dizendo o que falta; o resto da esteira funciona", auditoria_sem_o_programa_do_laudo))
for abertos, selados in ((("camada-6",), ()), (("camada-6-r1",), ()), (("camada-7",), ()), (("camada-7-r1",), ()),
                         (("camada-5-r1",), ("camada-6",)), (("camada-3-r1",), ("camada-6-r1",)),
                         (("auditoria-1",), ()), (("auditoria-12",), ())):
    CASOS.append(("Auditoria aceita com %s aberta%s" % (abertos[0], " e %s selada" % selados[0] if selados else ""), aceita_a_auditoria(abertos, selados)))
for abertos, selados in ((("camada-5",), ()), (("camada-5-r1",), ()), (("camada-6-7",), ()), (("camada-5-6-r1",), ()), (("camada-4-7-r1",), ()), (("pedido-x",), ()),
                         (("camada-5",), ("camada-6",)), (("camada-6-7",), ("camada-6",)), (("camada-5-6-r1",), ("camada-6",)), (("camada-4-7-r1",), ("camada-6",)),
                         (("pedido-x",), ("camada-6",)), (("camada-3-r1",), ("camada-5-6",)), ((), ("camada-6",)),
                         (("camada-60",), ()), (("camada-6-r0",), ()), (("camada-60",), ("camada-6",)), (("camada-6-r0",), ("camada-6",)),
                         (("auditoria-0",), ()), (("auditoria-x",), ()), (("auditoria-1-r1",), ()), (("auditoria-",), ()), ((), ("auditoria-1",))):
    CASOS.append(("Auditoria recusada fora da camada: aberto %s, selado %s" % (abertos or "nada", selados or "nada"), recusa_a_auditoria(abertos, selados)))
CASOS.append(("Auditoria com palavra a mais recusa com o uso; sem commit, diz que não há versão entregue", auditoria_sem_commit_e_com_palavra_a_mais))
CASOS.append(("Auditoria: sem poder tirar a foto dos achados, recusa em palavras e não grava o pedido", auditoria_sem_poder_tirar_a_foto))
CASOS.append(("Depois do lançamento, o pedido lista só o que mudou desde a última auditoria (`Desde:`)", auditoria_do_que_mudou))
for nome, mexer in (("Camada 7 aberta sem estar selada", lambda p: (p / ".delta-11/quadro/camada-7/selo.md").unlink()),
                    ("laudo.json sem a versão", escrever_o_laudo("{}")),
                    ("laudo.json com a versão torta", escrever_o_laudo(json.dumps({"versao": "../x"}))),
                    ("laudo.json quebrado", escrever_o_laudo("{")),
                    ("laudo.json que não é objeto", escrever_o_laudo("[1]")),
                    ("sem o pedido antigo", lambda p: mexer_no_pedido_velho(p, True)),
                    ("pedido antigo com um commit que o git não conhece", lambda p: mexer_no_pedido_velho(p, False))):
    CASOS.append(("Depois do lançamento, %s: o pedido volta a ser o inteiro" % nome, pedido_inteiro_depois(mexer)))
CASOS.append(("Desde a auditoria só um arquivo do produto foi apagado: o pedido é o inteiro", auditoria_so_com_arquivo_apagado))
CASOS.append(("laudo.json da mesma conta de agora: o pedido é o inteiro", auditoria_com_o_laudo_da_versao_de_agora))
CASOS.append(("Auditoria recusada quando uma entrega entra no meio do pedido (a conta da versão muda): nenhum pedido gravado", auditoria_com_entrega_no_meio))
CASOS.append(("Auditoria recusada quando o `git status` falha (o índice quebrado), sem gravar nada", auditoria_com_o_git_status_quebrado))
CASOS.append(("`--na-mesa` com o `git status` quebrado recusa com o motivo, nunca diz que a mesa está limpa", na_mesa_com_o_git_status_quebrado))
CASOS.append(("`--contar-na-mesa` com o `git status` quebrado dá uma linha do aviso de abertura dizendo que não viu a mesa", contar_na_mesa_com_o_git_status_quebrado))
CASOS.append(("Auditoria recusada com um arquivo do produto apagado e não entregue", auditoria_com_arquivo_apagado_nao_entregue))
CASOS.append(("Auditoria recusada com o trabalho parado pela reaberta (a foto dela), com a Camada 6 selada", auditoria_com_trabalho_parado_por_reaberta))
CASOS.append(("Auditoria carrega o laudo.py uma vez só no comando", auditoria_carrega_o_laudo_uma_vez))


# ---------------------------------------------------------------- a entrega que só espera o Inspetor (26/12)
def relatos_novos(p: Path, antes: set[Path]) -> list[Path]:
    return sorted(set((p / ".delta-11/esteira").glob("*.log")) - antes)


def so_a_espera_do_inspetor_muda_de_palavra(p: Path) -> tuple[bool, str]:
    """A entrega aprovada em tudo que só espera o Inspetor termina em AGUARDANDO REVISÃO, na tela e no relato, com o pedido e a versão, sem linha de
    RECUSOU, e nada entra. O teste vermelho e a devolução de pé continuam RECUSOU."""
    antes, relatos = git(p, "rev-parse", "HEAD"), set((p / ".delta-11/esteira").glob("*.log"))
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    novos = relatos_novos(p, relatos)
    linhas = [l for l in novos[0].read_text(encoding="utf-8").splitlines() if l.strip()] if len(novos) == 1 else [""]
    frase = re.fullmatch(r"AGUARDANDO REVISÃO: nada entrou ainda; falta a revisão do Inspetor desta versão\. Pedido de revisão: (\S+\.md) "
                         r"\(o CRONOS o entrega ao Inspetor\)\. Versão para conferir: ([0-9a-f]+/[0-9a-f]+)", ultima(espera[1]))
    certo = (aguardando(espera) and frase is not None and frase[2] in (p / frase[1]).read_text(encoding="utf-8")
             and linhas[-1] == ultima(espera[1]) and not any(l.startswith("RECUSOU") for l in linhas)
             and git(p, "rev-parse", "HEAD") == antes and not git(p, "diff", "--cached", "--name-only")
             and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM 2\n")
    escrever(p, ".delta-11/quadro/camada-3/linhas/inspetor-1.md", "Devolver para correção: src/telas/inicio.js\n")
    devolvida = esteira(p, "front", "src/telas/inicio.js")
    (p / ".delta-11/quadro/camada-3/linhas/inspetor-1.md").unlink()
    escrever(p, "src/telas/inicio.js", "RUIM\n")
    vermelha = esteira(p, "front", "src/telas/inicio.js")
    return (certo and recusou(devolvida, "o Inspetor devolveu para correção") and recusou(vermelha, "teste vermelho")
            and git(p, "rev-parse", "HEAD") == antes), "\n".join(ultima(r[1]) for r in (espera, devolvida, vermelha))


def copia_isolada_fica_enquanto_espera_o_inspetor(p: Path) -> tuple[bool, str]:
    """Entrega com `--copia` sem aprovação: AGUARDANDO REVISÃO, nada entra, a pasta principal não muda e a cópia continua no lugar, com o trabalho."""
    candidata(p, "c1", {"src/telas/inicio.js": "BOM da candidata\n", ".delta-11/quadro/camada-3/linhas/front-1.md": "Situação: encerrado\n"})
    antes = git(p, "rev-parse", "HEAD")
    r = esteira(p, "front", "--copia", ".claude/worktrees/c1")
    return (aguardando(r) and git(p, "rev-parse", "HEAD") == antes and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM\n"
            and (p / ".claude/worktrees/c1/src/telas/inicio.js").read_text(encoding="utf-8") == "BOM da candidata\n"
            and "worktrees/c1" in git(p, "worktree", "list")), r[1]


def fim_visto_por_quem_atualiza(p: Path, relatos: set[Path]) -> tuple[bool, str]:
    """`o_que_esta_pela_metade` (instalar.py) sobre o relato de verdade que a esteira acabou de gravar: inteiro, não é entrega sem fim; o mesmo
    relato cortado antes do veredito é."""
    especificacao = importlib.util.spec_from_file_location("instalar_do_pulso", MOTOR / "ferramentas" / "instalar.py")
    instalar = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(instalar)
    novos = relatos_novos(p, relatos)
    if len(novos) != 1:
        return False, f"{len(novos)} relatos novos"
    inteiro = "\n".join(instalar.o_que_esta_pela_metade(p))
    linhas = [l for l in novos[0].read_text(encoding="utf-8").splitlines() if l.strip()]
    novos[0].write_text("\n".join(linhas[:-1]) + "\n", encoding="utf-8")
    cortado = "\n".join(instalar.o_que_esta_pela_metade(p))
    return ("Mudanças do produto" in inteiro and "Entregas sem fim" not in inteiro
            and "Entregas sem fim (o relato foi cortado, sem a resposta final): " + novos[0].name in cortado), inteiro + "\n---\n" + cortado


def quem_atualiza_nao_chama_a_espera_de_entrega_sem_fim(p: Path) -> tuple[bool, str]:
    relatos = set((p / ".delta-11/esteira").glob("*.log"))
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    r = esteira(p, "front", "src/telas/inicio.js")
    return fim_visto_por_quem_atualiza(p, relatos) if aguardando(r) else (False, r[1])


def quem_atualiza_nao_chama_o_testar_pasta_que_passa_de_entrega_sem_fim(p: Path) -> tuple[bool, str]:
    registro = com_pasta_mexida(p)
    endereco, relatos = com_quadro(p, "pedido-cor-do-botao"), set((p / ".delta-11/esteira").glob("*.log"))
    r = esteira(p, "front", "--testar-quadro", endereco, PULSO_REGISTRO=registro)
    return fim_visto_por_quem_atualiza(p, relatos) if passou(r) else (False, r[1])


def quem_atualiza_nao_chama_o_testar_pasta_que_reprova_de_entrega_sem_fim(p: Path) -> tuple[bool, str]:
    registro = com_pasta_mexida(p)
    escrever(p, "testes/carrinho/soma.test.sh", "grep -q NAO-ESTA-LA src/telas/inicio.js\n")
    endereco, relatos = com_quadro(p, "pedido-cor-do-botao"), set((p / ".delta-11/esteira").glob("*.log"))
    r = esteira(p, "front", "--testar-quadro", endereco, PULSO_REGISTRO=registro)
    return fim_visto_por_quem_atualiza(p, relatos) if reprovou(r, "os testes da pasta testes/carrinho falharam") else (False, r[1])


def o_relato_diz_o_modo_que_nao_e_entrega(p: Path) -> tuple[bool, str]:
    """O relato do que não é entrega diz o modo na segunda linha, entre ou recuse: a conferência não o soma. O da entrega não diz, nem o da
    entrega que também descarta cópias. Sem o nome de quem chama, a resposta é a mesma recusa, e só o que não é entrega diz o modo."""
    registro, vistos = com_testar_pasta(p), []
    sem_nome = "RECUSOU: o primeiro é o nome de quem entrega: sh esteira <nome> <arquivos>"
    for modo, args in (("--nova-copia", ("cronos", "--nova-copia", "c1")), ("--nova-copia", ("cronos", "--nova-copia", "a b")),
                       ("--nova-copia", ("cronos", "--nova-copia", "c2")), ("--retomar", ("cronos", "--retomar", "guardado/nao-existe")),
                       ("--remoto", ("back", "--remoto")), ("--impressao", ("shield", "--impressao", "testes")),
                       ("--testar-pasta", ("front", "--testar-pasta", "testes/carrinho")), ("--automacao", ("--automacao",)),
                       ("--publicar-depois", ("--publicar-depois", "x")), ("--descartar", ("front", "--descartar", ".claude/worktrees/c1")),
                       ("--descartar", ("front", "--descartar", ".claude/worktrees/nao-existe")),
                       ("--descartar", ("front", "--descartar", ".claude/worktrees/x1", "--descartar", ".claude/worktrees/x2")),
                       ("--nova-copia", ("--nova-copia", "c1")), ("--testar-pasta", ("--testar-pasta", "testes/carrinho")),
                       ("--retomar", ("--retomar", "guardado/nao-existe")), ("--remoto", ("--remoto", "endereco")), ("--remoto", ("--remoto",)),
                       ("--impressao", ("--impressao", "testes")), ("--descartar", ("--descartar", ".claude/worktrees/c1")),
                       ("", ("--descartar", ".claude/worktrees/c2", "--copia", ".claude/worktrees/nao-existe")),
                       ("", ("--copia", ".claude/worktrees/nao-existe")), ("", ("front", "--automacao")),
                       ("", ("front", "--descartar", ".claude/worktrees/c2", "--copia", ".claude/worktrees/nao-existe")),
                       ("", ("front", "src/telas/inicio.js", "--descartar", ".claude/worktrees/c2")), ("", ("front", "src/telas/inicio.js"))):
        antes = set((p / ".delta-11/esteira").glob("*.log"))
        r = esteira(p, *args, PULSO_REGISTRO=registro)
        novos = relatos_novos(p, antes)
        linhas = novos[0].read_text(encoding="utf-8").splitlines() if len(novos) == 1 else []
        certo = (linhas[1:2] == [f"modo: {modo} (não é entrega)"] if modo else bool(linhas) and not any(l.startswith("modo: ") for l in linhas))
        if args[0].startswith("--") and args[0] not in ("--automacao", "--publicar-depois"):
            certo = certo and ultima(r[1]) == sem_nome
        vistos.append((certo, f"{' '.join(args)} -> {linhas[1:2]} ... {ultima(r[1])[:120]}"))
    return all(certo for certo, _ in vistos), "\n".join(("certo  " if certo else "ERRADO ") + texto for certo, texto in vistos)


CASOS.append(("26/12: o relato do que não é entrega (cópia criada, retomada ou só descartada, remoto, impressão, teste da pasta, conferência do GitHub e publicação) diz o modo na segunda linha; o da entrega, não", o_relato_diz_o_modo_que_nao_e_entrega))
CASOS.append(("26/12: a entrega que só espera o Inspetor termina em AGUARDANDO REVISÃO, na tela e no relato, e nada entra; a devolução de pé e o teste vermelho continuam RECUSOU", so_a_espera_do_inspetor_muda_de_palavra))
CASOS.append(("26/12: a cópia isolada continua no lugar enquanto a entrega espera o Inspetor", copia_isolada_fica_enquanto_espera_o_inspetor))
CASOS.append(("26/12: quem atualiza o motor não chama de entrega sem fim a que espera o Inspetor; o relato cortado no meio continua sendo", quem_atualiza_nao_chama_a_espera_de_entrega_sem_fim))
CASOS.append(("26/12: quem atualiza o motor não chama de entrega sem fim o `--testar-quadro` que PASSOU; o relato cortado no meio continua sendo", quem_atualiza_nao_chama_o_testar_pasta_que_passa_de_entrega_sem_fim))
CASOS.append(("26/12: quem atualiza o motor não chama de entrega sem fim o `--testar-quadro` que REPROVOU; o relato cortado no meio continua sendo", quem_atualiza_nao_chama_o_testar_pasta_que_reprova_de_entrega_sem_fim))


def git_de_mentira(p: Path, *, antes: str = "", depois: str = "", na_pergunta: str = "") -> dict[str, str]:
    """O ambiente com um `git` que é o de verdade, menos no `update-ref` que põe a entrega no ramo: `antes` roda antes dele e `depois`, assim que ele
    grava. É como a falha chega de fora, sem mexer na esteira. Nos dois, `$GIT` é o git de verdade, `$3` o commit e `$codigo` o que a esteira recebe.
    `na_pergunta` roda no lugar de `merge-base --is-ancestor`, com que a esteira pergunta se o commit está na história do ramo."""
    pasta = p.parent / f"git-{p.name}"
    pasta.mkdir()
    (pasta / "git").write_text(f'''#!/bin/sh
GIT="{shutil.which("git") or "git"}"
if [ "$1 $2 $4" = "merge-base --is-ancestor refs/heads/main" ]; then
  :
  {na_pergunta}
fi
[ "$1 $2" = "update-ref refs/heads/main" ] || exec "$GIT" "$@"
{antes}
"$GIT" "$@"
codigo=$?
[ $codigo = 0 ] || exit $codigo
{depois}
exit $codigo
''', encoding="utf-8")
    (pasta / "git").chmod(0o755)
    return {"PATH": f"{pasta}{os.pathsep}{os.environ.get('PATH', '')}"}


def entrou_e_depois_falhou(p: Path, texto: str, *no_fim: str, entrega: tuple[str, ...] = ("src/telas/inicio.js",), consertar=lambda: None,
                           depois: str = "o que vinha depois dela não rodou", **ambiente: str) -> tuple[bool, str]:
    """O que vale para toda falha depois do commit: a entrega entrou, o veredito diz ENTROU com o commit, a etapa, o motivo e o que fazer, na tela
    e no relato; nada ali diz RECUSOU; e entregar de novo a mesma versão (com o que quebrou já no lugar, por `consertar`) não muda o commit nem o arquivo."""
    antes, pasta = git(p, "rev-parse", "HEAD"), p / ".delta-11/esteira"
    ja_havia = set(pasta.glob("*.log"))
    r1 = esteira(p, "front", *entrega, **ambiente)
    commit, fim = git(p, "rev-parse", "refs/heads/main"), ultima(r1[1])
    relatos = relatos_novos(p, ja_havia)
    linhas = relatos[0].read_text(encoding="utf-8").splitlines() if len(relatos) == 1 else []
    certo = (r1[0] == 0 and commit != antes and fim.startswith(f"ENTROU: commit {commit[:10]}; depois do commit falhou a etapa `")
             and all(pedaco in fim for pedaco in (*no_fim, depois, "Não entregue de novo", "`PARA CRONOS:`"))
             and git(p, "show", "refs/heads/main:src/telas/inicio.js") == texto.strip()
             and linhas[-1:] == [fim] and not any(l.startswith("RECUSOU") for l in linhas))
    git(p, "symbolic-ref", "HEAD", "refs/heads/main")  # o ramo de volta, para a segunda entrega chegar à comparação com o commit
    consertar()
    r2 = esteira(p, "front", "src/telas/inicio.js")
    de_novo = (recusou(r2, "nenhuma mudança nos arquivos entregues") and git(p, "rev-parse", "HEAD") == commit
               and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == texto)
    return certo and de_novo, f"{r1[1]}\n(código {r1[0]})\n--- fim do relato ---\n{linhas[-1:]}\n--- de novo ---\n{ultima(r2[1])}"


def recusa_depois_do_commit(p: Path) -> tuple[bool, str]:
    """26/12: o envio recusa (a pasta saiu do ramo) com a entrega já no commit."""
    remoto_de(p)
    escrever(p, "src/telas/inicio.js", "BOM 31\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 31\n"})
    return entrou_e_depois_falhou(p, "BOM 31\n", "`enviar ao remoto`: a pasta não está em nenhum ramo",
                                  **git_de_mentira(p, depois='"$GIT" update-ref --no-deref HEAD "$3"'))


def erro_inesperado_depois_do_commit(p: Path) -> tuple[bool, str]:
    """26/12: guardar as fotos quebra (há um arquivo no lugar da pasta delas) com a entrega já no commit."""
    com_comandos_novos(p, "capturas: sh capturas.sh\n", {"capturas.sh": CAPTURAS_DE_MENTIRA})
    escrever(p, "src/telas/inicio.js", "BOM 32\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 32\n"})
    escrever(p, PASTA_DAS_FOTOS, "um arquivo no lugar da pasta\n")
    certo, saida = entrou_e_depois_falhou(p, "BOM 32\n", "`guardar as fotos das telas`: defeito na esteira (FileExistsError: ",
                                          depois="o envio e a publicação rodaram mesmo assim")  # 27/12 (b)
    return certo and (p / PASTA_DAS_FOTOS).is_file(), saida


def com_a_candidata(p: Path) -> tuple[str, ...]:
    """Uma candidata aprovada, com um arquivo mudado e uma pasta nova. Devolve o que se entrega para ela entrar."""
    mudancas = {"src/telas/inicio.js": "BOM da candidata\n", "src/telas/nova/tela.js": "nova\n"}
    candidata(p, "c1", mudancas)
    aprovar_amostra(p, mudancas, fonte=p / ".claude/worktrees/c1")
    return "--copia", ".claude/worktrees/c1"


def falha_ao_acertar_a_pasta_principal(p: Path) -> tuple[bool, str]:
    """26/12: nasce um arquivo no lugar da pasta nova que a candidata traz."""
    entrega = com_a_candidata(p)
    return entrou_e_depois_falhou(p, "BOM da candidata\n", "`acertar a pasta principal com o que entrou`: defeito na esteira (FileExistsError: ",
                                  entrega=entrega, **git_de_mentira(p, depois=": > src/telas/nova"))


def falha_ao_tirar_da_foto(p: Path) -> tuple[bool, str]:
    """26/12: a foto da reabertura vira um JSON fundo demais para o Python ler (o ilegível comum a esteira pula)."""
    escrever(p, ".delta-11/quadro/pedido-chave/abertura.md", "# Pedido do dono\n")
    escrever(p, ".delta-11/quadro/pedido-chave/quadro.md", "# Quadro\n\nSituação: aberto\n")
    escrever(p, ".delta-11/quadro/pedido-chave/linhas/front-1.md", "Situação: trabalhando\n")
    com_trabalho_parado(p, {"src/telas/inicio.js": "BOM com a chave\n"}, pedidos={"pedido-chave": ["front"]})
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM com a chave\n"}, quadro="pedido-chave")
    foto, funda = p / ".delta-11/esteira/pendente/camada-1-r1/foto.json", p.parent / f"foto-funda-{p.name}.json"
    certa = foto.read_text(encoding="utf-8")
    funda.write_text("[" * 200000, encoding="utf-8")
    return entrou_e_depois_falhou(p, "BOM com a chave\n", "`tirar da foto da reabertura o que entrou`: defeito na esteira (RecursionError: ",
                                  consertar=lambda: foto.write_text(certa, encoding="utf-8"),
                                  **git_de_mentira(p, depois=f'cp "{funda}" "{foto}"'))


def falha_ao_fechar_as_copias(p: Path) -> tuple[bool, str]:
    """26/12: há uma pasta no lugar da trava das cópias, que a limpeza das órfãs abre (o ramo guardado a faz chegar lá)."""
    git(p, "branch", "guardado/outro")
    entrega = com_a_candidata(p)
    return entrou_e_depois_falhou(p, "BOM da candidata\n", "`fechar as cópias de candidata`: defeito na esteira (IsADirectoryError: ",
                                  entrega=entrega, consertar=lambda: (p / ".git/delta-11-copias.lock").rmdir(),
                                  **git_de_mentira(p, depois="rm -f .git/delta-11-copias.lock; mkdir .git/delta-11-copias.lock"))


def falha_ao_conferir_se_ficou_publico(p: Path) -> tuple[bool, str]:
    """26/12: o `gh` responde um JSON quebrado; o envio já tinha chegado ao remoto."""
    remoto, pasta_do_gh = p.parent / "github.com/dono" / f"{p.name}.git", p.parent / f"gh-{p.name}"
    remoto.mkdir(parents=True)
    git(remoto, "init", "-q", "--bare", "-b", "main")
    git(p, "remote", "add", "origin", str(remoto))
    escrever(pasta_do_gh, "gh", "#!/bin/sh\necho '{quebrado'\n")
    (pasta_do_gh / "gh").chmod(0o755)
    escrever(p, "src/telas/inicio.js", "BOM 34\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 34\n"})
    certo, saida = entrou_e_depois_falhou(p, "BOM 34\n", "`conferir se o repositório ficou público`: defeito na esteira (JSONDecodeError: ",
                                          PATH=f"{pasta_do_gh}{os.pathsep}{os.environ.get('PATH', '')}")
    return certo and git(remoto, "rev-parse", "main") == git(p, "rev-parse", "main"), saida


def falha_ao_publicar(p: Path) -> tuple[bool, str]:
    """26/12: há uma pasta no lugar do arquivo em que a esteira conta como a publicação terminou."""
    (p / ".delta-11/publicar-sem-github.md").unlink()
    (p / ".delta-11/esteira/publicacao.md").mkdir(parents=True)
    escrever(p, "src/telas/inicio.js", "BOM 35\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 35\n"})
    return entrou_e_depois_falhou(p, "BOM 35\n", "`publicar`: defeito na esteira (IsADirectoryError: ")


def motivo_com_quebra_de_linha_sai_numa_linha_so(p: Path) -> tuple[bool, str]:
    """26/12: o erro cita um arquivo com quebra de linha e `RECUSOU:` no nome; partido, o veredito deixaria de ser a última linha."""
    nome = "tela\nRECUSOU: foto.png"
    com_comandos_novos(p, "capturas: sh capturas.sh\n", {"capturas.sh": f"mkdir -p test-results/capturas\nprintf foto > 'test-results/capturas/{nome}'\n"})
    escrever(p, "src/telas/inicio.js", "BOM 36\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 36\n"})
    (p / PASTA_DAS_FOTOS).mkdir(parents=True)
    os.mkfifo(p / PASTA_DAS_FOTOS / nome)  # um cano no lugar da foto: o Python recusa a cópia e cita o nome como ele é
    return entrou_e_depois_falhou(p, "BOM 36\n", "`guardar as fotos das telas`: defeito na esteira (SpecialFileError: ", "tela RECUSOU: foto.png",
                                  depois="o envio e a publicação rodaram mesmo assim")  # 27/12 (b)


def gravou_e_devolveu_erro(p: Path, texto: str, entrega: tuple[str, ...]) -> tuple[bool, str]:
    """O `update-ref` grava e devolve erro: o ramo já aponta para o commit, então a entrega segue até o fim, como qualquer outra."""
    antes = git(p, "rev-parse", "HEAD")
    r = esteira(p, "front", *entrega, **git_de_mentira(p, depois="codigo=1"))
    certo = (entrou(r) and git(p, "rev-parse", "HEAD^") == antes and no_head(p, "src/telas/inicio.js") == texto
             and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == texto and not git(p, "status", "--porcelain", "--", ".", ":(exclude).delta-11")
             and "outra mudança entrou" not in r[1])
    return certo, f"{r[1]}\n(código {r[0]})"


def entrega_comum_gravada_com_erro_entra(p: Path) -> tuple[bool, str]:
    escrever(p, "src/telas/inicio.js", "BOM 37\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 37\n"})
    return gravou_e_devolveu_erro(p, "BOM 37\n", ("src/telas/inicio.js",))


def candidata_gravada_com_erro_entra(p: Path) -> tuple[bool, str]:
    certo, saida = gravou_e_devolveu_erro(p, "BOM da candidata\n", com_a_candidata(p))
    return certo and not (p / ".claude/worktrees/c1").exists(), saida


def gravada_com_erro_e_outro_commit_por_cima_entra(p: Path) -> tuple[bool, str]:
    """26/12: o `update-ref` grava, outro commit entra por cima no mesmo ramo e só então vem o erro: a entrega está na história do ramo, então entrou."""
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/telas/inicio.js", "BOM 39\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 39\n"})
    por_cima = ('outro=$("$GIT" -c user.name=outro -c user.email=outro@exemplo.invalid commit-tree "$3^{tree}" -p "$3" -m "outro por cima") || exit 9\n'
                '"$GIT" update-ref refs/heads/main "$outro" "$3" || exit 9\ncodigo=1')
    r = esteira(p, "front", "src/telas/inicio.js", **git_de_mentira(p, depois=por_cima))
    certo = (entrou(r) and git(p, "log", "-1", "--format=%s") == "outro por cima" and git(p, "rev-parse", "HEAD~2") == antes
             and git(p, "show", "HEAD~1:src/telas/inicio.js") == "BOM 39")
    return certo, f"{r[1]}\n(código {r[0]})\n{git(p, 'log', '--oneline', '-4')}"


def update_ref_que_nao_grava_continua_recusa(p: Path) -> tuple[bool, str]:
    """26/12: o `update-ref` falha sem gravar, em todas as tentativas: a recusa de sempre, e nada entra."""
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/telas/inicio.js", "BOM 38\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 38\n"})
    r = esteira(p, "front", "src/telas/inicio.js", **git_de_mentira(p, antes="exit 1"))
    certo = (r[0] == 1 and ultima(r[1]) == "RECUSOU: não consegui gravar o commit no ramo (o git não disse o motivo); nada entrou"  # 27/12 (g)
             and git(p, "rev-parse", "HEAD") == antes
             and not any(l.startswith("ENTROU") for l in todas_as_linhas_dos_relatos(p)))
    return certo, f"{r[1]}\n(código {r[0]})"


def pergunta_que_falha_continua_recusa(p: Path) -> tuple[bool, str]:
    """26/12: o `update-ref` falha sem gravar e a pergunta seguinte também falha (código 128): sem resposta, a esteira não diz que entrou."""
    antes, perguntou = git(p, "rev-parse", "HEAD"), p.parent / f"perguntou-{p.name}"
    escrever(p, "src/telas/inicio.js", "BOM 40\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 40\n"})
    r = esteira(p, "front", "src/telas/inicio.js", **git_de_mentira(p, antes="exit 1", na_pergunta=f': > "{perguntou}"; exit 128'))
    certo = (r[0] == 1 and ultima(r[1]).startswith("RECUSOU: ") and git(p, "rev-parse", "HEAD") == antes and perguntou.is_file()
             and not any(l.startswith("ENTROU") for l in todas_as_linhas_dos_relatos(p)))
    return certo, f"{r[1]}\n(código {r[0]}; a pergunta foi feita: {perguntou.is_file()})"


def falha_antes_do_commit_continua_recusa(p: Path) -> tuple[bool, str]:
    """26/12: a mesma recusa e um erro inesperado ANTES do commit dizem o RECUSOU de sempre, palavra por palavra, e nada entra."""
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/telas/inicio.js", "BOM 33\n")
    git(p, "update-ref", "--no-deref", "HEAD", antes)
    r1 = esteira(p, "front", "src/telas/inicio.js")
    git(p, "symbolic-ref", "HEAD", "refs/heads/main")
    escrever(p, ".delta-11/esteira/revisao", "um arquivo no lugar da pasta\n")  # sem aprovação, o pedido de revisão não tem onde ficar
    r2 = esteira(p, "front", "src/telas/inicio.js")
    certo = (r1[0] == 1 and ultima(r1[1]) == "RECUSOU: a pasta não está em nenhum ramo (a esteira roda na pasta principal do produto)"
             and r2[0] == 1 and ultima(r2[1]).startswith("RECUSOU: defeito na esteira (FileExistsError: ") and ultima(r2[1]).endswith(")")
             and git(p, "rev-parse", "HEAD") == antes and not any(l.startswith("ENTROU") for l in todas_as_linhas_dos_relatos(p)))
    return certo, r1[1] + "\n---\n" + r2[1]


CASOS.append(("26/12: a etapa que RECUSA depois do commit (o envio, com a pasta fora do ramo) dá ENTROU com o commit, a etapa e o motivo, na tela e no relato", recusa_depois_do_commit))
CASOS.append(("26/12: a etapa que QUEBRA depois do commit (guardar as fotos) dá ENTROU com o commit, a etapa e o motivo, na tela e no relato", erro_inesperado_depois_do_commit))
CASOS.append(("26/12: a etapa que QUEBRA depois do commit (acertar a pasta principal) dá ENTROU com o nome dela", falha_ao_acertar_a_pasta_principal))
CASOS.append(("26/12: a etapa que QUEBRA depois do commit (tirar da foto da reabertura) dá ENTROU com o nome dela", falha_ao_tirar_da_foto))
CASOS.append(("26/12: a etapa que QUEBRA depois do commit (fechar as cópias de candidata) dá ENTROU com o nome dela", falha_ao_fechar_as_copias))
CASOS.append(("26/12: a etapa que QUEBRA depois do commit (conferir se o repositório ficou público) dá ENTROU com o nome dela", falha_ao_conferir_se_ficou_publico))
CASOS.append(("26/12: a etapa que QUEBRA depois do commit (publicar) dá ENTROU com o nome dela", falha_ao_publicar))
CASOS.append(("26/12: o motivo com quebra de linha, na falha depois do commit (as fotos), sai numa linha só", motivo_com_quebra_de_linha_sai_numa_linha_so))
CASOS.append(("26/12: o `update-ref` que grava e devolve erro é entrega que entrou (a comum): ENTROU, e a pasta, fora a `.delta-11`, fica igual ao commit", entrega_comum_gravada_com_erro_entra))
CASOS.append(("26/12: o `update-ref` que grava e devolve erro é entrega que entrou (a candidata): ENTROU, e a cópia sai", candidata_gravada_com_erro_entra))
CASOS.append(("26/12: o `update-ref` que grava e devolve erro, com outro commit já por cima no ramo, é entrega que entrou: ENTROU", gravada_com_erro_e_outro_commit_por_cima_entra))
CASOS.append(("26/12: o `update-ref` que falha sem gravar continua RECUSOU, e nada entra", update_ref_que_nao_grava_continua_recusa))
CASOS.append(("26/12: o `update-ref` que falha sem gravar, com a pergunta sobre a história do ramo falhando também, continua RECUSOU, e nada entra", pergunta_que_falha_continua_recusa))
CASOS.append(("26/12: a recusa e o erro inesperado ANTES do commit continuam RECUSOU, com as palavras de sempre, e nada entra", falha_antes_do_commit_continua_recusa))


def marca_com_o_nome_do_ramo_nao_barra_a_entrega(p: Path) -> tuple[bool, str]:
    """27/12 (g): uma marca do git (tag) chamada `main`, como o ramo, não faz a entrega sair RECUSOU por "outras mudanças"."""
    git(p, "tag", "main")
    escrever(p, "src/telas/inicio.js", "BOM 50\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 50\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    return entrou(r) and no_head(p, "src/telas/inicio.js") == "BOM 50\n", f"{r[1]}\n(código {r[0]})"


def gravacao_que_falha_nao_culpa_outras_mudancas(p: Path) -> tuple[bool, str]:
    """27/12 (g): o `update-ref` falha sem gravar e ninguém entrou: a recusa diz que a gravação falhou, não que outras mudanças entraram."""
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/telas/inicio.js", "BOM 51\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 51\n"})
    r = esteira(p, "front", "src/telas/inicio.js", **git_de_mentira(p, antes="exit 1"))
    fim = ultima(r[1])
    certo = (r[0] == 1 and fim.startswith("RECUSOU: não consegui gravar o commit no ramo") and "outras mudanças" not in r[1]
             and git(p, "rev-parse", "HEAD") == antes and not any(l.startswith("ENTROU") for l in todas_as_linhas_dos_relatos(p)))
    return certo, f"{r[1]}\n(código {r[0]})"


CASOS.append(("27/12 (g): a marca do git com o nome do ramo principal não barra a entrega", marca_com_o_nome_do_ramo_nao_barra_a_entrega))
CASOS.append(("27/12 (g): a gravação no ramo que falha sem ninguém ter entrado diz isso, não \"outras mudanças entraram\"", gravacao_que_falha_nao_culpa_outras_mudancas))


def candidata_com_a_pasta_principal_presa(p: Path) -> tuple[tuple[int, str], str]:
    """A candidata entra, mas a pasta principal não aceita a escrita logo depois do commit (`src/telas` só de leitura): fica com a versão velha."""
    entrega = com_a_candidata(p)
    r = esteira(p, "front", *entrega, **git_de_mentira(p, depois="chmod 555 src/telas"))
    (p / "src/telas").chmod(0o755)
    git(p, "symbolic-ref", "HEAD", "refs/heads/main")
    return r, git(p, "rev-parse", "HEAD")


def pasta_velha_nao_desfaz_a_candidata(p: Path) -> tuple[bool, str]:
    """27/12 (a): a pasta principal ficou com a versão velha de um arquivo da candidata, e a próxima entrega dele, feita da pasta velha, desfaria
    o trabalho da candidata sem aviso: agora sai RECUSOU com o choque, e o commit continua com a candidata."""
    r1, commit = candidata_com_a_pasta_principal_presa(p)
    velho = (p / "src/telas/inicio.js").read_text(encoding="utf-8")
    escrever(p, "src/telas/inicio.js", velho + "linha de outra tarefa\n")
    aprovar_amostra(p, {"src/telas/inicio.js": velho + "linha de outra tarefa\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js")
    certo = (r1[0] == 0 and velho == "BOM\n" and recusou(r2, "choque") and git(p, "rev-parse", "HEAD") == commit
             and no_head(p, "src/telas/inicio.js") == "BOM da candidata\n")
    return certo, f"{r1[1]}\n--- de novo ---\n{r2[1]}\n(código {r2[0]})"


def pasta_velha_se_acerta_na_proxima_entrega(p: Path) -> tuple[bool, str]:
    """27/12 (a): o arquivo que ficou velho e ninguém mexeu recebe a versão do commit na próxima entrega (de outro arquivo), que entra."""
    r1, commit = candidata_com_a_pasta_principal_presa(p)
    escrever(p, "src/telas/velho.js", "velho 2\n")
    aprovar_amostra(p, {"src/telas/velho.js": "velho 2\n"})
    r2 = esteira(p, "front", "src/telas/velho.js")
    certo = (r1[0] == 0 and entrou(r2) and (p / "src/telas/inicio.js").read_text(encoding="utf-8") == "BOM da candidata\n"
             and (p / "src/telas/nova/tela.js").is_file() and no_head(p, "src/telas/inicio.js") == "BOM da candidata\n")
    return certo, f"{r1[1]}\n--- de novo ---\n{r2[1]}\n(código {r2[0]})"


def indice_preso_depois_do_commit_nao_fica_calado(p: Path) -> tuple[bool, str]:
    """27/12 (a, a variante do índice): o índice do git preso (`.git/index.lock`) logo depois do commit: a esteira diz que a etapa falhou."""
    escrever(p, "src/telas/inicio.js", "BOM 52\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 52\n"})
    r = esteira(p, "front", "src/telas/inicio.js", **git_de_mentira(p, depois=": > .git/index.lock"))
    (p / ".git/index.lock").unlink(missing_ok=True)
    certo = (r[0] == 0 and ultima(r[1]).startswith("ENTROU: commit ") and "`acertar a pasta principal com o que entrou`" in ultima(r[1]))
    return certo, f"{r[1]}\n(código {r[0]})"


CASOS.append(("27/12 (a): a pasta principal que não aceitou a escrita depois do commit não deixa a próxima entrega desfazer a candidata: RECUSOU com o choque", pasta_velha_nao_desfaz_a_candidata))
CASOS.append(("27/12 (a): o arquivo que ficou velho na pasta principal, sem ninguém mexer, recebe a versão do commit na próxima entrega", pasta_velha_se_acerta_na_proxima_entrega))
CASOS.append(("27/12 (a): o índice do git preso logo depois do commit diz ENTROU com a etapa que falhou, não ENTROU limpo", indice_preso_depois_do_commit_nao_fica_calado))


def fotos_que_falham_nao_barram_envio_nem_publicacao(p: Path) -> tuple[bool, str]:
    """27/12 (b): guardar as fotos quebra (um arquivo no lugar da pasta delas) com a entrega já no commit: o envio e a publicação rodam mesmo assim,
    e o veredito diz ENTROU com a etapa das fotos e que o resto rodou."""
    bare = remoto_de(p)
    com_comandos_novos(p, "capturas: sh capturas.sh\n", {"capturas.sh": CAPTURAS_DE_MENTIRA})
    git(p, "push", "-q", "origin", "main")
    escrever(p, "src/telas/inicio.js", "BOM 53\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 53\n"})
    escrever(p, PASTA_DAS_FOTOS, "um arquivo no lugar da pasta\n")
    publicado = p.parent / f"{p.name}-publicado"
    r = esteira(p, "front", "src/telas/inicio.js", PULSO_PUBLICADO=str(publicado))
    fim = ultima(r[1])
    certo = (r[0] == 0 and fim.startswith("ENTROU: commit ") and "`guardar as fotos das telas`" in fim and "não rodou" not in fim
             and git(bare, "rev-parse", "main") == git(p, "rev-parse", "main") and publicado.exists())
    return certo, f"{r[1]}\n(código {r[0]}; remoto em dia: {git(bare, 'rev-parse', 'main') == git(p, 'rev-parse', 'main')}; publicado: {publicado.exists()})"


CASOS.append(("27/12 (b): a falha ao guardar as fotos das telas não impede o envio nem a publicação daquela entrega", fotos_que_falham_nao_barram_envio_nem_publicacao))


def pasta_velha_acumula_e_nao_perde_a_anterior(p: Path) -> tuple[bool, str]:
    """27/12 (a, revisão): a 1ª entrega (candidata) deixa inicio.js velho; a 2ª (outra candidata, a pasta ainda presa) deixa outro velho. O registro
    acumula: a 3ª, feita da pasta velha de inicio.js, recusa com o choque e o HEAD guarda o trabalho da candidata (antes, o registro da 1ª sumia e
    a 3ª dava ENTROU, desfazendo a candidata sem aviso)."""
    r1, _ = candidata_com_a_pasta_principal_presa(p)
    mudanca = {"src/telas/velho.js": "velho da c2\n"}
    candidata(p, "c2", mudanca)
    aprovar_amostra(p, mudanca, fonte=p / ".claude/worktrees/c2")
    (p / "src/telas/inicio.js").chmod(0o444)
    (p / "src/telas").chmod(0o555)
    try:
        r2 = esteira(p, "front", "--copia", ".claude/worktrees/c2")
    finally:
        (p / "src/telas").chmod(0o755)
        (p / "src/telas/inicio.js").chmod(0o644)
    git(p, "symbolic-ref", "HEAD", "refs/heads/main")
    velho = (p / "src/telas/inicio.js").read_text()
    escrever(p, "src/telas/inicio.js", velho + "linha de outra tarefa\n")
    aprovar_amostra(p, {"src/telas/inicio.js": velho + "linha de outra tarefa\n"})
    r3 = esteira(p, "front", "src/telas/inicio.js")
    cabeca = no_head(p, "src/telas/inicio.js")
    fim = ultima(r3[1])
    certo = fim.startswith("RECUSOU: choque: src/telas/inicio.js") and cabeca is not None and "BOM da candidata" in cabeca
    return certo, f"r1: {ultima(r1[1])}\nr2: {ultima(r2[1])}\nr3: {fim}\nno HEAD: {cabeca!r}"


def pasta_velha_ilegivel_avisa_e_nao_trava(p: Path) -> tuple[bool, str]:
    """27/12 (a, revisão): o registro da pasta velha ilegível (gravação cortada) não trava as entregas: a entrega entra, o relato diz o que está
    errado e onde, e o arquivo do registro fica intacto (antes: RECUSOU com JSONDecodeError em toda entrega, para sempre)."""
    escrever(p, ".delta-11/esteira/pasta-velha.json", "{quebrado")
    escrever(p, "src/telas/inicio.js", "BOM 61\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 61\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    intacto = (p / ".delta-11/esteira/pasta-velha.json").read_text() == "{quebrado"
    certo = entrou(r) and "ALERTA: o registro dos arquivos que ficaram velhos" in r[1] and ".delta-11/esteira/pasta-velha.json" in r[1] and intacto
    return certo, f"{r[1][-1500:]}\n(código {r[0]}; registro intacto: {intacto})"


def fotos_e_publicacao_que_quebram_aparecem_as_duas(p: Path) -> tuple[bool, str]:
    """27/12 (b, revisão): as fotos quebram (um arquivo no lugar da pasta) e a publicação quebra depois (o cofre fica ilegível logo depois do
    commit). O veredito diz ENTROU com as duas falhas (antes, só a da publicação; o erro das fotos sumia)."""
    com_comandos_novos(p, "capturas: sh capturas.sh\n", {"capturas.sh": CAPTURAS_DE_MENTIRA})
    chave = p / ".delta-11/cofre/CHAVE_DO_SERVICO"
    escrever(p, ".delta-11/cofre/CHAVE_DO_SERVICO", "v\n")
    escrever(p, "src/telas/inicio.js", "BOM 60\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 60\n"})
    escrever(p, PASTA_DAS_FOTOS, "um arquivo no lugar da pasta\n")
    pasta = p.parent / f"git-fotos-{p.name}"
    pasta.mkdir()
    (pasta / "git").write_text(f'''#!/bin/sh
GIT="{shutil.which("git")}"
[ "$1 $2" = "update-ref refs/heads/main" ] || exec "$GIT" "$@"
"$GIT" "$@"
codigo=$?
[ $codigo = 0 ] || exit $codigo
chmod 0 "{chave}"
exit $codigo
''', encoding="utf-8")
    (pasta / "git").chmod(0o755)
    try:
        r = esteira(p, "front", "src/telas/inicio.js", PATH=f"{pasta}{os.pathsep}{os.environ.get('PATH', '')}")
    finally:
        chave.chmod(0o644)
    fim = ultima(r[1])
    certo = fim.startswith("ENTROU: commit ") and "`publicar`" in fim and "`guardar as fotos das telas`" in fim
    return certo, f"{r[1][-1500:]}\n(código {r[0]})"


CASOS.append(("27/12 (a, revisão): o registro da pasta velha acumula; a falha seguinte não apaga o anterior e a terceira entrega recusa com o choque", pasta_velha_acumula_e_nao_perde_a_anterior))
CASOS.append(("27/12 (a, revisão): o registro da pasta velha ilegível vira aviso claro, sem travar as entregas e sem apagar o arquivo", pasta_velha_ilegivel_avisa_e_nao_trava))
CASOS.append(("27/12 (b, revisão): as fotos e a publicação que quebram aparecem as duas no veredito", fotos_e_publicacao_que_quebram_aparecem_as_duas))


def encerrada_depois_do_commit_diz_a_etapa(p: Path) -> tuple[bool, str]:
    """27/12 (c): a esteira é encerrada de fora no instante em que o commit entra (o sinal chega no `update-ref`). O recibo diz ENTROU e a
    etapa em que ela estava, não o último comando já acabado (o próprio `git update-ref`)."""
    escrever(p, "src/telas/inicio.js", "BOM 54\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 54\n"})
    r = esteira(p, "front", "src/telas/inicio.js", **git_de_mentira(p, depois='kill -TERM "$PPID"'))
    fim = ultima(r[1])
    return (fim.startswith("ENTROU: commit ") and "encerrada de fora" in fim and not any(velho in fim for velho in ("update-ref", "rodar.sh", "caixa-do-produto")) and "durante ``" not in fim), f"{r[1]}\n(código {r[0]})"


CASOS.append(("27/12 (c): a esteira encerrada de fora logo depois do commit diz a etapa em que estava, não o comando velho", encerrada_depois_do_commit_diz_a_etapa))


def foto_que_nao_aceita_a_escrita_nao_fica_calada(p: Path) -> tuple[bool, str]:
    """27/12 (d): a foto da reabertura não aceita a escrita (só leitura) quando o pedido de antes entra. A esteira não pode dizer ENTROU limpo
    com o arquivo ainda na foto: diz ENTROU com a etapa `tirar da foto da reabertura o que entrou` e o motivo."""
    escrever(p, ".delta-11/quadro/pedido-chave/abertura.md", "# Pedido do dono\n")
    escrever(p, ".delta-11/quadro/pedido-chave/quadro.md", "# Quadro\n\nSituação: aberto\n")
    escrever(p, ".delta-11/quadro/pedido-chave/linhas/front-1.md", "Situação: trabalhando\n")
    com_trabalho_parado(p, {"src/telas/inicio.js": "BOM com a chave\n"}, pedidos={"pedido-chave": ["front"]})
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM com a chave\n"}, quadro="pedido-chave")
    foto = p / ".delta-11/esteira/pendente/camada-1-r1/foto.json"
    foto.chmod(0o444)
    try:
        r = esteira(p, "front", "src/telas/inicio.js")
    finally:
        foto.chmod(0o644)
    fim = ultima(r[1])
    certo = (r[0] == 0 and fim.startswith("ENTROU: commit ") and "`tirar da foto da reabertura o que entrou`" in fim and "PermissionError" in fim
             and no_head(p, "src/telas/inicio.js") == "BOM com a chave\n")
    return certo, f"{r[1]}\n(código {r[0]})"


CASOS.append(("27/12 (d): a foto da reabertura que não aceita a escrita não deixa a esteira dizer ENTROU limpo", foto_que_nao_aceita_a_escrita_nao_fica_calada))


def aviso_de_abertura(p: Path) -> str:
    """O que o ATLAS lê ao abrir a conversa (situacao.py), com os ganchos desta árvore."""
    ganchos = p / ".claude/hooks/delta-11"
    for arquivo in ("situacao.py", "registro_de_cronos.py", "motor.py", "carimbo.py", "impressao_digital.py"):
        shutil.copy2(MOTOR / "ganchos" / arquivo, ganchos / arquivo)
    if not (ganchos / "motores").exists():
        shutil.copytree(MOTOR / "ganchos" / "motores", ganchos / "motores", ignore=shutil.ignore_patterns("__pycache__"))
    return subprocess.run([sys.executable, "-I", "-B", str(ganchos / "situacao.py"), "claude-code"], input=json.dumps({"source": "startup", "session_id": "nova"}),
                          capture_output=True, text=True, env={**AMBIENTE, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace").stdout


def base_antiga_avisa_o_teste_que_nao_roda(p: Path) -> tuple[bool, str]:
    """28/12: o produto que já recebeu a base de site antiga é avisado ao abrir; o aviso não mexe em arquivo nenhum e some com o conserto."""
    frase, velhos, falhas = "Teste que conta e não roda", "tests/ *.test.ts *.test.tsx *.spec.ts", []
    antigo = 'export default { test: { include: ["tests/**/*.test.ts", "tests/**/*.test.tsx", "src/**/*.test.ts", "src/**/*.test.tsx"] } };\n'
    mais_antigo = 'export default { test: { include: [\n  "tests/**/*.test.ts",\n  "tests/**/*.test.tsx",\n] } };\n'
    novo = (BASE_DA_WEB / "vite.config.ts").read_text(encoding="utf-8")
    comandos = (p / "esteira-comandos.txt").read_text(encoding="utf-8")
    for nome, config, testes, avisa in (
            ("base antiga", antigo, velhos, True), ("base mais antiga, em várias linhas", mais_antigo, velhos, True),
            ("base de hoje", novo, velhos + " *.spec.tsx", False), ("sem vite.config.ts", None, velhos, False),
            ("`testes:` sem spec", antigo, "tests/ *.test.ts", False),
            ("include só do optimizeDeps", 'export default { optimizeDeps: { include: ["react"] } };\n', velhos, False),
            ("os dois num padrão só", 'export default { test: { include: ["**/*.{test,spec}.ts"] } };\n', velhos, False)):
        (p / "vite.config.ts").unlink(missing_ok=True)
        if config:
            escrever(p, "vite.config.ts", config)
        escrever(p, "esteira-comandos.txt", re.sub(r"(?m)^testes:.*\n?", "", comandos).rstrip("\n") + f"\ntestes: {testes}\n")
        antes = [(p / a).read_bytes() for a in ("vite.config.ts", "esteira-comandos.txt") if (p / a).is_file()]
        aviso = aviso_de_abertura(p)
        if (frase in aviso) != avisa or antes != [(p / a).read_bytes() for a in ("vite.config.ts", "esteira-comandos.txt") if (p / a).is_file()]:
            falhas.append(f"{nome}: {aviso[-500:]}")
    return not falhas, "\n".join(falhas)


CASOS.append(("28/12: o produto com a base de site antiga é avisado ao abrir do teste que conta e não roda, sem arquivo trocado", base_antiga_avisa_o_teste_que_nao_roda))


def publicacao_que_quebra_chega_ao_atlas(p: Path) -> tuple[bool, str]:
    """27/12 (f): a publicação quebra por um erro inesperado (o cofre não se lê) com a entrega já no commit. O ATLAS fica sabendo ao abrir a
    conversa: `publicacao.md` ganha o ALERTA, como na publicação que espera o GitHub."""
    escrever(p, ".delta-11/cofre/CHAVE_DO_SERVICO", "valor-do-cofre\n")
    chave = p / ".delta-11/cofre/CHAVE_DO_SERVICO"
    escrever(p, "src/telas/inicio.js", "BOM 55\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 55\n"})
    try:  # o cofre deixa de se ler logo depois do commit: só a publicação o lê dali em diante
        r = esteira(p, "front", "src/telas/inicio.js", **git_de_mentira(p, depois=f'chmod 0 "{chave}"'))
    finally:
        chave.chmod(0o644)
    aviso = aviso_de_abertura(p)
    fim = ultima(r[1])
    return (fim.startswith("ENTROU: commit ") and "`publicar`" in fim and "A última publicação não foi ao ar" in aviso), f"{r[1]}\n--- aviso ---\n{aviso[-600:]}"


def publicacao_que_falha_chega_ao_atlas(p: Path) -> tuple[bool, str]:
    """27/12 (f): o comando de publicar devolve erro. O ALERTA não fica só na saída do agente: vai para `publicacao.md`, que o ATLAS lê; e a
    publicação seguinte que vai ao ar tira o ALERTA velho."""
    commit_por_baixo(p, {"publicar.sh": "echo o servidor recusou; exit 3\n"}, "a publicação que falha")
    escrever(p, "src/telas/inicio.js", "BOM 56\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 56\n"})
    r = esteira(p, "front", "src/telas/inicio.js")
    aviso = aviso_de_abertura(p)
    commit_por_baixo(p, {"publicar.sh": "exit 0\n"}, "a publicação volta")
    escrever(p, "src/telas/inicio.js", "BOM 57\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 57\n"})
    r2 = esteira(p, "front", "src/telas/inicio.js")
    depois = aviso_de_abertura(p)
    return (entrou(r) and "A última publicação não foi ao ar" in aviso and "o servidor recusou" in aviso and entrou(r2)
            and "A última publicação não foi ao ar" not in depois), f"{r[1]}\n--- aviso ---\n{aviso[-600:]}\n--- depois ---\n{depois[-400:]}"


CASOS.append(("27/12 (f): a publicação que quebra por erro inesperado chega ao ATLAS", publicacao_que_quebra_chega_ao_atlas))
CASOS.append(("27/12 (f): a publicação que devolve erro chega ao ATLAS, e a seguinte que vai ao ar tira o aviso", publicacao_que_falha_chega_ao_atlas))


def entregas_guardadas(p: Path) -> list[Path]:
    return sorted((p / ".delta-11/esteira/revisao").glob("*.entrega.json"))


def aprovada_entra_sozinha(p: Path) -> tuple[bool, str]:
    """O item 4 (26/12): a entrega que esperou o Inspetor fica guardada; aprovada, `sh esteira cronos --entrar-aprovadas` a põe para dentro
    pelo caminho de sempre (o commit leva o nome do Construtor), sem ele entregar de novo."""
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    guardada = len(entregas_guardadas(p)) == 1
    nada = esteira(p, "cronos", "--entrar-aprovadas")  # ainda sem decisão do Inspetor: nada entra, e a entrega continua guardada
    parado = git(p, "rev-parse", "HEAD") == antes and len(entregas_guardadas(p)) == 1
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "cronos", "--entrar-aprovadas")
    certo = (aguardando(espera) and guardada and nada[0] == 0 and "espera o Inspetor" in nada[1] and parado
             and r[0] == 0 and "ENTROU" in r[1] and git(p, "rev-parse", "HEAD^") == antes and no_head(p, "src/telas/inicio.js") == "BOM 2\n"
             and git(p, "log", "-1", "--format=%B").startswith("front:") and not entregas_guardadas(p))
    return certo, nada[1] + r[1]


def aprovada_com_teste_vermelho_volta_ao_construtor(p: Path) -> tuple[bool, str]:
    """Aprovada, os testes de sempre rodam na entrada: o que falha ali não entra, e a resposta diz que volta ao Construtor."""
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, ".env", "OUTRA_COISA=1\n")  # o teste c lê o .env: mudado, os testes rodam de novo e falham
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "cronos", "--entrar-aprovadas")
    return (aguardando(espera) and r[0] == 1 and "RECUSOU" in r[1] and "volta a front" in r[1] and git(p, "rev-parse", "HEAD") == antes
            and not entregas_guardadas(p)), r[1]


def devolvida_nao_entra_sozinha(p: Path) -> tuple[bool, str]:
    """Devolvida pelo Inspetor, a entrega guardada não entra: sai da espera e volta ao Construtor."""
    antes = git(p, "rev-parse", "HEAD")
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, ".delta-11/quadro/camada-3/linhas/inspetor-1.md", "Devolver para correção: src/telas/inicio.js\n")
    r = esteira(p, "cronos", "--entrar-aprovadas")
    return (aguardando(espera) and r[0] == 0 and "DEVOLVIDA" in r[1] and "volta a front" in r[1] and git(p, "rev-parse", "HEAD") == antes
            and not entregas_guardadas(p)), r[1]


CASOS.append(("26/12 (item 4): a entrega que espera o Inspetor fica guardada; aprovada, `sh esteira cronos --entrar-aprovadas` a põe para dentro, sem o Construtor entregar de novo", aprovada_entra_sozinha))
CASOS.append(("26/12 (item 4): aprovada, o teste que falha na entrada não deixa entrar e volta ao Construtor", aprovada_com_teste_vermelho_volta_ao_construtor))
CASOS.append(("26/12 (item 4): a devolvida pelo Inspetor não entra sozinha e volta ao Construtor", devolvida_nao_entra_sozinha))


def correcao_depois_da_devolucao_entra_sozinha(p: Path) -> tuple[bool, str]:
    """A correção entregue com a devolução ainda de pé fica guardada; o Inspetor confere e aprova, e ela entra sem reentregar (construtor.md)."""
    pasta = ".delta-11/quadro/camada-3/linhas/"
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, pasta + "inspetor-1.md", "Devolver para correção: src/telas/inicio.js\n")
    devolvida = esteira(p, "cronos", "--entrar-aprovadas")
    escrever(p, "src/telas/inicio.js", "BOM 3\n")
    corrigida = esteira(p, "front", "src/telas/inicio.js")
    marca = re.search(r"Versão para conferir: ([0-9a-f]+/[0-9a-f]+)", ultima(corrigida[1]))
    guardada = len(entregas_guardadas(p)) == 1
    antes = git(p, "rev-parse", "HEAD")
    sem_decisao = esteira(p, "cronos", "--entrar-aprovadas")  # a correção espera o Inspetor: não volta como devolvida
    parada = len(entregas_guardadas(p)) == 1 and git(p, "rev-parse", "HEAD") == antes
    if not marca:
        return False, espera[1] + devolvida[1] + corrigida[1]
    escrever(p, pasta + "inspetor-2.md", f"Versão aprovada: {marca[1]}\nCorreção conferida: inspetor-1.md {marca[1]} src/telas/inicio.js\n")
    r = esteira(p, "cronos", "--entrar-aprovadas")
    certo = (aguardando(espera) and "DEVOLVIDA" in devolvida[1] and recusou(corrigida, "o Inspetor devolveu") and guardada
             and sem_decisao[0] == 0 and "espera o Inspetor" in sem_decisao[1] and parada
             and r[0] == 0 and "ENTROU" in r[1] and no_head(p, "src/telas/inicio.js") == "BOM 3\n" and not entregas_guardadas(p))
    return certo, "guardada=%s parada=%s\n" % (guardada, parada) + corrigida[1][-400:] + sem_decisao[1] + r[1]


def guardada_velha_sai_sem_recusa_falsa(p: Path) -> tuple[bool, str]:
    """A entrega guardada que já entrou por outro caminho (reentregue à mão) sai da espera sem recusa ao Construtor; a que sobrar (o comando
    morto depois do commit) também: o que ela traz já está no ramo."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    guardadas = entregas_guardadas(p)
    sobra = guardadas[0].read_text(encoding="utf-8") if guardadas else ""
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    a_mao = esteira(p, "front", "src/telas/inicio.js")
    saiu_ao_entrar = not entregas_guardadas(p)
    if guardadas:
        guardadas[0].write_text(sobra, encoding="utf-8")  # a que sobrou
    head = git(p, "rev-parse", "HEAD")
    r = esteira(p, "cronos", "--entrar-aprovadas")
    return (aguardando(espera) and entrou(a_mao) and saiu_ao_entrar and r[0] == 0 and "RECUSOU" not in r[1] and "volta a" not in r[1]
            and git(p, "rev-parse", "HEAD") == head and not entregas_guardadas(p)), "saiu_ao_entrar=%s\n" % saiu_ao_entrar + r[1]


def encerrada_no_meio_nao_perde_a_guardada(p: Path) -> tuple[bool, str]:
    """O `--entrar-aprovadas` encerrado de fora no meio (o tempo limite do terminal do CRONOS): a entrega guardada continua na espera, nada
    entra pela metade, a resposta diz que foi encerrado; a chamada seguinte a põe para dentro."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, ".env", "SEGREDO_DE_TESTE=1\nOUTRA=1\n")  # os testes rodam de novo na entrada (e passam)
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    head = git(p, "rev-parse", "HEAD")
    sinal = p.parent / f"{p.name}-sinal-aprovadas"
    processo = subprocess.Popen(["sh", "esteira", "cronos", "--entrar-aprovadas"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env=com_espiao({"PULSO_SINAL": str(sinal)}), encoding="utf-8", errors="replace", start_new_session=True)
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and processo.poll() is None:
        time.sleep(0.1)
    os.killpg(processo.pid, signal.SIGTERM)
    saida = processo.communicate(timeout=120)[0]
    ficou = len(entregas_guardadas(p)) == 1 and git(p, "rev-parse", "HEAD") == head
    depois = esteira(p, "cronos", "--entrar-aprovadas")
    return (aguardando(espera) and processo.returncode != 0 and "encerrad" in ultima(saida) and ficou
            and depois[0] == 0 and "ENTROU" in depois[1] and no_head(p, "src/telas/inicio.js") == "BOM 2\n" and not entregas_guardadas(p)), \
        "ficou=%s\n" % ficou + saida + depois[1]


def duas_chamadas_ao_mesmo_tempo(p: Path) -> tuple[bool, str]:
    """Duas chamadas ao `--entrar-aprovadas` ao mesmo tempo, com duas entregas guardadas e aprovadas: a primeira para nos testes da primeira
    entrega enquanto a segunda chamada começa. Nenhuma cai (antes, uma apagava a guardada que a outra já tinha na lista), nenhuma recusa."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera_1 = esteira(p, "front", "src/telas/inicio.js")
    time.sleep(1.1)  # a ordem da fila é a hora da guardada
    escrever(p, "src/telas/outra.js", "OUTRA 1\n")
    espera_2 = esteira(p, "front", "src/telas/outra.js")
    escrever(p, ".env", "SEGREDO_DE_TESTE=1\nOUTRA=1\n")  # os testes rodam de novo na entrada: a primeira chamada para neles
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    aprovada_1 = p / ".delta-11/quadro/camada-3/linhas/inspetor-90.md"
    aprovada_1.rename(aprovada_1.with_name("inspetor-91.md"))
    aprovar_amostra(p, {"src/telas/outra.js": "OUTRA 1\n"})
    sinal = p.parent / f"{p.name}-sinal-duas"
    primeira = subprocess.Popen(["sh", "esteira", "cronos", "--entrar-aprovadas"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env=com_espiao({"PULSO_SINAL": str(sinal)}), encoding="utf-8", errors="replace")
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and primeira.poll() is None:
        time.sleep(0.1)
    segunda = subprocess.Popen(["sh", "esteira", "cronos", "--entrar-aprovadas"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               env=AMBIENTE, encoding="utf-8", errors="replace")
    time.sleep(3)  # a segunda chamada começa com a primeira parada no meio dos testes
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")
    saidas = [(x.communicate(timeout=300)[0], x.returncode) for x in (primeira, segunda)]
    relato = "".join(f"\n[código {c}]\n{s}" for s, c in saidas)
    return (aguardando(espera_1) and aguardando(espera_2) and all(c == 0 and "RECUSOU" not in s and "Traceback" not in s for s, c in saidas)
            and no_head(p, "src/telas/inicio.js") == "BOM 2\n"), relato


def chamada_morta_nao_roda_a_entrega_em_dobro(p: Path) -> tuple[bool, str]:
    """Revisão 2 (26/12): o `--entrar-aprovadas` morre sem passar o sinal (SIGKILL; no Windows, o normal) com a entrega no meio dos testes.
    Uma chamada nova não roda a mesma entrega junto: espera a de antes terminar e não manda recusa falsa ao Construtor."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, ".env", "SEGREDO_DE_TESTE=1\nOUTRA=1\n")  # os testes rodam de novo na entrada: a entrega para neles
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    sinal_1, sinal_2 = p.parent / f"{p.name}-sinal-morta-1", p.parent / f"{p.name}-sinal-morta-2"
    primeira = subprocess.Popen(["sh", "esteira", "cronos", "--entrar-aprovadas"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env=com_espiao({"PULSO_SINAL": str(sinal_1)}), encoding="utf-8", errors="replace", start_new_session=True)
    limite = time.time() + 120
    while not sinal_1.exists() and time.time() < limite and primeira.poll() is None:
        time.sleep(0.1)
    processos = subprocess.run(["ps", "-axo", "pid=,pgid=,command="], capture_output=True, text=True).stdout.splitlines()
    for linha in processos:  # mata só a chamada (o `sh esteira` e o Python dela), sem sinal à entrega, que segue nos testes
        pid, grupo, comando = (linha.split(None, 2) + ["", ""])[:3]
        if grupo == str(primeira.pid) and "--entrar-aprovadas" in comando:
            os.kill(int(pid), signal.SIGKILL)
    primeira.wait(timeout=60)
    segunda = subprocess.Popen(["sh", "esteira", "cronos", "--entrar-aprovadas"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               env=com_espiao({"PULSO_SINAL": str(sinal_2)}), encoding="utf-8", errors="replace")
    limite = time.time() + 8
    while not sinal_2.exists() and time.time() < limite and segunda.poll() is None:
        time.sleep(0.1)
    em_dobro = sinal_2.exists()  # a chamada nova chegou aos testes da mesma entrega, com a de antes ainda rodando
    Path(str(sinal_1) + ".solto").write_text("", encoding="utf-8")
    time.sleep(5)  # a entrega de antes termina (e entra) antes de a chamada nova seguir
    Path(str(sinal_2) + ".solto").write_text("", encoding="utf-8")
    saida = segunda.communicate(timeout=300)[0]
    esperar_a_orfa_terminar(p)
    saida += esteira(p, "cronos", "--entrar-aprovadas")[1]  # revisão 4: a chamada nova não espera a órfã; a seguinte tira da espera o que já entrou
    return (aguardando(espera) and not em_dobro and segunda.returncode == 0 and "RECUSOU" not in saida and "volta a" not in saida
            and no_head(p, "src/telas/inicio.js") == "BOM 2\n" and not entregas_guardadas(p)), "em_dobro=%s\n" % em_dobro + saida


def guardada_sem_arquivos_nao_conta_como_entrou(p: Path) -> tuple[bool, str]:
    """Revisão 2 (26/12): a guardada com a lista de arquivos vazia não conta como "já entrou": nada prova que entrou, e ela não some calada."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    guardadas = entregas_guardadas(p)
    if not guardadas:
        return False, espera[1]
    dados = json.loads(guardadas[0].read_text(encoding="utf-8"))
    dados["arquivos"] = []
    guardadas[0].write_text(json.dumps(dados), encoding="utf-8")
    r = esteira(p, "cronos", "--entrar-aprovadas")
    return aguardando(espera) and "já entrou" not in r[1] and len(entregas_guardadas(p)) == 1, r[1]


def chamada_que_morre_no_meio_dos_testes(p: Path, sinal: Path) -> None:
    """Começa o `--entrar-aprovadas`, espera a entrega chegar aos testes e mata só a chamada (o `sh esteira` e o Python dela) com SIGKILL: a
    entrega fica órfã, parada nos testes, até `<sinal>.solto` existir."""
    primeira = subprocess.Popen(["sh", "esteira", "cronos", "--entrar-aprovadas"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env=com_espiao({"PULSO_SINAL": str(sinal)}), encoding="utf-8", errors="replace", start_new_session=True)
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and primeira.poll() is None:
        time.sleep(0.1)
    for linha in subprocess.run(["ps", "-axo", "pid=,pgid=,command="], capture_output=True, text=True).stdout.splitlines():
        pid, grupo, comando = (linha.split(None, 2) + ["", ""])[:3]
        if grupo == str(primeira.pid) and "--entrar-aprovadas" in comando:
            os.kill(int(pid), signal.SIGKILL)
    primeira.wait(timeout=60)
    primeira.stdout.close()  # o cano da entrega fica sem leitor, como quando a chamada morre de verdade


def esperar_a_orfa_terminar(p: Path, limite: float = 180) -> str:
    """O veredito que a entrega órfã escreveu no relato dela (a última linha do relato mais novo de `front`), quando ela termina."""
    fim = time.time() + limite
    while time.time() < fim:
        relatos = sorted((p / ".delta-11/esteira").glob("front-*.log"))
        final = ultima(relatos[-1].read_text(encoding="utf-8", errors="replace")) if relatos else ""
        if final.startswith(("ENTROU", "RECUSOU")):  # o veredito é a última coisa que a entrega escreve no relato
            return final
        time.sleep(0.2)
    relatos = sorted((p / ".delta-11/esteira").glob("front-*.log"))
    fim_do_relato = " | ".join(relatos[-1].read_text(encoding="utf-8", errors="replace").strip().splitlines()[-3:]) if relatos else ""
    return "(a entrega órfã não escreveu veredito em %d s; o fim do relato: %s)" % (limite, fim_do_relato[-600:])


def recusa_sem_sinal_apaga_a_guardada_na_propria_entrega(p: Path) -> tuple[bool, str]:
    """Revisão 3 (27/12): a entrega que o `--entrar-aprovadas` roda e é recusada sem sinal apaga a guardada ela mesma, ainda com a trava dela.
    Antes, só o pai apagava, depois; uma entrega velha que esperava a trava acordava antes e rodava de novo o que acabara de ser recusado."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, ".env", "OUTRA_COISA=1\n")  # os testes rodam de novo na entrada e falham
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    guardadas = entregas_guardadas(p)
    if len(guardadas) != 1:
        return False, espera[1]
    args = json.loads(guardadas[0].read_text(encoding="utf-8"))["args"]
    r = esteira(p, *args, DELTA11_GUARDADA=str(guardadas[0]))  # como o pai a roda, sem o pai para apagar depois
    return aguardando(espera) and r[0] == 1 and ultima(r[1]).startswith("RECUSOU") and not entregas_guardadas(p), r[1]


def entrega_orfa_termina_como_de_fato_terminou(p: Path) -> tuple[bool, str]:
    """Revisão 3 (27/12): a chamada morre e a entrega fica sem quem leia a saída dela. Antes, a próxima linha na tela dava BrokenPipeError e o
    relato dizia "defeito na esteira"; agora a entrega segue e o relato diz o que de fato aconteceu (aqui, ENTROU)."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, ".env", "SEGREDO_DE_TESTE=1\nOUTRA=1\n")  # os testes rodam de novo na entrada (e passam): a entrega para neles
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    sinal = p.parent / f"{p.name}-sinal-orfa"
    chamada_que_morre_no_meio_dos_testes(p, sinal)
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")
    final = esperar_a_orfa_terminar(p)
    return (aguardando(espera) and final == "ENTROU" and no_head(p, "src/telas/inicio.js") == "BOM 2\n" and not entregas_guardadas(p)), final


def travas_das_guardadas_saem(p: Path) -> tuple[bool, str]:
    """Revisão 3 (27/12): a trava de cada entrega guardada (`delta-11-entrega-<nome>.lock`) sai quando a guardada já foi tratada; antes, uma
    sobrava para sempre por guardada."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    r = esteira(p, "cronos", "--entrar-aprovadas")
    pasta_do_git = p / git(p, "rev-parse", "--git-common-dir")
    sobras = sorted(f.name for f in pasta_do_git.glob("delta-11-entrega-*.lock"))
    return aguardando(espera) and r[0] == 0 and "ENTROU" in r[1] and not entregas_guardadas(p) and not sobras, "sobras=%s\n" % sobras + r[1]


def orfa_parada_nao_prende_a_chamada_nova(p: Path) -> tuple[bool, str]:
    """Revisão 3 (27/12): a entrega órfã parada (um teste do produto que não termina) não prende o `--entrar-aprovadas` seguinte para sempre:
    passado o tempo de espera, ele avisa, deixa a guardada na espera e segue."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, ".env", "SEGREDO_DE_TESTE=1\nOUTRA=1\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    sinal = p.parent / f"{p.name}-sinal-parada"
    chamada_que_morre_no_meio_dos_testes(p, sinal)
    trava_presa_ha_mais_de_uma_hora(p)
    segunda = subprocess.Popen(["sh", "esteira", "cronos", "--entrar-aprovadas"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               env=AMBIENTE, encoding="utf-8", errors="replace", start_new_session=True)
    try:
        saida, presa = segunda.communicate(timeout=90)[0], False
    except subprocess.TimeoutExpired:
        os.killpg(segunda.pid, signal.SIGKILL)
        saida, presa = "(presa: o `--entrar-aprovadas` esperou a entrega órfã por mais de 90 s)\n" + (segunda.communicate()[0] or ""), True
    ficou = len(entregas_guardadas(p)) == 1
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")  # solta a órfã, que termina e entra
    final = esperar_a_orfa_terminar(p)
    return (aguardando(espera) and not presa and segunda.returncode == 0 and "ALERTA" in saida and "ainda roda" in saida and ficou
            and final == "ENTROU"), "presa=%s ficou=%s final=%s\n" % (presa, ficou, final) + saida


def trava_presa_ha_mais_de_uma_hora(p: Path) -> None:
    """A trava da guardada que a entrega órfã segura passa a ter mais de 60 minutos (a hora do arquivo é a de quando a entrega a pegou)."""
    pasta_do_git = p / git(p, "rev-parse", "--git-common-dir")
    velha = time.time() - 61 * 60
    for trava in pasta_do_git.glob("delta-11-entrega-*.lock"):
        os.utime(trava, (velha, velha))


def guardada_presa_nao_prende_a_seguinte_pelo_servidor(p: Path) -> tuple[bool, str]:
    """Revisão 4 (27/12): pelo servidor (o `executar` de servidor-mcp.py, com o teto da esteira encurtado para 60 s), a guardada cuja entrega
    órfã segue presa não segura as outras: a seguinte entra, e o ALERTA de 60 minutos aparece. Antes, a chamada esperava a órfã até o teto do
    servidor e era encerrada no meio, sem o ALERTA, e a seguinte nunca rodava."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera_1 = esteira(p, "front", "src/telas/inicio.js")
    time.sleep(1.1)  # a ordem da fila é a hora da guardada: a presa vem antes
    escrever(p, "src/telas/outra.js", "OUTRA 1\n")
    espera_2 = esteira(p, "front", "src/telas/outra.js")
    escrever(p, ".env", "SEGREDO_DE_TESTE=1\nOUTRA=1\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    aprovada_1 = p / ".delta-11/quadro/camada-3/linhas/inspetor-90.md"
    aprovada_1.rename(aprovada_1.with_name("inspetor-91.md"))
    aprovar_amostra(p, {"src/telas/outra.js": "OUTRA 1\n"})
    sinal = p.parent / f"{p.name}-sinal-servidor"
    chamada_que_morre_no_meio_dos_testes(p, sinal)
    trava_presa_ha_mais_de_uma_hora(p)
    servidor = carregar_o_servidor()
    teto = 60
    try:
        saida, encerrada = servidor.Servidor.executar(["sh", "esteira", "cronos", "--entrar-aprovadas"], p, dict(AMBIENTE), teto), False
    except servidor.Recusado as recusa:
        saida, encerrada = str(recusa), "passou do tempo limite" in str(recusa)
    entrou_a_seguinte = no_head(p, "src/telas/outra.js") == "OUTRA 1\n"
    presa_ficou = len(entregas_guardadas(p)) == 1
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")  # solta a órfã, que termina e entra
    final = esperar_a_orfa_terminar(p)
    return (aguardando(espera_1) and aguardando(espera_2) and not encerrada and entrou_a_seguinte and presa_ficou and "ALERTA" in saida
            and "depois de 6" in saida and "(parada?)" in saida and final == "ENTROU"), \
        "encerrada=%s entrou_a_seguinte=%s presa_ficou=%s final=%s\n" % (encerrada, entrou_a_seguinte, presa_ficou, final) + saida


def carregar_o_servidor():
    especificacao = importlib.util.spec_from_file_location("servidor_do_pulso_da_esteira", MOTOR / "ganchos" / "servidor-mcp.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def correcao_gravada_no_mesmo_caminho_fica_depois_da_recusa(p: Path) -> tuple[bool, str]:
    """Revisão 4 (27/12): a entrega que o `--entrar-aprovadas` roda é recusada sem sinal, e no meio dela a guardada foi gravada de novo no mesmo
    caminho (a correção, por `conferir_devolucoes` ou por uma entrega nova). A correção continua guardada: só a entrega, que confere os bytes,
    apaga a guardada. Antes, o pai a apagava de qualquer jeito depois da recusa."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, ".env", "OUTRA_COISA=1\n")  # os testes rodam de novo na entrada e falham
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    guardadas = entregas_guardadas(p)
    if len(guardadas) != 1:
        return False, espera[1]
    sinal = p.parent / f"{p.name}-sinal-correcao"
    chamada = subprocess.Popen(["sh", "esteira", "cronos", "--entrar-aprovadas"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               env=com_espiao({"PULSO_SINAL": str(sinal)}), encoding="utf-8", errors="replace")
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and chamada.poll() is None:
        time.sleep(0.1)
    dados = json.loads(guardadas[0].read_text(encoding="utf-8"))
    dados["devolucoes"] = dados.get("devolucoes", 0) + 1  # a correção: outro conteúdo, o mesmo pedido, o mesmo caminho
    correcao = json.dumps(dados, ensure_ascii=False)
    guardadas[0].write_text(correcao, encoding="utf-8")
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")
    saida = chamada.communicate(timeout=300)[0]
    ficou = guardadas[0].exists() and guardadas[0].read_text(encoding="utf-8") == correcao
    return (aguardando(espera) and chamada.returncode == 1 and "RECUSOU" in saida and ficou), "ficou=%s\n" % ficou + saida


def descendentes(pid: int) -> list[tuple[int, str]]:
    """Os processos que descendem de `pid` (pela árvore do `ps`), com o comando de cada um: para achar a entrega filha sem encerrar pelo nome."""
    linhas = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,command="], capture_output=True, text=True).stdout.splitlines()
    pais, comandos = {}, {}
    for linha in linhas:
        partes = linha.split(None, 2)
        if len(partes) >= 2 and partes[0].isdigit() and partes[1].isdigit():
            pais[int(partes[0])], comandos[int(partes[0])] = int(partes[1]), partes[2] if len(partes) > 2 else ""
    achados, fila = [], [pid]
    while fila:
        pai = fila.pop()
        for filho, dele in pais.items():
            if dele == pai:
                achados.append((filho, comandos[filho]))
                fila.append(filho)
    return achados


def entrega_filha_que_morre_sem_veredito_fica_guardada(p: Path) -> tuple[bool, str]:
    """Revisão 5 (27/12): a entrega filha que o `--entrar-aprovadas` roda morre sem imprimir veredito. A guardada fica e roda de novo na
    próxima chamada; a frase do pai diz isso, e não "volta a <autor>" (nada voltou ao autor)."""
    escrever(p, "src/telas/inicio.js", "BOM 2\n")
    espera = esteira(p, "front", "src/telas/inicio.js")
    escrever(p, ".env", "SEGREDO_DE_TESTE=1\nOUTRA=1\n")
    aprovar_amostra(p, {"src/telas/inicio.js": "BOM 2\n"})
    guardadas = entregas_guardadas(p)
    if len(guardadas) != 1:
        return False, espera[1]
    sinal = p.parent / f"{p.name}-sinal-sem-veredito"
    chamada = subprocess.Popen(["sh", "esteira", "cronos", "--entrar-aprovadas"], cwd=p, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               env=com_espiao({"PULSO_SINAL": str(sinal)}), encoding="utf-8", errors="replace")
    limite = time.time() + 120
    while not sinal.exists() and time.time() < limite and chamada.poll() is None:
        time.sleep(0.1)
    filhas = [pid for pid, comando in descendentes(chamada.pid) if "esteira-programa-" in comando]
    for pid in filhas:  # a entrega filha morre de vez, sem imprimir nada
        os.kill(pid, signal.SIGKILL)
    Path(str(sinal) + ".solto").write_text("", encoding="utf-8")  # solta o teste do produto, que ficou sem a entrega
    saida = chamada.communicate(timeout=300)[0]
    ficou = guardadas[0].exists()
    linha = next((l for l in saida.splitlines() if l.startswith("- ")), "")  # a frase do pai sobre esta guardada
    return (aguardando(espera) and bool(filhas) and ficou and bool(linha) and "volta a" not in linha and "fica guardada" in linha
            and "roda de novo na próxima chamada" in linha), "filhas=%s ficou=%s\n" % (filhas, ficou) + saida


CASOS.append(("27/12 (item 4, revisão 3.1): a entrega recusada sem sinal apaga a guardada ela mesma, ainda com a trava", recusa_sem_sinal_apaga_a_guardada_na_propria_entrega))
CASOS.append(("27/12 (item 4, revisão 3.2): a entrega órfã, sem quem leia a saída, termina como de fato terminou, não como defeito na esteira", entrega_orfa_termina_como_de_fato_terminou))
CASOS.append(("27/12 (item 4, revisão 3.3): a trava de cada entrega guardada sai depois que a guardada foi tratada", travas_das_guardadas_saem))
CASOS.append(("27/12 (item 4, revisão 3.4): a entrega órfã parada não prende o `--entrar-aprovadas` seguinte para sempre", orfa_parada_nao_prende_a_chamada_nova))
CASOS.append(("27/12 (item 4, revisão 4.A1): pelo servidor, a guardada presa numa entrega órfã não impede a seguinte de entrar, e o ALERTA aparece", guardada_presa_nao_prende_a_seguinte_pelo_servidor))
CASOS.append(("27/12 (item 4, revisão 4.A2): a correção gravada no mesmo caminho continua guardada depois da recusa", correcao_gravada_no_mesmo_caminho_fica_depois_da_recusa))
CASOS.append(("27/12 (item 4, revisão 5): a entrega filha que morre sem veredito deixa a guardada, e a frase não diz que voltou ao autor", entrega_filha_que_morre_sem_veredito_fica_guardada))
CASOS.append(("26/12 (item 4, revisão 2.1): a chamada morta sem passar o sinal não deixa a chamada nova rodar a mesma entrega em dobro", chamada_morta_nao_roda_a_entrega_em_dobro))
CASOS.append(("26/12 (item 4, revisão 2.2): a guardada com a lista de arquivos vazia não conta como já entrou", guardada_sem_arquivos_nao_conta_como_entrou))
CASOS.append(("26/12 (item 4, revisão 4.1): a correção depois de uma devolução fica guardada e entra sozinha quando o Inspetor confere e aprova", correcao_depois_da_devolucao_entra_sozinha))
CASOS.append(("26/12 (item 4, revisão 4.2): a entrega guardada que já entrou sai da espera sem recusa falsa ao Construtor", guardada_velha_sai_sem_recusa_falsa))
CASOS.append(("26/12 (item 4, revisão 4.3): o `--entrar-aprovadas` encerrado no meio não perde a entrega guardada", encerrada_no_meio_nao_perde_a_guardada))
CASOS.append(("26/12 (item 4, revisão 4.6): duas chamadas ao `--entrar-aprovadas` ao mesmo tempo não derrubam o comando", duas_chamadas_ao_mesmo_tempo))


def na_esteira(p: Path, corpo: str):
    """Roda `corpo` com as funções da esteira instalada no produto à mão (o programa é carregado até onde começaria a rodar) e devolve o que ele puser em `resultado`. Num processo à parte: a esteira muda a pasta do processo ao carregar, e os casos deste arquivo rodam ao mesmo tempo."""
    programa = ("import json, shutil, sys\nfrom pathlib import Path\n"
                "arquivo = str(Path('.claude/hooks/delta-11/esteira.py').resolve())\n"
                "e = type(sys)('esteira_em_pecas')\ne.__file__ = arquivo\n"
                "exec(compile(Path(arquivo).read_text(encoding='utf-8').split('\\nif sys.stdout is not None:\\n')[0], arquivo, 'exec'), e.__dict__)\n"
                "shutil.rmtree(e.RODADA, ignore_errors=True)\n" + corpo + "\nprint(json.dumps(resultado))\n")
    feito = subprocess.run([sys.executable, "-B", "-I", "-c", programa], cwd=p, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if feito.returncode:
        raise RuntimeError(feito.stderr[-600:])
    return json.loads(feito.stdout.strip().splitlines()[-1])


def mensagem_do_inspetor_sem_zero(p: Path) -> tuple[bool, str]:
    saida = na_esteira(p, "resultado = {z: e.o_inspetor_roda_os_testes([f'camada-2-{z}']) for z in ('r0', 'r01', 'r1', 'r10')}")
    certo = all(saida[z].startswith("não rode") for z in ("r0", "r01")) and all(saida[z].startswith("rode os testes") for z in ("r1", "r10"))
    return certo, repr(saida)


def foto_sem_zero(p: Path) -> tuple[bool, str]:
    for nome in ("camada-2-r0", "camada-2-r01", "camada-2-r1", "camada-2-r10"):
        escrever(p, f".delta-11/quadro/{nome}/abertura.md", "# Abertura\n")
        escrever(p, f".delta-11/esteira/pendente/{nome}/foto.json", '{"head": "a", "arquivos": {}}')
    achadas = na_esteira(p, "resultado = sorted(f[0] for f in e.fotos_do_pendente())")
    return achadas == ["camada-2-r1", "camada-2-r10"], repr(achadas)


def terceira_camada_sem_zero(p: Path) -> tuple[bool, str]:
    for pasta in (p / ".delta-11/quadro").glob("camada-3*"):  # o produto de mentira já nasce com a Camada 3 aberta
        shutil.rmtree(pasta)
    visto = na_esteira(p, "resultado = {}\n"
                          "for z in ('r0', 'r01', 'r1', 'r10'):\n"
                          "    pasta = Path('.delta-11/quadro/camada-3-' + z)\n"
                          "    pasta.mkdir(parents=True)\n"
                          "    (pasta / 'abertura.md').write_text('# Abertura\\n', encoding='utf-8')\n"
                          "    resultado[z] = e.terceira_camada_aberta()\n"
                          "    shutil.rmtree(pasta)")
    return visto == {"r0": False, "r01": False, "r1": True, "r10": True}, repr(visto)


def camada_que_deve_sem_zero(p: Path) -> tuple[bool, str]:
    falso = ("def camadas_que_devem(raiz):\n    return [(2, ['falta o fruto'])]\n\n"
             "def dizer_o_que_devem(devendo):\n    return 'Camada 2: falta o fruto.'\n")
    escrever(p, ".claude/hooks/delta-11/conferencia.py", falso)
    visto = na_esteira(p, "resultado = {}\n"
                          "for z in ('r0', 'r01', 'r1', 'r10'):\n"
                          "    pasta = Path('.delta-11/quadro/camada-2-' + z)\n"
                          "    pasta.mkdir(parents=True, exist_ok=True)\n"
                          "    (pasta / 'abertura.md').write_text('# Abertura\\n', encoding='utf-8')\n"
                          "    try:\n"
                          "        e.conferir_as_camadas_que_passaram(['front'])\n"
                          "        resultado[z] = 'passou'\n"
                          "    except e.Recusa:\n"
                          "        resultado[z] = 'recusou'\n"
                          "    shutil.rmtree(pasta)")
    return visto == {"r0": "recusou", "r01": "recusou", "r1": "passou", "r10": "passou"}, repr(visto)


CASOS.append(("reaberta r0/r01: a mensagem do Inspetor não a toma por camada da base", mensagem_do_inspetor_sem_zero))
CASOS.append(("reaberta r0/r01: a foto do trabalho parado não vale para ela", foto_sem_zero))
CASOS.append(("reaberta r0/r01: não abre o prazo das cópias da Camada 3", terceira_camada_sem_zero))
CASOS.append(("reaberta r0/r01: não libera a entrega enquanto a camada deve o fruto", camada_que_deve_sem_zero))


def armazem_no_ambiente_dos_comandos(p: Path) -> tuple[bool, str]:
    """O endereço do armazém das bibliotecas e o da memória do pnpm vão no ambiente que a esteira monta para os comandos do produto e para a
    instalação da montagem. Na caixa do Mac e do Linux a própria caixa os repõe, então um comando que os ecoasse passaria com a esteira
    quebrada: este caso chama as funções da esteira. Sem a caixa (já dentro de outra, ou no Windows), o comando vê o que ela pôs."""
    shutil.copy2(MOTOR / "ganchos" / "carimbo.py", p / ".claude/hooks/delta-11" / "carimbo.py")
    casa = p.parent / f"{p.name}-casa"
    casa.mkdir()
    (casa / ".pulso-de-mentira").write_text("", encoding="utf-8")
    programa = ("import os, sys\n"
                "arquivo = os.path.abspath('.claude/hooks/delta-11/esteira.py')\n"
                "fonte = open(arquivo, encoding='utf-8').read()\n"
                "g = {'__name__': 'esteira_do_pulso', '__file__': arquivo}\n"
                "sys.argv = ['esteira.py']\n"
                "exec(compile(fonte[:fonte.index('\\nif sys.stdout is not None:\\n    sys.stdout = SaidaSemLeitor')], arquivo, 'exec'), g)\n"
                "for ambiente in (g['ambiente_do_produto'](), g['ambiente_da_montagem']('.', {}, 'instalar')):\n"
                "    print(ambiente.get('PNPM_CONFIG_STORE_DIR', 'FALTA'))\n"
                "    print(ambiente.get('PNPM_CONFIG_CACHE_DIR', 'FALTA'))\n")
    feito = subprocess.run([sys.executable, "-I", "-B", "-c", programa], cwd=p, capture_output=True, text=True, timeout=120, encoding="utf-8",
                           errors="replace", env={**AMBIENTE, "DELTA11_PULSO_CASA": str(casa), "PNPM_CONFIG_STORE_DIR": "de-fora",
                                                  "PNPM_CONFIG_CACHE_DIR": "de-fora"})
    armazem = os.path.realpath(casa / ".delta-11" / "armazem-de-bibliotecas")
    esperado = [armazem, os.path.join(armazem, "memoria-do-pnpm")] * 2
    return feito.stdout.splitlines() == esperado and os.path.isdir(armazem), feito.stdout + feito.stderr


CASOS.append(("O armazém das bibliotecas e a memória do pnpm vão no ambiente dos comandos do produto e da instalação da montagem, por cima do "
              "que vier de fora", armazem_no_ambiente_dos_comandos))


CASOS.append(("28/12: com duas equipes abertas, o sinal de rodando da entrega de uma equipe não leva o quadro da outra", o_sinal_leva_so_a_equipe_da_entrega))
CASOS.append(("28/12: a entrega do que é comum não marca nenhuma equipe no sinal de rodando", o_sinal_da_entrega_comum_nao_leva_equipe))

CASOS.append(("28/12: com duas equipes abertas, o `--testar-quadro` da camada não marca nenhuma equipe no sinal", sinal_do_testar_quadro("camada-3", ["camada-3"])))
CASOS.append(("28/12: o `--testar-quadro` de uma equipe marca no sinal só a equipe dela", sinal_do_testar_quadro("funcionalidade-carrinho", ["camada-3", "funcionalidade-carrinho"])))

# ---------------------------------------------------------------- 28/12 (v7.1.23): alarme falso de senha e revisão antes do GitHub
# Regra das empresas: barra só o que tem certeza; o resto avisa. O aviso é uma linha da saída da esteira que começa com "Aviso:" e diz o
# arquivo e a linha (nunca o valor); a entrega com aviso ENTRA.
def avisou(resultado: tuple[int, str], arquivo: str, linha: int) -> bool:
    return any(l.strip().startswith("Aviso:") and arquivo in l and f"linha {linha}" in l for l in resultado[1].splitlines())


def avisos_do_arquivo(resultado: tuple[int, str], arquivo: str) -> list[str]:
    return [l for l in resultado[1].splitlines() if l.strip().startswith("Aviso:") and arquivo in l]


def entregar_na_tela(p: Path, texto: str, arquivo: str = "src/telas/inicio.js") -> tuple[int, str]:
    escrever(p, arquivo, texto)
    aprovar_amostra(p, {arquivo: texto})
    return esteira(p, "front", arquivo)


def valor_com_cara_de_chave() -> str:
    import secrets as _segredos
    letras = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    return "".join(_segredos.choice(letras) for _ in range(20)) + "7Qz"


def regra_generica_so_avisa_na_entrega(p: Path) -> tuple[bool, str]:
    """2.1: um valor escrito numa variável de segredo (sem formato de fornecedor) entra com aviso (arquivo e linha, sem o valor)."""
    valor = valor_com_cara_de_chave()
    r = entregar_na_tela(p, f'BOM 60\nconst SECRET_KEY = "{valor}";\n')
    return entrou(r) and avisou(r, "src/telas/inicio.js", 2) and valor not in r[1], r[1]


def codigo_do_alarme_de_28_12_entra_sem_aviso(p: Path) -> tuple[bool, str]:
    """2.1: as linhas do alarme falso de 28/12 (generalizadas) entram sem recusa e sem aviso."""
    codigo = ("BOM 61\nconst focoNaChave = foco?.closest('.lista')\nconst item = { chave: \"teste-chave-1\" as string | null };\n"
              "chamar(\"ligar\", { p_chave: \"teste-chave-1\" });\nconst token = usuario!.sessao.token\n")
    r = entregar_na_tela(p, codigo)
    return entrou(r) and not avisos_do_arquivo(r, "src/telas/inicio.js"), r[1]


def segredo_de_verdade_continua_recusado(p: Path) -> tuple[bool, str]:
    """1.2: uma chave com formato de fornecedor continua recusada, sem mostrar a chave (proteção)."""
    chave = "sk_" + "live_" + valor_com_cara_de_chave()
    r = entregar_na_tela(p, f'BOM 62\nconst k = "{chave}";\n')
    return recusou(r, "chave do Stripe") and chave not in r[1], r[1]


def o_dono_pediu_so_avisa(p: Path) -> tuple[bool, str]:
    """3.2: "o dono pediu" e "a dona pediu" passam a aviso (um app com donos diz isso no próprio assunto), também dentro de `{/* */}`."""
    r1 = entregar_na_tela(p, "BOM 63\nconst t = <p>{/* o dono pediu um título maior */}Olá</p>;\n")
    r2 = entregar_na_tela(p, "BOM 64\n// a dona pediu o botão à direita\n")
    return (entrou(r1) and avisou(r1, "src/telas/inicio.js", 2) and entrou(r2) and avisou(r2, "src/telas/inicio.js", 2)), r1[1] + r2[1]


def conversa_no_comentario_de_chaves_recusa(p: Path) -> tuple[bool, str]:
    """3.2: a trava das frases de conversa vê o comentário do JSX (`{/* */}`)."""
    r = entregar_na_tela(p, "BOM 65\nconst t = <p>{/* conforme combinado, o título fica maior */}Olá</p>;\n")
    return recusou(r, "o comentário fala da conversa"), r[1]


def conversa_no_comentario_do_fim_da_linha_recusa(p: Path) -> tuple[bool, str]:
    """3.2: a trava vê o `/* */` no fim da linha de código."""
    r = entregar_na_tela(p, "BOM 66\nconst x = 1 /* conforme combinado */\n")
    return recusou(r, "o comentário fala da conversa"), r[1]


def conversa_na_docstring_do_python_recusa(p: Path) -> tuple[bool, str]:
    """3.2: a trava vê o texto explicativo do Python (docstring), numa linha só e no meio de um de várias linhas."""
    uma = 'def somar(a, b):\n    """Soma os dois, conforme combinado com o dono."""\n    return a + b\n'
    r1 = entregar_na_tela(p, uma, "src/telas/contas.py")
    varias = 'def subtrair(a, b):\n    """\n    Tira b de a.\n    Conforme combinado, nunca dá negativo.\n    """\n    return max(a - b, 0)\n'
    r2 = entregar_na_tela(p, varias, "src/telas/contas2.py")
    return recusou(r1, "o comentário fala da conversa") and recusou(r2, "o comentário fala da conversa"), r1[1] + r2[1]


def as_requested_sozinho_entra(p: Path) -> tuple[bool, str]:
    """3.2: "as requested" sozinho sai da lista (é inglês comum sobre o produto)."""
    r = entregar_na_tela(p, "BOM 67\n// totals round up, as requested by the client\n")
    return entrou(r), r[1]


def caminho_da_pasta_pessoal_no_comentario_so_avisa(p: Path) -> tuple[bool, str]:
    """7.7 (troca o 3.3): o caminho da pasta pessoal deste computador num comentário só avisa (arquivo e linha); um caminho de exemplo não avisa."""
    casa = str(Path.home())
    r1 = entregar_na_tela(p, f"BOM 68\n// copiado de {casa}/projetos/loja/carrinho.js\n")
    exemplo = "/home/outra-pessoa/" if casa.startswith("/home/usuario") else "/home/usuario/"
    r2 = entregar_na_tela(p, f"BOM 70\n// no servidor, o arquivo fica em {exemplo}loja/carrinho.js\n")
    return (entrou(r1) and avisou(r1, "src/telas/inicio.js", 2) and entrou(r2) and not avisos_do_arquivo(r2, "src/telas/inicio.js")), r1[1] + r2[1]


def codigo_desligado_no_comentario_so_avisa(p: Path) -> tuple[bool, str]:
    """3.4: código desligado em comentário só avisa; um comentário que explica o porquê entra sem aviso."""
    r1 = entregar_na_tela(p, "BOM 71\n// const total = somar(itens, desconto);\n")
    r2 = entregar_na_tela(p, "BOM 72\n// o total arredonda para cima porque a loja cobra centavos inteiros\n")
    return (entrou(r1) and avisou(r1, "src/telas/inicio.js", 2) and entrou(r2) and not avisos_do_arquivo(r2, "src/telas/inicio.js")), r1[1] + r2[1]


CASOS.append(("28/12: valor escrito numa variável de segredo, sem formato de fornecedor, entra com aviso (arquivo e linha, sem o valor)", regra_generica_so_avisa_na_entrega))
CASOS.append(("28/12: as linhas do alarme falso de 28/12 (?., !., valor de teste) entram sem recusa e sem aviso", codigo_do_alarme_de_28_12_entra_sem_aviso))
CASOS.append(("28/12: chave com formato de fornecedor continua recusada, sem mostrar a chave", segredo_de_verdade_continua_recusado))
CASOS.append(("28/12: \"o dono pediu\" e \"a dona pediu\" no comentário só avisam, também em {/* */}", o_dono_pediu_so_avisa))
CASOS.append(("28/12: frase de conversa em {/* */} é recusada", conversa_no_comentario_de_chaves_recusa))
CASOS.append(("28/12: frase de conversa em /* */ no fim da linha de código é recusada", conversa_no_comentario_do_fim_da_linha_recusa))
CASOS.append(("28/12: frase de conversa na docstring do Python (uma linha e várias) é recusada", conversa_na_docstring_do_python_recusa))
CASOS.append(("28/12: \"as requested by the client\" entra (\"as requested\" sozinho saiu da lista)", as_requested_sozinho_entra))
CASOS.append(("28/12 7.7: o caminho exato da pasta pessoal deste computador num comentário só avisa (arquivo e linha); /home/usuario/ de exemplo entra sem aviso", caminho_da_pasta_pessoal_no_comentario_so_avisa))
CASOS.append(("28/12: código desligado em comentário só avisa; comentário que explica o porquê entra sem aviso", codigo_desligado_no_comentario_so_avisa))


# ---------------------------------------------------------------- 28/12 (v7.1.23): CONTRATO das seções 6 e 7 para quem escreve o código
# Seção 6 (esteira.py), o repositório público, Caminho A:
#  - Antes de TODO envio ao origin (o primeiro, em `ligar_o_remoto`, e o de cada entrega, em `enviar`), quando o origin é endereço de rede
#    (https/http, `ssh://`, `git@máquina:caminho`, apelido do git por `url.<x>.insteadOf` e apelido do ssh, que `ssh -G <apelido>` resolve
#    para a máquina), a esteira pergunta sem login: `git -c credential.helper= ls-remote https://<máquina>/<caminho>` com
#    GIT_TERMINAL_PROMPT=0 (o `git@` e o `ssh://` viram https; o `gh` não entra, a conferência funciona sem ele).
#  - Respondeu: o repositório é público. No `--remoto`: RECUSOU dizendo público, que se volta a privado ou se usa a cópia limpa, e nada
#    é enviado. Na entrega: ENTROU aqui, nada é enviado, e um ALERTA diz público, privado e cópia limpa.
#  - Pediu login: é privado, o envio segue como hoje. Não respondeu (sem internet): segue como hoje ("o remoto não responde" no
#    `--remoto`; "ALERTA: o envio ao remoto falhou" na entrega).
#  - Pasta deste computador como remoto não é conferida (não é pública nem privada). A cópia limpa é pública de propósito: não é conferida.
#  - Cópia limpa: a linha `repositorio-publico: <endereço>` no esteira-comandos.txt (chave nova aceita por `ler_comandos`). A cada entrega
#    que entra, a esteira manda ao `main` desse endereço um commit novo cujo pai é o commit anterior da própria cópia (histórico em linha,
#    sem nenhum commit do produto, sem gravação antiga), com a árvore de agora menos FORA_DA_COPIA_LIMPA (.delta-11/, .claude/, .codex/,
#    CLAUDE.md, AGENTS.md, o programa `esteira` e esteira-comandos.txt). Se a cópia não responder: ENTROU, com ALERTA que diz "cópia limpa".
# Seção 7 (esteira.py):
#  - 7.7 `pasta_pessoal_na_linha(linha: str, casa: str) -> bool`, função pura: normaliza as duas barras, a barra dobrada de texto
#    escapado, `/mnt/c/` e `/c/` para `C:/`, ignora maiúsculas quando a casa tem letra de disco; o nome termina ali (depois vem barra,
#    aspas, espaço ou o fim). Na entrega, o caminho da pasta pessoal num comentário só avisa (`Aviso:` com arquivo e linha).
#  - 7.7 docstring e comentário do Python vêm do `tokenize` (três aspas simples ou duplas; `#` dentro de texto não é comentário). Fora do
#    Python, `#` só é comentário nas extensões onde ele é (Python, shell, Ruby, YAML, TOML...), nunca em .js/.ts/.html/.css.
#  - 7.6 a entrega lê UTF-16 (com e sem BOM) em vez de pular o arquivo, e acha nele os formatos de fornecedor.
#  - 7.2 o guardador do registro continua barrando a regra fina (valor escrito numa variável de segredo).
#  - 7.1 aviso com dono: cada aviso da entrega vai também a `.delta-11/quadro/<quadro>/avisos.md`, uma linha `- <arquivo>, linha <n>:
#    <tipo>` (nunca o valor). Resposta do Inspetor: `Aval: <arquivo>, linha <n> — <por quê>` no mesmo arquivo, ou tirar a linha do código.
#    Aviso sem resposta NUNCA recusa: no envio à cópia limpa a esteira envia, lista na saída os sem resposta (linha com "sem resposta",
#    arquivo e "linha <n>", sem o valor) e grava `.delta-11/avisos-sem-resposta.md` para o ATLAS perguntar ao dono se tira ou troca. O
#    respondido sai da lista. Valor do cofre e do .env e formato de fornecedor seguem barrando.
# ---------------------------------------------------------------- 28/12 (v7.1.23), seção 6: o repositório público (Caminho A)
# Sem internet: um `git` de mentira no PATH passa ao git de verdade tudo o que não fala com a rede; `ls-remote`, `fetch`, `push`, `pull` e
# `clone` para um endereço de rede (https, `git@`, `ssh://`, apelido) vão a um repositório nu daqui, conforme `enderecos.json`, e cada um é
# anotado em `chamadas` (o subcomando, o endereço e se ia com login). "Com login" é o que o git deste computador mandaria: o ajudante de senha
# do computador (de mentira, para todos os endereços, como o das chaves do Mac e o do Windows), o do `gh` que a esteira põe, e o `-c` da
# chamada; `credential.helper=` vazio no `-c` tira todos. Pelo `ssh`, sempre com login. Repositório privado sem login: "could not read
# Username", como o GitHub responde. Pasta deste computador (os outros casos) não passa por aqui.
GIT_DE_MENTIRA_DA_REDE = (Path(__file__).resolve().parent / "git-de-mentira-da-rede.py")


def rede_de_mentira(p: Path, enderecos: dict[str, bool], *, cenario: str = "", gh: str = "logado-privado",
                    apelidos_do_ssh: dict[str, str] | None = None) -> tuple[dict[str, str], Path, dict[str, Path]]:
    """`enderecos`: {"https:github.com/dono/loja": True (público) ou False (privado)}; cada um ganha um repositório nu. A forma `ssh:` do
    mesmo lugar aponta para o mesmo repositório. `gh`: logado-privado, logado-publico ou sem-login. Devolve (ambiente, pasta, os nus)."""
    pasta = p.parent / f"rede-{p.name}"
    pasta.mkdir()
    nus: dict[str, Path] = {}
    mapa = {}
    for chave, publico in enderecos.items():
        lugar = chave.split(":", 1)[1]
        if lugar not in nus:
            nus[lugar] = pasta / ("nu-" + re.sub(r"[^a-z0-9]+", "-", lugar) + ".git")
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(nus[lugar])], capture_output=True, env=AMBIENTE)
        mapa[chave] = {"bare": str(nus[lugar]), "publico": publico}
        for meio in ("https", "ssh"):  # o mesmo lugar, pelos dois meios
            mapa.setdefault(f"{meio}:{lugar}", mapa[chave])
    (pasta / "enderecos.json").write_text(json.dumps(mapa), encoding="utf-8")
    (pasta / "cenario").write_text(cenario, encoding="utf-8")
    (pasta / "git-de-verdade").write_text(shutil.which("git", path=AMBIENTE.get("PATH")) or "/usr/bin/git", encoding="utf-8")
    shutil.copy2(GIT_DE_MENTIRA_DA_REDE, pasta / "git-de-mentira-da-rede.py")
    programas = {
        "git": f'#!/bin/sh\ncase " $* " in\n  *" ls-remote "*|*" fetch "*|*" push "*|*" pull "*|*" clone "*) exec "{sys.executable}" -I -B "{pasta}/git-de-mentira-da-rede.py" "$@" ;;\nesac\nexec "$(cat "{pasta}/git-de-verdade")" "$@"\n',
        "ajudante-do-computador": f'#!/bin/sh\n[ "$1" = get ] || exit 0\ncat > /dev/null\n[ -f "{pasta}/com-login" ] || exit 0\nprintf "username=pessoa\\npassword=senha-do-computador-de-mentira\\n"\n',
        "gh": (f'#!/bin/sh\nCENARIO="{gh}"\ncase "$1 $2" in\n'
               '  "auth git-credential") [ "$3" = get ] || exit 0; cat > /dev/null; [ "$CENARIO" = sem-login ] && exit 1; printf "protocol=https\\nhost=github.com\\nusername=x-access-token\\npassword=senha-do-gh-de-mentira\\n" ;;\n'
               '  "auth status") [ "$CENARIO" = sem-login ] && exit 1; exit 0 ;;\n'
               '  "repo view") [ "$CENARIO" = sem-login ] && exit 1; if [ "$CENARIO" = logado-publico ]; then echo \'{"visibility":"PUBLIC"}\'; else echo \'{"visibility":"PRIVATE"}\'; fi ;;\n'
               '  "repo create") exit 1 ;;\nesac\nexit 0\n'),
        "ssh": ("#!/bin/sh\n[ \"$1\" = -G ] || { echo 'ssh: sem internet no pulso' >&2; exit 255; }\ncase \"$2\" in\n"
                + "".join(f'  {apelido}) printf "hostname {maquina}\\nuser git\\nport 22\\n" ;;\n' for apelido, maquina in (apelidos_do_ssh or {}).items())
                + '  *) printf "hostname %s\\nuser git\\nport 22\\n" "$2" ;;\nesac\n'),
    }
    for nome, texto in programas.items():
        (pasta / nome).write_text(texto, encoding="utf-8")
        (pasta / nome).chmod(0o755)
    (pasta / "gitconfig-do-computador").write_text(f"[credential]\n\thelper = !{pasta}/ajudante-do-computador\n", encoding="utf-8")
    (pasta / "com-login").write_text("", encoding="utf-8")
    return {"PATH": f"{pasta}{os.pathsep}{AMBIENTE.get('PATH', '')}"}, pasta, nus


def chamadas_da_rede(pasta: Path) -> list[dict]:
    arquivo = pasta / "chamadas"
    return [json.loads(l) for l in arquivo.read_text(encoding="utf-8").splitlines() if l.strip()] if arquivo.is_file() else []


def pergunta_sem_login_antes_do_envio(chamadas: list[dict], maquina_e_caminho: str) -> bool:
    """Houve um `ls-remote` sem login, por https, ao lugar dito, antes do primeiro `push` ao mesmo lugar."""
    envios = [n for n, c in enumerate(chamadas) if c["sub"] == "push" and c["chave"].endswith(":" + maquina_e_caminho)]
    perguntas = [n for n, c in enumerate(chamadas) if c["sub"] == "ls-remote" and not c["login"] and c["chave"] == "https:" + maquina_e_caminho]
    return bool(perguntas) and (not envios or perguntas[0] < envios[0])


def enviou_a(chamadas: list[dict], maquina_e_caminho: str) -> bool:
    return any(c["sub"] == "push" and c["chave"].endswith(":" + maquina_e_caminho) for c in chamadas)


def tem_ramo(nu: Path, ramo: str = "main") -> bool:
    return bool(git(nu, "rev-parse", "-q", "--verify", f"refs/heads/{ramo}"))


def recusa_do_publico(r: tuple[int, str]) -> bool:
    """O `--remoto` para um repositório público: RECUSOU, dizendo que é público e oferecendo voltar a privado ou a cópia limpa."""
    texto = r[1].lower()
    return recusou(r, "públic") and "privad" in texto and "cópia limpa" in texto and "remoto ligado" not in texto


def ligar_publico(p: Path, endereco: str, chave: str, **mais) -> tuple[bool, str]:
    ambiente, pasta, nus = rede_de_mentira(p, {chave: True}, **mais)
    r = esteira(p, "back", "--remoto", endereco, **ambiente)
    lugar = chave.split(":", 1)[1]
    chamadas = chamadas_da_rede(pasta)
    certo = recusa_do_publico(r) and not tem_ramo(nus[lugar]) and not enviou_a(chamadas, lugar) and pergunta_sem_login_antes_do_envio(chamadas, lugar)
    return certo, r[1] + "\nchamadas: " + json.dumps(chamadas)


def ligar_publico_no_github(p: Path) -> tuple[bool, str]:
    """6: o primeiro envio também passa pela conferência. GitHub público por https (o gh diria privado, de propósito): não envia."""
    return ligar_publico(p, "https://github.com/dono/loja.git", "https:github.com/dono/loja")


def ligar_publico_pelo_endereco_git_arroba(p: Path) -> tuple[bool, str]:
    """6: o endereço `git@github.com:dono/loja.git` é perguntado como `https://github.com/dono/loja` sem login."""
    return ligar_publico(p, "git@github.com:dono/loja.git", "https:github.com/dono/loja")


def ligar_publico_no_gitlab(p: Path) -> tuple[bool, str]:
    """6: vale para o GitLab (o ajudante de senha do computador daria login: a pergunta tem de ir sem ele)."""
    return ligar_publico(p, "https://gitlab.com/grupo/loja.git", "https:gitlab.com/grupo/loja")


def ligar_publico_no_bitbucket(p: Path) -> tuple[bool, str]:
    """6: vale para o Bitbucket, também pelo endereço `git@`."""
    return ligar_publico(p, "git@bitbucket.org:time/loja.git", "https:bitbucket.org/time/loja")


def ligar_publico_sem_gh(p: Path) -> tuple[bool, str]:
    """6: vale sem `gh` logado (o gh de mentira diz que não há login; a conferência é só pelo git)."""
    return ligar_publico(p, "https://github.com/dono/loja.git", "https:github.com/dono/loja", gh="sem-login")


def ligar_publico_por_apelido_do_git(p: Path) -> tuple[bool, str]:
    """6: endereço com apelido do git (`url.<base>.insteadOf`): `gh:dono/loja` é o GitHub."""
    git(p, "config", "url.https://github.com/.insteadOf", "gh:")
    return ligar_publico(p, "gh:dono/loja", "https:github.com/dono/loja")


def ligar_publico_por_apelido_do_ssh(p: Path) -> tuple[bool, str]:
    """6: endereço com apelido do ssh (`Host github-pessoal` no ~/.ssh/config): a máquina de verdade sai de `ssh -G`."""
    return ligar_publico(p, "git@github-pessoal:dono/loja.git", "https:github.com/dono/loja", apelidos_do_ssh={"github-pessoal": "github.com"})


def ligar_privado_pergunta_e_envia(p: Path) -> tuple[bool, str]:
    """6: privado (sem login pede login): segue e envia, depois da pergunta sem login."""
    ambiente, pasta, nus = rede_de_mentira(p, {"https:github.com/dono/loja": False})
    r = esteira(p, "back", "--remoto", "https://github.com/dono/loja.git", **ambiente)
    chamadas = chamadas_da_rede(pasta)
    certo = (entrou(r) or "remoto ligado" in r[1]) and git(nus["github.com/dono/loja"], "rev-parse", "main") == git(p, "rev-parse", "HEAD")
    return certo and pergunta_sem_login_antes_do_envio(chamadas, "github.com/dono/loja"), r[1] + "\nchamadas: " + json.dumps(chamadas)


def ligar_privado_pelo_ssh_pergunta_por_https(p: Path) -> tuple[bool, str]:
    """6: privado pelo `git@`: a pergunta vai por https sem login; o envio, pelo ssh, segue."""
    ambiente, pasta, nus = rede_de_mentira(p, {"https:github.com/dono/loja": False, "ssh:github.com/dono/loja": False})
    r = esteira(p, "back", "--remoto", "git@github.com:dono/loja.git", **ambiente)
    chamadas = chamadas_da_rede(pasta)
    certo = "remoto ligado" in r[1] and git(nus["github.com/dono/loja"], "rev-parse", "main") == git(p, "rev-parse", "HEAD")
    return certo and pergunta_sem_login_antes_do_envio(chamadas, "github.com/dono/loja"), r[1] + "\nchamadas: " + json.dumps(chamadas)


def ligar_sem_internet_continua_recusando(p: Path) -> tuple[bool, str]:
    """6: sem internet, segue como hoje: o `--remoto` diz que o remoto não responde (proteção)."""
    ambiente, pasta, nus = rede_de_mentira(p, {"https:github.com/dono/loja": False}, cenario="sem-internet")
    r = esteira(p, "back", "--remoto", "https://github.com/dono/loja.git", **ambiente)
    return recusou(r, "não responde") and not tem_ramo(nus["github.com/dono/loja"]), r[1]


def com_origem_na_rede(p: Path, endereco: str, chave: str, publico: bool, **mais) -> tuple[dict[str, str], Path, Path]:
    """Um produto cujo `origin` é um endereço de rede, que já tem o main (enviado direto ao repositório nu, antes da conferência existir)."""
    ambiente, pasta, nus = rede_de_mentira(p, {chave: publico}, **mais)
    nu = nus[chave.split(":", 1)[1]]
    git(p, "remote", "add", "origin", endereco)
    git(p, "push", "-q", str(nu), "main:main")
    (pasta / "chamadas").unlink(missing_ok=True)
    return ambiente, pasta, nu


def entrega_com_origem_publica_nao_envia(p: Path) -> tuple[bool, str]:
    """6: a cada entrega a conferência vale; o repositório ficou público depois de ligado (o gh diz privado: a resposta sem login é que vale).
    A entrega ENTRA aqui, nada vai ao remoto, e um ALERTA diz que é público e oferece voltar a privado ou a cópia limpa."""
    ambiente, pasta, nu = com_origem_na_rede(p, "https://github.com/dono/loja.git", "https:github.com/dono/loja", True)
    antes = git(nu, "rev-parse", "main")
    r = entregar_com(p, "BOM 80\n", ambiente)
    chamadas = chamadas_da_rede(pasta)
    alerta = [l for l in r[1].splitlines() if l.strip().startswith("ALERTA") and "públic" in l.lower()]
    certo = (entrou(r) and git(nu, "rev-parse", "main") == antes and not enviou_a(chamadas, "github.com/dono/loja") and bool(alerta)
             and "cópia limpa" in r[1].lower() and pergunta_sem_login_antes_do_envio(chamadas, "github.com/dono/loja"))
    return certo, r[1] + "\nchamadas: " + json.dumps(chamadas)


def entrega_com_origem_privada_pergunta_e_envia(p: Path) -> tuple[bool, str]:
    """6: entrega com o remoto privado: a pergunta sem login vem antes do envio, e o envio sobe."""
    ambiente, pasta, nu = com_origem_na_rede(p, "https://github.com/dono/loja.git", "https:github.com/dono/loja", False)
    r = entregar_com(p, "BOM 81\n", ambiente)
    chamadas = chamadas_da_rede(pasta)
    return (entrou(r) and git(nu, "rev-parse", "main") == git(p, "rev-parse", "HEAD")
            and pergunta_sem_login_antes_do_envio(chamadas, "github.com/dono/loja")), r[1] + "\nchamadas: " + json.dumps(chamadas)


def entrega_sem_internet_avisa_como_hoje(p: Path) -> tuple[bool, str]:
    """6: sem internet na entrega, segue como hoje: ENTROU aqui e o ALERTA do envio que falhou (proteção)."""
    ambiente, pasta, nu = com_origem_na_rede(p, "https://github.com/dono/loja.git", "https:github.com/dono/loja", False)
    (pasta / "cenario").write_text("sem-internet", encoding="utf-8")
    r = entregar_com(p, "BOM 82\n", ambiente)
    return entrou(r) and "ALERTA: o envio ao remoto falhou" in r[1], r[1]


def entrega_com_origem_local_nao_pergunta(p: Path) -> tuple[bool, str]:
    """6: um remoto que é uma pasta deste computador não é público nem privado: envia sem a pergunta (os outros casos do pulso usam assim)."""
    bare = remoto_de(p)
    r = entregar_com(p, "BOM 83\n", {})
    return entrou(r) and git(bare, "rev-parse", "main") == git(p, "rev-parse", "HEAD") and "públic" not in r[1].lower(), r[1]


def entregar_com(p: Path, texto: str, ambiente: dict[str, str], arquivo: str = "src/telas/inicio.js") -> tuple[int, str]:
    escrever(p, arquivo, texto)
    aprovar_amostra(p, {arquivo: texto})
    return esteira(p, "front", arquivo, **ambiente)


# A cópia limpa: a linha `repositorio-publico: <endereço>` em esteira-comandos.txt. O repositório de trabalho (origin) fica privado; a cada entrega
# que entra, a esteira atualiza o `main` da cópia limpa com um commit novo, filho só do commit anterior da própria cópia (histórico próprio, nunca
# as gravações do trabalho), com a árvore do HEAD menos `.delta-11/`, `.claude/`, `.codex/`, `CLAUDE.md`, `AGENTS.md`, `esteira` e
# `esteira-comandos.txt`. A cópia limpa é pública de propósito: a conferência do público não vale para ela. Falhou: ENTROU, com um ALERTA.
FORA_DA_COPIA_LIMPA = (".delta-11/", ".claude/", ".codex/", "CLAUDE.md", "AGENTS.md", "esteira", "esteira-comandos.txt")


def com_copia_limpa(p: Path, *, publico_responde: bool = True) -> tuple[dict[str, str], Path, Path, Path, str]:
    """O produto com origin privado e a linha da cópia limpa. Antes, um arquivo velho entra e sai do histórico (a cópia nunca o leva)."""
    enderecos = {"https:github.com/dono/loja": False}
    if publico_responde:
        enderecos["https:github.com/dono/loja-publica"] = True
    ambiente, pasta, nus = rede_de_mentira(p, enderecos)
    velho = "conteudo-velho-que-nunca-vai-a-copia-" + p.name + "\n"
    commit_por_baixo(p, {"src/antigo.js": velho}, "um arquivo que depois sai\n\nEsteira: entrou")
    commit_por_baixo(p, {"src/antigo.js": None, "CLAUDE.md": "instrucoes\n", "AGENTS.md": "instrucoes\n", ".codex/config.toml": "x = 1\n",
                         "esteira-comandos.txt": COMANDOS + "repositorio-publico: https://github.com/dono/loja-publica.git\n"},
                     "a cópia limpa\n\nEsteira: entrou")
    git(p, "checkout", "-q", "--", ".")
    git(p, "remote", "add", "origin", "https://github.com/dono/loja.git")
    git(p, "push", "-q", str(nus["github.com/dono/loja"]), "main:main")
    sha_do_velho = subprocess.run(["git", "hash-object", "--stdin"], input=velho, capture_output=True, text=True, env=AMBIENTE).stdout.strip()
    return ambiente, pasta, nus["github.com/dono/loja"], nus.get("github.com/dono/loja-publica", pasta / "nenhum"), sha_do_velho


def arquivos_de(nu: Path) -> list[str]:
    return [a for a in git(nu, "ls-tree", "-r", "--name-only", "main").splitlines() if a]


def copia_limpa_a_cada_entrega(p: Path) -> tuple[bool, str]:
    """6: duas entregas; a cópia limpa ganha 1 e depois 2 commits dela, em linha, sem nenhum commit do trabalho nem o arquivo velho, sem o que é do
    Delta-11, com o código de agora; o origin (privado) recebe o trabalho inteiro."""
    ambiente, pasta, privado, publico, sha_do_velho = com_copia_limpa(p)
    r1 = entregar_com(p, "BOM 84\n", ambiente)
    um = git(publico, "rev-list", "--count", "main") if tem_ramo(publico) else "0"
    r2 = entregar_com(p, "BOM 85\n", ambiente)
    dois = git(publico, "rev-list", "--count", "main") if tem_ramo(publico) else "0"
    nomes = arquivos_de(publico) if tem_ramo(publico) else []
    do_trabalho = git(p, "rev-list", "main").splitlines()
    compartilhados = [c for c in do_trabalho if subprocess.run(["git", "-C", str(publico), "cat-file", "-e", c], capture_output=True, env=AMBIENTE).returncode == 0]
    velho_la = subprocess.run(["git", "-C", str(publico), "cat-file", "-e", sha_do_velho], capture_output=True, env=AMBIENTE).returncode == 0
    fora = [a for a in nomes if any(a == f or (f.endswith("/") and a.startswith(f)) for f in FORA_DA_COPIA_LIMPA)]
    certo = (entrou(r1) and entrou(r2) and um == "1" and dois == "2" and not git(publico, "rev-list", "--merges", "main") and not compartilhados
             and not velho_la and not fora and "src/telas/inicio.js" in nomes and git(publico, "show", "main:src/telas/inicio.js") == "BOM 85"
             and git(privado, "rev-parse", "main") == git(p, "rev-parse", "HEAD"))
    return certo, r1[1] + r2[1] + f"\ncommits da cópia: {um} e {dois}; compartilhados: {len(compartilhados)}; velho lá: {velho_la}; fora: {fora}; nomes: {nomes}"


def copia_limpa_que_falha_avisa(p: Path) -> tuple[bool, str]:
    """6: a cópia limpa não responde: a entrega ENTRA (e vai ao origin), e um ALERTA diz que a cópia limpa não foi atualizada."""
    ambiente, pasta, privado, publico, _ = com_copia_limpa(p, publico_responde=False)
    r = entregar_com(p, "BOM 86\n", ambiente)
    alerta = [l for l in r[1].splitlines() if l.strip().startswith("ALERTA") and "cópia limpa" in l.lower()]
    return entrou(r) and bool(alerta) and git(privado, "rev-parse", "main") == git(p, "rev-parse", "HEAD"), r[1]


CASOS.append(("28/12 seção 6: `--remoto` para um GitHub público (o gh diria privado) não envia e oferece voltar a privado ou a cópia limpa", ligar_publico_no_github))
CASOS.append(("28/12 seção 6: `--remoto git@github.com:...` público é perguntado por https sem login e não envia", ligar_publico_pelo_endereco_git_arroba))
CASOS.append(("28/12 seção 6: `--remoto` para um GitLab público não envia (a pergunta vai sem o login do computador)", ligar_publico_no_gitlab))
CASOS.append(("28/12 seção 6: `--remoto` para um Bitbucket público pelo `git@` não envia", ligar_publico_no_bitbucket))
CASOS.append(("28/12 seção 6: `--remoto` para um público sem o gh logado não envia (a conferência é só pelo git)", ligar_publico_sem_gh))
CASOS.append(("28/12 seção 6: `--remoto` com apelido do git (insteadOf) para um público não envia", ligar_publico_por_apelido_do_git))
CASOS.append(("28/12 seção 6: `--remoto` com apelido do ssh para um público não envia", ligar_publico_por_apelido_do_ssh))
CASOS.append(("28/12 seção 6: `--remoto` privado: pergunta sem login primeiro e envia", ligar_privado_pergunta_e_envia))
CASOS.append(("28/12 seção 6: `--remoto git@` privado: pergunta por https sem login e envia pelo ssh", ligar_privado_pelo_ssh_pergunta_por_https))
CASOS.append(("28/12 seção 6: `--remoto` sem internet continua dizendo que o remoto não responde (proteção)", ligar_sem_internet_continua_recusando))
CASOS.append(("28/12 seção 6: entrega com o remoto que ficou público: ENTROU aqui, nada enviado, ALERTA com privado e cópia limpa", entrega_com_origem_publica_nao_envia))
CASOS.append(("28/12 seção 6: entrega com o remoto privado: pergunta sem login antes do envio, e o envio sobe", entrega_com_origem_privada_pergunta_e_envia))
CASOS.append(("28/12 seção 6: entrega sem internet: ENTROU e o ALERTA do envio que falhou, como hoje (proteção)", entrega_sem_internet_avisa_como_hoje))
CASOS.append(("28/12 seção 6: remoto que é uma pasta deste computador envia sem a pergunta (proteção)", entrega_com_origem_local_nao_pergunta))
CASOS.append(("28/12 seção 6: a cópia limpa a cada entrega: histórico próprio em linha, sem o que é do Delta-11 nem gravação antiga, código de agora", copia_limpa_a_cada_entrega))
CASOS.append(("28/12 seção 6: a cópia limpa que não responde: ENTROU, com ALERTA da cópia limpa", copia_limpa_que_falha_avisa))


# ---------------------------------------------------------------- 28/12 (v7.1.23), seção 7: consertos depois do ataque
def pasta_pessoal_reconhecida(p: Path) -> tuple[bool, str]:
    """7.7: `pasta_pessoal_na_linha(linha, casa) -> bool` (esteira.py). As duas barras, maiúsculas (no caminho do Windows), barra dobrada de
    texto escapado, `/mnt/c/` e `/c/`; o nome termina ali (`/Users/ana` não é `/Users/anabela`; `/root` não é `/rootPath`)."""
    casos = [
        ("/Users/ana", "// salvo em /Users/ana/projetos/loja", True),
        ("/Users/ana", "// fica em /Users/ana", True),
        ("/Users/ana", 'const p = "/Users/ana";', True),
        ("/Users/ana", "// importado de /Users/anabela/fotos no exemplo", False),
        ("/root", "# o pip instala em /root/.local/bin dentro do container", True),
        ("/root", "// /rootPath ver config", False),
        ("/home/node", "# WORKDIR /home/node/app", True),
        ("/home/node", "# WORKDIR /home/nodejs/app", False),
        ("C:\\Users\\dev", "// copie para C:\\Users\\dev\\loja", True),
        ("C:\\Users\\dev", "// copie para C:/Users/dev/loja", True),
        ("C:\\Users\\dev", "// ver c:\\users\\dev\\loja", True),
        ("C:\\Users\\dev", '// "C:\\\\Users\\\\dev\\\\loja"', True),
        ("C:\\Users\\dev", "// /mnt/c/Users/dev/loja (WSL)", True),
        ("C:\\Users\\dev", "// /c/Users/dev/loja (Git Bash)", True),
        ("C:\\Users\\dev", "// C:\\Users\\DEV\\loja", True),
        ("C:\\Users\\dev", "// C:\\Users\\developer\\loja", False),
        ("C:\\Users\\dev", "// D:\\Users\\dev\\loja", False),
    ]
    corpo = "resultado = [e.pasta_pessoal_na_linha(l, c) for c, l, _ in %r]" % (casos,)
    try:
        achados = na_esteira(p, corpo)
    except RuntimeError as erro:
        return False, str(erro)[-300:]
    errados = [(c, l, esperado) for (c, l, esperado), achado in zip(casos, achados) if achado != esperado]
    return not errados, "errados: " + repr(errados)


def docstring_com_aspas_simples_recusa(p: Path) -> tuple[bool, str]:
    """7.7: a docstring vem do `tokenize` do Python: também a de três aspas simples."""
    texto = "def somar(a, b):\n    '''Soma os dois, conforme combinado com o dono.'''\n    return a + b\n"
    r = entregar_na_tela(p, texto, "src/telas/contas3.py")
    return recusou(r, "o comentário fala da conversa"), r[1]


def cerquilha_dentro_de_texto_do_python_entra(p: Path) -> tuple[bool, str]:
    """7.7: um `#` dentro de um texto do Python não é comentário (o `tokenize` sabe), e o texto não é docstring: entra."""
    texto = 'def total():\n    msg = "Total # conforme combinado no pedido"\n    return msg\n'
    r = entregar_na_tela(p, texto, "src/telas/contas4.py")
    return entrou(r), r[1]


def cerquilha_no_texto_do_javascript_entra(p: Path) -> tuple[bool, str]:
    """7.7: no JavaScript e no HTML, `#` não é comentário: o texto da tela com uma frase de conversa depois de `#` entra."""
    r1 = entregar_na_tela(p, 'BOM 87\nconst msg = "Passo # 2 as discussed";\n')
    r2 = entregar_na_tela(p, "<p>Pagamento conforme combinado # com o cliente</p>\n", "src/telas/pagamento.html")
    return entrou(r1) and entrou(r2), r1[1] + r2[1]


def chave_em_utf16_sem_bom_recusa_na_entrega(p: Path) -> tuple[bool, str]:
    """7.6: a entrega lê UTF-16 em vez de pular o arquivo: uma chave com formato de fornecedor num arquivo UTF-16 LE sem BOM é recusada, sem o valor."""
    chave = "ghp_" + valor_com_cara_de_chave()[:16] + "Ab12Cd34Ef56Gh78Ij90"
    texto = f'const configuracao = {{ chave: "{chave}" }};\n'
    arquivo = "src/telas/configuracao.js"
    (p / arquivo).parent.mkdir(parents=True, exist_ok=True)
    (p / arquivo).write_bytes(texto.encode("utf-16-le"))
    base = git(p, "rev-parse", "HEAD")
    with tempfile.TemporaryDirectory() as tmp:
        ambiente = dict(AMBIENTE, GIT_INDEX_FILE=str(Path(tmp) / "indice"))
        subprocess.run(["git", "read-tree", base], cwd=p, env=ambiente, capture_output=True, check=True)
        subprocess.run(["git", "add", "-A", "--", arquivo], cwd=p, env=ambiente, capture_output=True, check=True)
        arvore = subprocess.run(["git", "write-tree"], cwd=p, env=ambiente, capture_output=True, text=True, check=True).stdout.strip()
    escrever(p, ".delta-11/quadro/camada-3/linhas/inspetor-90.md", f"Versão aprovada: {base}/{arvore}\n")
    r = esteira(p, "front", arquivo)
    return recusou(r, "") and "token do GitHub" in r[1] and chave not in r[1], r[1]


def registro_continua_barrando_a_regra_fina(p: Path) -> tuple[bool, str]:
    """7.2: o guardador do registro continua deixando fora a anotação com um valor escrito numa variável de segredo (a regra fina), sem o valor."""
    ganchos = p / ".claude/hooks/delta-11"
    for arquivo in ("guardar-registro.py", "motor.py", "segredos.py"):
        shutil.copy2(MOTOR / "ganchos" / arquivo, ganchos / arquivo)
    shutil.copytree(MOTOR / "ganchos" / "motores", ganchos / "motores", ignore=shutil.ignore_patterns("__pycache__"))
    remoto_de(p)
    valor = valor_com_cara_de_chave()
    escrever(p, ".delta-11/estado/com-senha.md", f'senha = "{valor}"\n')
    escrever(p, ".delta-11/estado/boa.md", "nada de segredo aqui\n")
    g = subprocess.run([sys.executable, "-I", "-B", str(ganchos / "guardar-registro.py"), "claude-code"], input="{}", capture_output=True, text=True, cwd=p,
                       env={**AMBIENTE, "CLAUDE_PROJECT_DIR": str(p)}, encoding="utf-8", errors="replace")
    aviso_arquivo = p / ".delta-11/esteira/registro-sem-segredo.txt"
    aviso = aviso_arquivo.read_text(encoding="utf-8") if aviso_arquivo.is_file() else ""
    return (g.returncode == 0 and no_head(p, ".delta-11/estado/boa.md") == "nada de segredo aqui\n" and no_head(p, ".delta-11/estado/com-senha.md") is None
            and ".delta-11/estado/com-senha.md, linha 1" in aviso and valor not in aviso), aviso + g.stderr[-300:]


# 7.1, aviso com dono (28/12): a suspeita não impede; só avisa e pergunta ao dono se quer mudar, tirar ou manter.
# Cada aviso da entrega vai também a `.delta-11/quadro/<quadro>/avisos.md`, uma linha `- <arquivo>, linha <n>: <o tipo>` (nunca o valor). O
# Inspetor responde com uma linha `Aval: <arquivo>, linha <n> — <por quê>` no mesmo arquivo, ou tirando a linha do código. Aviso sem resposta
# NUNCA recusa: no envio à cópia limpa (o repositório público) e no `laudo versao-final`, a esteira deixa passar, lista os que estão sem resposta
# (arquivo e linha, sem o valor) e grava `.delta-11/avisos-sem-resposta.md` para o ATLAS perguntar ao dono se quer tirar ou trocar.
AVISOS_SEM_RESPOSTA = ".delta-11/avisos-sem-resposta.md"


def aviso_vai_ao_arquivo_do_quadro(p: Path) -> tuple[bool, str]:
    """7.1: o aviso da entrega vai ao arquivo de avisos do quadro, com arquivo e linha, sem o valor."""
    valor = valor_com_cara_de_chave()
    r = entregar_na_tela(p, f'BOM 88\nconst SECRET_KEY = "{valor}";\n')
    arquivo = p / ".delta-11/quadro/camada-3/avisos.md"
    texto = arquivo.read_text(encoding="utf-8") if arquivo.is_file() else ""
    linha = [l for l in texto.splitlines() if l.startswith("- ") and "src/telas/inicio.js, linha 2" in l]
    return entrou(r) and bool(linha) and valor not in texto, r[1] + "\navisos.md: " + texto


def aviso_sem_resposta_nao_barra_a_copia_limpa(p: Path) -> tuple[bool, str]:
    """7.1: aviso sem resposta não recusa o envio à cópia limpa: ela é atualizada, a saída lista o aviso (arquivo e linha, sem o valor) e o ATLAS
    tem o arquivo para perguntar ao dono. Depois do `Aval:` do Inspetor, o aviso sai da lista."""
    ambiente, pasta, privado, publico, _ = com_copia_limpa(p)
    valor = valor_com_cara_de_chave()
    r1 = entregar_com(p, f'BOM 89\nconst SECRET_KEY = "{valor}";\n', ambiente)
    na_copia = tem_ramo(publico) and git(publico, "show", "main:src/telas/inicio.js").startswith("BOM 89")
    listado = [l for l in r1[1].splitlines() if "sem resposta" in l.lower() and "src/telas/inicio.js" in l and "linha 2" in l]
    para_o_atlas = (p / AVISOS_SEM_RESPOSTA).read_text(encoding="utf-8") if (p / AVISOS_SEM_RESPOSTA).is_file() else ""
    primeiro = (entrou(r1) and na_copia and bool(listado) and valor not in r1[1] and "src/telas/inicio.js" in para_o_atlas and "linha 2" in para_o_atlas
                and valor not in para_o_atlas)
    avisos = p / ".delta-11/quadro/camada-3/avisos.md"
    avisos.parent.mkdir(parents=True, exist_ok=True)
    with avisos.open("a", encoding="utf-8") as arquivo:
        arquivo.write("Aval: src/telas/inicio.js, linha 2 — é o texto de exemplo da tela de configuração\n")
    r2 = entregar_com(p, "outra\n", ambiente, "src/telas/outra.js")
    depois = (p / AVISOS_SEM_RESPOSTA).read_text(encoding="utf-8") if (p / AVISOS_SEM_RESPOSTA).is_file() else ""
    segundo = entrou(r2) and "src/telas/inicio.js, linha 2" not in depois and not [l for l in r2[1].splitlines() if "sem resposta" in l.lower() and "src/telas/inicio.js" in l]
    return primeiro and segundo, r1[1] + r2[1] + "\npara o ATLAS: " + para_o_atlas + " | depois: " + depois


CASOS.append(("28/12 7.7: `pasta_pessoal_na_linha` normaliza barras, maiúsculas, escapes, /mnt/c e /c, e o nome termina ali", pasta_pessoal_reconhecida))
CASOS.append(("28/12 7.7: docstring de três aspas simples com frase de conversa é recusada (pelo tokenize)", docstring_com_aspas_simples_recusa))
CASOS.append(("28/12 7.7: `#` dentro de um texto do Python não é comentário: entra", cerquilha_dentro_de_texto_do_python_entra))
CASOS.append(("28/12 7.7: `#` no texto do JavaScript e do HTML não é comentário: entra", cerquilha_no_texto_do_javascript_entra))
CASOS.append(("28/12 7.6: chave de fornecedor num arquivo UTF-16 LE sem BOM é recusada na entrega, sem o valor", chave_em_utf16_sem_bom_recusa_na_entrega))
CASOS.append(("28/12 7.2: o guardador do registro continua deixando fora a anotação com valor escrito numa variável de segredo", registro_continua_barrando_a_regra_fina))
CASOS.append(("28/12 7.1: o aviso da entrega vai a .delta-11/quadro/<quadro>/avisos.md, com arquivo e linha, sem o valor", aviso_vai_ao_arquivo_do_quadro))
CASOS.append(("28/12 7.1: aviso sem resposta não barra a cópia limpa: lista o aviso e grava para o ATLAS; o Aval: do Inspetor o tira da lista", aviso_sem_resposta_nao_barra_a_copia_limpa))

# ---------------------------------------------------------------- 28/12 (v7.1.23), seções 8 e 9: chaves públicas e iscas na entrega
# Contrato em testar-env.py (CONTRATO, "Chaves públicas por desenho" e "Iscas e lista de liberação"). A esteira lê a lista com
# segredos.ler_liberacoes(raiz) e passa a achar() e a possiveis_segredos() o arquivo entregue e as liberações. Valores montados na hora.
def _sinais(n: int, letras: str = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") -> str:
    import secrets as _segredos
    return "".join(_segredos.choice(letras) for _ in range(n))


def entregar_no_servidor(p: Path, texto: str, arquivo: str) -> tuple[int, str]:
    """No produto de ensaio, a pasta com território declarado é src/telas (do FRONT); o arquivo faz o papel da configuração do servidor."""
    return entregar_na_tela(p, texto, arquivo)


def isca_registrada_entra(p: Path) -> tuple[bool, str]:
    """9: a isca da AWS registrada na lista de liberação (impressão do valor + o arquivo) entra; a mesma isca sem a lista é recusada."""
    identificador = "AK" + "IA" + _sinais(16, "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567")
    segredo = _sinais(40, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/+")
    arquivo = "src/telas/aws.ini"
    texto = "[default]\naws_access_key_id = %s\naws_secret_access_key = %s\n" % (identificador, segredo)
    sem = entregar_no_servidor(p, texto, arquivo)
    escrever(p, ".delta-11/liberacoes/liberacoes.txt", "".join("%s\t%s\tisca no servidor\t2026-12-28\tdono\n" % (
        hashlib.sha256(v.encode("utf-8")).hexdigest(), arquivo) for v in (identificador, segredo)))
    com = entregar_no_servidor(p, texto, arquivo)
    return (recusou(sem, "chave da AWS") and entrou(com) and not avisos_do_arquivo(com, arquivo) and segredo not in sem[1] + com[1]
            and identificador not in sem[1] + com[1]), sem[1] + com[1]


def isca_registrada_para_outro_arquivo_recusa(p: Path) -> tuple[bool, str]:
    """9: a liberação é do valor mais o arquivo: a mesma isca noutro arquivo é recusada."""
    identificador = "AK" + "IA" + _sinais(16, "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567")
    escrever(p, ".delta-11/liberacoes/liberacoes.txt", "%s\tsrc/telas/aws.ini\tisca\t2026-12-28\tdono\n" % hashlib.sha256(
        identificador.encode("utf-8")).hexdigest())
    r = entregar_no_servidor(p, "aws_access_key_id = %s\n" % identificador, "src/telas/outra.ini")
    return recusou(r, "chave da AWS") and identificador not in r[1], r[1]


def chave_do_google_avisa_na_entrega(p: Path) -> tuple[bool, str]:
    """8: a `AIza` do Firebase entra com aviso (arquivo e linha, sem o valor), em vez de ser recusada."""
    chave = "AI" + "za" + _sinais(35, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
    r = entregar_na_tela(p, 'BOM 80\n  apiKey: "%s",\n' % chave)
    return entrou(r) and avisou(r, "src/telas/inicio.js", 2) and chave not in r[1], r[1]


def chave_publica_do_mapbox_entra_sem_aviso(p: Path) -> tuple[bool, str]:
    """8: a `pk.` do Mapbox entra sem aviso; a `sk.` é recusada como chave secreta do Mapbox."""
    import base64 as _b64, json as _json
    meio = _b64.urlsafe_b64encode(_json.dumps({"u": "conta", "a": _sinais(25)}).encode()).rstrip(b"=").decode()
    publica, secreta = "pk" + "." + meio + "." + _sinais(22), "sk" + "." + meio + "." + _sinais(22)
    r1 = entregar_na_tela(p, 'BOM 81\n%s = "%s";\n' % ("mapboxgl.accessToken", publica))
    r2 = entregar_na_tela(p, 'BOM 82\n%s = "%s";\n' % ("mapboxgl.accessToken", secreta))
    return (entrou(r1) and not avisos_do_arquivo(r1, "src/telas/inicio.js") and recusou(r2, "chave secreta do Mapbox")
            and secreta not in r2[1]), r1[1] + r2[1]


CASOS.append(("28/12 seção 9: isca registrada na lista de liberação entra sem aviso; sem a lista, recusada (sem o valor)", isca_registrada_entra))
CASOS.append(("28/12 seção 9: isca registrada para outro arquivo é recusada neste", isca_registrada_para_outro_arquivo_recusa))
CASOS.append(("28/12 seção 8: a `AIza` do Firebase entra com aviso (arquivo e linha, sem o valor)", chave_do_google_avisa_na_entrega))
CASOS.append(("28/12 seção 8: a `pk.` do Mapbox entra sem aviso e a `sk.` é recusada como chave secreta do Mapbox", chave_publica_do_mapbox_entra_sem_aviso))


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
