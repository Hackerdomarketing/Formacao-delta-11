#!/usr/bin/env python3
"""Prova da junção do Windows (Delta-11 v7): o que os pulsos do Mac não alcançam, rodado de verdade numa máquina Windows (o `windows-latest` do GitHub).

Instala o motor num produto descartável de nome difícil (`Meu Produto Açaí`: espaço e acento), com a casa de mentira (DELTA11_PULSO_CASA: a chave, a foto e a casa do
Kimi não saem dela) e confere, em ordem:
  1. a instalação de verdade (`instalar.py`) acaba com 0 e põe o que a junção promete: o vigia do Claude Code em forma de argumentos, o `.mcp.json` no git, o
     `commandWindows` do Codex, o Python em cada porta, os dois atalhos `.cmd` (e o que eles fazem quando rodados de verdade, com um `kimi` e um `kilo` de mentira);
  2. o vigia do Claude Code, no comando EXATO que o `settings.json` do Windows escreve (sem shell, sem PYTHONUTF8): barra o que deve barrar, libera com o carimbo
     o que deve liberar, o Python certo é o que roda, o caminho com acento passa inteiro, e a pergunta "está vivo?" não mata ninguém;
  3. o servidor do Delta-11 como o `.mcp.json` o abre: o pedido carimbado pelo vigia entra uma vez só (repetido, adulterado ou sem carimbo, não), escreve um arquivo com
     acento, e o terminal roda no PowerShell dentro do cercado;
  4. a esteira sem `sh`: o servidor a roda pelo Python, e uma entrega pequena (escrever, entregar, montar a cópia limpa, testar pelo PowerShell, entrar) acaba em ENTROU;
  5. a impressão digital: a foto existe para o produto do Claude Code, e renomear `.delta-11` DE FORA é percebido pelo aviso de abertura e pelo relógio;
  6. a chave de uma IA: guardada no Gerenciador de Credenciais (a pergunta sem eco é a `getpass`, trocada aqui por uma resposta de mentira) e lida de volta pelo ajudante.
Só roda no Windows; nos outros sistemas diz que pulou e sai com 0 (as partes que são texto puro estão nos pulsos do Mac).
Uso: python provar-juncao-windows.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `\ufffd` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

MOTOR = Path(__file__).resolve().parent.parent
FERRAMENTAS = MOTOR / "ferramentas"
CONTA_DO_CERCADO = "srt-sandbox"


def carregar(nome: str, arquivo: Path):
    especificacao = importlib.util.spec_from_file_location(nome, arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def git(pasta: Path, *args: str, ambiente: dict | None = None) -> str:
    feito = subprocess.run(["git", "-C", str(pasta), *args], capture_output=True, text=True, encoding="utf-8", env=ambiente)
    return (feito.stdout + feito.stderr).strip()


def main() -> int:
    if os.name != "nt":
        print("pulado: a prova da junção do Windows só roda no Windows (as partes de texto puro estão nos pulsos do Mac).")
        return 0
    falhas: list[str] = []

    def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
        print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" ({str(detalhe)[:700]})"), flush=True)
        if not certo:
            falhas.append(nome)

    servidor_do_pulso = carregar("pulso_do_servidor", FERRAMENTAS / "testar-servidor.py")
    Cliente = servidor_do_pulso.Cliente
    carimbo = servidor_do_pulso.CARIMBO
    win = carregar("sistemas_windows_da_prova", MOTOR / "sistemas" / "windows.py")
    inicio = time.monotonic()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        raiz = Path(tmp).resolve()
        casa = raiz / "casa de mentira"
        casa.mkdir()
        (casa / carimbo.MARCA_DA_CASA_DE_MENTIRA).write_text("", encoding="utf-8")
        produto = raiz / "Meu Produto Açaí"
        produto.mkdir()
        # O ambiente dos filhos é o do Claude Code no Windows: sem PYTHONUTF8 (quem o liga é o job; o usuário não o tem) e sem as variáveis GIT_*.
        ambiente = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
        ambiente["DELTA11_PULSO_CASA"] = str(casa)
        os.environ["DELTA11_PULSO_CASA"] = str(casa)  # este processo também lê a chave e a foto da casa de mentira

        # ---------------------------------------------------------------- 1. a instalação de verdade
        for args in (("init", "-q", "-b", "main"), ("config", "user.name", "Pulso do Delta-11"), ("config", "user.email", "pulso@delta-11.invalid"), ("config", "core.autocrlf", "false")):
            git(produto, *args)
        (produto / "LEIAME.txt").write_text("produto de mentira\n", encoding="utf-8")
        git(produto, "add", "-A")
        git(produto, "commit", "-q", "-m", "começo")
        instalado = subprocess.run([sys.executable, "-I", "-B", str(FERRAMENTAS / "instalar.py"), str(produto)], capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", env=ambiente, stdin=subprocess.DEVNULL, timeout=900)
        conferir("a instalação de verdade, no Windows e num caminho com espaço e acento, acaba com 0 (sem PYTHONUTF8 no ambiente)", instalado.returncode == 0,
                 (instalado.stdout + instalado.stderr)[-900:])
        if instalado.returncode != 0:
            # O instalador confere o motor com os pulsos e o cercado de verdade antes de instalar. Se algum não passou, isso já é o caso ERRADO acima; para ver o resto da
            # junção na mesma rodada, as provas se repetem UMA vez aqui, uma por uma (com o resultado de cada caso do cercado), e a instalação roda com as marcas dos que passaram.
            print((instalado.stdout + instalado.stderr)[-2500:])
            for o_que, passou, visto in win.teste_de_verdade_do_cercado(json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))):
                conferir(f"(diagnóstico) cercado: {o_que}", passou, visto)
            marcas_dos_pulsos = carregar("marcas_dos_pulsos_da_prova", FERRAMENTAS / "marcas_dos_pulsos.py")
            marcas, _ = marcas_dos_pulsos.preparar(raiz, ambiente, conferir)
            git(produto, "reset", "-q", "--hard")
            git(produto, "clean", "-q", "-fdx")
            instalado = subprocess.run([sys.executable, "-I", "-B", str(FERRAMENTAS / "instalar.py"), str(produto)], capture_output=True, text=True, encoding="utf-8",
                                       errors="replace", env={**ambiente, **marcas}, stdin=subprocess.DEVNULL, timeout=900)
            conferir("(repetida com as marcas de pulso provado) a instalação acaba com 0", instalado.returncode == 0, (instalado.stdout + instalado.stderr)[-900:])
            if instalado.returncode != 0:
                print((instalado.stdout + instalado.stderr)[-3000:])
                return 1
        ganchos = produto / ".claude" / "hooks" / "delta-11"
        configuracao = json.loads((produto / ".claude" / "settings.json").read_text(encoding="utf-8"))
        vigias = [h for grupos in configuracao["hooks"].values() for g in grupos for h in g["hooks"]]
        conferir("o `settings.json` do Windows escreve cada vigia em forma de argumentos: `command` é o Python de quem instalou, `args` leva o vigia (caminho inteiro) e o programa dito",
                 vigias and all(h["command"] == sys.executable and h["args"][0] == "-B" and Path(h["args"][1]).is_file() and h["args"][-1] == "claude-code"
                                and "$" not in h["command"] + "".join(h["args"]) for h in vigias), vigias[:1])
        conferir("o Claude Code no Windows enxerga o servidor sem perguntar: `enabledMcpjsonServers` e a permissão `mcp__delta11__*` no `settings.json`",
                 "delta11" in configuracao.get("enabledMcpjsonServers", []) and "mcp__delta11__*" in configuracao["permissions"]["allow"], configuracao.get("enabledMcpjsonServers"))
        mcp = json.loads((produto / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["delta11"]
        conferir("o `.mcp.json` abre o servidor com o Python de quem instalou e `--carimbo`, e entrou no commit da instalação",
                 mcp["command"] == sys.executable and mcp["args"][-1] == "--carimbo" and Path(mcp["args"][2]).is_file()
                 and ".mcp.json" in git(produto, "ls-files", ".mcp.json"), mcp)
        hooks_do_codex = json.loads((produto / ".codex" / "hooks.json").read_text(encoding="utf-8"))
        manipuladores = [h for grupos in hooks_do_codex["hooks"].values() for g in grupos for h in g["hooks"]]
        conferir("o `hooks.json` do Codex leva `commandWindows` em cada vigia (Python inteiro, vigia em barras invertidas, `codex` no fim)",
                 len(manipuladores) >= 8 and all(h["commandWindows"].endswith(" codex") and "\\.claude\\hooks\\delta-11\\" in h["commandWindows"] and Path(sys.executable).name in h["commandWindows"]
                                                 for h in manipuladores), manipuladores[:1])
        config_do_codex = tomllib.loads((produto / ".codex" / "config.toml").read_text(encoding="utf-8"))
        conferir("o `config.toml` do Codex se lê como TOML e o servidor dele usa o Python de quem instalou", config_do_codex["mcp_servers"]["delta11"]["command"] == sys.executable,
                 config_do_codex.get("mcp_servers"))
        mcp_do_kimi = json.loads((produto / ".kimi-code" / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        config_do_kimi = tomllib.loads((casa / ".delta-11" / "kimi" / "config.toml").read_text(encoding="utf-8"))
        conferir("o Kimi: o `mcp.json` usa o Python de quem instalou e o `config.toml` da casa dele tem os três vigias com o mesmo Python, e se lê como TOML",
                 all(m["command"] == sys.executable for m in mcp_do_kimi.values()) and len(config_do_kimi["hooks"]) == 3
                 and all(Path(h["command"].split(" -I -B ")[0].strip('"')).name == Path(sys.executable).name for h in config_do_kimi["hooks"]), config_do_kimi.get("hooks"))
        kilo = (produto / ".kilo" / "kilo.jsonc").read_text(encoding="utf-8")
        conferir("o Kilo: o `kilo.jsonc` e o plugin dizem o Python de quem instalou (barras escapadas no texto do JavaScript)",
                 json.dumps(sys.executable) in kilo and json.dumps(sys.executable)[1:-1] in (produto / ".kilo" / "plugins" / "delta11-trava.js").read_text(encoding="utf-8"))

        # os dois atalhos de verdade, com um `kimi` e um `kilo` de mentira no caminho de busca
        falsos = raiz / "programas falsos"
        falsos.mkdir()
        for programa, minima in (("kimi", "2.6.3"), ("kilo", "7.8.27")):
            (falsos / f"{programa}.cmd").write_bytes((f"@echo off\r\nif \"%1\"==\"--version\" (echo {minima}& exit /b 0)\r\necho ARGUMENTOS=%*\r\necho CASA_DO_KIMI=%KIMI_CODE_HOME%\r\n"
                                                      f"echo KILO_BACKGROUND=%KILO_EXPERIMENTAL_BACKGROUND_SUBAGENTS%\r\ncd\r\n").encode("ascii"))
        ambiente_dos_atalhos = {**ambiente, "PATH": str(falsos) + os.pathsep + ambiente.get("PATH", ""), "USERPROFILE": str(casa)}
        for programa in ("kimi", "kilo"):
            atalho = produto / f"delta11-{programa}.cmd"
            texto = atalho.read_bytes()
            feito = subprocess.run(["cmd.exe", "/d", "/c", str(atalho), "um-argumento"], capture_output=True, env=ambiente_dos_atalhos, timeout=60, cwd=raiz)
            saida = feito.stdout.decode("cp850", errors="replace") + feito.stderr.decode("cp850", errors="replace")
            conferir(f"o atalho `delta11-{programa}.cmd` real: CRLF intacto, roda o programa como o ATLAS na pasta do produto, com os argumentos do usuário"
                     + (" e a casa do Delta-11 do Kimi" if programa == "kimi" else " e as duas variáveis do Kilo"),
                     feito.returncode == 0 and b"\r\n" in texto and b"\n" not in texto.replace(b"\r\n", b"") and "ARGUMENTOS=--agent atlas um-argumento" in saida
                     and (("CASA_DO_KIMI=" + str(casa / ".delta-11" / "kimi")) in saida if programa == "kimi" else "KILO_BACKGROUND=true" in saida) and "Meu Produto" in saida, saida[-500:])
        saida_antiga = subprocess.run(["cmd.exe", "/d", "/c", str(produto / "delta11-kimi.cmd")], capture_output=True, env={**ambiente, "PATH": ambiente.get("PATH", "")}, timeout=60, cwd=raiz)
        conferir("o atalho do Kimi sem o programa `kimi` no computador diz isso em português e sai com 1 (nunca abre o Kimi sem a trava)",
                 saida_antiga.returncode == 1 and (b"nao esta instalado" in saida_antiga.stderr or shutil.which("kimi") is not None), saida_antiga.stderr[-300:])

        # ---------------------------------------------------------------- 2. o vigia do Claude Code, no comando exato do settings.json
        def vigia_de(evento_do_programa: str) -> list[str]:
            """O comando que o `settings.json` escreve para o evento (o primeiro vigia dele), exatamente: o programa e os argumentos, sem shell."""
            manipulador = configuracao["hooks"][evento_do_programa][0]["hooks"][0]
            return [manipulador["command"], *manipulador["args"]]

        ambiente_do_vigia = {**ambiente, "CLAUDE_PROJECT_DIR": str(produto)}

        def rodar_o_vigia(comando: list[str], evento: dict) -> tuple[int, str, str]:
            feito = subprocess.run(comando, input=json.dumps(evento, ensure_ascii=False).encode("utf-8"), capture_output=True, env=ambiente_do_vigia, timeout=120, cwd=raiz)
            return feito.returncode, feito.stdout.decode("utf-8", errors="replace"), feito.stderr.decode("utf-8", errors="replace")

        def contexto_de(saida: str) -> str:
            """O texto que o vigia entrega ao agente (o `additionalContext` do JSON); se a saída não for JSON, ela mesma."""
            try:
                return json.loads(saida)["hookSpecificOutput"]["additionalContext"]
            except (ValueError, KeyError, TypeError):
                return saida

        def antes(ferramenta: str, entrada: dict, papel: str = "back") -> dict:
            return {"hook_event_name": "PreToolUse", "tool_name": ferramenta, "tool_input": entrada, "cwd": str(produto), "agent_type": papel, "agent_id": f"ag-{papel}",
                    "session_id": "juncao-do-windows"}

        trava = vigia_de("PreToolUse")
        conferir("o vigia do `settings.json` roda com o Python certo: o programa é o de quem instalou e existe", trava[0] == sys.executable and Path(trava[0]).is_file() and Path(trava[1 + 1]).parent == ganchos,
                 trava)
        codigo, saida, erro = rodar_o_vigia(trava, antes("Write", {"file_path": str(produto / ".git" / "config"), "content": "x"}))
        conferir("o vigia dispara e BARRA (código 2, com o motivo em português) a escrita do papel no `.git`", codigo == 2 and "TRAVA DO DELTA-11" in erro, (codigo, erro[-300:]))
        codigo, saida, erro = rodar_o_vigia(trava, antes("Write", {"file_path": str(produto / ".claude" / "settings.json"), "content": "{}"}))
        conferir("o vigia barra a escrita do papel na configuração do Claude Code", codigo == 2 and "TRAVA DO DELTA-11" in erro, (codigo, erro[-300:]))
        codigo, saida, erro = rodar_o_vigia(trava, antes("mcp__delta11__escrever", {"caminho": ".delta-11/regras/enderecos.txt", "conteudo": "x\n"}))
        conferir("o vigia barra também a ferramenta de escrever do servidor do Delta-11 numa pasta protegida", codigo == 2 and "TRAVA DO DELTA-11" in erro, (codigo, erro[-300:]))
        codigo, saida, erro = rodar_o_vigia(trava, antes("mcp__delta11__terminal", {"comando": "Set-Content -Path .claude\\settings.json -Value x"}))
        conferir("o vigia lê o terminal do servidor como PowerShell e barra a gravação na pasta protegida", codigo == 2 and "TRAVA DO DELTA-11" in erro, (codigo, erro[-300:]))

        def liberado(ferramenta: str, entrada: dict, papel: str = "back") -> tuple[bool, dict]:
            codigo, saida, erro = rodar_o_vigia(trava, antes(ferramenta, entrada, papel))
            try:
                dado = json.loads(saida)["hookSpecificOutput"]
            except (ValueError, KeyError):
                return False, {"codigo": codigo, "saida": saida[-300:], "erro": erro[-300:]}
            return codigo == 0 and dado.get("permissionDecision") == "allow", dado

        entrada_acentuada = {"caminho": "src/açaí/Café.txt", "conteudo": "olá, açaí\n"}
        passou, dado = liberado("mcp__delta11__escrever", entrada_acentuada)
        conferir("o vigia LIBERA a escrita do papel em `src/` e devolve o carimbo em `updatedInput` (os argumentos intactos, com acento, mais o campo `carimbo`)",
                 passou and {k: v for k, v in dado["updatedInput"].items() if k != "carimbo"} == entrada_acentuada and dado["updatedInput"].get("carimbo"), dado)
        selo_acentuado = dado.get("updatedInput", {})
        passou, dado = liberado("Read", {"file_path": str(produto / "LEIAME.txt")})
        conferir("o vigia libera uma ferramenta de sempre (Read) sem devolver nada: o Claude Code segue como sempre", passou is False and dado.get("codigo") == 0 and not dado.get("saida", "x").strip(), dado)

        # "está vivo?" não mata ninguém: um `claude.exe` de mentira (uma cópia do PING.EXE), perguntado e depois conferido
        pasta_do_falso = raiz / "claude falso"
        pasta_do_falso.mkdir()
        falso = pasta_do_falso / "claude.exe"
        shutil.copy2(Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32" / "PING.EXE", falso)  # um programa sozinho (o python.exe copiado perde as DLLs ao lado)
        vivo = subprocess.Popen([str(falso), "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        try:
            time.sleep(1.0)
            tradutor = carregar("tradutor_claude_da_prova", MOTOR / "ganchos" / "motores" / "claude_code.py")
            pergunta_vivo, pergunta_morto = tradutor.processo_vivo(vivo.pid), tradutor.processo_vivo(2 ** 22 + 12345)
            conferir("\"está vivo?\" responde sim para o `claude.exe`, não para um número sem processo, e NÃO mata o processo perguntado", pergunta_vivo is True and pergunta_morto is False and vivo.poll() is None,
                     (pergunta_vivo, pergunta_morto, vivo.poll()))
        finally:
            vivo.kill()
            vivo.wait(timeout=10)

        # ---------------------------------------------------------------- 3. o servidor, como o `.mcp.json` o abre, com o carimbo do vigia
        cliente = Cliente(produto, "--carimbo", casa=casa)
        try:
            lista = cliente.pedir("tools/list")["result"]["tools"]
            nomes = {f["name"] for f in lista}
            conferir("o servidor do `.mcp.json` sobe no Windows com as ferramentas do terminal e da esteira, e sem a tela do app (essa é do Mac)",
                     {"ler", "escrever", "terminal", "esteira", "relogio"} <= nomes and "tela_do_app" not in nomes, sorted(nomes))
            erro_do_pedido = cliente.pedir("tools/call", {"name": "escrever", "arguments": selo_acentuado})["result"].get("isError")
            conferir("o pedido carimbado pelo vigia entra no servidor e escreve o arquivo com acento no caminho e no conteúdo", not erro_do_pedido
                     and (produto / "src" / "açaí" / "Café.txt").read_bytes() == "olá, açaí\n".encode("utf-8"), erro_do_pedido)
            repetido = cliente.pedir("tools/call", {"name": "escrever", "arguments": selo_acentuado})["result"]
            conferir("o mesmo carimbo de novo é RECUSADO (cada carimbo vale uma vez)", repetido.get("isError") is True, repetido)
            adulterado = cliente.pedir("tools/call", {"name": "escrever", "arguments": {**selo_acentuado, "conteudo": "outra coisa\n", "carimbo": liberado("mcp__delta11__escrever", entrada_acentuada)[1]["updatedInput"]["carimbo"]}})["result"]
            conferir("um carimbo com o conteúdo trocado é RECUSADO", adulterado.get("isError") is True and (produto / "src" / "açaí" / "Café.txt").read_text(encoding="utf-8") == "olá, açaí\n", adulterado)
            sem_selo = cliente.pedir("tools/call", {"name": "escrever", "arguments": entrada_acentuada})["result"]
            conferir("um pedido SEM carimbo é RECUSADO", sem_selo.get("isError") is True, sem_selo)

            entrada_ola = {"caminho": "src/ola.txt", "conteudo": "olá, açaí\n"}
            passou, dado = liberado("mcp__delta11__escrever", entrada_ola)
            resposta = cliente.pedir("tools/call", {"name": "escrever", "arguments": dado.get("updatedInput", {})})["result"] if passou else {"isError": True}
            conferir("o papel escreve `src/ola.txt` pelo servidor, passando pelo vigia", passou and not resposta.get("isError") and (produto / "src" / "ola.txt").is_file(), resposta)

            passou, dado = liberado("mcp__delta11__terminal", {"comando": "Write-Output 'olá do cercado'; $env:USERNAME"})
            resposta = cliente.pedir("tools/call", {"name": "terminal", "arguments": dado.get("updatedInput", {})})["result"] if passou else {"isError": True, "content": []}
            texto = "".join(c.get("text", "") for c in resposta.get("content", []))
            conferir("o terminal do servidor roda um comando PowerShell DENTRO do cercado (a conta é a `srt-sandbox`) e devolve o acento inteiro",
                     passou and not resposta.get("isError") and "olá do cercado" in texto and CONTA_DO_CERCADO in texto.lower(), texto[-500:])

            # ---------------------------------------------------------------- 4. a esteira sem `sh`
            (produto / "esteira-comandos.txt").write_text("testar: python testes/rodar.py\ntestes: testes/*.py\n", encoding="utf-8")
            (produto / "testes").mkdir(exist_ok=True)
            (produto / "testes" / "rodar.py").write_text(
                "import pathlib\n"
                "texto = pathlib.Path('src/ola.txt').read_text(encoding='utf-8')\n"
                "assert 'olá, açaí' in texto, texto\n"
                "print('todos os testes passaram')\n", encoding="utf-8")
            git(produto, "add", "esteira-comandos.txt", "testes")
            git(produto, "commit", "-q", "-m", "o dono põe os testes\n\nDelta-11: instalado")
            antes_da_esteira = git(produto, "rev-parse", "HEAD")
            tem_sh = shutil.which("sh") is not None
            passou, dado = liberado("mcp__delta11__esteira", {"argumentos": ["back", "src/ola.txt"]})
            resposta = cliente.pedir("tools/call", {"name": "esteira", "arguments": dado.get("updatedInput", {})})["result"] if passou else {"isError": True, "content": []}
            texto = "".join(c.get("text", "") for c in resposta.get("content", []))
            ultima = [l for l in texto.splitlines() if l.strip()][-1] if texto.strip() else ""
            conferir(f"a esteira, pelo servidor e pelo Python direto (o `sh` {'existe' if tem_sh else 'não existe'} nesta máquina e não é usado), entrega `src/ola.txt` e termina em ENTROU",
                     passou and not resposta.get("isError") and ultima == "ENTROU", texto[-1200:])
            depois = git(produto, "rev-parse", "HEAD")
            # O servidor devolve o resumo da esteira (`ENTROU`); o que os testes escreveram fica no relato dela (`.delta-11/esteira/back-*.log`), citado no resumo.
            relato = "".join(a.read_text(encoding="utf-8", errors="replace") for a in sorted((produto / ".delta-11" / "esteira").glob("back-*.log")))
            conferir("o que a esteira entregou ficou no git: um commit novo (`Esteira: entrou`) com o `src/ola.txt` de acento, e os testes rodaram no PowerShell numa cópia limpa",
                     depois != antes_da_esteira and "Esteira: entrou" in git(produto, "log", "-1", "--format=%B")
                     and git(produto, "show", "HEAD:src/ola.txt").replace("\r\n", "\n") == "olá, açaí" and "python testes/rodar.py" in texto and "todos os testes passaram" in relato,
                     (antes_da_esteira, depois, texto[-300:], relato[-400:]))
            codigo, _, erro = rodar_o_vigia(trava, antes("Bash", {"command": "python .claude/hooks/delta-11/esteira.py back src/ola.txt"}))
            conferir("a trava continua barrando a esteira chamada fora do jeito `sh esteira ...` (só o servidor a roda pelo Python)", codigo == 2, (codigo, erro[-200:]))
        finally:
            cliente.encerrar()

        # ---------------------------------------------------------------- 5. a impressão digital
        digital = carregar("impressao_digital_da_prova", MOTOR / "ganchos" / "impressao_digital.py")
        foto_existe = digital.ativa(produto) and digital.caminho_do_registro(produto).is_file()
        conferir("a foto da impressão digital existe para o produto do Claude Code (sem a porta do Codex, no Windows) e fica fora da pasta, na casa", foto_existe
                 and casa in digital.caminho_do_registro(produto).parents, digital.caminho_do_registro(produto))
        comparado = subprocess.run([sys.executable, "-I", "-B", str(ganchos / "impressao_digital.py"), "--comparar", str(produto)], capture_output=True, text=True, encoding="utf-8", env=ambiente)
        conferir("depois da esteira e das escritas liberadas, a comparação diz `Nada mudou` (a entrega do código do produto não é o que a foto vigia)", comparado.returncode == 0 and "Nada mudou" in comparado.stdout, comparado.stdout[-600:])
        renomeada = produto / ".delta-11-renomeada-de-fora"
        os.rename(produto / ".delta-11", renomeada)
        try:
            abertura = rodar_o_vigia(vigia_de("SessionStart"), {"hook_event_name": "SessionStart", "source": "startup", "cwd": str(produto), "agent_type": "atlas", "session_id": "juncao-do-windows"})
            relogio = rodar_o_vigia(vigia_de("PostToolUse"), {"hook_event_name": "PostToolUse", "tool_name": "mcp__delta11__relogio", "tool_input": {}, "cwd": str(produto), "agent_type": "atlas",
                                                              "agent_id": "", "session_id": "juncao-do-windows"})
            texto_da_abertura, texto_do_relogio = contexto_de(abertura[1]), contexto_de(relogio[1])
            conferir("renomear `.delta-11` DE FORA: o aviso de abertura percebe e manda o ATLAS PARAR", "IMPRESSÃO DIGITAL DO PRODUTO MUDOU" in texto_da_abertura and "PARE" in texto_da_abertura
                     and ".delta-11 sumiu" in texto_da_abertura, abertura)
            conferir("renomear `.delta-11` DE FORA: o relógio percebe depois da próxima ferramenta e manda o ATLAS PARAR", "IMPRESSÃO DIGITAL DO PRODUTO MUDOU" in texto_do_relogio
                     and ".delta-11 sumiu" in texto_do_relogio and "PARE" in texto_do_relogio, relogio)
        finally:
            os.rename(renomeada, produto / ".delta-11")
        volta = subprocess.run([sys.executable, "-I", "-B", str(ganchos / "impressao_digital.py"), "--comparar", str(produto)], capture_output=True, text=True, encoding="utf-8", env=ambiente)
        conferir("com o nome de volta, a comparação não vê mais a ausência de `.delta-11`", ".delta-11 sumiu" not in volta.stdout, volta.stdout[-400:])

        # ---------------------------------------------------------------- 6. a chave de uma IA no Gerenciador de Credenciais
        ajudante = carregar("ajudante_do_cofre_da_prova", FERRAMENTAS / "chave-do-cofre.py")
        entrada = f"PULSO_JUNCAO_{os.getpid()}"
        segredo = "chave-de-mentira-" + os.urandom(6).hex()
        try:
            codigo_de_guardar = ajudante.guardar_a_chave(entrada, gaveta=win, perguntar=lambda _pergunta: segredo)
            ambiente_do_cofre = dict(ambiente)
            existe = subprocess.run([sys.executable, "-I", "-B", str(FERRAMENTAS / "chave-do-cofre.py"), "--existe", entrada], capture_output=True, text=True, encoding="utf-8", env=ambiente_do_cofre)
            falta = subprocess.run([sys.executable, "-I", "-B", str(FERRAMENTAS / "chave-do-cofre.py"), "--existe", entrada + "_NAO"], capture_output=True, text=True, encoding="utf-8", env=ambiente_do_cofre)
            lida = subprocess.run([sys.executable, "-I", "-B", str(FERRAMENTAS / "chave-do-cofre.py"), entrada], capture_output=True, text=True, encoding="utf-8", env=ambiente_do_cofre)
            conferir("a chave guardada no Gerenciador de Credenciais é achada (`--existe`: 0; entrada que não existe: 1) e o ajudante a imprime inteira, sem mais nada",
                     codigo_de_guardar == 0 and existe.returncode == 0 and falta.returncode == 1 and lida.returncode == 0 and lida.stdout == segredo + "\n" and not lida.stderr.strip(),
                     (codigo_de_guardar, existe.returncode, falta.returncode, lida.returncode, lida.stderr[-200:]))
            vazia = ajudante.guardar_a_chave(entrada + "_VAZIA", gaveta=win, perguntar=lambda _pergunta: "   ")
            conferir("uma chave em branco não é guardada", vazia == 2 and win.ler_chave_da_ia(entrada + "_VAZIA") == "")
        finally:
            win.apagar_credencial(win.alvo_da_chave_da_ia(entrada))
        perfil = carregar("perfil_de_ia_da_prova", FERRAMENTAS / "perfil_de_ia.py")
        comando = perfil.comando_da_chave("API_X")
        conferir("o comando da chave no Windows leva aspas duplas e barras normais (o shell do Claude Code lá é o Git Bash; as aspas simples do `shlex.quote` não valem)",
                 comando.startswith('"') and '"' in comando[1:] and "\\" not in comando and comando.endswith(" API_X") and "'" not in comando, comando)

    print(f"\n{len(falhas)} caso(s) errado(s); {time.monotonic() - inicio:.0f} s")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
