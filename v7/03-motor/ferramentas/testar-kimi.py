#!/usr/bin/env python3
"""Pulso da porta do Kimi Code (Etapa 2 do plano do v7): prova, sem abrir o Kimi, tudo o que o Delta-11 faz de si para o Kimi Code funcionar como porta.

O que prova (cada item tem o seu caso, com o resultado certo e o errado):
  o tradutor `kimi`: o papel vem do nome da ferramenta (`mcp__delta11-<papel>__<ferramenta>`); cada ferramenta do servidor vira a do Claude Code que o servidor
    confere por dentro; ferramenta nativa, servidor de outro nome, papel que não existe e uso errado chegam à trava sem papel ou sem tradução, e ela barra;
  o vigia global (`porta-de-entrada/kimi/vigia.py`): acha o produto pelo `cwd` do evento e chama a trava DELE; fora de um produto, e na extensão do VS Code,
    barra; sem a trava do produto, barra (falha fechada); a frase da recusa é a mesma do Claude Code;
  o aviso de abertura: sai na primeira mensagem de cada sessão, de novo ao retomar, e não sai nas outras; a extensão do VS Code é mandada ao atalho;
  a captura dos eventos reais para o ensaio: com DELTA11_CAPTURAR_EVENTOS guarda a entrada bruta de cada vigia, sem a variável não guarda nada.
Usa um produto descartável (o do pulso da trava) e uma casa de mentira (DELTA11_PULSO_CASA, com a marca `.pulso-de-mentira`); nunca grava em `~/.delta-11`,
`~/.kimi-code` nem `~/.codex`, e nunca abre o `kimi`.
Uso: python3 testar-kimi.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `\ufffd` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

MOTOR = Path(__file__).resolve().parent.parent
GANCHOS = MOTOR / "ganchos"
PORTA = MOTOR / "porta-de-entrada" / "kimi"
MARCA_DA_CASA = ".pulso-de-mentira"


def carregar(nome: str, arquivo: Path):
    especificacao = importlib.util.spec_from_file_location(nome, arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


TRAVA_DO_PULSO = carregar("pulso_da_trava_do_kimi", MOTOR / "ferramentas" / "testar-trava.py")
TRADUTOR = carregar("tradutor_kimi_do_pulso", GANCHOS / "motores" / "kimi_code.py")
CONFIG = carregar("config_do_kimi_do_pulso", MOTOR / "ferramentas" / "config_do_kimi.py")


def evento(cwd: Path | str, nome: str = "", entrada: dict | None = None, qual: str = "PreToolUse", cliente: str = "kimi_code_cli", sessao: str = "sessao-1", **mais) -> dict:
    base = {"hook_event_name": qual, "session_id": sessao, "session_title": "pulso", "client_type": cliente, "cwd": str(cwd)}
    if nome:
        base.update({"tool_name": nome, "tool_input": entrada or {}, "tool_call_id": "chamada-1"})
    return {**base, **mais}


def vigia(casa: Path, qual: str, entrada: dict | str, ambiente: dict | None = None) -> tuple[int, str, str]:
    """O vigia do Kimi Code, como o `config.toml` o chama: `python3 vigia.py <qual>`, o evento na entrada. (código, saída, erro)"""
    texto = entrada if isinstance(entrada, str) else json.dumps(entrada, ensure_ascii=False)
    env = {k: v for k, v in os.environ.items() if not k.startswith("DELTA11_CAPTURAR") and k != "CLAUDE_PROJECT_DIR"}
    feito = subprocess.run([sys.executable, "-I", "-B", str(casa / "vigia.py"), qual], input=texto, capture_output=True, text=True, encoding="utf-8",
                           env={**env, **(ambiente or {})})
    return feito.returncode, feito.stdout, feito.stderr


def main() -> int:
    falhas: list[str] = []

    def conferir(nome: str, certo: bool, detalhe: str = "") -> None:
        print(f"  {'ok' if certo else 'ERRADO'} — {nome}" + ("" if certo else f" ({detalhe[:300]})"))
        if not certo:
            falhas.append(nome)

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp).resolve()
        p = raiz / "produto"
        p.mkdir()
        casa = raiz / "casa-do-kimi"  # a casa de mentira do Kimi (o `KIMI_CODE_HOME` do pulso)
        casa.mkdir()
        (casa / MARCA_DA_CASA).write_text("", encoding="utf-8")
        shutil.copy2(PORTA / "vigia.py", casa / "vigia.py")
        TRAVA_DO_PULSO.preparar(p)
        (p / ".delta-11" / "motor").mkdir(parents=True, exist_ok=True)
        (p / ".delta-11" / "motor" / "VERSAO").write_text(json.dumps({"delta11": "v7", "motor": "claude-code", "portas": ["claude-code", "kimi"]}) + "\n", encoding="utf-8")
        (p / ".delta-11" / "cofre" / "chave.txt").write_text("SEGREDO\n", encoding="utf-8")

        def servidor(papel: str, ferramenta: str) -> str:
            return f"mcp__delta11-{papel}__{ferramenta}"

        def barrado(papel: str, ferramenta: str, entrada: dict, cwd: Path | None = None) -> tuple[int, str]:
            codigo, _, erro = vigia(casa, "antes", evento(cwd or p, servidor(papel, ferramenta), entrada))
            return codigo, erro

        # ---------- o tradutor ----------
        pedido = TRADUTOR.traduzir(evento(p, servidor("front", "escrever"), {"caminho": "src/telas/novo.js", "conteudo": "x"}))
        conferir("o papel vem do nome da ferramenta, e escrever vira Write com o arquivo que escreve",
                 pedido["papel"] == "front" and pedido["ferramenta"] == "Write" and pedido["arquivos"] == ["src/telas/novo.js"]
                 and pedido["dados"] == {"file_path": "src/telas/novo.js", "content": "x"} and pedido["evento"] == "antes" and pedido["sessao"] == "sessao-1", str(pedido))
        conferir("o papel de nome composto (leitor-do-teste) sai inteiro",
                 TRADUTOR.traduzir(evento(p, servidor("leitor-do-teste", "ler"), {"caminho": "x"}))["papel"] == "leitor-do-teste")
        for ferramenta, entrada, equivale, dado in (
                ("ler", {"caminho": "a.js"}, "Read", {"file_path": "a.js"}),
                ("buscar", {"padrao": "oi", "caminho": "src"}, "Grep", {"pattern": "oi", "path": "src"}),
                ("buscar", {"padrao": "oi"}, "Grep", {"pattern": "oi"}),
                ("listar", {"padrao": "**/*.js"}, "Glob", {"pattern": "**/*.js"}),
                ("editar", {"caminho": "a.js", "antigo": "1", "novo": "2"}, "Edit", {"file_path": "a.js", "old_string": "1", "new_string": "2"}),
                ("terminal", {"comando": "npm test"}, "PowerShell" if os.name == "nt" else "Bash", {"command": "npm test"}),  # no Windows o terminal do servidor é o PowerShell para a trava
                ("esteira", {"argumentos": ["front", "src/a b.js"]}, "Bash", {"command": "sh esteira front 'src/a b.js'"}),
                ("caixa_do_produto", {"argumentos": ["olhar", "npm", "test"]}, "Bash", {"command": TRAVA_DO_PULSO.json.loads((MOTOR / "agentes/lugares.json").read_text(encoding="utf-8"))["caixa_do_produto"] + " olhar npm test"}),
                ("relogio", {}, "relogio", {})):
            traduzido = TRADUTOR.traduzir(evento(p, servidor("front", ferramenta), entrada))
            conferir(f"o tradutor: {ferramenta} vira {equivale}", traduzido["ferramenta"] == equivale and traduzido["dados"] == dado, str(traduzido))
        conferir("sem `pasta`, o pedido roda na raiz do produto (como o servidor); com `pasta`, nela",
                 TRADUTOR.traduzir(evento(p / "src", servidor("front", "ler"), {"caminho": "x"}))["pasta"] == str(p)
                 and TRADUTOR.traduzir(evento(p, servidor("front", "ler"), {"caminho": "x", "pasta": ".claude/worktrees/c"}))["pasta"] == str(p / ".claude/worktrees/c"))
        conferir("ferramenta nativa não tem papel", TRADUTOR.traduzir(evento(p, "Bash", {"command": "ls"}))["papel"] == "")
        conferir("uso errado (argumento de tipo errado) não se traduz: fica com o nome original, e a trava não o conhece",
                 TRADUTOR.traduzir(evento(p, servidor("front", "ler"), {"caminho": 5}))["ferramenta"] == servidor("front", "ler")
                 and TRADUTOR.traduzir(evento(p, servidor("front", "terminal"), {}))["ferramenta"] == servidor("front", "terminal"))
        conferir("argumento da esteira que a trava não aceitaria (aspa simples) não se traduz",
                 TRADUTOR.traduzir(evento(p, servidor("front", "esteira"), {"argumentos": ["it's"]}))["ferramenta"] == servidor("front", "esteira"))
        conferir("a pasta do produto: do `cwd` do evento, subindo; a cópia de uma candidata não vale",
                 TRADUTOR.raiz_a_partir_de(str(p / "src" / "telas")) == p and TRADUTOR.raiz_a_partir_de(str(raiz)) is None
                 and TRADUTOR.raiz_a_partir_de("") is None)
        copia = p / ".claude" / "worktrees" / "agent-candidata1"
        (copia / ".delta-11" / "motor").mkdir(parents=True, exist_ok=True)
        (copia / ".delta-11" / "motor" / "VERSAO").write_text("{}\n", encoding="utf-8")
        conferir("dentro da cópia de uma candidata, o produto é o de fora", TRADUTOR.raiz_a_partir_de(str(copia / "src")) == p)
        shutil.rmtree(copia / ".delta-11")
        servidor_de_fora = carregar("servidor_do_pulso_do_kimi", GANCHOS / "servidor-mcp.py")
        for texto in ("solto.js", "com espaço", "a;b", "", "$(x)", "it's", "linha\nnova", "ok-1", "a*b"):
            try:
                dele = servidor_de_fora.argumento_do_terminal(texto)
            except ValueError:
                dele = ValueError
            try:
                nosso = TRADUTOR.argumento_do_terminal(texto)
            except ValueError:
                nosso = ValueError
            if dele != nosso:
                conferir(f"o argumento do terminal {texto!r}: o tradutor e o servidor escrevem igual", False, f"{dele!r} {nosso!r}")
                break
        else:
            conferir("o argumento do terminal do tradutor é igual ao do servidor, nos casos de borda", True)
        conferir("o `KIMI_CODE_HOME` e as conversas privadas",
                 TRADUTOR.pastas_privadas()[0] == (Path(os.environ["KIMI_CODE_HOME"]).expanduser() if os.environ.get("KIMI_CODE_HOME") else Path.home() / ".delta-11" / "kimi")
                 and Path.home() / ".kimi-code" in TRADUTOR.pastas_privadas())

        # ---------- o vigia: a trava do produto, pelo nome da ferramenta ----------
        codigo, erro = barrado("front", "ler", {"caminho": "src/telas/inicio.js"})
        conferir("o FRONT lê o código pelo servidor dele", codigo == 0, erro)
        codigo, erro = barrado("front", "escrever", {"caminho": "src/telas/novo.js", "conteudo": "x"})
        conferir("o FRONT escreve no território dele", codigo == 0, erro)
        codigo, erro = barrado("front", "escrever", {"caminho": ".delta-11/cofre/novo.txt", "conteudo": "x"})
        conferir("o FRONT não escreve no cofre", codigo == 2 and "cofre" in erro.lower(), erro)
        codigo, erro = barrado("revisor", "escrever", {"caminho": "src/telas/novo.js", "conteudo": "x"})
        conferir("o servidor do REVISOR não deixa escrever código (o papel é o do nome da ferramenta)", codigo == 2, erro)
        codigo, erro = barrado("front", "ler", {"caminho": ".delta-11/cofre/chave.txt"})
        conferir("o FRONT não lê o cofre", codigo == 2, erro)
        codigo, erro = barrado("leitor-do-teste", "ler", {"caminho": "src/telas/inicio.js"})
        conferir("o leitor do teste só lê na pasta dele", codigo == 2, erro)
        codigo, erro = barrado("front", "terminal", {"comando": "git commit -m x"})
        conferir("o terminal do FRONT não mexe na história do git", codigo == 2 and "git" in erro, erro)
        codigo, erro = barrado("shield", "esteira", {"argumentos": ["front", "src/telas/inicio.js"]})
        conferir("a esteira não entrega em nome de outro papel", codigo == 2, erro)
        codigo, erro = barrado("front", "esteira", {"argumentos": ["front", "src/telas/inicio.js"]})
        conferir("a esteira entrega com o nome do próprio papel", codigo == 0, erro)
        for nome, entrada in (("Bash", {"command": "ls"}), ("Write", {"file_path": str(p / "src/a.js"), "content": "x"}), ("Read", {"file_path": str(p / "src/a.js")}),
                              ("Agent", {"subagent_type": "back", "prompt": "x"})):
            codigo, _, erro = vigia(casa, "antes", evento(p, nome, entrada))
            conferir(f"ferramenta nativa ({nome}) que chegue ao vigia é barrada", codigo == 2 and erro.strip() != "", erro)
        codigo, erro = barrado("front", "apagar_tudo", {})
        conferir("ferramenta que o servidor não tem: barrada", codigo == 2, erro)
        codigo, erro = barrado("front", "ler", {"caminho": 5})
        conferir("uso errado da ferramenta: barrado", codigo == 2, erro)
        codigo, erro = barrado("papel-que-nao-existe", "ler", {"caminho": "src/telas/inicio.js"})
        conferir("servidor de um papel que o mapa não tem: barrado", codigo == 2 and "desconhecido" in erro, erro)
        codigo, _, erro = vigia(casa, "antes", evento(p, "mcp__github__create_issue", {"title": "x"}))
        conferir("ferramenta de outro servidor: barrada", codigo == 2, erro)
        codigo, erro = barrado("front", "ler", {"caminho": "src/telas/inicio.js"}, p / "src" / "telas")
        conferir("o evento de uma subpasta do produto acha o produto", codigo == 0, erro)
        codigo, erro = barrado("front", "ler", {"caminho": "src/telas/inicio.js"}, raiz)
        conferir("fora de um produto do Delta-11, nenhuma ferramenta do Delta-11 passa", codigo == 2 and "não é um produto" in erro, erro)
        codigo, _, erro = vigia(casa, "antes", evento(p, servidor("front", "ler"), {"caminho": "src/telas/inicio.js"}, cliente="kimi_code_vscode"))
        conferir("a extensão do VS Code é mandada ao atalho, e nada passa", codigo == 2 and "delta11-kimi" in erro, erro)
        codigo, _, erro = vigia(casa, "antes", "isto não é JSON")
        conferir("entrada que não é JSON: barra", codigo == 2, erro)
        codigo, _, erro = vigia(casa, "antes", "[1, 2]")
        conferir("entrada que não é um objeto: barra", codigo == 2, erro)
        codigo, _, erro = vigia(casa, "nao-existe", evento(p))
        conferir("evento desconhecido: barra e diz o uso", codigo == 2 and "uso" in erro, erro)

        # A frase é a mesma do Claude Code, para a mesma ação.
        _, frase_do_claude = TRAVA_DO_PULSO.rodar(p, "front", "Write", {"file_path": str(p / ".delta-11/cofre/novo.txt"), "content": "x"}, "")
        _, frase_do_kimi = barrado("front", "escrever", {"caminho": ".delta-11/cofre/novo.txt", "conteudo": "x"})
        conferir("a frase da recusa é a mesma do Claude Code", frase_do_claude.strip() == frase_do_kimi.strip() and frase_do_kimi.strip() != "", f"{frase_do_claude!r} {frase_do_kimi!r}")

        # Sem a trava do produto, ou com ela quebrada: falha fechada.
        sem_trava = raiz / "sem-trava"
        shutil.copytree(p, sem_trava, symlinks=True, ignore=shutil.ignore_patterns(".git", "worktrees", "vivos"))
        (sem_trava / ".claude/hooks/delta-11/trava.py").unlink()
        codigo, erro = barrado("front", "ler", {"caminho": "src/telas/inicio.js"}, sem_trava)
        conferir("o produto sem a trava instalada: nada passa", codigo == 2 and "não está instalado" in erro, erro)
        (sem_trava / ".claude/hooks/delta-11/trava.py").write_text("import nao_existe\n", encoding="utf-8")
        codigo, erro = barrado("front", "ler", {"caminho": "src/telas/inicio.js"}, sem_trava)
        conferir("trava quebrada (erro ao carregar): barra", codigo == 2, erro)

        # ---------- o aviso de abertura (UserPromptSubmit) ----------
        conferir("a primeira mensagem de uma sessão nova leva o aviso de abertura",
                 (lambda r: r[0] == 0 and r[1].startswith("Situação do produto, contada pelo motor do Delta-11 ao abrir esta conversa") and "camada-3" in r[1])(
                     vigia(casa, "prompt", evento(p, qual="UserPromptSubmit", sessao="nova-1", prompt="oi"))), "")
        codigo, saida, _ = vigia(casa, "prompt", evento(p, qual="UserPromptSubmit", sessao="nova-1", prompt="outra"))
        conferir("as mensagens seguintes da mesma sessão não repetem o aviso", codigo == 0 and saida == "", saida)
        vigia(casa, "abertura", evento(p, qual="SessionStart", sessao="nova-1", source="resume"))
        codigo, saida, _ = vigia(casa, "prompt", evento(p, qual="UserPromptSubmit", sessao="nova-1", prompt="de novo"))
        conferir("ao retomar a sessão, o aviso sai de novo, com o texto de quem retoma", codigo == 0 and "ao retomar esta conversa" in saida, saida)
        vigia(casa, "abertura", evento(p, qual="SessionStart", sessao="nova-2", source="startup"))
        codigo, saida, _ = vigia(casa, "prompt", evento(p, qual="UserPromptSubmit", sessao="nova-2"))
        conferir("o SessionStart de uma sessão nova guarda `startup`, e o aviso sai", codigo == 0 and "ao abrir esta conversa" in saida, saida)
        codigo, saida, erro = vigia(casa, "prompt", evento(p, qual="UserPromptSubmit", cliente="kimi_code_vscode", sessao="vscode-1"))
        conferir("a mensagem pela extensão do VS Code é barrada, e a frase manda usar o atalho", codigo == 2 and "delta11-kimi" in erro and saida == "", erro)
        codigo, saida, _ = vigia(casa, "prompt", evento(raiz, qual="UserPromptSubmit", sessao="fora-1"))
        conferir("fora de um produto, a mensagem segue com um aviso de que o Delta-11 não funciona ali", codigo == 0 and "não é um produto do Delta-11" in saida, saida)
        (sem_trava / ".claude/hooks/delta-11/situacao.py").unlink()
        codigo, saida, _ = vigia(casa, "prompt", evento(sem_trava, qual="UserPromptSubmit", sessao="sem-trava-1"))
        conferir("sem o aviso de abertura do produto, a sessão não é marcada como avisada",
                 codigo == 2 or (codigo == 0 and saida == "" and not (casa / "sessoes" / "sem-trava-1.json").is_file()), saida)
        conferir("a marca da sessão guarda só a origem e se já avisou (nada do que o agente leu)",
                 json.loads((casa / "sessoes" / "nova-1.json").read_text(encoding="utf-8")) == {"origem": "resume", "avisado": True})
        codigo, _, _ = vigia(casa, "prompt", evento(p, qual="UserPromptSubmit", sessao="../fuga"))
        conferir("a sessão com nome fora do padrão não vira caminho de arquivo", codigo == 0 and not (casa.parent / "fuga.json").exists() and not (casa / "sessoes" / "fuga.json").exists())

        # ---------- a captura dos eventos reais, para o ensaio ----------
        capturados = raiz / "capturados"
        vigia(casa, "antes", evento(p, servidor("front", "ler"), {"caminho": "src/telas/inicio.js"}))
        conferir("sem DELTA11_CAPTURAR_EVENTOS nada é guardado", not capturados.exists())
        bruto = json.dumps(evento(p, servidor("front", "ler"), {"caminho": "src/telas/inicio.js"}), ensure_ascii=False)
        vigia(casa, "antes", bruto, {"DELTA11_CAPTURAR_EVENTOS": str(capturados)})
        vigia(casa, "prompt", evento(p, qual="UserPromptSubmit", sessao="captura-1"), {"DELTA11_CAPTURAR_EVENTOS": str(capturados)})
        vigia(casa, "abertura", evento(p, qual="SessionStart", sessao="captura-1", source="startup"), {"DELTA11_CAPTURAR_EVENTOS": str(capturados)})
        guardados = sorted(capturados.glob("*.json")) if capturados.is_dir() else []
        conferir("com a variável, cada vigia guarda a entrada bruta, um arquivo por evento (antes, prompt, abertura)",
                 len(guardados) == 3 and {a.name.split("-")[2] for a in guardados} == {"antes", "prompt", "abertura"}
                 and any(a.read_text(encoding="utf-8") == bruto for a in guardados), str([a.name for a in guardados]))
        conferir("a captura não muda a decisão: o pedido barrado continua barrado",
                 vigia(casa, "antes", evento(p, servidor("revisor", "escrever"), {"caminho": "src/a.js", "conteudo": "x"}), {"DELTA11_CAPTURAR_EVENTOS": str(capturados)})[0] == 2)
        impossivel = raiz / "arquivo-no-lugar-da-pasta"
        impossivel.write_text("x", encoding="utf-8")
        conferir("pasta de captura que não dá para criar não atrapalha o vigia",
                 vigia(casa, "antes", evento(p, servidor("front", "ler"), {"caminho": "src/telas/inicio.js"}), {"DELTA11_CAPTURAR_EVENTOS": str(impossivel / "dentro")})[0] == 0)

        # ---------- o que se gera para o Kimi: páginas, mcp.json e o modelo do config.toml ----------
        mapa = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
        papeis = list(mapa["agentes"])
        ferramentas_do_servidor = {f["name"] for f in servidor_de_fora.ferramentas_do_servidor(False, True)}

        def frente_da_pagina(papel: str) -> dict:
            texto = (PORTA / "agents" / f"{papel}.md").read_text(encoding="utf-8")
            cabecalho = texto.split("\n---\n", 1)[0].removeprefix("---\n")
            valor: dict = {}
            chave = ""
            for linha in cabecalho.split("\n"):
                if linha.startswith("  - ") and chave:
                    valor[chave].append(linha[4:])
                elif ":" in linha and not linha.startswith(" "):
                    chave, _, resto = linha.partition(":")
                    valor[chave] = [] if not resto.strip() else json.loads(resto) if resto.strip().startswith('"') else resto.strip()
            return valor

        def casa_com(glob: str, nome: str) -> bool:  # o `mcp__...*` do Kimi é um glob: fnmatch faz o mesmo para estes nomes
            import fnmatch
            return fnmatch.fnmatchcase(nome, glob)

        paginas = {papel: frente_da_pagina(papel) for papel in papeis}
        conferir("há uma página do Kimi para cada papel de agentes.md, com o nome do arquivo", all(paginas[p].get("name") == p for p in papeis), str(papeis))
        vazamentos = [(a, b, f) for a in papeis for b in papeis if a != b for f in ferramentas_do_servidor
                      if any(casa_com(g, f"mcp__delta11-{b}__{f}") for g in paginas[a]["tools"])]
        conferir("a lista `tools` de cada papel só alcança o servidor dele: o FRONT não usa o servidor do REVISOR, nem o inverso", not vazamentos, str(vazamentos[:3]))
        conferir("cada papel alcança as ferramentas do próprio servidor",
                 all(casa_com(g, f"mcp__delta11-{p}__ler") for p in papeis for g in paginas[p]["tools"][:1]))
        nativas = {"Read", "Write", "Edit", "Bash", "Glob", "Grep", "ReadMediaFile", "WebFetch", "WebSearch", "FetchURL", "SendMessage"}
        conferir("nenhuma página lista uma ferramenta nativa de arquivo, terminal ou rede", not [p for p in papeis if nativas & set(paginas[p]["tools"])])
        quem_chama = {r["quem"] for r in mapa["rotas"] if r["jeito"] != "mensagem"}
        conferir("`Agent` e `subagents` só nas páginas de quem chama, e com as rotas de rotas.md",
                 all(("Agent" in paginas[p]["tools"]) == (p in quem_chama) and ("subagents" in paginas[p]) == (p in quem_chama) for p in papeis)
                 and all(set(paginas[p].get("subagents", [])) == {c for r in mapa["rotas"] if r["quem"] == p and r["jeito"] != "mensagem" for c in r["chama"]} for p in papeis))
        conferir("o ATLAS tem os agendamentos e o TaskStop, e o FRONT não",
                 {"CronCreate", "CronList", "CronDelete", "TaskStop"} <= set(paginas["atlas"]["tools"]) and not {"TaskStop", "CronCreate"} & set(paginas["front"]["tools"]))
        corpo_do_front = (PORTA / "agents" / "front.md").read_text(encoding="utf-8")
        conferir("a página do Kimi diz as ferramentas do servidor e que o relógio é pedido, e não manda o SendMessage",
                 "## Neste programa (Kimi Code)" in corpo_do_front and "`delta11-front`" in corpo_do_front and "chame `relogio`" in corpo_do_front and "SendMessage" not in corpo_do_front)
        mcp = json.loads((PORTA / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        conferir("o mcp.json tem um servidor por papel, com o papel fixo na linha de comando (nunca o agente o escolhe)",
                 set(mcp) == {f"delta11-{p}" for p in papeis} and all(mcp[f"delta11-{p}"]["args"][-2:] == ["--papel", p] and "--carimbo" not in mcp[f"delta11-{p}"]["args"] for p in papeis))
        conferir("o servidor de cada papel só oferece ferramentas que o servidor tem, e as de escrita só a quem escreve",
                 all(set(mcp[f"delta11-{p}"]["enabledTools"]) <= ferramentas_do_servidor for p in papeis)
                 and "escrever" not in mcp["delta11-leitor-do-teste"]["enabledTools"] and "terminal" in mcp["delta11-atlas"]["enabledTools"]
                 and "esteira" in mcp["delta11-front"]["enabledTools"] and "esteira" not in mcp["delta11-revisor"]["enabledTools"]
                 and "tela_do_app" in mcp["delta11-revisor"]["enabledTools"] and "tela_do_app" not in mcp["delta11-front"]["enabledTools"])
        conferir("o nome de toda ferramenta cabe nos 64 caracteres do Kimi (senão ele a renomeia e o papel se perde)",
                 all(len(f"mcp__delta11-{p}__{f}") <= 64 for p in papeis for f in ferramentas_do_servidor))
        # Cópias pela esteira (Codex e Kimi): quem as rotas dizem que chama candidatas em cópia isolada (o CRONOS) ganha a `esteira` no servidor dele e a linha de como pedir a cópia
        criam_copias = {r["quem"] for r in mapa["rotas"] if r["jeito"] == "cópia isolada"}
        corpo_do_cronos = (PORTA / "agents" / "cronos.md").read_text(encoding="utf-8")
        conferir("Cópias pela esteira: o CRONOS tem a `esteira` no servidor dele (e o `terminal` vigiado, desde 2026-11-21), e a página dele diz como pedir a cópia e passar o caminho à candidata",
                 criam_copias == {"cronos"} and "esteira" in mcp["delta11-cronos"]["enabledTools"] and "terminal" in mcp["delta11-cronos"]["enabledTools"]
                 and '`["cronos", "--nova-copia", "<nome>"]`' in corpo_do_cronos and "CAMINHO: .claude/worktrees/<nome>" in corpo_do_cronos and "passe esse caminho à candidata" in corpo_do_cronos)
        conferir("Cópias pela esteira: quem não chama candidatas em cópia isolada não ganha a `esteira` por isso (o ATLAS, com o terminal vigiado, continua sem ela), e a linha da cópia está só na página do CRONOS",
                 "esteira" not in mcp["delta11-atlas"]["enabledTools"] and "esteira" in mcp["delta11-front"]["enabledTools"]
                 and [p for p in papeis if "--nova-copia" in (PORTA / "agents" / f"{p}.md").read_text(encoding="utf-8")] == ["cronos"])
        modelo = (PORTA / "config-modelo.toml").read_text(encoding="utf-8")
        pedido_do_modelo = tomllib.loads(modelo.replace("@VIGIA@", "vigia"))
        conferir("o modelo do config.toml: as nativas desligadas, o tempo dos agentes chamados (travado_max), os três vigias e as regras de permissão",
                 set(pedido_do_modelo["tools"]["disabled"]) >= {"Bash", "Write", "Edit", "Read", "Glob", "Grep"} and pedido_do_modelo["subagent"]["timeout_ms"] == mapa["travado_max_minutos"] * 60000
                 and [(h["event"], h.get("matcher")) for h in pedido_do_modelo["hooks"]] == [("PreToolUse", "^mcp__delta11-"), ("SessionStart", None), ("UserPromptSubmit", None)]
                 and {r["pattern"] for r in pedido_do_modelo["permission"]["rules"]} >= {"Agent", "mcp__delta11-*"} and "@VIGIA@" in modelo)

        # ---------- a junção do config.toml da casa do Kimi ----------
        vigia_do_pulso = f'python3 -I -B "{casa / "vigia.py"}"'
        junto = CONFIG.juntar("", modelo, vigia_do_pulso)
        lido = tomllib.loads(junto)
        conferir("a junção numa casa sem config.toml: o do modelo, com o comando do vigia", lido["hooks"][0]["command"] == vigia_do_pulso + " antes" and lido["tools"]["disabled"][:2] == ["Bash", "Write"], junto[:200])
        conferir("juntar de novo dá o mesmo arquivo (não duplica o bloco)", CONFIG.juntar(junto, modelo, vigia_do_pulso) == junto)
        antes_do_dono = ('default_model = "kimi-k2"\ntelemetry = false\n\n[tools]\n# o que eu já desligava\ndisabled = [\n  "WebSearch",  # sem busca\n  "FetchURL",\n]\nenabled_algo = 1\n\n'
                         '[theme]\nname = "escuro"\n\n[subagent]\ntimeout_ms = 1000 # curto\n\n[[hooks]]\nevent = "Notification"\ncommand = "echo oi"\n\n[[permission.rules]]\ndecision = "ask"\npattern = "Bash"\n')
        juntado = tomllib.loads(CONFIG.juntar(antes_do_dono, modelo, vigia_do_pulso))
        original = tomllib.loads(antes_do_dono)
        conferir("com um config.toml que já tem [tools] e [subagent]: a lista de ferramentas desligadas se une (as do dono ficam) e o tempo é o do Delta-11",
                 set(original["tools"]["disabled"]) <= set(juntado["tools"]["disabled"]) and "Bash" in juntado["tools"]["disabled"] and juntado["tools"]["enabled_algo"] == 1
                 and juntado["subagent"]["timeout_ms"] == pedido_do_modelo["subagent"]["timeout_ms"])
        conferir("o que o dono tinha continua (modelo, tema, o vigia dele, a regra dele), e os do Delta-11 vêm depois",
                 all(juntado[k] == original[k] for k in ("default_model", "telemetry", "theme")) and juntado["hooks"][0] == original["hooks"][0] and len(juntado["hooks"]) == 4
                 and juntado["permission"]["rules"][0] == original["permission"]["rules"][0])
        conferir("os comentários do dono ficam no arquivo", "# o que eu já desligava" in CONFIG.juntar(antes_do_dono, modelo, vigia_do_pulso) and "# sem busca" in CONFIG.juntar(antes_do_dono, modelo, vigia_do_pulso))
        conferir("a junção sobre um arquivo já junto troca o bloco (outro caminho do vigia) e não duplica as nativas desligadas",
                 (lambda r: len(r["hooks"]) == 4 and sum(h["command"].startswith('python -I -B "C:') for h in r["hooks"]) == 3 and r["tools"]["disabled"].count("Bash") == 1)(
                     tomllib.loads(CONFIG.juntar(CONFIG.juntar(antes_do_dono, modelo, vigia_do_pulso), modelo, 'python -I -B "C:\\Users\\Ana\\.delta-11\\kimi\\vigia.py"'))))
        conferir("o caminho do Windows (barras) e aspas viram texto válido de TOML, inteiro",
                 tomllib.loads(CONFIG.juntar("", modelo, 'python -I -B "C:\\Users\\Ana\\.delta-11\\kimi\\vigia.py"'))["hooks"][0]["command"] == 'python -I -B "C:\\Users\\Ana\\.delta-11\\kimi\\vigia.py" antes')
        conferir("o fim de linha do Windows (CRLF) do arquivo do dono continua CRLF", "\r\n" in CONFIG.juntar(antes_do_dono.replace("\n", "\r\n"), modelo, vigia_do_pulso)
                 and "\n" not in CONFIG.juntar(antes_do_dono.replace("\n", "\r\n"), modelo, vigia_do_pulso).replace("\r\n", ""))
        for nome, ruim in (("um TOML quebrado", "isto não é = = toml [\n"), ("tools escrito sem cabeçalho (chave pontuada)", 'tools.disabled = ["WebSearch"]\n'),
                           ("tools como texto", 'tools = "x"\n')):
            try:
                CONFIG.juntar(ruim, modelo, vigia_do_pulso)
                conferir(f"a junção recusa {nome}, sem mudar nada", False)
            except CONFIG.ConfigRecusada as recusa:
                conferir(f"a junção recusa {nome}, sem mudar nada", str(recusa) != "")
        conferir("a junção não lê nem pede o login do Kimi: só o texto do config.toml entra e sai", "token" not in junto.lower() and "login" not in junto.lower())

        # ---------- os atalhos delta11-kimi (sh) e delta11-kimi.cmd ----------
        if os.name == "nt":
            print("  pulado — o atalho delta11-kimi (roteiro sh): no Windows o atalho é o .cmd, provado nos casos abaixo, no pulso do instalador e em provar-juncao-windows.py")
        else:
            atalho = p / "delta11-kimi"
            shutil.copy2(PORTA / "delta11-kimi", atalho)
            casa_pessoal = raiz / "casa-pessoal"  # o HOME de mentira: nada do computador de verdade é tocado
            (casa_pessoal / ".delta-11" / "kimi").mkdir(parents=True)
            (casa_pessoal / ".delta-11" / "kimi" / "vigia.py").write_text("#\n", encoding="utf-8")
            (casa_pessoal / ".delta-11" / "kimi" / "config.toml").write_text("\n", encoding="utf-8")
            falso = raiz / "falso-bin"
            falso.mkdir()
            registro = raiz / "o-que-o-kimi-recebeu.txt"
            (falso / "kimi").write_text('#!/bin/sh\nif [ "$1" = "--version" ]; then echo "$VERSAO_DO_KIMI_FALSO"; exit 0; fi\n'
                                        f'echo "args=$* casa=$KIMI_CODE_HOME pasta=$(pwd -P)" > "{registro}"\n', encoding="utf-8")
            (falso / "kimi").chmod(0o755)

            def abrir(versao: str = "2.6.3", *args: str, com_kimi: bool = True, atalho_em: Path = atalho, ambiente: dict | None = None) -> tuple[int, str, str]:
                registro.unlink(missing_ok=True)
                caminho = f"{falso}:/usr/bin:/bin" if com_kimi else "/usr/bin:/bin"
                feito = subprocess.run(["/bin/sh", str(atalho_em), *args], capture_output=True, text=True, encoding="utf-8", cwd=raiz,
                                       env={"PATH": caminho, "HOME": str(casa_pessoal), "VERSAO_DO_KIMI_FALSO": versao, **(ambiente or {})})
                return feito.returncode, registro.read_text(encoding="utf-8").strip() if registro.is_file() else "", feito.stderr

            codigo, recebeu, erro = abrir("2.6.3")
            conferir("o atalho abre o Kimi como o ATLAS, na raiz do produto, com a casa do Delta-11",
                     codigo == 0 and recebeu == f"args=--agent atlas casa={casa_pessoal}/.delta-11/kimi pasta={p}", f"{codigo} {recebeu} {erro}")
            conferir("o que o dono digita depois do atalho passa ao Kimi", abrir("2.6.3", "--continue")[1].startswith("args=--agent atlas --continue"))
            conferir("o `KIMI_CODE_HOME` do ambiente (a casa pessoal do Kimi) não vale: o atalho usa o do Delta-11",
                     abrir("2.6.3", ambiente={"KIMI_CODE_HOME": str(raiz / "casa-pessoal-do-kimi")})[1].count("casa-pessoal-do-kimi") == 0)
            codigo, recebeu, erro = abrir("2.5.3")
            conferir("o Kimi mais velho que a versão mínima (2.5.3): o atalho não abre e diz o comando de atualizar", codigo == 1 and recebeu == "" and "kimi upgrade" in erro and "2.6.3" in erro, erro)
            conferir("a versão se compara por número, não por texto (2.10.0 vale; 2.6.2 não)", abrir("2.10.0")[0] == 0 and abrir("2.6.2")[0] == 1 and abrir("3.0.0")[0] == 0 and abrir("kimi 2.7.1 (build)")[0] == 0)
            conferir("sem dizer a versão, não abre", abrir("")[0] == 1)
            codigo, recebeu, erro = abrir(com_kimi=False)
            conferir("sem o comando kimi no computador, o atalho diz isso e não abre", codigo == 1 and "não está instalado" in erro, erro)
            (casa_pessoal / ".delta-11" / "kimi" / "vigia.py").rename(casa_pessoal / ".delta-11" / "kimi" / "vigia.guardado")
            codigo, recebeu, erro = abrir()
            conferir("sem o vigia na casa do Delta-11, o atalho não abre o Kimi (ele abriria sem trava)", codigo == 1 and recebeu == "" and "sem trava" in erro, erro)
            (casa_pessoal / ".delta-11" / "kimi" / "vigia.guardado").rename(casa_pessoal / ".delta-11" / "kimi" / "vigia.py")
            fora = raiz / "fora-de-produto"
            fora.mkdir()
            shutil.copy2(atalho, fora / "delta11-kimi")
            conferir("o atalho fora da pasta de um produto não abre", abrir(atalho_em=fora / "delta11-kimi")[0] == 1)
            conferir("o atalho só roda o `kimi --version` além de abrir: nada de `login`, `doctor` nem outro comando",
                     all(c not in (PORTA / "delta11-kimi").read_text(encoding="utf-8") for c in ("kimi login", "kimi doctor", "kimi -p", "--yolo", "--auto", "KIMI_CODE_TRUST_WORKSPACE")))
        cmd = (PORTA / "delta11-kimi.cmd").read_bytes()
        texto_cmd = cmd.decode("utf-8")
        conferir("o atalho do Windows (.cmd): fim de linha CRLF, casa em %USERPROFILE%\\.delta-11\\kimi, o ATLAS, a versão mínima e o vigia exigido",
                 b"\r\n" in cmd and b"\n" not in cmd.replace(b"\r\n", b"") and 'set "KIMI_CODE_HOME=%USERPROFILE%\\.delta-11\\kimi"' in texto_cmd and "kimi --agent atlas %*" in texto_cmd
                 and 'set "VERSAO_MINIMA_1=2"' in texto_cmd and 'set "VERSAO_MINIMA_2=6"' in texto_cmd and 'set "VERSAO_MINIMA_3=3"' in texto_cmd
                 and '"%KIMI_CODE_HOME%\\vigia.py"' in texto_cmd and "kimi upgrade" in texto_cmd and all(ord(c) < 128 for c in texto_cmd))
        conferir("as duas versões mínimas dos atalhos são a mesma", re.search(r'VERSAO_MINIMA="([\d.]+)"', (PORTA / "delta11-kimi").read_text(encoding="utf-8")).group(1)
                 == ".".join(re.findall(r'VERSAO_MINIMA_\d=(\d+)', texto_cmd)))
        conferir("o atalho e o .cmd estão entre o que o terminal de nenhum papel grava (lugares_que_o_terminal_nao_grava) e no mapa dos lugares",
                 {"delta11-kimi", "delta11-kimi.cmd"} <= set(mapa["lugares_que_o_terminal_nao_grava"]) and next(l for l in mapa["lugares"] if l["regex"] and re.search(l["regex"], "delta11-kimi.cmd"))["escreve"] == ["ninguém"])

    if falhas:
        print(f"PULSO DO KIMI FALHOU — {len(falhas)} caso(s): " + "; ".join(falhas))
        return 1
    print("PULSO DO KIMI OK — o papel vem do nome da ferramenta; o vigia acha o produto e chama a trava dele; a extensão do VS Code vai ao atalho; "
          "o aviso de abertura sai uma vez por sessão; a captura só grava se pedida.")
    return 0


if __name__ == "__main__":
    try:
        codigo = main()
    finally:
        for processo in TRAVA_DO_PULSO.PROCESSOS:
            processo.kill()
    sys.exit(codigo)
