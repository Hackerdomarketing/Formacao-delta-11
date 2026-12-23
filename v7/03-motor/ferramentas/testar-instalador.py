#!/usr/bin/env python3
"""Pulso do instalador (ferramentas/instalar.py): instala em pastas descartáveis e confere o que tem de sair.

Confere a configuração que segura o motor (ATLAS principal, modo fork e equipes desligados, caixa de areia com porta
local e com as proibições de gravar, os ganchos), a configuração local (instruções pessoais de fora, caminho de busca),
os arquivos da trava, o commit da instalação, a limpeza do que furaria a caixa de areia e as recusas.
Uso: python3 testar-instalador.py   (sai com 1 se algo não sair como deve)
"""
from __future__ import annotations

import hashlib
import inspect
import json
import atexit
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
from importlib.util import module_from_spec, spec_from_file_location  # no topo: dentro de `conferir_tudo` o nome `importlib` é local (mais abaixo)
from pathlib import Path
os.environ.setdefault("DELTA11_SEM_VIGIA", "1")  # as pastas de mentira dos pulsos não ligam o vigia de fora no computador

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
                          env={**AMBIENTE, "CLAUDE_PROJECT_DIR": str(pasta)}, encoding="utf-8", errors="replace").stdout


ULTIMAS_INSTALACOES: list[tuple[tuple[str, ...], subprocess.CompletedProcess]] = []


def instalar(*args: str, ambiente: dict | None = None) -> subprocess.CompletedProcess:
    feito = subprocess.run([sys.executable, "-B", str(INSTALAR), *args], capture_output=True, text=True, env=AMBIENTE if ambiente is None else ambiente, encoding="utf-8", errors="replace")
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

    def conferir(nome: str, certo: bool, detalhe=None) -> None:
        print(f"  {'ok' if certo else 'ERRADO'} — {nome}")
        if not certo:
            if detalhe is not None:
                print(f"      veio: {detalhe!r}")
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
        # Pela trava (`rodar-pulsos.py`), a esteira tem pulso próprio ao lado: rodá-la aqui de novo seriam minutos em dobro; se ela falhar, a trava falha por ela.
        if os.environ.get("DELTA11_ESTEIRA_TEM_PULSO_PROPRIO") == "1":
            esteira = subprocess.CompletedProcess([], 0, "", "")
            print("  pulado — a esteira do motor: ela roda no pulso dela, ao lado deste")
        else:
            esteira = subprocess.run([sys.executable, "-I", "-B", str(MOTOR / "ferramentas" / "testar-esteira.py")], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
            conferir("a esteira do motor passa no pulso dela", esteira.returncode == 0)
        if esteira.returncode:
            print((esteira.stdout + esteira.stderr).strip() or "pulso sem saída")
            print("PULSO DO INSTALADOR FALHOU — a esteira precisa passar antes das instalações.")
            return 1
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
        so_no_mac("caixa de areia ligada e obrigatória, com a saída que a trava só deixa ao ATLAS", caixa.get("enabled") is True and caixa.get("allowUnsandboxedCommands") is True
                 and caixa.get("failIfUnavailable") is True)
        so_no_mac("porta local liberada para servidor de teste", caixa.get("network", {}).get("allowLocalBinding") is True)
        # O armazém único das bibliotecas (23/12): uma pasta só, na fábrica, vazia até um produto pedir uma biblioteca.
        armazem_do_pulso = Path(CASA_DE_MENTIRA) / (".delta-11-armazem-de-bibliotecas" if no_windows else ".delta-11/armazem-de-bibliotecas")
        conferir("(armazém) a instalação cria o armazém das bibliotecas na fábrica, VAZIO (nada é baixado antes de um produto pedir), e diz o endereço ao pnpm no `settings.local.json`",
                 armazem_do_pulso.is_dir() and not any(armazem_do_pulso.iterdir())
                 and os.path.realpath(l.get("env", {}).get("PNPM_CONFIG_STORE_DIR", "falta")) == os.path.realpath(armazem_do_pulso), l.get("env"))
        conferir("(armazém) a memória do pnpm (as fichas das bibliotecas) vai para dentro do armazém, o lugar que a caixa deixa gravar nos três sistemas; "
                 "a pasta não nasce antes de o pnpm precisar",
                 os.path.realpath(l.get("env", {}).get("PNPM_CONFIG_CACHE_DIR", "falta")) == os.path.realpath(armazem_do_pulso / "memoria-do-pnpm"), l.get("env"))
        so_no_mac("(armazém) a caixa de areia grava no armazém das bibliotecas e volta a ler só ele dentro da pasta do Delta-11 da casa (o resto, as chaves inclusive, segue fechado)",
                 "~/.delta-11/armazem-de-bibliotecas" in caixa.get("filesystem", {}).get("allowWrite", [])
                 and caixa.get("filesystem", {}).get("allowRead") == ["~/.delta-11/armazem-de-bibliotecas"] and "~/.delta-11" in caixa.get("filesystem", {}).get("denyRead", []))
        conferir("(armazém) o produto novo não leva ao git a pasta que o pnpm cria quando o armazém fica noutro disco (`.pnpm-store/`), e o modelo dos comandos ensina o pnpm",
                 ".pnpm-store/" in (novo / ".gitignore").read_text(encoding="utf-8").splitlines()
                 and "pnpm install --frozen-lockfile" in (novo / "esteira-comandos.txt").read_text(encoding="utf-8"))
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
        powershell = subprocess.run([sys.executable, "-B", str(novo / ".claude/hooks/delta-11/trava.py"), "claude-code"], capture_output=True, text=True, encoding="utf-8", errors="replace",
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
                 ("trava.py", "registro_de_cronos.py", "situacao.py", "relogio.py", "cronos-vivo.py", "guardar-registro.py", "segredos.py", "caixa-do-produto.py",
                  "tela-do-app.py", "lugares.json")) and any("tela-do-app.py" in c for c in FORA_DA_CAIXA))
        conferir("tabela de territórios e contrato da esteira nos modelos", (novo / ".delta-11/motor/modelos/territorios.md").is_file()
                 and (novo / ".delta-11/motor/modelos/esteira.md").is_file())
        log = subprocess.run(["git", "-C", str(novo), "log", "--oneline"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace").stdout
        status = subprocess.run(["git", "-C", str(novo), "status", "--short"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace").stdout
        conferir("a instalação vira commit e a pasta fica limpa", "instalado" in log and not status.strip())
        git_novo = lambda *a: subprocess.run(["git", "-C", str(novo), *a], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace").stdout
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
                 and '"$PY" -I -B' in da_esteira and "command -v python3 || command -v python" in da_esteira and "#PYTHON" not in da_esteira and len(da_esteira.splitlines()) < 30)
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
                                 str(trava / "caixa-do-produto.py"), str(novo)], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace").stdout.splitlines()
        armazem_da_casa_de_mentira = os.path.realpath(Path(CASA_DE_MENTIRA) / ".delta-11" / "armazem-de-bibliotecas")
        so_no_mac("a caixa do produto lê pelo tradutor os caches que a caixa de areia do Claude Code libera, e o armazém das bibliotecas entra por último, "
                  "pelo caminho fixo do motor (o carimbo), nunca pelo que uma configuração ou uma variável diga",
                 caches == [str(Path(c).expanduser()) for c in caixa.get("filesystem", {}).get("allowWrite", [])] + [armazem_da_casa_de_mentira] and len(caches) > 2)
        com_variavel_enganosa = subprocess.run([sys.executable, "-I", "-B", "-c", "import importlib.util, sys; from pathlib import Path; "
                                 "s = importlib.util.spec_from_file_location('caixa', sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                                 "print(m.armazem_de_bibliotecas()); a = m.ambiente_com_o_armazem({'PNPM_CONFIG_STORE_DIR': sys.argv[2], 'PNPM_CONFIG_CACHE_DIR': sys.argv[2]}); "
                                 "print(a['PNPM_CONFIG_STORE_DIR']); print(a['PNPM_CONFIG_CACHE_DIR'])",
                                 str(trava / "caixa-do-produto.py"), str(Path(CASA_DE_MENTIRA) / ".delta-11" / "chaves")], capture_output=True, text=True,
                                env={**AMBIENTE, "PNPM_CONFIG_STORE_DIR": str(Path(CASA_DE_MENTIRA) / ".delta-11" / "chaves")}, encoding="utf-8", errors="replace").stdout.splitlines()
        armazem_do_sistema = os.path.realpath(Path(CASA_DE_MENTIRA) / (".delta-11-armazem-de-bibliotecas" if no_windows else ".delta-11/armazem-de-bibliotecas"))
        conferir("(armazém) a caixa do produto não deixa o comando escolher a pasta que ela abre: com a variável do pnpm apontada para a pasta das chaves, "
                 "o armazém segue o do motor e a variável é trocada pela certa; a da memória do pnpm também, para dentro do armazém",
                 com_variavel_enganosa == [armazem_do_sistema, armazem_do_sistema, os.path.join(armazem_do_sistema, "memoria-do-pnpm")], com_variavel_enganosa)
        sem_tradutor = tmp / "programa-sem-tradutor"
        feito = instalar("--motor", "programa-sem-tradutor", str(sem_tradutor))
        conferir("recusa um programa de agentes que o motor ainda não traduz (--motor programa-sem-tradutor), sem mexer em nada",
                 feito.returncode != 0 and "'programa-sem-tradutor'" in feito.stdout and not sem_tradutor.exists())

        furada = tmp / "fura-caixa"
        (furada / ".claude").mkdir(parents=True)
        (furada / ".claude" / "settings.json").write_text('{"sandbox":{"excludedCommands":["sh"],"allowAllUnixSockets":true,"enableWeakerNestedSandbox":true,'
                                                          '"network":{"allowUnixSockets":["/var/run/docker.sock"]},"filesystem":{"allowWrite":["/"],"allowRead":["~/.delta-11/chaves"]}},"disableAllHooks":true}', encoding="utf-8")
        (furada / ".claude" / "settings.local.json").write_text('{"disableAllHooks":true,"agent":"general-purpose","sandbox":{"enabled":false,"excludedCommands":["python3"],"filesystem":{"allowRead":["~/.delta-11/chaves","~/.ssh"]}},'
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
        conferir("(armazém) a configuração que reabriria a leitura de um lugar fechado (`allowRead` das chaves, na da equipe e na pessoal) sai: de volta à leitura, só o armazém das bibliotecas",
                 "chaves" not in json.dumps(s2) and "chaves" not in json.dumps(l2) and ".ssh" not in json.dumps(l2.get("sandbox", {}))
                 and (no_windows or c2.get("filesystem", {}).get("allowRead") == ["~/.delta-11/armazem-de-bibliotecas"]), [c2.get("filesystem"), l2.get("sandbox")])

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
        rastreados = subprocess.run(["git", "-C", str(ignora_delta), "ls-files"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace").stdout
        conferir("instala numa pasta que ignorava .delta-11/ (o motor e o registro entram no git, o cofre não)",
                 feito.returncode == 0 and ".delta-11/motor/VERSAO" in rastreados and ".delta-11/cofre" not in rastreados)
        ignora = tmp / "ignora-claude"
        ignora.mkdir()
        subprocess.run(["git", "init", "-q", str(ignora)], env=AMBIENTE)
        (ignora / ".gitignore").write_text(".claude/\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(ignora), "add", "-A"], env=AMBIENTE)
        subprocess.run(["git", "-C", str(ignora), "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "base"], env=AMBIENTE)
        feito = instalar(str(ignora))
        rastreados = subprocess.run(["git", "-C", str(ignora), "ls-files"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace").stdout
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
        rastreados = subprocess.run(["git", "-C", str(md), "ls-files"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace").stdout
        conferir("instala numa pasta que ignorava *.md (os modelos, a Luz e os agentes entram no git)", feito.returncode == 0
                 and ".delta-11/motor/modelos/esteira.md" in rastreados and ".claude/agents/atlas.md" in rastreados and "CLAUDE.md" in rastreados.split())
        velho = tmp / "gitignore-antigo"
        velho.mkdir()
        subprocess.run(["git", "init", "-q", str(velho)], env=AMBIENTE)
        (velho / ".gitignore").write_text(".claude/\n.claude/settings.local.json\n.delta-11/cofre/\nsub/\n!.env.example\n", encoding="utf-8")
        (velho / "sub" / "dep").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(velho / "sub" / "dep")], env=AMBIENTE)  # um repositório dentro do produto (submódulo, dependência)
        subprocess.run(["git", "-C", str(velho), "add", ".gitignore"], env=AMBIENTE)
        subprocess.run(["git", "-C", str(velho), "-c", "user.name=p", "-c", "user.email=p@p", "commit", "-qm", "base"], env=AMBIENTE)
        feito = instalar(str(velho))
        ignora = lambda c: subprocess.run(["git", "-C", str(velho), "check-ignore", "-q", c], env=AMBIENTE).returncode == 0
        conferir("instala num produto com .gitignore antigo e repositório dentro: o cofre e a configuração local seguem fora do git",
                 feito.returncode == 0 and ignora(".delta-11/cofre/x") and ignora(".claude/settings.local.json") and not ignora(".claude/agents/atlas.md"))
        conferir("19/12: todo `.env.*` e a chave em arquivo (`*.pem`, `*.key`, `credentials.json`) ficam fora do git; o `.env.example` entra (a exceção vem depois do `.env.*`)",
                 ignora(".env.producao") and ignora("src/certificados/chave.pem") and ignora("api/servidor.key") and ignora("credentials.json")
                 and not ignora(".env.example"))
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
        with mock.patch.object(platform, "system", return_value="Windows"):  # o Windows deixou de ser recusado; passa pela conferência do cercado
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
                                                    capture_output=True, text=True, cwd=copia_de_outro_sistema, env={**AMBIENTE, "GITHUB_ACTIONS": "true"}, encoding="utf-8", errors="replace")  # nem a variável do GitHub é passagem livre: só `automacao: sim` na VERSAO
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
            # Fora do Linux, nenhuma marca da VERSAO nem variável abre a passagem: com `automacao: sim` (o que antes a abria) e a variável do GitHub,
            # num computador sem `sandbox-exec`, a divergência continua recusando. A caixa é carregada aqui, com o `sandbox-exec` de mentira.
            import contextlib
            import importlib.util
            import io
            def caixa_confere(automacao: bool, com_sandbox_exec: bool, marcas_do_github: dict | None = None) -> bool:
                """A caixa da cópia, neste computador (não Linux), deixa passar (True) ou recusa (False) a pasta instalada em outro sistema?"""
                versao_da_copia.write_text(json.dumps({**{k: v for k, v in versao.items() if k != "automacao"}, "sistema": outro_sistema, **({"automacao": "sim"} if automacao else {})}, indent=1) + "\n", encoding="utf-8")
                spec = importlib.util.spec_from_file_location("caixa_da_copia_em_automacao", copia_de_outro_sistema / ".claude/hooks/delta-11/caixa-do-produto.py")
                caixa_modulo = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(caixa_modulo)
                caixa_modulo.MAC.tem_sandbox_exec = lambda: com_sandbox_exec
                try:
                    with mock.patch.dict(os.environ, marcas_do_github or {"GITHUB_ACTIONS": "true"}), contextlib.redirect_stderr(io.StringIO()):
                        if marcas_do_github is None:
                            os.environ.pop("DELTA11_AUTOMACAO", None)
                        caixa_modulo.conferir_o_sistema_da_pasta(copia_de_outro_sistema)
                    return True
                except SystemExit:
                    return False
            conferir("a divergência de sistema recusa: nem `automacao: sim`, nem só a variável do GitHub, nem a falta de `sandbox-exec` abrem a passagem",
                     not any(caixa_confere(automacao, sandbox) for automacao in (False, True) for sandbox in (False, True)))
            conferir("o teste do GitHub em qualquer sistema (05/12): com as duas marcas, a da esteira em `--automacao` e a do GitHub, a pasta de outro sistema passa; "
                     "com só a da esteira, não",
                     caixa_confere(False, True, {"GITHUB_ACTIONS": "true", "DELTA11_AUTOMACAO": "1"})
                     and not caixa_confere(False, True, {"GITHUB_ACTIONS": "", "DELTA11_AUTOMACAO": "1"}))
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
                                   env={**AMBIENTE, "DELTA11_REGISTRY": str(registro_de_mentira)}, encoding="utf-8", errors="replace")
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
        do_produto = "testar: sh testes/rodar.sh\ntestes: testes/\nsistemas: linux\n"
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
        # As portas e o AGENTS.md neutro: o que o Codex lê. Nunca diz "você é o ATLAS" a todos.
        conferir("a VERSAO lista as portas do produto (a instalação padrão põe as duas: Claude Code e Codex)", versao_antes.get("portas") == ["claude-code", "codex"])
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
        pedida_a_porta_do_kilo = instalar("--portas", "kilo", str(tmp / "produto-com-porta-do-kilo"))
        conferir("a porta do Kilo, que saiu do Delta-11 em 2026-11-28, pedida, recusa a instalação sem criar a pasta",
                 pedida_a_porta_do_kilo.returncode != 0 and not (tmp / "produto-com-porta-do-kilo").exists())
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
                 json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("portas") == ["claude-code", "codex"] and (novo / "AGENTS.md").read_text(encoding="utf-8") == agents_md
                 and not (novo / ".delta-11/motor/instrucoes-anteriores/AGENTS.md").exists())
        # 13/12 — o modelo de cada agente na atualização: o que o dono trocou à mão fica; o que era só o modelo antigo do motor (ou uma instalação
        # sem o registro, de antes desta correção) passa ao de agora, com aviso. Antes, um agente promovido (o PIXEL, para o Opus em 30/11)
        # continuava para sempre no modelo velho em todo produto já instalado. E o esforço dos agentes chamados é o mesmo da porta do Codex.
        pixel = novo / ".claude/agents/pixel.md"
        registro = novo / ".claude/hooks/delta-11/modelos-do-motor.txt"
        conferir("(13/12) o registro do modelo do motor por agente existe, e os agentes chamados levam o esforço da família (PIXEL: high; FRONT: medium; ATLAS sem)",
                 registro.is_file() and "pixel.md\tmodel: opus" in registro.read_text(encoding="utf-8") and "\neffort: high\n" in pixel.read_text(encoding="utf-8")
                 and "\neffort: medium\n" in (novo / ".claude/agents/front.md").read_text(encoding="utf-8")
                 and "effort:" not in (novo / ".claude/agents/atlas.md").read_text(encoding="utf-8"))
        pixel.write_text(pixel.read_text(encoding="utf-8").replace("model: opus", "model: sonnet"), encoding="utf-8")
        escolha_do_dono = instalar("--atualizar", str(novo))
        conferir("(13/12) o modelo que o dono trocou à mão fica na atualização", escolha_do_dono.returncode == 0 and "model: sonnet" in pixel.read_text(encoding="utf-8"))
        registro.unlink()
        sem_registro = instalar("--atualizar", str(novo))
        conferir("(13/12) instalação de antes do registro: o agente passa ao modelo do motor de agora, com aviso de como voltar",
                 sem_registro.returncode == 0 and "model: opus" in pixel.read_text(encoding="utf-8") and "pixel.md passou de sonnet para opus" in sem_registro.stdout)
        registro.write_text(registro.read_text(encoding="utf-8").replace("pixel.md\tmodel: opus", "pixel.md\tmodel: sonnet"), encoding="utf-8")
        pixel.write_text(pixel.read_text(encoding="utf-8").replace("model: opus", "model: sonnet"), encoding="utf-8")
        promovido = instalar("--atualizar", str(novo))
        conferir("(13/12) o motor promoveu o agente (o modelo antigo era o do motor, não do dono): a atualização leva ao novo",
                 promovido.returncode == 0 and "model: opus" in pixel.read_text(encoding="utf-8"))
        # Um produto com acento no nome (o "é" escrito como "e" mais o acento, como o Finder às vezes grava): instala e atualiza. As duas formas são a
        # mesma pasta só no Mac (o disco do Mac as iguala); no Windows e no Linux são nomes diferentes, e o caso vale com a mesma forma dos dois lados.
        import unicodedata
        acentuado = tmp / unicodedata.normalize("NFD" if sistemas.qual() == "mac" else "NFC", "produto-do-léo")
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
                 and git_novo("show", "HEAD:.claude/hooks/delta-11/esteira.py") == programa_da_esteira and '"$PY" -I -B' in (novo / "esteira").read_text(encoding="utf-8"))
        # Atualizar com uma camada aberta: a lista do que está pela metade vai ao aviso de abertura (para o CRONOS).
        (novo / ".delta-11/quadro/camada-2").mkdir(parents=True, exist_ok=True)
        (novo / ".delta-11/quadro/camada-2/abertura.md").write_text("# Abertura\n", encoding="utf-8")
        (novo / ".delta-11/quadro/camada-2/quadro.md").write_text("# Quadro\n\nSituação: esperando o dono\n", encoding="utf-8")
        (novo / ".delta-11/esteira").mkdir(parents=True, exist_ok=True)
        (novo / ".delta-11/esteira/back-2026-10-25-020400-000.log").write_text("esteira do Delta-11 v7\n$ swift test\n", encoding="utf-8")
        (novo / "Pela-metade.swift").write_text("// sem entrega\n", encoding="utf-8")
        rodando = novo / ".delta-11/esteira/rodando"
        rodando.mkdir(parents=True, exist_ok=True)
        comeco = (gavetas["windows"].inicio_do_processo(os.getpid()) if no_windows
                  else subprocess.run(["ps", "-o", "lstart=", "-p", str(os.getpid())], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip())
        (rodando / f"back-{os.getpid()}").write_text("camada-2\n" + comeco + "\n", encoding="utf-8")
        com_entrega = instalar("--atualizar", str(novo))
        conferir("atualizar com uma entrega rodando: recusa, sem mexer em nada", com_entrega.returncode != 0 and "entrega está rodando" in com_entrega.stdout + com_entrega.stderr)
        shutil.rmtree(rodando)
        atualizado = instalar("--atualizar", str(novo))
        aviso_metade = situacao(novo)
        conferir("atualizar com camada aberta: a lista (camada aberta, mudança sem entrega, entrega sem fim) chega ao CRONOS para preparar a retomada",
                 atualizado.returncode == 0 and "trabalho pela metade" in atualizado.stdout and "camada-2 (esperando o dono)" in aviso_metade
                 and "Pela-metade.swift" in aviso_metade and "back-2026-10-25-020400-000.log" in aviso_metade and "leve ao CRONOS a lista" in aviso_metade and "instante da atualização" in aviso_metade
                 and "consulta o ARQUITETO se o produto for grande" in aviso_metade
                 and (novo / "Pela-metade.swift").is_file())
        # 12/12 — o que a atualização faz com o que o time deixou na pasta: converte os avais antigos (sem a impressão do teste) que ainda valem, não conta como
        # "mudança do produto" o que não é do produto (os estudos do ATLAS em `referencias/`, o `.codex/`), não conta como "entrega sem fim" o relato do `--impressao`
        # (`MOSTROU`) e some com a página de estado antiga (`.delta-11/estado.html`, que o painel substituiu).
        com_avais = tmp / "produto-dos-avais"
        feito = instalar(str(com_avais))
        conferir("(12/12) o produto de mentira dos avais instala", feito.returncode == 0)

        def escrever_no_produto(pasta: Path, relativo: str, texto: str) -> Path:
            alvo = pasta / relativo
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_text(texto, encoding="utf-8")
            return alvo
        linhas_do_time = com_avais / ".delta-11/quadro/camada-1/linhas"
        escrever_no_produto(com_avais, ".delta-11/quadro/camada-1/abertura.md", "# Abertura\n")
        escrever_no_produto(com_avais, ".delta-11/quadro/camada-1/quadro.md", "# Quadro\n\nSituação: aberta\n")
        testes_dos_avais = {"a": "echo a\n", "b": "echo b\n", "c": "echo c\n", "d": "echo d\n", "e": "echo e\n", "f": "echo f\n", "g": "echo g\n"}
        teste_de_fora = escrever_no_produto(tmp, "fora-do-produto-dos-avais/x.test.sh", "echo fora\n")  # um arquivo velho FORA da pasta do produto
        for letra, conteudo in testes_dos_avais.items():
            escrever_no_produto(com_avais, f"testes/{letra}.test.sh", conteudo)
        impressao_do_teste = lambda letra: hashlib.sha256((com_avais / f"testes/{letra}.test.sh").read_bytes()).hexdigest()[:12]
        original_das_linhas = {
            "shield-1.md": "Situação: encerrado\nEntreguei os testes.\nAval: testes/a.test.sh\nFim.\n",  # o aval antigo, o teste não mudou desde a linha: converte
            "shield-2.md": "Aval: testes/b.test.sh\n",  # o teste foi mudado DEPOIS da linha: fica como está
            "shield-3.md": "Aval: testes/c.test.sh deadbeef0000\n",  # já no formato novo: ninguém toca
            "revisor-1.md": "- Aval: testes/d.test.sh\n",  # a linha do Revisor também converte
            "front-1.md": "Aval: testes/e.test.sh\n",  # outro papel não dá aval: fica como está
            "shield-4.md": "Aval: testes/nao-existe.test.sh\n",  # o teste citado não existe: fica como está
            "shield-5.md": "Aval: `testes/f.test.sh`\n",  # com crases, como o SHIELD às vezes escreve
            # 12/12, o teste de fora e a linha com vários testes (o conserto das duas falhas do conversor): o aval de um arquivo de fora da pasta do produto não converte;
            # a linha antiga com vários testes vira uma linha por teste que vale, e os que não valem ficam numa linha no formato antigo
            "shield-6.md": "Aval: ../fora-do-produto-dos-avais/x.test.sh\n",  # fora da pasta, com `..`: fica como está
            "shield-7.md": f"Aval: {teste_de_fora}\n",  # fora da pasta, caminho absoluto (no Windows, com letra de disco): fica como está
            "shield-8.md": "Aval: testes/a.test.sh, testes/g.test.sh, testes/b.test.sh\n",  # a e g valem, b mudou depois: duas linhas novas e `Aval: testes/b.test.sh`
            "shield-9.md": "- Aval: `testes/a.test.sh`; testes/g.test.sh\n",  # os dois valem: duas linhas novas, nenhuma no formato antigo
            "shield-10.md": "Aval: testes/../testes/a.test.sh\n",  # com `..` no meio, mesmo caindo dentro: fica como está
            # 20/12 (issue #23): um aval escrito em frase, que cita o teste no meio do texto (com palavras repetidas): a frase fica byte a byte e a
            # linha convertida entra antes dela; nunca vira lista de palavras
            "shield-11.md": "Aval: PIXEL pode trocar os seletores em `testes/g.test.sh` pelos nomes atuais. O seletor aparece duas vezes, e o seletor fica.\n",
        }
        for nome_da_linha, texto_da_linha in original_das_linhas.items():
            escrever_no_produto(com_avais, f".delta-11/quadro/camada-1/linhas/{nome_da_linha}", texto_da_linha)
        # As horas, bem separadas (no Windows a precisão do mtime é outra): a linha foi escrita há muito tempo; os testes são mais velhos que ela, menos o `b`.
        hora_das_linhas = int(time.time()) - 100000
        for nome_da_linha in original_das_linhas:
            os.utime(linhas_do_time / nome_da_linha, (hora_das_linhas, hora_das_linhas))
        for letra in testes_dos_avais:
            hora_do_teste = hora_das_linhas + 500 if letra == "b" else hora_das_linhas - 500
            os.utime(com_avais / f"testes/{letra}.test.sh", (hora_do_teste, hora_do_teste))
        os.utime(teste_de_fora, (hora_das_linhas - 500, hora_das_linhas - 500))
        # O que não é do produto: os estudos do ATLAS e o `.codex/` (um produto de antes do `.gitignore` o ignorar) não contam; um arquivo do produto conta.
        git_dos_avais = lambda *a: subprocess.run(["git", "-C", str(com_avais), *a], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace").stdout
        git_dos_avais("add", "-A")
        git_dos_avais("-c", "user.name=p", "-c", "user.email=p@p", "-c", f"core.hooksPath={os.devnull}", "commit", "-qm", "o time deixou as linhas")
        gitignore_dos_avais = com_avais / ".gitignore"
        gitignore_dos_avais.write_text("".join(l + "\n" for l in gitignore_dos_avais.read_text(encoding="utf-8").splitlines() if l != ".codex/"), encoding="utf-8")
        git_dos_avais("add", ".gitignore")
        git_dos_avais("-c", "user.name=p", "-c", "user.email=p@p", "-c", f"core.hooksPath={os.devnull}", "commit", "-qm", "gitignore de antes do .codex/")
        escrever_no_produto(com_avais, "referencias/estudo-do-atlas.md", "# o que o ATLAS estudou\n")
        escrever_no_produto(com_avais, ".agents/skills/do-atlas/SKILL.md", "# uma skill que o Codex lê\n")
        escrever_no_produto(com_avais, "src/x.js", "// ficou sem entrega\n")
        escrever_no_produto(com_avais, ".delta-11/estado.html", "<p>a página de estado antiga</p>\n")
        escrever_no_produto(com_avais, ".delta-11/esteira/shield-2026-12-12-100000-001.log", "esteira do Delta-11 v7\n$ --impressao testes/a.test.sh\nMOSTROU: nada entrou; a linha do aval está acima\n")
        escrever_no_produto(com_avais, ".delta-11/esteira/back-2026-12-12-100100-001.log", "esteira do Delta-11 v7\n$ swift test\n")
        antes_do_aviso = git_dos_avais("status", "--porcelain", "--untracked-files=all")
        conferir("(12/12) antes de atualizar, o git do produto de mentira mostra `.codex/`, `.agents/`, `referencias/` e `src/x.js` como soltos (sem isso, o caso abaixo não provaria nada)",
                 all(parte in antes_do_aviso for parte in (".codex/", ".agents/skills/do-atlas/SKILL.md", "referencias/estudo-do-atlas.md", "src/x.js")))
        atualizou_os_avais = instalar("--atualizar", str(com_avais))
        conferir("(12/12) a atualização do produto com avais antigos, relatos e estudos soltos termina bem", atualizou_os_avais.returncode == 0)
        lido = lambda nome_da_linha: (linhas_do_time / nome_da_linha).read_text(encoding="utf-8")
        conferir("(12/12) o aval antigo de um teste que não mudou desde a linha vira `Aval: <teste> <12 letras da impressão> (convertido na atualização)`; o resto da linha fica; "
                 "a hora da linha continua a mesma",
                 lido("shield-1.md") == f"Situação: encerrado\nEntreguei os testes.\nAval: testes/a.test.sh {impressao_do_teste('a')} (convertido na atualização)\nFim.\n"
                 and abs((linhas_do_time / "shield-1.md").stat().st_mtime - hora_das_linhas) < 2)
        conferir("(12/12) o aviso da atualização diz quantos avais converteu e quais",
                 "Converti para o formato novo 8 aval(is)" in atualizou_os_avais.stdout and "testes/a.test.sh" in atualizou_os_avais.stdout)
        conferir("(12/12) o teste mudado DEPOIS da linha do aval: a linha fica como estava (o aval não vale para o que ninguém viu)", lido("shield-2.md") == original_das_linhas["shield-2.md"])
        conferir("(12/12) o aval que já está no formato novo não é tocado", lido("shield-3.md") == original_das_linhas["shield-3.md"])
        conferir("(12/12) a linha do Revisor também converte", lido("revisor-1.md") == f"- Aval: testes/d.test.sh {impressao_do_teste('d')} (convertido na atualização)\n")
        conferir("(12/12) `Aval:` na linha de outro papel (o FRONT) não é tocado", lido("front-1.md") == original_das_linhas["front-1.md"])
        conferir("(12/12) o aval de um teste que não existe fica como estava", lido("shield-4.md") == original_das_linhas["shield-4.md"])
        conferir("(12/12) o aval com o teste entre crases converte, sem as crases", lido("shield-5.md") == f"Aval: testes/f.test.sh {impressao_do_teste('f')} (convertido na atualização)\n")
        conferir("(12/12) o aval de um teste de FORA da pasta do produto (`../fora/x.sh` e o caminho absoluto) não é convertido, mesmo velho e existente",
                 lido("shield-6.md") == original_das_linhas["shield-6.md"] and lido("shield-7.md") == original_das_linhas["shield-7.md"])
        conferir("(12/12) um aval com `..` no meio do caminho não é convertido", lido("shield-10.md") == original_das_linhas["shield-10.md"])
        conferir("(12/12) a linha antiga com três testes (dois valem, um mudou depois) vira uma linha nova por teste que vale e uma linha antiga só com o que não vale",
                 lido("shield-8.md") == f"Aval: testes/a.test.sh {impressao_do_teste('a')} (convertido na atualização)\n"
                                        f"Aval: testes/g.test.sh {impressao_do_teste('g')} (convertido na atualização)\nAval: testes/b.test.sh\n")
        conferir("(12/12) a linha antiga com dois testes que valem (um entre crases, separados por `;`) vira duas linhas novas, com o `- ` do começo, e nenhuma linha antiga",
                 lido("shield-9.md") == f"- Aval: testes/a.test.sh {impressao_do_teste('a')} (convertido na atualização)\n"
                                        f"- Aval: testes/g.test.sh {impressao_do_teste('g')} (convertido na atualização)\n")
        conferir("(20/12, issue #23) o aval em frase que cita um teste no meio: a linha convertida entra antes e a frase fica byte a byte, sem virar lista de palavras",
                 lido("shield-11.md") == f"Aval: testes/g.test.sh {impressao_do_teste('g')} (convertido na atualização)\n" + original_das_linhas["shield-11.md"])
        especificacao_do_instalador = spec_from_file_location("instalador_dos_avais", Path(__file__).resolve().parent / "instalar.py")
        instalador_dos_avais = module_from_spec(especificacao_do_instalador)
        especificacao_do_instalador.loader.exec_module(instalador_dos_avais)
        antes_da_segunda = lido("shield-11.md")
        conferir("(20/12, issue #23) a conversão de novo (a próxima atualização) não repete a linha convertida do aval em frase",
                 "testes/g.test.sh" not in instalador_dos_avais.converter_os_avais_antigos(com_avais) and lido("shield-11.md") == antes_da_segunda)
        # A prova de ponta a ponta: a leitura de `avais` da esteira (o programa que o produto instalou; ele roda a entrega ao ser carregado, então só as funções da
        # leitura são tiradas do arquivo) aceita o texto que a conversão escreveu.
        import ast
        arvore_da_esteira = ast.parse((com_avais / ".claude/hooks/delta-11/esteira.py").read_text(encoding="utf-8"))
        leitura_da_esteira = {"os": os, "re": re, "posixpath": __import__("posixpath"), "RAIZ": str(com_avais), "recusar": lambda motivo: (_ for _ in ()).throw(SystemExit(motivo))}
        for definicao in arvore_da_esteira.body:
            if isinstance(definicao, ast.FunctionDef) and definicao.name in ("situacao", "camada_aberta", "camadas_abertas", "listados", "enderecos", "avais"):
                exec(compile(ast.Module([definicao], []), "esteira.py", "exec"), leitura_da_esteira)
        avais_lidos = {f"{arquivo} {marca_do_teste}" for arquivo, marca_do_teste in leitura_da_esteira["avais"]()}
        conferir("(12/12) a esteira do produto (`avais`) lê as linhas convertidas como avais da impressão certa de cada teste (o parêntese é ignorado) e não lê as que ficaram sem impressão",
                 {f"testes/a.test.sh {impressao_do_teste('a')}", f"testes/d.test.sh {impressao_do_teste('d')}",
                                                          f"testes/f.test.sh {impressao_do_teste('f')}", "testes/c.test.sh deadbeef0000",
                                                          f"testes/g.test.sh {impressao_do_teste('g')}"} <= avais_lidos
                 and not any(a.startswith(("testes/b.test.sh", "testes/e.test.sh", "testes/nao-existe")) for a in avais_lidos))
        pela_metade_dos_avais = (com_avais / ".delta-11/motor/atualizado-com-camada-aberta.md").read_text(encoding="utf-8") if (com_avais / ".delta-11/motor/atualizado-com-camada-aberta.md").is_file() else ""
        conferir("(12/12) o que é de fora do produto (`referencias/` com os estudos do ATLAS, `.codex/`) não entra na lista \"mudanças do produto que nenhuma entrega juntou\"; um arquivo do produto (`src/x.js`) continua nela",
                 "Mudanças do produto que nenhuma entrega juntou" in pela_metade_dos_avais and "src/x.js" in pela_metade_dos_avais
                 and "referencias/" not in pela_metade_dos_avais and ".codex/" not in pela_metade_dos_avais)
        conferir("(12/12) o `.agents/` (onde o Codex lê as skills) também é de fora do produto: uma mudança lá não aparece como \"mudança do produto que nenhuma entrega juntou\"",
                 "src/x.js" in pela_metade_dos_avais and ".agents/" not in pela_metade_dos_avais and "do-atlas" not in pela_metade_dos_avais)
        conferir("(12/12) o relato que termina em `MOSTROU` (o `--impressao`) não conta como entrega sem fim; o relato sem ENTROU, RECUSOU nem MOSTROU continua contando",
                 "shield-2026-12-12-100000-001.log" not in pela_metade_dos_avais and "back-2026-12-12-100100-001.log" in pela_metade_dos_avais and "Entregas sem fim" in pela_metade_dos_avais)
        conferir("(12/12) a página de estado antiga (`.delta-11/estado.html`) some na atualização (o painel a substituiu)", not (com_avais / ".delta-11/estado.html").exists())
        conferir("(12/12) `.delta-11/estado.html` não está mais na lista do que fica fora do git (uma instalação nova não a ignora)",
                 ".delta-11/estado.html" not in (novo / ".gitignore").read_text(encoding="utf-8").splitlines())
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
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(pessoal)], capture_output=True, text=True, env={**AMBIENTE, "DELTA11_PULSO_CONFIGURACAO_PESSOAL": str(casa / ".claude" / "settings.json")}, encoding="utf-8", errors="replace")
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
                                            text=True, env={**AMBIENTE, "CLAUDE_PROJECT_DIR": str(dito)}, encoding="utf-8", errors="replace").stdout
        feito = instalar("--atualizar", str(dito))
        so_no_mac("uma pasta instalada antes do tradutor (sem o programa nos comandos): o aviso de abertura diz que a trava barra tudo; "
                 "a atualização põe o claude-code na VERSAO e nos comandos",
                 sem_programa and "a trava barra tudo" in aviso_sem_programa and feito.returncode == 0
                 and json.loads((dito / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")).get("motor") == PROGRAMA
                 and all(c.endswith(".py " + PROGRAMA) for c in comandos_de(dito)))
        # O instalador no Windows: o que é função pura roda aqui (a instalação de verdade é provada num Windows por `provar-juncao-windows.py`, que a bateria roda no teste do GitHub, e no teste final)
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
        # A issue #20 (18/12): sem teclado, a pergunta do instalador saía com `EOFError`; agora sai a frase do que fazer, e nada se instala.
        class GavetaSemCercado:
            VERSAO_DO_CERCADO = "0.0.83"
            programa_do_cercado = staticmethod(lambda: None)

        def sem_teclado(_pergunta):
            raise EOFError
        dito = io.StringIO()
        with mock.patch.object(instalador, "gaveta_do_windows", return_value=GavetaSemCercado()), mock.patch.object(instalador.shutil, "which", side_effect=lambda nome: f"C:\\bin\\{nome}.exe"), \
                contextlib.redirect_stdout(dito):
            try:
                instalador.conferir_o_windows(perguntar=sem_teclado, rodar_programa=lambda argv, tempo=120: subprocess.CompletedProcess(argv, 0, "v24.15.0 2.1.400", ""))
                parou = False
            except SystemExit:
                parou = True
        conferir("(3W, #20) sem teclado, a pergunta do instalador no Windows não sai com `EOFError`: ele para, diz para abrir o PowerShell e responder, e nada se instala",
                 parou and "PowerShell" in dito.getvalue() and "Nada foi instalado" in dito.getvalue(), dito.getvalue()[-300:])
        fonte_do_teste = inspect.getsource(gavetas["windows"].teste_de_verdade_do_cercado)
        conferir("(3W, #20) no teste de verdade do cercado, o segredo de mentira mora numa pasta só dele, fora da árvore do produto (o `srt-win` marca a pasta de CIMA de cada "
                 "proibido; marcada, a pasta de cima do produto perdia a leitura dos atributos e o Node caía com `EPERM: lstat`), e a pasta dele também se apaga no fim",
                 'mkdtemp(prefix="delta11-segredo-")' in fonte_do_teste and 'cofre / "segredo"' in fonte_do_teste and 'base / "segredo"' not in fonte_do_teste
                 and "shutil.rmtree(cofre, ignore_errors=True)" in fonte_do_teste)
        erro_do_node = "Error: EPERM: operation not permitted, lstat 'C:\\\\Users\\\\dono\\\\Temp\\\\x'\n  errno: -4048,\n  code: 'EPERM',\n  syscall: 'lstat',\n  path: 'C:\\\\Users\\\\dono\\\\Temp\\\\x'\n"
        conferir("(3W, #20) quando um programa cai com `EPERM` dentro do cercado, o resultado traz as permissões do caminho recusado (o `icacls` dele); sem `EPERM`, nada a mais",
                 "C:\\Users\\dono\\Temp\\x" in gavetas["windows"].permissoes_do_caminho_recusado(erro_do_node) and gavetas["windows"].permissoes_do_caminho_recusado("NODE-OK") == "",
                 gavetas["windows"].permissoes_do_caminho_recusado(erro_do_node))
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
        cercado = tmp / "vazios-do-cercado"
        (cercado / ".agents").mkdir(parents=True)
        (cercado / "com-conteudo").write_text("do dono\n", encoding="utf-8")
        (cercado / "vazio-ja-existia").write_text("", encoding="utf-8")
        lugares = {"filesystem": {"denyWrite": [str(cercado / ".codex"), str(cercado / ".agents"), str(cercado / ".kilo")],
                                  "denyRead": [str(cercado / "com-conteudo"), str(cercado / "*.pem"), str(cercado / "vazio-ja-existia")]}}
        win_g = gavetas["windows"]
        ausentes = win_g.lugares_proibidos_ausentes(lugares)
        registro, primeiro = win_g.comecar_no_cercado(lugares)
        for nome in (".codex", ".kilo"):  # o que o `srt-win` faz enquanto roda: um arquivo vazio em cada lugar proibido que não existia
            (cercado / nome).write_text("", encoding="utf-8")
        _, segundo = win_g.comecar_no_cercado(lugares)  # um segundo comando, de outro agente, começa enquanto o primeiro roda
        vivos = {int(primeiro.split("-")[1])}
        saiu_o_primeiro = win_g.terminar_no_cercado(registro, primeiro, vivo=lambda numero: numero in vivos)
        ainda_segura = (cercado / ".codex").is_file()
        (cercado / ".kilo").write_text("alguém escreveu\n", encoding="utf-8")
        saiu_o_segundo = win_g.terminar_no_cercado(registro, segundo, vivo=lambda numero: numero in vivos)
        conferir("(3W) o arquivo vazio que o `srt-win` deixa num lugar proibido que não existia sai quando o ÚLTIMO comando do cercado termina (o `.codex` volta a não existir e a pasta pode nascer); com outro comando rodando ele fica e segura o lugar; o que já existia, o que tem conteúdo e o coringa ficam",
                 ausentes == [str(cercado / ".codex"), str(cercado / ".kilo")] and saiu_o_primeiro == [] and ainda_segura
                 and saiu_o_segundo == [str(cercado / ".codex")] and not (cercado / ".codex").exists() and (cercado / ".kilo").read_text(encoding="utf-8") == "alguém escreveu\n"
                 and (cercado / "vazio-ja-existia").exists() and (cercado / ".agents").is_dir() and not list(registro.glob("rodando-*")) and not (registro / "ausentes.json").exists())
        caiu = win_g.registro_dos_cercados(lugares)
        (caiu / "rodando-999999999-velho").write_text("", encoding="utf-8")  # um comando que caiu no meio (o processo morreu) não prende a limpeza
        (cercado / ".codex").write_text("", encoding="utf-8")
        (caiu / "ausentes.json").write_text(json.dumps([str(cercado / ".codex")]), encoding="utf-8")
        _, terceiro = win_g.comecar_no_cercado(lugares)
        conferir("(3W) a marca de um comando do cercado que caiu no meio não prende a limpeza: o próximo comando, ao terminar, apaga o vazio que ficou",
                 win_g.terminar_no_cercado(caiu, terceiro, vivo=lambda numero: False) == [str(cercado / ".codex")] and not list(caiu.glob("rodando-*")))
        shutil.rmtree(caiu, ignore_errors=True)  # o registro fica no temporário do usuário: o teste não deixa sobra
        # Windows direto: o que da gaveta do Windows roda também no Mac (listas, comandos, textos), provado sem um Windows.
        # O que chama o Windows de verdade se prova num Windows: a junção, por `provar-juncao-windows.py` (a bateria a roda no teste do GitHub); o cercado, à mão, por `provar-cercado-windows.py`.
        win = gavetas["windows"]
        mapa_win = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
        if platform.system() != "Windows":
            conferir("(3W) fora do Windows, o que chama o sistema recusa com `só roda no Windows`: processo, credencial e trava de arquivo",
                     all("só roda no Windows" in recusa_de(win, f, *a) for f, a in (("processo_existe", (1,)), ("nome_do_processo", (1,)), ("ancestral_chamado", ("claude",)),
                                                                                   ("inicio_do_processo", (1,)), ("ler_credencial", ("x",)), ("travar_arquivo", (None,)))))
        casa_de_mentira = Path("C:/Users/dono")
        proibidos_de_ler = [x.lower() for x in win.leitura_proibida(mapa_win, Path("C:/produto"), casa_de_mentira, {"APPDATA": "C:/Users/dono/AppData/Roaming", "LOCALAPPDATA": "C:/Users/dono/AppData/Local"})]
        plano_item_a_item = ["C:/Users/dono/.ssh", "C:/Users/dono/.aws", "C:/Users/dono/.azure", "C:/Users/dono/.config/gh", "C:/Users/dono/.docker", "C:/Users/dono/.npmrc",
                             "C:/Users/dono/.netrc", "C:/Users/dono/.gnupg", "C:/Users/dono/.claude", "C:/Users/dono/.codex", "C:/Users/dono/.delta-11",
                             "C:/Users/dono/.secretctl", "C:/produto/.delta-11/cofre", "C:/produto/.delta-11/teste-guardado", "C:/produto/.delta-11/leitor",
                             "C:/Users/dono/AppData/Local/Google/Chrome/User Data", "C:/Users/dono/AppData/Local/Microsoft/Edge/User Data", "C:/Users/dono/AppData/Roaming/Mozilla",
                             "C:/Users/dono/AppData/Local/BraveSoftware", "C:/Users/dono/AppData/Roaming/Microsoft/Credentials", "C:/Users/dono/AppData/Roaming/Microsoft/Protect",
                             "C:/Users/dono/AppData/Roaming/Microsoft/Vault", "C:/Users/dono/AppData/Local/Microsoft/Credentials", "C:/Users/dono/AppData/Local/Microsoft/Vault",
                             "C:/Users/dono/AppData/Roaming/Microsoft/Crypto", "C:/Users/dono/AppData/Roaming/Microsoft/SystemCertificates", "C:/Users/dono/NTUSER.DAT*"]
        faltam = [x for x in plano_item_a_item if win.como_windows(x).lower() not in proibidos_de_ler]
        conferir("(3W) a lista de proibidos para ler é completa, item por item: .ssh, .aws, .azure, gh, .docker, .npmrc, .netrc, .gnupg, .claude, .codex, .delta-11, "
                 f"os navegadores, as lojas de senhas do Windows e o cofre{' (faltam: ' + str(faltam) + ')' if faltam else ''}", not faltam)
        produto_win = Path("C:/produto")
        protegidos = win.gravacao_proibida(mapa_win, produto_win)
        nomes_protegidos = {win.como_windows(p).lower() for p in protegidos}
        conferir("(3W) o que o terminal não grava no Windows: .git, .claude, .delta-11 e as portas dos programas (.codex, AGENTS.md)",
                 all(win.como_windows(produto_win / n).lower() in nomes_protegidos for n in (".git", ".claude", ".delta-11", ".codex", "AGENTS.md", "CLAUDE.md")))
        alvo_do_meio = [produto_win / ".git", produto_win / "pacote" / "interno" / ".claude"]
        conferir("(3W) as pastas do meio do caminho até cada proteção: `pacote` e `pacote\\interno`, sem a raiz e sem a própria proteção",
                 {m.name for m in win.pastas_do_meio(produto_win, alvo_do_meio)} == {"pacote", "interno"} and win.pastas_do_meio(produto_win, [produto_win / ".git"]) == [])
        ausente = lambda caminho: Path(caminho).name != "ausente"
        comandos = win.comandos_da_tranca(produto_win, alvo_do_meio + [produto_win / "ausente"], existe=ausente)
        textos = [" ".join(c) for c in comandos]
        conferir("(3W) a tranca do #840 (camada 1): proibição explícita de apagar e renomear para a conta do cercado SÓ nas proteções (a raiz e as pastas do meio não levam: "
                 "a rodada 5 mediu que travariam as pastas filhas e o `npm install`); o que não existe fica de fora",
                 all(c[0] == "icacls" and c[2] == "/deny" for c in comandos) and len(comandos) == 2
                 and any(t.endswith(".git /deny srt-sandbox:(OI)(CI)(DE,DC)") for t in textos) and any(t.endswith(".claude /deny srt-sandbox:(OI)(CI)(DE,DC)") for t in textos)
                 and not any(t.endswith("pacote /deny srt-sandbox:(DE)") or t.endswith("produto /deny srt-sandbox:(DE)") for t in textos) and not any("ausente" in t for t in textos))
        a_segurar = win.pastas_a_segurar([produto_win / ".git", produto_win / "CLAUDE.md", produto_win / "pacote" / "interno" / ".claude", produto_win / "ausente"],
                                         existe=ausente, e_pasta=lambda caminho: Path(caminho).suffix == "" and Path(caminho).name != "CLAUDE.md")
        conferir("(3W) as alças abertas (a tranca sem permissão): só as proteções que existem e são PASTAS (não o arquivo, não o que falta)",
                 {win.como_windows(p).lower() for p in a_segurar} == {win.como_windows(produto_win / ".git").lower(), win.como_windows(produto_win / "pacote" / "interno" / ".claude").lower()}
                 and win.soltar_pastas() == 0)
        configuracao_win = win.configuracao_do_cercado(mapa_win, produto_win, produto_win / win.PASTA_TEMPORARIA, dominios=["registry.npmjs.org"], casa=casa_de_mentira)
        escrita = [x.lower() for x in configuracao_win["filesystem"]["allowWrite"]]
        conferir("(3W) o cercado do Windows grava na pasta e no temporário, não grava em .git/.delta-11/.claude e nas portas, e só fala com os domínios dados",
                 win.como_windows(produto_win).lower() in escrita and win.como_windows(produto_win / win.PASTA_TEMPORARIA).lower() in escrita
                 and all(win.como_windows(produto_win / n).lower() in [x.lower() for x in configuracao_win["filesystem"]["denyWrite"]] for n in (".git", ".delta-11", ".claude", ".codex"))
                 and configuracao_win["network"]["allowedDomains"] == ["registry.npmjs.org"] and "windows" not in configuracao_win)
        de_olhar = win.configuracao_do_cercado(mapa_win, produto_win, produto_win / win.PASTA_TEMPORARIA, dominios=[], casa=casa_de_mentira, olhar=True)["filesystem"]
        conferir("(3W) o cercado de olhar (o terminal vigiado) lê a pasta do produto e não a grava: sem a leitura, a conta do cercado nem começa nela",
                 [x.lower() for x in de_olhar["allowRead"]] == [win.como_windows(produto_win).lower()] and win.como_windows(produto_win).lower() not in [x.lower() for x in de_olhar["allowWrite"]]
                 and [] == win.configuracao_do_cercado(mapa_win, produto_win, produto_win / win.PASTA_TEMPORARIA, dominios=[], casa=casa_de_mentira)["filesystem"]["allowRead"])
        # Windows 11 de verdade (15/12): cada proibição de leitura na casa do dono custava minutos (o `srt-win` marca também a pasta de cima, a casa inteira).
        dono = "S-1-5-21-1-2-3-1001"
        fechado = f"O:{dono}D:AI(A;OICIID;FA;;;SY)(A;OICIID;FA;;;BA)(A;OICIID;FA;;;{dono})"
        casos_de_sddl = {fechado: True, fechado + "(A;;0x100020;;;S-1-15-3-65536-5)": True, fechado + "(D;OICI;DC;;;S-1-5-21-1-2-3-1006)": True,
                         fechado + "(A;OICI;FR;;;BU)": False, fechado + "(A;;FR;;;WD)": False, fechado + "(A;;FR;;;AU)": False, fechado + "(A;ID;FR;;;S-1-5-21-1-2-3-1005)": False,
                         fechado.replace(f"O:{dono}", "O:S-1-5-21-1-2-3-1006"): False, f"O:{dono}": False, f"O:{dono}D:NO_ACCESS_CONTROL": False, "": False,
                         fechado + '(XA;;FR;;;BU;(Member_of {SID(BA)}))': False}
        errados_de_sddl = [s for s, deve in casos_de_sddl.items() if win.so_o_dono_alcanca(s, dono) != deve]
        conferir(f"(3W) a leitura das permissões: só o dono, o sistema e os administradores = fechado para o cercado; qualquer outra conta, ou dúvida = aberto{' (erram: ' + str(errados_de_sddl) + ')' if errados_de_sddl else ''}", not errados_de_sddl)
        do_administrador = "O:LAD:(A;OICIID;FA;;;SY)(A;OICIID;FA;;;BA)(A;OICIID;FA;;;OW)"  # a máquina Windows do GitHub (16/12): o dono é o Administrador embutido
        conferir("(3W) o Administrador embutido se reconhece pelo apelido `LA` do texto SDDL, só quando o dono é ele; outro dono com o mesmo texto = aberto",
                 win.so_o_dono_alcanca(do_administrador, {"S-1-5-21-1-2-3-500", "LA"}) and not win.so_o_dono_alcanca(do_administrador, dono)
                 and not win.so_o_dono_alcanca(do_administrador, "S-1-5-21-1-2-3-500") and not win.so_o_dono_alcanca(do_administrador, set()))
        lista_da_casa = ["C:\\Users\\dono\\.claude", "C:\\Users\\dono\\aberta", "C:\\Users\\dono\\produto\\.delta-11\\cofre", "C:\\Users\\dono\\cache\\segredo", "D:\\fora\\segredo"]
        sem_redundancia = lambda perfil: win.sem_o_que_ja_esta_fechado(lista_da_casa, Path("C:/Users/dono/produto"), ["C:\\Users\\dono\\produto", "C:\\Users\\dono\\cache"],
                                                                       Path("C:/Users/dono"), {}, fechado=lambda item: "aberta" not in item, perfil_aberto=lambda: perfil)
        conferir("(3W) a proibição que só repetiria o que o Windows já fecha sai da lista; ficam a que está aberta, a de dentro do produto, a de dentro de uma pasta liberada e a de fora da casa",
                 sem_redundancia(False) == lista_da_casa[1:])
        conferir("(3W) com a leitura do perfil liberada ao cercado (ou sem saber), nenhuma proibição sai da lista", sem_redundancia(True) == lista_da_casa)
        conferir("(3W) com o cercado reserva (o `mxc`, que roda como o próprio dono e lê tudo o que não está na lista), nenhuma proibição sai da lista: tirar seria abrir as senhas",
                 win.sem_o_que_ja_esta_fechado(lista_da_casa, Path("C:/Users/dono/produto"), [], Path("C:/Users/dono"), {}, fechado=lambda item: True,
                                               perfil_aberto=lambda: False, cercado="mxc") == lista_da_casa)
        conferir("(3W) o PowerShell do cercado começa na pasta do produto por uma unidade própria quando não alcança as pastas de cima",
                 "New-PSDrive" in win.preambulo_do_ambiente(Path("C:/produto/t")) and "[Environment]::CurrentDirectory" in win.preambulo_do_ambiente(Path("C:/produto/t")))
        conferir("(3W) o git do cercado aceita o produto de outro dono (o `safe.directory` vai só pelo ambiente dos comandos do cercado)",
                 "GIT_CONFIG_KEY_0='safe.directory'" in win.preambulo_do_ambiente(Path("C:/produto/t")))
        com_o_armazem = win.preambulo_do_ambiente(Path("C:/produto/t"), armazem=Path("C:/Users/dono/.delta-11-armazem-de-bibliotecas"))
        conferir("(3W, armazém) o comando do cercado recebe o endereço do armazém das bibliotecas (o cercado entrega um ambiente novo: sem isso o pnpm guardaria noutro lugar), "
                 "com a aspa do nome da pasta protegida; sem armazém, nada sobre o pnpm",
                 "$env:PNPM_CONFIG_STORE_DIR='C:\\Users\\dono\\.delta-11-armazem-de-bibliotecas'; " in com_o_armazem
                 and "$env:PNPM_CONFIG_CACHE_DIR='C:\\Users\\dono\\.delta-11-armazem-de-bibliotecas\\memoria-do-pnpm'; " in com_o_armazem
                 and "PNPM_CONFIG_CACHE_DIR" not in win.preambulo_do_ambiente(Path("C:/produto/t"))
                 and "PNPM_CONFIG_STORE_DIR" not in win.preambulo_do_ambiente(Path("C:/produto/t"))
                 and "PNPM_CONFIG_STORE_DIR='C:\\Users\\d''ono\\a'; " in win.preambulo_do_ambiente(Path("C:/produto/t"), armazem=Path("C:/Users/d'ono/a")), com_o_armazem)
        # A leitura que a conta do cercado precisa (o Windows 11 de um cliente): os programas que moram na casa e o caminho até o produto, e nada mais.
        casa_w = "C:\\Users\\dono"
        programas_w = win.pastas_dos_programas(
            [casa_w + "\\AppData\\Local\\Microsoft\\WinGet\\Packages\\OpenJS.NodeJS\\node-v24\\node.exe", casa_w + "\\AppData\\Local\\Microsoft\\WindowsApps\\python.exe",
             "C:\\Program Files\\Python312\\python.exe"], [casa_w + "\\AppData\\Local\\Programs\\Python\\Python3.12"],
            casa_w + "\\AppData\\Local\\Programs\\Git\\cmd\\git.exe", casa_w + "\\AppData\\Roaming\\npm\\node_modules\\@anthropic-ai\\sandbox-runtime\\dist\\cli.js")
        conferir("(3W) as pastas dos programas: a do Node, a do Python (com ponto no nome), a raiz do git e a do pacote do cercado; o atalho da loja fica de fora",
                 [str(pasta) for pasta in programas_w] == [casa_w + "\\AppData\\Local\\Microsoft\\WinGet\\Packages\\OpenJS.NodeJS\\node-v24", "C:\\Program Files\\Python312",
                                                           casa_w + "\\AppData\\Local\\Programs\\Python\\Python3.12", casa_w + "\\AppData\\Local\\Programs\\Git",
                                                           casa_w + "\\AppData\\Roaming\\npm\\node_modules\\@anthropic-ai\\sandbox-runtime"], [str(pasta) for pasta in programas_w])
        proibidos_w = win.leitura_proibida(mapa, None, Path(casa_w), {})
        comandos_w, recusados_w = win.comandos_da_leitura_do_cercado(casa_w, programas_w, [casa_w + "\\projetos\\meu produto"], proibidos_w)
        dados_w = {c[1]: c[3] for c in comandos_w}
        conferir("(3W) cada programa da casa recebe ler e rodar (com herança); o que está fora da casa não recebe nada",
                 dados_w.get(casa_w + "\\AppData\\Local\\Programs\\Git") == "srt-sandbox:(OI)(CI)RX" and "C:\\Program Files\\Python312" not in dados_w
                 and dados_w.get(casa_w + "\\AppData\\Roaming\\npm\\node_modules\\@anthropic-ai\\sandbox-runtime") == "srt-sandbox:(OI)(CI)RX", comandos_w)
        conferir("(3W) cada pasta do caminho (até o produto e até os programas) recebe só os atributos, sem herança; a casa nunca recebe nada",
                 dados_w.get(casa_w + "\\projetos") == "srt-sandbox:(RA)" and dados_w.get(casa_w + "\\AppData") == "srt-sandbox:(RA)"
                 and dados_w.get(casa_w + "\\AppData\\Local\\Microsoft") == "srt-sandbox:(RA)" and casa_w not in dados_w
                 and all(c[3] in ("srt-sandbox:(RA)", "srt-sandbox:(OI)(CI)RX") and c[2] == "/grant" for c in comandos_w) and not recusados_w, (comandos_w, recusados_w))
        _, recusados_casa = win.comandos_da_leitura_do_cercado(casa_w, [casa_w, casa_w + "\\.claude\\ferramenta", casa_w + "\\AppData\\Roaming\\Microsoft"], [], proibidos_w)
        conferir("(3W) nunca se dá leitura à casa inteira, a um lugar proibido nem a uma pasta que guarda um (as senhas do Windows ficam em AppData\\Roaming\\Microsoft)",
                 len(recusados_casa) == 3, recusados_casa)
        comandos_coringa, recusados_coringa = win.comandos_da_leitura_do_cercado(casa_w, [casa_w + "\\AppData\\Local\\Microsoft\\Windows\\Ferramenta"], [], proibidos_w)
        conferir("(3W) a pasta de cima de um proibido com coringa (o UsrClass.dat*) não recebe nem os atributos: senão ela voltaria à lista e custaria uma marca inteira",
                 all(c[1] != casa_w + "\\AppData\\Local\\Microsoft\\Windows" for c in comandos_coringa) and any("Microsoft\\Windows (" in r for r in recusados_coringa),
                 (comandos_coringa, recusados_coringa))
        duas_vezes = tmp / "junta-duas-vezes"
        (duas_vezes / ".claude").mkdir(parents=True)
        contar = lambda: [len([h for g in grupos for h in g["hooks"]]) for _, grupos in sorted(json.loads((duas_vezes / ".claude" / "settings.json").read_text(encoding="utf-8"))["hooks"].items())]
        avisos_de_antes = list(instalador.avisos)
        instalador.juntar_configuracao(duas_vezes)
        ganchos_da_primeira = contar()
        instalador.juntar_configuracao(duas_vezes)
        instalador.avisos[:] = avisos_de_antes
        conferir("(3W) atualizar não duplica os ganchos do próprio Delta-11 (no Windows o caminho deles tem barra invertida), nem guarda a própria configuração como se fosse de outro sistema",
                 sum(ganchos_da_primeira) > 0 and contar() == ganchos_da_primeira and not (duas_vezes / ".claude" / "settings.json.antes-do-delta-11").exists())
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
        import types
        com_espaco = '"C:\\Program Files\\Python312\\python.exe"'
        gaveta_de_mentira = types.SimpleNamespace(comando_do_python=lambda: com_espaco)
        # Junção do Windows: o Codex (hooks.json com `commandWindows`, config.toml com o Python escrito como texto do TOML)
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
        vigia = win.comando_do_vigia("claude-code", "trava.py", Path("C:/Meus Produtos/loja"), python="C:\\Python312\\python.exe")
        conferir("(3W) o comando de cada vigia leva o caminho completo do Python e da pasta (sem `$CLAUDE_PROJECT_DIR` nem `python3`), e o programa dito no fim; o do Codex vale para o `commandWindows`",
                 vigia == 'C:\\Python312\\python.exe -B "C:\\Meus Produtos\\loja\\.claude\\hooks\\delta-11\\trava.py" claude-code' and "python3" not in vigia and "$" not in vigia
                 and win.comando_do_codex_no_windows("trava.py", "C:/p", "py").endswith(" codex"))
        conferir("(3W) o Python no Windows é o caminho completo de quem instalou (nunca `python3`, que lá abre a loja da Microsoft)", win.comando_do_python().strip('"') == sys.executable and win.comando_do_python() != "python3")
        # Etapa 1 — Codex: a porta, a configuração dele, a versão mínima, os vigias de fora e a impressão digital.
        versao_do_produto = json.loads((novo / ".delta-11/motor/VERSAO").read_text(encoding="utf-8"))
        id_novo = versao_do_produto["id"]
        modelos_do_codex = sorted((novo / ".codex" / "agents").glob("*.toml"))
        hooks_do_codex = json.loads((novo / ".codex/hooks.json").read_text(encoding="utf-8")) if (novo / ".codex/hooks.json").is_file() else {}
        config_do_codex = tomllib.loads((novo / ".codex/config.toml").read_text(encoding="utf-8")) if (novo / ".codex/config.toml").is_file() else {}
        comandos_do_codex = [h["command"] for grupos in hooks_do_codex.get("hooks", {}).values() for g in grupos for h in g["hooks"]]
        conferir("a porta do Codex: .codex/ tem hooks.json, config.toml e os 18 agentes, sem marca de modelo esquecida",
                 len(modelos_do_codex) == 18 and bool(hooks_do_codex) and bool(config_do_codex)
                 and not any("{{" in (novo / ".codex" / a).read_text(encoding="utf-8") for a in ["hooks.json", "config.toml", *(f"agents/{m.name}" for m in modelos_do_codex)]))
        # Os números vêm do arquivo modelo (`porta-de-entrada/codex/hooks.json`): 7 eventos e 11 comandos (com `UserPromptSubmit` e `Stop`, do vigia dos defeitos).
        modelo_do_hooks = json.loads((MOTOR / "porta-de-entrada" / "codex" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        comandos_do_modelo = [h["command"] for grupos in modelo_do_hooks.values() for g in grupos for h in g["hooks"]]
        conferir("o hooks.json do Codex chama os vigias do produto pelo caminho dele, com o programa codex no fim, e tem os sete eventos (11 comandos, como o arquivo modelo)",
                 set(hooks_do_codex.get("hooks", {})) == {"PreToolUse", "PostToolUse", "SessionStart", "SubagentStart", "SubagentStop", "UserPromptSubmit", "Stop"}
                 and set(hooks_do_codex["hooks"]) == set(modelo_do_hooks) and len(modelo_do_hooks) == 7 and len(comandos_do_modelo) == 11
                 and all(c.endswith(" codex") and (novo / ".claude/hooks/delta-11").as_posix() in c for c in comandos_do_codex) and len(comandos_do_codex) == len(comandos_do_modelo) == 11)
        def para_na_falha(hooks: dict) -> set:
            return {(evento, re.search(r"delta-11/([\w-]+\.py)", h["command"]).group(1)) for evento, grupos in hooks.items() for g in grupos for h in g["hooks"]
                    if h.get("onFailure") == "block" and "delta-11/" in h["command"]}
        def eventos_do_vigia(hooks: dict, programa: str) -> dict:
            return {evento: [g for g in grupos if any(programa in h["command"] for h in g["hooks"])] for evento, grupos in hooks.items() if any(programa in h["command"] for g in grupos for h in g["hooks"])}
        defeitos_instalado = eventos_do_vigia(hooks_do_codex["hooks"], "defeitos_do_delta_11.py")
        conferir("(12/12) o hooks.json instalado mantém `onFailure: block` só na trava (PreToolUse) e na `situacao.py` (SessionStart): os outros vigias não prendem a ação se quebrarem",
                 para_na_falha(hooks_do_codex["hooks"]) == {("PreToolUse", "trava.py"), ("SessionStart", "situacao.py")} == para_na_falha(modelo_do_hooks))
        conferir("(12/12) o hooks.json instalado tem `defeitos_do_delta_11.py` em SessionStart, UserPromptSubmit e Stop (os dois últimos sem matcher), sem `onFailure`",
                 set(defeitos_instalado) == {"SessionStart", "UserPromptSubmit", "Stop"} and all("matcher" not in g for e in ("UserPromptSubmit", "Stop") for g in defeitos_instalado[e])
                 and all("onFailure" not in h for grupos in defeitos_instalado.values() for g in grupos for h in g["hooks"] if "defeitos_do_delta_11.py" in h["command"]))
        servidor_do_codex = config_do_codex.get("mcp_servers", {}).get("delta11", {})
        conferir("o config.toml do Codex liga o servidor do Delta-11 (com carimbo, aprovado), o terminal do Codex desligado, a V2 dos agentes (sem `max_depth`: ele saiu de propósito) e o ATLAS na conversa principal",
                 servidor_do_codex.get("cwd") == novo.as_posix() and servidor_do_codex.get("default_tools_approval_mode") == "approve"
                 and servidor_do_codex["args"][-1] == "--carimbo" and servidor_do_codex["args"][2] == (novo / ".claude/hooks/delta-11/servidor-mcp.py").as_posix()
                 and config_do_codex["features"] == {"multi_agent_v2": True, "shell_tool": False} and "max_depth" not in config_do_codex.get("agents", {}) and config_do_codex.get("agents") == {"max_concurrent_threads_per_session": 6}
                 and "ATLAS" in config_do_codex["developer_instructions"] and "/hooks" in config_do_codex["developer_instructions"])
        conferir("cada agente do Codex tem name, description, a página, o esforço e o terminal do Codex desligado",
                 all((lambda d: d["name"] == m.stem and d["description"] and d["developer_instructions"] and d["features"] == {"shell_tool": False} and d["model_reasoning_effort"] in ("high", "medium"))
                     (tomllib.loads(m.read_text(encoding="utf-8"))) for m in modelos_do_codex))
        conferir(".codex/ fica fora do git (tem o caminho desta pasta)", subprocess.run(["git", "-C", str(novo), "check-ignore", "-q", ".codex/config.toml"], env=AMBIENTE).returncode == 0
                 and subprocess.run(["git", "-C", str(novo), "ls-files", ".codex"], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace").stdout.strip() == "")
        foto_do_novo = Path(CASA_DE_MENTIRA) / ".delta-11" / "registro" / id_novo
        comparar_novo = subprocess.run([sys.executable, "-B", str(novo / ".claude/hooks/delta-11/impressao_digital.py"), "--comparar", str(novo)], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
        conferir("a instalação grava a impressão digital fora da pasta (na casa, permissão 600), e a comparação logo depois diz que nada mudou",
                 foto_do_novo.is_file() and (no_windows or stat.S_IMODE(foto_do_novo.stat().st_mode) == 0o600) and comparar_novo.returncode == 0 and "Nada mudou" in comparar_novo.stdout and not (Path.home() / ".delta-11" / "registro" / id_novo).exists())
        conferir("a instalação padrão não diz os passos do Codex (o Codex está no backlog: eles só saem com `--portas codex`)", "confia nela" not in saida_da_primeira_instalacao and "/hooks" not in saida_da_primeira_instalacao)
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
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(pasta_velha)], capture_output=True, text=True, env=velho, encoding="utf-8", errors="replace")
        conferir("a instalação padrão com um Codex mais velho que o 0.175.0 instala e avisa, com o comando de atualizar (que é do dono)",
                 feito.returncode == 0 and "0.162.1" in feito.stdout and "0.175.0" in feito.stdout and "npm install -g @openai/codex@latest" in feito.stdout and "do dono" in feito.stdout)
        pedida = tmp / "produto-com-porta-pedida-e-codex-velho"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,codex", str(pedida)], capture_output=True, text=True, env=velho, encoding="utf-8", errors="replace")
        conferir("com a porta do Codex pedida e um Codex mais velho: recusa, diz como atualizar, e não cria a pasta", feito.returncode != 0 and "0.162.1" in feito.stdout and not pedida.exists())
        for versao_velha, onde in (("0.174.9", "produto-com-codex-0-174"), ("0.170.0", "produto-com-codex-0-170")):
            feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(tmp / onde)], capture_output=True, text=True, env=codex_de_mentira(versao_velha), encoding="utf-8", errors="replace")
            conferir(f"a instalação padrão com o Codex {versao_velha} (velho: o mínimo agora é o 0.175.0) instala, avisa da versão e diz 0.175.0",
                     feito.returncode == 0 and versao_velha in feito.stdout and "0.175.0 ou mais" in feito.stdout and "npm install -g @openai/codex@latest" in feito.stdout)
            feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,codex", str(tmp / (onde + "-pedida"))], capture_output=True, text=True, env=codex_de_mentira(versao_velha), encoding="utf-8", errors="replace")
            conferir(f"com a porta do Codex pedida e o Codex {versao_velha}: recusa, diz 0.175.0 e não cria a pasta",
                     feito.returncode != 0 and versao_velha in feito.stdout and "0.175.0" in feito.stdout and not (tmp / (onde + "-pedida")).exists())
        certo = codex_de_mentira("0.175.0")
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,codex", str(pedida)], capture_output=True, text=True, env=certo, encoding="utf-8", errors="replace")
        conferir("com o Codex 0.175.0 e a porta pedida: instala sem aviso de versão e diz os dois passos únicos do Codex (confiar na pasta, aprovar em /hooks)",
                 feito.returncode == 0 and "foi conferido na" not in feito.stdout and "confia nela" in feito.stdout and "/hooks" in feito.stdout)
        # Vigias de fora que casam tudo: só avisa.
        (Path(CASA_DE_MENTIRA) / ".codex").mkdir(exist_ok=True)
        (Path(CASA_DE_MENTIRA) / ".codex" / "hooks.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "true"}]}]}}), encoding="utf-8")
        (Path(CASA_DE_MENTIRA) / "etc-codex").mkdir(exist_ok=True)
        (Path(CASA_DE_MENTIRA) / "etc-codex" / "hooks.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "true"}]}]}}), encoding="utf-8")
        com_vigia_de_fora = tmp / "produto-com-vigia-de-fora"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code,codex", str(com_vigia_de_fora)], capture_output=True, text=True, env=certo, encoding="utf-8", errors="replace")
        conferir("com a porta do Codex pedida, um vigia global do usuário que casa com tudo: o instalador avisa (o de sistema que casa só com `Bash`, não)",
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
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(do_dono)], capture_output=True, text=True, env=certo, encoding="utf-8", errors="replace")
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
        vigias_do_dono_juntos = [h for grupos in hooks_juntos["hooks"].values() for g in grupos for h in g["hooks"]]
        conferir("(12/12) a junção com o `hooks.json` do dono: a trava e a `situacao.py` entram com `onFailure: block`, os outros vigias sem; o vigia do dono fica como era (sem `onFailure`)",
                 para_na_falha(hooks_juntos["hooks"]) == {("PreToolUse", "trava.py"), ("SessionStart", "situacao.py")}
                 and any(h == {"type": "command", "command": "echo do-dono"} for h in vigias_do_dono_juntos))
        defeitos_juntos = eventos_do_vigia(hooks_juntos["hooks"], "defeitos_do_delta_11.py")
        conferir("(12/12) a junção com o `hooks.json` do dono: `defeitos_do_delta_11.py` entra em SessionStart, UserPromptSubmit e Stop (os dois últimos sem matcher), e o PreToolUse do dono continua ao lado da trava",
                 set(defeitos_juntos) == {"SessionStart", "UserPromptSubmit", "Stop"} and all("matcher" not in g for e in ("UserPromptSubmit", "Stop") for g in defeitos_juntos[e])
                 and len(hooks_juntos["hooks"]["PreToolUse"]) == 2)
        # (12/12, achado na prova com o Codex de verdade) O config.toml que um Delta-11 anterior escreveu não é do dono: a chave que a versão nova tirou
        # (`max_depth`) não pode sobreviver à atualização. Três jeitos: o arquivo antigo do Delta-11 sozinho; ele com uma chave do dono fora das marcas;
        # e um já juntado cuja "cópia do dono" guardada é, ela mesma, um arquivo antigo do Delta-11.
        antigo_do_delta = ("# delta-11 v7: escrito pelo instalador do motor; o --atualizar o troca (o que o dono já tinha fora destas marcas é mantido).\n"
                           "# BEGIN delta-11\ndeveloper_instructions = \"velho\"\n\n[agents]\nmax_depth = 3\nmax_concurrent_threads_per_session = 6\n# END delta-11\n")
        juntado_antigo = ("# delta-11 v7: a configuração do Delta-11 juntada com a que a pasta já tinha (a cópia original está em .delta-11/motor/instrucoes-anteriores/); o --atualizar a refaz.\n"
                          "developer_instructions = \"velho\"\n\n[agents]\nmax_depth = 3\n")
        for nome_da_pasta, config_antigo, copia_guardada, chave_do_dono in (("produto-com-config-antigo-do-delta", antigo_do_delta, None, False),
                                                                            ("produto-com-config-antigo-e-chave-fora-das-marcas", antigo_do_delta + 'model = "do-dono"\n', None, True),
                                                                            ("produto-com-config-juntado-de-copia-do-delta", juntado_antigo, antigo_do_delta, False)):
            antigo = tmp / nome_da_pasta
            if copia_guardada:  # o juntado só existe num produto com o v7 já instalado: instala, põe o config antigo e a cópia, e atualiza
                # (13/12: o caso instalava do zero numa pasta com `.delta-11/` sem a marca do v7, e o instalador a recusava como v6)
                feito = subprocess.run([sys.executable, "-B", str(INSTALAR), str(antigo)], capture_output=True, text=True, env=certo, encoding="utf-8", errors="replace")
                (antigo / ".delta-11" / "motor" / "instrucoes-anteriores").mkdir(parents=True, exist_ok=True)
                (antigo / ".delta-11" / "motor" / "instrucoes-anteriores" / "codex-config.toml").write_text(copia_guardada, encoding="utf-8")
            (antigo / ".codex").mkdir(parents=True, exist_ok=True)
            (antigo / ".codex" / "config.toml").write_text(config_antigo, encoding="utf-8")
            feito = subprocess.run([sys.executable, "-B", str(INSTALAR), *(("--atualizar",) if copia_guardada else ()), str(antigo)],
                                   capture_output=True, text=True, env=certo, encoding="utf-8", errors="replace")
            texto_novo = (antigo / ".codex" / "config.toml").read_text(encoding="utf-8") if (antigo / ".codex" / "config.toml").is_file() else ""
            lido = tomllib.loads(texto_novo) if texto_novo else {}
            conferir(f"(12/12) {nome_da_pasta}: o que um Delta-11 anterior escreveu no config.toml sai (sem `max_depth`, as instruções novas), e o do dono fica",
                     feito.returncode == 0 and "max_depth" not in lido.get("agents", {}) and lido.get("developer_instructions") != "velho"
                     and lido.get("agents", {}).get("max_concurrent_threads_per_session") == 6
                     and (lido.get("model") == "do-dono") == chave_do_dono
                     and ("juntada" in texto_novo.splitlines()[0]) == chave_do_dono)
        # `approval_policy = "untrusted"` no config do dono: o Codex aposentou esse jeito; o aviso (só com a porta do Codex pedida) manda rodar `codex doctor`.
        for nome_da_pasta, config_do_dono, portas_pedidas, deve_avisar in (("produto-com-untrusted", 'approval_policy = "untrusted"\n', ("--portas", "claude-code,codex"), True),
                                                                        ("produto-sem-untrusted", 'approval_policy = "on-request"\n', ("--portas", "claude-code,codex"), False),
                                                                        ("produto-com-untrusted-sem-a-porta-pedida", 'approval_policy = "untrusted"\n', (), False)):
            com_politica = tmp / nome_da_pasta
            (com_politica / ".codex").mkdir(parents=True)
            (com_politica / ".codex" / "config.toml").write_text(config_do_dono, encoding="utf-8")
            feito = subprocess.run([sys.executable, "-B", str(INSTALAR), *portas_pedidas, str(com_politica)], capture_output=True, text=True, env=certo, encoding="utf-8", errors="replace")
            avisou = "approval_policy" in feito.stdout and "codex doctor" in feito.stdout
            conferir(f"(12/12) {'com' if 'com-untrusted' in nome_da_pasta else 'sem'} `approval_policy = \"untrusted\"` no config do dono"
                     f"{' e sem pedir a porta do Codex' if not portas_pedidas else ' e com a porta do Codex pedida'}: "
                     f"{'o aviso sai e cita `codex doctor`' if deve_avisar else 'o aviso não sai'}",
                     feito.returncode == 0 and avisou == deve_avisar and (deve_avisar or "codex doctor" not in feito.stdout))
        antes_da_atualizacao = ((do_dono / ".codex/config.toml").read_text(encoding="utf-8"), (do_dono / ".codex/hooks.json").read_text(encoding="utf-8"), sorted(a.name for a in guardados.iterdir()))
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--atualizar", str(do_dono)], capture_output=True, text=True, env=certo, encoding="utf-8", errors="replace")
        depois_da_atualizacao = ((do_dono / ".codex/config.toml").read_text(encoding="utf-8"), (do_dono / ".codex/hooks.json").read_text(encoding="utf-8"), sorted(a.name for a in guardados.iterdir()))
        comparar_dono = subprocess.run([sys.executable, "-B", str(do_dono / ".claude/hooks/delta-11/impressao_digital.py"), "--comparar", str(do_dono)], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
        conferir("a atualização não duplica vigias, não guarda cópia de novo, deixa o config.toml igual e regrava a impressão digital (nada mudou depois dela)",
                 feito.returncode == 0 and antes_da_atualizacao == depois_da_atualizacao and comparar_dono.returncode == 0)
        # Só a porta do Claude Code: nada do Codex.
        so_claude = tmp / "produto-so-do-claude"
        feito = subprocess.run([sys.executable, "-B", str(INSTALAR), "--portas", "claude-code", str(so_claude)], capture_output=True, text=True, env=certo, encoding="utf-8", errors="replace")
        id_so_claude = json.loads((so_claude / ".delta-11/motor/VERSAO").read_text(encoding="utf-8"))["id"] if (so_claude / ".delta-11/motor/VERSAO").is_file() else "?"
        # A foto da impressão digital: no Mac só quem tem a porta do Codex a ganha; no Windows ela vale para o produto de qualquer programa (a terceira camada do `#840`).
        tem_a_foto = (Path(CASA_DE_MENTIRA) / ".delta-11" / "registro" / id_so_claude).exists()
        conferir("com só a porta do Claude Code, o instalador não escreve .codex/, "
                 + ("grava a impressão digital (no Windows ela vale para o produto de qualquer programa)" if no_windows else "não grava impressão digital") + " e não fala do Codex",
                 feito.returncode == 0 and not (so_claude / ".codex").exists() and tem_a_foto == no_windows and "/hooks" not in feito.stdout
                 and "Codex" not in feito.stdout)
        conferir("o AGENTS.md neutro do produto diz a página do ATLAS no Codex e o que fazer sem o aviso de abertura", ".codex/config.toml" in agents_md and "/hooks" in agents_md)
        # O Linux entra (05/12); o WSL continua fora. O instalador, com o sistema simulado (a detecção de verdade, `sistemas.qual`, com o núcleo e o ambiente de cada
        # caso), recusa o WSL1 e o WSL2 antes de mexer em qualquer coisa; no Linux, sem a caixa de areia (o bubblewrap), para e diz o comando. Código 1, e a pasta nem nasce.
        def instalar_simulando(sistema_do_python: str, kernel: str, ambiente_do_caso: dict, pasta: Path) -> tuple[int, str]:
            """O `main()` do instalador, no mesmo processo, num computador de mentira: (código de saída, o que ele disse)."""
            sistema_de_verdade = instalador.sistemas_do_motor
            gaveta_sem_caixa = type("LinuxSemCaixa", (), {"SEM_BWRAP": "falta o bubblewrap (`bwrap`)", "motivo_sem_caixa": staticmethod(lambda: "falta o bubblewrap (`bwrap`)")})
            instalador.sistemas_do_motor = lambda: type("Simulado", (), {"qual": staticmethod(lambda: sistemas.qual(sistema_do_python, kernel, ambiente_do_caso)),
                                                                          "carregar": staticmethod(lambda nome: gaveta_sem_caixa)})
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
        conferir("Linux sem o bubblewrap: o instalador para antes de mexer em qualquer coisa, diz que precisa da caixa de areia e o que falta, sai com 1 e a pasta não é criada",
                 codigo_linux == 1 and "no Linux, o Delta-11 precisa da caixa de areia antes de instalar: falta o bubblewrap" in fala_linux and "Nada foi instalado" in fala_linux
                 and not no_linux_puro.exists())
        codigo_wsl2, fala_wsl2 = instalar_simulando("Linux", wsl2, {}, no_wsl_2)
        conferir("WSL2: o instalador recusa, diz que no Windows o Delta-11 roda direto no Windows, fora do WSL, sai com 1 e a pasta não é criada",
                 codigo_wsl2 == 1 and "(WSL2)" in fala_wsl2 and "No Windows, o Delta-11 roda direto no Windows, fora do WSL" in fala_wsl2 and not no_wsl_2.exists())
        codigo_wsl1, fala_wsl1 = instalar_simulando("Linux", wsl1, {}, no_wsl_1)
        conferir("WSL1: o instalador recusa com a mesma frase (e diz WSL1), sai com 1 e a pasta não é criada",
                 codigo_wsl1 == 1 and "(WSL1)" in fala_wsl1 and "No Windows, o Delta-11 roda direto no Windows, fora do WSL" in fala_wsl1 and not no_wsl_1.exists())
        codigo_wsl_pelo_nome, fala_wsl_pelo_nome = instalar_simulando("Linux", "Linux version 6.8.0-generic", {"WSL_DISTRO_NAME": "Ubuntu"}, tmp / "produto-no-wsl-pelo-nome")
        conferir("WSL reconhecido só por WSL_DISTRO_NAME: também recusa, sem criar a pasta", codigo_wsl_pelo_nome == 1 and "fora do WSL" in fala_wsl_pelo_nome and not (tmp / "produto-no-wsl-pelo-nome").exists())
        conferir("nenhuma frase da recusa do WSL promete o WSL (nem \"ainda\", nem \"na etapa\"): diz o que é, e só",
                 not any(w in (fala_wsl2 + fala_wsl1).lower() for w in ("ainda", "etapa", "em breve", "depois")))
        def a_recusa_do_linux_pega(sistema_simulado: str) -> bool:
            """`recusar_o_wsl_e_conferir_o_linux()` sozinha, com o sistema dito (e, no Linux, sem o bubblewrap): recusou (True) ou deixou passar (False)?"""
            sistema_de_verdade = instalador.sistemas_do_motor
            sem_caixa = type("LinuxSemCaixa", (), {"SEM_BWRAP": "falta", "motivo_sem_caixa": staticmethod(lambda: "falta o bubblewrap")})
            instalador.sistemas_do_motor = lambda: type("Simulado", (), {"qual": staticmethod(lambda: sistema_simulado), "carregar": staticmethod(lambda nome: sem_caixa)})
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    instalador.recusar_o_wsl_e_conferir_o_linux()
                return False
            except SystemExit:
                return True
            finally:
                instalador.sistemas_do_motor = sistema_de_verdade
        conferir("a recusa do WSL e a conferência da caixa do Linux não são do Windows nem do Mac: neles passa; o WSL e o Linux sem bubblewrap param",
                 not a_recusa_do_linux_pega("mac") and not a_recusa_do_linux_pega("windows") and all(a_recusa_do_linux_pega(s) for s in ("linux", "wsl1", "wsl2")))
        # A automação segue. A esteira do repositório roda numa máquina Linux do GitHub, mas não instala nada: roda `sh esteira --automacao` num produto que o dono
        # instalou no Mac. Então a recusa do Linux (que vale para INSTALAR) não pode quebrá-la: o fluxo, a esteira da raiz e a caixa do produto não passam pelo instalador.
        fluxo_do_modelo = [l for l in (MOTOR / "esteira" / "esteira-automacao.yml").read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#")]
        conferir("a automação segue: o fluxo do GitHub pergunta as máquinas à esteira (`sh esteira --maquinas`, numa máquina Linux), roda numa de cada sistema "
                 "(`matrix`, sem uma derrubar as outras) e só chama `sh esteira --automacao`, nunca o instalador (a recusa vale para instalar)",
                 any("runs-on: ubuntu-latest" in l for l in fluxo_do_modelo) and any("sh esteira --maquinas" in l for l in fluxo_do_modelo)
                 and any("fromJSON(needs.maquinas.outputs.lista)" in l for l in fluxo_do_modelo) and any("fail-fast: false" in l for l in fluxo_do_modelo)
                 and sum("sh esteira --automacao" in l for l in fluxo_do_modelo) == 2 and not any("instalar" in l for l in fluxo_do_modelo))
        conferir("a esteira da raiz do produto (o `sh` que a automação chama) não chama o instalador", "instalar.py" not in (com_automacao / "esteira").read_text(encoding="utf-8"))

        if no_windows:
            print('  pulado — a máquina Linux de mentira da automação, com a caixa do produto e a gaveta do Linux (só vale no Mac: ela sonda os processos pelo `ps`)')
        else:
            def a_maquina_aceita(sistema_da_maquina: str, gravado: str, no_github: bool = True) -> bool:
                """Uma máquina de mentira (`Linux`, a do GitHub, ou `Windows`), sem `sandbox-exec` e sem `automacao` na VERSAO, confere uma pasta
                instalada em `gravado`: passa (True) ou recusa (False)?"""
                versao_da_copia.write_text(json.dumps({**{k: v for k, v in versao.items() if k != "automacao"}, "sistema": gravado}, indent=1) + "\n", encoding="utf-8")
                especificacao_da_caixa = importlib.util.spec_from_file_location("caixa_da_copia_em_outra_maquina", copia_de_outro_sistema / ".claude/hooks/delta-11/caixa-do-produto.py")
                caixa_na_maquina = importlib.util.module_from_spec(especificacao_da_caixa)
                especificacao_da_caixa.loader.exec_module(caixa_na_maquina)
                caixa_na_maquina.MAC.tem_sandbox_exec = lambda: False
                try:
                    marcas = {"GITHUB_ACTIONS": "true", "DELTA11_AUTOMACAO": "1"} if no_github else {"GITHUB_ACTIONS": "", "DELTA11_AUTOMACAO": ""}
                    with mock.patch.object(platform, "system", return_value=sistema_da_maquina), mock.patch.dict(os.environ, marcas, clear=False), contextlib.redirect_stderr(io.StringIO()):
                        os.environ.pop("WSL_DISTRO_NAME", None)
                        if caixa_na_maquina.SISTEMAS.qual() != sistema_da_maquina.lower():  # o computador do pulso é um Mac: sem `/proc/version`, a gaveta cai em `linux`
                            return False
                        caixa_na_maquina.conferir_o_sistema_da_pasta(copia_de_outro_sistema)
                    return True
                except SystemExit:
                    return False
            conferir("a automação funciona sem opção do instalador: na máquina Linux do GitHub, a pasta instalada no Mac ou no Windows passa pela caixa do produto, sem `automacao: sim`",
                     a_maquina_aceita("Linux", "mac") and a_maquina_aceita("Linux", "windows"))
            conferir("fora do teste do GitHub, nem o Linux é passagem: a pasta instalada no Mac, num Linux comum, é recusada", not a_maquina_aceita("Linux", "mac", no_github=False))
            with mock.patch.object(platform, "system", return_value="Linux"):
                gaveta_da_maquina_linux = sistemas.gaveta()
            conferir("a automação segue: a gaveta da máquina Linux (a que a esteira usa) entrega os processos e o `python3`, igual ao Mac",
                     gaveta_da_maquina_linux.NOME == "linux" and gaveta_da_maquina_linux.processo_existe(os.getpid()) and not gaveta_da_maquina_linux.processo_existe(2 ** 22 + 12345)
                     and gaveta_da_maquina_linux.comando_do_python() == "python3")
        conferir("a gaveta do Linux: o sandbox-exec é do Mac (recusa dizendo que lá a caixa é o `bwrap`), e a caixa dela é o bubblewrap, com o desenho da do Mac",
                 "a caixa é o `bwrap`" in recusa_de(gavetas["linux"], "perfil_do_sandbox_exec") and gavetas["linux"].tem_sandbox_exec() is False
                 and callable(getattr(gavetas["linux"], "comando_da_caixa", None)) and callable(getattr(gavetas["linux"], "teste_de_verdade", None)))
        caixa_de_mentira = gavetas["linux"].comando_da_caixa(tmp, tmp, None, False, [], mapa={"lugares_que_o_terminal_nao_grava": [], "lugares_que_o_terminal_nao_le": [".env"]},
                                                             caches=[], temporarios=[], ataque=False)
        conferir("a caixa do Linux: tudo só para ler, a pasta do produto gravável, `.git` de volta só para ler, o segredo escondido",
                 caixa_de_mentira[:3] == ["bwrap", "--ro-bind", "/"] and caixa_de_mentira[-1] == "--"
                 and ["--bind", str(tmp), str(tmp)] == caixa_de_mentira[caixa_de_mentira.index("--bind"):caixa_de_mentira.index("--bind") + 3])
        # O armazém único das bibliotecas (23/12): a pasta do Delta-11 na casa do dono segue fechada para o terminal, e só o armazém, que mora dentro dela, volta.
        fabrica_da_caixa, produto_da_caixa = tmp / "casa-da-caixa" / ".delta-11", tmp / "produto-da-caixa"
        armazem_da_caixa, chaves_da_caixa = fabrica_da_caixa / "armazem-de-bibliotecas", fabrica_da_caixa / "chaves"
        for pasta in (armazem_da_caixa, chaves_da_caixa, produto_da_caixa):
            pasta.mkdir(parents=True, exist_ok=True)
        mapa_da_fabrica = {"lugares_que_o_terminal_nao_grava": [], "lugares_que_o_terminal_nao_le": [str(fabrica_da_caixa)]}
        caixa_com_armazem = gavetas["linux"].comando_da_caixa(produto_da_caixa, produto_da_caixa, None, False, [], mapa=mapa_da_fabrica, caches=[armazem_da_caixa], temporarios=[], ataque=False)
        caixa_sem_armazem = gavetas["linux"].comando_da_caixa(produto_da_caixa, produto_da_caixa, None, False, [], mapa=mapa_da_fabrica, caches=[], temporarios=[], ataque=False)
        onde = lambda argv, chave, pasta: [i for i in range(len(argv) - 1) if argv[i] == chave and argv[i + 1] == str(pasta)]
        some, volta = onde(caixa_com_armazem, "--tmpfs", fabrica_da_caixa), onde(caixa_com_armazem, "--bind", armazem_da_caixa)
        conferir("(armazém) a caixa do Linux esvazia a pasta do Delta-11 da casa do dono e liga de volta só o armazém das bibliotecas, DEPOIS de esvaziar "
                 "(ligado antes, o vazio o apagaria); a pasta das chaves não é ligada; sem armazém, a pasta só some",
                 len(some) == 1 and bool(volta) and volta[-1] > some[0] and str(chaves_da_caixa) not in caixa_com_armazem
                 and not onde(caixa_sem_armazem, "--bind", armazem_da_caixa) and len(onde(caixa_sem_armazem, "--tmpfs", fabrica_da_caixa)) == 1, caixa_com_armazem)
        perfil_com_armazem = gavetas["mac"].perfil_do_sandbox_exec(produto_da_caixa, produto_da_caixa, None, False, True, mapa=mapa_da_fabrica, caches=[armazem_da_caixa], temporarios=[], ataque=False)
        perfil_sem_armazem = gavetas["mac"].perfil_do_sandbox_exec(produto_da_caixa, produto_da_caixa, None, False, True, mapa=mapa_da_fabrica, caches=[], temporarios=[], ataque=False)
        entre_aspas = gavetas["mac"].texto
        fecha, abre = f"(deny file-read* (subpath {entre_aspas(fabrica_da_caixa)}))", f"(allow file-read* (subpath {entre_aspas(armazem_da_caixa)}))"
        conferir("(armazém) a caixa do Mac fecha a leitura da pasta do Delta-11 da casa do dono e reabre só o armazém, DEPOIS de fechar (vale a última regra que bate); "
                 "da pasta do caminho, só a resposta de que ela existe (o banco do pnpm pergunta); a pasta das chaves não aparece em regra nenhuma; sem armazém, nada reabre",
                 fecha in perfil_com_armazem and abre in perfil_com_armazem and perfil_com_armazem.index(abre) > perfil_com_armazem.index(fecha)
                 and f"(allow file-read-metadata (literal {entre_aspas(fabrica_da_caixa)}))" in perfil_com_armazem and entre_aspas(chaves_da_caixa) not in perfil_com_armazem
                 and "chaves" not in perfil_com_armazem.replace(str(tmp), "")
                 and fecha in perfil_sem_armazem and "file-read-metadata" not in perfil_sem_armazem and "allow file-read*" not in perfil_sem_armazem, perfil_com_armazem)
        # As frases da esteira (ela roda a entrega ao ser carregada: só as funções e os padrões são tirados do arquivo).
        import ast
        frases_da_esteira = {"os": os, "re": re}
        nomes_das_frases = ("SEM_INTERNET", "ENDERECO_DA_BIBLIOTECA", "PROGRAMA_QUE_NAO_EXISTE", "sem_internet_para_as_bibliotecas", "sem_o_pnpm_no_computador")
        for definicao in ast.parse((MOTOR / "esteira" / "esteira.py").read_text(encoding="utf-8")).body:
            if ((isinstance(definicao, ast.FunctionDef) and definicao.name in nomes_das_frases)
                    or (isinstance(definicao, ast.Assign) and getattr(definicao.targets[0], "id", "") in nomes_das_frases)):
                exec(compile(ast.Module([definicao], []), "esteira.py", "exec"), frases_da_esteira)
        sem_internet, sem_pnpm = frases_da_esteira["sem_internet_para_as_bibliotecas"], frases_da_esteira["sem_o_pnpm_no_computador"]
        falta_de_internet = sem_internet("ERR_PNPM_META_FETCH_FAIL  GET https://registry.npmjs.org/@types%2Fnode: request to https://registry.npmjs.org/@types%2Fnode failed, "
                                         "reason: getaddrinfo ENOTFOUND registry.npmjs.org") or ""
        conferir("(armazém) a biblioteca que não está guardada no computador e não deu para baixar (sem internet) vira frase clara, com o nome dela, que nada se perdeu e o que fazer; "
                 "uma falha qualquer da instalação não vira essa frase",
                 "`@types/node`" in falta_de_internet and "internet" in falta_de_internet and "Nada entrou e nada se perdeu" in falta_de_internet and "Entregue de novo" in falta_de_internet
                 and "uma biblioteca que o produto pede" in (sem_internet("ERR_PNPM_NO_OFFLINE_TARBALL") or "")
                 and sem_internet("error TS2304: Cannot find name 'x'") is None, falta_de_internet)
        falta_do_pnpm = [sem_pnpm(codigo, saida, comando) or "" for codigo, saida, comando in (
            (127, "sh: pnpm: command not found", "pnpm install"), (127, "", "pnpm install --frozen-lockfile"), (127, "sh: 1: pnpm: not found", "pnpm install"),
            (1, "zsh: command not found: pnpm", "pnpm install"), (1, "'pnpm' não é reconhecido como um comando interno", "pnpm install"),
            (1, "pnpm : The term 'pnpm' is not recognized as the name of a cmdlet", "pnpm.cmd install"))]
        conferir("(armazém) a instalação que pede o pnpm num computador que não o tem vira frase clara (o que é o pnpm, que nada se perdeu, quem instala), no jeito de cada sistema dizer que "
                 "o programa não existe; outro programa que falta, o pnpm que rodou e falhou e a falha de uma biblioteca na instalação não viram essa frase",
                 all("o pnpm (o programa que instala as bibliotecas" in frase and "Nada entrou e nada se perdeu" in frase and "o ATLAS instala" in frase for frase in falta_do_pnpm)
                 and sem_pnpm(127, "sh: npm: command not found", "npm install") is None and sem_pnpm(1, "ERR_PNPM_OUTDATED_LOCKFILE  o arquivo das versões", "pnpm install") is None
                 and sem_pnpm(1, "sh: node-gyp: command not found", "pnpm install") is None and sem_pnpm(1, "ENOENT: no such file or directory, open 'package.json'", "pnpm install") is None
                 and sem_pnpm(127, "", "") is None, falta_do_pnpm)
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

        # ── A falha conta o erro (23/12): o instalador e a atualização do computador inteiro dizem o que houve, onde, o que ficou e quem age ──
        especificacao_da_falha = spec_from_file_location("instalador_da_falha", INSTALAR)
        instalador_da_falha = module_from_spec(especificacao_da_falha)
        especificacao_da_falha.loader.exec_module(instalador_da_falha)
        prova_que_falhou = ("  ok — caso um\n  ERRADO — caso dois (" + "x" * 900 + ")\n      veio: 'o motivo inteiro do caso dois'\n  ok — caso três\n"
                            "  ERRADO — caso quatro\nPULSO DA TRAVA FALHOU — 2 de 4 casos: caso dois; caso quatro\n")
        casos_que_falharam, linha_final = instalador_da_falha.o_que_falhou_na_prova(prova_que_falhou)
        conferir("(a falha conta o erro) da prova do motor que falhou saem todos os casos errados, inteiros (o motivo de cada um, sem cortar), e a linha final; o caso que passou fica fora",
                 len(casos_que_falharam) == 2 and "x" * 900 in casos_que_falharam[0] and "o motivo inteiro do caso dois" in casos_que_falharam[0]
                 and "caso quatro" in casos_que_falharam[1] and linha_final.startswith("PULSO DA TRAVA FALHOU") and "caso um" not in "".join(casos_que_falharam),
                 (casos_que_falharam, linha_final))
        dito_na_falha = io.StringIO()
        instalador_da_falha.projeto_da_vez = tmp / "um-projeto"
        with mock.patch.dict(os.environ, {instalador_da_falha.MOTIVO_DA_FALHA: str(tmp / "motivo-da-falha.json")}), contextlib.redirect_stdout(dito_na_falha):
            try:
                instalador_da_falha.erro("o motivo de teste")
                codigo_da_falha = 0
            except SystemExit as saiu:
                codigo_da_falha = saiu.code
        deixado = json.loads((tmp / "motivo-da-falha.json").read_text(encoding="utf-8")) if (tmp / "motivo-da-falha.json").is_file() else {}
        conferir("(a falha conta o erro) a frase da falha do instalador diz o quê, onde, o que ficou como estava, o próximo passo (quem age: o dono não digita) e pede para mostrar ao "
                 "dono sem resumir; e deixa o motivo para o resumo de quem o chamou",
                 codigo_da_falha == 1 and "ERRO: o motivo de teste" in dito_na_falha.getvalue() and f"Onde: {tmp / 'um-projeto'}" in dito_na_falha.getvalue()
                 and "Nada foi instalado" in dito_na_falha.getvalue() and "Próximo passo" in dito_na_falha.getvalue() and "o dono não digita nada" in dito_na_falha.getvalue()
                 and "sem resumir" in dito_na_falha.getvalue() and deixado.get("resumo") == "o motivo de teste" and deixado.get("defeito") is False
                 and "ERRO: o motivo de teste" in deixado.get("inteiro", ""), dito_na_falha.getvalue())
        dito_na_falha = io.StringIO()
        with contextlib.redirect_stdout(dito_na_falha):
            codigo_da_falha = instalador_da_falha.erro_que_ninguem_previu("Traceback (most recent call last):\n  File \"instalar.py\", line 1\nValueError: quebrou aqui")
        conferir("(a falha conta o erro) um erro que o instalador não previu também é contado inteiro (o rastro sem cortar), diz que o defeito é do Delta-11 e entra como defeito",
                 codigo_da_falha == 1 and "não previu" in dito_na_falha.getvalue() and "ValueError: quebrou aqui" in dito_na_falha.getvalue()
                 and "Traceback" in dito_na_falha.getvalue() and "sem resumir" in dito_na_falha.getvalue() and instalador_da_falha.ultima_falha.get("defeito") is True
                 and "ValueError: quebrou aqui" in instalador_da_falha.ultima_falha.get("resumo", ""), dito_na_falha.getvalue())
        instalador_da_falha.projeto_da_vez = None

        # O commit final do instalador não depende dos ganchos de commit nem da assinatura do dono (um gancho que recusa, uma assinatura sem chave).
        com_gancho = tmp / "produto-com-gancho-que-recusa"
        com_gancho.mkdir()
        def git_do_gancho(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run(["git", "-C", str(com_gancho), *args], capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
        git_do_gancho("init", "-q")
        git_do_gancho("config", "user.name", "Dono de Teste")
        git_do_gancho("config", "user.email", "dono@exemplo.invalid")
        gancho_que_recusa = com_gancho / ".git" / "hooks" / "pre-commit"
        gancho_que_recusa.parent.mkdir(parents=True, exist_ok=True)
        gancho_que_recusa.write_text("#!/bin/sh\necho 'o gancho do dono recusa todo commit' >&2\nexit 1\n", encoding="utf-8", newline="\n")
        gancho_que_recusa.chmod(0o755)
        git_do_gancho("config", "commit.gpgsign", "true")
        git_do_gancho("config", "gpg.program", str(tmp / "assinador-que-nao-existe"))
        feito = instalar(str(com_gancho))
        conferir("(a falha conta o erro) um gancho de commit do dono que recusa e a assinatura obrigatória sem chave não derrubam a instalação: o commit final do instalador não depende deles",
                 feito.returncode == 0 and "Delta-11: instalado" in git_do_gancho("log", "-1", "--format=%B").stdout, (feito.stdout + feito.stderr)[-500:])

        # A atualização do computador inteiro: sem espaço, para antes de provar o motor e diz isso; o projeto que falha tem o motivo no resumo; fica o relatório e o aviso.
        casa_do_pulso = Path(CASA_DE_MENTIRA)
        lista_dos_produtos = casa_do_pulso / ".delta-11" / "produtos"
        lista_de_antes = lista_dos_produtos.read_text(encoding="utf-8") if lista_dos_produtos.is_file() else None
        lista_dos_produtos.unlink(missing_ok=True)  # os produtos dos casos de cima ficam fora: a lista começa só com o deste caso
        do_computador = casa_do_pulso / "projetos" / "produto-do-computador"
        feito = instalar(str(do_computador))
        copia_isolada = subprocess.run(["git", "-C", str(do_computador), "worktree", "add", "-q", "-b", "candidata-a", str(do_computador / ".claude" / "worktrees" / "candidata-a")],
                                       capture_output=True, text=True, env=AMBIENTE, encoding="utf-8", errors="replace")
        conferir("(a falha conta o erro) um produto de mentira, com uma cópia isolada, instala na casa de mentira", feito.returncode == 0 and copia_isolada.returncode == 0,
                 (feito.stdout + feito.stderr + copia_isolada.stderr)[-400:])
        varrendo = {**AMBIENTE, "DELTA11_PULSO_VARREDURA": "1"}
        def atualizar_o_computador(*args: str, ambiente: dict) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, "-B", str(INSTALAR), *args], capture_output=True, text=True, env=ambiente, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        versao_de_antes = (do_computador / ".delta-11/motor/VERSAO").read_text(encoding="utf-8")
        sem_pode = atualizar_o_computador("--atualizar", str(do_computador), ambiente=varrendo)
        conferir("(a falha conta o erro) o pedido do \"pode\" diz que nada foi feito E que nada quebrou (é autorização, não erro), e que quem roda de novo é a IA, não o dono",
                 sem_pode.returncode == 3 and "NADA FOI FEITO AINDA, E NADA QUEBROU" in sem_pode.stdout and "O dono não digita nada" in sem_pode.stdout, sem_pode.stdout[-500:])
        sem_espaco = atualizar_o_computador("--atualizar", str(do_computador), "--pode", ambiente={**varrendo, "DELTA11_PULSO_ESPACO_LIVRE": str(1024 ** 3)})
        marca_da_que_nao_terminou = do_computador / ".delta-11" / "esteira" / "atualizacao-nao-terminou.md"
        conferir("(a falha conta o erro) sem o espaço mínimo, a atualização para ANTES de provar o motor e diz: quanto há livre, quanto precisa, que nenhum projeto foi mudado, "
                 "quantas cópias isoladas cada projeto tem, quem age e com qual comando",
                 sem_espaco.returncode == 1 and "sem espaço" in sem_espaco.stdout and "há 1.0 GB livres" in sem_espaco.stdout and "precisa de 5.0 GB" in sem_espaco.stdout
                 and "nenhum projeto foi mudado" in sem_espaco.stdout and "1 cópia(s) isolada(s)" in sem_espaco.stdout and "portas-do-atlas.py disco" in sem_espaco.stdout
                 and "sh esteira cronos --na-mesa" in sem_espaco.stdout and "o dono não digita nada" in sem_espaco.stdout and "sem resumir" in sem_espaco.stdout
                 and "0 de 1 projeto(s) na versão nova" in sem_espaco.stdout
                 and (do_computador / ".delta-11/motor/VERSAO").read_text(encoding="utf-8") == versao_de_antes, sem_espaco.stdout[-1500:] + sem_espaco.stderr[-300:])
        relatorios = sorted((casa_do_pulso / ".delta-11" / "relatorios").glob("*.md"))
        texto_do_relatorio = relatorios[0].read_text(encoding="utf-8") if relatorios else ""
        aviso_seguinte = situacao(do_computador)
        conferir("(a falha conta o erro) a atualização que não terminou deixa o relatório em ~/.delta-11/relatorios/, sem o caminho da casa nem o nome do projeto, e o aviso de "
                 "abertura da conversa seguinte conta o motivo e diz quem age",
                 len(relatorios) == 1 and "sem espaço" in texto_do_relatorio and casa_do_pulso.name not in texto_do_relatorio and "produto-do-computador" not in texto_do_relatorio
                 and marca_da_que_nao_terminou.is_file() and "não terminou neste projeto" in aviso_seguinte and "sem espaço" in aviso_seguinte
                 and "portas-do-atlas.py atualizar" in aviso_seguinte, (texto_do_relatorio[-600:], aviso_seguinte[-600:]))
        com_mudanca_solta = tmp / "produto-com-mudanca-solta"
        com_mudanca_solta.mkdir()
        subprocess.run(["git", "-C", str(com_mudanca_solta), "init", "-q"], capture_output=True, env=AMBIENTE)
        (com_mudanca_solta / "trabalho-sem-commit.txt").write_text("ninguém guardou isto\n", encoding="utf-8")
        um_passa_um_falha = atualizar_o_computador(str(com_mudanca_solta), "--pode", ambiente=varrendo)
        conferir("(a falha conta o erro) o projeto que não terminou aparece no resumo COM o motivo (não mais \"o motivo está acima\"), e o outro projeto segue e termina",
                 um_passa_um_falha.returncode == 1 and "1 de 2 projeto(s) na versão nova" in um_passa_um_falha.stdout and "Não terminou:" in um_passa_um_falha.stdout
                 and "Motivo: a pasta tem 1 mudança(s) sem commit" in um_passa_um_falha.stdout and "o motivo está acima" not in um_passa_um_falha.stdout
                 and "sem resumir" in um_passa_um_falha.stdout and not (com_mudanca_solta / ".delta-11").exists(), um_passa_um_falha.stdout[-1500:] + um_passa_um_falha.stderr[-300:])
        conferir("(a falha conta o erro) quando uma atualização passa no projeto, o aviso da que não tinha terminado sai da conversa seguinte",
                 not marca_da_que_nao_terminou.exists() and "não terminou neste projeto" not in situacao(do_computador))
        especificacao_do_computador = spec_from_file_location("atualizar_o_computador_da_falha", MOTOR / "ferramentas" / "atualizar_o_computador.py")
        o_computador_da_falha = module_from_spec(especificacao_do_computador)
        especificacao_do_computador.loader.exec_module(o_computador_da_falha)
        defeito_de_mentira = {"resumo": "a trava não passou no pulso (testar-trava.py)", "defeito": True,
                              "inteiro": f"ERRADO — um caso da trava\n  veio de {do_computador}/.delta-11/motor, avisar fulano@exemplo.com"}
        dito_na_falha = io.StringIO()
        with mock.patch.dict(os.environ, {"DELTA11_PULSO_CASA": CASA_DE_MENTIRA}), contextlib.redirect_stdout(dito_na_falha):
            o_computador_da_falha.contar_a_falha(instalador_da_falha, [(do_computador, "v7", True)], [(None, defeito_de_mentira)], 0)
        defeitos_anotados = sorted((do_computador / ".delta-11" / "registro" / "defeitos-do-delta-11").glob("*-a-atualizacao-do-delta-11-nao-terminou.md"))
        texto_do_defeito = defeitos_anotados[0].read_text(encoding="utf-8") if defeitos_anotados else ""
        conferir("(a falha conta o erro) a falha que é defeito do Delta-11 (a prova do motor, o erro não previsto) entra na fila dos defeitos anotados do projeto, sem e-mail nem "
                 "caminho do dono, e a marca do aviso volta",
                 len(defeitos_anotados) == 1 and "Título:" in texto_do_defeito and "Parte: motor" in texto_do_defeito and "O que aconteceu:" in texto_do_defeito
                 and "a trava não passou no pulso" in texto_do_defeito and "fulano@exemplo.com" not in texto_do_defeito and casa_do_pulso.name not in texto_do_defeito
                 and marca_da_que_nao_terminou.is_file(), texto_do_defeito + dito_na_falha.getvalue())
        if lista_de_antes is not None:
            lista_dos_produtos.write_text(lista_de_antes, encoding="utf-8")
    if falhas:
        print(f"PULSO DO INSTALADOR FALHOU — {len(falhas)}: " + "; ".join(falhas))
        return 1
    print("PULSO DO INSTALADOR OK — a configuração que segura o motor sai inteira, e as recusas recusam.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
