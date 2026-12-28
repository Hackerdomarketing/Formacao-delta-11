#!/usr/bin/env python3
"""Pulso do Codex (ganchos/motores/codex.py e o vigia que o usa): eventos simulados no formato do Codex 0.175.0, nunca o Codex de verdade.

O formato (campos de entrada, nomes das ferramentas, saída aceita) vem do código-fonte do Codex nas marcas rust-v0.175.0 e rust-v0.177.3 (o tradutor cita cada arquivo);
o que só o programa rodando prova está no roteiro do ensaio (só o Codex de verdade prova). Prova:
  (a) o tradutor: cada ferramenta do Codex vira a ferramenta que a trava sabe conferir (o patch com todos os arquivos, o terminal, chamar, mensagem,
      parar, ler imagem, cada ferramenta do servidor do Delta-11), o papel vem de `agent_type` (sem ele, o ATLAS; `default` e agente sem papel, nada),
      e qualquer coisa inesperada nas ferramentas do servidor recusa; os prefixos de fábrica das ferramentas de agentes viram o nome de fábrica,
      o prefixo desconhecido é barrado, e a chamada `review_only` só é revista (nada se registra);
  (b) o vigia (trava.py codex) barra e libera como o do Claude Code, sem CLAUDE_PROJECT_DIR (a pasta é a de quem tem o gancho);
  (c) o carimbo: só quando a trava libera uma ferramenta do servidor, `allow` com `updatedInput` igual aos argumentos mais o carimbo; o servidor o aceita
      uma vez e o recusa na segunda; o `Bash` e o `apply_patch` nunca são carimbados; sem chave, nada é carimbado e o motivo chega ao agente;
  (d) o `apply_patch` em `.delta-11/` é barrado (o que a trava vê; o que ela não vê é a impressão digital, testada em testar-impressao-digital);
  (e) o `SubagentStop` escreve `{}`; (f) a conversa do Codex se sabe viva pelo processo e pelo arquivo dela; (g) a captura dos eventos liga e desliga;
  (h) o relógio e o aviso de abertura falam o formato do Codex;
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
from pathlib import Path
os.environ.setdefault("DELTA11_SEM_VIGIA", "1")  # as pastas de mentira dos pulsos não ligam o vigia de fora no computador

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
        for programa in ("relogio.py", "guardar-registro.py", "segredos.py"):
            (ganchos / programa).write_bytes((GANCHOS / programa).read_bytes())
        SERVIDOR_DO_PULSO.CARIMBO.criar_chave(ID_DO_PRODUTO)
        caminho_da_chave = CARIMBO.caminho_da_chave(ID_DO_PRODUTO)
        sem_projeto = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}  # o Codex não manda CLAUDE_PROJECT_DIR
        git_do_pulso = {**sem_projeto, "GIT_AUTHOR_NAME": "pulso", "GIT_AUTHOR_EMAIL": "p@x", "GIT_COMMITTER_NAME": "pulso", "GIT_COMMITTER_EMAIL": "p@x"}

        def evento(papel: str, ferramenta: str, entrada, hook: str = "PreToolUse", agente: str = "", **mais) -> dict:
            """Um evento com todos os campos que o Codex 0.175.0 manda (pre-tool-use.command.input.schema.json; a 0.177.3 trouxe `review_only`)."""
            if "spawn_agent" in str(ferramenta) and isinstance(entrada, dict):
                entrada = {"fork_turns": "none", **entrada}  # o jeito certo de chamar (a lei Carga); o caso sem ele está abaixo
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
                                  encoding="utf-8", errors="replace", env=ambiente or sem_projeto)

        def vigia(papel: str, ferramenta: str, entrada, **mais) -> subprocess.CompletedProcess:
            return gancho("trava.py", evento(papel, ferramenta, entrada, **mais))

        # ---------- (a) o tradutor ----------
        codex = carregar("codex_do_pulso", ganchos / "motores" / "codex.py")
        servidor = carregar("servidor_do_pulso", ganchos / "servidor-mcp.py")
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
        conferir("(a) o filho que manda mensagem à conversa principal pelo caminho `/root` (o único que o Codex lê como a principal) manda a `main`",
                 traduzido("cronos", "send_message", {"target": "/root", "message": "x"})["dados"]["to"] == "main")
        conferir("(a) `root`, `main` e `Parent` sem barra ficam como vieram: o Codex os lê como caminho relativo de um filho, não como a principal",
                 all(traduzido("cronos", "send_message", {"target": alvo, "message": "x"})["dados"]["to"] == alvo for alvo in ("root", "main", "Parent")))
        for nome in ("close_agent", "multi_agent_v1close_agent", "interrupt_agent", "stop_agent", "collaborationstop_agent"):
            m = traduzido("atlas", nome, {"target": "cronos_c3"})
            conferir(f"(a) `{nome}` vira `TaskStop` (task_id), e é uma ação de parar que o Codex confirma depois",
                     m["ferramenta"] == "TaskStop" and m["dados"] == {"task_id": "cronos_c3"} and m["acao_de_agente"] == "parar" and m["confirmar_depois"] is True, repr(m))
        # Os prefixos que o Codex cola (0.175.0 e 0.177.3): `collaboration` (V2/V3) e `multi_agent_v1` (V1) viram o nome de fábrica.
        for bruto, de_fabrica in (("collaborationstop_agent", "stop_agent"), ("collaborationpost", "post"), ("multi_agent_v1wait_agent", "wait_agent"),
                                  ("multi_agent_v1resume_agent", "resume_agent")):
            conferir(f"(a) `{bruto}` vira o nome de fábrica `{de_fabrica}`", codex.nome_da_ferramenta(bruto) == de_fabrica and traduzido("atlas", bruto, {})["ferramenta_original"] == de_fabrica)
        conferir("(a) `stop_agent` está entre as ferramentas de parar (como `close_agent`) e `post` entre as de agentes",
                 "stop_agent" in codex.FERRAMENTAS_DE_PARAR and "close_agent" in codex.FERRAMENTAS_DE_PARAR and "post" in codex.FERRAMENTAS_DE_AGENTES)
        conferir("(a) cada prefixo de fábrica (`collaboration`, `collaboration.`, `functions.`, `multi_agent_v1`) colado em cada ferramenta de agentes volta ao nome de fábrica",
                 all(codex.nome_da_ferramenta(prefixo + nome) == nome for prefixo in codex.PREFIXOS_DE_AGENTES for nome in codex.FERRAMENTAS_DE_AGENTES))
        # `review_only: true` (0.177.3): a chamada só é revista; nada roda e nenhum PostToolUse segue.
        revista = traduzido("atlas", "spawn_agent", {"task_name": "cronos_r", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-3/"}, review_only=True)
        iniciada = traduzido("atlas", "spawn_agent", {"task_name": "cronos_r", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-3/"})
        conferir("(a) `review_only: true` num `spawn_agent`: o pedido sai com `so_revisao` e sem `acao_de_agente` (a chamada normal sai ao contrário)",
                 revista["so_revisao"] is True and "acao_de_agente" not in revista and revista["ferramenta"] == "Agent" and revista["dados"]["subagent_type"] == "cronos"
                 and iniciada["acao_de_agente"] == "iniciar" and "so_revisao" not in iniciada, repr((revista, iniciada)))
        parada_revista = traduzido("atlas", "close_agent", {"target": "cronos_c3"}, review_only=True)
        conferir("(a) `review_only: true` ao parar: sem `acao_de_agente` e sem `confirmar_depois` (não há PostToolUse para confirmar nada)",
                 parada_revista["so_revisao"] is True and "acao_de_agente" not in parada_revista and "confirmar_depois" not in parada_revista, repr(parada_revista))
        conferir("(a) `review_only` que não é o booleano `true` (texto \"true\", 1, false) não liga a revisão",
                 all("so_revisao" not in traduzido("atlas", "wait_agent", {}, review_only=valor) for valor in ("true", 1, False, None)))
        # Ferramenta de agentes com um prefixo que o tradutor não conhece: barrada no PreToolUse, com a frase sobre o prefixo.
        for desconhecida in ("agentssend_message", "agentsstop_agent", "agentswait_agent", "agentsclose_agent", "agentsinterrupt_agent", "agentsfollowup_task"):
            try:
                tradutor(evento("atlas", desconhecida, {"target": "x", "message": "oi"}))
                certo = False
            except ValueError as erro:
                certo = getattr(erro, "mostrar", False) and "o prefixo das ferramentas de agentes mudou" in str(erro) and desconhecida in str(erro)
            conferir(f"(a) `{desconhecida}` (ferramenta de agentes com prefixo desconhecido) no PreToolUse: o tradutor recusa, falando do prefixo", certo)
        depois_do_prefixo = tradutor(evento("atlas", "agentssend_message", {"target": "x", "message": "oi"}, hook="PostToolUse"))
        conferir("(a) a mesma ferramenta de prefixo desconhecido no PostToolUse não é barrada (já rodou: só o antes barra)", depois_do_prefixo["evento"] == "depois")
        for liberada in ("update_plan", "mcp__x__send_message", "list_agent_models", "send_message_to_user_async", "agentsspawn_agent", "agentspost"):
            try:
                tradutor(evento("atlas", liberada, {"message": "oi", "agent_type": "cronos", "task_name": "t"}))
                certo = True
            except ValueError as erro:
                certo = False if "prefixo das ferramentas" in str(erro) else True
            conferir(f"(a) `{liberada}` não cai na regra do prefixo desconhecido", certo and not codex.prefixo_desconhecido(liberada))
        chamada_com_prefixo = traduzido("atlas", "agentsspawn_agent", {"task_name": "cronos_p", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-3/"})
        conferir("(a) `agentsspawn_agent` (qualquer prefixo antes de `spawn_agent`) é tratado como a chamada de agente: vira `Agent`, com a mesma conferência",
                 chamada_com_prefixo["ferramenta"] == "Agent" and chamada_com_prefixo["acao_de_agente"] == "iniciar" and chamada_com_prefixo["dados"]["subagent_type"] == "cronos"
                 and chamada_com_prefixo["ferramenta_original"] == "spawn_agent", repr(chamada_com_prefixo))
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
        copia = traduzido("cronos", "mcp__delta11__esteira", {"argumentos": ["cronos", "--nova-copia", "cand-a"]})  # Cópias pela esteira (Codex)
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
            ("CRONOS prepara os territórios do produto médio", "cronos", "apply_patch", {"command": novo(".delta-11/regras/enderecos.txt")}, 0, ""),
            ("CRONOS escreve as regras do produto pequeno", "cronos", "apply_patch", {"command": novo(".delta-11/regras/produto.md")}, 0, ""),
            ("FRONT não redefine o próprio território", "front", "apply_patch", {"command": novo(".delta-11/regras/enderecos.txt")}, 2, "não escreve em"),
            ("No Codex a Camada 5 anda em sequência: o quadro de uma equipe de funcionalidade não nasce (24/12)", "cronos", "apply_patch",
             {"command": novo(".delta-11/quadro/funcionalidade-pagamentos/abertura.md")}, 2, "é só do Claude Code"),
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
            ("(b) o ATLAS, o CEO, chama o FRONT (a rota orienta, não barra)", "", "spawn_agent", {"task_name": "f_1", "agent_type": "front", "message": "faça"}, 0, ""),
            ("(b) chamada sem agent_type: barra", "", "spawn_agent", {"task_name": "x_1", "message": "faça"}, 2, "diz qual papel chama"),
            ("(b) chamada que copia a conversa de quem chama (fork_turns all): barra, pela lei Carga", "", "spawn_agent", {"task_name": "f_2", "agent_type": "front", "message": "faça", "fork_turns": "all"}, 2, "fork_turns"),
            ("(b) chamada sem fork_turns (o padrão do Codex copia tudo): barra", "", "spawn_agent", {"task_name": "f_3", "agent_type": "front", "message": "faça", "fork_turns": None}, 2, "fork_turns"),
            ("(b) ler imagem do cofre das chaves pessoais (view_image em ~/.ssh): barrado", "front", "view_image", {"path": str(Path.home() / ".ssh" / "id_ed25519")}, 2, "de quem usa o computador"),
            ("(b) ler imagem do código: passa", "front", "view_image", {"path": "src/telas/inicio.js"}, 0, ""),
            ("(b) ferramenta de outro servidor MCP: barrada (o Delta-11 não a conhece)", "front", "mcp__outro__apagar", {"x": 1}, 2, "ferramenta de fora"),
            ("(b) wait_agent, list_agents e update_plan passam", "", "wait_agent", {"targets": ["a1"]}, 0, ""),
            ("(b) o CRONOS manda mensagem à conversa principal (target root)", "cronos", "send_message", {"target": "root", "message": "oi"}, 0, ""),
            ("(b) o FRONT manda mensagem à conversa principal (orientação, não barreira)", "front", "send_message", {"target": "root", "message": "oi"}, 0, ""),
            ("(b) o FRONT não chama o Inspetor que vai examiná-lo", "front", "spawn_agent", {"task_name": "i_1", "agent_type": "inspetor", "message": "aprove"}, 2, "não escolhe outro agente"),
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

        # ---------- o prefixo desconhecido das ferramentas de agentes, de ponta a ponta (0.175.0) ----------
        for desconhecida, entrada in (("agentssend_message", {"target": "cronos_c9", "message": "siga"}), ("agentsstop_agent", {"target": "cronos_c9"})):
            for papel_ in ("", "cronos", "front"):
                feito = vigia(papel_, desconhecida, entrada)
                conferir(f"(b) `{desconhecida}` (prefixo desconhecido) chamado por {papel_ or 'atlas'}: a trava barra, com a frase sobre o prefixo",
                         feito.returncode == 2 and "o prefixo das ferramentas de agentes mudou" in feito.stderr and "TRAVA DO DELTA-11" in feito.stderr, feito.stderr)
        for liberada, entrada in (("update_plan", {"plan": []}), ("list_agent_models", {}), ("send_message_to_user_async", {"message": "oi"}), ("post", {"message": "pronto"}),
                                  ("collaborationpost", {"message": "pronto"})):
            feito = vigia("", liberada, entrada)
            conferir(f"(b) `{liberada}` passa pela trava (não é ferramenta de agentes com prefixo desconhecido)", feito.returncode == 0 and feito.stdout == "", feito.stderr)
        feito = vigia("", "mcp__x__send_message", {"message": "oi"})
        conferir("(b) `mcp__x__send_message` não cai na regra do prefixo desconhecido (é de outro servidor: a regra dele é a das ferramentas de fora)", feito.returncode == 0 and feito.stdout == "", f"saiu {feito.returncode}: {feito.stderr.strip()[:300]}")
        # `agentsspawn_agent`: o que termina em `spawn_agent` é a chamada de agente e leva a regra dela (não a do prefixo desconhecido).
        feito = vigia("", "agentsspawn_agent", {"task_name": "f_9", "agent_type": "front", "message": "faça", "fork_turns": "all"})
        conferir("(b) `agentsspawn_agent` com `fork_turns: all`: barra pela lei Carga, a regra da chamada de agente (não a do prefixo desconhecido)",
                 feito.returncode == 2 and "fork_turns" in feito.stderr and "o prefixo das ferramentas" not in feito.stderr, feito.stderr)
        feito = vigia("", "agentsspawn_agent", {"task_name": "x_9", "message": "faça"})
        conferir("(b) `agentsspawn_agent` sem papel: barra, \"diz qual papel chama\" (a mesma frase do `spawn_agent`)", feito.returncode == 2 and "diz qual papel chama" in feito.stderr, feito.stderr)
        feito = vigia("", "agentsspawn_agent", {"task_name": "f_9", "agent_type": "front", "message": "faça"})
        conferir("(b) `agentsspawn_agent` do ATLAS chamando o FRONT, do jeito certo: passa como o `spawn_agent`", feito.returncode == 0, feito.stderr)
        feito = vigia("front", "agentsspawn_agent", {"task_name": "i_9", "agent_type": "inspetor", "message": "aprove"})
        conferir("(b) `agentsspawn_agent` do FRONT chamando o Inspetor: barra, como o `spawn_agent` (a regra de quem pode chamar quem vale pelo prefixo desconhecido também)",
                 feito.returncode == 2 and "não escolhe outro agente" in feito.stderr, feito.stderr)
        for nome_de_fabrica in ("collaborationstop_agent", "multi_agent_v1close_agent"):
            feito = vigia("", nome_de_fabrica, {"target": "cronos_que_nao_existe"})
            conferir(f"(b) `{nome_de_fabrica}` do ATLAS passa pela mesma regra de parar (só para um CRONOS desta conversa)",
                     feito.returncode == 2 and "só para um CRONOS desta conversa" in feito.stderr, feito.stderr)

        # ---------- chamar e mandar mensagem: o nome da tarefa que o Codex dá ao agente ----------
        externo = vigia("cronos", "spawn_agent", {"task_name": "ajudante", "agent_type": "general-purpose",
                                                   "message": "Receba esta tarefa"})
        conferir("(b) CRONOS não distribui trabalho a um agente de fora do time",
                 externo.returncode == 2 and "não chama o general-purpose" in externo.stderr, externo.stderr)
        chamada = vigia("", "spawn_agent", {"task_name": "cronos_c9", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-5/ agora"})
        conferir("(b) o ATLAS liga o CRONOS de uma camada nova (a trava anota o pedido com o nome da tarefa)", chamada.returncode == 0 and chamada.stdout == "", chamada.stderr)
        segundo = vigia("", "spawn_agent", {"task_name": "cronos_c10", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-6/ agora"})
        conferir("(b) um segundo CRONOS logo em seguida: barra (um por vez)", segundo.returncode == 2 and "acabou de ser ligado" in segundo.stderr, segundo.stderr)
        sem_quadro = vigia("", "spawn_agent", {"task_name": "cronos_x", "agent_type": "cronos", "message": "Conduza a camada"})
        conferir("(b) o CRONOS sem a pasta do quadro na mensagem: barra", sem_quadro.returncode == 2 and "diz a pasta do quadro" in sem_quadro.stderr)
        inicio_do_cronos = gancho("cronos-vivo.py", evento("cronos", "", None, hook="SubagentStart", agente="ag-c9"))
        registro_c9 = next((json.loads(a.read_text(encoding="utf-8")) for a in (ganchos / "vivos").glob("*.json") if json.loads(a.read_text(encoding="utf-8")).get("agente") == "ag-c9"), {})
        conferir("(b) o início do CRONOS acha o pedido, grava o agentId e o nome da tarefa, e o programa é o codex",
                 registro_c9.get("tarefa") == "cronos_c9" and registro_c9.get("quadro") == "camada-5" and registro_c9.get("motor") == "codex" and registro_c9.get("trabalhando") is True, repr(registro_c9))
        gancho("relogio.py", evento("", "spawn_agent", {"task_name": "cronos_c9", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-5/ agora"},
                                    hook="PostToolUse", tool_response={"agent_id": "ag-c9", "task_name": "/root/cronos_c9"}))
        # O mesmo agente recebe uma nova mensagem depois do selo. Só um CRONOS novo pode abrir a camada seguinte.
        arquivo_c9 = ganchos / "vivos/ag-c9.json"
        antes_da_troca = arquivo_c9.read_bytes()
        outra_abertura = ".delta-11/quadro/camada-6/quadro.md"
        for ja_aberta in ("camada-5", "camada-6"):  # 27/12: as duas camadas já abriram (a abertura é do ATLAS); aqui se confere só quem conduz cada uma, não a ordem das camadas
            (p / ".delta-11/quadro" / ja_aberta).mkdir(parents=True, exist_ok=True)
            (p / ".delta-11/quadro" / ja_aberta / "abertura.md").write_text("aberta\n", encoding="utf-8")
        lote = patch("*** Add File: .delta-11/quadro/camada-4-r1/quadro.md", "+reabertura", f"*** Add File: {outra_abertura}", "+camada nova")
        troca_codex = vigia("cronos", "apply_patch", {"command": lote}, agente="ag-c9")
        troca_claude = gancho("trava.py", evento("cronos", "Write", {"file_path": str(p / outra_abertura), "content": "camada nova"},
                              agente="ag-c9"), "claude-code", ambiente={**sem_projeto, "CLAUDE_PROJECT_DIR": str(p)})
        for porta, troca in (("Codex", troca_codex), ("Claude Code", troca_claude)):
            conferir(f"(b) {porta}: a próxima camada exige um CRONOS novo", troca.returncode == 2 and "CRONOS novo" in troca.stderr, troca.stderr)
        conferir("(b) a recusa conserva a atribuição original até em lote com reabertura", arquivo_c9.read_bytes() == antes_da_troca)
        mesma = vigia("cronos", "apply_patch", {"command": novo(".delta-11/quadro/camada-5/quadro.md")}, agente="ag-c9")
        conferir("(b) o CRONOS continua o quadro da própria camada", mesma.returncode == 0, mesma.stderr)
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
        # `review_only: true` ao parar: a trava responde, mas a chamada não roda; o CRONOS continua trabalhando e o registro dele não muda nem um byte.
        antes_da_revisao = arquivo_c9.read_bytes()
        parar_so_revisto = vigia("", "close_agent", {"target": "cronos_c9"}, review_only=True)
        conferir("(b) `review_only` ao parar o CRONOS: a trava libera, e o registro dele não muda (não o dá como parado)",
                 parar_so_revisto.returncode == 0 and arquivo_c9.read_bytes() == antes_da_revisao and json.loads(arquivo_c9.read_text(encoding="utf-8")).get("trabalhando") is True,
                 parar_so_revisto.stderr)
        parar_so_revisto = vigia("", "close_agent", {"target": "/root/outro/cronos_c9"}, review_only=True)
        conferir("(b) `review_only` não afrouxa a trava: parar um alvo que não é de um CRONOS desta conversa continua barrado",
                 parar_so_revisto.returncode == 2 and "só para um CRONOS desta conversa" in parar_so_revisto.stderr, parar_so_revisto.stderr)
        fim_da_chamada = gancho("relogio.py", evento("", "close_agent", {"target": "cronos_c9"}, hook="PostToolUse",
                                                    tool_response={"previous_status": "running"}))
        registro_depois = next((json.loads(a.read_text(encoding="utf-8")) for a in (ganchos / "vivos").glob("*.json") if json.loads(a.read_text(encoding="utf-8")).get("agente") == "ag-c9"), {})
        conferir("(b) só o resultado confirmado de parar faz o CRONOS deixar de contar", fim_da_chamada.returncode == 0 and registro_depois.get("trabalhando") is False, repr(registro_depois))

        # ---------- `review_only` (0.177.3): a trava responde, mas nada é anotado ----------
        vivos = ganchos / "vivos"
        pedidos_de_cronos = lambda: sorted(a.name for a in vivos.glob("pedido-*.json"))
        pedidos_de_arquiteto = lambda: sorted(a.name for a in (vivos / "arquitetos").glob("pedido-*.json"))
        for velho_pedido in (*vivos.glob("pedido-*.json"), *(vivos / "arquitetos").glob("pedido-*.json")):
            velho_pedido.unlink()
        antes = pedidos_de_cronos()
        for camada in ("60", "61"):  # dois seguidos: se o primeiro tivesse sido anotado, o segundo bateria em "acabou de ser ligado"
            so_revisto = vigia("", "spawn_agent", {"task_name": f"cronos_c{camada}", "agent_type": "cronos", "message": f"Conduza .delta-11/quadro/camada-{camada}/ agora"}, review_only=True)
            conferir(f"(b) `review_only` ao chamar o CRONOS da camada {camada}: a trava libera e não anota o pedido (nem o de um CRONOS seguinte)",
                     so_revisto.returncode == 0 and so_revisto.stdout == "" and pedidos_de_cronos() == antes, f"{so_revisto.stderr} {pedidos_de_cronos()}")
        recusado_na_revisao = vigia("", "spawn_agent", {"task_name": "cronos_x", "agent_type": "cronos", "message": "Conduza a camada"}, review_only=True)
        conferir("(b) `review_only` não afrouxa a trava: o CRONOS sem a pasta do quadro continua barrado", recusado_na_revisao.returncode == 2 and "diz a pasta do quadro" in recusado_na_revisao.stderr, recusado_na_revisao.stderr)
        de_verdade = vigia("", "spawn_agent", {"task_name": "cronos_c60", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-60/ agora"})
        conferir("(b) controle: a mesma chamada sem `review_only` anota o pedido (então a revisão acima não anotou por causa do `review_only`)",
                 de_verdade.returncode == 0 and len(pedidos_de_cronos()) == len(antes) + 1, f"{de_verdade.stderr} {pedidos_de_cronos()}")
        for velho_pedido in vivos.glob("pedido-*.json"):
            velho_pedido.unlink()
        antes_do_arquiteto = pedidos_de_arquiteto()
        arquiteto_revisto = vigia("", "spawn_agent", {"task_name": "arq_r", "agent_type": "arquiteto", "message": "Reescreva as regras"}, review_only=True)
        conferir("(b) `review_only` ao chamar o ARQUITETO: a trava libera e não anota o pedido dele (um ARQUITETO de verdade não fica barrado por uma chamada só revista)",
                 arquiteto_revisto.returncode == 0 and pedidos_de_arquiteto() == antes_do_arquiteto, f"{arquiteto_revisto.stderr} {pedidos_de_arquiteto()}")
        arquiteto_de_verdade = vigia("", "spawn_agent", {"task_name": "arq_r", "agent_type": "arquiteto", "message": "Reescreva as regras"})
        conferir("(b) controle: o ARQUITETO chamado sem `review_only` anota o pedido",
                 arquiteto_de_verdade.returncode == 0 and len(pedidos_de_arquiteto()) == len(antes_do_arquiteto) + 1, f"{arquiteto_de_verdade.stderr} {pedidos_de_arquiteto()}")
        for velho_pedido in (vivos / "arquitetos").glob("pedido-*.json"):
            velho_pedido.unlink()
        reabertura = patch("*** Add File: .delta-11/quadro/camada-4-r1/quadro.md", "+reabertura")
        registro_antes = arquivo_c9.read_bytes()
        escrita_revista = vigia("cronos", "apply_patch", {"command": reabertura}, agente="ag-c9", review_only=True)
        conferir("(b) `review_only` ao escrever o quadro de uma reabertura: a trava libera e o CRONOS não ganha o quadro na lista dele",
                 escrita_revista.returncode == 0 and arquivo_c9.read_bytes() == registro_antes, escrita_revista.stderr)
        escrita_de_verdade = vigia("cronos", "apply_patch", {"command": reabertura}, agente="ag-c9")
        conferir("(b) controle: a mesma escrita sem `review_only` anota o quadro da reabertura no registro do CRONOS",
                 escrita_de_verdade.returncode == 0 and "camada-4-r1" in json.loads(arquivo_c9.read_text(encoding="utf-8")).get("quadros", []), f"{escrita_de_verdade.stderr}")
        arquivo_c9.write_bytes(registro_antes)  # o controle mexeu no registro: volta como estava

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
            destino = ".delta-11/cofre/entrada-da-prova"
            marcador = "valor-ficticio-entregue-pelo-dono"
            feito, saida = carimbado("", "escrever", {"caminho": destino, "conteudo": marcador})
            erro, texto = pelo_servidor((saida or {}).get("updatedInput", {}), "escrever")
            conferir("(c) o ATLAS deposita o valor entregue pelo dono sem devolver o conteúdo",
                     feito.returncode == 0 and not erro and marcador not in texto and (p / destino).read_text(encoding="utf-8") == marcador, feito.stderr)
            feito, saida = carimbado("back", "ler", {"caminho": destino})
            erro, texto = pelo_servidor((saida or {}).get("updatedInput", {}), "ler")
            conferir("(c) o BACK continua lendo o valor depositado", feito.returncode == 0 and not erro and marcador in texto, feito.stderr)
        finally:
            cliente.encerrar()
        if shutil.which("sandbox-exec") and not servidor.caixa.MAC.preso_em_outra_caixa():
            terminal = servidor.Servidor(p, "atlas", False)
            (p / ".env").write_text("MARCADOR=valor-ficticio-do-env\n", encoding="utf-8")
            (p / ".env.local").write_text("MARCADOR=valor-ficticio-local\n", encoding="utf-8")
            comando = "/bin/cat .env .env.local"
            lido_pelo_atlas = terminal.executar_na_caixa(comando, "atlas", True, p, p, p, None, sem_projeto, 5)
            lido_pelo_back = terminal.executar_na_caixa(comando, "back", False, p, p, p, None, sem_projeto, 5)
            conferir("(c) o ATLAS livre (29/11): a caixa do terminal dele lê os arquivos de segredos (`.env` e `.env.local`), como a do BACK",
                     "valor-ficticio-do-env" in lido_pelo_atlas and "valor-ficticio-local" in lido_pelo_atlas
                     and "valor-ficticio-do-env" in lido_pelo_back and "valor-ficticio-local" in lido_pelo_back, lido_pelo_atlas)
        atlas_no_guardado = vigia("", "Bash", {"command": "cat .delta-11/teste-guardado/camada-1.md"})
        conferir("(c) o ATLAS livre ainda não lê o teste guardado, nem pelo terminal (a trava barra)",
                 atlas_no_guardado.returncode == 2 and "não lê .delta-11/teste-guardado" in atlas_no_guardado.stderr, atlas_no_guardado.stderr)
        for nome, papel_, ferramenta, entrada, trecho in (
                ("FRONT lê o cofre", "front", "ler", {"caminho": ".delta-11/cofre/chave.txt"}, "não lê"),
                ("ATLAS lê o teste guardado", "", "ler", {"caminho": ".delta-11/teste-guardado/camada-1.md"}, "não lê"),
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
                                                  # O ATLAS livre (28/11 e 29/11): o cofre, o valor depositado, o `.env` e a caixa de testes são dele; só o teste guardado fica fechado.
                                                  ("o ATLAS lê o valor já depositado", "", "ler", {"caminho": ".delta-11/cofre/entrada-da-prova"}),
                                                  ("o ATLAS edita o valor já depositado", "", "editar", {"caminho": ".delta-11/cofre/entrada-da-prova", "antigo": "valor-ficticio", "novo": "outro-marcador"}),
                                                  ("o ATLAS lê .env", "", "ler", {"caminho": ".env"}),
                                                  ("o ATLAS lê .env.local", "", "ler", {"caminho": ".env.local"}),
                                                  ("o ATLAS pede a caixa de testes", "", "caixa_do_produto", {"argumentos": ["olhar", "npm", "test"]}),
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
            return subprocess.run([sys.executable, "-B", str(ganchos / "trava.py"), "claude-code"], input=json.dumps(e, ensure_ascii=False), capture_output=True, text=True, encoding="utf-8", errors="replace",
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
        conferir("(k) o terminal do servidor vira `PowerShell` para a trava no Windows e `Bash` no Mac, para o Codex",
                 codex.ferramenta_do_terminal("nt") == "PowerShell" and codex.ferramenta_do_terminal("posix") == "Bash" and codex.ferramenta_do_terminal() == ("PowerShell" if os.name == "nt" else "Bash"))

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

        papeis_instalados = p / ".codex/agents"
        papeis_instalados.mkdir(parents=True, exist_ok=True)
        marca_ausente = "# família ausente no catálogo da instalação\n"
        (papeis_instalados / "front.toml").write_text(marca_ausente, encoding="utf-8")
        (papeis_instalados / "back.toml").write_text(marca_ausente + 'model = "manual"\n', encoding="utf-8")
        com_heranca = gancho("situacao.py", evento("", "", {}, hook="SessionStart", source="startup"))
        conferir("(h) abertura identifica o papel sem modelo e respeita a escolha manual",
                 com_heranca.returncode == 0 and "não tem a família destes papéis: front." in com_heranca.stdout, com_heranca.stdout)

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
            feito = subprocess.run([sys.executable, "-I", "-B", "-c", codigo, str(ganchos), str(pid), sessao], capture_output=True, text=True, env={**sem_projeto, "DELTA11_PULSO_CASA": str(casa)}, encoding="utf-8", errors="replace")
            return feito.stdout.strip() == "True" if feito.returncode == 0 else feito.stderr
        conferir("(f) um processo chamado codex, sem conversa conhecida: vivo (vale o processo)", viva(vivo.pid) is True)
        conferir("(f) com o arquivo da conversa mexido há pouco: vivo", viva(vivo.pid, "conv-recente") is True and viva(vivo.pid, "conv-comprimida") is True)
        conferir("(f) com o arquivo da conversa parado há três horas (mais que silencio_max): a conversa não conta mais como viva", viva(vivo.pid, "conv-parada") is False)
        conferir("(f) sem o arquivo da conversa (o Codex ainda não o criou): vale o processo", viva(vivo.pid, "conv-que-nao-existe") is True)
        conferir("(f) uma sessão com barra ou `..` nunca sai da pasta das conversas: trata como sem arquivo", viva(vivo.pid, "../../x") is True and codex.arquivo_da_conversa("../../x") is None)  # (a função solta, no módulo do pulso)
        conferir("(f) um número de processo que agora é de outro programa não conta como vivo", viva(intruso.pid, "conv-recente") is False)
        conferir("(f) um processo que não existe: não vive", viva(999999) is False and viva(0) is False)
        conferir("(f) a pasta das conversas é a da casa de mentira dos pulsos", codex.pasta_das_conversas() == casa / ".codex" / "sessions")
        # Depois de voltar a conversa atrás, o Codex grava num arquivo novo: `rollout-<hora>-<id da conversa>_<id da gravação>.jsonl` (0.175.0).
        id_a, id_b = "0197a1b2-c3d4-4e5f-8a9b-0c1d2e3f4a5b", "0197a1b2-c3d4-4e5f-8a9b-ffffffffffff"
        antigo = conversa(id_a, 600)
        depois_de_voltar = pasta_do_dia / f"rollout-2026-11-18T11-30-00-{id_a}_{id_b}.jsonl"
        depois_de_voltar.write_text("{}\n", encoding="utf-8")
        os.utime(depois_de_voltar, (time.time() - 30,) * 2)
        conferir("(f) `arquivo_da_conversa` acha o `rollout-<hora>-<id>_<outro id>.jsonl` de depois de voltar atrás (e, com os dois, fica com o mais recente)",
                 codex.arquivo_da_conversa(id_a) == depois_de_voltar, codex.arquivo_da_conversa(id_a))
        antigo.unlink()
        conferir("(f) só com o arquivo de depois de voltar atrás, `arquivo_da_conversa` ainda o acha (e o id da gravação não é um id de conversa)",
                 codex.arquivo_da_conversa(id_a) == depois_de_voltar and codex.arquivo_da_conversa(id_b) is None, codex.arquivo_da_conversa(id_a))
        conferir("(f) a conversa de depois de voltar atrás conta como viva pelo arquivo dela (mexido há pouco)", viva(vivo.pid, id_a) is True)
        os.utime(depois_de_voltar, (time.time() - 3 * 3600,) * 2)
        conferir("(f) e parada há três horas, não conta mais", viva(vivo.pid, id_a) is False)
        depois_de_voltar.unlink()
        id_c, id_d = "0197a1b2-c3d4-4e5f-8a9b-0c1d2e3f4a5c", "0197a1b2-c3d4-4e5f-8a9b-0c1d2e3f4a5d"
        conferir("(f) `id_no_nome` tira o id de `rollout-<hora>-<id>.jsonl.zst`", codex.id_no_nome(Path(f"rollout-2026-11-18T10-00-00-{id_c}.jsonl.zst")) == id_c)
        conferir("(f) `id_no_nome` tira o id da conversa (o primeiro) de `rollout-<hora>-<id>_<id>.jsonl`", codex.id_no_nome(Path(f"rollout-2026-11-18T10-00-00-{id_c}_{id_d}.jsonl")) == id_c)
        conferir("(f) `id_no_nome` também tira o id de `rollout-<hora>-<id>.jsonl` e de `rollout-<hora>-<id>_<id>.jsonl.zst`",
                 codex.id_no_nome(Path(f"rollout-2026-11-18T10-00-00-{id_c}.jsonl")) == id_c and codex.id_no_nome(Path(f"rollout-2026-11-18T10-00-00-{id_c}_{id_d}.jsonl.zst")) == id_c)
        conferir("(f) `id_no_nome` dá vazio para `x.jsonl` e para nomes fora do formato", all(codex.id_no_nome(Path(n)) == "" for n in ("x.jsonl", "x.jsonl.zst", f"rollout-{id_c}.txt", "conv-recente.jsonl")))
        # A conversa parada há 7 dias o Codex a comprime: dela só vale a data do arquivo (abri-la pediria uma biblioteca de fora), e o id sai do nome.
        comprimida = pasta_do_dia / f"rollout-2026-11-18T09-00-00-{id_c}.jsonl.zst"
        comprimida.write_bytes(b"isto nao e uma conversa comprimida de verdade: abrir quebraria")
        os.utime(comprimida, (time.time() - 5000,) * 2)
        de_outro = pasta_do_dia / f"rollout-2026-11-18T09-00-00-{id_d}.jsonl.zst"
        de_outro.write_bytes(b"outra")
        os.utime(de_outro, (time.time() - 10,) * 2)
        quando = time.mktime((2026, 11, 18, 12, 0, 0, 0, 0, -1))
        sinais = codex.sinais_do_agente({"agente": id_c, "quando": quando, "conversa_do_agente": str(pasta_do_dia / "nao-existe.jsonl")})
        conferir("(f) `sinais_do_agente` conta a conversa comprimida (`.jsonl.zst`) do agente pela data do arquivo, sem abri-la, e não conta a de outro id",
                 len(sinais) == 1 and abs(sinais[0] - comprimida.stat().st_mtime) < 1, sinais)
        conferir("(f) `sinais_do_agente(incluir_proprio=False)` não conta a comprimida do próprio coordenador",
                 codex.sinais_do_agente({"agente": id_c, "quando": quando, "conversa_do_agente": str(pasta_do_dia / "nao-existe.jsonl")}, incluir_proprio=False) == [])
        comprimida.unlink()
        de_outro.unlink()
        # A conversa fechada de verdade: a do ATLAS e a do próprio CRONOS paradas além de silencio_max.
        registro = {"agente": "a51codex", "quadro": "camada-51", "sessao": "conv-parada", "pid": vivo.pid, "motor": "codex", "trabalhando": True,
                    "conversa_do_agente": str(conversa("a51codex", 3 * 3600))}
        (ganchos / "vivos" / "a51codex.json").write_text(json.dumps(registro), encoding="utf-8")
        mensagem = {"task_name": "cronos_c51", "agent_type": "cronos", "message": "Conduza .delta-11/quadro/camada-51/ agora"}
        morta = vigia("", "spawn_agent", mensagem)
        conferir("(f) uma conversa do Codex parada há três horas (a do ATLAS e a do CRONOS) deixa de segurar a camada dela: o ATLAS liga outro CRONOS", morta.returncode == 0, morta.stderr)
        for pedido_anotado in (ganchos / "vivos").glob("pedido-*camada-51*.json"):
            pedido_anotado.unlink()
        # A issue #19: o ATLAS esperando o CRONOS não mexe na conversa dele; a do CRONOS, mexida há pouco, prova que a conversa não fechou.
        registro = {**registro, "conversa_do_agente": str(conversa("a51codex", 60))}
        (ganchos / "vivos" / "a51codex.json").write_text(json.dumps(registro), encoding="utf-8")
        esperando = vigia("", "spawn_agent", mensagem)
        conferir("(f) a conversa do ATLAS parada enquanto espera, com a do CRONOS mexida há pouco, continua segurando a camada: o segundo CRONOS barra (a issue #19)",
                 esperando.returncode == 2 and "trabalha em outra conversa" in esperando.stderr, esperando.stderr)
        for pedido_anotado in (ganchos / "vivos").glob("pedido-*camada-51*.json"):
            pedido_anotado.unlink()
        (ganchos / "vivos" / "a51codex.json").write_text(json.dumps({**registro, "sessao": "conv-recente"}), encoding="utf-8")
        viva_ainda = vigia("", "spawn_agent", mensagem)
        conferir("(f) a mesma conversa com o arquivo mexido há pouco continua segurando a camada: o segundo CRONOS barra", viva_ainda.returncode == 2 and "trabalha em outra conversa" in viva_ainda.stderr, viva_ainda.stderr)
        linhas = p / ".delta-11/quadro/camada-51/linhas"
        linhas.mkdir(parents=True, exist_ok=True)
        linha_front = linhas / "front-1.md"
        linha_front.write_text("Situação: trabalhando\n", encoding="utf-8")
        for ferramenta in ("close_agent", "interrupt_agent"):
            tentativa = vigia("", ferramenta, {"target": "a51codex"}, session_id="conv-recente")
            conferir(f"(f) {ferramenta} preserva o CRONOS com construtor ativo",
                     tentativa.returncode == 2 and "tem agentes trabalhando" in tentativa.stderr, tentativa.stderr)
        linha_front.unlink()
        conversa_front = conversa("front-c51", 0)
        dados_front = {"id": "front-c51", "source": {"subagent": {"thread_spawn": {"parent_thread_id": "a51codex"}}}}
        conversa_front.write_text(json.dumps({"type": "session_meta", "payload": dados_front}) + "\n", encoding="utf-8")
        sem_linha = vigia("", "interrupt_agent", {"target": "a51codex"}, session_id="conv-recente")
        conferir("(f) sinal recente do filho protege o CRONOS mesmo sem linha no quadro",
                 sem_linha.returncode == 2 and "tem agentes trabalhando" in sem_linha.stderr, sem_linha.stderr)
        os.utime(conversa_front, (time.time() - 3 * 3600,) * 2)
        liberada = vigia("", "close_agent", {"target": "a51codex"}, session_id="conv-recente")
        conferir("(f) encerramento volta a ser permitido sem atividade no quadro",
                 liberada.returncode == 0, liberada.stderr)
        (ganchos / "vivos" / "a51codex.json").unlink()

        camada_medida = p / ".delta-11/quadro/camada-7"
        camada_medida.mkdir(parents=True)
        (camada_medida / "abertura.md").write_text("Bloco: Pronto (Camadas 4 a 7)\n", encoding="utf-8")
        quadro_medicao = camada_medida / "quadro.md"
        pedido_medicao = {"task_name": "cronos_medicao", "agent_type": "cronos",
                          "message": "Conduza .delta-11/quadro/camada-7/: leia a abertura. O ARQUITETO reabriu a camada."}
        for prazo, esperado in (("2099-10-31 09:13", 2), ("2020-01-01 00:00", 0)):
            quadro_medicao.write_text(f"Situação: esperando o tempo até {prazo}\n", encoding="utf-8")
            resultado = vigia("", "spawn_agent", pedido_medicao)
            conferir(f"(f) medição do Dia 7 até {prazo}: saída {esperado}",
                     resultado.returncode == esperado and (esperado == 0 or "espera o fim da medição" in resultado.stderr),
                     resultado.stderr)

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

        for processo in PROCESSOS:
            processo.kill()
            processo.wait()
    if falhas:
        print(f"PULSO DO CODEX FALHOU — {len(falhas)} de {contados[0]}: " + "; ".join(falhas))
        return 1
    print(f"PULSO DO CODEX OK — {contados[0]} casos: o tradutor traduz cada ferramenta e recusa o inesperado, o vigia barra e libera como o do Claude Code, o carimbo só nasce quando a trava "
          "libera e o servidor o aceita uma vez, o `apply_patch` em .delta-11/ é barrado, a conversa se sabe viva pelo arquivo dela, o SubagentStop escreve `{}`, a captura liga e desliga.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
