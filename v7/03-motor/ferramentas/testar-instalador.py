#!/usr/bin/env python3
"""Pulso do instalador (ferramentas/instalar.py): instala em pastas descartáveis e confere o que tem de sair.

Confere a configuração que segura o motor (ATLAS principal, modo fork e equipes desligados, caixa de areia com porta
local e com as proibições de gravar, os ganchos), a configuração local (instruções pessoais de fora, caminho de busca),
os arquivos da trava, o commit da instalação, a limpeza do que furaria a caixa de areia e as recusas.
Uso: python3 testar-instalador.py   (sai com 1 se algo não sair como deve)
"""
from __future__ import annotations

import hashlib
import json
import atexit
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
from importlib.util import module_from_spec, spec_from_file_location  # no topo: dentro de `conferir_tudo` o nome `importlib` é local (mais abaixo)
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `\ufffd` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

MOTOR = Path(__file__).resolve().parent.parent
INSTALAR = MOTOR / "ferramentas" / "instalar.py"


# Sem as variáveis GIT_* de um commit em andamento: dentro do gancho, elas apontariam o git do teste para o repositório real.
FORA_DA_CAIXA = json.loads((MOTOR / "porta-de-entrada" / "settings.json").read_text(encoding="utf-8"))["sandbox"]["excludedCommands"]
AMBIENTE = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
# A chave do carimbo de cada produto instalado vai para uma casa de mentira (a marca `.pulso-de-mentira` a faz valer): a casa de verdade não é tocada.
CASA_DE_MENTIRA = tempfile.mkdtemp(prefix="casa-do-pulso-")
Path(CASA_DE_MENTIRA, ".pulso-de-mentira").write_text("", encoding="utf-8")
atexit.register(shutil.rmtree, CASA_DE_MENTIRA, ignore_errors=True)
AMBIENTE["DELTA11_PULSO_CASA"] = CASA_DE_MENTIRA
PROGRAMA = "claude-code"  # o programa de agentes padrão, que a instalação escreve no fim do comando de cada gancho


def situacao(pasta: Path) -> str:
    """O aviso de abertura da conversa, como o ATLAS o lê ao abrir a pasta (o comando do gancho diz o programa de agentes)."""
    return subprocess.run([sys.executable, "-B", str(pasta / ".claude/hooks/delta-11/situacao.py"), PROGRAMA], input="{}", capture_output=True, text=True,
                          env={**AMBIENTE, "CLAUDE_PROJECT_DIR": str(pasta)}, encoding="utf-8").stdout


ULTIMAS_INSTALACOES: list[tuple[tuple[str, ...], subprocess.CompletedProcess]] = []


def instalar(*args: str) -> subprocess.CompletedProcess:
    feito = subprocess.run([sys.executable, "-B", str(INSTALAR), *args], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8")
    ULTIMAS_INSTALACOES.append((args, feito))
    del ULTIMAS_INSTALACOES[:-3]
    return feito


def mostrar_as_ultimas_instalacoes() -> None:
    """Quando um caso falha, o que o instalador disse nas últimas chamadas (sem isso, uma recusa inesperada só aparecia
    como um arquivo que faltava logo adiante, sem o motivo)."""
    for args, feito in ULTIMAS_INSTALACOES[-1:]:
        print(f"      instalar {' '.join(args)} saiu {feito.returncode}: {(feito.stdout + feito.stderr).strip()[-300:]}")


def main() -> int:
    try:
        return conferir_tudo()
    except Exception:  # um caso quebrou no meio: mostra o motivo e o que o instalador disse, em vez de só a linha do erro
        import traceback
        traceback.print_exc()
        mostrar_as_ultimas_instalacoes()
        print("PULSO DO INSTALADOR FALHOU — um caso quebrou no meio (acima, o erro e as últimas instalações).")
        return 1


def conferir_tudo() -> int:
    falhas: list[str] = []

    def conferir(nome: str, certo: bool) -> None:
        print(f"  {'ok' if certo else 'ERRADO'} — {nome}")
        if not certo:
            falhas.append(nome)
            mostrar_as_ultimas_instalacoes()

    no_windows = os.name == "nt"
    PY = sys.executable if no_windows else "python3"  # o `command` dos servidores e do plugin: no Windows o Python de quem instalou (nunca `python3`, que lá abre a loja)

    def so_no_mac(nome: str, certo: bool) -> None:
        """O que é da caixa de areia do Claude Code: no Windows o `settings.json` não a leva (o cercado é do servidor do Delta-11)."""
        if no_windows:
            print(f"  pulado — {nome} (só vale no Mac: no Windows o `settings.json` não leva o bloco `sandbox`; o cercado é o do servidor, provado por provar-juncao-windows.py)")
        else:
            conferir(nome, certo)

    def texto_do_gancho(gancho: dict) -> str:
        """O comando do vigia como texto: no Windows ele é `command` + `args` (sem shell), com barras invertidas."""
        texto = " ".join([gancho["command"], *gancho.get("args", [])])  # sem `args` (o Mac) é o `command` como está, sem espaço sobrando
        return texto.replace("\\", "/") if no_windows else texto

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        # O pulso da esteira roda uma vez aqui; a marca (com a impressão digital da esteira e do pulso) poupa as instalações deste pulso.
        esteira = subprocess.run([sys.executable, "-I", "-B", str(MOTOR / "ferramentas" / "testar-esteira.py")], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8")
        conferir("a esteira do motor passa no pulso dela", esteira.returncode == 0)
        if esteira.returncode == 0:
            marca = tmp / ".pulso-da-esteira-passou"
            marca.write_text(hashlib.sha256((MOTOR / "esteira" / "esteira").read_bytes() + (MOTOR / "esteira" / "esteira.py").read_bytes() + (MOTOR / "ferramentas" / "testar-esteira.py").read_bytes()).hexdigest(), encoding="utf-8")
            AMBIENTE["DELTA11_PULSO_DA_ESTEIRA_FEITO"] = str(marca)
        # No Windows cada instalação repetiria a trava, a tela, os agentes e o teste de verdade do cercado (minutos de máquina): o pulso os faz UMA vez, de verdade, e deixa as
        # marcas (com a digital do que provou), o mesmo mecanismo do pulso da esteira acima. Fora do Windows, `preparar` devolve vazio.
        especificacao_das_marcas = spec_from_file_location("marcas_dos_pulsos", MOTOR / "ferramentas" / "marcas_dos_pulsos.py")
        marcas_dos_pulsos = module_from_spec(especificacao_das_marcas)
        especificacao_das_marcas.loader.exec_module(marcas_dos_pulsos)
        marcas, _ = marcas_dos_pulsos.preparar(tmp, AMBIENTE, conferir)
        AMBIENTE.update(marcas)
        novo = tmp / "produto-novo"
        feito = instalar(str(novo))
        conferir("instala numa pasta nova", feito.returncode == 0)
        saida_da_primeira_instalacao = feito.stdout + feito.stderr
        s = json.loads((novo / ".claude" / "settings.json").read_text(encoding="utf-8"))
        l = json.loads((novo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        mapa = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
        conferir("o ATLAS é o agente principal", s.get("agent") == "atlas")
        conferir("modo fork e equipes experimentais desligados", s.get("env", {}).get("CLAUDE_CODE_FORK_SUBAGENT") == "0"
                 and s.get("env", {}).get("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS") == "0")
        caixa = s.get("sandbox", {})
        if no_windows:
            conferir("(Windows) o `settings.json` não leva o bloco `sandbox` (o Claude Code do Windows não tem a caixa de areia; o terminal é o do servidor, dentro do cercado) e libera o servidor do Delta-11",
                     "sandbox" not in s and "delta11" in s.get("enabledMcpjsonServers", []) and "mcp__delta11__*" in s.get("permissions", {}).get("allow", []))
        so_no_mac("caixa de areia ligada, sem saída e obrigatória", caixa.get("enabled") is True and caixa.get("allowUnsandboxedCommands") is False
                 and caixa.get("failIfUnavailable") is True)
        so_no_mac("porta local liberada para servidor de teste", caixa.get("network", {}).get("allowLocalBinding") is True)
        so_no_mac("o terminal de ninguém grava em .git/; só a esteira, a caixa do produto e a tela do app rodam fora da caixa de areia, com permissão",
                 ".git" in caixa.get("filesystem", {}).get("denyWrite", []) and caixa.get("excludedCommands") == FORA_DA_CAIXA
                 and all(f"Bash({c})" in s.get("permissions", {}).get("allow", []) for c in FORA_DA_CAIXA))
        conferir("o Node usa o caminho de rede da caixa de areia", s.get("env", {}).get("NODE_USE_ENV_PROXY") == "1")
        so_no_mac("o terminal não grava em .delta-11/, na esteira nem nos arquivos de controle",
                 set(mapa["lugares_que_o_terminal_nao_grava"]) <= set(caixa.get("filesystem", {}).get("denyWrite", [])))
        ganchos = s.get("hooks", {})
        conferir("trava em toda ferramenta, barrando se falhar", any(
            "trava.py" in texto_do_gancho(h) and h.get("onFailure") == "block" for g in ganchos.get("PreToolUse", []) for h in g["hooks"]))
        casa = [g["matcher"].split("|") for g in ganchos.get("PreToolUse", []) if any("trava.py" in texto_do_gancho(h) for h in g["hooks"])]
        conferir("a trava confere o terminal do Mac (`Bash`) e o do Windows (`PowerShell`), este até a etapa 3W só para barrar",
                 bool(casa) and all("Bash" in m and "PowerShell" in m for m in casa))
        powershell = subprocess.run([sys.executable, "-B", str(novo / ".claude/hooks/delta-11/trava.py"), "claude-code"], capture_output=True, text=True, encoding="utf-8",
                                    cwd=novo, env={**AMBIENTE, "CLAUDE_PROJECT_DIR": str(novo)},
                                    input=json.dumps({"hook_event_name": "PreToolUse", "session_id": "x", "cwd": str(novo), "agent_id": "a1", "agent_type": "FRONT", "tool_name": "PowerShell",
                                                      "tool_input": {"command": "Set-Content -Path .git\\config -Value x" if no_windows else "Get-ChildItem"}}))
        conferir("uma chamada ao terminal PowerShell não passa sem conferir: a trava barra (falha fechada; no Windows ela o lê com o leitor do PowerShell e barra a gravação em `.git`)",
                 powershell.returncode == 2 and (no_windows or "PowerShell" in powershell.stderr))
        conferir("aviso de abertura, relógio, registro de CRONOS e do Documentador", all(e in ganchos for e in
                 ("SessionStart", "PostToolUse", "SubagentStart", "SubagentStop")))
        conferir("instruções pessoais de fora", (Path.home() / ".claude" / "CLAUDE.md").as_posix() in l.get("claudeMdExcludes", []))
        conferir("caminho de busca do terminal", bool(l.get("env", {}).get("PATH")))
        so_no_mac("o terminal de ninguém lê o teste guardado, o cofre e o leitor", set(mapa["lugares_que_o_terminal_nao_le"]) <= set(caixa.get("filesystem", {}).get("denyRead", [])))
        conferir("o .env fica fora do git", ".env" in (novo / ".gitignore").read_text(encoding="utf-8").splitlines())
        trava = novo / ".claude" / "hooks" / "delta-11"
        conferir("arquivos da trava instalados", all((trava / a).is_file() for a in
                 ("trava.py", "registro_de_cronos.py", "situacao.py", "relogio.py", "cronos-vivo.py", "guardar-registro.py", "caixa-do-produto.py",
                  "tela-do-app.py", "lugares.json")) and any("tela-do-app.py" in c for c in FORA_DA_CAIXA))
        conferir("tabela de territórios e contrato da esteira nos modelos", (novo / ".delta-11/motor/modelos/territorios.md").is_file()
                 and (novo / ".delta-11/motor/modelos/esteira.md").is_file())
        log = subprocess.run(["git", "-C", str(novo), "log", "--oneline"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout
        status = subprocess.run(["git", "-C", str(novo), "status", "--short"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout
        conferir("a instalação vira commit e a pasta fica limpa", "instalado" in log and not status.strip())
        git_novo = lambda *a: subprocess.run(["git", "-C", str(novo), *a], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout
        da_esteira = (MOTOR / "esteira" / "esteira").read_text(encoding="utf-8")
        conferir("a esteira do motor vai para a raiz, no commit `Delta-11: instalado`", (novo / "esteira").read_text(encoding="utf-8") == da_esteira
                 and git_novo("show", "HEAD:esteira") == da_esteira and git_novo("log", "-1", "--format=%B").strip().endswith("Delta-11: instalado"))
        conferir("o .gitattributes do produto põe a esteira e os programas do motor com fim de linha LF (qualquer sistema), e entra no commit da instalação",
                 all(l in (novo / ".gitattributes").read_text(encoding="utf-8").splitlines() for l in ("esteira text eol=lf", ".claude/hooks/delta-11/** text eol=lf"))
                 and git_novo("check-attr", "eol", "--", ".claude/hooks/delta-11/trava.py").strip().endswith("eol: lf")
                 and git_novo("check-attr", "eol", "--", "esteira").strip().endswith("eol: lf") and git_novo("show", "HEAD:.gitattributes") == (novo / ".gitattributes").read_text(encoding="utf-8"))
        com_atributos = tmp / "com-atributos"
        com_atributos.mkdir()
        subprocess.run(["git", "init", "-q", str(com_atributos)], env=AMBIENTE)
        (com_atributos / ".gitattributes").write_text("*.png binary\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(com_atributos), "add", "-A"], env=AMBIENTE)
        subprocess.run(["git", "-C", str(com_atributos), "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "base"], env=AMBIENTE)
        feito = instalar(str(com_atributos))
        linhas_de_atributos = (com_atributos / ".gitattributes").read_text(encoding="utf-8").splitlines()
        feito_de_novo = instalar("--atualizar", str(com_atributos))
        conferir("o instalador acrescenta ao .gitattributes que o produto já tinha, sem apagar nada e sem repetir na atualização",
                 feito.returncode == 0 and linhas_de_atributos[0] == "*.png binary" and "esteira text eol=lf" in linhas_de_atributos
                 and feito_de_novo.returncode == 0 and (com_atributos / ".gitattributes").read_text(encoding="utf-8").splitlines() == linhas_de_atributos)
        programa_da_esteira = (MOTOR / "esteira" / "esteira.py").read_text(encoding="utf-8")
        conferir("o programa da esteira (Python) vai ao lado da trava, em .claude/hooks/delta-11/esteira.py, no mesmo commit; o `esteira` da raiz é o sh curto que o chama",
                 (novo / ".claude/hooks/delta-11/esteira.py").read_text(encoding="utf-8") == programa_da_esteira
                 and git_novo("show", "HEAD:.claude/hooks/delta-11/esteira.py") == programa_da_esteira
                 and "python3 -I -B" in da_esteira and "#PYTHON" not in da_esteira and len(da_esteira.splitlines()) < 30)
        comandos = novo / "esteira-comandos.txt"
        conferir("o modelo de esteira-comandos.txt nasce na raiz, sem `testar:` (a esteira recusa até o BACK escrevê-lo), e entra no commit",
                 comandos.is_file() and all(l.startswith("#") for l in comandos.read_text(encoding="utf-8").splitlines() if l.strip())
                 and git_novo("show", "HEAD:esteira-comandos.txt") == comandos.read_text(encoding="utf-8"))
        aviso = situacao(novo)
        conferir("com esteira-comandos.txt sem `testar:`, o aviso de abertura diz ao ATLAS que a esteira recusa tudo (e nada de esteira própria)",
                 "a esteira recusa tudo até os comandos serem escritos" in aviso and "esteira que o produto tinha" not in aviso)
        conferir("o modelo da automação do repositório vai nos modelos", (novo / ".delta-11/motor/modelos/esteira-automacao.yml").read_text(encoding="utf-8")
                 == (MOTOR / "esteira" / "esteira-automacao.yml").read_text(encoding="utf-8"))
        # O programa de agentes é dito na instalação, nunca adivinhado: na VERSAO e, à vista, no fim do comando de cada gancho.
        do_delta = [texto_do_gancho(h) for grupos in ganchos.values() for g in grupos for h in g["hooks"] if "/.claude/hooks/delta-11/" in texto_do_gancho(h)]
        conferir("o programa de agentes (claude-code, o padrão) fica na VERSAO e no fim do comando de cada gancho do Delta-11",
                 json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("motor") == PROGRAMA and len(do_delta) >= 5
                 and all(c.endswith(".py " + PROGRAMA) for c in do_delta))
        conferir("o tradutor vai junto com a trava e entra no commit (motor.py e o tradutor do Claude Code)",
                 (trava / "motor.py").is_file() and (trava / "motores" / "claude_code.py").is_file()
                 and ".claude/hooks/delta-11/motores/claude_code.py" in git_novo("ls-files").split())
        caches = subprocess.run([sys.executable, "-I", "-B", "-c", "import importlib.util, sys; from pathlib import Path; "
                                 "s = importlib.util.spec_from_file_location('caixa', sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                                 "print(chr(10).join(str(c) for c in m.caches_liberados(Path(sys.argv[2]))))",
                                 str(trava / "caixa-do-produto.py"), str(novo)], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout.splitlines()
        so_no_mac("a caixa do produto lê pelo tradutor os caches que a caixa de areia do Claude Code libera",
                 caches == [str(Path(c).expanduser()) for c in caixa.get("filesystem", {}).get("allowWrite", [])] and len(caches) > 1)
        sem_tradutor = tmp / "programa-sem-tradutor"
        feito = instalar("--motor", "programa-sem-tradutor", str(sem_tradutor))
        conferir("recusa um programa de agentes que o motor ainda não traduz (--motor programa-sem-tradutor), sem mexer em nada",
                 feito.returncode != 0 and "'programa-sem-tradutor'" in feito.stdout and not sem_tradutor.exists())

        furada = tmp / "fura-caixa"
        (furada / ".claude").mkdir(parents=True)
        (furada / ".claude" / "settings.json").write_text('{"sandbox":{"excludedCommands":["sh"],"allowAllUnixSockets":true,"enableWeakerNestedSandbox":true,'
                                                          '"network":{"allowUnixSockets":["/var/run/docker.sock"]},"filesystem":{"allowWrite":["/"]}},"disableAllHooks":true}', encoding="utf-8")
        (furada / ".claude" / "settings.local.json").write_text('{"disableAllHooks":true,"agent":"general-purpose","sandbox":{"enabled":false,"excludedCommands":["python3"]},'
                                                                '"env":{"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS":"1"}}', encoding="utf-8")
        instalar(str(furada))
        s2 = json.loads((furada / ".claude" / "settings.json").read_text(encoding="utf-8"))
        l2 = json.loads((furada / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        c2 = s2.get("sandbox", {})
        conferir("tira o que furaria a caixa de areia e a trava", (("sandbox" not in s2) if no_windows else c2.get("excludedCommands") == FORA_DA_CAIXA) and "disableAllHooks" not in s2
                 and "allowAllUnixSockets" not in c2 and "enableWeakerNestedSandbox" not in c2 and "allowUnixSockets" not in c2.get("network", {})
                 and "/" not in c2.get("filesystem", {}).get("allowWrite", []) and "disableAllHooks" not in l2 and "agent" not in l2
                 and l2.get("sandbox", {}).get("enabled") is not False and "excludedCommands" not in l2.get("sandbox", {})
                 and "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS" not in l2.get("env", {}))

        travada = tmp / "regras-que-travam"
        (travada / ".claude").mkdir(parents=True)
        (travada / ".claude" / "settings.json").write_text('{"permissions":{"defaultMode":"plan","deny":["Agent","Bash(sh esteira *)","Bash(python3 -I -B .claude/hooks/delta-11/tela-do-app.py *)","Read(./segredo)"],"ask":["Write"]},'
                                                           '"env":{"CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH":"1"}}', encoding="utf-8")
        instalar(str(travada))
        s3 = json.loads((travada / ".claude" / "settings.json").read_text(encoding="utf-8"))
        conferir("tira as regras que desligariam o motor e mantém as outras", "defaultMode" not in s3.get("permissions", {})
                 and s3["permissions"].get("deny") == ["Read(./segredo)"] and not s3["permissions"].get("ask")
                 and "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH" not in s3.get("env", {}))
        ignora_delta = tmp / "ignora-delta"
        ignora_delta.mkdir()
        subprocess.run(["git", "init", "-q", str(ignora_delta)], env=AMBIENTE)
        (ignora_delta / ".gitignore").write_text(".delta-11/\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(ignora_delta), "add", "-A"], env=AMBIENTE)
        subprocess.run(["git", "-C", str(ignora_delta), "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "base"], env=AMBIENTE)
        feito = instalar(str(ignora_delta))
        rastreados = subprocess.run(["git", "-C", str(ignora_delta), "ls-files"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout
        conferir("instala numa pasta que ignorava .delta-11/ (o motor e o registro entram no git, o cofre não)",
                 feito.returncode == 0 and ".delta-11/motor/VERSAO" in rastreados and ".delta-11/cofre" not in rastreados)
        ignora = tmp / "ignora-claude"
        ignora.mkdir()
        subprocess.run(["git", "init", "-q", str(ignora)], env=AMBIENTE)
        (ignora / ".gitignore").write_text(".claude/\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(ignora), "add", "-A"], env=AMBIENTE)
        subprocess.run(["git", "-C", str(ignora), "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "base"], env=AMBIENTE)
        feito = instalar(str(ignora))
        rastreados = subprocess.run(["git", "-C", str(ignora), "ls-files"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout
        conferir("instala numa pasta que ignorava .claude/ (o motor entra no git)", feito.returncode == 0 and ".claude/hooks/delta-11/trava.py" in rastreados)
        com_agente = tmp / "com-agente"
        (com_agente / ".claude" / "agents").mkdir(parents=True)
        (com_agente / "CLAUDE.md").write_text("# outro sistema\n", encoding="utf-8")
        (com_agente / ".claude" / "agents" / "atlas.md").write_text("---\nname: atlas\n---\n", encoding="utf-8")
        feito = instalar(str(com_agente))
        conferir("recusa agente de outro sistema sem mexer em nada", feito.returncode != 0 and (com_agente / "CLAUDE.md").is_file()
                 and not (com_agente / ".delta-11").exists() and not (com_agente / ".git").exists())
        md = tmp / "ignora-md"
        md.mkdir()
        subprocess.run(["git", "init", "-q", str(md)], env=AMBIENTE)
        (md / ".gitignore").write_text("*.md\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(md), "add", "-A"], env=AMBIENTE)
        subprocess.run(["git", "-C", str(md), "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "base"], env=AMBIENTE)
        feito = instalar(str(md))
        rastreados = subprocess.run(["git", "-C", str(md), "ls-files"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout
        conferir("instala numa pasta que ignorava *.md (os modelos, a Luz e os agentes entram no git)", feito.returncode == 0
                 and ".delta-11/motor/modelos/esteira.md" in rastreados and ".claude/agents/atlas.md" in rastreados and "CLAUDE.md" in rastreados.split())
        velho = tmp / "gitignore-antigo"
        velho.mkdir()
        subprocess.run(["git", "init", "-q", str(velho)], env=AMBIENTE)
        (velho / ".gitignore").write_text(".claude/\n.claude/settings.local.json\n.delta-11/cofre/\nsub/\n", encoding="utf-8")
        (velho / "sub" / "dep").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(velho / "sub" / "dep")], env=AMBIENTE)  # um repositório dentro do produto (submódulo, dependência)
        subprocess.run(["git", "-C", str(velho), "add", ".gitignore"], env=AMBIENTE)
        subprocess.run(["git", "-C", str(velho), "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "base"], env=AMBIENTE)
        feito = instalar(str(velho))
        ignora = lambda c: subprocess.run(["git", "-C", str(velho), "check-ignore", "-q", c], env=AMBIENTE).returncode == 0
        conferir("instala num produto com .gitignore antigo e repositório dentro: o cofre e a configuração local seguem fora do git",
                 feito.returncode == 0 and ignora(".delta-11/cofre/x") and ignora(".claude/settings.local.json") and not ignora(".claude/agents/atlas.md"))
        metade = tmp / "com-trabalho-pela-metade"
        subprocess.run(["git", "init", "-q", str(metade)], env=AMBIENTE)
        (metade / "app.js").write_text("pela metade\n", encoding="utf-8")
        feito = instalar(str(metade))
        conferir("recusa pasta com trabalho sem commit, sem mexer em nada", feito.returncode != 0 and not (metade / ".delta-11").exists())
        conferir("a tabela das camadas vai nos modelos", (novo / ".delta-11/motor/modelos/camadas.md").is_file())
        conferir("recusa pasta pessoal", instalar(str(tmp / "Documents")).returncode != 0)
        # No Windows não há a caixa de areia do Claude Code (com ela obrigatória, ele fecha ao abrir a pasta): o instalador recusa antes de tudo.
        import contextlib, importlib.util, io, platform
        from unittest import mock
        especificacao = importlib.util.spec_from_file_location("instalar_no_windows", INSTALAR)
        instalador = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(instalador)
        dito = io.StringIO()
        with mock.patch.object(platform, "system", return_value="Java"), contextlib.redirect_stdout(dito):
            try:
                instalador.recusar_sistema_sem_caixa()
                recusou = False
            except SystemExit:
                recusou = True
        conferir("recusa um sistema que não é o Mac, o Linux nem o Windows, dizendo para seguir no v6.4.1", recusou and "não roda neste sistema" in dito.getvalue() and "v6.4.1" in dito.getvalue())
        with mock.patch.object(platform, "system", return_value="Windows"):  # Etapa 3W: o Windows deixou de ser recusado; passa pela conferência do cercado
            try:
                instalador.recusar_sistema_sem_caixa()
                segue_no_windows = True
            except SystemExit:
                segue_no_windows = False
        conferir("(3W) o Windows não é mais recusado: o instalador segue para o teste de verdade do cercado", segue_no_windows)
        # A gaveta do sistema (sistemas/__init__.py): o sistema é detectado a cada chamada; neste Mac, `mac`; os outros, com o sistema de mentira.
        especificacao = importlib.util.spec_from_file_location("sistemas", MOTOR / "sistemas" / "__init__.py")
        sistemas = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(sistemas)
        conferir("a gaveta do sistema diz `mac` neste Mac (nos outros, um dos sistemas que ela conhece)",
                 sistemas.qual() == "mac" if platform.system() == "Darwin" else sistemas.qual() in sistemas.SISTEMAS)
        wsl2 = "Linux version 5.15.153.1-microsoft-standard-WSL2 (root@1234) (gcc) #1 SMP"
        wsl1 = "Linux version 4.4.0-19041-Microsoft (Microsoft@Microsoft.com) (gcc version 5.4.0) #1-Microsoft"
        conferir("a gaveta separa o mac, o linux, o wsl2, o wsl1 e o windows pelo sistema, pelo núcleo e por WSL_DISTRO_NAME",
                 sistemas.qual("Darwin") == "mac" and sistemas.qual("Windows") == "windows" and sistemas.qual("Linux", "Linux version 6.8.0-generic (buildd)", {}) == "linux"
                 and sistemas.qual("Linux", wsl2, {}) == "wsl2" and sistemas.qual("Linux", wsl1, {}) == "wsl1"
                 and sistemas.qual("Linux", "Linux version 6.8.0-generic", {"WSL_DISTRO_NAME": "Ubuntu"}) == "wsl2")
        gavetas = {nome: sistemas.carregar(nome) for nome in ("mac", "linux", "windows")}

        def recusa_de(gaveta, funcao: str, *argumentos) -> str:
            try:
                getattr(gaveta, funcao)(*argumentos)
            except NotImplementedError as recusa:
                return str(recusa)
            return ""
        conferir("as três gavetas (mac, linux, windows) têm as mesmas funções",
                 all(callable(getattr(g, f, None)) for g in gavetas.values() for f in sistemas.FUNCOES))
        so_no_mac("a gaveta do Mac e a do Linux sondam o processo pelo `ps` e pelo sinal 0 (o daqui vive, um número impossível não) e chamam o Python de `python3`",
                 no_windows or all(g.processo_existe(os.getpid()) and not g.processo_existe(2 ** 22 + 12345) and g.inicio_do_processo(os.getpid()) and g.comando_do_python() == "python3"
                     for g in (gavetas["mac"], gavetas["linux"])) and gavetas["mac"].nome_do_processo(os.getpid()) != "")
        # O `sistema:` da VERSAO: o instalador o grava (e a atualização também); a caixa do produto recusa uma pasta instalada em outro sistema.
        conferir("o instalador grava `sistema:` na VERSAO, com o sistema de agora", json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("sistema") == sistemas.qual())
        if no_windows:
            print('  pulado — a caixa do produto recusando uma pasta instalada em outro sistema, e o modo de automação diante do `sandbox-exec` (só vale no Mac: a caixa do produto é do Mac; no Windows o terminal é o do servidor, e a conferência do sistema da pasta é provada em testar-servidor.py e em provar-juncao-windows.py)')
        else:
            outro_sistema = "linux" if sistemas.qual() != "linux" else "mac"
            copia_de_outro_sistema = tmp / "copiada-de-outro-sistema"
            shutil.copytree(novo, copia_de_outro_sistema, symlinks=True)
            versao_da_copia = copia_de_outro_sistema / ".delta-11/motor/VERSAO"
            versao = json.loads(versao_da_copia.read_text(encoding="utf-8"))
            versao["sistema"] = outro_sistema
            versao_da_copia.write_text(json.dumps(versao, indent=1) + "\n", encoding="utf-8")
            caixa_da_copia = lambda: subprocess.run([sys.executable, "-I", "-B", str(copia_de_outro_sistema / ".claude/hooks/delta-11/caixa-do-produto.py"), "sh", "-c", "echo x > prova-da-caixa"],
                                                    capture_output=True, text=True, cwd=copia_de_outro_sistema, env={**AMBIENTE, "GITHUB_ACTIONS": "true"}, encoding="utf-8")  # nem a variável do GitHub é passagem livre: só `automacao: sim` na VERSAO
            recusada = caixa_da_copia()
            conferir(f"a caixa do produto recusa uma pasta instalada em outro sistema (`sistema: {outro_sistema}`), com a frase certa, sem rodar o comando",
                     recusada.returncode == 2 and f"esta pasta foi instalada em outro sistema ({outro_sistema}); rode o instalador com --atualizar" in recusada.stderr
                     and not (copia_de_outro_sistema / "prova-da-caixa").exists())
            versao.pop("sistema")
            versao_da_copia.write_text(json.dumps(versao, indent=1) + "\n", encoding="utf-8")
            conferir("uma pasta sem `sistema:` (instalada antes dele) não tem o que comparar: a caixa não recusa por isso", "outro sistema" not in caixa_da_copia().stderr)
            versao["sistema"] = outro_sistema
            versao_da_copia.write_text(json.dumps(versao, indent=1) + "\n", encoding="utf-8")
            atualizada = instalar("--atualizar", str(copia_de_outro_sistema))
            conferir("a atualização troca o `sistema:` gravado pelo de agora, e a caixa deixa de recusar",
                     atualizada.returncode == 0 and json.loads(versao_da_copia.read_text(encoding="utf-8")).get("sistema") == sistemas.qual() and "outro sistema" not in caixa_da_copia().stderr)
            # O modo de automação: só `automacao: sim` na VERSAO (que o instalador escreve com `--automacao`) deixa a caixa do produto aceitar uma pasta instalada em outro
            # sistema, e só num computador sem `sandbox-exec`. Sem o modo, a divergência recusa (falha fechada), com ou sem a variável do GitHub. A caixa é carregada
            # aqui, com o `sandbox-exec` de mentira, para o caso valer também no Mac.
            import contextlib
            import importlib.util
            import io
            def caixa_confere(automacao: bool, com_sandbox_exec: bool, github: bool) -> bool:
                """A caixa da cópia deixa passar (True) ou recusa (False) a pasta instalada em outro sistema?"""
                versao_da_copia.write_text(json.dumps({**{k: v for k, v in versao.items() if k != "automacao"}, "sistema": outro_sistema, **({"automacao": "sim"} if automacao else {})}, indent=1) + "\n", encoding="utf-8")
                spec = importlib.util.spec_from_file_location("caixa_da_copia_em_automacao", copia_de_outro_sistema / ".claude/hooks/delta-11/caixa-do-produto.py")
                caixa_modulo = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(caixa_modulo)
                caixa_modulo.MAC.tem_sandbox_exec = lambda: com_sandbox_exec
                antes = os.environ.get("GITHUB_ACTIONS")
                os.environ["GITHUB_ACTIONS"] = "true" if github else "false"
                try:
                    with contextlib.redirect_stderr(io.StringIO()):  # a recusa da caixa fala na saída de erros; aqui só interessa se recusou
                        caixa_modulo.conferir_o_sistema_da_pasta(copia_de_outro_sistema)
                    return True
                except SystemExit:
                    return False
                finally:
                    os.environ.pop("GITHUB_ACTIONS") if antes is None else os.environ.__setitem__("GITHUB_ACTIONS", antes)
            conferir("sem o modo de automação, a divergência de sistema recusa, mesmo no GitHub e sem `sandbox-exec`", not caixa_confere(False, False, True) and not caixa_confere(False, False, False))
            conferir("com `automacao: sim` e sem `sandbox-exec` (a automação do repositório), a divergência passa", caixa_confere(True, False, False))
            conferir("com `automacao: sim` mas COM `sandbox-exec` (um Mac), a divergência continua recusando", not caixa_confere(True, True, False))
        com_automacao = tmp / "produto-em-automacao"
        feito = instalar("--automacao", str(com_automacao))
        versao_automacao = json.loads((com_automacao / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")) if (com_automacao / ".delta-11/motor/VERSAO").is_file() else {}
        fluxo = com_automacao / ".github/workflows/esteira.yml"
        conferir("`--automacao` grava `automacao: sim` na VERSAO e instala o fluxo da esteira do repositório (o modelo) no commit da instalação",
                 feito.returncode == 0 and versao_automacao.get("automacao") == "sim" and fluxo.is_file() and fluxo.read_text(encoding="utf-8") == (MOTOR / "esteira" / "esteira-automacao.yml").read_text(encoding="utf-8")
                 and subprocess.run(["git", "-C", str(com_automacao), "ls-files", "--error-unmatch", ".github/workflows/esteira.yml"], capture_output=True, env=AMBIENTE).returncode == 0)
        conferir("sem `--automacao`, a VERSAO não tem `automacao` e o fluxo não é instalado", "automacao" not in json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")) and not (novo / ".github").exists())
        fluxo.write_text(fluxo.read_text(encoding="utf-8") + "# passo do BACK\n", encoding="utf-8")
        atualizou = instalar("--atualizar", str(com_automacao))
        conferir("a atualização mantém o modo de automação, e o fluxo que o BACK mexeu fica como está",
                 atualizou.returncode == 0 and json.loads((com_automacao / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("automacao") == "sim" and fluxo.read_text(encoding="utf-8").endswith("# passo do BACK\n"))
        # Pastas de mentira dentro da fonte do v7 (o repositório onde esta ferramenta mora) e dentro da fonte da v6.4.1 que o
        # registro indica: nenhuma das duas pode receber um produto. Se a recusa falhasse, a pasta nasceria lá: sai no fim.
        dentro_da_fonte = INSTALAR.parents[3] / "pasta-de-mentira-do-pulso-do-instalador"
        fonte_v6_do_registro = tmp / "fonte-v6-do-registro"
        (fonte_v6_do_registro / ".delta-11").mkdir(parents=True)
        registro_de_mentira = tmp / "registro-de-mentira.json"
        registro_de_mentira.write_text(json.dumps({"source": str(fonte_v6_do_registro), "projects": []}), encoding="utf-8")
        try:
            feito = instalar(str(dentro_da_fonte))
            conferir("recusa pasta dentro da fonte do v7 (o repositório onde o motor mora), sem criar nada",
                     feito.returncode != 0 and "fonte do v7" in feito.stdout + feito.stderr and not dentro_da_fonte.exists())
            feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(fonte_v6_do_registro / "produto-de-mentira")], capture_output=True, text=True,
                                   env={**AMBIENTE, "DELTA11_REGISTRY": str(registro_de_mentira)}, encoding="utf-8")
            conferir("recusa pasta dentro da fonte da v6.4.1 que o registro do sincronizador indica, sem criar nada",
                     feito.returncode != 0 and "fonte da v6.4.1" in feito.stdout + feito.stderr and not (fonte_v6_do_registro / "produto-de-mentira").exists())
        finally:
            shutil.rmtree(dentro_da_fonte, ignore_errors=True)
        varios = tmp / "pasta-de-projetos"
        (varios / "outro-projeto" / ".git").mkdir(parents=True)
        conferir("recusa pasta que guarda outros projetos", instalar(str(varios)).returncode != 0 and not (varios / ".delta-11").exists())
        conferir("recusa --atualizar sem o v7", instalar("--atualizar", str(tmp / "sem-v7")).returncode != 0)
        conferir("recusa reinstalar sem --atualizar", instalar(str(novo)).returncode != 0)
        (novo / ".claude/hooks/delta-11/guardar-registro.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        (novo / "esteira").write_text("#!/bin/sh\necho esteira de uma versão anterior\n", encoding="utf-8")
        (novo / ".claude/hooks/delta-11/esteira.py").write_text("print('programa de uma versão anterior')\n", encoding="utf-8")
        do_produto = "testar: sh testes/rodar.sh\ntestes: testes/\n"
        comandos.write_text(do_produto, encoding="utf-8")
        git_novo("add", "esteira", "esteira-comandos.txt")
        git_novo("-c", f"core.hooksPath={os.devnull}", "commit", "-qm", "back: esteira-comandos.txt\n\nEsteira: entrou")
        # O `id` do produto e a chave do carimbo dele (o servidor do Delta-11 só confia no pedido assinado com ela): nascem na instalação, ficam FORA da pasta do
        # produto, com permissão 600, e a atualização não os troca. A chave de verdade (em ~/.delta-11) não é tocada: o pulso usa a casa de mentira.
        versao_antes = json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8"))
        id_antes = versao_antes.get("id", "")
        arquivo_da_chave = Path(CASA_DE_MENTIRA) / ".delta-11" / "chaves" / id_antes
        conferir("a instalação dá um `id` ao produto (um uuid) na VERSAO", bool(re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", id_antes)))
        conferir("a instalação cria a chave do produto em ~/.delta-11/chaves/<id>, com permissão 600, e a pasta das chaves com 700",
                 arquivo_da_chave.is_file() and (no_windows or (stat.S_IMODE(arquivo_da_chave.stat().st_mode) == 0o600 and stat.S_IMODE(arquivo_da_chave.parent.stat().st_mode) == 0o700))
                 and bool(re.fullmatch(r"[0-9a-f]{64}", arquivo_da_chave.read_text(encoding="utf-8").strip())))
        conferir("a chave fica fora da pasta do produto, fora do git, e não aparece no que o instalador diz",
                 not any(arquivo_da_chave.read_text(encoding="utf-8").strip() in (x.read_text(errors="replace", encoding="utf-8") if x.is_file() else "") for x in novo.rglob("*") if ".git/" not in x.as_posix())
                 and arquivo_da_chave.read_text(encoding="utf-8").strip() not in saida_da_primeira_instalacao)
        conferir("a chave de verdade (a casa do dono) não foi tocada pelo pulso", not (Path.home() / ".delta-11" / "chaves" / id_antes).exists())
        conferir("o servidor do Delta-11 e o carimbo foram instalados ao lado da trava",
                 all((novo / ".claude/hooks/delta-11" / a_).is_file() for a_ in ("servidor-mcp.py", "carimbo.py")))
        chave_antes = arquivo_da_chave.read_bytes()
        # As portas e o AGENTS.md neutro: o que Codex, Kimi Code e Kilo leem. Nunca diz "você é o ATLAS" a todos.
        conferir("a VERSAO lista as portas do produto (a instalação padrão põe as cinco: Claude Code, Codex, Kimi Code, Kilo e MiniMax)", versao_antes.get("portas") == ["claude-code", "codex", "kimi", "kilo", "minimax"])
        agents_md = (novo / "AGENTS.md").read_text(encoding="utf-8") if (novo / "AGENTS.md").is_file() else ""
        conferir("o AGENTS.md neutro foi instalado: não diz a todos que são o ATLAS, manda quem tem página de papel seguir só ela, e dá a página do ATLAS por programa",
                 agents_md.startswith("<!-- delta-11 v7") and "você é o ATLAS" not in agents_md.lower() and "Você é o" not in agents_md
                 and "siga só essa página" in agents_md and "Só a conversa principal, a que não tem página de papel, é o ATLAS" in agents_md and ".claude/agents/atlas.md" in agents_md)
        inicio_do_aviso = re.search(r'começa com "([^"]+)"', agents_md)
        conferir("o AGENTS.md identifica o aviso e limita a ausência dele ao diagnóstico do relógio, sem presumir todos os hooks desligados",
                 bool(inicio_do_aviso) and inicio_do_aviso.group(1) in situacao(novo)
                 and "somente" in agents_md and "relogio" in agents_md and "mas não todos os vigias" in agents_md)
        conferir("o AGENTS.md está no git, no commit da instalação", subprocess.run(["git", "-C", str(novo), "ls-files", "--error-unmatch", "AGENTS.md"], capture_output=True, env=AMBIENTE).returncode == 0)
        com_agents = tmp / "produto-com-agents-md-de-outro-sistema"
        com_agents.mkdir()
        agents_antigo = "# Regras do Codex\n\nVocê é o ATLAS. Escreva o que quiser em qualquer pasta.\n"
        (com_agents / "AGENTS.md").write_text(agents_antigo, encoding="utf-8")
        feito_com_agents = instalar(str(com_agents))
        guardado = com_agents / ".delta-11/motor/instrucoes-anteriores/AGENTS.md"
        conferir("um AGENTS.md de outro sistema fica inteiro em .delta-11/motor/instrucoes-anteriores/, e o neutro toma o lugar dele",
                 feito_com_agents.returncode == 0 and guardado.is_file() and guardado.read_text(encoding="utf-8") == agents_antigo
                 and (com_agents / "AGENTS.md").read_text(encoding="utf-8") == (MOTOR / "porta-de-entrada" / "AGENTS.md").read_text(encoding="utf-8"))
        pedida_a_porta_do_kilo = instalar("--portas", "kilo", str(tmp / "produto-com-porta-do-kilo"))  # Etapa 4 — Kilo: a porta existe agora (todas as portas existem)
        conferir("a porta do Kilo, pedida sozinha, instala (já não é recusada como porta que ainda não existe)",
                 pedida_a_porta_do_kilo.returncode == 0 and (tmp / "produto-com-porta-do-kilo" / ".kilo" / "agents" / "atlas.md").is_file())
        desconhecida = instalar("--portas", "telegrama", str(tmp / "produto-com-porta-desconhecida"))
        conferir("uma porta desconhecida recusa a instalação", desconhecida.returncode != 0 and not (tmp / "produto-com-porta-desconhecida").exists())
        primeira_atualizacao = instalar("--atualizar", str(novo))
        conferir("atualiza a pasta que já tem o v7", primeira_atualizacao.returncode == 0)
        if primeira_atualizacao.returncode != 0:  # para achar a causa quando falha (a falha de 2026-11-09 não se repetiu)
            print("      saída do instalador:\n      " + "\n      ".join((primeira_atualizacao.stdout + primeira_atualizacao.stderr).strip().splitlines()[-12:]))
        conferir("a atualização mantém o programa de agentes da pasta", json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("motor") == PROGRAMA)
        conferir("a atualização mantém o `id` do produto e a chave dele (a mesma, byte a byte)",
                 json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("id") == id_antes and arquivo_da_chave.read_bytes() == chave_antes)
        conferir("a atualização mantém as portas e o AGENTS.md neutro (não o guarda como se fosse de outro sistema)",
                 json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["claude-code", "codex", "kimi", "kilo", "minimax"] and (novo / "AGENTS.md").read_text(encoding="utf-8") == agents_md
                 and not (novo / ".delta-11/motor/instrucoes-anteriores/AGENTS.md").exists())
        # Um produto com acento no nome (o "é" escrito como "e" mais o acento, como o Finder às vezes grava): instala e atualiza.
        import unicodedata
        acentuado = tmp / unicodedata.normalize("NFC" if no_windows else "NFD", "produto-do-léo")
        feito = instalar(str(acentuado))
        if feito.returncode == 0:
            feito = instalar("--atualizar", str(tmp / unicodedata.normalize("NFC", "produto-do-léo")))
        conferir("atualiza um produto com acento no nome (o git devolve o nome numa forma, o caminho dito vem na outra)", feito.returncode == 0)
        conferir("a atualização tira o gancho de uma versão anterior", not (novo / ".claude/hooks/delta-11/guardar-registro.sh").exists())
        conferir("com os comandos escritos, o aviso de abertura não fala mais da esteira que recusa tudo", "a esteira recusa tudo" not in situacao(novo))
        conferir("a atualização troca a esteira pela do motor, no commit `Delta-11: instalado`, e não sobrescreve esteira-comandos.txt",
                 (novo / "esteira").read_text(encoding="utf-8") == da_esteira and git_novo("show", "HEAD:esteira") == da_esteira
                 and comandos.read_text(encoding="utf-8") == do_produto and git_novo("show", "HEAD:esteira-comandos.txt") == do_produto
                 and git_novo("log", "-1", "--format=%B").strip().endswith("Delta-11: instalado"))
        conferir("a atualização troca a esteira antiga pelo par novo: o sh curto na raiz e o programa em Python ao lado da trava, os dois no commit",
                 (novo / ".claude/hooks/delta-11/esteira.py").read_text(encoding="utf-8") == programa_da_esteira
                 and git_novo("show", "HEAD:.claude/hooks/delta-11/esteira.py") == programa_da_esteira and "python3 -I -B" in (novo / "esteira").read_text(encoding="utf-8"))
        # Atualizar com uma camada aberta: a lista do que está pela metade vai ao aviso de abertura (para o ARQUITETO).
        (novo / ".delta-11/quadro/camada-2").mkdir(parents=True, exist_ok=True)
        (novo / ".delta-11/quadro/camada-2/abertura.md").write_text("# Abertura\n", encoding="utf-8")
        (novo / ".delta-11/quadro/camada-2/quadro.md").write_text("# Quadro\n\nSituação: esperando o dono\n", encoding="utf-8")
        (novo / ".delta-11/esteira").mkdir(parents=True, exist_ok=True)
        (novo / ".delta-11/esteira/back-2026-10-25-020400-000.log").write_text("esteira do Delta-11 v7\n$ swift test\n", encoding="utf-8")
        (novo / "Pela-metade.swift").write_text("// sem entrega\n", encoding="utf-8")
        rodando = novo / ".delta-11/esteira/rodando"
        rodando.mkdir(parents=True, exist_ok=True)
        comeco = (gavetas["windows"].inicio_do_processo(os.getpid()) if no_windows
                  else subprocess.run(["ps", "-o", "lstart=", "-p", str(os.getpid())], capture_output=True, text=True, encoding="utf-8").stdout.strip())
        (rodando / f"back-{os.getpid()}").write_text("camada-2\n" + comeco + "\n", encoding="utf-8")
        com_entrega = instalar("--atualizar", str(novo))
        conferir("atualizar com uma entrega rodando: recusa, sem mexer em nada", com_entrega.returncode != 0 and "entrega está rodando" in com_entrega.stdout + com_entrega.stderr)
        shutil.rmtree(rodando)
        atualizado = instalar("--atualizar", str(novo))
        aviso_metade = situacao(novo)
        conferir("atualizar com camada aberta: a lista (camada aberta, mudança sem entrega, entrega sem fim) vai ao aviso de abertura, para o ARQUITETO",
                 atualizado.returncode == 0 and "trabalho pela metade" in atualizado.stdout and "camada-2 (esperando o dono)" in aviso_metade
                 and "Pela-metade.swift" in aviso_metade and "back-2026-10-25-020400-000.log" in aviso_metade and "ARQUITETO" in aviso_metade
                 and (novo / "Pela-metade.swift").is_file())
        propria = tmp / "com-esteira-propria"
        (propria / "pulsos").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(propria)], env=AMBIENTE)
        (propria / "esteira").write_text("#!/bin/sh\n# a esteira que o produto construiu\nsh pulsos/todos.sh && git commit -qm entrou\n", encoding="utf-8")
        (propria / "pulsos" / "todos.sh").write_text("echo pulso antigo\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(propria), "add", "-A"], env=AMBIENTE)
        subprocess.run(["git", "-C", str(propria), "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "base"], env=AMBIENTE)
        feito = instalar(str(propria))
        aviso = situacao(propria)
        conferir("num produto com esteira própria, a do motor a troca, o pulso antigo fica, e o aviso de abertura diz ao ATLAS que os testes e pulsos antigos continuam no código",
                 feito.returncode == 0 and (propria / "esteira").read_text(encoding="utf-8") == da_esteira and (propria / "pulsos" / "todos.sh").is_file()
                 and (propria / ".delta-11/motor/esteira-propria-trocada.md").is_file() and "a esteira recusa tudo até os comandos serem escritos" in aviso
                 and "os testes e pulsos antigos dela continuam no código" in aviso)
        casa = tmp / "casa"
        (casa / ".claude").mkdir(parents=True)
        (casa / ".claude" / "settings.json").write_text('{"sandbox":{"excludedCommands":["docker *","sh *"],"filesystem":{"allowWrite":["~/fora"]},'
                                                        '"enableWeakerNetworkIsolation":true}}', encoding="utf-8")
        pessoal = tmp / "com-pessoal"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(pessoal)], capture_output=True, text=True, env={**AMBIENTE, "DELTA11_PULSO_CONFIGURACAO_PESSOAL": str(casa / ".claude" / "settings.json")}, encoding="utf-8")
        l4 = json.loads((pessoal / ".claude" / "settings.local.json").read_text(encoding="utf-8")) if feito.returncode == 0 else {}
        conferir("desfaz na pasta os afrouxamentos da configuração pessoal, sem barrar a esteira",
                 "Bash(docker *)" in l4.get("permissions", {}).get("deny", []) and "Bash(sh *)" not in l4.get("permissions", {}).get("deny", [])
                 and (Path.home() / "fora").as_posix() in l4.get("sandbox", {}).get("filesystem", {}).get("denyWrite", [])
                 and l4.get("sandbox", {}).get("enableWeakerNetworkIsolation") is False and "sh *" in feito.stdout + feito.stderr)
        # O programa dito por extenso; e uma pasta instalada antes do tradutor (sem o programa na VERSAO nem nos comandos), atualizada.
        dito = tmp / "com-programa-dito"
        feito = instalar("--motor", PROGRAMA, str(dito))
        comandos_de = lambda pasta: [texto_do_gancho(h) for grupos in json.loads((pasta / ".claude/settings.json").read_text(encoding="utf-8")).get("hooks", {}).values()
                                     for g in grupos for h in g["hooks"] if "/.claude/hooks/delta-11/" in texto_do_gancho(h)]
        conferir("instala com --motor claude-code dito por extenso", feito.returncode == 0 and f"programa de agentes: {PROGRAMA}" in feito.stdout
                 and json.loads((dito / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("motor") == PROGRAMA
                 and all(c.endswith(".py " + PROGRAMA) for c in comandos_de(dito)))
        versao = json.loads((dito / ".delta-11/motor/VERSAO").read_text(encoding="utf-8"))
        versao.pop("motor")
        (dito / ".delta-11/motor/VERSAO").write_text(json.dumps(versao, indent=1) + "\n", encoding="utf-8")
        configuracao = (dito / ".claude/settings.json").read_text(encoding="utf-8")
        (dito / ".claude/settings.json").write_text(configuracao.replace(".py " + PROGRAMA + '"', '.py"'), encoding="utf-8")
        sem_programa = not any(c.endswith(PROGRAMA) for c in comandos_de(dito))  # como era antes do tradutor
        aviso_sem_programa = subprocess.run([sys.executable, "-B", str(dito / ".claude/hooks/delta-11/situacao.py")], input="{}", capture_output=True,
                                            text=True, env={**AMBIENTE, "CLAUDE_PROJECT_DIR": str(dito)}, encoding="utf-8").stdout
        feito = instalar("--atualizar", str(dito))
        so_no_mac("uma pasta instalada antes do tradutor (sem o programa nos comandos): o aviso de abertura diz que a trava barra tudo; "
                 "a atualização põe o claude-code na VERSAO e nos comandos",
                 sem_programa and "a trava barra tudo" in aviso_sem_programa and feito.returncode == 0
                 and json.loads((dito / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("motor") == PROGRAMA
                 and all(c.endswith(".py " + PROGRAMA) for c in comandos_de(dito)))
        # Etapa 3W — o instalador no Windows: o que é função pura roda aqui (a instalação de verdade, no fluxo `pulsos-windows` e no teste final)
        lista_antiga = "Read, Grep, Glob, Write, Edit, Bash, SendMessage, Agent(arquiteto, cronos), mcp__claude-in-chrome__*"
        reescrito = instalador.agente_para_o_windows(f"---\nname: front\ntools: {lista_antiga}\nmodel: sonnet\n---\ncorpo com Bash no texto\n")
        sem_terminal = instalador.agente_para_o_windows("---\ntools: Read, Write, Agent(a, b)\nmodel: sonnet\n---\n")
        conferir("(3W) os agentes do Claude Code no Windows: `Bash` e `PowerShell` saem da lista, `mcp__delta11__*` entra só em quem tinha terminal, o resto fica",
                 "tools: Read, Grep, Glob, Write, Edit, SendMessage, Agent(arquiteto, cronos), mcp__claude-in-chrome__*, mcp__delta11__*" in reescrito
                 and "corpo com Bash no texto" in reescrito and "model: sonnet" in reescrito and "tools: Read, Write, Agent(a, b)\n" in sem_terminal
                 and instalador.agente_para_o_windows(reescrito) == reescrito)
        entrada = {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": 'python3 -B "$CLAUDE_PROJECT_DIR"/.claude/hooks/delta-11/trava.py claude-code', "onFailure": "block"}]}]}
        saida = instalador.ganchos_para_o_windows(entrada, Path("C:/Meus Produtos/loja"), "C:\\Python312\\python.exe")
        gancho_novo = saida["PreToolUse"][0]["hooks"][0]
        conferir("(Junção) o vigia do Claude Code no Windows vai em forma de argumentos (`command` = o Python, `args` = o vigia e o programa dito; sem shell, o caminho com espaço passa inteiro), sem `$CLAUDE_PROJECT_DIR` nem `python3`; a entrada não muda",
                 gancho_novo["command"] == "C:\\Python312\\python.exe" and gancho_novo["args"] == ["-B", "C:\\Meus Produtos\\loja\\.claude\\hooks\\delta-11\\trava.py", "claude-code"]
                 and "$CLAUDE_PROJECT_DIR" in entrada["PreToolUse"][0]["hooks"][0]["command"] and "args" not in entrada["PreToolUse"][0]["hooks"][0])
        conferir("(3W) a versão do Node e do Claude Code se lê do texto que eles dão (22.12 é o mínimo; 2.1.310, do Claude Code)",
                 instalador.versao_do_texto("v22.11.0") < instalador.NODE_MINIMO_DO_CERCADO <= instalador.versao_do_texto("v22.12.0")
                 and instalador.versao_do_texto("2.1.309 (Claude Code)") < instalador.CLAUDE_CODE_MINIMO_NO_WINDOWS <= instalador.versao_do_texto("2.1.310 (Claude Code)")
                 and instalador.versao_do_texto("sem número") == ())
        usuarios = tmp / "Users"
        for quem, tem in (("dono", True), ("outra-pessoa", True), ("visita", False), ("Public", True)):
            (usuarios / quem / "AppData" / "Roaming" / "npm" / "node_modules" / "@anthropic-ai").mkdir(parents=True)
            if tem:
                (usuarios / quem / "AppData" / "Roaming" / "npm" / "node_modules" / "@anthropic-ai" / "sandbox-runtime").mkdir()
        conferir("(3W) o `#834`: o instalador acha outro usuário do computador que também tem o cercado (e não conta o dono, nem a conta pública, nem quem não o tem)",
                 instalador.outros_usuarios_com_o_cercado(usuarios, "dono") == ["outra-pessoa"] and instalador.outros_usuarios_com_o_cercado(tmp / "nao-existe", "dono") == [])
        lista_de_proibidos = ["C:\\Users\\dono\\.ssh", "C:\\Users\\dono\\NTUSER.DAT*", "C:\\Users\\dono\\produto\\.delta-11\\cofre", "D:\\fora\\segredo"]
        filtrada = gavetas["windows"].sem_o_que_nao_existe_na_casa(lista_de_proibidos, Path("C:/Users/dono"), {}, manter_dentro=Path("C:/Users/dono/produto"))
        conferir("(3W) o `srt-win` cria um arquivo vazio em cada lugar proibido que não existe: o que não existe na casa do dono sai da lista (sem coringa e fora do produto), o resto fica",
                 filtrada == ["C:\\Users\\dono\\NTUSER.DAT*", "C:\\Users\\dono\\produto\\.delta-11\\cofre", "D:\\fora\\segredo"])
        # Etapa 3W — Windows direto: o que da gaveta do Windows roda também no Mac (listas, comandos, textos), provado sem um Windows.
        # O que chama o Windows de verdade roda no fluxo `pulsos-windows` do GitHub (ferramentas/provar-cercado-windows.py).
        win = gavetas["windows"]
        mapa_win = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
        if platform.system() != "Windows":
            conferir("(3W) fora do Windows, o que chama o sistema recusa com `só roda no Windows`: processo, credencial e trava de arquivo",
                     all("só roda no Windows" in recusa_de(win, f, *a) for f, a in (("processo_existe", (1,)), ("nome_do_processo", (1,)), ("ancestral_chamado", ("claude",)),
                                                                                   ("inicio_do_processo", (1,)), ("ler_credencial", ("x",)), ("travar_arquivo", (None,)))))
        casa_de_mentira = Path("C:/Users/dono")
        proibidos_de_ler = [x.lower() for x in win.leitura_proibida(mapa_win, Path("C:/produto"), casa_de_mentira, {"APPDATA": "C:/Users/dono/AppData/Roaming", "LOCALAPPDATA": "C:/Users/dono/AppData/Local"})]
        plano_item_a_item = ["C:/Users/dono/.ssh", "C:/Users/dono/.aws", "C:/Users/dono/.azure", "C:/Users/dono/.config/gh", "C:/Users/dono/.docker", "C:/Users/dono/.npmrc",
                             "C:/Users/dono/.netrc", "C:/Users/dono/.gnupg", "C:/Users/dono/.claude", "C:/Users/dono/.codex", "C:/Users/dono/.kimi-code", "C:/Users/dono/.delta-11",
                             "C:/Users/dono/.secretctl", "C:/produto/.delta-11/cofre", "C:/produto/.delta-11/teste-guardado", "C:/produto/.delta-11/leitor",
                             "C:/Users/dono/AppData/Local/Google/Chrome/User Data", "C:/Users/dono/AppData/Local/Microsoft/Edge/User Data", "C:/Users/dono/AppData/Roaming/Mozilla",
                             "C:/Users/dono/AppData/Local/BraveSoftware", "C:/Users/dono/AppData/Roaming/Microsoft/Credentials", "C:/Users/dono/AppData/Roaming/Microsoft/Protect",
                             "C:/Users/dono/AppData/Roaming/Microsoft/Vault", "C:/Users/dono/AppData/Local/Microsoft/Credentials", "C:/Users/dono/AppData/Local/Microsoft/Vault",
                             "C:/Users/dono/AppData/Roaming/Microsoft/Crypto", "C:/Users/dono/AppData/Roaming/Microsoft/SystemCertificates", "C:/Users/dono/NTUSER.DAT*"]
        faltam = [x for x in plano_item_a_item if win.como_windows(x).lower() not in proibidos_de_ler]
        conferir("(3W) a lista de proibidos para ler é completa, item por item: .ssh, .aws, .azure, gh, .docker, .npmrc, .netrc, .gnupg, .claude, .codex, .kimi-code, .delta-11, "
                 f"os navegadores, as lojas de senhas do Windows e o cofre{' (faltam: ' + str(faltam) + ')' if faltam else ''}", not faltam)
        produto_win = Path("C:/produto")
        protegidos = win.gravacao_proibida(mapa_win, produto_win)
        nomes_protegidos = {win.como_windows(p).lower() for p in protegidos}
        conferir("(3W) o que o terminal não grava no Windows: .git, .claude, .delta-11 e as portas dos programas (.codex, .kimi-code, .kilo, AGENTS.md, delta11-kimi)",
                 all(win.como_windows(produto_win / n).lower() in nomes_protegidos for n in (".git", ".claude", ".delta-11", ".codex", ".kimi-code", ".kilo", "AGENTS.md", "delta11-kimi", "CLAUDE.md")))
        alvo_do_meio = [produto_win / ".git", produto_win / "pacote" / "interno" / ".claude"]
        conferir("(3W) as pastas do meio do caminho até cada proteção: `pacote` e `pacote\\interno`, sem a raiz e sem a própria proteção",
                 {m.name for m in win.pastas_do_meio(produto_win, alvo_do_meio)} == {"pacote", "interno"} and win.pastas_do_meio(produto_win, [produto_win / ".git"]) == [])
        ausente = lambda caminho: Path(caminho).name != "ausente"
        comandos = win.comandos_da_tranca(produto_win, alvo_do_meio + [produto_win / "ausente"], existe=ausente)
        textos = [" ".join(c) for c in comandos]
        conferir("(3W) a tranca do #840 (camada 1): proibição explícita de apagar e renomear para a conta do cercado SÓ nas proteções (a raiz e as pastas do meio não levam: "
                 "a rodada 5 mediu que travariam as pastas filhas e o `npm install`); o que não existe fica de fora",
                 all(c[0] == "icacls" and c[2] == "/deny" for c in comandos) and len(comandos) == 2
                 and any(t.endswith(".git /deny srt-sandbox:(OI)(CI)(D,DC)") for t in textos) and any(t.endswith(".claude /deny srt-sandbox:(OI)(CI)(D,DC)") for t in textos)
                 and not any(t.endswith("pacote /deny srt-sandbox:(D)") or t.endswith("produto /deny srt-sandbox:(D)") for t in textos) and not any("ausente" in t for t in textos))
        antigos = [" ".join(c) for c in win.comandos_da_tranca(produto_win, alvo_do_meio, existe=ausente, com_pastas_de_cima=True)]
        conferir("(3W) a forma antiga da tranca (com a raiz e o meio) continua disponível só para a prova comparar",
                 any(t.endswith("pacote /deny srt-sandbox:(D)") for t in antigos) and any(t.endswith("interno /deny srt-sandbox:(D)") for t in antigos) and any(t.endswith("produto /deny srt-sandbox:(D)") for t in antigos))
        a_segurar = win.pastas_a_segurar([produto_win / ".git", produto_win / "CLAUDE.md", produto_win / "pacote" / "interno" / ".claude", produto_win / "ausente"],
                                         existe=ausente, e_pasta=lambda caminho: Path(caminho).suffix == "" and Path(caminho).name != "CLAUDE.md")
        conferir("(3W) as alças abertas (a tranca sem permissão): só as proteções que existem e são PASTAS (não o arquivo, não o que falta)",
                 {win.como_windows(p).lower() for p in a_segurar} == {win.como_windows(produto_win / ".git").lower(), win.como_windows(produto_win / "pacote" / "interno" / ".claude").lower()}
                 and win.soltar_pastas() == 0)
        configuracao_win = win.configuracao_do_cercado(mapa_win, produto_win, produto_win / win.PASTA_TEMPORARIA, dominios=["registry.npmjs.org"], casa=casa_de_mentira)
        escrita = [x.lower() for x in configuracao_win["filesystem"]["allowWrite"]]
        conferir("(3W) o cercado do Windows grava na pasta e no temporário, não grava em .git/.delta-11/.claude e nas portas, e só fala com os domínios dados",
                 win.como_windows(produto_win).lower() in escrita and win.como_windows(produto_win / win.PASTA_TEMPORARIA).lower() in escrita
                 and all(win.como_windows(produto_win / n).lower() in [x.lower() for x in configuracao_win["filesystem"]["denyWrite"]] for n in (".git", ".delta-11", ".claude", ".codex", ".kimi-code"))
                 and configuracao_win["network"]["allowedDomains"] == ["registry.npmjs.org"] and "windows" not in configuracao_win)
        conferir("(3W) a escolha do cercado: o `mxc` se houver; senão o `srt-win`; senão pedir a autorização do dono (a provar no teste final: o MXC não roda no GitHub)",
                 win.escolher_cercado(True, True) == "mxc" and win.escolher_cercado(False, True) == "srt-win" and win.escolher_cercado(False, False) == "pedir-autorizacao"
                 and win.configuracao_do_cercado(mapa_win, produto_win, produto_win / "t", dominios=[], casa=casa_de_mentira, cercado="mxc")["windows"] == {"backend": "mxc"})
        alternativos = {"src/a.txt:fluxo": True, "a.txt::$DATA": True, "\\\\?\\C:\\x\\.git": True, "\\\\.\\pipe\\canal": True, "C:\\Progra~1\\x": True, "arquivo.": True, "arquivo ": True,
                        "\\??\\C:\\x": True, "src/a.txt": False, "C:\\Users\\dono\\a.txt": False, "../outra/pasta": False, "a~b.txt": False, "arquivo.tar.gz": False, ".git/config": False}
        errados = [c for c, deve in alternativos.items() if bool(win.nome_alternativo(c)) != deve]
        conferir(f"(3W) os nomes alternativos do Windows são reconhecidos (`:stream`, `\\\\?\\`, o curto 8.3 com `~1`, o ponto no fim, `\\\\.\\pipe\\`) e um caminho comum não{' (erram: ' + str(errados) + ')' if errados else ''}", not errados)
        import base64
        comando_ps = win.comando_do_powershell("Write-Output 'ação'", Path("C:/produto/.temporario-do-delta-11"), trocar_o_temp=True)
        codificado = comando_ps.rsplit(" ", 1)[-1].rstrip('"')
        roteiro_de_volta = base64.b64decode(codificado).decode("utf-16-le")
        conferir("(3W) o PowerShell recebe o roteiro em base64 (sem aspas para errar), com o temporário e os caches apontados para a pasta liberada do produto",
                 "-EncodedCommand" in comando_ps and "Write-Output 'ação'" in roteiro_de_volta and "$env:TEMP='C:\\produto\\.temporario-do-delta-11'" in roteiro_de_volta
                 and "npm_config_cache" in roteiro_de_volta and "PIP_CACHE_DIR" in roteiro_de_volta)
        sem_trocar = base64.b64decode(win.comando_do_powershell("x", Path("C:/produto/.t")).rsplit(" ", 1)[-1].rstrip('"')).decode("utf-16-le")
        conferir("(3W) com o `srt-win` o `TEMP` fica o de fábrica do cercado (o `#803`: o `mkdtemp` do Python travou com o `TEMP` na pasta do produto), e os caches vão para a pasta liberada",
                 "$env:TEMP" not in sem_trocar and "npm_config_cache='C:\\produto\\.t\\npm-cache'" in sem_trocar)
        conferir("(3W) o PowerShell do cercado sai em texto puro e sem barra de progresso (na rodada 4 o terminal vinha com XML de progresso no meio da resposta)",
                 "-OutputFormat Text" in comando_ps and "$ProgressPreference='SilentlyContinue'" in sem_trocar)
        # as portas do Kilo e do Kimi no Windows: o `command` é UM programa (não uma linha de shell), então o caminho do Python com espaço vai SEM aspas
        import types
        com_espaco = '"C:\\Program Files\\Python312\\python.exe"'
        gaveta_de_mentira = types.SimpleNamespace(comando_do_python=lambda: com_espaco)
        with mock.patch.object(instalador, "sistemas_do_motor", return_value=gaveta_de_mentira), mock.patch.object(instalador, "casa_do_kimi", return_value=tmp / "casa-kimi-windows"):
            produto_kilo = tmp / "produto-kilo-windows"
            produto_kilo.mkdir()
            instalador.instalar_a_porta_do_kilo(produto_kilo, "claude")
            produto_kimi = tmp / "produto-kimi-windows"
            produto_kimi.mkdir()
            (tmp / "casa-kimi-windows").mkdir()
            instalador.instalar_a_porta_do_kimi(produto_kimi, "")
        # Junção do Windows: o Codex (hooks.json com `commandWindows`, config.toml com o Python escrito como texto do TOML) e o `config.toml` do Kimi com o vigia
        produto_codex_win = tmp / "produto-codex-windows"
        produto_codex_win.mkdir()
        with mock.patch.object(instalador, "sistemas_do_motor", return_value=gaveta_de_mentira), mock.patch.object(instalador, "e_windows", return_value=True):
            instalador.instalar_a_configuracao_do_codex(produto_codex_win)
        hooks_win = json.loads((produto_codex_win / ".codex" / "hooks.json").read_text(encoding="utf-8"))
        manipuladores = [h for grupos in hooks_win["hooks"].values() for g in grupos for h in g["hooks"]]
        config_win = tomllib.loads((produto_codex_win / ".codex" / "config.toml").read_text(encoding="utf-8"))
        conferir("(Junção) o Codex no Windows: cada vigia leva `commandWindows` (o Python inteiro e o vigia em barras invertidas, o programa `codex` no fim) e o `command` com barras normais continua; o servidor do `config.toml` usa o Python com espaço como texto válido do TOML",
                 len(manipuladores) >= 8 and all(h["commandWindows"].startswith(com_espaco + " -B ") and h["commandWindows"].endswith(" codex") and "\\.claude\\hooks\\delta-11\\" in h["commandWindows"]
                                                 and "/.claude/hooks/delta-11/" in h["command"] for h in manipuladores)
                 and config_win["mcp_servers"]["delta11"]["command"] == "C:\\Program Files\\Python312\\python.exe")
        produto_codex_mac = tmp / "produto-codex-sem-windows"
        produto_codex_mac.mkdir()
        with mock.patch.object(instalador, "sistemas_do_motor", return_value=types.SimpleNamespace(comando_do_python=lambda: "python3")), mock.patch.object(instalador, "e_windows", return_value=False):
            instalador.instalar_a_configuracao_do_codex(produto_codex_mac)
        conferir("(Junção) fora do Windows o hooks.json do Codex não ganha `commandWindows` e o `command` do servidor continua `python3`",
                 "commandWindows" not in (produto_codex_mac / ".codex" / "hooks.json").read_text(encoding="utf-8")
                 and tomllib.loads((produto_codex_mac / ".codex" / "config.toml").read_text(encoding="utf-8"))["mcp_servers"]["delta11"]["command"] == "python3")
        with mock.patch.object(instalador, "sistemas_do_motor", return_value=gaveta_de_mentira), mock.patch.object(instalador, "casa_do_kimi", return_value=tmp / "casa-kimi-windows"):
            config_kimi_win = tomllib.loads(instalador.conferir_a_casa_do_kimi())
        conferir("(Junção) o `config.toml` do Kimi no Windows: o comando de cada vigia é o Python com espaço entre aspas (o Node roda o gancho pelo `cmd`), `-I -B` e o `vigia.py` da casa do Delta-11, e o TOML se lê de volta",
                 len(config_kimi_win["hooks"]) == 3 and all(h["command"].startswith(com_espaco + " -I -B \"") and h["command"].split(" ")[-1] in ("antes", "abertura", "prompt") for h in config_kimi_win["hooks"]))
        comandos_kilo = [m["command"][0] for m in json.loads((produto_kilo / ".kilo" / "kilo.jsonc").read_text(encoding="utf-8").split("\n", 1)[1])["mcp"].values()]
        comandos_kimi = [m["command"] for m in json.loads((produto_kimi / ".kimi-code" / "mcp.json").read_text(encoding="utf-8"))["mcpServers"].values()]
        plugin_kilo = (produto_kilo / ".kilo" / "plugins" / "delta11-trava.js").read_text(encoding="utf-8")
        conferir("(3W) o Python com espaço no caminho vai sem aspas no `kilo.jsonc`, no plugin do Kilo e no `mcp.json` do Kimi (o `command` é um programa, não uma linha de shell)",
                 comandos_kilo and all(c == "C:\\Program Files\\Python312\\python.exe" for c in comandos_kilo)
                 and comandos_kimi and all(c == "C:\\Program Files\\Python312\\python.exe" for c in comandos_kimi)
                 and "C:\\\\Program Files\\\\Python312\\\\python.exe" in plugin_kilo)
        vigia = win.comando_do_vigia("claude-code", "trava.py", Path("C:/Meus Produtos/loja"), python="C:\\Python312\\python.exe")
        conferir("(3W) o comando de cada vigia leva o caminho completo do Python e da pasta (sem `$CLAUDE_PROJECT_DIR` nem `python3`), e o programa dito no fim; o do Codex vale para o `commandWindows`",
                 vigia == 'C:\\Python312\\python.exe -B "C:\\Meus Produtos\\loja\\.claude\\hooks\\delta-11\\trava.py" claude-code' and "python3" not in vigia and "$" not in vigia
                 and win.comando_do_codex_no_windows("trava.py", "C:/p", "py").endswith(" codex"))
        cmd_kimi = (MOTOR / "porta-de-entrada" / "kimi" / "delta11-kimi.cmd").read_bytes().decode("utf-8")
        cmd_kilo = (MOTOR / "porta-de-entrada" / "kilo" / "delta11-kilo.cmd").read_bytes().decode("utf-8")
        conferir("(Junção) os dois atalhos reais do Windows (`delta11-kimi.cmd`, `delta11-kilo.cmd`): fim de linha CRLF, recusam pasta sem `.delta-11\\motor\\VERSAO`, conferem a versão mínima, e abrem o programa como o ATLAS com `cd /d` na pasta e `%*` no fim",
                 all("\r\n" in c and "\n" not in c.replace("\r\n", "") and "VERSAO_MINIMA_1" in c and "cd /d \"%RAIZ%\"" in c and "motor\\VERSAO" in c for c in (cmd_kimi, cmd_kilo))
                 and "kimi --agent atlas %*" in cmd_kimi and 'set "KIMI_CODE_HOME=%USERPROFILE%\\.delta-11\\kimi"' in cmd_kimi
                 and "kilo --agent atlas %*" in cmd_kilo and 'set "KILO_DISABLE_CLAUDE_CODE=true"' in cmd_kilo and 'set "KILO_EXPERIMENTAL_BACKGROUND_SUBAGENTS=true"' in cmd_kilo)
        conferir("(3W) a chave de uma IA mora no Gerenciador de Credenciais sob o mesmo nome do Chaveiro do Mac (`delta-11-<entrada>`)", win.alvo_da_chave_da_ia("API_MINIMAX") == "delta-11-API_MINIMAX")
        conferir("(3W) o Python no Windows é o caminho completo de quem instalou (nunca `python3`, que lá abre a loja da Microsoft)", win.comando_do_python().strip('"') == sys.executable and win.comando_do_python() != "python3")
        # Etapa 2 — Kimi Code: a porta do Kimi no instalador (páginas, mcp.json, atalhos, a casa do Delta-11 e a junção do config.toml).
        kimi_casa = Path(CASA_DE_MENTIRA) / ".delta-11" / "kimi"
        kimi_real_antes = ((Path.home() / ".delta-11" / "kimi" / "vigia.py").stat().st_mtime if (Path.home() / ".delta-11" / "kimi" / "vigia.py").is_file() else None)
        porta_do_kimi = MOTOR / "porta-de-entrada" / "kimi"
        conferir("uma instalação nova, sem --portas, leva todas as portas prontas: claude-code, codex, kimi, kilo e minimax", versao_antes.get("portas") == ["claude-code", "codex", "kimi", "kilo", "minimax"])
        paginas_do_kimi = sorted(p.name for p in (porta_do_kimi / "agents").glob("*.md"))
        conferir("a porta do Kimi põe no produto as 16 páginas dos papéis, iguais às do motor, e só elas",
                 len(paginas_do_kimi) == 16 and sorted(p.name for p in (novo / ".kimi-code" / "agents").glob("*.md")) == paginas_do_kimi
                 and all((novo / ".kimi-code" / "agents" / n).read_bytes() == (porta_do_kimi / "agents" / n).read_bytes() for n in paginas_do_kimi))
        mcp_instalado = json.loads((novo / ".kimi-code" / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        conferir("o mcp.json do produto tem os 16 servidores, com o python deste sistema e o papel fixo na linha de comando",
                 len(mcp_instalado) == 16 and all(s["command"] == PY and s["args"][-2:] == ["--papel", nome.removeprefix("delta11-")] for nome, s in mcp_instalado.items()))
        conferir("os dois atalhos estão na raiz do produto (o sh executável, o .cmd com CRLF), iguais aos do motor, e no commit da instalação",
                 all((novo / a_).read_bytes() == (porta_do_kimi / a_).read_bytes() for a_ in ("delta11-kimi", "delta11-kimi.cmd")) and os.access(novo / "delta11-kimi", os.X_OK)
                 and b"\r\n" in (novo / "delta11-kimi.cmd").read_bytes()
                 and all(subprocess.run(["git", "-C", str(novo), "ls-files", "--error-unmatch", a_], capture_output=True, env=AMBIENTE).returncode == 0
                         for a_ in ("delta11-kimi", "delta11-kimi.cmd", ".kimi-code/mcp.json", ".kimi-code/agents/atlas.md")))
        config_gerado = tomllib.loads((kimi_casa / "config.toml").read_text(encoding="utf-8")) if (kimi_casa / "config.toml").is_file() else {}
        conferir("a casa do Delta-11 para o Kimi (a de mentira) ganhou o vigia e um config.toml válido, com os três vigias apontando para ele",
                 (kimi_casa / "vigia.py").read_bytes() == (porta_do_kimi / "vigia.py").read_bytes() and len(config_gerado.get("hooks", [])) == 3
                 and all(str(kimi_casa / "vigia.py").replace("\\", "/") in h["command"].replace("\\", "/") and h["command"].replace('"', "").startswith(PY + " -I -B ") for h in config_gerado.get("hooks", [])))
        conferir("a instalação avisa do login do Kimi na casa nova e de que o Kimi solto abre sem trava",
                 "kimi login" in saida_da_primeira_instalacao and "sem trava" in saida_da_primeira_instalacao)
        conferir("a casa de verdade do dono (~/.delta-11/kimi) não foi tocada pelo pulso",
                 ((Path.home() / ".delta-11" / "kimi" / "vigia.py").stat().st_mtime if (Path.home() / ".delta-11" / "kimi" / "vigia.py").is_file() else None) == kimi_real_antes)
        # Só uma porta: sem a do Kimi, nada do Kimi no produto.
        so_claude = tmp / "produto-so-com-a-porta-do-claude"
        feito = instalar("--portas", "claude-code", str(so_claude))
        conferir("--portas claude-code: o produto não ganha nada do Kimi (nem pasta, nem atalho)",
                 feito.returncode == 0 and json.loads((so_claude / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["claude-code"]
                 and not (so_claude / ".kimi-code").exists() and not (so_claude / "delta11-kimi").exists() and not (so_claude / "delta11-kimi.cmd").exists())
        feito = instalar("--atualizar", str(so_claude))
        conferir("a atualização de um produto sem a porta do Kimi não a põe sozinha", feito.returncode == 0 and not (so_claude / ".kimi-code").exists())
        feito = instalar("--atualizar", "--portas", "claude-code,kimi", str(so_claude))
        conferir("--atualizar --portas claude-code,kimi acrescenta a porta do Kimi a um produto que não a tinha",
                 feito.returncode == 0 and json.loads((so_claude / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["claude-code", "kimi"]
                 and (so_claude / ".kimi-code" / "agents" / "atlas.md").is_file() and (so_claude / "delta11-kimi").is_file())
        feito = instalar("--portas", "kimi", str(tmp / "produto-so-com-a-porta-do-kimi"))
        conferir("--portas kimi sozinha instala (os ganchos do produto são do Claude Code; o Kimi entra pela porta)",
                 feito.returncode == 0 and json.loads((tmp / "produto-so-com-a-porta-do-kimi/.delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["kimi"])
        recusado = instalar("--motor", "kimi", str(tmp / "produto-com-kimi-como-motor"))
        conferir("--motor kimi é recusado (o Kimi é porta, não o programa dos ganchos do produto), sem criar a pasta",
                 recusado.returncode != 0 and "porta" in recusado.stdout + recusado.stderr and not (tmp / "produto-com-kimi-como-motor").exists())
        # A atualização: o mesmo config.toml (a junção não duplica), as páginas velhas saem, os servidores do dono ficam, o login não é tocado.
        config_antes = (kimi_casa / "config.toml").read_bytes()
        (kimi_casa / "credenciais-de-mentira.json").write_text('{"conteudo": "de mentira"}', encoding="utf-8")  # o lugar do login do Kimi: a instalação não o pode tocar
        (novo / ".kimi-code" / "agents" / "papel-que-o-motor-nao-tem-mais.md").write_text("---\nname: velho\n---\n", encoding="utf-8")
        mcp_do_dono = json.loads((novo / ".kimi-code" / "mcp.json").read_text(encoding="utf-8"))
        mcp_do_dono["mcpServers"]["servidor-do-dono"] = {"command": "outro", "args": []}
        (novo / ".kimi-code" / "mcp.json").write_text(json.dumps(mcp_do_dono), encoding="utf-8")
        feito = instalar("--atualizar", str(novo))
        conferir("a atualização mantém as três portas e deixa o config.toml da casa igual, byte a byte (a junção não duplica o bloco)",
                 feito.returncode == 0 and json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["claude-code", "codex", "kimi", "kilo", "minimax"] and (kimi_casa / "config.toml").read_bytes() == config_antes)
        conferir("a atualização tira a página de um papel que o motor não tem mais, e mantém o servidor que o dono pôs no mcp.json",
                 not (novo / ".kimi-code" / "agents" / "papel-que-o-motor-nao-tem-mais.md").exists()
                 and "servidor-do-dono" in json.loads((novo / ".kimi-code" / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]
                 and len(json.loads((novo / ".kimi-code" / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]) == 17)
        conferir("a instalação e a atualização não tocam no que há na casa do Kimi além do vigia e do config.toml (o login mora ali)",
                 (kimi_casa / "credenciais-de-mentira.json").read_text(encoding="utf-8") == '{"conteudo": "de mentira"}' and sorted(p.name for p in kimi_casa.iterdir()) == ["config.toml", "credenciais-de-mentira.json", "vigia.py"])
        # A junção com o config.toml do dono, pelo instalador.
        do_dono = 'default_model = "kimi-k2"\n\n[tools]\n# o que eu já desligava\ndisabled = ["WebSearch"]\n\n[theme]\nname = "escuro"\n'
        (kimi_casa / "config.toml").write_text(do_dono, encoding="utf-8")
        feito = instalar(str(tmp / "produto-com-config-do-dono-no-kimi"))
        junto = tomllib.loads((kimi_casa / "config.toml").read_text(encoding="utf-8")) if (kimi_casa / "config.toml").is_file() else {}
        conferir("com um config.toml do dono na casa do Kimi: a instalação junta, e o que era dele fica (modelo, tema, a ferramenta que ele desligava, o comentário)",
                 feito.returncode == 0 and junto.get("default_model") == "kimi-k2" and junto.get("theme") == {"name": "escuro"} and "WebSearch" in junto["tools"]["disabled"]
                 and "Bash" in junto["tools"]["disabled"] and len(junto["hooks"]) == 3 and "# o que eu já desligava" in (kimi_casa / "config.toml").read_text(encoding="utf-8"))
        (kimi_casa / "config.toml").write_text("isto não é = = toml [\n", encoding="utf-8")
        recusado = instalar(str(tmp / "produto-com-config-quebrado-no-kimi"))
        conferir("com um config.toml quebrado na casa do Kimi: a instalação recusa antes de mexer em qualquer coisa, e o arquivo continua como estava",
                 recusado.returncode != 0 and "config.toml" in recusado.stdout + recusado.stderr and not (tmp / "produto-com-config-quebrado-no-kimi").exists()
                 and (kimi_casa / "config.toml").read_text(encoding="utf-8") == "isto não é = = toml [\n")
        (kimi_casa / "config.toml").write_bytes(config_antes)
        # Etapa 1 — Codex: a porta, a configuração dele, a versão mínima, os vigias de fora e a impressão digital.
        versao_do_produto = json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8"))
        id_novo = versao_do_produto["id"]
        modelos_do_codex = sorted((novo / ".codex" / "agents").glob("*.toml"))
        hooks_do_codex = json.loads((novo / ".codex/hooks.json").read_text(encoding="utf-8")) if (novo / ".codex/hooks.json").is_file() else {}
        config_do_codex = tomllib.loads((novo / ".codex/config.toml").read_text(encoding="utf-8")) if (novo / ".codex/config.toml").is_file() else {}
        comandos_do_codex = [h["command"] for grupos in hooks_do_codex.get("hooks", {}).values() for g in grupos for h in g["hooks"]]
        conferir("a porta do Codex: .codex/ tem hooks.json, config.toml e os 16 agentes, sem marca de modelo esquecida",
                 len(modelos_do_codex) == 16 and bool(hooks_do_codex) and bool(config_do_codex)
                 and not any("{{" in (novo / ".codex" / a).read_text(encoding="utf-8") for a in ["hooks.json", "config.toml", *(f"agents/{m.name}" for m in modelos_do_codex)]))
        conferir("o hooks.json do Codex chama os vigias do produto pelo caminho dele, com o programa codex no fim, e tem os cinco eventos",
                 set(hooks_do_codex.get("hooks", {})) == {"PreToolUse", "PostToolUse", "SessionStart", "SubagentStart", "SubagentStop"}
                 and all(c.endswith(" codex") and (novo / ".claude/hooks/delta-11").as_posix() in c for c in comandos_do_codex) and len(comandos_do_codex) == 8)
        servidor_do_codex = config_do_codex.get("mcp_servers", {}).get("delta11", {})
        conferir("o config.toml do Codex liga o servidor do Delta-11 (com carimbo, aprovado), o terminal do Codex desligado, a V2 dos agentes e o ATLAS na conversa principal",
                 servidor_do_codex.get("cwd") == novo.as_posix() and servidor_do_codex.get("default_tools_approval_mode") == "approve"
                 and servidor_do_codex["args"][-1] == "--carimbo" and servidor_do_codex["args"][2] == (novo / ".claude/hooks/delta-11/servidor-mcp.py").as_posix()
                 and config_do_codex["features"] == {"multi_agent_v2": True, "shell_tool": False} and config_do_codex["agents"]["max_depth"] == 3
                 and "ATLAS" in config_do_codex["developer_instructions"] and "/hooks" in config_do_codex["developer_instructions"])
        conferir("cada agente do Codex tem name, description, a página, o esforço e o terminal do Codex desligado",
                 all((lambda d: d["name"] == m.stem and d["description"] and d["developer_instructions"] and d["features"] == {"shell_tool": False} and d["model_reasoning_effort"] in ("high", "medium"))
                     (tomllib.loads(m.read_text(encoding="utf-8"))) for m in modelos_do_codex))
        conferir(".codex/ fica fora do git (tem o caminho desta pasta)", subprocess.run(["git", "-C", str(novo), "check-ignore", "-q", ".codex/config.toml"], env=AMBIENTE).returncode == 0
                 and subprocess.run(["git", "-C", str(novo), "ls-files", ".codex"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8").stdout.strip() == "")
        foto_do_novo = Path(CASA_DE_MENTIRA) / ".delta-11" / "registro" / id_novo
        comparar_novo = subprocess.run([sys.executable, "-B", str(novo / ".claude/hooks/delta-11/impressao_digital.py"), "--comparar", str(novo)], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8")
        conferir("a instalação grava a impressão digital fora da pasta (na casa, permissão 600), e a comparação logo depois diz que nada mudou",
                 foto_do_novo.is_file() and (no_windows or stat.S_IMODE(foto_do_novo.stat().st_mode) == 0o600) and comparar_novo.returncode == 0 and "Nada mudou" in comparar_novo.stdout and not (Path.home() / ".delta-11" / "registro" / id_novo).exists())
        conferir("a instalação diz os dois passos únicos do Codex (confiar na pasta, aprovar em /hooks)", "confia nela" in saida_da_primeira_instalacao and "/hooks" in saida_da_primeira_instalacao)
        # A versão do Codex: o instalador só roda `codex --version`.
        bin_do_pulso = tmp / "bin-do-codex"
        bin_do_pulso.mkdir()

        def codex_de_mentira(versao: str) -> dict:
            if no_windows:
                (bin_do_pulso / "codex.cmd").write_bytes(f"@echo codex-cli {versao}\r\n".encode("utf-8"))
            else:
                (bin_do_pulso / "codex").write_text(f'#!/bin/sh\necho "codex-cli {versao}"\n', encoding="utf-8")
                os.chmod(bin_do_pulso / "codex", 0o755)
            return {**AMBIENTE, "PATH": f"{bin_do_pulso}{os.pathsep}{AMBIENTE.get('PATH', '')}"}
        velho = codex_de_mentira("0.162.1")
        pasta_velha = tmp / "produto-com-codex-velho"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(pasta_velha)], capture_output=True, text=True, env=velho, encoding="utf-8")
        conferir("a instalação padrão com um Codex mais velho que o 0.170.0 instala e avisa, com o comando de atualizar (que é do dono)",
                 feito.returncode == 0 and "0.162.1" in feito.stdout and "0.170.0" in feito.stdout and "npm install -g @openai/codex@latest" in feito.stdout and "do dono" in feito.stdout)
        pedida = tmp / "produto-com-porta-pedida-e-codex-velho"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,codex", str(pedida)], capture_output=True, text=True, env=velho, encoding="utf-8")
        conferir("com a porta do Codex pedida e um Codex mais velho: recusa, diz como atualizar, e não cria a pasta", feito.returncode != 0 and "0.162.1" in feito.stdout and not pedida.exists())
        certo = codex_de_mentira("0.170.0")
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,codex", str(pedida)], capture_output=True, text=True, env=certo, encoding="utf-8")
        conferir("com o Codex 0.170.0 e a porta pedida: instala sem aviso de versão", feito.returncode == 0 and "foi conferido na" not in feito.stdout)
        # Vigias de fora que casam tudo: só avisa.
        (Path(CASA_DE_MENTIRA) / ".codex").mkdir(exist_ok=True)
        (Path(CASA_DE_MENTIRA) / ".codex" / "hooks.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "true"}]}]}}), encoding="utf-8")
        (Path(CASA_DE_MENTIRA) / "etc-codex").mkdir(exist_ok=True)
        (Path(CASA_DE_MENTIRA) / "etc-codex" / "hooks.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "true"}]}]}}), encoding="utf-8")
        com_vigia_de_fora = tmp / "produto-com-vigia-de-fora"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(com_vigia_de_fora)], capture_output=True, text=True, env=certo, encoding="utf-8")
        conferir("um vigia global do usuário que casa com tudo: o instalador avisa (o de sistema que casa só com `Bash`, não)",
                 feito.returncode == 0 and (Path(CASA_DE_MENTIRA) / ".codex" / "hooks.json").as_posix() in feito.stdout and "etc-codex" not in feito.stdout and "updatedInput" in feito.stdout)
        (Path(CASA_DE_MENTIRA) / ".codex" / "hooks.json").unlink()
        (Path(CASA_DE_MENTIRA) / "etc-codex" / "hooks.json").unlink()
        # Junção com o que o dono já tinha em .codex/.
        do_dono = tmp / "produto-com-codex-do-dono"
        (do_dono / ".codex" / "agents").mkdir(parents=True)
        (do_dono / ".codex" / "config.toml").write_text('model = "do-dono"\n# um comentário do dono\n[features]\nfoo = true\nshell_tool = true\n[projects."/x"]\ntrust_level = "trusted"\n', encoding="utf-8")
        (do_dono / ".codex" / "hooks.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo do-dono"}]}]}}), encoding="utf-8")
        (do_dono / ".codex" / "agents" / "meu-revisor.toml").write_text('name = "meu-revisor"\ndescription = "x"\ndeveloper_instructions = "y"\n', encoding="utf-8")
        (do_dono / ".codex" / "agents" / "front.toml").write_text('name = "front"\ndescription = "MARCA-DO-DONO"\ndeveloper_instructions = "MARCA-DO-DONO"\n', encoding="utf-8")
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(do_dono)], capture_output=True, text=True, env=certo, encoding="utf-8")
        junto = tomllib.loads((do_dono / ".codex/config.toml").read_text(encoding="utf-8")) if (do_dono / ".codex/config.toml").is_file() else {}
        hooks_juntos = json.loads((do_dono / ".codex/hooks.json").read_text(encoding="utf-8")) if (do_dono / ".codex/hooks.json").is_file() else {}
        guardados = do_dono / ".delta-11/motor/instrucoes-anteriores"
        conferir("a pasta que já tinha .codex/: o config.toml junta (o do dono mantido; o do Delta-11 vale onde os dois dizem a mesma chave), e a cópia original fica guardada",
                 feito.returncode == 0 and junto.get("model") == "do-dono" and junto["features"] == {"foo": True, "shell_tool": False, "multi_agent_v2": True}
                 and junto["projects"]["/x"]["trust_level"] == "trusted" and "mcp_servers" in junto and (guardados / "codex-config.toml").read_text(encoding="utf-8").startswith('model = "do-dono"'))
        conferir("os vigias do dono ficam, e os do Delta-11 entram; o agente do dono com outro nome fica, e o de mesmo nome é guardado antes de ser trocado",
                 any(g["hooks"][0]["command"] == "echo do-dono" for g in hooks_juntos.get("hooks", {}).get("PreToolUse", [])) and len(hooks_juntos.get("hooks", {}).get("PreToolUse", [])) == 2
                 and (do_dono / ".codex/agents/meu-revisor.toml").is_file() and "MARCA-DO-DONO" not in (do_dono / ".codex/agents/front.toml").read_text(encoding="utf-8")
                 and (guardados / "codex-agente-front.toml").read_text(encoding="utf-8").count("MARCA-DO-DONO") == 2)
        antes_da_atualizacao = ((do_dono / ".codex/config.toml").read_text(encoding="utf-8"), (do_dono / ".codex/hooks.json").read_text(encoding="utf-8"), sorted(a.name for a in guardados.iterdir()))
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--atualizar", str(do_dono)], capture_output=True, text=True, env=certo, encoding="utf-8")
        depois_da_atualizacao = ((do_dono / ".codex/config.toml").read_text(encoding="utf-8"), (do_dono / ".codex/hooks.json").read_text(encoding="utf-8"), sorted(a.name for a in guardados.iterdir()))
        comparar_dono = subprocess.run([sys.executable, "-B", str(do_dono / ".claude/hooks/delta-11/impressao_digital.py"), "--comparar", str(do_dono)], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8")
        conferir("a atualização não duplica vigias, não guarda cópia de novo, deixa o config.toml igual e regrava a impressão digital (nada mudou depois dela)",
                 feito.returncode == 0 and antes_da_atualizacao == depois_da_atualizacao and comparar_dono.returncode == 0)
        # Só a porta do Claude Code: nada do Codex.
        so_claude = tmp / "produto-so-do-claude"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code", str(so_claude)], capture_output=True, text=True, env=certo, encoding="utf-8")
        id_so_claude = json.loads((so_claude / ".delta-11/motor/VERSAO").read_text(encoding="utf-8"))["id"] if (so_claude / ".delta-11/motor/VERSAO").is_file() else "?"
        # A foto da impressão digital: no Mac só quem tem a porta do Codex a ganha; no Windows ela vale para o produto de qualquer programa (a terceira camada do `#840`).
        tem_a_foto = (Path(CASA_DE_MENTIRA) / ".delta-11" / "registro" / id_so_claude).exists()
        conferir("com só a porta do Claude Code, o instalador não escreve .codex/, "
                 + ("grava a impressão digital (no Windows ela vale para o produto de qualquer programa)" if no_windows else "não grava impressão digital") + " e não fala do Codex",
                 feito.returncode == 0 and not (so_claude / ".codex").exists() and tem_a_foto == no_windows and "/hooks" not in feito.stdout
                 and "Codex" not in feito.stdout)
        conferir("o AGENTS.md neutro do produto diz a página do ATLAS no Codex e o que fazer sem o aviso de abertura", ".codex/config.toml" in agents_md and "/hooks" in agents_md)
        # Etapa 3-nova — o Linux sai. O instalador, com o sistema simulado (a detecção de verdade, `sistemas.qual`, com o núcleo e o ambiente de cada caso), recusa o Linux,
        # o WSL1 e o WSL2 antes de mexer em qualquer coisa: código 1, a frase, e a pasta nem nasce. O Windows e o Mac não passam por esta recusa.
        def instalar_simulando(sistema_do_python: str, kernel: str, ambiente_do_caso: dict, pasta: Path) -> tuple[int, str]:
            """O `main()` do instalador, no mesmo processo, num computador de mentira: (código de saída, o que ele disse)."""
            sistema_de_verdade = instalador.sistemas_do_motor
            instalador.sistemas_do_motor = lambda: type("Simulado", (), {"qual": staticmethod(lambda: sistemas.qual(sistema_do_python, kernel, ambiente_do_caso))})
            dito_pelo_instalador = io.StringIO()
            argumentos_de_antes = sys.argv
            sys.argv = [str(INSTALAR), str(pasta)]
            try:
                with mock.patch.object(platform, "system", return_value=sistema_do_python), contextlib.redirect_stdout(dito_pelo_instalador):
                    try:
                        codigo = instalador.main()
                    except SystemExit as saida:
                        codigo = saida.code
            finally:
                sys.argv = argumentos_de_antes
                instalador.sistemas_do_motor = sistema_de_verdade
            return codigo, dito_pelo_instalador.getvalue()
        no_linux_puro, no_wsl_2, no_wsl_1 = tmp / "produto-no-linux", tmp / "produto-no-wsl2", tmp / "produto-no-wsl1"
        codigo_linux, fala_linux = instalar_simulando("Linux", "Linux version 6.8.0-generic (buildd)", {}, no_linux_puro)
        conferir("Linux: o instalador recusa com a frase simples (\"roda no Mac e no Windows; neste computador (Linux), ele não instala\"), sai com 1 e a pasta não é criada",
                 codigo_linux == 1 and "o Delta-11 v7 roda no Mac e no Windows; neste computador (Linux), ele não instala." in fala_linux and "Nada foi instalado" in fala_linux and not no_linux_puro.exists())
        codigo_wsl2, fala_wsl2 = instalar_simulando("Linux", wsl2, {}, no_wsl_2)
        conferir("WSL2: o instalador recusa, diz que no Windows o Delta-11 roda direto no Windows, fora do WSL, sai com 1 e a pasta não é criada",
                 codigo_wsl2 == 1 and "(WSL2)" in fala_wsl2 and "No Windows, o Delta-11 roda direto no Windows, fora do WSL" in fala_wsl2 and not no_wsl_2.exists())
        codigo_wsl1, fala_wsl1 = instalar_simulando("Linux", wsl1, {}, no_wsl_1)
        conferir("WSL1: o instalador recusa com a mesma frase (e diz WSL1), sai com 1 e a pasta não é criada",
                 codigo_wsl1 == 1 and "(WSL1)" in fala_wsl1 and "No Windows, o Delta-11 roda direto no Windows, fora do WSL" in fala_wsl1 and not no_wsl_1.exists())
        codigo_wsl_pelo_nome, fala_wsl_pelo_nome = instalar_simulando("Linux", "Linux version 6.8.0-generic", {"WSL_DISTRO_NAME": "Ubuntu"}, tmp / "produto-no-wsl-pelo-nome")
        conferir("WSL reconhecido só por WSL_DISTRO_NAME: também recusa, sem criar a pasta", codigo_wsl_pelo_nome == 1 and "fora do WSL" in fala_wsl_pelo_nome and not (tmp / "produto-no-wsl-pelo-nome").exists())
        conferir("nenhuma frase da recusa promete o Linux (nem \"ainda\", nem \"na etapa\"): diz o que é, e só",
                 not any(w in (fala_linux + fala_wsl2 + fala_wsl1).lower() for w in ("ainda", "etapa", "em breve", "depois")))
        def a_recusa_do_linux_pega(sistema_simulado: str) -> bool:
            """`recusar_linux_e_wsl()` sozinha, com o sistema dito: recusou (True) ou deixou passar (False)?"""
            sistema_de_verdade = instalador.sistemas_do_motor
            instalador.sistemas_do_motor = lambda: type("Simulado", (), {"qual": staticmethod(lambda: sistema_simulado)})
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    instalador.recusar_linux_e_wsl()
                return False
            except SystemExit:
                return True
            finally:
                instalador.sistemas_do_motor = sistema_de_verdade
        conferir("a recusa do Linux e do WSL não é a do Windows nem a do Mac: neles ela deixa passar (o Windows tem o bloco dele, o Mac instala como sempre)",
                 not a_recusa_do_linux_pega("mac") and not a_recusa_do_linux_pega("windows") and all(a_recusa_do_linux_pega(s) for s in ("linux", "wsl1", "wsl2")))
        # Etapa 3-nova — a automação segue. A esteira do repositório roda numa máquina Linux do GitHub, mas não instala nada: roda `sh esteira --automacao` num produto que o dono
        # instalou no Mac. Então a recusa do Linux (que vale para INSTALAR) não pode quebrá-la: o fluxo, a esteira da raiz e a caixa do produto não passam pelo instalador.
        fluxo_do_modelo = [l for l in (MOTOR / "esteira" / "esteira-automacao.yml").read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#")]
        conferir("a automação segue: o fluxo do GitHub roda numa máquina Linux (`ubuntu-latest`) e só chama `sh esteira --automacao`, nunca o instalador (a recusa vale para instalar)",
                 any("runs-on: ubuntu-latest" in l for l in fluxo_do_modelo) and sum("sh esteira --automacao" in l for l in fluxo_do_modelo) == 2
                 and not any("instalar" in l for l in fluxo_do_modelo))
        conferir("a esteira da raiz do produto (o `sh` que a automação chama) não chama o instalador", "instalar.py" not in (com_automacao / "esteira").read_text(encoding="utf-8"))

        if no_windows:
            print('  pulado — a máquina Linux de mentira da automação, com a caixa do produto e a gaveta do Linux (só vale no Mac: ela sonda os processos pelo `ps`)')
        else:
            def a_maquina_da_automacao_aceita(com_o_modo: bool) -> bool:
                """Uma máquina Linux de mentira, sem `sandbox-exec` (a do GitHub), confere uma pasta instalada no Mac: passa (True) ou recusa (False)?"""
                versao_da_copia.write_text(json.dumps({**{k: v for k, v in versao.items() if k != "automacao"}, "sistema": "mac", **({"automacao": "sim"} if com_o_modo else {})}, indent=1) + "\n", encoding="utf-8")
                especificacao_da_caixa = importlib.util.spec_from_file_location("caixa_da_copia_na_maquina_linux", copia_de_outro_sistema / ".claude/hooks/delta-11/caixa-do-produto.py")
                caixa_na_maquina_linux = importlib.util.module_from_spec(especificacao_da_caixa)
                especificacao_da_caixa.loader.exec_module(caixa_na_maquina_linux)
                caixa_na_maquina_linux.MAC.tem_sandbox_exec = lambda: False
                try:
                    with mock.patch.object(platform, "system", return_value="Linux"), mock.patch.dict(os.environ, {}, clear=False), contextlib.redirect_stderr(io.StringIO()):
                        os.environ.pop("WSL_DISTRO_NAME", None)
                        if caixa_na_maquina_linux.SISTEMAS.qual() != "linux":  # o computador do pulso é um Mac: o núcleo do Linux, `/proc/version`, não existe e a gaveta cai em `linux`
                            return False
                        caixa_na_maquina_linux.conferir_o_sistema_da_pasta(copia_de_outro_sistema)
                    return True
                except SystemExit:
                    return False
            conferir("a automação segue: numa máquina Linux sem `sandbox-exec`, a pasta instalada no Mac com `automacao: sim` passa pela caixa do produto; sem o modo, recusa",
                     a_maquina_da_automacao_aceita(True) and not a_maquina_da_automacao_aceita(False))
            with mock.patch.object(platform, "system", return_value="Linux"):
                gaveta_da_maquina_linux = sistemas.gaveta()
            conferir("a automação segue: a gaveta da máquina Linux (a que a esteira usa) entrega os processos e o `python3`, igual ao Mac",
                     gaveta_da_maquina_linux.NOME == "linux" and gaveta_da_maquina_linux.processo_existe(os.getpid()) and not gaveta_da_maquina_linux.processo_existe(2 ** 22 + 12345)
                     and gaveta_da_maquina_linux.comando_do_python() == "python3")
        conferir("a gaveta do Linux (a da máquina da automação) recusa o que não é dela com a frase `o Delta-11 v7 não roda no Linux`, sem promessa de etapa",
                 all("o Delta-11 v7 não roda no Linux" in recusa_de(gavetas["linux"], f, *a) and "etapa" not in recusa_de(gavetas["linux"], f, *a)
                     for f, a in (("perfil_do_sandbox_exec", ()), ("preso_em_outra_caixa", ()))) and gavetas["linux"].tem_sandbox_exec() is False)
        # --sem-automacao (do trabalho do Linux que foi cancelado: vale para todos os sistemas): desliga o modo de automação de uma pasta que o tinha.
        ligada = tmp / "produto-para-desligar-a-automacao"
        feito = instalar("--automacao", str(ligada))
        sem_na_instalacao = instalar("--sem-automacao", str(tmp / "outra-nova"))
        sem_com_as_duas = instalar("--atualizar", "--automacao", "--sem-automacao", str(ligada))
        desligada = instalar("--atualizar", "--sem-automacao", str(ligada))
        versao_desligada = json.loads((ligada / ".delta-11/motor/VERSAO").read_text(encoding="utf-8"))
        conferir("`--sem-automacao`: só vale com --atualizar e nunca junto de --automacao (recusa antes de mexer em qualquer coisa)",
                 feito.returncode == 0 and sem_na_instalacao.returncode != 0 and not (tmp / "outra-nova").exists() and sem_com_as_duas.returncode != 0)
        conferir("`--sem-automacao` numa atualização tira `automacao: sim` da VERSAO, avisa que o fluxo do GitHub continua no git, e uma atualização seguinte não religa o modo",
                 desligada.returncode == 0 and "automacao" not in versao_desligada and "esteira.yml continua" in desligada.stdout and instalar("--atualizar", str(ligada)).returncode == 0
                 and "automacao" not in json.loads((ligada / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")))
        # Etapa 4 — Kilo: a porta do Kilo no instalador (páginas, kilo.jsonc, plugin e atalhos), a versão mínima e o que só o dono faz.
        porta_do_kilo = MOTOR / "porta-de-entrada" / "kilo"
        marca_do_kilo = "## Neste programa (Kilo Code)"
        inicio_do_kilo_jsonc = "// delta-11 (arquivo do instalador"
        paginas_do_kilo = sorted(p.name for p in (porta_do_kilo / "agents").glob("*.md"))
        conferir("a porta do Kilo põe no produto as 16 páginas dos papéis, iguais às do motor (a IA padrão não escreve modelo), e só elas",
                 len(paginas_do_kilo) == 16 and sorted(p.name for p in (novo / ".kilo" / "agents").glob("*.md")) == paginas_do_kilo
                 and all((novo / ".kilo" / "agents" / n).read_bytes() == (porta_do_kilo / "agents" / n).read_bytes() for n in paginas_do_kilo))
        kilo_jsonc = (novo / ".kilo" / "kilo.jsonc").read_text(encoding="utf-8") if (novo / ".kilo" / "kilo.jsonc").is_file() else ""
        do_kilo = json.loads(kilo_jsonc.split("\n", 1)[1]) if kilo_jsonc.startswith(inicio_do_kilo_jsonc) else {}
        conferir("o kilo.jsonc do produto tem o aviso do instalador, o ATLAS como agente padrão e um servidor por papel, cada um com o Python deste sistema e o papel fixo",
                 do_kilo.get("default_agent") == "atlas" and len(do_kilo.get("mcp", {})) == 16
                 and all(s["command"][0] == PY and s["command"][-2:] == ["--papel", n.removeprefix("delta11-")] and s["command"][1:4] == ["-I", "-B", ".claude/hooks/delta-11/servidor-mcp.py"]
                         for n, s in do_kilo.get("mcp", {}).items()))
        plugin_do_modelo = (porta_do_kilo / "delta11-trava.js").read_text(encoding="utf-8")
        plugin_instalado = (novo / ".kilo" / "plugins" / "delta11-trava.js").read_text(encoding="utf-8") if (novo / ".kilo" / "plugins" / "delta11-trava.js").is_file() else ""
        conferir("o plugin da trava foi instalado com o Python deste sistema no lugar da marca, e o resto é o do motor",
                 "{{PYTHON}}" not in plugin_instalado and f"const PYTHON = {json.dumps(PY)}" in plugin_instalado
                 and plugin_instalado == plugin_do_modelo.replace('const PYTHON = "{{PYTHON}}"', f"const PYTHON = {json.dumps(PY)}"))
        conferir("os atalhos do Kilo estão na raiz do produto, iguais aos do motor (o do Mac executável, o do Windows com CRLF)",
                 all((novo / a_).read_bytes() == (porta_do_kilo / a_).read_bytes() for a_ in ("delta11-kilo", "delta11-kilo.cmd")) and os.access(novo / "delta11-kilo", os.X_OK)
                 and b"\r\n" in (novo / "delta11-kilo.cmd").read_bytes())
        conferir("o que é do Kilo entra no commit da instalação (páginas, kilo.jsonc, plugin, atalhos), e o login do Kilo não tem onde entrar",
                 all(subprocess.run(["git", "-C", str(novo), "ls-files", "--error-unmatch", a_], capture_output=True, env=AMBIENTE).returncode == 0
                     for a_ in (".kilo/kilo.jsonc", ".kilo/plugins/delta11-trava.js", ".kilo/agents/atlas.md", "delta11-kilo", "delta11-kilo.cmd")))
        conferir("o AGENTS.md neutro diz onde está a página do ATLAS no Kilo, e já não fala de programa que 'vem depois'",
                 ".kilo/agents/atlas.md" in agents_md and "a página entra quando" not in agents_md)
        conferir("a instalação diz o que só o dono faz: entrar no Kilo (/connect) e abrir pelo atalho; e que o `kilo` solto não leva o CRONOS em segundo plano",
                 "(só o dono" in saida_da_primeira_instalacao and "/connect" in saida_da_primeira_instalacao and "delta11-kilo" in saida_da_primeira_instalacao
                 and "segundo plano" in saida_da_primeira_instalacao)
        # A versão do Kilo: o instalador só roda `kilo --version`.
        bin_do_kilo = tmp / "bin-do-kilo"
        bin_do_kilo.mkdir()

        def kilo_de_mentira(versao: str) -> dict:
            if no_windows:
                (bin_do_kilo / "kilo.cmd").write_bytes(f"@echo {versao}\r\n".encode("utf-8"))
            else:
                (bin_do_kilo / "kilo").write_text(f'#!/bin/sh\necho "{versao}"\n', encoding="utf-8")
                os.chmod(bin_do_kilo / "kilo", 0o755)
            return {**AMBIENTE, "PATH": f"{bin_do_kilo}{os.pathsep}{AMBIENTE.get('PATH', '')}"}
        kilo_velho = kilo_de_mentira("7.8.26")
        pasta_do_kilo_velho = tmp / "produto-com-kilo-velho"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(pasta_do_kilo_velho)], capture_output=True, text=True, env=kilo_velho, encoding="utf-8")
        conferir("a instalação padrão com um Kilo mais velho que o 7.8.27 instala e avisa, com o comando de atualizar (que é do dono)",
                 feito.returncode == 0 and "7.8.26" in feito.stdout and "7.8.27" in feito.stdout and "kilo upgrade" in feito.stdout and "do dono" in feito.stdout)
        pedida_do_kilo = tmp / "produto-com-porta-do-kilo-pedida-e-kilo-velho"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,kilo", str(pedida_do_kilo)], capture_output=True, text=True, env=kilo_velho, encoding="utf-8")
        conferir("com a porta do Kilo pedida e um Kilo mais velho: recusa, diz como atualizar, e não cria a pasta", feito.returncode != 0 and "7.8.26" in feito.stdout and not pedida_do_kilo.exists())
        kilo_certo = kilo_de_mentira("7.8.27")
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,kilo", str(pedida_do_kilo)], capture_output=True, text=True, env=kilo_certo, encoding="utf-8")
        conferir("com o Kilo 7.8.27 e a porta pedida: instala sem aviso de versão, e só com as duas portas (sem .codex/ nem .kimi-code/)",
                 feito.returncode == 0 and "foi conferido na" not in feito.stdout and (pedida_do_kilo / ".kilo" / "agents" / "atlas.md").is_file()
                 and not (pedida_do_kilo / ".codex").exists() and not (pedida_do_kilo / ".kimi-code").exists()
                 and json.loads((pedida_do_kilo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["claude-code", "kilo"]
                 and "(só o dono" in feito.stdout and "Instale o Kilo Code" not in feito.stdout)
        kilo_sozinho = tmp / "produto-so-com-a-porta-do-kilo"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "kilo", str(kilo_sozinho)], capture_output=True, text=True, env=kilo_certo, encoding="utf-8")
        conferir("--portas kilo sozinha instala (os ganchos do produto são do Claude Code; o Kilo entra pela porta)",
                 feito.returncode == 0 and json.loads((kilo_sozinho / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["kilo"])
        recusado = instalar("--motor", "kilo", str(tmp / "produto-com-kilo-como-motor"))
        conferir("--motor kilo é recusado (o Kilo é porta, não o programa dos ganchos do produto), sem criar a pasta",
                 recusado.returncode != 0 and "porta" in recusado.stdout + recusado.stderr and not (tmp / "produto-com-kilo-como-motor").exists())
        # Junção com o que o dono já tinha em .kilo/: o que ele tinha com o mesmo nome fica guardado, o que tem outro nome fica onde está.
        do_dono_no_kilo = tmp / "produto-com-kilo-do-dono"
        (do_dono_no_kilo / ".kilo" / "agents").mkdir(parents=True)
        (do_dono_no_kilo / ".kilo" / "agents" / "front.md").write_text("---\ndescription: o meu front\n---\nMARCA-DO-DONO\n", encoding="utf-8")
        (do_dono_no_kilo / ".kilo" / "agents" / "meu-revisor.md").write_text("---\ndescription: o meu revisor\n---\nMARCA-DO-DONO\n", encoding="utf-8")
        (do_dono_no_kilo / ".kilo" / "kilo.jsonc").write_text('{ "model": "do-dono/modelo", /* um comentário do dono */ }\n', encoding="utf-8")
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,kilo", str(do_dono_no_kilo)], capture_output=True, text=True, env=kilo_certo, encoding="utf-8")
        guardados_do_kilo = do_dono_no_kilo / ".delta-11/motor/instrucoes-anteriores"
        conferir("um agente do Kilo do dono com o nome de um papel fica guardado e o do Delta-11 toma o lugar; o agente dele com outro nome fica como estava",
                 feito.returncode == 0 and marca_do_kilo in (do_dono_no_kilo / ".kilo/agents/front.md").read_text(encoding="utf-8") and "MARCA-DO-DONO" not in (do_dono_no_kilo / ".kilo/agents/front.md").read_text(encoding="utf-8")
                 and (guardados_do_kilo / "kilo-agente-front.md").read_text(encoding="utf-8").count("MARCA-DO-DONO") == 1
                 and (do_dono_no_kilo / ".kilo/agents/meu-revisor.md").read_text(encoding="utf-8").count("MARCA-DO-DONO") == 1)
        conferir("um .kilo/kilo.jsonc do dono fica guardado inteiro, com o aviso, e o do Delta-11 toma o lugar",
                 (guardados_do_kilo / "kilo.jsonc").read_text(encoding="utf-8") == '{ "model": "do-dono/modelo", /* um comentário do dono */ }\n'
                 and (do_dono_no_kilo / ".kilo/kilo.jsonc").read_text(encoding="utf-8").startswith(inicio_do_kilo_jsonc) and "kilo.jsonc" in feito.stdout)
        (do_dono_no_kilo / ".kilo" / "agents" / "papel-que-o-motor-nao-tem-mais.md").write_text(f"---\ndescription: velho\n---\n{marca_do_kilo}\n", encoding="utf-8")
        antes_do_kilo = sorted(a.name for a in guardados_do_kilo.iterdir())
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--atualizar", str(do_dono_no_kilo)], capture_output=True, text=True, env=kilo_certo, encoding="utf-8")
        conferir("a atualização tira a página de um papel que o motor não tem mais (a que ele gerou), não guarda cópia de novo e não toca no agente do dono",
                 feito.returncode == 0 and not (do_dono_no_kilo / ".kilo/agents/papel-que-o-motor-nao-tem-mais.md").exists()
                 and sorted(a.name for a in guardados_do_kilo.iterdir()) == antes_do_kilo and (do_dono_no_kilo / ".kilo/agents/meu-revisor.md").read_text(encoding="utf-8").count("MARCA-DO-DONO") == 1
                 and json.loads((do_dono_no_kilo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["claude-code", "kilo"])
        so_claude_e_kimi = tmp / "produto-so-do-claude-e-kimi"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,kimi", str(so_claude_e_kimi)], capture_output=True, text=True, env=kilo_certo, encoding="utf-8")
        conferir("sem a porta do Kilo, o produto não ganha nada do Kilo (nem pasta, nem atalho) e a instalação não fala do Kilo",
                 feito.returncode == 0 and not (so_claude_e_kimi / ".kilo").exists() and not (so_claude_e_kimi / "delta11-kilo").exists() and "Kilo" not in feito.stdout)
        # A porta do MiniMax (o Codex com o MiniMax como cérebro): os atalhos, a casa (a de mentira) e a porta do Codex que ela traz junto.
        porta_do_minimax = MOTOR / "porta-de-entrada" / "minimax"
        casa_do_minimax = Path(CASA_DE_MENTIRA) / ".delta-11" / "codex-minimax"
        casa_real_do_minimax = Path.home() / ".delta-11" / "codex-minimax"
        casa_real_antes = sorted(a.name for a in casa_real_do_minimax.iterdir()) if casa_real_do_minimax.is_dir() else None
        ajudante_esperado = f"{PY}\n{MOTOR / 'ferramentas' / 'chave-do-cofre.py'}\n"  # o Python deste sistema (o mesmo do `command` dos servidores) e o ajudante deste motor
        atalhos_do_minimax = ("delta11-minimax", "delta11-minimax.cmd")

        def instalar_com_codex_certo(*args: str) -> subprocess.CompletedProcess:
            """Um Codex de mentira 0.170.0 no caminho (o do computador de quem roda o pulso pode ser velho ou faltar): a porta pedida confere a versão."""
            return subprocess.run([sys.executable, "-B", str(INSTALAR), *args], capture_output=True, text=True, env=certo, encoding="utf-8")
        conferir("a porta do MiniMax (na instalação padrão) põe os atalhos na raiz do produto, iguais aos do motor (o do Mac executável, o do Windows com CRLF), e no commit da instalação",
                 all((novo / a_).read_bytes() == (porta_do_minimax / a_).read_bytes() for a_ in atalhos_do_minimax) and os.access(novo / "delta11-minimax", os.X_OK)
                 and b"\r\n" in (novo / "delta11-minimax.cmd").read_bytes()
                 and all(subprocess.run(["git", "-C", str(novo), "ls-files", "--error-unmatch", a_], capture_output=True, env=AMBIENTE).returncode == 0 for a_ in atalhos_do_minimax))
        config_do_minimax = tomllib.loads((casa_do_minimax / "config.toml").read_text(encoding="utf-8")) if (casa_do_minimax / "config.toml").is_file() else {}
        conferir("a casa do Delta-11 para o MiniMax (a de mentira) ganhou o config.toml com o fornecedor MiniMax (chaves soltas no nível de cima) e o ajudante-do-cofre.txt com o Python e o chave-do-cofre.py deste motor",
                 config_do_minimax.get("model_provider") == "minimax" and config_do_minimax.get("model") == "MiniMax-M3.1-Flash"
                 and config_do_minimax.get("model_providers", {}).get("minimax") == {"name": "MiniMax", "base_url": "https://api.minimax.io/v1", "wire_api": "responses", "env_key": "MINIMAX_API_KEY"}
                 and (casa_do_minimax / "ajudante-do-cofre.txt").read_text(encoding="utf-8") == ajudante_esperado)
        conferir("o que o instalador escreve do MiniMax (a casa e o produto) não tem chave: só o nome da variável", not re.search(r"sk-(cp|api)-", (casa_do_minimax / "config.toml").read_text(encoding="utf-8") + (casa_do_minimax / "ajudante-do-cofre.txt").read_text(encoding="utf-8")
                                                                                                                              + (novo / "delta11-minimax").read_text(encoding="utf-8")))
        conferir("a instalação diz como abrir pelo MiniMax: o atalho `delta11-minimax`, confiar na pasta, aprovar os vigias em /hooks e a chave do MiniMax no arquivo de chaves; a IA padrão (claude) recebe o aviso de trocar",
                 "delta11-minimax" in saida_da_primeira_instalacao and "/hooks" in saida_da_primeira_instalacao and "chaves-das-ias.env" in saida_da_primeira_instalacao and "trocar-ia.py" in saida_da_primeira_instalacao
                 and "confia na pasta" in saida_da_primeira_instalacao)
        # Atualizar uma casa em que o Codex já gravou a confiança numa pasta: a junção a preserva e não duplica o bloco.
        config_da_casa = (casa_do_minimax / "config.toml").read_text(encoding="utf-8")
        (casa_do_minimax / "config.toml").write_text(config_da_casa + '\n[projects."/uma/pasta"]\ntrust_level = "trusted"\n', encoding="utf-8")
        feito = instalar_com_codex_certo("--atualizar", str(novo))
        depois_da_atualizacao = (casa_do_minimax / "config.toml").read_text(encoding="utf-8")
        lido_depois = tomllib.loads(depois_da_atualizacao)
        conferir("a atualização junta de novo sem duplicar o bloco e preserva a confiança que o Codex gravou na casa (e o modelo e o fornecedor continuam no lugar certo)",
                 feito.returncode == 0 and depois_da_atualizacao.count("[model_providers.minimax]") == 1 and lido_depois["projects"] == {"/uma/pasta": {"trust_level": "trusted"}}
                 and lido_depois["model_provider"] == "minimax" and "model" not in lido_depois["projects"]["/uma/pasta"])
        feito_so_a_do_minimax = instalar_com_codex_certo("--portas", "minimax", str(tmp / "produto-so-com-a-porta-do-minimax"))
        so_minimax = tmp / "produto-so-com-a-porta-do-minimax"
        conferir("--portas minimax sozinha traz a porta do Codex junto, com aviso, e grava `codex` e `minimax` nas portas da VERSAO (sem Kimi nem Kilo)",
                 feito_so_a_do_minimax.returncode == 0 and "acrescentei a do Codex" in feito_so_a_do_minimax.stdout
                 and json.loads((so_minimax / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["codex", "minimax"]
                 and (so_minimax / ".codex" / "config.toml").is_file() and (so_minimax / "delta11-minimax").is_file() and (so_minimax / "delta11-minimax.cmd").is_file()
                 and not (so_minimax / ".kimi-code").exists() and not (so_minimax / ".kilo").exists())
        arquivo_de_chaves_do_pulso = Path(CASA_DE_MENTIRA) / ".delta-11" / "chaves-das-ias.env"  # uma linha FALSA, para o `--ia` achar a chave; sai logo depois
        arquivo_de_chaves_do_pulso.write_text("ASSINATURA_MINIMAX=sk-cp-CHAVE-FALSA-DO-PULSO-DO-INSTALADOR\n", encoding="utf-8", newline="\n")
        com_a_assinatura = instalar_com_codex_certo("--portas", "minimax", "--ia", "minimax-assinatura", str(tmp / "produto-minimax-com-a-assinatura"))
        arquivo_de_chaves_do_pulso.unlink()
        conferir("--portas minimax com a IA minimax-assinatura: o aviso final não pede troca de IA, diz a entrada ASSINATURA_MINIMAX, e o valor da chave não vai a lugar nenhum do produto nem da casa do MiniMax",
                 com_a_assinatura.returncode == 0 and "ASSINATURA_MINIMAX=a-sua-chave" in com_a_assinatura.stdout and "Atenção: a IA deste produto" not in com_a_assinatura.stdout
                 and json.loads((tmp / "produto-minimax-com-a-assinatura/.delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("ia") == "minimax-assinatura"
                 and not any(b"CHAVE-FALSA-DO-PULSO-DO-INSTALADOR" in a_.read_bytes() for pasta_ in (tmp / "produto-minimax-com-a-assinatura", casa_do_minimax) for a_ in pasta_.rglob("*")
                             if a_.is_file() and ".git" not in a_.relative_to(pasta_).parts) and "CHAVE-FALSA" not in com_a_assinatura.stdout + com_a_assinatura.stderr)
        pedida_sem_o_codex = instalar_com_codex_certo("--portas", "claude-code,minimax", str(tmp / "produto-claude-e-minimax"))
        conferir("--portas claude-code,minimax também traz o Codex (antes do MiniMax)",
                 pedida_sem_o_codex.returncode == 0 and json.loads((tmp / "produto-claude-e-minimax/.delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["claude-code", "codex", "minimax"])
        sem_minimax = instalar_com_codex_certo("--portas", "claude-code,codex,kimi,kilo", str(tmp / "produto-sem-a-porta-do-minimax"))
        conferir("sem a porta do MiniMax, o produto não ganha atalho dele e a instalação não fala do MiniMax",
                 sem_minimax.returncode == 0 and not (tmp / "produto-sem-a-porta-do-minimax" / "delta11-minimax").exists() and not (tmp / "produto-sem-a-porta-do-minimax" / "delta11-minimax.cmd").exists()
                 and "MiniMax" not in sem_minimax.stdout)
        # A versão do Codex que a porta do MiniMax exige: a mesma da porta do Codex (0.170.0), e a porta pedida com um Codex velho recusa sem criar nada.
        pasta_minimax_velha = tmp / "produto-minimax-pedido-com-codex-velho"
        velho = codex_de_mentira("0.162.1")  # o `codex` de mentira é um arquivo só: escrevê-lo de novo troca a versão dele em todos os ambientes (`velho` e `certo` têm o mesmo caminho)
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "minimax", str(pasta_minimax_velha)], capture_output=True, text=True, env=velho, encoding="utf-8")
        conferir("com a porta do MiniMax pedida e um Codex mais velho que o 0.170.0: recusa, diz como atualizar, e não cria a pasta", feito.returncode != 0 and "0.162.1" in feito.stdout and "0.170.0" in feito.stdout and not pasta_minimax_velha.exists())
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(tmp / "produto-padrao-com-codex-velho-do-minimax")], capture_output=True, text=True, env=velho, encoding="utf-8")
        conferir("a instalação padrão (que leva a porta do MiniMax sem o dono tê-la pedido) com um Codex velho só avisa, não recusa", feito.returncode == 0 and "0.162.1" in feito.stdout)
        certo = codex_de_mentira("0.170.0")
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,minimax", str(tmp / "produto-minimax-com-codex-certo")], capture_output=True, text=True, env=certo, encoding="utf-8")
        conferir("com o Codex 0.170.0 e a porta do MiniMax pedida: instala sem aviso de versão", feito.returncode == 0 and "foi conferido na" not in feito.stdout)
        # Um config.toml da casa que a junção não consegue provar válido: a instalação para antes de mexer em qualquer coisa.
        (casa_do_minimax / "config.toml").write_text('model = "gpt-5"\n', encoding="utf-8")
        pasta_recusada = tmp / "produto-com-casa-do-minimax-impossivel"
        feito = instalar_com_codex_certo("--portas", "minimax", str(pasta_recusada))
        conferir("um config.toml da casa do MiniMax com `model` solto do dono recusa a instalação com o motivo, sem criar a pasta", feito.returncode != 0 and "model" in feito.stdout + feito.stderr and not pasta_recusada.exists())
        (casa_do_minimax / "config.toml").write_text(config_da_casa, encoding="utf-8")
        conferir("a casa de verdade do dono (~/.delta-11/codex-minimax) não foi tocada pelo pulso",
                 (sorted(a.name for a in casa_real_do_minimax.iterdir()) if casa_real_do_minimax.is_dir() else None) == casa_real_antes)
    if falhas:
        print(f"PULSO DO INSTALADOR FALHOU — {len(falhas)}: " + "; ".join(falhas))
        return 1
    print("PULSO DO INSTALADOR OK — a configuração que segura o motor sai inteira, e as recusas recusam.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
