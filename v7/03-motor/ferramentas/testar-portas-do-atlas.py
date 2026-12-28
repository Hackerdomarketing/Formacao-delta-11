#!/usr/bin/env python3
"""Pulso das portas do ATLAS (ganchos/portas-do-atlas.py): o disco, o GitHub e a atualização do Delta-11, que a caixa de areia não alcança.

Numa casa de mentira (DELTA11_PULSO_CASA, com a marca `.pulso-de-mentira`: a casa de verdade não é tocada) e com um `gh` de mentira (DELTA11_PULSO_GH):
`disco` mostra o espaço livre e só as sobras que existem; `liberar-disco` apaga só as pedidas, recusa nome que não conhece e não segue atalho;
`repositorio` cria PRIVADO com o login da conta dita (o `gh auth token --user`, sem trocar a conta ativa) e nunca imprime a chave; sem o `gh`,
ensina o site; com a conta fora do `gh`, ensina o `gh auth login`; o que já existe não é erro.
A faxina do armazém das bibliotecas é a do pnpm (um `pnpm` de mentira em DELTA11_PULSO_PNPM), nunca apagar a pasta. `versao` e `atualizar` rodam
contra uma Formação de mentira (um repositório git local, com as marcas de duas versões e um instalador que só anota o que recebeu): nada vai à internet.
Uso: python3 testar-portas-do-atlas.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if os.name == "nt":
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

PORTAS = Path(__file__).resolve().parent.parent / "ganchos" / "portas-do-atlas.py"
CHAVE_DE_MENTIRA = "gho_chave-de-mentira-do-pulso-123456"


def main() -> int:
    falhas: list[str] = []
    contados = [0]

    def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
        contados[0] += 1
        print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" ({str(detalhe)[:400]})"))
        if not certo:
            falhas.append(nome)

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp).resolve()
        casa = raiz / "casa"
        casa.mkdir()
        (casa / ".pulso-de-mentira").write_text("", encoding="utf-8")
        produto = raiz / "produto"
        produto.mkdir()
        ambiente = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN", "DELTA11_PULSO_GH")}
        ambiente["DELTA11_PULSO_CASA"] = str(casa)
        if os.name == "nt":
            ambiente.pop("LOCALAPPDATA", None)
        no_windows = os.name == "nt"
        no_mac = sys.platform == "darwin"
        pip = casa / ("AppData/Local/pip/Cache" if no_windows else "Library/Caches/pip" if no_mac else ".cache/pip")
        npm = casa / ("AppData/Local/npm-cache/_cacache" if no_windows else ".npm/_cacache")
        for pasta, tamanho in ((pip, 3_000_000), (npm, 1_000_000)):
            pasta.mkdir(parents=True)
            (pasta / "pacote.bin").write_bytes(b"0" * tamanho)
        fora = raiz / "fora-da-casa"
        fora.mkdir()
        (fora / "importante.txt").write_text("não pode sumir\n", encoding="utf-8")

        def portas(*argumentos: str, extra: dict | None = None) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, "-I", "-B", str(PORTAS), *argumentos], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=produto,
                                  env={**ambiente, **(extra or {})})

        # ---------- o disco ----------
        feito = portas("disco")
        conferir("`disco` diz o espaço livre e as sobras que existem, com o tamanho, e não fala das que não existem",
                 feito.returncode == 0 and "Espaço livre" in feito.stdout and "- pip:" in feito.stdout and "- npm:" in feito.stdout
                 and "yarn" not in feito.stdout and "cache-do-chrome" not in feito.stdout, feito.stdout + feito.stderr)
        feito = portas("liberar-disco", "pip", "rm")
        conferir("`liberar-disco` com um nome que não conhece não apaga nada", feito.returncode == 2 and pip.is_dir() and "não conheço rm" in feito.stdout, feito.stdout)
        feito = portas("liberar-disco")
        conferir("`liberar-disco` sem nome não apaga nada", feito.returncode == 2 and pip.is_dir() and npm.is_dir(), feito.stdout)
        feito = portas("liberar-disco", "pip")
        conferir("`liberar-disco pip` apaga só a sobra do pip, deixa a do npm e diz o espaço de agora",
                 feito.returncode == 0 and not pip.exists() and npm.is_dir() and "pip: apagada" in feito.stdout and "Espaço livre agora" in feito.stdout, feito.stdout)
        feito = portas("liberar-disco", "pip")
        conferir("pedir de novo a que já sumiu não é erro", feito.returncode == 0 and "não existe neste computador" in feito.stdout, feito.stdout)
        if not no_windows:
            yarn = casa / ("Library/Caches/Yarn" if no_mac else ".cache/yarn")
            yarn.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(fora, yarn)
            feito = portas("liberar-disco", "yarn")
            conferir("uma sobra que é atalho para outra pasta não é seguida: o que está fora fica", (fora / "importante.txt").is_file() and yarn.is_symlink(), feito.stdout)

        # ---------- o armazém das bibliotecas: a faxina é a do pnpm, a pasta nunca é apagada ----------
        armazem = casa / ".delta-11-armazem-de-bibliotecas" if no_windows else casa / ".delta-11" / "armazem-de-bibliotecas"
        sem_pnpm = {"DELTA11_PULSO_PNPM": "", "PATH": str(raiz / "sem-programas")}
        feito = portas("disco", extra=sem_pnpm)
        conferir("sem o armazém das bibliotecas, `disco` não fala dele", feito.returncode == 0 and "bibliotecas-sem-uso" not in feito.stdout, feito.stdout)
        (armazem / "v11").mkdir(parents=True)
        (armazem / "v11" / "biblioteca.bin").write_bytes(b"0" * 2_000_000)
        feito = portas("disco", extra=sem_pnpm)
        conferir("com o armazém, `disco` diz o tamanho dele e que a faxina tira só o que nenhum produto usa", feito.returncode == 0 and "- bibliotecas-sem-uso:" in feito.stdout
                 and "nenhum produto" in feito.stdout, feito.stdout)
        feito = portas("liberar-disco", "bibliotecas-sem-uso", extra=sem_pnpm)
        conferir("sem o pnpm no computador, a faxina diz isso e não apaga nada", feito.returncode == 0 and "não tem o pnpm" in feito.stdout
                 and (armazem / "v11" / "biblioteca.bin").is_file(), feito.stdout + feito.stderr)
        registro_do_pnpm = raiz / "o-que-o-pnpm-recebeu.txt"
        roteiro_do_pnpm = raiz / "pnpm-de-mentira.py"
        roteiro_do_pnpm.write_text(
            "import os, sys\nfrom pathlib import Path\n"
            "Path(os.environ['REGISTRO_DO_PNPM']).write_text(' '.join(sys.argv[1:]) + ' armazem=' + os.environ.get('PNPM_CONFIG_STORE_DIR', ''), encoding='utf-8')\n"
            "import time\ntime.sleep(float(os.environ.get('DEMORA_DO_PNPM', '0')))\n"
            "print('o pnpm de mentira respondeu isto')\n"
            "sys.exit(int(os.environ.get('CODIGO_DO_PNPM', '0')))\n", encoding="utf-8")
        pnpm = raiz / ("pnpm.cmd" if no_windows else "pnpm")
        if no_windows:
            pnpm.write_bytes(f'@"{sys.executable}" "{roteiro_do_pnpm}" %*\r\n'.encode("utf-8"))
        else:
            pnpm.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{roteiro_do_pnpm}" "$@"\n', encoding="utf-8")
            pnpm.chmod(0o755)
        com_pnpm = {"DELTA11_PULSO_PNPM": str(pnpm), "REGISTRO_DO_PNPM": str(registro_do_pnpm), "PNPM_CONFIG_STORE_DIR": str(fora)}
        feito = portas("liberar-disco", "bibliotecas-sem-uso", extra=com_pnpm)
        recebido = registro_do_pnpm.read_text(encoding="utf-8") if registro_do_pnpm.is_file() else ""
        conferir("a faxina do armazém é o `pnpm store prune`, no armazém que o motor decide (não no que a variável do ambiente aponta), e a pasta fica",
                 feito.returncode == 0 and recebido == f"store prune armazem={armazem}" and (armazem / "v11" / "biblioteca.bin").is_file()
                 and "faxina feita" in feito.stdout and (fora / "importante.txt").is_file(), feito.stdout + feito.stderr + recebido)
        feito = portas("liberar-disco", "bibliotecas-sem-uso", extra={**com_pnpm, "CODIGO_DO_PNPM": "1"})
        conferir("se o pnpm reprova a faxina, a porta diz isso, repete o que ele respondeu e nada é apagado à força", "parou com erro" in feito.stdout
                 and "o pnpm de mentira respondeu isto" in feito.stdout and (armazem / "v11" / "biblioteca.bin").is_file(), feito.stdout)
        comeco = time.monotonic()
        feito = portas("liberar-disco", "bibliotecas-sem-uso", extra={**com_pnpm, "DEMORA_DO_PNPM": "8", "DELTA11_PULSO_FAXINA": "1"})
        levou = time.monotonic() - comeco
        conferir("a faxina que passa do limite: a porta para de esperar (o terminal de uma IA corta comando longo), diz isso e nada é apagado à força",
                 feito.returncode == 0 and levou < 7 and "não terminou em 1 segundos" in feito.stdout and (armazem / "v11" / "biblioteca.bin").is_file(),
                 f"levou {levou:.1f}s\n" + feito.stdout + feito.stderr)

        # ---------- a versão do Delta-11 e a atualização (plano de 21/12) ----------
        def git(pasta: Path, *argumentos: str) -> str:
            feito = subprocess.run(["git", "-C", str(pasta), "-c", "user.name=p", "-c", "user.email=p@p", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false",
                                    "-c", f"core.hooksPath={os.devnull}", *argumentos], capture_output=True, text=True, encoding="utf-8", errors="replace", env=ambiente)
            if feito.returncode != 0:
                raise RuntimeError(f"git {' '.join(argumentos)}: {feito.stderr.strip()[:300]}")
            return feito.stdout.strip()

        publicado = raiz / "formacao-no-github.git"  # o lugar de onde a Formação foi baixada (de mentira: uma pasta deste computador)
        publicado.mkdir()
        git(publicado, "init", "-q", "--bare")
        git(publicado, "symbolic-ref", "HEAD", "refs/heads/main")
        formacao = raiz / "Formacao de mentira"  # com espaço no nome: a pasta do aluno pode ter
        (formacao / "v7" / "03-motor" / "ferramentas").mkdir(parents=True)
        git(formacao, "init", "-q")
        git(formacao, "symbolic-ref", "HEAD", "refs/heads/main")
        (formacao / "instalar.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        registro_do_instalador = raiz / "o-que-o-instalador-recebeu.json"
        (formacao / "v7" / "03-motor" / "ferramentas" / "instalar.py").write_text(
            "import json, os, sys, time\nfrom pathlib import Path\n"
            "Path(os.environ['REGISTRO_DO_INSTALADOR']).write_text(json.dumps(sys.argv[1:]), encoding='utf-8')\n"
            "print('LISTA DOS PROJETOS (de mentira)', flush=True)\n"
            "time.sleep(float(os.environ.get('INSTALADOR_DEMORA', '0')))\n"
            "print('o instalador de mentira chegou ao fim', flush=True)\n"
            "sys.exit(int(os.environ.get('INSTALADOR_CODIGO', '0')) if '--pode' in sys.argv else 3)\n", encoding="utf-8")
        git(formacao, "add", "-A")
        git(formacao, "commit", "-qm", "a versão de antes")
        git(formacao, "tag", "v7.1.18")
        de_antes = git(formacao, "rev-parse", "--short", "HEAD")
        (formacao / "v7" / "NOVIDADE.md").write_text("a versão nova\n", encoding="utf-8")
        git(formacao, "add", "-A")
        git(formacao, "commit", "-qm", "a versão nova")
        git(formacao, "tag", "-a", "v7.1.19", "-m", "marca com anotação: aponta o commit por outra linha")
        a_ultima = git(formacao, "rev-parse", "--short", "HEAD")
        git(formacao, "remote", "add", "origin", str(publicado))
        git(formacao, "push", "-q", "origin", "main", "v7.1.18", "v7.1.19")
        git(formacao, "fetch", "-q", "origin")
        marca = produto / ".delta-11" / "motor" / "VERSAO"
        marca.parent.mkdir(parents=True)

        def instalado_em(commit: str, fonte: Path = formacao) -> None:
            marca.write_text(json.dumps({"delta11": "v7", "motor_commit": commit, "fonte": str(fonte)}, ensure_ascii=False) + "\n", encoding="utf-8")

        guardado = casa / ".delta-11" / "ultima-conferencia-de-versao.json"
        com_instalador = {"REGISTRO_DO_INSTALADOR": str(registro_do_instalador)}
        instalado_em(a_ultima)
        feito = portas("versao")
        conferir("`versao` com o produto na última: diz que está em dia, com o nome da versão", feito.returncode == 0 and "está na última versão (v7.1.19)" in feito.stdout
                 and "Há versão nova" not in feito.stdout, feito.stdout + feito.stderr)
        instalado_em(de_antes)
        feito = portas("versao")
        conferir("`versao` com o produto atrasado: diz as duas versões e o comando que o ATLAS roda depois do \"pode\"",
                 feito.returncode == 0 and "Há versão nova" in feito.stdout and "está na v7.1.18" in feito.stdout and "a última é a v7.1.19" in feito.stdout
                 and "portas-do-atlas.py atualizar --pode" in feito.stdout and "\"pode\"" in feito.stdout, feito.stdout + feito.stderr)
        feito = portas("versao", "--tudo")
        conferir("`versao` com argumento que não existe: não pergunta nada", feito.returncode == 2, feito.stdout)
        instalado_em("sem-git")
        feito = portas("versao")
        conferir("a marca que não diz a versão instalada: `versao` diz a última e que não dá para comparar", feito.returncode == 0 and "não dá para comparar" in feito.stdout
                 and "v7.1.19" in feito.stdout, feito.stdout + feito.stderr)
        guardado.unlink(missing_ok=True)

        # o aviso de abertura (`versao --aviso`): uma linha só quando há versão nova, uma pergunta por dia, calado em todo o resto
        instalado_em(de_antes)
        feito = portas("versao", "--aviso")
        conferir("numa casa de mentira o aviso não pergunta nada (os outros pulsos não vão à internet)", feito.returncode == 0 and feito.stdout == "" and not guardado.exists(), feito.stdout + feito.stderr)
        avisar = {"DELTA11_PULSO_VERSAO": "1"}
        feito = portas("versao", "--aviso", extra=avisar)
        conferir("o aviso com versão nova: uma linha só, para o ATLAS contar ao dono e pedir o \"pode\"",
                 feito.returncode == 0 and feito.stdout.startswith("- Há versão nova do Delta-11") and len(feito.stdout.strip().splitlines()) == 1
                 and "v7.1.18" in feito.stdout and "v7.1.19" in feito.stdout and "atualizar --pode" in feito.stdout, feito.stdout + feito.stderr)
        conferir("a resposta do GitHub fica anotada na casa do Delta-11 (uma por computador)", guardado.is_file() and "v7.1.19" in guardado.read_text(encoding="utf-8"))
        git(formacao, "remote", "set-url", "origin", str(raiz / "nao-existe.git"))  # daqui em diante "sem internet"
        feito = portas("versao", "--aviso", extra=avisar)
        conferir("no mesmo dia o aviso não pergunta de novo: responde pelo que anotou, mesmo sem internet", feito.returncode == 0 and feito.stdout.startswith("- Há versão nova do Delta-11"),
                 feito.stdout + feito.stderr)
        instalado_em(a_ultima)
        feito = portas("versao", "--aviso", extra=avisar)
        conferir("o aviso com o produto em dia: calado", feito.returncode == 0 and feito.stdout == "", feito.stdout + feito.stderr)
        instalado_em("abc1234")
        feito = portas("versao", "--aviso", extra=avisar)
        conferir("o aviso num produto com uma cópia de teste (commit que não foi publicado): calado", feito.returncode == 0 and feito.stdout == "", feito.stdout + feito.stderr)
        guardado.unlink()
        instalado_em(de_antes)
        feito = portas("versao", "--aviso", extra=avisar)
        anotado = json.loads(guardado.read_text(encoding="utf-8")) if guardado.is_file() else {}
        conferir("o aviso sem internet: calado, sem erro, e marca para tentar de novo dali a uma hora (não a cada conversa)",
                 feito.returncode == 0 and feito.stdout == "" and anotado.get("ultimo") == "" and "quando" in anotado, feito.stdout + feito.stderr + str(anotado))
        feito = portas("versao")
        conferir("`versao` sem internet: diz em palavras claras que não conseguiu perguntar e que nada mudou",
                 feito.returncode == 3 and "Não consegui perguntar ao GitHub" in feito.stdout and "Nada foi mudado" in feito.stdout, feito.stdout + feito.stderr)
        git(formacao, "remote", "set-url", "origin", str(publicado))

        # atualizar: roda o instalador da pasta de onde o Delta-11 veio; o "pode" é do dono
        feito = portas("atualizar", extra=com_instalador)
        recebido = json.loads(registro_do_instalador.read_text(encoding="utf-8")) if registro_do_instalador.is_file() else []
        conferir("`atualizar` sem o \"pode\": chama o instalador só para mostrar a lista (sem `--pode`) e devolve o código do pedido de autorização (3)",
                 feito.returncode == 3 and recebido == ["--atualizar", str(produto)] and "LISTA DOS PROJETOS" in feito.stdout and "fechar esta conversa" not in feito.stdout,
                 feito.stdout + feito.stderr + str(recebido))
        registro_do_instalador.unlink(missing_ok=True)
        estado_da_atualizacao = casa / ".delta-11" / "ultima-atualizacao-pelo-atlas.json"
        feito = portas("atualizar", "--andamento", extra=com_instalador)
        conferir("`atualizar --andamento` antes de qualquer pedido: diz que nenhuma atualização foi pedida, sem rodar o instalador",
                 feito.returncode == 0 and "Nenhuma atualização foi pedida" in feito.stdout and not registro_do_instalador.exists(), feito.stdout + feito.stderr)
        feito = portas("atualizar", "--pode", "--solta", extra=com_instalador)
        conferir("o processo solto da atualização só a própria porta abre: pedido à mão, não roda o instalador",
                 feito.returncode == 2 and not registro_do_instalador.exists() and not estado_da_atualizacao.exists(), feito.stdout + feito.stderr)
        feito = portas("atualizar", "--pode", extra=com_instalador)
        recebido = json.loads(registro_do_instalador.read_text(encoding="utf-8")) if registro_do_instalador.is_file() else []
        conferir("`atualizar --pode`: o instalador recebe o `--pode`, o que ele escreve aparece, e no fim o ATLAS manda o dono fechar a conversa e abrir de novo",
                 feito.returncode == 0 and recebido == ["--atualizar", str(produto), "--pode"] and "fechar esta conversa e abrir de novo" in feito.stdout
                 and "LISTA DOS PROJETOS" in feito.stdout and "chegou ao fim" in feito.stdout, feito.stdout + feito.stderr + str(recebido))
        feito = portas("atualizar", "--andamento", extra=com_instalador)
        conferir("depois de uma atualização que terminou bem, `--andamento` diz isso e repete o que o dono faz", feito.returncode == 0 and "terminou bem" in feito.stdout
                 and "fechar esta conversa e abrir de novo" in feito.stdout, feito.stdout + feito.stderr)
        registro_do_instalador.unlink(missing_ok=True)

        # a atualização demorada: roda solta do terminal (o terminal de uma IA corta comando longo), e a porta devolve o terminal antes
        demorada = {**com_instalador, "INSTALADOR_DEMORA": "8", "DELTA11_PULSO_ESPERA": "1"}
        comeco = time.monotonic()
        feito = portas("atualizar", "--pode", extra=demorada)
        levou = time.monotonic() - comeco
        conferir("a atualização que demora: a porta devolve o terminal antes de ela terminar, diz que ela segue sozinha e como perguntar depois",
                 feito.returncode == 0 and levou < 7 and "continua rodando sozinha" in feito.stdout and "atualizar --andamento" in feito.stdout
                 and "fecha esta conversa e abre de novo" in feito.stdout and "atualização terminou" not in feito.stdout, f"levou {levou:.1f}s\n" + feito.stdout + feito.stderr)
        feito = portas("atualizar", "--andamento", extra=demorada)
        conferir("com a atualização rodando, `--andamento` diz que ela continua e mostra o que o instalador já escreveu",
                 feito.returncode == 0 and "continua rodando sozinha" in feito.stdout and "LISTA DOS PROJETOS" in feito.stdout, feito.stdout + feito.stderr)
        registro_do_instalador.unlink(missing_ok=True)
        feito = portas("atualizar", "--pode", extra=demorada)
        conferir("com uma atualização rodando, outro `atualizar --pode` não começa a segunda", feito.returncode == 0 and "não comecei outra" in feito.stdout
                 and not registro_do_instalador.exists(), feito.stdout + feito.stderr)
        prazo = time.monotonic() + 90
        while time.monotonic() < prazo and not (json.loads(estado_da_atualizacao.read_text(encoding="utf-8")) or {}).get("terminou"):
            time.sleep(0.3)
        feito = portas("atualizar", "--andamento", extra=demorada)
        conferir("a atualização solta chega ao fim sozinha, sem terminal nenhum esperando por ela, e `--andamento` diz que terminou bem",
                 feito.returncode == 0 and "terminou bem" in feito.stdout, feito.stdout + feito.stderr)

        # a atualização que o instalador reprova: o código e o texto dele chegam inteiros
        feito = portas("atualizar", "--pode", extra={**com_instalador, "INSTALADOR_CODIGO": "5"})
        conferir("o instalador reprova: a porta devolve o código dele, mostra o que ele escreveu e não manda fechar a conversa",
                 feito.returncode == 5 and "chegou ao fim" in feito.stdout and "fechar esta conversa" not in feito.stdout, feito.stdout + feito.stderr)
        feito = portas("atualizar", "--andamento", extra=com_instalador)
        conferir("depois de uma atualização reprovada, `--andamento` devolve o código, mostra o fim do que o instalador disse e pede para não resumir",
                 feito.returncode == 5 and "parou sem terminar" in feito.stdout and "chegou ao fim" in feito.stdout and "sem resumir" in feito.stdout, feito.stdout + feito.stderr)

        # a atualização interrompida no meio (o computador desligou): o estado diz que começou, e ninguém avisa mais que está vivo
        estado_da_atualizacao.write_text(json.dumps({"comecou": time.time() - 3600, "produto": str(produto), "terminou": None, "codigo": None}), encoding="utf-8")
        os.utime(estado_da_atualizacao, (time.time() - 3600, time.time() - 3600))
        feito = portas("atualizar", "--andamento", extra=com_instalador)
        conferir("a atualização interrompida no meio: `--andamento` diz isso e manda pedir de novo", feito.returncode == 3 and "foi interrompida no meio" in feito.stdout
                 and "atualizar --pode" in feito.stdout, feito.stdout + feito.stderr)
        # a conversa seguinte fica sabendo sozinha (o aviso de abertura chama `versao --aviso`), e só enquanto o produto está na versão de antes
        marca_da_versao = produto / ".delta-11" / "motor" / "VERSAO"
        os.utime(marca_da_versao, (time.time() - 7200, time.time() - 7200))
        feito = portas("versao", "--aviso", extra=com_instalador)
        conferir("a atualização interrompida no meio aparece na abertura da conversa seguinte, em uma linha, com o que o ATLAS faz",
                 feito.returncode == 0 and feito.stdout.startswith("- A atualização do Delta-11 pedida há ") and "foi interrompida no meio" in feito.stdout
                 and "atualizar --pode" in feito.stdout and len(feito.stdout.strip().splitlines()) == 1, feito.stdout + feito.stderr)
        os.utime(marca_da_versao, None)
        feito = portas("versao", "--aviso", extra=com_instalador)
        conferir("o produto que recebeu o Delta-11 depois da interrompida não ouve mais falar dela na abertura",
                 feito.returncode == 0 and "interrompida" not in feito.stdout, feito.stdout + feito.stderr)
        os.utime(estado_da_atualizacao, None)
        feito = portas("versao", "--aviso", extra=com_instalador)
        conferir("a atualização que ainda roda aparece na abertura da conversa: o ATLAS não entrega nada enquanto ela roda",
                 feito.returncode == 0 and feito.stdout.startswith("- A atualização do Delta-11 continua rodando sozinha") and "não entregue nada pela esteira" in feito.stdout,
                 feito.stdout + feito.stderr)
        os.utime(estado_da_atualizacao, (time.time() - 3600, time.time() - 3600))
        registro_do_instalador.unlink(missing_ok=True)
        feito = portas("atualizar", "--pode", extra=com_instalador)
        conferir("depois de uma interrompida, `atualizar --pode` recomeça e termina", feito.returncode == 0 and registro_do_instalador.is_file()
                 and "fechar esta conversa e abrir de novo" in feito.stdout, feito.stdout + feito.stderr)
        registro_do_instalador.unlink(missing_ok=True)
        feito = portas("atualizar", "--pode", "--forcar", extra=com_instalador)
        conferir("`atualizar` com argumento a mais: não roda o instalador", feito.returncode == 2 and not registro_do_instalador.exists() and "Não rodei" in feito.stdout, feito.stdout)
        feito = portas("atualizar", "--sim", extra=com_instalador)
        conferir("`atualizar` com outra palavra no lugar do `--pode`: não roda o instalador", feito.returncode == 2 and not registro_do_instalador.exists(), feito.stdout)
        sem_o_git_dela = raiz / "pasta-de-trabalho"
        (sem_o_git_dela / "v7" / "03-motor" / "ferramentas").mkdir(parents=True)
        (sem_o_git_dela / "v7" / "03-motor" / "ferramentas" / "instalar.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        instalado_em(de_antes, sem_o_git_dela)
        feito = portas("versao")
        conferir("o produto instalado de uma pasta de trabalho (não da baixada do GitHub): `versao` diz que não há versão publicada a conferir",
                 feito.returncode == 0 and "pasta de trabalho" in feito.stdout and "Há versão nova" not in feito.stdout, feito.stdout + feito.stderr)
        instalado_em(de_antes, raiz / "pasta-que-o-dono-apagou")
        feito = portas("atualizar", "--pode", extra=com_instalador)
        conferir("a pasta de onde o Delta-11 veio sumiu: `atualizar` não faz nada e ensina a baixar de novo, sem inventar o caminho",
                 feito.returncode == 3 and not registro_do_instalador.exists() and "Não atualizei nada" in feito.stdout and "não existe mais" in feito.stdout
                 and "git clone https://github.com/Hackerdomarketing/Formacao-delta-11.git" in feito.stdout and "não invente" in feito.stdout
                 and "instalar.sh --atualizar" in feito.stdout, feito.stdout + feito.stderr)
        feito = portas("versao")
        conferir("com a pasta sumida, `versao` também ensina a baixar de novo", feito.returncode == 3 and "git clone" in feito.stdout, feito.stdout)
        marca.unlink()
        feito = portas("versao")
        conferir("numa pasta sem o Delta-11 instalado, `versao` diz isso", feito.returncode == 3 and "não tem o Delta-11 instalado" in feito.stdout, feito.stdout)
        feito = portas("atualizar", "--pode", extra=com_instalador)
        conferir("numa pasta sem o Delta-11 instalado, `atualizar` não roda nada", feito.returncode == 3 and not registro_do_instalador.exists(), feito.stdout)

        # ---------- o GitHub ----------
        registro = raiz / "o-que-o-gh-recebeu.txt"
        gh = raiz / ("gh.cmd" if no_windows else "gh")
        roteiro = raiz / "gh-de-mentira.py"
        roteiro.write_text(
            "import os, sys\nfrom pathlib import Path\nargs = sys.argv[1:]\nregistro = Path(os.environ['REGISTRO_DO_GH'])\n"
            "if args[:2] == ['auth', 'token']:\n"
            "    if args[3:4] == ['Conta-Ligada']:\n        print(os.environ['CHAVE_DO_GH']); sys.exit(0)\n"
            "    print('no oauth token found', file=sys.stderr); sys.exit(1)\n"
            "if args[:2] == ['repo', 'create']:\n"
            "    registro.write_text(' '.join(args) + ' token=' + os.environ.get('GH_TOKEN', ''), encoding='utf-8')\n"
            "    if args[2].endswith('/ja-existe'):\n        print('GraphQL: Name already exists on this account', file=sys.stderr); sys.exit(1)\n"
            "    print('https://github.com/' + args[2]); sys.exit(0)\n"
            "sys.exit(2)\n", encoding="utf-8")
        if no_windows:
            gh.write_bytes(f'@"{sys.executable}" "{roteiro}" %*\r\n'.encode("utf-8"))
        else:
            gh.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{roteiro}" "$@"\n', encoding="utf-8")
            gh.chmod(0o755)
        com_gh = {"DELTA11_PULSO_GH": str(gh), "REGISTRO_DO_GH": str(registro), "CHAVE_DO_GH": CHAVE_DE_MENTIRA}
        feito = portas("repositorio", "Conta-Ligada/meu-produto", extra=com_gh)
        recebido = registro.read_text(encoding="utf-8") if registro.is_file() else ""
        conferir("`repositorio` cria PRIVADO, com a chave da conta dita (pelo `gh auth token --user`), e diz o endereço",
                 feito.returncode == 0 and "repo create Conta-Ligada/meu-produto --private" in recebido and f"token={CHAVE_DE_MENTIRA}" in recebido
                 and "https://github.com/Conta-Ligada/meu-produto" in feito.stdout, feito.stdout + feito.stderr + recebido)
        conferir("a chave nunca sai na tela", CHAVE_DE_MENTIRA not in feito.stdout + feito.stderr)
        registro.unlink(missing_ok=True)
        feito = portas("repositorio", "Conta-Fora/meu-produto", extra=com_gh)
        conferir("a conta que não está ligada ao `gh`: não cria e ensina o `gh auth login`", feito.returncode == 3 and "gh auth login" in feito.stdout and not registro.exists(), feito.stdout)
        feito = portas("repositorio", "Conta-Ligada/ja-existe", extra=com_gh)
        conferir("o repositório que já existe não é erro", feito.returncode == 0 and "já existe" in feito.stdout and CHAVE_DE_MENTIRA not in feito.stdout, feito.stdout)
        feito = portas("repositorio", "Conta-Ligada/nome com espaço", extra=com_gh)
        conferir("nome fora do formato `<conta>/<nome>`: não chama o `gh`", feito.returncode == 2 and "<conta>/<nome>" in feito.stdout, feito.stdout)
        sem_gh = {**com_gh, "DELTA11_PULSO_GH": "", "PATH": str(raiz / "sem-programas")}
        feito = portas("repositorio", "Conta-Ligada/meu-produto", extra=sem_gh)
        conferir("sem o `gh` no computador: ensina a criar pelo site, privado", feito.returncode == 3 and "github.com/new" in feito.stdout and "Private" in feito.stdout, feito.stdout)

        feito = portas("laudo", "montar")
        conferir("`laudo montar` chega ao programa do laudo (num produto sem git, ele recusa)", feito.returncode == 1
                 and "LAUDO: não há versão auditada" in feito.stdout, feito.stdout + feito.stderr)

        feito = portas("qualquer-coisa")
        conferir("ação que não existe: diz as que existem", feito.returncode == 2 and "disco" in feito.stdout and "repositorio" in feito.stdout
                 and "versao" in feito.stdout and "atualizar" in feito.stdout and "laudo versao-final" in feito.stdout, feito.stdout)
    if falhas:
        print(f"PULSO DAS PORTAS DO ATLAS FALHOU — {len(falhas)} de {contados[0]}: " + "; ".join(falhas))
        return 1
    print(f"PULSO DAS PORTAS DO ATLAS OK — {contados[0]} casos: o disco mostra e apaga só o que se refaz sozinho e o dono escolheu; o repositório nasce privado, na conta dita, sem mostrar a chave; a faxina das bibliotecas é a do pnpm; a versão nova se descobre sem mudar nada e a atualização só roda com o \"pode\".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
