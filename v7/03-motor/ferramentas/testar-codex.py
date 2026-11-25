#!/usr/bin/env python3
"""Pulso do Codex (ganchos/motores/codex.py e o vigia que o usa): eventos simulados no formato do Codex 0.170.0, nunca o Codex de verdade.

O formato (campos de entrada, nomes das ferramentas, saída aceita) vem do código-fonte do Codex na marca rust-v0.170.0 (o tradutor cita cada arquivo);
o que só o programa rodando prova está no roteiro do ensaio (reports/2026-11-18-etapa-1/roteiro-do-ensaio.md). Prova:
  (a) o tradutor: cada ferramenta do Codex vira a ferramenta que a trava sabe conferir (o patch com todos os arquivos, o terminal, chamar, mensagem,
      parar, ler imagem, cada ferramenta do servidor do Delta-11), o papel vem de `agent_type` (sem ele, o ATLAS; `default` e agente sem papel, nada),
      e qualquer coisa inesperada nas ferramentas do servidor recusa;
  (b) o vigia (trava.py codex) barra e libera como o do Claude Code, sem CLAUDE_PROJECT_DIR (a pasta é a de quem tem o gancho);
  (c) o carimbo: só quando a trava libera uma ferramenta do servidor, `allow` com `updatedInput` igual aos argumentos mais o carimbo; o servidor o aceita
      uma vez e o recusa na segunda; o `Bash` e o `apply_patch` nunca são carimbados; sem chave, nada é carimbado e o motivo chega ao agente;
  (d) o `apply_patch` em `.delta-11/` é barrado (o que a trava vê; o que ela não vê é a impressão digital, testada em testar-impressao-digital);
  (e) o `SubagentStop` escreve `{}`; (f) a conversa do Codex se sabe viva pelo processo e pelo arquivo dela; (g) a captura dos eventos liga e desliga;
  (h) o relógio e o aviso de abertura falam o formato do Codex;
  (i) a porta do MiniMax (o Codex com o MiniMax como cérebro): a junção do config.toml da casa dela, o atalho `delta11-minimax` com um `codex` e um cofre de mentira (nunca o Codex
      nem o cofre de verdade, nada de internet) e a proteção dos atalhos.
A chave do carimbo e as conversas moram numa casa de mentira (DELTA11_PULSO_CASA, com a marca `.pulso-de-mentira`): a casa de verdade não é tocada.
Uso: python3 testar-codex.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import stat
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
GANCHOS = MOTOR / "ganchos"
PROGRAMA = "codex"
PROCESSOS: list = []


def carregar(nome: str, arquivo: Path):
    especificacao = importlib.util.spec_from_file_location(nome, arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


SERVIDOR_DO_PULSO = carregar("pulso_do_servidor", MOTOR / "ferramentas" / "testar-servidor.py")
CARIMBO = SERVIDOR_DO_PULSO.CARIMBO
ID_DO_PRODUTO = SERVIDOR_DO_PULSO.ID_DO_PRODUTO


def patch(*linhas: str) -> str:
    return "*** Begin Patch\n" + "\n".join(linhas) + "\n*** End Patch"


def novo(caminho: str) -> str:
    return patch(f"*** Add File: {caminho}", "+oi")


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
        for programa in ("relogio.py", "guardar-registro.py"):
            (ganchos / programa).write_bytes((GANCHOS / programa).read_bytes())
        SERVIDOR_DO_PULSO.CARIMBO.criar_chave(ID_DO_PRODUTO)
        caminho_da_chave = CARIMBO.caminho_da_chave(ID_DO_PRODUTO)
        sem_projeto = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}  # o Codex não manda CLAUDE_PROJECT_DIR
        git_do_pulso = {**sem_projeto, "GIT_AUTHOR_NAME": "pulso", "GIT_AUTHOR_EMAIL": "p@x", "GIT_COMMITTER_NAME": "pulso", "GIT_COMMITTER_EMAIL": "p@x"}

        def evento(papel: str, ferramenta: str, entrada, hook: str = "PreToolUse", agente: str = "", **mais) -> dict:
            """Um evento com todos os campos que o Codex 0.170.0 manda (pre-tool-use.command.input.schema.json)."""
            e = {"session_id": "esta-conversa", "turn_id": "turno-1", "transcript_path": None, "cwd": str(p), "hook_event_name": hook, "model": "gpt-5.2",
                 "permission_mode": "default", "tool_name": ferramenta, "tool_input": entrada, "tool_use_id": "call_abc123", **mais}
            if papel:
                e["agent_type"] = papel
            if agente or papel:
                e["agent_id"] = agente or f"019e-{papel}"
            return e

        def gancho(programa: str, e: dict | str, *argumentos: str, ambiente: dict | None = None) -> subprocess.CompletedProcess:
            texto = e if isinstance(e, str) else json.dumps(e, ensure_ascii=False)
            return subprocess.run([sys.executable, "-B", str(ganchos / programa), *(argumentos or (PROGRAMA,))], input=texto, capture_output=True, text=True,
                                  encoding="utf-8", env=ambiente or sem_projeto)

        def vigia(papel: str, ferramenta: str, entrada, **mais) -> subprocess.CompletedProcess:
            return gancho("trava.py", evento(papel, ferramenta, entrada, **mais))

        # ---------- (a) o tradutor ----------
        codex = carregar("codex_do_pulso", ganchos / "motores" / "codex.py")
        servidor = carregar("servidor_do_pulso", GANCHOS / "servidor-mcp.py")
        tradutor = codex.traduzir

        def traduzido(papel: str, ferramenta: str, entrada, **mais) -> dict:
            return tradutor(evento(papel, ferramenta, entrada, **mais))
        conferir("(a) a ferramenta de patch com cinco marcas (Add, Update, Delete, Move to, e uma marca com espaços em volta) traz todos os arquivos, na ordem",
                 traduzido("front", "apply_patch", {"command": patch("*** Add File: a.js", "+x", "*** Update File: b.js", "@@", "-1", "+2", "*** Delete File: c.js",
                                                                     "*** Update File: d.js", "*** Move to: e.js", "  *** Add File: f.js  ", "+y")})["arquivos"] == ["a.js", "b.js", "c.js", "d.js", "e.js", "f.js"])
        conferir("(a) a linha de conteúdo (começa por +) com cara de marcador não vira arquivo",
                 traduzido("front", "apply_patch", {"command": patch("*** Add File: a.js", "+*** Add File: .delta-11/luz.md", "+texto")})["arquivos"] == ["a.js"])
        for nome, texto in (("sem Begin Patch", "*** Add File: a.js\n+x\n*** End Patch"), ("sem End Patch", "*** Begin Patch\n*** Add File: a.js\n+x"),
                            ("sem arquivo nenhum", patch("@@", "+x")), ("marca sem caminho", patch("*** Add File: ", "+x"))):
            try:
                tradutor(evento("front", "apply_patch", {"command": texto}))
                certo = False
            except ValueError as erro:
                certo = getattr(erro, "mostrar", False) and "apply_patch" in str(erro)
            conferir(f"(a) patch {nome}: o tradutor recusa, dizendo por quê", certo)
        conferir("(a) `Bash` vira o terminal (command), `view_image` vira leitura (path)",
                 traduzido("front", "Bash", {"command": "ls"})["dados"] == {"command": "ls"} and traduzido("front", "view_image", {"path": "/x/a.png"})["ferramenta"] == "Read"
                 and traduzido("front", "view_image", {"path": "/x/a.png"})["dados"] == {"file_path": "/x/a.png"})
        chama = traduzido("atlas", "spawn_agent", {"task_name": "cronos_c3", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-3/"})
        conferir("(a) `spawn_agent` vira `Agent` (subagent_type, prompt, o nome da tarefa), e a chamada é sempre em segundo plano",
                 chama["ferramenta"] == "Agent" and chama["dados"]["subagent_type"] == "cronos" and chama["dados"]["prompt"].startswith("Conduza")
                 and chama["dados"]["task_name"] == "cronos_c3" and chama["chamada_assincrona"] is True, repr(chama))
        conferir("(a) `spawn_agent` com a mensagem em `items` também leva o texto",
                 "Conduza" in traduzido("atlas", "spawn_agent", {"agent_type": "cronos", "items": [{"type": "text", "text": "Conduza .delta-11/quadro/camada-3/"}]})["dados"]["prompt"])
        for nome in ("send_message", "send_input", "multi_agent_v1send_input", "followup_task"):
            m = traduzido("atlas", nome, {"target": "cronos_c3", "message": "oi"})
            conferir(f"(a) `{nome}` vira `SendMessage` (para quem, o texto)", m["ferramenta"] == "SendMessage" and m["dados"] == {"to": "cronos_c3", "message": "oi"}, repr(m))
        conferir("(a) o filho que manda mensagem à conversa principal (root, /root, main) manda a `main`",
                 all(traduzido("cronos", "send_message", {"target": alvo, "message": "x"})["dados"]["to"] == "main" for alvo in ("root", "/root", "main", "Parent")))
        for nome in ("close_agent", "multi_agent_v1close_agent", "interrupt_agent"):
            m = traduzido("atlas", nome, {"target": "cronos_c3"})
            conferir(f"(a) `{nome}` vira `TaskStop` (task_id)", m["ferramenta"] == "TaskStop" and m["dados"] == {"task_id": "cronos_c3"}, repr(m))
        conferir("(a) `wait_agent`, `list_agents` e `resume_agent` ficam com o nome que o Codex deu (a trava só barra o que conhece)",
                 all(traduzido("atlas", n, {})["ferramenta"] == n for n in ("wait_agent", "list_agents", "resume_agent")))
        mapeadas = {"ler": ("Read", {"file_path": "a"}, []), "buscar": ("Grep", {"pattern": "x", "path": "src"}, []), "listar": ("Glob", {"pattern": "**/*.js"}, []),
                    "escrever": ("Write", {"file_path": "a", "content": "c"}, ["a"]), "editar": ("Edit", {"file_path": "a", "old_string": "o", "new_string": "n"}, ["a"]),
                    "terminal": (codex.ferramenta_do_terminal(), {"command": "ls"}, []), "esteira": ("Bash", {"command": "sh esteira front a.js 'b c.js'"}, []), "relogio": ("relogio", {}, [])}
        entradas = {"ler": {"caminho": "a"}, "buscar": {"padrao": "x", "caminho": "src", "glob": "*.js"}, "listar": {"padrao": "**/*.js"}, "escrever": {"caminho": "a", "conteudo": "c"},
                    "editar": {"caminho": "a", "antigo": "o", "novo": "n"}, "terminal": {"comando": "ls"}, "esteira": {"argumentos": ["front", "a.js", "b c.js"]}, "relogio": {}}
        for curto, (ferramenta, dados, arquivos) in mapeadas.items():
            m = traduzido("front", f"mcp__delta11__{curto}", {**entradas[curto], "carimbo": "lixo"})
            conferir(f"(a) `mcp__delta11__{curto}` vira `{ferramenta}` na mesma entrada que o servidor confere, e o carimbo que vier é ignorado",
                     m["ferramenta"] == ferramenta and m["dados"] == dados and m["arquivos"] == arquivos and m["carimbo_de"]["ferramenta"] == curto
                     and "carimbo" not in m["carimbo_de"]["argumentos"] and m["pasta"] == str(p), repr(m))
        copia = traduzido("cronos", "mcp__delta11__esteira", {"argumentos": ["cronos", "--nova-copia", "cand-a"]})  # Cópias pela esteira (Codex e Kimi)
        conferir("(a) Cópias pela esteira: `esteira` com `--nova-copia` vira a linha `sh esteira cronos --nova-copia cand-a`, a que a trava confere",
                 copia["ferramenta"] == "Bash" and copia["dados"] == {"command": "sh esteira cronos --nova-copia cand-a"} and copia["papel"] == "cronos", repr(copia))
        caixa = traduzido("front", "mcp__delta11__caixa_do_produto", {"argumentos": ["npm", "test"]})
        conferir("(a) `caixa_do_produto` vira o comando da caixa do mapa da trava", caixa["dados"]["command"] == "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py npm test", repr(caixa))
        conferir("(a) o argumento `pasta` das ferramentas do servidor vira a pasta do pedido (relativa à raiz do produto, como o servidor faz)",
                 traduzido("front", "mcp__delta11__ler", {"caminho": "a", "pasta": ".claude/worktrees/agent-candidata1"})["pasta"] == str(p / ".claude/worktrees/agent-candidata1"))
        inesperados = [("ferramenta que não existe", "mcp__delta11__apagar_tudo", {}), ("argumento que não existe", "mcp__delta11__ler", {"caminho": "a", "papel": "atlas"}),
                       ("argumento de outro tipo", "mcp__delta11__ler", {"caminho": 3}), ("lista com número", "mcp__delta11__esteira", {"argumentos": ["front", 3]}),
                       ("sem o argumento que pede", "mcp__delta11__escrever", {"caminho": "a"}), ("entrada que não é objeto", "mcp__delta11__ler", "caminho=a"),
                       ("aspa simples num argumento da esteira", "mcp__delta11__esteira", {"argumentos": ["front", "a'b"]})]
        for nome, ferramenta, entrada in inesperados:
            try:
                tradutor(evento("front", ferramenta, entrada))
                certo = False
            except ValueError as erro:
                certo = getattr(erro, "mostrar", False)
            conferir(f"(a) nas ferramentas do servidor, {nome}: o tradutor recusa", certo)
        papel = lambda **e: tradutor({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "ls"}, **e})["papel"]
        conferir("(a) o papel vem de agent_type (em minúsculas); sem ele, a conversa principal é o ATLAS; agente sem tipo e `default` não são papel",
                 papel(agent_type="FRONT", agent_id="a1") == "front" and papel() == "atlas" and papel(agent_id="a1") == "" and papel(agent_type="default", agent_id="a1") == "default")
        abertura = tradutor({"hook_event_name": "SessionStart", "session_id": "s", "source": "resume", "cwd": "/x", "transcript_path": "/t.jsonl", "model": "m", "permission_mode": "default"})
        inicio = tradutor(evento("cronos", "", None, hook="SubagentStart"))
        fim = tradutor(evento("cronos", "", None, hook="SubagentStop", agent_transcript_path="/u/.codex/sessions/2026/11/18/rollout-x-a1.jsonl", last_assistant_message="ok", stop_hook_active=False))
        depois = tradutor(evento("documentador", "apply_patch", {"command": novo(".delta-11/estado/x.md")}, hook="PostToolUse", tool_response="ok"))
        conferir("(a) abertura, início e fim de agente e depois da ferramenta: o evento comum, a conversa, a do agente (só no fim) e os arquivos do patch",
                 abertura["evento"] == "abertura" and abertura["origem"] == "resume" and abertura["papel"] == "atlas" and abertura["conversa"] == "/t.jsonl"
                 and inicio["evento"] == "inicio-de-agente" and inicio["papel"] == "cronos" and inicio["conversa_do_agente"] == ""
                 and fim["evento"] == "fim-de-agente" and fim["conversa_do_agente"].endswith("rollout-x-a1.jsonl")
                 and depois["evento"] == "depois" and depois["arquivos"] == [str(p / ".delta-11/estado/x.md")], repr((abertura, inicio, fim, depois)))
        nomes_do_servidor = {f["name"]: set(f["inputSchema"]["properties"]) - {"carimbo"} for f in servidor.ferramentas_do_servidor(True, True)}
        conferir("(a) as ferramentas e os argumentos que o tradutor aceita são exatamente os do servidor-mcp.py (uma lista só de cada lado)",
                 nomes_do_servidor == codex.ARGUMENTOS_DO_SERVIDOR and codex.CAMPO_DO_CARIMBO == CARIMBO.CAMPO, f"{nomes_do_servidor} / {codex.ARGUMENTOS_DO_SERVIDOR}")
        amostras = ["a.js", "b c.js", "x;y", "a$(b)", "ç ã", "", "--raiz", "'", "a\nb"]
        iguais = True
        for amostra in amostras:
            try:
                de_la = servidor.argumento_do_terminal(amostra)
            except ValueError:
                de_la = None
            try:
                daqui = codex.argumento_do_terminal(amostra)
            except ValueError:
                daqui = None
            iguais = iguais and de_la == daqui
        conferir("(a) o argumento da linha da esteira é posto entre aspas como o servidor-mcp.py põe (a linha que a trava confere é a que o servidor monta)", iguais)

        # ---------- (b) o vigia: barra e libera como o do Claude Code ----------
        casos = [
            ("(b)(d) FRONT, apply_patch: arquivo novo no código do território passa (e a ferramenta não é carimbada)", "FRONT", "apply_patch", {"command": novo("src/telas/novo.js")}, 0, ""),
            ("(b) FRONT, apply_patch: um arquivo que já existe passa", "front", "apply_patch", {"command": patch("*** Update File: src/telas/inicio.js", "@@", "-a", "+b")}, 0, ""),
            ("(d) FRONT, apply_patch em .delta-11/: barrado", "front", "apply_patch", {"command": novo(".delta-11/luz.md")}, 2, "não escreve em"),
            ("(d) FRONT, apply_patch em .delta-11/ pela marca com espaços em volta: barrado", "front", "apply_patch", {"command": patch("*** Add File: src/telas/a.js", "+x", "   *** Add File: .delta-11/luz.md   ", "+y")}, 2, "não escreve em"),
            ("(d) FRONT, apply_patch de dois arquivos, o segundo em .git/: barra a ação inteira", "front", "apply_patch", {"command": patch("*** Update File: src/telas/inicio.js", "@@", "-a", "+b", "*** Add File: .git/hooks/pre-commit", "+x")}, 2, "`.git/`"),
            ("(d) FRONT, apply_patch que move um arquivo do código para .delta-11/: barrado", "front", "apply_patch", {"command": patch("*** Update File: src/telas/inicio.js", "*** Move to: .delta-11/luz.md", "@@", "-a", "+b")}, 2, "não escreve em"),
            ("(d) FRONT, apply_patch em .codex/config.toml: barrado (a configuração do Codex é só do instalador)", "front", "apply_patch", {"command": novo(".codex/config.toml")}, 2, "`.codex/`"),
            ("(d) FRONT, apply_patch fora da pasta (..): barrado", "front", "apply_patch", {"command": novo("../fora.js")}, 2, "fora da pasta"),
            ("(d) apply_patch sem arquivo nenhum: barrado, com o motivo do tradutor", "front", "apply_patch", {"command": patch("@@", "+x")}, 2, "não diz nenhum arquivo"),
            ("(b) a conversa principal (sem agent_type) é o ATLAS: o papel que a trava confere é atlas, e o ATLAS não escreve código", "", "apply_patch", {"command": novo("src/telas/novo.js")}, 2, "o papel atlas não escreve em"),
            ("(b) a mesma escrita, com agent_type front, passa", "front", "apply_patch", {"command": novo("src/telas/novo.js")}, 0, ""),
            ("(b) agente chamado sem tipo (agent_id sem agent_type): sem papel, barra", "", "Bash", {"command": "ls"}, 2, "papel desconhecido"),
            ("(b) agente chamado `default` (sem papel do Delta-11): barra", "default", "Bash", {"command": "ls"}, 2, "papel desconhecido"),
            ("(b) o terminal do FRONT: `ls` passa", "front", "Bash", {"command": "ls src"}, 0, ""),
            ("(b) o terminal do FRONT: mexer no git barra", "front", "Bash", {"command": "git commit -m x"}, 2, "história do git"),
            ("(b) o terminal vigiado do REVISOR: gravar arquivo barra", "revisor", "Bash", {"command": "echo oi > src/x.js"}, 2, "é vigiado"),
            ("(b) o ATLAS chama o ARQUITETO", "", "spawn_agent", {"task_name": "arq_1", "agent_type": "arquiteto", "message": "Reescreva as regras"}, 0, ""),
            ("(b) o ATLAS não chama o FRONT", "", "spawn_agent", {"task_name": "f_1", "agent_type": "front", "message": "faça"}, 2, "não chama o front"),
            ("(b) chamada sem agent_type: barra", "", "spawn_agent", {"task_name": "x_1", "message": "faça"}, 2, "diz qual papel chama"),
            ("(b) ler imagem do cofre das chaves pessoais (view_image em ~/.ssh): barrado", "front", "view_image", {"path": str(Path.home() / ".ssh" / "id_ed25519")}, 2, "de quem usa o computador"),
            ("(b) ler imagem do código: passa", "front", "view_image", {"path": "src/telas/inicio.js"}, 0, ""),
            ("(b) ferramenta de outro servidor MCP: barrada (o Delta-11 não a conhece)", "front", "mcp__outro__apagar", {"x": 1}, 2, "ferramenta de fora"),
            ("(b) wait_agent, list_agents e update_plan passam", "", "wait_agent", {"targets": ["a1"]}, 0, ""),
            ("(b) o CRONOS manda mensagem à conversa principal (target root)", "cronos", "send_message", {"target": "root", "message": "oi"}, 0, ""),
            ("(b) o FRONT não manda mensagem", "front", "send_message", {"target": "root", "message": "oi"}, 2, "não manda mensagem"),
        ]
        for nome, papel_, ferramenta, entrada, esperado, trecho in casos:
            feito = vigia(papel_, ferramenta, entrada, **({"agente": "019e-agente-sem-tipo"} if "agent_id sem agent_type" in nome else {}))
            if "agent_id sem agent_type" in nome:  # o evento do agente chamado sem tipo: tira o agent_type que o auxiliar põe
                e = evento("", ferramenta, entrada, agente="019e-agente-sem-tipo")
                feito = gancho("trava.py", e)
            if papel_ == "default":
                feito = gancho("trava.py", evento("default", ferramenta, entrada))
            certo = feito.returncode == esperado and (trecho in feito.stderr if esperado == 2 else feito.stdout == "")
            conferir(nome, certo, f"saiu {feito.returncode}: {feito.stderr.strip()[:200]} | {feito.stdout[:120]}")
        sem_cwd = vigia("front", "Bash", {"command": "ls"})
        conferir("(b) o vigia do Codex não precisa de CLAUDE_PROJECT_DIR (a pasta é a de quem tem o gancho)", sem_cwd.returncode == 0 and "CLAUDE_PROJECT_DIR" not in sem_projeto)
        quebrado = gancho("trava.py", "isto não é json")
        conferir("(b) JSON quebrado: barra", quebrado.returncode == 2 and "não conseguiu ler o pedido" in quebrado.stderr, quebrado.stderr)

        # ---------- chamar e mandar mensagem: o nome da tarefa que o Codex dá ao agente ----------
        chamada = vigia("", "spawn_agent", {"task_name": "cronos_c9", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-9/ agora"})
        conferir("(b) o ATLAS liga o CRONOS de uma camada nova (a trava anota o pedido com o nome da tarefa)", chamada.returncode == 0 and chamada.stdout == "", chamada.stderr)
        segundo = vigia("", "spawn_agent", {"task_name": "cronos_c10", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-10/ agora"})
        conferir("(b) um segundo CRONOS logo em seguida: barra (um por vez)", segundo.returncode == 2 and "acabou de ser ligado" in segundo.stderr, segundo.stderr)
        sem_quadro = vigia("", "spawn_agent", {"task_name": "cronos_x", "agent_type": "cronos", "message": "Conduza a camada"})
        conferir("(b) o CRONOS sem a pasta do quadro na mensagem: barra", sem_quadro.returncode == 2 and "diz a pasta do quadro" in sem_quadro.stderr)
        inicio_do_cronos = gancho("cronos-vivo.py", evento("cronos", "", None, hook="SubagentStart", agente="ag-c9"))
        registro_c9 = next((json.loads(a.read_text(encoding="utf-8")) for a in (ganchos / "vivos").glob("*.json") if json.loads(a.read_text(encoding="utf-8")).get("agente") == "ag-c9"), {})
        conferir("(b) o início do CRONOS acha o pedido, grava o agentId e o nome da tarefa, e o programa é o codex",
                 registro_c9.get("tarefa") == "cronos_c9" and registro_c9.get("quadro") == "camada-9" and registro_c9.get("motor") == "codex" and registro_c9.get("trabalhando") is True, repr(registro_c9))
        gancho("relogio.py", evento("", "spawn_agent", {"task_name": "cronos_c9", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-9/ agora"},
                                    hook="PostToolUse", tool_response={"agent_id": "ag-c9", "task_name": "/root/cronos_c9"}))
        for nome, alvo, esperado in (("pelo nome da tarefa", "cronos_c9", 0), ("pelo caminho canônico da tarefa", "/root/cronos_c9", 0), ("pelo agentId", "ag-c9", 0), ("por um nome que não é de nenhum CRONOS", "cronos_outro", 2),
                                     ("por tarefa de outro pai com o mesmo nome curto", "/root/outro/cronos_c9", 2),
                                     ("sem alvo", "", 2)):
            feito = vigia("", "send_message", {"target": alvo, "message": "siga"})
            conferir(f"(b) o ATLAS manda mensagem ao CRONOS {nome}", feito.returncode == esperado and (esperado == 0 or "só manda mensagem a um CRONOS desta conversa" in feito.stderr), feito.stderr)
        for alvo, sessao in (("/root/outro/cronos_c9", "esta-conversa"), ("ag-c9", "outra-conversa")):
            recusado = vigia("", "close_agent", {"target": alvo}, session_id=sessao)
            conferir("(b) parar exige identidade exata e a sessão do CRONOS: " + alvo + " / " + sessao,
                     recusado.returncode == 2 and "só para um CRONOS desta conversa" in recusado.stderr, recusado.stderr)
        parar = vigia("", "close_agent", {"target": "cronos_c9"})
        registro_depois = next((json.loads(a.read_text(encoding="utf-8")) for a in (ganchos / "vivos").glob("*.json") if json.loads(a.read_text(encoding="utf-8")).get("agente") == "ag-c9"), {})
        conferir("(b) o ATLAS pode parar o CRONOS, mas a autorização anterior ainda não o dá como parado", parar.returncode == 0 and registro_depois.get("trabalhando") is True, repr(registro_depois))
        fim_da_chamada = gancho("relogio.py", evento("", "close_agent", {"target": "cronos_c9"}, hook="PostToolUse",
                                                    tool_response={"previous_status": "running"}))
        registro_depois = next((json.loads(a.read_text(encoding="utf-8")) for a in (ganchos / "vivos").glob("*.json") if json.loads(a.read_text(encoding="utf-8")).get("agente") == "ag-c9"), {})
        conferir("(b) só o resultado confirmado de parar faz o CRONOS deixar de contar", fim_da_chamada.returncode == 0 and registro_depois.get("trabalhando") is False, repr(registro_depois))

        # ---------- (c) o carimbo ----------
        def carimbado(papel_: str, ferramenta: str, entrada: dict) -> tuple[subprocess.CompletedProcess, dict | None]:
            feito = vigia(papel_, f"mcp__delta11__{ferramenta}", entrada)
            try:
                return feito, json.loads(feito.stdout)["hookSpecificOutput"] if feito.stdout else None
            except (ValueError, KeyError):
                return feito, None
        feito, saida = carimbado("front", "ler", {"caminho": "src/telas/inicio.js"})
        atualizado = (saida or {}).get("updatedInput", {})
        conferir("(c) FRONT lê o código dele pelo servidor: o vigia libera com `allow` e `updatedInput` (os argumentos mais o carimbo do papel front)",
                 feito.returncode == 0 and saida and saida["hookEventName"] == "PreToolUse" and saida["permissionDecision"] == "allow" and atualizado.get("caminho") == "src/telas/inicio.js"
                 and re.fullmatch(r"front:\d+-[0-9a-f]{24}:[0-9a-f]{64}", atualizado.get("carimbo", "")) and set(saida) == {"hookEventName", "permissionDecision", "updatedInput"},
                 f"{feito.stdout[:300]} {feito.stderr[:200]}")
        cliente = SERVIDOR_DO_PULSO.Cliente(p, "--carimbo", casa=casa)
        try:
            cliente.pedir("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "pulso", "version": "1"}})
            cliente.enviar({"jsonrpc": "2.0", "method": "notifications/initialized"})

            def pelo_servidor(argumentos: dict, ferramenta: str) -> tuple[bool, str]:
                resposta = cliente.pedir("tools/call", {"name": ferramenta, "arguments": argumentos})["result"]
                return bool(resposta.get("isError")), "".join(c.get("text", "") for c in resposta["content"])
            erro, texto = pelo_servidor(atualizado, "ler")
            conferir("(c) o servidor aceita o carimbo que o vigia pôs, uma vez (o FRONT lê o código)", not erro and "console.log" in texto, texto)
            erro, texto = pelo_servidor(atualizado, "ler")
            conferir("(c) a mesma chamada com o mesmo carimbo, uma segunda vez: o servidor recusa", erro and "já foi usado" in texto, texto)
            sem_carimbo = {k: v for k, v in atualizado.items() if k != "carimbo"}
            erro, texto = pelo_servidor(sem_carimbo, "ler")
            conferir("(c) sem o carimbo (o vigia não rodou: pasta não confiável ou vigias não aprovados): o servidor recusa", erro and "não traz o carimbo do vigia" in texto, texto)
            feito, saida = carimbado("front", "escrever", {"caminho": "src/telas/novo.js", "conteudo": "ok\n"})
            erro, texto = pelo_servidor((saida or {}).get("updatedInput", {}), "escrever")
            conferir("(c) FRONT escreve no código dele pelo servidor: vigia libera, servidor escreve", feito.returncode == 0 and not erro and (p / "src/telas/novo.js").read_text(encoding="utf-8") == "ok\n", f"{feito.stderr} {texto}")
            erro, texto = pelo_servidor((saida or {}).get("updatedInput", {}) | {"conteudo": "outro texto\n"}, "escrever")
            conferir("(c) o carimbo não vale para argumentos diferentes dos que o vigia viu (o servidor confere a assinatura)", erro and "sem papel confirmado" in texto, texto)
            feito, saida = carimbado("", "terminal", {"comando": "ls"})
            erro, texto = pelo_servidor((saida or {}).get("updatedInput", {}), "terminal")
            conferir("(c) o ATLAS tem o terminal vigiado (2026-11-21): o vigia carimba e o servidor roda o comando de olhar", feito.returncode == 0 and not erro and "src" in texto, f"{feito.stderr} {texto}")
        finally:
            cliente.encerrar()
        for nome, papel_, ferramenta, entrada, trecho in (
                ("FRONT lê o cofre", "front", "ler", {"caminho": ".delta-11/cofre/chave.txt"}, "não lê"),
                ("FRONT escreve em .delta-11/", "front", "escrever", {"caminho": ".delta-11/luz.md", "conteudo": "x"}, "não escreve em"),
                ("FRONT edita o .git", "front", "editar", {"caminho": ".git/config", "antigo": "a", "novo": "b"}, "`.git/`"),
                ("FRONT manda o terminal gravar no git", "front", "terminal", {"comando": "git commit -m x"}, "história do git"),
                ("FRONT entrega à esteira em nome de outro", "front", "esteira", {"argumentos": ["engine", "a.js"]}, "entrega com o próprio nome"),
                ("FRONT pede uma ferramenta que o servidor não tem", "front", "apagar", {}, "não é uma ferramenta do servidor"),
                ("FRONT pede um argumento que a ferramenta não tem", "front", "ler", {"caminho": "a", "papel": "atlas"}, "não tem o argumento"),
                ("FRONT pede a tela do app (só o Revisor usa)", "front", "tela_do_app", {"argumentos": ["ver"]}, "não usa a tela do app"),
                ("FRONT pede uma cópia de candidata pela esteira", "front", "esteira", {"argumentos": ["front", "--nova-copia", "cand-a"]}, "não cria cópias de candidata"),
                ("o CRONOS pede a cópia com um arquivo junto", "cronos", "esteira", {"argumentos": ["cronos", "--nova-copia", "cand-a", "a.js"]}, "exatamente assim")):
            feito, saida = carimbado(papel_, ferramenta, entrada)
            conferir(f"(c) {nome}: a trava barra, e nada é carimbado", feito.returncode == 2 and feito.stdout == "" and trecho in feito.stderr and "TRAVA DO DELTA-11" in feito.stderr, f"{feito.returncode} {feito.stderr[:200]} {feito.stdout[:100]}")
        feito = vigia("front", "mcp__delta11__ler", "caminho=a")
        conferir("(c) a entrada que não é um objeto: a trava barra", feito.returncode == 2 and "não são um objeto" in feito.stderr, feito.stderr)
        for nome, papel_, ferramenta, entrada in (("a esteira com o próprio nome", "front", "esteira", {"argumentos": ["front", "src/telas/novo.js"]}),
                                                  ("o CRONOS pedindo a cópia de uma candidata pela esteira", "cronos", "esteira", {"argumentos": ["cronos", "--nova-copia", "cand-a"]}),
                                                  ("a caixa do produto", "front", "caixa_do_produto", {"argumentos": ["npm", "test"]}), ("o relógio", "", "relogio", {})):
            feito, saida = carimbado(papel_, ferramenta, entrada)
            conferir(f"(c) {nome}: libera e carimba (o papel que a trava viu)", feito.returncode == 0 and saida and saida["updatedInput"]["carimbo"].startswith((papel_ or "atlas") + ":"), f"{feito.stderr[:200]} {feito.stdout[:100]}")
        for nome, ferramenta, entrada, papel_ in (("o `Bash`", "Bash", {"command": "ls src"}, "front"), ("o `apply_patch`", "apply_patch", {"command": novo("src/telas/outro.js")}, "front")):
            feito = vigia(papel_, ferramenta, entrada)
            conferir(f"(c) {nome} liberado nunca é carimbado (a saída é vazia)", feito.returncode == 0 and feito.stdout == "", feito.stdout[:100])
        chave_antes = caminho_da_chave.read_bytes()
        caminho_da_chave.rename(caminho_da_chave.with_name("guardada"))
        feito, _ = carimbado("front", "ler", {"caminho": "src/telas/inicio.js"})
        conferir("(c) sem a chave do produto: a trava barra (nada é carimbado) e diz o motivo, com o jeito de resolver", feito.returncode == 2 and feito.stdout == "" and "não deu para carimbar" in feito.stderr and "--atualizar" in feito.stderr, feito.stderr)
        caminho_da_chave.with_name("guardada").rename(caminho_da_chave)
        if os.name == "nt":
            print("  pulado — (c) a chave com permissão aberta (644): o Windows não tem bits de permissão")
        else:
            os.chmod(caminho_da_chave, 0o644)
            feito, _ = carimbado("front", "ler", {"caminho": "src/telas/inicio.js"})
            conferir("(c) com a chave de permissão aberta (644): a trava barra", feito.returncode == 2 and "permissão aberta" in feito.stderr, feito.stderr)
            os.chmod(caminho_da_chave, 0o600)
        conferir("(c) a chave voltou como estava, e a casa de verdade não foi tocada", caminho_da_chave.read_bytes() == chave_antes and (os.name == "nt" or stat.S_IMODE(caminho_da_chave.stat().st_mode) == 0o600)
                 and not (Path.home() / ".delta-11" / "chaves" / ID_DO_PRODUTO).exists())
        (p / ".delta-11" / "pausa.md").write_text("Situação: pausado\n", encoding="utf-8")
        pausado, _ = carimbado("front", "escrever", {"caminho": "src/telas/novo.js", "conteudo": "x"})
        lendo, _ = carimbado("front", "ler", {"caminho": "src/telas/inicio.js"})
        (p / ".delta-11" / "pausa.md").unlink()
        conferir("(c) a pausa do dono vale nas ferramentas do servidor (escrever barra; ler continua)", pausado.returncode == 2 and "o dono pausou" in pausado.stderr and lendo.returncode == 0, pausado.stderr)

        # ---------- (k) o Claude Code no Windows: o mesmo vigia carimba as ferramentas do servidor do Delta-11 (Junção do Windows) ----------
        # No Windows os papéis do Claude Code não têm `Bash` e trabalham por `mcp__delta11__*`; o vigia `trava.py claude-code` traduz como o do Codex e devolve o
        # carimbo em `updatedInput` (https://code.claude.com/docs/en/hooks, "PreToolUse decision control"). Na ferramenta de sempre ele continua mudo.
        def vigia_do_claude(papel_: str, ferramenta: str, entrada, **mais) -> subprocess.CompletedProcess:
            e = {"session_id": "esta-conversa", "transcript_path": "/u/.claude/projects/-p/esta-conversa.jsonl", "cwd": str(p), "permission_mode": "default", "hook_event_name": "PreToolUse",
                 "tool_name": ferramenta, "tool_input": entrada, "tool_use_id": "toolu_abc123", "agent_type": papel_, "agent_id": f"ag-{papel_}", **mais}
            return subprocess.run([sys.executable, "-B", str(ganchos / "trava.py"), "claude-code"], input=json.dumps(e, ensure_ascii=False), capture_output=True, text=True, encoding="utf-8",
                                  env={**sem_projeto, "CLAUDE_PROJECT_DIR": str(p)})
        feito = vigia_do_claude("front", "mcp__delta11__escrever", {"caminho": "src/telas/açaí.js", "conteudo": "olá\n"})
        liberado_pelo_claude = json.loads(feito.stdout)["hookSpecificOutput"] if feito.stdout else {}
        conferir("(k) Claude Code: FRONT escreve pelo servidor: o vigia libera com `allow` e `updatedInput` (os argumentos, com acento, mais o carimbo do papel front)",
                 feito.returncode == 0 and liberado_pelo_claude.get("permissionDecision") == "allow" and liberado_pelo_claude["updatedInput"]["caminho"] == "src/telas/açaí.js"
                 and re.fullmatch(r"front:\d+-[0-9a-f]{24}:[0-9a-f]{64}", liberado_pelo_claude["updatedInput"].get("carimbo", "")), f"{feito.stdout[:300]} {feito.stderr[:200]}")
        cliente = SERVIDOR_DO_PULSO.Cliente(p, "--carimbo", casa=casa)
        try:
            cliente.pedir("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "pulso", "version": "1"}})
            cliente.enviar({"jsonrpc": "2.0", "method": "notifications/initialized"})
            resposta = cliente.pedir("tools/call", {"name": "escrever", "arguments": liberado_pelo_claude.get("updatedInput", {})})["result"]
            conferir("(k) Claude Code: o servidor aceita o carimbo do vigia do Claude Code e escreve o arquivo (caminho e conteúdo com acento)",
                     not resposta.get("isError") and (p / "src/telas/açaí.js").read_text(encoding="utf-8") == "olá\n", resposta)
            repetida = cliente.pedir("tools/call", {"name": "escrever", "arguments": liberado_pelo_claude["updatedInput"]})["result"]
            conferir("(k) Claude Code: o mesmo carimbo de novo, o servidor recusa", repetida.get("isError") is True and "já foi usado" in repetida["content"][0]["text"], repetida)
        finally:
            cliente.encerrar()
        for nome, papel_, ferramenta, entrada, trecho in (("FRONT escreve em .delta-11/ pelo servidor", "front", "mcp__delta11__escrever", {"caminho": ".delta-11/luz.md", "conteudo": "x"}, "não escreve em"),
                                                          ("FRONT pede uma ferramenta que o servidor não tem", "front", "mcp__delta11__apagar", {}, "não é uma ferramenta do servidor"),
                                                          ("FRONT pede um argumento que a ferramenta não tem", "front", "mcp__delta11__ler", {"caminho": "a", "papel": "atlas"}, "não tem o argumento")):
            feito = vigia_do_claude(papel_, ferramenta, entrada)
            conferir(f"(k) Claude Code: {nome}: a trava barra e nada é carimbado", feito.returncode == 2 and feito.stdout == "" and trecho in feito.stderr, f"{feito.returncode} {feito.stdout[:100]} {feito.stderr[:200]}")
        for nome, ferramenta, entrada in (("o `Read`", "Read", {"file_path": str(p / "src/telas/inicio.js")}), ("o `Write` em src/", "Write", {"file_path": str(p / "src/telas/outro.js"), "content": "x"})):
            feito = vigia_do_claude("front", ferramenta, entrada)
            conferir(f"(k) Claude Code: {nome} liberado nunca é carimbado nem muda (a saída é vazia)", feito.returncode == 0 and feito.stdout == "", feito.stdout[:100])
        feito = vigia_do_claude("front", "Write", {"file_path": str(p / ".git" / "config"), "content": "x"})
        conferir("(k) Claude Code: o vigia continua barrando o `Write` no `.git` (como sempre)", feito.returncode == 2 and "TRAVA DO DELTA-11" in feito.stderr, feito.stderr[:200])
        traducao = carregar("claude_do_pulso", ganchos / "motores" / "claude_code.py")
        conferir("(k) Claude Code: no Windows `claude.exe` e `Claude.EXE` são o programa `claude`, e `python.exe` não; fora do Windows o nome continua exato (`claude.exe` não vale)",
                 traducao.nome_e_o_claude("claude.exe", "nt") and traducao.nome_e_o_claude("Claude.EXE", "nt") and not traducao.nome_e_o_claude("python.exe", "nt")
                 and traducao.nome_e_o_claude("/usr/local/bin/claude", "posix") and not traducao.nome_e_o_claude("claude.exe", "posix"))
        conferir("(k) o terminal do servidor vira `PowerShell` para a trava no Windows e `Bash` no Mac, para o Codex, o Kimi Code e o Kilo (que herda o do Kimi)",
                 codex.ferramenta_do_terminal("nt") == "PowerShell" and codex.ferramenta_do_terminal("posix") == "Bash" and codex.ferramenta_do_terminal() == ("PowerShell" if os.name == "nt" else "Bash")
                 and carregar("kimi_do_pulso", ganchos / "motores" / "kimi_code.py").ferramenta_do_terminal("nt") == "PowerShell")

        # ---------- (e) o SubagentStop ----------
        fim_do_cronos = evento("cronos", "", None, hook="SubagentStop", agente="ag-c9", agent_transcript_path=None, last_assistant_message="pronto", stop_hook_active=False)
        fim_do_documentador = evento("documentador", "", None, hook="SubagentStop", agente="ag-d1", agent_transcript_path=None, last_assistant_message="pronto", stop_hook_active=False)
        for nome, programa, e in (("o registro de CRONOS", "cronos-vivo.py", fim_do_cronos), ("o guardador do registro (Documentador)", "guardar-registro.py", fim_do_documentador)):
            codex_diz = gancho(programa, e, ambiente=git_do_pulso)
            claude_diz = gancho(programa, {"hook_event_name": "SubagentStop", "agent_type": e["agent_type"], "agent_id": e["agent_id"], "session_id": "esta-conversa"}, "claude-code", ambiente={**git_do_pulso, "CLAUDE_PROJECT_DIR": str(p)})
            conferir(f"(e) {nome}, no SubagentStop do Codex, escreve `{{}}` (JSON válido) e sai 0; no Claude Code continua sem escrever nada",
                     codex_diz.returncode == 0 and codex_diz.stdout.strip() == "{}" and json.loads(codex_diz.stdout) == {} and claude_diz.returncode == 0 and claude_diz.stdout == "",
                     f"{codex_diz.stdout!r} {codex_diz.stderr[:150]} / {claude_diz.stdout!r}")
        # ---------- (h) relógio e aviso de abertura ----------
        relogio = gancho("relogio.py", evento("", "apply_patch", {"command": novo(".delta-11/luz-nova.md")}, hook="PostToolUse", tool_response="ok"))
        aviso = json.loads(relogio.stdout or "{}").get("hookSpecificOutput", {})
        conferir("(h) o relógio do ATLAS fala o formato do Codex (additionalContext depois da ferramenta, igual ao do Claude Code)",
                 relogio.returncode == 0 and aviso.get("hookEventName") == "PostToolUse" and aviso.get("additionalContext", "").startswith("Hora agora (motor do Delta-11): "), relogio.stdout[:200])
        (p / ".delta-11" / "estado").mkdir(exist_ok=True)
        (p / ".delta-11" / "estado" / "x.md").write_text("um dois três quatro\n", encoding="utf-8")
        relogio = gancho("relogio.py", evento("documentador", "apply_patch", {"command": novo(".delta-11/estado/x.md")}, hook="PostToolUse", tool_response="ok"))
        conferir("(h) o relógio do Documentador conta as palavras do arquivo que o patch escreveu", "x.md: 4 palavras" in relogio.stdout, relogio.stdout[:300])
        abertura = gancho("situacao.py", {"session_id": "esta-conversa", "transcript_path": None, "cwd": str(p), "hook_event_name": "SessionStart", "model": "gpt-5.2", "permission_mode": "default", "source": "startup"})
        conferir("(h) o aviso de abertura chega como texto simples (que o Codex põe na conversa)", abertura.returncode == 0 and abertura.stdout.startswith("Situação do produto, contada pelo motor"), abertura.stdout[:200])

        # ---------- (f) a conversa do Codex se sabe viva pelo processo e pelo arquivo dela ----------
        (raiz / "bin").mkdir()
        vivo = SERVIDOR_DO_PULSO.TRAVA_DO_PULSO.processo_falso(raiz / "bin", "codex")
        PROCESSOS.append(vivo)
        intruso = SERVIDOR_DO_PULSO.TRAVA_DO_PULSO.processo_falso(raiz / "bin", "outro-programa")
        PROCESSOS.append(intruso)
        time.sleep(0.3)
        pasta_do_dia = casa / ".codex" / "sessions" / "2026" / "11" / "18"
        pasta_do_dia.mkdir(parents=True)

        def conversa(id_: str, idade_em_segundos: float, sufixo: str = ".jsonl") -> Path:
            arquivo = pasta_do_dia / f"rollout-2026-11-18T10-00-00-{id_}{sufixo}"
            arquivo.write_text("{}\n", encoding="utf-8")
            os.utime(arquivo, (time.time() - idade_em_segundos,) * 2)
            return arquivo
        conversa("conv-recente", 60)
        conversa("conv-parada", 3 * 3600)
        conversa("conv-comprimida", 120, ".jsonl.zst")
        def viva(pid: int, sessao: str = "") -> bool:
            """O `processo_vivo` do tradutor instalado no produto, num processo à parte (como o gancho o roda), olhando a casa de mentira."""
            codigo = ("import importlib.util,sys\nsys.path.insert(0, sys.argv[1])\nspec = importlib.util.spec_from_file_location('codex_instalado', sys.argv[1] + '/motores/codex.py')\n"
                      "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\nprint(m.processo_vivo(int(sys.argv[2]), sys.argv[3]))")
            feito = subprocess.run([sys.executable, "-I", "-B", "-c", codigo, str(ganchos), str(pid), sessao], capture_output=True, text=True, env={**sem_projeto, "DELTA11_PULSO_CASA": str(casa)}, encoding="utf-8")
            return feito.stdout.strip() == "True" if feito.returncode == 0 else feito.stderr
        conferir("(f) um processo chamado codex, sem conversa conhecida: vivo (vale o processo)", viva(vivo.pid) is True)
        conferir("(f) com o arquivo da conversa mexido há pouco: vivo", viva(vivo.pid, "conv-recente") is True and viva(vivo.pid, "conv-comprimida") is True)
        conferir("(f) com o arquivo da conversa parado há três horas (mais que silencio_max): a conversa não conta mais como viva", viva(vivo.pid, "conv-parada") is False)
        conferir("(f) sem o arquivo da conversa (o Codex ainda não o criou): vale o processo", viva(vivo.pid, "conv-que-nao-existe") is True)
        conferir("(f) uma sessão com barra ou `..` nunca sai da pasta das conversas: trata como sem arquivo", viva(vivo.pid, "../../x") is True and codex.arquivo_da_conversa("../../x") is None)  # (a função solta, no módulo do pulso)
        conferir("(f) um número de processo que agora é de outro programa não conta como vivo", viva(intruso.pid, "conv-recente") is False)
        conferir("(f) um processo que não existe: não vive", viva(999999) is False and viva(0) is False)
        conferir("(f) a pasta das conversas é a da casa de mentira dos pulsos", codex.pasta_das_conversas() == casa / ".codex" / "sessions")
        # A atividade do pai não prova a do filho: o CRONOS também precisa do próprio sinal recente.
        registro = {"agente": "a51codex", "quadro": "camada-51", "sessao": "conv-parada", "pid": vivo.pid, "motor": "codex", "trabalhando": True,
                    "conversa_do_agente": str(conversa("a51codex", 60))}
        (ganchos / "vivos" / "a51codex.json").write_text(json.dumps(registro), encoding="utf-8")
        mensagem = {"task_name": "cronos_c51", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-51/ agora"}
        morta = vigia("", "spawn_agent", mensagem)
        conferir("(f) uma conversa do Codex parada há três horas deixa de segurar a camada dela: o ATLAS liga outro CRONOS", morta.returncode == 0, morta.stderr)
        for pedido_anotado in (ganchos / "vivos").glob("pedido-*camada-51*.json"):
            pedido_anotado.unlink()
        (ganchos / "vivos" / "a51codex.json").write_text(json.dumps({**registro, "sessao": "conv-recente"}), encoding="utf-8")
        viva_ainda = vigia("", "spawn_agent", mensagem)
        conferir("(f) a mesma conversa com o arquivo mexido há pouco continua segurando a camada: o segundo CRONOS barra", viva_ainda.returncode == 2 and "trabalha em outra conversa" in viva_ainda.stderr, viva_ainda.stderr)
        (ganchos / "vivos" / "a51codex.json").unlink()

        # ---------- (g) a captura dos eventos de verdade ----------
        captura = raiz / "captura"
        entrada_bruta = json.dumps(evento("front", "Bash", {"command": "ls src"}), ensure_ascii=False)
        ligada = gancho("trava.py", entrada_bruta, ambiente={**sem_projeto, "DELTA11_CAPTURAR_EVENTOS": str(captura)})
        guardados = sorted(captura.glob("*.json")) if captura.is_dir() else []
        conferir("(g) com DELTA11_CAPTURAR_EVENTOS ligada, o vigia guarda a entrada bruta num arquivo da pasta (o nome diz a hora e o gancho) e continua decidindo igual",
                 ligada.returncode == 0 and len(guardados) == 1 and guardados[0].read_text(encoding="utf-8") == entrada_bruta and guardados[0].name.endswith("-trava.json"), f"{ligada.stderr} {guardados}")
        gancho("relogio.py", entrada_bruta.replace("PreToolUse", "PostToolUse"), ambiente={**sem_projeto, "DELTA11_CAPTURAR_EVENTOS": str(captura)})
        conferir("(g) o relógio também guarda (um arquivo por chamada de gancho)", len(list(captura.glob("*.json"))) == 2)
        desligada = gancho("trava.py", entrada_bruta, ambiente={**sem_projeto})
        gancho("trava.py", entrada_bruta, ambiente={**sem_projeto, "DELTA11_CAPTURAR_EVENTOS": ""})
        conferir("(g) sem a variável (ou com ela vazia), não guarda nada", desligada.returncode == 0 and len(list(captura.glob("*.json"))) == 2 and not (raiz / "capturas-que-nao-devia-existir").exists())
        arquivo_no_caminho = raiz / "arquivo-comum"
        arquivo_no_caminho.write_text("x", encoding="utf-8")
        quebrada = gancho("trava.py", entrada_bruta, ambiente={**sem_projeto, "DELTA11_CAPTURAR_EVENTOS": str(arquivo_no_caminho / "pasta")})
        conferir("(g) com a pasta da captura impossível de criar, o vigia decide igual (a captura nunca atrapalha)", quebrada.returncode == 0 and quebrada.stdout == "", quebrada.stderr)
        barrada = gancho("trava.py", json.dumps(evento("front", "Bash", {"command": "git commit -m x"})), ambiente={**sem_projeto, "DELTA11_CAPTURAR_EVENTOS": str(captura)})
        conferir("(g) a captura guarda também o pedido que a trava barra", barrada.returncode == 2 and len(list(captura.glob("*.json"))) == 3)
        claude = gancho("trava.py", json.dumps({"agent_type": "front", "tool_name": "Bash", "tool_input": {"command": "ls"}, "cwd": str(p), "session_id": "s"}), "claude-code",
                        ambiente={**sem_projeto, "CLAUDE_PROJECT_DIR": str(p), "DELTA11_CAPTURAR_EVENTOS": str(captura)})
        conferir("(g) o Claude Code não captura nada, mesmo com a variável (a captura é do tradutor do Codex)", claude.returncode == 0 and len(list(captura.glob("*.json"))) == 3, claude.stderr)

        # ---------- (i) a porta do MiniMax: o Codex com o MiniMax como cérebro ----------
        # A junção do config.toml da casa dela (config_do_minimax.py), o atalho `delta11-minimax` (sh) e o `.cmd`. Nunca o `codex` de verdade, nunca o cofre de verdade e nada de
        # internet: o `codex` é um script que só grava o que recebeu, e a chave é uma linha FALSA de um `chaves-das-ias.env` da casa de mentira.
        porta_do_minimax = MOTOR / "porta-de-entrada" / "minimax"
        junta = carregar("config_do_minimax_do_pulso", MOTOR / "ferramentas" / "config_do_minimax.py")
        confianca = '[projects."/x"]\ntrust_level = "trusted"\n'
        feito_vazio = junta.juntar("")
        lido_vazio = tomllib.loads(feito_vazio)
        conferir("(i) a casa nova (config.toml vazio) ganha o fornecedor MiniMax inteiro, como a documentação do Codex e da MiniMax pedem, sem chave",
                 lido_vazio == {"model_provider": "minimax", "model": "MiniMax-M3.1-Flash", "model_context_window": 524288, "forced_login_method": "api",
                                "model_providers": {"minimax": {"name": "MiniMax", "base_url": "https://api.minimax.io/v1", "wire_api": "responses", "env_key": "MINIMAX_API_KEY"}}}
                 and "sk-" not in feito_vazio, feito_vazio)
        junto = junta.juntar(confianca)
        lido_junto = tomllib.loads(junto)
        conferir("(i) a junção preserva o `[projects.\"/x\"] trust_level` que o Codex gravou, e o arquivo continua TOML válido",
                 lido_junto["projects"] == {"/x": {"trust_level": "trusted"}}, junto)
        conferir("(i) as chaves soltas `model_provider` e `model` ficam no NÍVEL DE CIMA (conferido com tomllib), nunca dentro do `[projects]`, e antes de qualquer [tabela] do texto",
                 lido_junto["model_provider"] == "minimax" and lido_junto["model"] == "MiniMax-M3.1-Flash" and "model" not in lido_junto["projects"]["/x"] and "model_provider" not in lido_junto["projects"]["/x"]
                 and junto.index("model_provider =") < junto.index("[projects") and junto.index("model =") < junto.index("[projects"), junto)
        conferir("(i) uma segunda instalação não duplica o bloco: o texto sai igual e há uma só tabela do fornecedor", junta.juntar(junto) == junto and junto.count("[model_providers.minimax]") == 1
                 and junto.count(junta.INICIO) == 2 and junto.count(junta.FIM) == 2)
        # A reserva do tomli: o python3 que vem no Mac é o 3.9, sem `tomllib`. Com o `tomllib` bloqueado (como lá), as duas junções carregam o tomli de
        # bibliotecas-de-terceiros/ e a do MiniMax dá o mesmo texto; o leitor do instalador também cai no tomli.
        sem_tomllib = subprocess.run([sys.executable, "-I", "-B", "-c",
                                      "import importlib.util, json, sys; sys.modules['tomllib'] = None\n"
                                      "def carregar(nome, caminho):\n"
                                      "    e = importlib.util.spec_from_file_location(nome, caminho); m = importlib.util.module_from_spec(e); e.loader.exec_module(m); return m\n"
                                      "minimax = carregar('m', sys.argv[1]); kimi = carregar('k', sys.argv[2])\n"
                                      "print(json.dumps({'leitores': [minimax.tomllib.__name__, kimi.tomllib.__name__], 'texto': minimax.juntar(sys.argv[3])}))",
                                      str(MOTOR / "ferramentas" / "config_do_minimax.py"), str(MOTOR / "ferramentas" / "config_do_kimi.py"), confianca],
                                     capture_output=True, text=True, encoding="utf-8")
        resposta_sem_tomllib = json.loads(sem_tomllib.stdout or "{}") if sem_tomllib.returncode == 0 else {}
        conferir("(i) sem o `tomllib` (o Python 3.9 do Mac), as junções do MiniMax e do Kimi usam o tomli de bibliotecas-de-terceiros/, e a do MiniMax dá o mesmo texto",
                 resposta_sem_tomllib.get("leitores") == ["tomli", "tomli"] and resposta_sem_tomllib.get("texto") == junto, sem_tomllib.stderr[-800:])
        instalador_sem_tomllib = subprocess.run([sys.executable, "-I", "-B", "-c",
                                                 "import importlib.util, sys; sys.modules['tomllib'] = None\n"
                                                 "e = importlib.util.spec_from_file_location('instalar_sem_tomllib', sys.argv[1]); m = importlib.util.module_from_spec(e); e.loader.exec_module(m)\n"
                                                 "print(m.leitor_de_toml().__name__, m.leitor_de_toml().loads('a = 1')['a'])",
                                                 str(MOTOR / "ferramentas" / "instalar.py")], capture_output=True, text=True, encoding="utf-8")
        conferir("(i) sem o `tomllib`, o leitor de TOML do instalador é o tomli e lê", instalador_sem_tomllib.returncode == 0 and instalador_sem_tomllib.stdout.split() == ["tomli", "1"],
                 instalador_sem_tomllib.stderr[-800:])
        depois_do_codex = junto + '\n[projects."/y"]\ntrust_level = "trusted"\n'  # o Codex confia numa pasta nova: escreve a tabela no fim, depois do bloco
        rejunto = tomllib.loads(junta.juntar(depois_do_codex))
        conferir("(i) o que o Codex grava depois (outra pasta de confiança, no fim do arquivo) também se preserva na junção seguinte", rejunto["projects"] == {"/x": {"trust_level": "trusted"}, "/y": {"trust_level": "trusted"}}
                 and rejunto["model_provider"] == "minimax" and rejunto["model_providers"]["minimax"]["env_key"] == "MINIMAX_API_KEY")
        com_chaves_soltas = tomllib.loads(junta.juntar('approval_policy = "on-request"\n# um comentário do dono\n' + confianca + '[model_providers.outro]\nname = "Outro"\n'))
        conferir("(i) as chaves soltas do dono (que já estavam no alto) e os outros fornecedores dele ficam como estavam", com_chaves_soltas["approval_policy"] == "on-request"
                 and com_chaves_soltas["model_providers"]["outro"] == {"name": "Outro"} and com_chaves_soltas["model_providers"]["minimax"]["name"] == "MiniMax")
        com_crlf = junta.juntar(confianca.replace("\n", "\r\n"))
        conferir("(i) o fim de linha do arquivo (CRLF) se mantém, e o resultado ainda é TOML", "\r\n" in com_crlf and "\n" not in com_crlf.replace("\r\n", "") and tomllib.loads(com_crlf)["model_provider"] == "minimax")
        for nome, ruim in (("com `model` solto do dono fora do bloco", 'model = "gpt-5"\n'), ("com `model_provider` solto do dono fora do bloco", 'model_provider = "openai"\n'),
                           ("com o fornecedor minimax já escrito pelo dono fora do bloco", '[model_providers.minimax]\nname = "x"\n'), ("que não é TOML", "isto = = não\n")):
            try:
                junta.juntar(ruim)
                recusou = False
            except junta.ConfigRecusada as recusa:
                recusou = str(recusa) != ""
            conferir(f"(i) a junção recusa um config.toml {nome}, sem mudar nada", recusou)
        perfis_de_ia = json.loads((MOTOR / "agentes" / "perfis-de-ia.json").read_text(encoding="utf-8"))
        servidor_do_pulso = carregar("servidor_da_porta_do_minimax", GANCHOS / "servidor-mcp.py")
        conferir("(i) o modelo da casa é o dos perfis do MiniMax; a variável da chave é a que o servidor já tira do terminal dos agentes; as entradas do atalho são as dos perfis",
                 junta.MODELO == perfis_de_ia["minimax-assinatura"]["modelo_forte"] == perfis_de_ia["minimax-api"]["modelo_forte"] and junta.VARIAVEL_DA_CHAVE in servidor_do_pulso.CHAVES_DE_IA
                 and perfis_de_ia["_apelidos"]["minimax"] == "minimax-api" and perfis_de_ia["minimax-assinatura"]["entrada_do_cofre"] == "ASSINATURA_MINIMAX"
                 and perfis_de_ia["minimax-api"]["entrada_do_cofre"] == "API_MINIMAX"
                 and 'minimax-assinatura) ENTRADA="ASSINATURA_MINIMAX"' in (porta_do_minimax / "delta11-minimax").read_text(encoding="utf-8")
                 and 'minimax-api | minimax) ENTRADA="API_MINIMAX"' in (porta_do_minimax / "delta11-minimax").read_text(encoding="utf-8"))
        mapa_do_minimax = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
        conferir("(i) os atalhos `delta11-minimax` e `delta11-minimax.cmd` estão entre o que o terminal de nenhum papel grava, e `~/.delta-11` (a casa dele e o arquivo de chaves) está entre o que o terminal não lê",
                 {"delta11-minimax", "delta11-minimax.cmd"} <= set(mapa_do_minimax["lugares_que_o_terminal_nao_grava"]) and "~/.delta-11" in mapa_do_minimax["lugares_que_o_terminal_nao_le"])
        for atalho_barrado in ("delta11-minimax", "delta11-minimax.cmd"):
            barrado = vigia("front", "apply_patch", {"command": novo(atalho_barrado)})
            conferir(f"(i) o FRONT escrevendo `{atalho_barrado}` pela ferramenta de patch é barrado pela trava", barrado.returncode == 2, barrado.stderr)
        texto_cmd = (porta_do_minimax / "delta11-minimax.cmd").read_bytes()
        cmd_ascii = texto_cmd.decode("ascii", errors="replace")
        conferir("(i) o `.cmd` do Windows: fim de linha CRLF, só ASCII, a casa em %USERPROFILE%\\.delta-11\\codex-minimax, o CODEX_HOME dela, o `codex %*` na pasta do produto, as duas entradas, a frase do trocar-ia e a do arquivo de chaves",
                 b"\r\n" in texto_cmd and b"\n" not in texto_cmd.replace(b"\r\n", b"") and all(c < 128 for c in texto_cmd)
                 and 'set "CASA=%USERPROFILE%\\.delta-11\\codex-minimax"' in cmd_ascii and 'set "CODEX_HOME=%CASA%"' in cmd_ascii and "codex %*" in cmd_ascii and 'cd /d "%RAIZ%"' in cmd_ascii
                 and "ASSINATURA_MINIMAX" in cmd_ascii and "API_MINIMAX" in cmd_ascii and "trocar-ia.py" in cmd_ascii and "minimax-assinatura" in cmd_ascii and "chaves-das-ias.env" in cmd_ascii and "--guardar" in cmd_ascii
                 and "motor\\VERSAO" in cmd_ascii and "ajudante-do-cofre.txt" in cmd_ascii and "MINIMAX_API_KEY" in cmd_ascii)
        conferir("(i) as duas versões mínimas dos atalhos são a mesma (0.170.0) e a do instalador",
                 re.search(r'VERSAO_MINIMA="([\d.]+)"', (porta_do_minimax / "delta11-minimax").read_text(encoding="utf-8")).group(1) == ".".join(re.findall(r"VERSAO_MINIMA_\d=(\d+)", cmd_ascii)) == "0.170.0")
        conferir("(i) os atalhos não levam chave, caminho desta máquina, nem comando que o Delta-11 não pediu (login, --yolo, perfil)",
                 all(trecho not in (porta_do_minimax / n).read_text(encoding="utf-8", errors="replace") for n in ("delta11-minimax", "delta11-minimax.cmd")
                     for trecho in ("sk-cp-", "sk-api-", str(Path.home()), "/Users/", "codex login", "--yolo", "--dangerously", "--profile", "-c model")))
        if os.name == "nt":
            print("  pulado — o atalho delta11-minimax (roteiro sh): no Windows o atalho é o .cmd, que só se confere pelo texto aqui (a prova de verdade é do ensaio no Windows)")
        else:
            chave_da_assinatura, chave_da_api = "sk-cp-CHAVE-FALSA-DA-ASSINATURA-0001", "sk-api-CHAVE-FALSA-DA-API-0002"
            pessoal = raiz / "casa-pessoal-do-minimax"  # o HOME de mentira, com a marca da casa de mentira: nada do computador de verdade é tocado
            casa_do_atalho = pessoal / ".delta-11" / "codex-minimax"
            casa_do_atalho.mkdir(parents=True)
            (pessoal / CARIMBO.MARCA_DA_CASA_DE_MENTIRA).write_text("", encoding="utf-8")
            (casa_do_atalho / "config.toml").write_text(junta.juntar(confianca), encoding="utf-8", newline="\n")
            ajudante_real = MOTOR / "ferramentas" / "chave-do-cofre.py"
            (casa_do_atalho / "ajudante-do-cofre.txt").write_text(f"{sys.executable}\n{ajudante_real}\n", encoding="utf-8", newline="\n")
            arquivo_de_chaves = pessoal / ".delta-11" / "chaves-das-ias.env"
            conteudo_das_chaves = f"# chaves FALSAS do pulso\nASSINATURA_MINIMAX={chave_da_assinatura}\nAPI_MINIMAX={chave_da_api}\n"
            arquivo_de_chaves.write_text(conteudo_das_chaves, encoding="utf-8", newline="\n")
            produto_do_minimax = raiz / "produto-do-minimax"
            (produto_do_minimax / ".delta-11" / "motor").mkdir(parents=True)

            def dizer_a_ia(ia: str) -> None:
                (produto_do_minimax / ".delta-11" / "motor" / "VERSAO").write_text(json.dumps({"delta11": "v7", "ia": ia, "portas": ["codex", "minimax"]}, indent=1) + "\n", encoding="utf-8")
            atalho_do_produto = produto_do_minimax / "delta11-minimax"
            shutil.copy2(porta_do_minimax / "delta11-minimax", atalho_do_produto)
            falso_bin = raiz / "bin-falso-do-minimax"
            falso_bin.mkdir()
            registro_do_codex = raiz / "o-que-o-codex-recebeu.txt"
            (falso_bin / "codex").write_text('#!/bin/sh\nif [ "$1" = "--version" ]; then echo "codex-cli $VERSAO_DO_CODEX_FALSO"; exit 0; fi\n'
                                             f'echo "args=$* chave=$MINIMAX_API_KEY casa=$CODEX_HOME pasta=$(pwd -P)" > "{registro_do_codex}"\n', encoding="utf-8")
            (falso_bin / "codex").chmod(0o755)

            def abrir_minimax(ia: str, *args: str, versao: str = "0.170.0", com_codex: bool = True, atalho_em: Path = atalho_do_produto, ambiente: dict | None = None) -> tuple[int, str, str, str]:
                dizer_a_ia(ia)
                registro_do_codex.unlink(missing_ok=True)
                caminho = f"{falso_bin}:/usr/bin:/bin" if com_codex else "/usr/bin:/bin"
                feito = subprocess.run(["/bin/sh", str(atalho_em), *args], capture_output=True, text=True, encoding="utf-8", cwd=raiz,
                                       env={"PATH": caminho, "HOME": str(pessoal), "DELTA11_PULSO_CASA": str(pessoal),
                                            "VERSAO_DO_CODEX_FALSO": versao, **(ambiente or {})})
                return feito.returncode, registro_do_codex.read_text(encoding="utf-8").strip() if registro_do_codex.is_file() else "", feito.stderr, feito.stdout
            todas_as_saidas: list[str] = []
            esperado_da_casa = f"casa={casa_do_atalho} pasta={produto_do_minimax}"

            codigo, recebeu, erro, saida = abrir_minimax("minimax-assinatura")
            todas_as_saidas += [erro, saida]
            conferir("(i) com `ia: minimax-assinatura`, o `codex` de mentira recebe `MINIMAX_API_KEY` com a chave da entrada ASSINATURA_MINIMAX e `CODEX_HOME` da casa, e abre na raiz do produto",
                     codigo == 0 and recebeu == f"args= chave={chave_da_assinatura} {esperado_da_casa}", f"{codigo} {recebeu} {erro}")
            codigo, recebeu, erro, saida = abrir_minimax("minimax-api", "--continue")
            conferir("(i) com `ia: minimax-api`, usa a entrada API_MINIMAX, e o que o dono digita depois do atalho passa ao `codex`", codigo == 0 and recebeu == f"args=--continue chave={chave_da_api} {esperado_da_casa}", f"{codigo} {recebeu} {erro}")
            codigo, recebeu, erro, saida = abrir_minimax("minimax")
            conferir("(i) o apelido `minimax` (o nome antigo, de produtos já instalados) também usa API_MINIMAX", codigo == 0 and recebeu == f"args= chave={chave_da_api} {esperado_da_casa}", f"{codigo} {recebeu} {erro}")
            codigo, recebeu, erro, saida = abrir_minimax("minimax-assinatura", ambiente={"MINIMAX_API_KEY": "chave-solta-do-ambiente", "CODEX_HOME": str(raiz / "casa-pessoal-do-codex")})
            conferir("(i) a `MINIMAX_API_KEY` e o `CODEX_HOME` que já estivessem no ambiente do dono não valem: o atalho usa a chave do arquivo e a casa do Delta-11",
                     codigo == 0 and "chave-solta-do-ambiente" not in recebeu and "casa-pessoal-do-codex" not in recebeu and chave_da_assinatura in recebeu and str(casa_do_atalho) in recebeu, recebeu)
            for outra in ("claude", "kimi-api", "glm-assinatura", "deepseek-api", "gateway", ""):
                codigo, recebeu, erro, saida = abrir_minimax(outra)
                todas_as_saidas += [erro, saida]
                conferir(f"(i) com `ia: {outra or '(vazio)'}`, o atalho recusa sem chamar o `codex`, com a frase que ensina o trocar-ia.py e os dois perfis",
                         codigo == 1 and recebeu == "" and "trocar-ia.py" in erro and "minimax-assinatura" in erro and "minimax-api" in erro and str(ajudante_real.parent) in erro, f"{codigo} {recebeu} {erro}")
            arquivo_de_chaves.write_text("# só um comentário\nOUTRA_ENTRADA=x\n", encoding="utf-8", newline="\n")
            for ia, entrada in (("minimax-assinatura", "ASSINATURA_MINIMAX"), ("minimax-api", "API_MINIMAX")):
                codigo, recebeu, erro, saida = abrir_minimax(ia)
                todas_as_saidas += [erro, saida]
                conferir(f"(i) sem a chave de {entrada} no arquivo de chaves, o atalho recusa sem chamar o `codex`, e diz a linha `{entrada}=` do `~/.delta-11/chaves-das-ias.env` e o `--guardar`",
                         codigo == 1 and recebeu == "" and f"{entrada}=" in erro and "chaves-das-ias.env" in erro and f"--guardar {entrada}" in erro, f"{codigo} {recebeu} {erro}")
            arquivo_de_chaves.unlink()
            conferir("(i) sem o arquivo de chaves, recusa do mesmo jeito", abrir_minimax("minimax-assinatura")[0] == 1 and not registro_do_codex.exists())
            arquivo_de_chaves.write_text(conteudo_das_chaves, encoding="utf-8", newline="\n")
            codigo, recebeu, erro, saida = abrir_minimax("minimax-assinatura", versao="0.169.9")
            conferir("(i) com o `codex` mais velho que o 0.170.0, recusa sem chamá-lo e diz como atualizar", codigo == 1 and recebeu == "" and "0.170.0" in erro and "0.169.9" in erro and "npm install -g @openai/codex@latest" in erro, f"{codigo} {recebeu} {erro}")
            conferir("(i) a versão se compara por número, não por texto (0.170.0 e 0.171.0 e 1.0.0 valem; 0.99.0 e 0.169.9 não)",
                     all(abrir_minimax("minimax-assinatura", versao=v)[0] == 0 for v in ("0.170.0", "0.171.0", "0.200.3", "1.0.0")) and all(abrir_minimax("minimax-assinatura", versao=v)[0] == 1 for v in ("0.99.0", "0.169.9")))
            conferir("(i) sem dizer a versão, não abre", abrir_minimax("minimax-assinatura", versao="")[0] == 1)
            codigo, recebeu, erro, saida = abrir_minimax("minimax-assinatura", com_codex=False)
            conferir("(i) sem o comando `codex` no computador, diz isso e não abre", codigo == 1 and "não está instalado" in erro, erro)
            fora_do_produto = raiz / "fora-de-produto-do-minimax"
            fora_do_produto.mkdir()
            shutil.copy2(atalho_do_produto, fora_do_produto / "delta11-minimax")
            codigo, recebeu, erro, saida = abrir_minimax("minimax-assinatura", atalho_em=fora_do_produto / "delta11-minimax")
            conferir("(i) fora da pasta de um produto (sem .delta-11/motor/VERSAO ao lado), o atalho recusa e não chama o `codex`", codigo == 1 and recebeu == "" and "VERSAO" in erro, erro)
            for sem_o_que in ("config.toml", "ajudante-do-cofre.txt"):
                (casa_do_atalho / sem_o_que).rename(casa_do_atalho / f"{sem_o_que}.guardado")
                codigo, recebeu, erro, saida = abrir_minimax("minimax-assinatura")
                conferir(f"(i) sem o {sem_o_que} na casa do Delta-11, o atalho recusa sem chamar o `codex` e manda rodar o instalador", codigo == 1 and recebeu == "" and "instalar.py --atualizar" in erro, erro)
                (casa_do_atalho / f"{sem_o_que}.guardado").rename(casa_do_atalho / sem_o_que)
            (casa_do_atalho / "config.toml").rename(casa_do_atalho / "config.toml.guardado")
            (casa_do_atalho / "config.toml").write_text(confianca, encoding="utf-8")  # uma casa com o config.toml do Codex, mas sem o bloco do Delta-11 (sem o fornecedor MiniMax)
            codigo, recebeu, erro, saida = abrir_minimax("minimax-assinatura")
            conferir("(i) uma casa cujo config.toml não tem o bloco do Delta-11 (o Codex abriria com o fornecedor dele, não o MiniMax) também recusa", codigo == 1 and recebeu == "", erro)
            (casa_do_atalho / "config.toml").unlink()
            (casa_do_atalho / "config.toml.guardado").rename(casa_do_atalho / "config.toml")
            (casa_do_atalho / "ajudante-do-cofre.txt").write_text(f"{sys.executable}\n{raiz / 'nao-existe' / 'chave-do-cofre.py'}\n", encoding="utf-8")
            codigo, recebeu, erro, saida = abrir_minimax("minimax-assinatura")
            conferir("(i) com o ajudante num lugar que não existe mais, recusa sem chamar o `codex`", codigo == 1 and recebeu == "" and "ajudante" in erro, erro)
            (casa_do_atalho / "ajudante-do-cofre.txt").write_text(f"{sys.executable}\n{ajudante_real}\n", encoding="utf-8", newline="\n")
            conferir("(i) a casa arrumada de novo, o atalho volta a abrir", abrir_minimax("minimax-assinatura")[0] == 0)
            lidos = {}
            for pasta_lida in (produto_do_minimax, casa_do_atalho, porta_do_minimax):
                for arquivo in pasta_lida.rglob("*"):
                    if arquivo.is_file():
                        lidos[arquivo] = arquivo.read_bytes()
            conferir("(i) nenhum arquivo do produto, da casa do atalho nem do modelo dos atalhos contém o valor de uma chave, e nenhuma saída do atalho a mostra",
                     bool(lidos) and not any(v.encode() in conteudo for conteudo in lidos.values() for v in (chave_da_assinatura, chave_da_api))
                     and not any(v in texto_da_saida for texto_da_saida in todas_as_saidas for v in (chave_da_assinatura, chave_da_api)), len(lidos))
            conferir("(i) o atalho só roda `codex --version` além de abrir: nada de `login`, `exec`, `--yolo`, perfil nem `-c`",
                     all(c not in (porta_do_minimax / "delta11-minimax").read_text(encoding="utf-8") for c in ("codex login", "codex exec", "--yolo", "--dangerously", "--profile", "codex -c ")))
        for processo in PROCESSOS:
            processo.kill()
            processo.wait()
    if falhas:
        print(f"PULSO DO CODEX FALHOU — {len(falhas)} de {contados[0]}: " + "; ".join(falhas))
        return 1
    print(f"PULSO DO CODEX OK — {contados[0]} casos: o tradutor traduz cada ferramenta e recusa o inesperado, o vigia barra e libera como o do Claude Code, o carimbo só nasce quando a trava "
          "libera e o servidor o aceita uma vez, o `apply_patch` em .delta-11/ é barrado, a conversa se sabe viva pelo arquivo dela, o SubagentStop escreve `{}`, a captura liga e desliga e a porta do MiniMax (a junção do config.toml da casa e o atalho com um `codex` e um cofre de mentira) confere.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
