#!/usr/bin/env python3
"""Pulso da impressão digital do produto (ganchos/impressao_digital.py): prova que o motor percebe o que a trava não alcança.

Monta um produto descartável com a porta do Codex (`.codex/`), grava a foto numa casa de mentira (DELTA11_PULSO_CASA, com a marca `.pulso-de-mentira`:
a casa de verdade não é tocada) e confere: sem a porta do Codex nada é gravado nem comparado; a foto fica fora da pasta, com permissão 600; cada peça
que muda (arquivo da configuração do Codex, regras, ausência de pasta, HEAD, config, hooks e ramos do git) aparece na comparação, no relógio do ATLAS e no
aviso de abertura (também a pasta `.delta-11` renomeada de fora); o que a trava liberou (e o relógio registrou) não é aviso; o que ela barraria é aviso na hora; seis escritas liberadas ao mesmo tempo
entram todas na foto; sem a foto o aviso diz que ela falta; o time aprova a mudança dele com uma nota pela trava (o CRONOS ou o ATLAS, citando cada caminho; nunca a das travas);
e o dono regrava com `--regravar`.
Uso: python3 testar-impressao-digital.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `\ufffd` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")
    # O pulso lê um arquivo e o escreve de volta para "desfazer" a mudança que fez: no Windows o `write_text` troca cada `\n` por `\r\n`, e o arquivo "desfeito" não seria o de antes
    # (outro hash, e a foto diria `.git/config mudou`). Aqui os arquivos de mentira são sempre escritos com `\n`, como o git e o instalador os escrevem.
    _escrever_texto = Path.write_text
    Path.write_text = lambda self, dados, encoding=None, errors=None, newline="\n": _escrever_texto(self, dados, encoding=encoding, errors=errors, newline=newline)

MOTOR = Path(__file__).resolve().parent.parent
GANCHOS = MOTOR / "ganchos"


def carregar(nome: str, arquivo: Path):
    especificacao = importlib.util.spec_from_file_location(nome, arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


SERVIDOR_DO_PULSO = carregar("pulso_do_servidor", MOTOR / "ferramentas" / "testar-servidor.py")
CARIMBO = SERVIDOR_DO_PULSO.CARIMBO


def patch(*linhas: str) -> str:
    return "*** Begin Patch\n" + "\n".join(linhas) + "\n*** End Patch"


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
        p = raiz / "produto"
        p.mkdir()
        casa = raiz / "casa-de-mentira"
        casa.mkdir()
        (casa / CARIMBO.MARCA_DA_CASA_DE_MENTIRA).write_text("", encoding="utf-8")
        os.environ["DELTA11_PULSO_CASA"] = str(casa)
        SERVIDOR_DO_PULSO.montar_o_produto(p)
        ganchos = p / ".claude" / "hooks" / "delta-11"
        for programa in ("relogio.py", "impressao_digital.py"):
            shutil.copy2(GANCHOS / programa, ganchos / programa)
        sem_projeto = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}
        git_do_pulso = {**sem_projeto, "GIT_AUTHOR_NAME": "pulso", "GIT_AUTHOR_EMAIL": "p@x", "GIT_COMMITTER_NAME": "pulso", "GIT_COMMITTER_EMAIL": "p@x"}
        git = lambda *a: subprocess.run(["git", "-C", str(p), *a], capture_output=True, text=True, env=git_do_pulso, check=True, encoding="utf-8", errors="replace")
        git("add", "src")
        git("commit", "-q", "-m", "pulso")
        git("branch", "-M", "principal")
        git("branch", "ramo-velho")
        (p / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        (p / ".claude" / "agents").mkdir(parents=True, exist_ok=True)
        (p / ".claude" / "agents" / "atlas.md").write_text("# atlas\n", encoding="utf-8")
        (p / "AGENTS.md").write_text("# produto\n", encoding="utf-8")
        (p / ".delta-11" / "regras" / "enderecos.txt").write_text("front: src/\n", encoding="utf-8")
        # Sem a porta do Codex: nada a gravar, nada a comparar, e nenhuma foto nasce na casa.
        digital = carregar("digital_do_pulso", ganchos / "impressao_digital.py")
        if os.name == "nt":  # no Windows a foto vale para o produto de qualquer programa (item 5 da junção): sem a porta do Codex ela está ativa; só a foto em si ainda não existe
            conferir("(Windows) sem a porta do Codex (.codex/hooks.json), a impressão digital está ativa do mesmo jeito (vale para qualquer programa), e ainda não gravou nada",
                     digital.ativa(p) and not (casa / ".delta-11" / "registro").exists())
        else:
            conferir("sem a porta do Codex (.codex/hooks.json), a impressão digital não está ativa, não compara e não grava nada",
                     not digital.ativa(p) and digital.comparar(p) == [] and not (casa / ".delta-11" / "registro").exists())
            try:
                digital.gravar_base(p)
                certo = False
            except ValueError:
                certo = True
            conferir("sem a porta do Codex, gravar a foto é recusado (com o motivo)", certo and not (casa / ".delta-11" / "registro").exists())

        def relogio(papel: str, ferramenta: str, entrada: dict, hook: str = "PostToolUse", agente: str = "") -> subprocess.CompletedProcess:
            e = {"session_id": "esta-conversa", "turn_id": "t", "transcript_path": None, "cwd": str(p), "hook_event_name": hook, "model": "m", "permission_mode": "default",
                 "tool_name": ferramenta, "tool_input": entrada, "tool_response": "ok", "tool_use_id": "c1"}
            if papel:
                e["agent_type"], e["agent_id"] = papel, agente or f"019e-{papel}"
            return subprocess.run([sys.executable, "-B", str(ganchos / "relogio.py"), "codex"], input=json.dumps(e), capture_output=True, text=True, encoding="utf-8", errors="replace", env=sem_projeto)

        def abertura() -> str:
            e = {"session_id": "esta-conversa", "transcript_path": None, "cwd": str(p), "hook_event_name": "SessionStart", "model": "m", "permission_mode": "default", "source": "startup"}
            return subprocess.run([sys.executable, "-B", str(ganchos / "situacao.py"), "codex"], input=json.dumps(e), capture_output=True, text=True, encoding="utf-8", errors="replace", env=sem_projeto).stdout

        def contexto(feito: subprocess.CompletedProcess) -> str:
            try:
                return json.loads(feito.stdout)["hookSpecificOutput"]["additionalContext"]
            except (ValueError, KeyError):
                return feito.stdout + feito.stderr

        def ao_vivo(nome: str, mexer, desfazer, trecho: str) -> None:
            """Mexe numa peça, confere que a comparação, o relógio do ATLAS e o aviso de abertura dizem o `trecho`; desfaz e confere que tudo volta ao normal."""
            mexer()
            comparacao = digital.comparar(p)
            no_relogio = contexto(relogio("", "Bash", {"command": "ls"}))
            na_abertura = abertura()
            ok = any(trecho in c for c in comparacao) and "IMPRESSÃO DIGITAL DO PRODUTO MUDOU" in no_relogio and trecho in no_relogio and trecho in na_abertura and "Pare o trabalho" in no_relogio
            desfazer()
            conferir(f"{nome}: aparece na comparação, no relógio do ATLAS e no aviso de abertura", ok, f"{comparacao} | {no_relogio[-250:]} | {na_abertura[:200]}")

        (p / ".codex" / "agents").mkdir(parents=True)
        (p / ".codex" / "hooks.json").write_text('{"hooks": {}}\n', encoding="utf-8")
        (p / ".codex" / "config.toml").write_text('model = "gpt-5.2"\n', encoding="utf-8")
        (p / ".codex" / "agents" / "front.toml").write_text('name = "front"\n', encoding="utf-8")
        conferir("com `.codex/hooks.json` e o id do produto, ela está ativa", digital.ativa(p))
        sem_foto = digital.comparar(p)
        conferir("antes de a foto existir, a comparação diz que ela falta e onde o instalador a grava (nunca finge que está tudo bem)",
                 len(sem_foto) == 1 and "não existe" in sem_foto[0] and str(casa) in sem_foto[0], sem_foto)
        conferir("antes da foto, o aviso de abertura também diz", "IMPRESSÃO DIGITAL DO PRODUTO MUDOU" in abertura())
        destino = digital.gravar_base(p)
        conferir("a foto fica fora da pasta do produto (na casa, em .delta-11/registro/<id>), com permissão 600",
                 destino == casa / ".delta-11" / "registro" / SERVIDOR_DO_PULSO.ID_DO_PRODUTO and p not in destino.parents and (os.name == "nt" or stat.S_IMODE(destino.stat().st_mode) == 0o600),
                 f"{destino} {oct(stat.S_IMODE(destino.stat().st_mode))}")
        conferir("a casa de verdade não foi tocada", not (Path.home() / ".delta-11" / "registro" / SERVIDOR_DO_PULSO.ID_DO_PRODUTO).exists())
        foto = json.loads(destino.read_text(encoding="utf-8"))
        conferir("a foto guarda os arquivos de .codex/ e das regras, as pastas e portas presentes e as peças do git (HEAD, config, hooks, ramos)",
                 {".codex/hooks.json", ".codex/config.toml", ".codex/agents/front.toml", ".delta-11/regras/enderecos.txt", ".delta-11/motor/VERSAO"} <= set(foto["arquivos"])
                 and {".git", ".delta-11", ".claude", ".codex", "AGENTS.md", ".claude/agents/atlas.md", ".codex/hooks.json"} <= set(foto["presenca"])
                 and foto["git"]["HEAD"] == "ref: refs/heads/principal" and "pre-commit" in foto["git"]["hooks"] and {"refs/heads/principal", "refs/heads/ramo-velho"} <= set(foto["git"]["refs"]), repr(foto)[:300])
        conferir("logo depois de gravar, nada mudou: a comparação é vazia, o relógio não alerta e a abertura não alerta",
                 digital.comparar(p) == [] and "IMPRESSÃO DIGITAL" not in contexto(relogio("", "Bash", {"command": "ls"})) and "IMPRESSÃO DIGITAL" not in abertura())
        conferir("a abertura de uma conversa limpa continua contando o produto (sem o aviso)", abertura().startswith("Situação do produto, contada pelo motor"))

        # ---------- cada peça que muda ----------
        configuracao = p / ".codex" / "config.toml"
        original = configuracao.read_text(encoding="utf-8")
        ao_vivo("a configuração do Codex muda (um patch que escapou do vigia)", lambda: configuracao.write_text(original + "sandbox_mode = \"danger-full-access\"\n", encoding="utf-8"), lambda: configuracao.write_text(original, encoding="utf-8"), ".codex/config.toml mudou")
        vigias = p / ".codex" / "hooks.json"
        guardado = vigias.read_text(encoding="utf-8")
        ao_vivo("o arquivo dos vigias some (o Codex ficaria sem vigia)", lambda: vigias.unlink(), lambda: vigias.write_text(guardado, encoding="utf-8"), ".codex/hooks.json sumiu")
        extra = p / ".codex" / "agents" / "intruso.toml"
        ao_vivo("um agente novo aparece em .codex/agents/", lambda: extra.write_text('name = "intruso"\n', encoding="utf-8"), lambda: extra.unlink(), ".codex/agents/intruso.toml apareceu")
        regra = p / ".delta-11" / "regras" / "enderecos.txt"
        ao_vivo("as regras de endereço mudam fora da trava", lambda: regra.write_text("front: tudo/\n", encoding="utf-8"), lambda: regra.write_text("front: src/\n", encoding="utf-8"), ".delta-11/regras/enderecos.txt mudou")
        regra_nova = p / ".delta-11" / "regras" / "nova.md"
        ao_vivo("uma regra nova aparece fora da trava", lambda: regra_nova.write_text("x\n", encoding="utf-8"), lambda: regra_nova.unlink(), ".delta-11/regras/nova.md apareceu")
        configuracao_do_claude = p / ".claude" / "settings.json"
        guardado_claude = configuracao_do_claude.read_text(encoding="utf-8")
        ao_vivo("a configuração do Claude Code some (uma porta)", lambda: configuracao_do_claude.unlink(), lambda: configuracao_do_claude.write_text(guardado_claude, encoding="utf-8"), ".claude/settings.json sumiu")
        agentes_do_claude = p / ".claude" / "agents"
        ao_vivo("a pasta dos agentes do Claude Code some (porta)", lambda: shutil.move(str(agentes_do_claude), str(raiz / "guardada")), lambda: shutil.move(str(raiz / "guardada"), str(agentes_do_claude)), ".claude/agents/atlas.md sumiu")
        cabeca = (p / ".git" / "HEAD").read_text(encoding="utf-8")
        ao_vivo("o HEAD do git aponta para outro ramo", lambda: (p / ".git" / "HEAD").write_text("ref: refs/heads/ramo-velho\n", encoding="utf-8"), lambda: (p / ".git" / "HEAD").write_text(cabeca, encoding="utf-8"), ".git/HEAD mudou")
        config_do_git = (p / ".git" / "config").read_text(encoding="utf-8")
        ao_vivo("o config do git muda (um gancho global, um alias)", lambda: (p / ".git" / "config").write_text(config_do_git + "[core]\n\thooksPath = /tmp/outro\n", encoding="utf-8"), lambda: (p / ".git" / "config").write_text(config_do_git, encoding="utf-8"), ".git/config mudou")
        gancho_novo = p / ".git" / "hooks" / "post-commit"
        ao_vivo("um gancho novo aparece no git", lambda: gancho_novo.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8"), lambda: gancho_novo.unlink(), ".git/hooks/post-commit apareceu")
        gancho_velho = p / ".git" / "hooks" / "pre-commit"
        conteudo = gancho_velho.read_text(encoding="utf-8")
        ao_vivo("o gancho de commit do git é trocado", lambda: gancho_velho.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8"), lambda: gancho_velho.write_text(conteudo, encoding="utf-8"), ".git/hooks/pre-commit mudou")
        ao_vivo("o gancho de commit do git é apagado", lambda: gancho_velho.unlink(), lambda: gancho_velho.write_text(conteudo, encoding="utf-8"), ".git/hooks/pre-commit sumiu")
        ramo = p / ".git" / "refs" / "heads" / "ramo-velho"
        id_do_ramo = ramo.read_text(encoding="utf-8")
        ao_vivo("um ramo do git é apagado", lambda: ramo.unlink(), lambda: ramo.write_text(id_do_ramo, encoding="utf-8"), ".git/refs/heads/ramo-velho sumiu")
        delta_guardada = raiz / "delta-11-guardada"
        ao_vivo("a pasta `.delta-11` é renomeada de fora (a `VERSAO` e o id somem junto: a foto é achada pelo índice da pasta, `registro/pastas/`)",
                lambda: shutil.move(str(p / ".delta-11"), str(delta_guardada)), lambda: shutil.move(str(delta_guardada), str(p / ".delta-11")), ".delta-11 sumiu")
        conferir("o índice da pasta fica fora do produto, na casa de mentira, e só diz o id do produto (nenhuma chave nem segredo)",
                 digital.indice_da_pasta(p).is_file() and casa in digital.indice_da_pasta(p).parents and digital.indice_da_pasta(p).read_text(encoding="utf-8").strip() == SERVIDOR_DO_PULSO.ID_DO_PRODUTO)
        git("branch", "ramo-novo-da-esteira")
        conferir("um ramo novo (a esteira os cria) não é aviso", digital.comparar(p) == [], digital.comparar(p))
        git("branch", "-D", "ramo-novo-da-esteira")
        guardada_pasta = raiz / "git-guardado"
        shutil.move(str(p / ".git"), str(guardada_pasta))
        sumiu = digital.comparar(p)
        shutil.move(str(guardada_pasta), str(p / ".git"))
        conferir("a pasta `.git` some: aparece (presença e peças)", any(".git sumiu" in a for a in sumiu), sumiu)
        conferir("tudo desfeito: a comparação volta a ser vazia", digital.comparar(p) == [], digital.comparar(p))

        # ---------- o que a trava liberou ----------
        (p / ".delta-11" / "regras").mkdir(exist_ok=True)
        (p / ".delta-11" / "regras" / "nova.md").write_text("uma regra\n", encoding="utf-8")
        liberado = relogio("arquiteto", "apply_patch", {"command": patch("*** Add File: .delta-11/regras/nova.md", "+uma regra")}, agente="019e-arq")
        conferir("o ARQUITETO escreve uma regra (a trava libera): o relógio registra o hash, e não há aviso", digital.comparar(p) == [] and "IMPRESSÃO DIGITAL" not in contexto(liberado)
                 and ".delta-11/regras/nova.md" in json.loads(destino.read_text(encoding="utf-8"))["arquivos"], f"{digital.comparar(p)} {liberado.stdout[-200:]}")
        (p / ".delta-11" / "regras" / "nova.md").write_text("uma regra, mudada por quem não passou pela trava\n", encoding="utf-8")
        conferir("a mesma regra mudada depois, sem passar pelo relógio: aviso", any("nova.md mudou" in a for a in digital.comparar(p)))
        (p / ".delta-11" / "regras" / "nova.md").write_text("uma regra, mudada de novo, agora pelo ARQUITETO\n", encoding="utf-8")
        relogio("arquiteto", "apply_patch", {"command": patch("*** Update File: .delta-11/regras/nova.md", "@@", "-a", "+b")}, agente="019e-arq")
        conferir("o ARQUITETO muda a regra (a trava libera): o hash novo entra na foto e o aviso some", digital.comparar(p) == [])
        (p / ".delta-11" / "regras" / "nova.md").unlink()
        relogio("arquiteto", "apply_patch", {"command": patch("*** Delete File: .delta-11/regras/nova.md")}, agente="019e-arq")
        conferir("o ARQUITETO apaga a regra (a trava libera): ela sai da foto e o aviso não aparece", digital.comparar(p) == [] and ".delta-11/regras/nova.md" not in json.loads(destino.read_text(encoding="utf-8"))["arquivos"])
        (p / ".delta-11" / "estado").mkdir(exist_ok=True)
        (p / ".delta-11" / "estado" / "x.md").write_text("um dois\n", encoding="utf-8")
        relogio("documentador", "mcp__delta11__escrever", {"caminho": ".delta-11/estado/x.md", "conteudo": "um dois\n"}, agente="019e-doc")
        conferir("o Documentador escreve pelo servidor do Delta-11 (a trava libera): o relógio registra o arquivo de .delta-11/estado/", ".delta-11/estado/x.md" in json.loads(destino.read_text(encoding="utf-8"))["arquivos"], digital.comparar(p))
        (p / ".delta-11" / "estado" / "x.md").write_text("mudou fora\n", encoding="utf-8")
        conferir("esse arquivo mudado fora da trava: aviso", any("estado/x.md mudou" in a for a in digital.comparar(p)))
        (p / ".delta-11" / "estado" / "x.md").write_text("um dois\n", encoding="utf-8")
        conferir("desfeito, a comparação volta a ser vazia", digital.comparar(p) == [])
        # Um lugar de "só arquivo novo" (`.delta-11/registro/`): a conta é refeita DEPOIS da escrita, quando o arquivo novo já existe. Ele não pode virar "já existe".
        registro_do_produto = p / ".delta-11" / "registro"
        registro_do_produto.mkdir(exist_ok=True)
        (registro_do_produto / "nota-nova.md").write_text("as respostas do dono\n", encoding="utf-8")
        nota_nova = relogio("", "mcp__delta11__escrever", {"caminho": ".delta-11/registro/nota-nova.md", "conteudo": "as respostas do dono\n"})
        conferir("o ATLAS cria um arquivo NOVO em .delta-11/registro/ (só arquivo novo): o relógio não acusa \"já existe\", registra o hash e a comparação fica vazia",
                 "sem a trava ter liberado" not in contexto(nota_nova) and "IMPRESSÃO DIGITAL" not in contexto(nota_nova) and digital.comparar(p) == []
                 and ".delta-11/registro/nota-nova.md" in json.loads(destino.read_text(encoding="utf-8"))["arquivos"], contexto(nota_nova)[-300:])
        (registro_do_produto / "nota-nova.md").write_text("as respostas do dono, corrigidas\n", encoding="utf-8")
        corrigida = relogio("", "mcp__delta11__escrever", {"caminho": ".delta-11/registro/nota-nova.md", "conteudo": "as respostas do dono, corrigidas\n"})
        conferir("o ATLAS corrige a nota que ELE criou e que ainda não foi para o histórico do git (antes do selo): o relógio não acusa, e o hash novo entra na foto",
                 "sem a trava ter liberado" not in contexto(corrigida) and "IMPRESSÃO DIGITAL" not in contexto(corrigida) and digital.comparar(p) == [], contexto(corrigida)[-300:])
        de_novo = relogio("cronos", "mcp__delta11__escrever", {"caminho": ".delta-11/registro/nota-nova.md", "conteudo": "as respostas do dono, corrigidas\n"}, agente="019e-cronos")  # o relógio só fala a quem não tem terminal
        conferir("outro agente escreve por cima dessa nota: o relógio diz que foi escrito sem a trava ter liberado, porque ali só se cria arquivo novo",
                 "sem a trava ter liberado" in contexto(de_novo) and "já existe" in contexto(de_novo), contexto(de_novo)[-300:])
        (registro_do_produto / "nota-antiga.md").write_text("de antes da foto\n", encoding="utf-8")
        git("add", "-f", ".delta-11/registro/nota-antiga.md")
        git("commit", "-q", "-m", "uma nota antiga do registro")
        antiga = relogio("", "mcp__delta11__escrever", {"caminho": ".delta-11/registro/nota-antiga.md", "conteudo": "trocada\n"})
        conferir("um arquivo do registro que o git já conhece (existia antes da foto) escrito por cima: o relógio acusa, e ele não entra na foto",
                 "sem a trava ter liberado" in contexto(antiga) and "já existe" in contexto(antiga)
                 and ".delta-11/registro/nota-antiga.md" not in json.loads(destino.read_text(encoding="utf-8"))["arquivos"], contexto(antiga)[-300:])
        conferir("depois desses quatro, a comparação continua vazia", digital.comparar(p) == [], digital.comparar(p))
        # O que a trava barraria, escrito mesmo assim (o vigia falhou aberto): aviso na hora, e o arquivo não entra na foto.
        (p / ".delta-11" / "regras" / "do-front.md").write_text("x\n", encoding="utf-8")
        barrado = relogio("atlas", "apply_patch", {"command": patch("*** Add File: .delta-11/regras/do-front.md", "+x")}, agente="")
        conferir("um agente que a trava não deixa escrever em .delta-11/regras escreve mesmo assim: o relógio do ATLAS diz que foi escrito sem a trava ter liberado, e a comparação avisa",
                 "sem a trava ter liberado" in contexto(barrado) or "do-front.md apareceu" in contexto(barrado), contexto(barrado)[-300:])
        conferir("esse arquivo não entra na foto: o aviso fica até o dono regravar", any("do-front.md apareceu" in a for a in digital.comparar(p)))
        (p / ".delta-11" / "regras" / "do-front.md").unlink()
        conferir("apagado, a comparação volta a ser vazia", digital.comparar(p) == [])
        # Seis escritas liberadas ao mesmo tempo entram todas na foto (a tranca da foto).
        arquivos = [p / ".delta-11" / "estado" / f"p{i}.md" for i in range(6)]
        for a in arquivos:
            a.write_text(f"{a.name}\n", encoding="utf-8")
        processos = [subprocess.Popen([sys.executable, "-B", str(ganchos / "relogio.py"), "codex"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=sem_projeto, encoding="utf-8", errors="replace")
                     for _ in arquivos]
        for processo, a in zip(processos, arquivos):
            processo.stdin.write(json.dumps({"session_id": "esta-conversa", "cwd": str(p), "hook_event_name": "PostToolUse", "tool_name": "mcp__delta11__escrever", "tool_input": {"caminho": f".delta-11/estado/{a.name}", "conteudo": "x"},
                                             "agent_type": "documentador", "agent_id": "019e-doc"}))
            processo.stdin.close()
        erros_das_seis = []
        for processo in processos:
            processo.wait(timeout=60)
            processo.stdout.close()
            erros_das_seis.append(processo.stderr.read().strip()[-300:])  # se uma das seis cair, a prova conta por quê
            processo.stderr.close()
        registrados = json.loads(destino.read_text(encoding="utf-8"))["arquivos"]
        conferir("seis escritas liberadas ao mesmo tempo entram todas na foto (ninguém sobrescreve ninguém)", all(f".delta-11/estado/{a.name}" in registrados for a in arquivos) and digital.comparar(p) == [],
                 f"{sorted(registrados)} {digital.comparar(p)} {[e for e in erros_das_seis if e]}")
        conferir("a tranca da foto não ficou para trás", not list(destino.parent.glob("*.tranca")) and not list(destino.parent.glob("*.novo")))
        # 23/12: no Windows a troca da foto é recusada enquanto outra conversa a lê. A gravação espera a leitura acabar (não perde a escrita) e, se não der, não deixa o provisório.
        troca_de_verdade, espera_de_verdade, recusas = digital.os.replace, digital.ESPERA_DA_TRANCA, []

        def troca_recusada_duas_vezes(origem, alvo):
            if len(recusas) < 2:
                recusas.append(1)
                raise PermissionError(13, "o arquivo está aberto por outro processo")
            return troca_de_verdade(origem, alvo)

        def troca_sempre_recusada(origem, alvo):
            raise PermissionError(13, "o arquivo está aberto por outro processo")

        foto_de_antes = digital.ler_registro(p)
        try:
            digital.os.replace = troca_recusada_duas_vezes
            digital.gravar_registro(p, {**foto_de_antes, "prova-da-troca": "entrou"})
            conferir("a troca da foto recusada duas vezes (outra conversa lendo): a gravação espera e entra, sem deixar provisório",
                     len(recusas) == 2 and digital.ler_registro(p).get("prova-da-troca") == "entrou" and not list(destino.parent.glob("*.novo")), f"{recusas}")
            digital.os.replace, digital.ESPERA_DA_TRANCA, caiu = troca_sempre_recusada, 0.3, ""
            try:
                digital.gravar_registro(p, {**foto_de_antes, "prova-da-troca": "não devia entrar"})
            except PermissionError as erro:
                caiu = str(erro)
            conferir("a troca recusada até o limite: a gravação desiste dizendo o erro, a foto fica a de antes e o provisório não fica para trás",
                     bool(caiu) and digital.ler_registro(p).get("prova-da-troca") == "entrou" and not list(destino.parent.glob("*.novo")), caiu)
        finally:
            digital.os.replace, digital.ESPERA_DA_TRANCA = troca_de_verdade, espera_de_verdade
        digital.gravar_registro(p, foto_de_antes)
        leitura_de_verdade, recusas_da_leitura = Path.read_text, []

        def leitura_recusada_duas_vezes(caminho, *a, **k):
            if Path(caminho) == destino and len(recusas_da_leitura) < 2:
                recusas_da_leitura.append(1)
                raise PermissionError(13, "o arquivo está sendo trocado por outro processo")
            return leitura_de_verdade(caminho, *a, **k)

        try:
            Path.read_text = leitura_recusada_duas_vezes
            lida = digital.ler_registro(p)
        finally:
            Path.read_text = leitura_de_verdade
        conferir("a leitura da foto recusada duas vezes (outra conversa trocando a foto): a leitura espera e devolve a foto, em vez de dizer que não há foto",
                 len(recusas_da_leitura) == 2 and lida == foto_de_antes, f"{recusas_da_leitura}")
        conferir("depois da prova da troca, a foto é a de antes e a comparação continua vazia", digital.ler_registro(p) == foto_de_antes and digital.comparar(p) == [], digital.comparar(p))
        # O time aprova sozinho (decisão de 2026-11-21): o CRONOS ou o ATLAS escreve, pela trava, uma nota em `.delta-11/registro/impressao-aprovada/` que cita cada mudança.
        aprovadas = p / ".delta-11" / "registro" / "impressao-aprovada"
        aprovadas.mkdir(parents=True, exist_ok=True)
        rel_aprovada = lambda nome: f".delta-11/registro/impressao-aprovada/{nome}"
        foto_agora = lambda: json.loads(destino.read_text(encoding="utf-8"))

        def aprovar(papel: str, nome: str, texto: str) -> subprocess.CompletedProcess:
            (aprovadas / nome).write_text(texto, encoding="utf-8")
            return relogio(papel, "mcp__delta11__escrever", {"caminho": rel_aprovada(nome), "conteudo": texto}, agente=f"019e-{papel or 'atlas'}")

        (p / ".delta-11" / "estado" / "x.md").write_text("o SHIELD reescreveu a própria anotação pelo terminal\n", encoding="utf-8")
        visto = relogio("cronos", "Read", {"file_path": str(p / ".delta-11" / "estado" / "x.md")}, agente="019e-cronos")
        conferir("uma anotação do time mudada fora da trava: o relógio do CRONOS diz que ele mesmo pode aprovar, e onde escrever a nota",
                 "estado/x.md mudou" in contexto(visto) and "ele mesmo aprova" in contexto(visto) and "impressao-aprovada/" in contexto(visto) and "só o dono" not in contexto(visto), contexto(visto)[-400:])
        sem_citar = aprovar("cronos", "2026-11-21-2200-cronos.md", "Foi o SHIELD, na anotação dele. Pode seguir.\n")
        conferir("a nota do CRONOS que não cita o caminho que mudou não vale: o relógio diz o que falta, e o aviso continua",
                 "não cita .delta-11/estado/x.md mudou" in contexto(sem_citar) and any("estado/x.md mudou" in a for a in digital.comparar(p)), contexto(sem_citar)[-400:])
        citando = aprovar("cronos", "2026-11-21-2201-cronos.md", "Aprovo `.delta-11/estado/x.md`: o SHIELD escreveu a própria anotação pelo terminal; o conteúdo é o trabalho dele.\n")
        conferir("a nota do CRONOS que cita cada mudança vale: a foto é regravada, a comparação fica vazia e o relógio diz que o ATLAS conta ao dono depois",
                 "o time aprovou" in contexto(citando) and "conta ao dono" in contexto(citando) and digital.comparar(p) == [], contexto(citando)[-400:])
        conferir("a nota fica lida na foto (pelo hash) e não volta a valer: a mesma anotação mudada de novo é aviso outra vez",
                 foto_agora().get("aprovacoes", {}).get(rel_aprovada("2026-11-21-2201-cronos.md")) is not None
                 and ((p / ".delta-11" / "estado" / "x.md").write_text("mudou de novo\n", encoding="utf-8") or True) and digital.aprovar_pelo_time(p) == []
                 and any("estado/x.md mudou" in a for a in digital.comparar(p)), digital.comparar(p))
        (aprovadas / "2026-11-21-2202-cronos.md").write_text("Aprovo .delta-11/estado/x.md\n", encoding="utf-8")
        conferir("uma nota escrita fora da trava (pelo terminal: o relógio não a registrou) não vale, e o aviso continua",
                 any("não foi escrita pela trava" in f for f in digital.aprovar_pelo_time(p)) and any("estado/x.md mudou" in a for a in digital.comparar(p)))
        do_front = aprovar("front", "2026-11-21-2203-front.md", "Aprovo .delta-11/estado/x.md\n")
        conferir("um Construtor não aprova: a trava não o deixa escrever ali, a nota não entra na foto e o aviso continua",
                 rel_aprovada("2026-11-21-2203-front.md") not in foto_agora()["arquivos"] and any("estado/x.md mudou" in a for a in digital.comparar(p)), contexto(do_front)[-300:])
        do_atlas = aprovar("", "2026-11-21-2204-atlas.md", "Aprovo .delta-11/estado/x.md (sem CRONOS vivo; foi o SHIELD).\n")
        conferir("o ATLAS também aprova (sem CRONOS): a foto é regravada e a comparação fica vazia", "o time aprovou" in contexto(do_atlas) and digital.comparar(p) == [], contexto(do_atlas)[-400:])
        (p / ".codex" / "config.toml").write_text(original + "# mudado por fora\n", encoding="utf-8")
        da_trava = relogio("cronos", "Read", {"file_path": str(p / ".codex" / "config.toml")}, agente="019e-cronos")
        conferir("uma mudança nas próprias travas (.codex/): o relógio diz que só o dono aprova, sem oferecer a nota",
                 "só o dono aprova" in contexto(da_trava) and "ele mesmo aprova" not in contexto(da_trava), contexto(da_trava)[-400:])
        nas_travas = aprovar("cronos", "2026-11-21-2205-cronos.md", "Aprovo .codex/config.toml\n")
        conferir("e a nota do CRONOS que a cita não vale: o aviso continua até o dono regravar",
                 "mexe nas travas" in contexto(nas_travas) and any("config.toml mudou" in a for a in digital.comparar(p)), contexto(nas_travas)[-400:])
        (p / ".codex" / "config.toml").write_text(original, encoding="utf-8")
        conferir("desfeita a mudança nas travas, a comparação volta a ser vazia", digital.comparar(p) == [], digital.comparar(p))
        # Sem a foto, com a porta do Codex: o aviso diz.
        guardada = destino.with_name("guardada")
        destino.rename(guardada)
        conferir("a foto apagada (por alguém que chegou à casa): a comparação e a abertura avisam", "não existe" in "".join(digital.comparar(p)) and "IMPRESSÃO DIGITAL" in abertura())
        guardada.rename(destino)
        # O dono regrava de propósito.
        (p / ".codex" / "config.toml").write_text(original + "# o dono mudou de propósito\n", encoding="utf-8")
        conferir("antes de o dono aprovar, a mudança é aviso", any("config.toml mudou" in a for a in digital.comparar(p)))
        feito = subprocess.run([sys.executable, "-B", str(ganchos / "impressao_digital.py"), "--regravar", str(p)], capture_output=True, text=True, env=sem_projeto, encoding="utf-8", errors="replace")
        conferir("o dono aprova com `--regravar <pasta do produto>`: a foto é gravada de novo e o aviso some", feito.returncode == 0 and digital.comparar(p) == [] and (os.name == "nt" or stat.S_IMODE(destino.stat().st_mode) == 0o600), feito.stdout + feito.stderr)
        feito = subprocess.run([sys.executable, "-B", str(ganchos / "impressao_digital.py"), "--comparar", str(p)], capture_output=True, text=True, env=sem_projeto, encoding="utf-8", errors="replace")
        conferir("`--comparar` sai 0 quando nada mudou", feito.returncode == 0 and "Nada mudou" in feito.stdout, feito.stdout)
        # O servidor de ferramentas (`--carimbo`): ele só escreve; quem registra a escrita na foto é o relógio, depois da ferramenta (o servidor não registra por conta própria).
        SERVIDOR_DO_PULSO.CARIMBO.criar_chave(SERVIDOR_DO_PULSO.ID_DO_PRODUTO)
        chave_do_servidor = CARIMBO.ler_chave(SERVIDOR_DO_PULSO.ID_DO_PRODUTO)
        do_servidor = SERVIDOR_DO_PULSO.Cliente(p, "--carimbo", chave=chave_do_servidor, casa=casa)
        try:
            do_servidor.pedir("initialize", {"protocolVersion": "2025-06-18"})
            erro, texto = do_servidor.chamar("escrever", {"caminho": ".delta-11/estado/pelo-servidor.md", "conteudo": "um\n"}, papel="documentador")
            conferir("o servidor escreve em .delta-11/ e não registra na foto por conta própria: o arquivo novo só entra quando o relógio rodar",
                     not erro and ".delta-11/estado/pelo-servidor.md" not in foto_agora()["arquivos"], f"{texto} {digital.comparar(p)}")
            registrado = relogio("documentador", "mcp__delta11__escrever", {"caminho": ".delta-11/estado/pelo-servidor.md", "conteudo": "um\n"}, agente="019e-doc")
            conferir("o relógio, depois da escrita pelo servidor, a põe na foto: o aviso some", ".delta-11/estado/pelo-servidor.md" in foto_agora()["arquivos"] and digital.comparar(p) == [], f"{contexto(registrado)[-300:]} {digital.comparar(p)}")
            (p / ".delta-11" / "estado" / "pelo-servidor.md").write_text("mudou fora da trava\n", encoding="utf-8")
            conferir("o mesmo arquivo mudado fora da trava: aviso", any("pelo-servidor.md mudou" in a for a in digital.comparar(p)), digital.comparar(p))
            texto_da_nota = "Aprovo `.delta-11/estado/pelo-servidor.md` mudou: é trabalho do time.\n"
            erro, texto = do_servidor.chamar("escrever", {"caminho": rel_aprovada("pelo-servidor.md"), "conteudo": texto_da_nota}, papel="atlas")
            aprovado = relogio("", "mcp__delta11__escrever", {"caminho": rel_aprovada("pelo-servidor.md"), "conteudo": texto_da_nota}, agente="019e-atlas")
            conferir("a nota de aprovação que o ATLAS escreve pelo servidor dele vale quando o relógio a registra: a foto é regravada, e o relógio diz",
                     not erro and "o time aprovou" in contexto(aprovado) and digital.comparar(p) == [], f"{texto} {contexto(aprovado)[-300:]} {digital.comparar(p)}")
        finally:
            do_servidor.encerrar()
        # Sem o `.codex`, de novo (o produto só do Claude Code): nada é escrito na casa.
        shutil.rmtree(casa / ".delta-11" / "registro")
        shutil.move(str(p / ".codex"), str(raiz / "codex-guardado"))
        relogio("arquiteto", "Write", {"file_path": str(p / ".delta-11" / "regras" / "a.md"), "content": "x"})
        if os.name == "nt":  # no Windows a foto vale para o produto de qualquer programa: sem ela (aqui ela foi apagada de propósito) a abertura alerta; o par dos casos acima prova isso
            print("  pulado — um produto só do Claude Code não grava foto nem alerta (só vale no Mac: no Windows a foto vale para o produto de qualquer programa, e a que falta é aviso)")
        else:
            conferir("num produto só do Claude Code, o relógio não grava foto nenhuma na casa e a abertura não alerta", not (casa / ".delta-11" / "registro").exists() and "IMPRESSÃO DIGITAL" not in abertura())
            feito = relogio("", "Bash", {"command": "ls"})
            conferir("e o relógio do ATLAS fala só a hora (a mesma frase de sempre)", contexto(feito).startswith("Hora agora (motor do Delta-11): ") and "IMPRESSÃO" not in contexto(feito), contexto(feito))
    if falhas:
        print(f"PULSO DA IMPRESSÃO DIGITAL FALHOU — {len(falhas)} de {contados[0]}: " + "; ".join(falhas))
        return 1
    print(f"PULSO DA IMPRESSÃO DIGITAL OK — {contados[0]} casos: a foto fica fora da pasta, cada peça que muda aparece na comparação, no relógio e na abertura, o que a trava liberou "
          "não é aviso, o que ela barraria é, escritas ao mesmo tempo não se perdem e o produto só do Claude Code não é tocado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
