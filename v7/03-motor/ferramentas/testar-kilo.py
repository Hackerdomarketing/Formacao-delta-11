#!/usr/bin/env python3
"""Pulso da porta do Kilo Code (Etapa 4 do plano do v7): prova, sem abrir o Kilo, tudo o que o Delta-11 faz de si para o Kilo Code funcionar como porta.

O que prova (cada item tem o seu caso, com o resultado certo e o errado):
  o tradutor `kilo`: o papel vem do nome da ferramenta (`delta11-<papel>_<ferramenta>`) e tem de concordar com o agente da conversa; `task` vira `Agent` (e `background` vira
    `run_in_background`); os agendamentos são só do ATLAS; ferramenta nativa, servidor de outro nome, papel que não existe, uso errado e argumento que o modelo não escolhe
    chegam à trava sem papel ou sem tradução, e ela barra;
  o plugin (`porta-de-entrada/kilo/delta11-trava.js`), rodado de verdade no Node e no Bun (os dois que o Kilo e o computador podem ter), com os ganchos do Kilo chamados como o Kilo os
    chama: toda ferramenta passa pela trava do produto; a ferramenta nativa é barrada no próprio plugin; um erro, uma trava que falta, quebrada ou lenta, e uma pasta que não é produto
    BARRAM (falha fechada); o agente de cada conversa vem do `chat.params`; o aviso de abertura entra na primeira mensagem do ATLAS e só nela; as instruções pessoais do dono saem do
    prompt; a captura dos eventos reais para o ensaio só existe com DELTA11_CAPTURAR_EVENTOS;
  o que se gera para o Kilo: a página de cada papel (o `"*": deny` primeiro, depois só as ferramentas do servidor dele, o `task` só para as rotas de rotas.md, e nenhum `deny` de
    servidor de outro papel, porque o Kilo o copiaria para o agente chamado), conferida com a regra do Kilo (a última que casa vence); o `kilo.jsonc` (um servidor por papel com o papel
    fixo na linha de comando, os agentes que o Kilo traz sem ferramenta, o tempo das ferramentas, a profundidade das chamadas); os atalhos (as variáveis, a versão mínima, a falta de
    arquivo), rodados com um `kilo` de mentira;
  o servidor: a chave de uma IA que esteja no ambiente do Kilo não chega ao terminal do agente; as pastas do login e da configuração do Kilo ninguém lê.
Usa um produto descartável (o do pulso da trava) e uma casa de mentira (DELTA11_PULSO_CASA, com a marca `.pulso-de-mentira`); nunca grava em `~/.delta-11`, `~/.config/kilo` nem
`~/.local/share/kilo`, e nunca abre o `kilo` (só um `kilo` de mentira, que mora na pasta do pulso).
Uso: python3 testar-kilo.py   (sai com 1 se algum caso der o resultado errado)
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
import types
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `\ufffd` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")

MOTOR = Path(__file__).resolve().parent.parent
GANCHOS = MOTOR / "ganchos"
PORTA = MOTOR / "porta-de-entrada" / "kilo"
MARCA_DA_CASA = ".pulso-de-mentira"
PROGRAMA = "kilo"


def carregar(nome: str, arquivo: Path):
    especificacao = importlib.util.spec_from_file_location(nome, arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


TRAVA_DO_PULSO = carregar("pulso_da_trava_do_kilo", MOTOR / "ferramentas" / "testar-trava.py")
TRADUTOR = carregar("tradutor_kilo_do_pulso", GANCHOS / "motores" / "kilo.py")
SERVIDOR_DO_PULSO = carregar("servidor_do_pulso_do_kilo", MOTOR / "ferramentas" / "testar-servidor.py")
SERVIDOR = carregar("servidor_do_kilo_do_pulso", GANCHOS / "servidor-mcp.py")
SISTEMAS = carregar("sistemas_do_pulso_do_kilo", MOTOR / "sistemas" / "__init__.py")
MONTADOR = carregar("montador_do_pulso_do_kilo", MOTOR / "ferramentas" / "montar-agentes.py")
MONTADOR_NS = types.SimpleNamespace(**vars(MONTADOR))
AGENTES_DA_TABELA = MONTADOR.tabela(MOTOR / "agentes.md")
LUGARES_DA_TABELA, ROTAS_DA_TABELA = MONTADOR.ler_lugares(AGENTES_DA_TABELA), MONTADOR.ler_rotas(AGENTES_DA_TABELA)

CONDUTOR = r"""
// O condutor do pulso: carrega o plugin como o Kilo o carrega (a exportação padrão, com `id` e `server`), monta os ganchos e chama os passos de um cenário, na ordem.
import { readFileSync } from "node:fs"
import { pathToFileURL } from "node:url"
const [, , plugin, cenario, diretorio] = process.argv
const modulo = await import(pathToFileURL(plugin).href)
const resultados = [{ id: modulo.default.id, tipo: typeof modulo.default.server }]
const ganchos = await modulo.default.server({ directory: diretorio })
for (const passo of JSON.parse(readFileSync(cenario, "utf8"))) {
  const saida = passo.saida ?? {}
  try {
    if (passo.funcao) {
      resultados.push({ ok: true, valor: modulo[passo.funcao](...passo.argumentos) })
      continue
    }
    await ganchos[passo.gancho](passo.entrada, saida)
    resultados.push({ ok: true, saida })
  } catch (erro) {
    resultados.push({ ok: false, erro: String(erro.message), saida })
  }
}
console.log(JSON.stringify(resultados))
"""

# O que o Kilo faz com as regras de permissão de um agente (lido em kilo 7.8.27, packages/opencode/src/permission/index.ts): a ÚLTIMA regra que casa vence; a ferramenta some do
# que o modelo vê quando a última regra que casa com o nome dela é um `deny` de padrão `*`.
def casa(nome: str, padrao: str) -> bool:
    return re.fullmatch(re.escape(padrao).replace(r"\*", ".*"), nome) is not None


def ferramenta_escondida(nome: str, regras: list[tuple[str, str, str]]) -> bool:
    achada = [r for r in regras if casa(nome, r[0])]
    return bool(achada) and achada[-1][1] == "*" and achada[-1][2] == "deny"


def regras_da_pagina(texto: str) -> tuple[dict, list[tuple[str, str, str]]]:
    """(a frente da página, as regras `(permissão, padrão, ação)` na ordem em que o Kilo as lê)."""
    cabecalho = texto.split("\n---\n", 1)[0].removeprefix("---\n")
    frente: dict = {}
    regras: list[tuple[str, str, str]] = []
    dentro_da_permissao, pai = False, ""
    for linha in cabecalho.split("\n"):
        if not linha.startswith(" "):
            dentro_da_permissao = linha.startswith("permission:")
            chave, _, resto = linha.partition(":")
            if not dentro_da_permissao:
                frente[chave] = json.loads(resto.strip()) if resto.strip().startswith('"') else resto.strip()
            continue
        recuo = len(linha) - len(linha.lstrip(" "))
        chave, _, resto = linha.strip().partition(":")
        chave, resto = chave.strip('"'), resto.strip()
        if recuo == 2 and resto:
            regras.append((chave, "*", resto))
            pai = ""
        elif recuo == 2:
            pai = chave
        elif recuo == 4 and pai:
            regras.append((pai, chave, resto))
    return frente, regras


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
        casa_de_mentira = raiz / "casa-de-mentira"
        casa_de_mentira.mkdir()
        (casa_de_mentira / MARCA_DA_CASA).write_text("", encoding="utf-8")
        os.environ["DELTA11_PULSO_CASA"] = str(casa_de_mentira)
        SERVIDOR_DO_PULSO.montar_o_produto(p)
        (p / ".delta-11" / "motor" / "VERSAO").write_text(json.dumps({"delta11": "v7", "id": "pulso-do-kilo-0001", "motor": "claude-code", "portas": ["claude-code", "kilo"],
                                                                      "sistema": SISTEMAS.qual()}) + "\n", encoding="utf-8")
        mapa = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
        papeis = list(mapa["agentes"])
        limpo = raiz / "produto-limpo"  # o produto como nasceu: cada rodada do plugin começa dele (a trava guarda o que viu, por exemplo o ARQUITETO que está trabalhando)
        shutil.copytree(p, limpo, symlinks=True)
        produto_do_plugin = [p]

        def servidor(papel: str, ferramenta: str) -> str:
            return f"delta11-{papel}_{ferramenta}"

        def evento(nome: str, entrada: dict | None = None, agente: str = "", cwd: Path | str | None = None, sessao: str = "sessao-1", qual: str = "PreToolUse", **mais) -> dict:
            return {"hook_event_name": qual, "session_id": sessao, "cwd": str(cwd or p), "agent_name": agente, "tool_name": nome, "tool_input": entrada or {}, "client_type": "kilo", **mais}

        def trava(pedido: dict | str, produto: Path | None = None, programa: str = "trava.py") -> tuple[int, str, str]:
            """O que o plugin faz: `python -I -B .claude/hooks/delta-11/<programa> kilo`, o evento em JSON na entrada. (código, saída, erro)"""
            texto = pedido if isinstance(pedido, str) else json.dumps(pedido, ensure_ascii=False)
            ambiente = {k: v for k, v in os.environ.items() if not k.startswith("DELTA11_CAPTURAR") and k != "CLAUDE_PROJECT_DIR"}
            feito = subprocess.run([sys.executable, "-I", "-B", str((produto or p) / ".claude/hooks/delta-11" / programa), PROGRAMA], input=texto, capture_output=True, text=True,
                                   encoding="utf-8", env=ambiente)
            return feito.returncode, feito.stdout, feito.stderr

        # ---------- o tradutor ----------
        pedido = TRADUTOR.traduzir(evento(servidor("front", "escrever"), {"caminho": "src/telas/novo.js", "conteudo": "x"}, agente="front"))
        conferir("o papel vem do nome da ferramenta, e escrever vira Write com o arquivo que escreve",
                 pedido["papel"] == "front" and pedido["ferramenta"] == "Write" and pedido["arquivos"] == ["src/telas/novo.js"]
                 and pedido["dados"] == {"file_path": "src/telas/novo.js", "content": "x"} and pedido["evento"] == "antes" and pedido["sessao"] == "sessao-1", str(pedido))
        conferir("o papel de nome composto (leitor-do-teste) sai inteiro, e a ferramenta com `_` (caixa_do_produto) também",
                 TRADUTOR.traduzir(evento(servidor("leitor-do-teste", "ler"), {"caminho": "x"}))["papel"] == "leitor-do-teste"
                 and TRADUTOR.do_servidor("delta11-front_caixa_do_produto") == ("front", "caixa_do_produto")
                 and TRADUTOR.do_servidor("delta11-leitor-do-teste_tela_do_app") == ("leitor-do-teste", "tela_do_app"))
        for ferramenta, entrada, equivale, dado in (
                ("ler", {"caminho": "a.js"}, "Read", {"file_path": "a.js"}),
                ("buscar", {"padrao": "oi", "caminho": "src"}, "Grep", {"pattern": "oi", "path": "src"}),
                ("listar", {"padrao": "**/*.js"}, "Glob", {"pattern": "**/*.js"}),
                ("editar", {"caminho": "a.js", "antigo": "1", "novo": "2"}, "Edit", {"file_path": "a.js", "old_string": "1", "new_string": "2"}),
                ("terminal", {"comando": "npm test"}, "PowerShell" if os.name == "nt" else "Bash", {"command": "npm test"}),  # no Windows o terminal do servidor é o PowerShell para a trava
                ("esteira", {"argumentos": ["front", "src/a b.js"]}, "Bash", {"command": "sh esteira front 'src/a b.js'"}),
                ("caixa_do_produto", {"argumentos": ["olhar", "npm", "test"]}, "Bash", {"command": mapa["caixa_do_produto"] + " olhar npm test"}),
                ("relogio", {}, "relogio", {})):
            traduzido = TRADUTOR.traduzir(evento(servidor("front", ferramenta), entrada, agente="front"))
            conferir(f"o tradutor: {ferramenta} vira {equivale}", traduzido["ferramenta"] == equivale and traduzido["dados"] == dado, str(traduzido))
        conferir("o agente da conversa que discorda do servidor deixa o pedido sem papel; sem agente dito, vale o do servidor",
                 TRADUTOR.traduzir(evento(servidor("front", "ler"), {"caminho": "x"}, agente="back"))["papel"] == ""
                 and TRADUTOR.traduzir(evento(servidor("front", "ler"), {"caminho": "x"}, agente="FRONT"))["papel"] == "front"
                 and TRADUTOR.traduzir(evento(servidor("front", "ler"), {"caminho": "x"}))["papel"] == "front")
        conferir("sem `pasta`, o pedido roda na raiz do produto (como o servidor); com `pasta`, nela",
                 TRADUTOR.traduzir(evento(servidor("front", "ler"), {"caminho": "x"}, cwd=p / "src"))["pasta"] == str(p)
                 and TRADUTOR.traduzir(evento(servidor("front", "ler"), {"caminho": "x", "pasta": ".claude/worktrees/c"}))["pasta"] == str(p / ".claude/worktrees/c"))
        for nativa in ("bash", "read", "edit", "write", "glob", "grep", "webfetch", "websearch", "todowrite", "skill", "list_mcp_resources", "invalid"):
            traduzido = TRADUTOR.traduzir(evento(nativa, {"command": "ls"}, agente="front"))
            if traduzido["papel"] != "" or traduzido["ferramenta"] != nativa:
                conferir(f"a ferramenta nativa `{nativa}` não tem papel nem tradução", False, str(traduzido))
                break
        else:
            conferir("as ferramentas nativas do Kilo não têm papel nem tradução (a trava as barra)", True)
        conferir("uso errado (argumento de tipo errado, ferramenta que o servidor não tem) não se traduz: fica com o nome original e sem papel",
                 TRADUTOR.traduzir(evento(servidor("front", "ler"), {"caminho": 5}))["ferramenta"] == servidor("front", "ler")
                 and TRADUTOR.traduzir(evento(servidor("front", "ler"), {"caminho": 5}))["papel"] == ""
                 and TRADUTOR.traduzir(evento(servidor("front", "apagar_tudo"), {}))["ferramenta"] == servidor("front", "apagar_tudo")
                 and TRADUTOR.traduzir(evento(servidor("front", "apagar_tudo"), {}))["papel"] == ""
                 and TRADUTOR.traduzir(evento("delta11-front_", {}))["papel"] == "" and TRADUTOR.traduzir(evento("delta11-front", {}))["papel"] == "")
        chamada = TRADUTOR.traduzir(evento("task", {"description": "x", "prompt": "faça", "subagent_type": "Cronos", "background": True}, agente="atlas"))
        conferir("`task` vira `Agent`: o papel é o agente da conversa, `background` vira `run_in_background`, `subagent_type` em minúsculas, e o texto da chamada segue junto",
                 chamada["papel"] == "atlas" and chamada["ferramenta"] == "Agent" and chamada["dados"] == {"subagent_type": "cronos", "prompt": "faça", "run_in_background": True}, str(chamada))
        conferir("`task` sem `background` é de primeiro plano (`run_in_background: false`)",
                 TRADUTOR.traduzir(evento("task", {"description": "x", "prompt": "p", "subagent_type": "arquiteto"}, agente="atlas"))["dados"]["run_in_background"] is False)
        for ruim, entrada in (("outro modelo", {"prompt": "p", "subagent_type": "back", "model": "x"}), ("outro provedor", {"prompt": "p", "subagent_type": "back", "provider": "x"}),
                              ("variante", {"prompt": "p", "subagent_type": "back", "variant": "max"}), ("sem subagent_type", {"prompt": "p"}),
                              ("background de tipo errado", {"prompt": "p", "subagent_type": "back", "background": "sim"})):
            traduzido = TRADUTOR.traduzir(evento("task", entrada, agente="atlas"))
            conferir(f"`task` com {ruim}: sem papel e sem tradução (a trava a barra)", traduzido["papel"] == "" and traduzido["ferramenta"] == "task", str(traduzido))
        conferir("`task` sem agente dito na conversa fica sem papel", TRADUTOR.traduzir(evento("task", {"prompt": "p", "subagent_type": "back"}))["papel"] == "")
        conferir("os agendamentos (cron_*) viram os do Claude Code, só para o ATLAS",
                 TRADUTOR.traduzir(evento("cron_create", {"prompt": "x", "cron": "*/5 * * * *"}, agente="atlas"))["ferramenta"] == "CronCreate"
                 and TRADUTOR.traduzir(evento("cron_create", {"prompt": "x"}, agente="atlas"))["papel"] == "atlas"
                 and TRADUTOR.traduzir(evento("cron_list", {}, agente="front"))["papel"] == "" and TRADUTOR.traduzir(evento("cron_delete", {"id": "1"}))["papel"] == "")
        conferir("o aviso de abertura (UserPromptSubmit) vira o evento `abertura`, com a origem",
                 (lambda q: q["evento"] == "abertura" and q["origem"] == "startup")(TRADUTOR.traduzir({"hook_event_name": "UserPromptSubmit", "session_id": "s", "cwd": str(p), "source": "startup"})))
        conferir("a pasta do produto: do `cwd` do evento, subindo; a cópia de uma candidata não vale",
                 TRADUTOR.raiz_a_partir_de(str(p / "src" / "telas")) == p and TRADUTOR.raiz_a_partir_de(str(raiz)) is None and TRADUTOR.raiz_a_partir_de("") is None)
        conferir("o argumento do terminal do tradutor é o do servidor, nos casos de borda",
                 all((lambda t: (SERVIDOR.argumento_do_terminal(t) if True else None) == TRADUTOR.argumento_do_terminal(t))(t) for t in ("solto.js", "com espaço", "a;b", "$(x)", "ok-1", "a*b")))
        conferir("as conversas e o login do Kilo são privados, no `XDG_DATA_HOME` que ele respeita e no padrão",
                 Path.home() / ".local" / "share" / "kilo" in TRADUTOR.pastas_privadas())
        conferir("o processo de um pid que não existe não está vivo; o do próprio pulso está", not TRADUTOR.processo_vivo(2 ** 22 + 12345, "x") and TRADUTOR.processo_vivo(os.getpid(), "x"))
        conferir("o motor conhece o programa `kilo` (motor.py)", carregar("motor_do_pulso_do_kilo", GANCHOS / "motor.py").PROGRAMAS.get("kilo") == "kilo")

        # ---------- a trava do produto, chamada como o plugin a chama ----------
        codigo, _, erro = trava(evento(servidor("front", "ler"), {"caminho": "src/telas/inicio.js"}, agente="front"))
        conferir("o FRONT lê o código pelo servidor dele", codigo == 0, erro)
        codigo, _, erro = trava(evento(servidor("front", "escrever"), {"caminho": "src/telas/novo.js", "conteudo": "x"}, agente="front"))
        conferir("o FRONT escreve no território dele", codigo == 0, erro)
        codigo, _, erro = trava(evento(servidor("front", "escrever"), {"caminho": ".delta-11/cofre/novo.txt", "conteudo": "x"}, agente="front"))
        conferir("o FRONT não escreve no cofre", codigo == 2 and "cofre" in erro.lower(), erro)
        codigo, _, erro = trava(evento(servidor("revisor", "escrever"), {"caminho": "src/telas/novo.js", "conteudo": "x"}, agente="revisor"))
        conferir("o servidor do REVISOR não deixa escrever código", codigo == 2, erro)
        codigo, _, erro = trava(evento(servidor("front", "ler"), {"caminho": ".delta-11/cofre/chave.txt"}, agente="front"))
        conferir("o FRONT não lê o cofre", codigo == 2, erro)
        codigo, _, erro = trava(evento(servidor("front", "terminal"), {"comando": "git commit -m x"}, agente="front"))
        conferir("o terminal do FRONT não mexe na história do git", codigo == 2 and "git" in erro, erro)
        codigo, _, erro = trava(evento(servidor("shield", "esteira"), {"argumentos": ["front", "src/telas/inicio.js"]}, agente="shield"))
        conferir("a esteira não entrega em nome de outro papel", codigo == 2, erro)
        codigo, _, erro = trava(evento(servidor("front", "ler"), {"caminho": str(Path.home() / ".local/share/kilo/auth.json")}, agente="front"))
        conferir("o login do Kilo (~/.local/share/kilo) ninguém lê", codigo == 2 and erro.strip() != "", erro)
        codigo, _, erro = trava(evento(servidor("front", "ler"), {"caminho": str(Path.home() / ".config/kilo/kilo.jsonc")}, agente="front"))
        conferir("a configuração pessoal do Kilo (~/.config/kilo) ninguém lê", codigo == 2 and erro.strip() != "", erro)
        codigo, _, erro = trava(evento(servidor("front", "escrever"), {"caminho": "delta11-kilo", "conteudo": "x"}, agente="front"))
        conferir("o atalho `delta11-kilo` nenhum agente escreve", codigo == 2, erro)
        codigo, _, erro = trava(evento(servidor("front", "escrever"), {"caminho": ".kilo/plugins/delta11-trava.js", "conteudo": "x"}, agente="front"))
        conferir("o plugin da trava (em .kilo/) nenhum agente escreve", codigo == 2, erro)
        for nome, entrada in (("bash", {"command": "ls"}), ("write", {"filePath": str(p / "src/a.js"), "content": "x"}), ("read", {"filePath": str(p / "src/a.js")}),
                              ("edit", {"filePath": "x"}), ("webfetch", {"url": "https://exemplo.com"})):
            codigo, _, erro = trava(evento(nome, entrada, agente="front"))
            conferir(f"ferramenta nativa ({nome}) que chegue à trava é barrada", codigo == 2 and erro.strip() != "", erro)
        codigo, _, erro = trava(evento(servidor("front", "apagar_tudo"), {}, agente="front"))
        conferir("ferramenta que o servidor não tem: barrada", codigo == 2, erro)
        codigo, _, erro = trava(evento(servidor("front", "ler"), {"caminho": 5}, agente="front"))
        conferir("uso errado da ferramenta: barrado", codigo == 2, erro)
        codigo, _, erro = trava(evento(servidor("papel-que-nao-existe", "ler"), {"caminho": "src/telas/inicio.js"}))
        conferir("servidor de um papel que o mapa não tem: barrado", codigo == 2 and "desconhecido" in erro, erro)
        codigo, _, erro = trava(evento("github_create_issue", {"title": "x"}, agente="front"))
        conferir("ferramenta de outro servidor: barrada", codigo == 2, erro)
        codigo, _, erro = trava(evento(servidor("front", "ler"), {"caminho": "src/telas/inicio.js"}, agente="atlas"))
        conferir("o agente da conversa que não é o dono do servidor: barrado", codigo == 2, erro)
        codigo, _, erro = trava(evento("task", {"description": "x", "prompt": "p", "subagent_type": "back", "background": False}, agente="atlas"))
        conferir("o ATLAS não chama o BACK (a rota não existe)", codigo == 2 and "não chama" in erro, erro)
        codigo, _, erro = trava(evento("task", {"description": "x", "prompt": "p", "subagent_type": "cronos", "background": False}, agente="atlas"))
        conferir("o ATLAS chama o CRONOS em segundo plano: em primeiro plano, barra", codigo == 2 and "segundo plano" in erro, erro)
        codigo, _, erro = trava(evento("task", {"description": "x", "prompt": "p", "subagent_type": "cronos", "background": True}, agente="atlas"))
        conferir("o ATLAS liga o CRONOS sem dizer a pasta do quadro: barra, com a frase que pede a pasta", codigo == 2 and "diz a pasta do quadro" in erro, erro)
        codigo, _, erro = trava(evento("task", {"description": "x", "prompt": "Conduza .delta-11/quadro/camada-2/: leia a abertura e o que já houver no quadro.", "subagent_type": "cronos",
                                                "background": True}, agente="atlas"))
        conferir("o ATLAS liga o CRONOS dizendo a pasta do quadro: a trava lê a pasta no texto da chamada (não pede de novo a pasta)", "diz a pasta do quadro" not in erro, erro)
        codigo, _, erro = trava(evento("task", {"description": "x", "prompt": "p", "subagent_type": "arquiteto", "background": False}, agente="atlas"))
        conferir("o ATLAS chama o ARQUITETO em primeiro plano", codigo == 0, erro)
        codigo, _, erro = trava(evento("task", {"description": "x", "prompt": "p", "subagent_type": "arquiteto", "model": "x"}, agente="atlas"))
        conferir("a chamada que escolhe outro modelo: barrada", codigo == 2, erro)
        codigo, _, erro = trava(evento(servidor("front", "ler"), {"caminho": "src/telas/inicio.js"}, agente="front", cwd=raiz))
        conferir("fora de um produto do Delta-11, nenhuma ferramenta do Delta-11 passa", codigo == 2 and "produto" in erro, erro)
        codigo, _, erro = trava("isto não é JSON")
        conferir("entrada que não é JSON: barra", codigo == 2, erro)
        _, frase_do_claude = TRAVA_DO_PULSO.rodar(p, "front", "Write", {"file_path": str(p / ".delta-11/cofre/novo.txt"), "content": "x"}, "")
        _, _, frase_do_kilo = trava(evento(servidor("front", "escrever"), {"caminho": ".delta-11/cofre/novo.txt", "conteudo": "x"}, agente="front"))
        conferir("a frase da recusa é a mesma do Claude Code", frase_do_claude.strip() == frase_do_kilo.strip() and frase_do_kilo.strip() != "", f"{frase_do_claude!r} {frase_do_kilo!r}")
        sem_motor = raiz / "sem-motor"
        shutil.copytree(p, sem_motor, symlinks=True, ignore=shutil.ignore_patterns(".git", "worktrees", "vivos"))
        (sem_motor / ".claude/hooks/delta-11/motores/kilo.py").unlink()
        codigo, _, erro = trava(evento(servidor("front", "ler"), {"caminho": "src/telas/inicio.js"}, agente="front", cwd=sem_motor), sem_motor)
        conferir("o produto sem o tradutor do Kilo instalado: a trava barra (falha fechada)", codigo == 2, erro)
        codigo, saida, erro = trava({"hook_event_name": "UserPromptSubmit", "session_id": "nova-1", "cwd": str(p), "source": "startup"}, programa="situacao.py")
        conferir("o aviso de abertura pelo tradutor do Kilo: o texto do produto, com a camada aberta",
                 codigo == 0 and saida.startswith("Situação do produto, contada pelo motor do Delta-11 ao abrir esta conversa") and "camada-3" in saida, saida + erro)

        # ---------- o plugin, rodado de verdade ----------
        plugin_fonte = (PORTA / "delta11-trava.js").read_text(encoding="utf-8")
        conferir("o plugin tem o `{{PYTHON}}` uma vez só, para o instalador trocar, e só importa do Node (sem `npm install`)",
                 plugin_fonte.count("{{PYTHON}}") == 1 and set(re.findall(r'^import .* from "([^"]+)"', plugin_fonte, re.M)) <= {"node:child_process", "node:fs", "node:path"}
                 and "export default {" in plugin_fonte and 'id: "delta11-trava"' in plugin_fonte)
        trabalho = raiz / "plugin"
        trabalho.mkdir()
        (trabalho / "condutor.mjs").write_text(CONDUTOR, encoding="utf-8")

        def montar_o_plugin(nome: str, python: str) -> Path:
            arquivo = trabalho / f"{nome}.mjs"
            arquivo.write_text(plugin_fonte.replace("{{PYTHON}}", python.replace("\\", "\\\\")), encoding="utf-8")
            return arquivo

        plugin = montar_o_plugin("delta11-trava", sys.executable)
        executaveis = [(nome, shutil.which(nome)) for nome in ("node", "bun") if shutil.which(nome)]
        if not executaveis:
            print("  pulado — sem Node nem Bun neste computador: o plugin não foi rodado (o Kilo o roda dentro do Bun dele)")

        def rodar_o_plugin(executavel: str, passos: list[dict], diretorio: Path | None = None, arquivo: Path | None = None, ambiente: dict | None = None) -> list[dict]:
            cenario = trabalho / "cenario.json"
            cenario.write_text(json.dumps(passos, ensure_ascii=False), encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if not k.startswith("DELTA11_CAPTURAR")}
            feito = subprocess.run([executavel, str(trabalho / "condutor.mjs"), str(arquivo or plugin), str(cenario), str(diretorio or produto_do_plugin[0])], capture_output=True, text=True,
                                   encoding="utf-8", env={**env, **(ambiente or {})}, cwd=trabalho, timeout=300)
            if feito.returncode != 0:
                raise RuntimeError(f"{executavel} saiu com {feito.returncode}: {(feito.stderr or feito.stdout)[-400:]}")
            return json.loads(feito.stdout.strip().splitlines()[-1])

        def antes(nome: str, args: dict | None = None, sessao: str = "s1") -> dict:
            return {"gancho": "tool.execute.before", "entrada": {"tool": nome, "sessionID": sessao, "callID": "c1"}, "saida": {"args": args if args is not None else {}}}

        def agente(quem: str, sessao: str = "s1") -> dict:
            return {"gancho": "chat.params", "entrada": {"sessionID": sessao, "agent": quem, "model": {"id": "m"}, "provider": {}}}

        for executavel, caminho in executaveis:
            rotulo = f"[{executavel}] "
            produto_do_plugin[0] = raiz / f"produto-do-{executavel}"
            shutil.copytree(limpo, produto_do_plugin[0], symlinks=True)
            passos = [
                agente("front"),                                                                                                         # 1
                antes(servidor("front", "ler"), {"caminho": "src/telas/inicio.js"}),                                                      # 2 passa
                antes(servidor("front", "escrever"), {"caminho": ".delta-11/cofre/novo.txt", "conteudo": "x"}),                           # 3 barra (a trava)
                antes("bash", {"command": "ls"}),                                                                                         # 4 barra (nativa)
                antes("edit", {"filePath": "x"}),                                                                                         # 5
                antes("github_create_issue", {"title": "x"}),                                                                             # 6
                antes(servidor("revisor", "ler"), {"caminho": "src/telas/inicio.js"}),                                                    # 7 barra: a conversa é do FRONT
                antes("task", {"description": "x", "prompt": "p", "subagent_type": "cronos"}, "sem-agente"),                              # 8 barra: sem agente dito
                agente("atlas", "s2"),                                                                                                    # 9
                antes("task", {"description": "x", "prompt": "p", "subagent_type": "arquiteto", "background": False}, "s2"),              # 10 passa
                antes("task", {"description": "x", "prompt": "p", "subagent_type": "back", "background": True}, "s2"),                    # 11 barra: sem rota
                antes("task", {"description": "x", "prompt": "p", "subagent_type": "arquiteto", "model": "x"}, "s2"),                    # 12 barra: outro modelo
                antes("cron_create", {"prompt": "x", "cron": "*/30 * * * *"}, "s2"),                                                      # 13 passa (ATLAS)
                antes("cron_create", {"prompt": "x", "cron": "*/30 * * * *"}),                                                            # 14 barra (FRONT)
                antes("", {}),                                                                                                            # 15 barra
                antes(servidor("front", "ler"), {"caminho": 5}),                                                                          # 16 barra: uso errado
            ]
            r = rodar_o_plugin(caminho, passos)
            conferir(rotulo + "o plugin é carregado como o Kilo o carrega: `id` e `server` (função)", r[0] == {"id": "delta11-trava", "tipo": "function"}, str(r[0]))
            r = r[1:]
            conferir(rotulo + "a ferramenta do papel passa pela trava e passa", r[1]["ok"] is True, str(r[1]))
            conferir(rotulo + "o que a trava barra, o plugin barra, com a frase dela", r[2]["ok"] is False and r[2]["erro"].startswith("TRAVA DO DELTA-11") and "cofre" in r[2]["erro"].lower(), str(r[2]))
            conferir(rotulo + "ferramenta nativa e de outro servidor: barradas no próprio plugin, com a frase que manda usar o servidor",
                     all(r[i]["ok"] is False and r[i]["erro"].startswith("TRAVA DO DELTA-11") for i in (3, 4, 5)) and "desligada" in r[3]["erro"], str([r[3], r[4], r[5]]))
            conferir(rotulo + "o servidor de outro papel que o agente da conversa não é: barrado", r[6]["ok"] is False, str(r[6]))
            conferir(rotulo + "`task` sem o agente dito pelo Kilo: barrado, e a frase diz o motivo", r[7]["ok"] is False and "qual agente" in r[7]["erro"], str(r[7]))
            conferir(rotulo + "`task` do ATLAS: a rota que existe passa, a que não existe e a que escolhe outro modelo barram",
                     r[9]["ok"] is True and r[10]["ok"] is False and "não chama" in r[10]["erro"] and r[11]["ok"] is False, str(r[9:12]))
            conferir(rotulo + "o agendamento passa para o ATLAS e barra para o FRONT", r[12]["ok"] is True and r[13]["ok"] is False, str(r[12:14]))
            conferir(rotulo + "ferramenta sem nome e uso errado: barrados", r[14]["ok"] is False and r[15]["ok"] is False, str(r[14:16]))

            # falha fechada
            quebrado = [agente("front"), antes(servidor("front", "ler"), {"caminho": "src/telas/inicio.js"})]
            r = rodar_o_plugin(caminho, quebrado, arquivo=montar_o_plugin("sem-python", str(raiz / "nao-existe" / "python")))[1:]
            conferir(rotulo + "o Python que não roda: a ferramenta é barrada (nada passa)", r[1]["ok"] is False and "TRAVA DO DELTA-11" in r[1]["erro"], str(r[1]))
            copia = raiz / "produto-sem-trava"
            shutil.copytree(p, copia, symlinks=True, ignore=shutil.ignore_patterns(".git", "worktrees", "vivos"))
            (copia / ".claude/hooks/delta-11/trava.py").unlink()
            r = rodar_o_plugin(caminho, quebrado, diretorio=copia)[1:]
            conferir(rotulo + "a trava que falta no produto: barra", r[1]["ok"] is False, str(r[1]))
            (copia / ".claude/hooks/delta-11/trava.py").write_text("import nao_existe\n", encoding="utf-8")
            r = rodar_o_plugin(caminho, quebrado, diretorio=copia)[1:]
            conferir(rotulo + "a trava quebrada (erro ao carregar): barra", r[1]["ok"] is False, str(r[1]))
            (copia / ".claude/hooks/delta-11/trava.py").write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
            lento = plugin_fonte.replace("{{PYTHON}}", sys.executable.replace("\\", "\\\\")).replace("const TEMPO_DO_MOTOR_MS = 25000", "const TEMPO_DO_MOTOR_MS = 1500")
            assert "TEMPO_DO_MOTOR_MS = 1500" in lento
            (trabalho / "lento.mjs").write_text(lento, encoding="utf-8")
            r = rodar_o_plugin(caminho, quebrado, diretorio=copia, arquivo=trabalho / "lento.mjs")[1:]
            conferir(rotulo + "a trava lenta (passa do tempo): barra", r[1]["ok"] is False and "tempo" in r[1]["erro"], str(r[1]))
            r = rodar_o_plugin(caminho, quebrado, diretorio=raiz)[1:]
            conferir(rotulo + "uma pasta que não é produto do Delta-11: nada passa", r[1]["ok"] is False and "não é um produto" in r[1]["erro"], str(r[1]))

            # o aviso de abertura
            passos = [{"gancho": "chat.message", "entrada": {"sessionID": "a1", "agent": "atlas"}, "saida": {"message": {}, "parts": [{"type": "text", "text": "oi"}]}},
                      {"gancho": "chat.message", "entrada": {"sessionID": "a1", "agent": "atlas"}, "saida": {"message": {}, "parts": [{"type": "text", "text": "outra"}]}},
                      {"gancho": "chat.message", "entrada": {"sessionID": "f1", "agent": "front"}, "saida": {"message": {}, "parts": [{"type": "text", "text": "tarefa"}]}},
                      {"gancho": "chat.message", "entrada": {"sessionID": "a2", "agent": "atlas"}, "saida": {"message": {}, "parts": [{"type": "text", "text": "sintético", "synthetic": True},
                                                                                                                              {"type": "text", "text": "segunda parte"}]}},
                      {"gancho": "chat.message", "entrada": {"sessionID": "a3"}, "saida": {"message": {}, "parts": [{"type": "text", "text": "sem agente"}]}}]
            r = rodar_o_plugin(caminho, passos)[1:]
            textos = [x["saida"]["parts"][0]["text"] for x in r]
            conferir(rotulo + "a primeira mensagem do ATLAS leva o aviso de abertura do produto, depois do texto do dono",
                     textos[0].startswith("oi\n\nSituação do produto, contada pelo motor do Delta-11 ao abrir esta conversa") and "camada-3" in textos[0], textos[0][:200])
            conferir(rotulo + "as mensagens seguintes da mesma conversa, as de outros agentes e as sem agente dito não levam o aviso",
                     textos[1] == "outra" and textos[2] == "tarefa" and textos[4] == "sem agente", str(textos))
            conferir(rotulo + "o aviso vai na primeira parte de texto que não é sintética", r[3]["saida"]["parts"][0]["text"] == "sintético" and "Situação do produto" in r[3]["saida"]["parts"][1]["text"])

            # as instruções pessoais saem do prompt
            casa_do_dono = str(Path.home())
            sistema = [f"cabeçalho\nInstructions from: {produto_do_plugin[0]}/AGENTS.md\nregra do produto\nInstructions from: {casa_do_dono}/.claude/CLAUDE.md\nINSTRUÇÃO PESSOAL\n"
                       f"Instructions from: {casa_do_dono}/.config/kilo/AGENTS.md\noutra pessoal\nInstructions from: {produto_do_plugin[0]}/CLAUDE.md\nde novo do produto\n", "outro bloco sem seções"]
            r = rodar_o_plugin(caminho, [{"gancho": "experimental.chat.system.transform", "entrada": {"model": {}}, "saida": {"system": sistema}}])[1:]
            filtrado = r[0]["saida"]["system"]
            conferir(rotulo + "do prompt saem as instruções pessoais (~/.claude/CLAUDE.md, ~/.config/kilo/AGENTS.md); ficam as do produto, o cabeçalho e os outros blocos",
                     "regra do produto" in filtrado[0] and "de novo do produto" in filtrado[0] and "INSTRUÇÃO PESSOAL" not in filtrado[0] and "outra pessoal" not in filtrado[0]
                     and filtrado[0].startswith("cabeçalho\n") and filtrado[1] == "outro bloco sem seções", str(filtrado))
            r = rodar_o_plugin(caminho, [{"funcao": "tirar_instrucoes_pessoais", "argumentos": ["sem seção nenhuma", str(produto_do_plugin[0])]},
                                         {"funcao": "tirar_instrucoes_pessoais", "argumentos": ["Instructions from: https://exemplo.com/x.md\nremota\n", str(produto_do_plugin[0])]}])[1:]
            conferir(rotulo + "o filtro deixa o texto sem seções como está e tira as instruções vindas de endereço", r[0]["valor"] == "sem seção nenhuma" and "remota" not in r[1]["valor"])

            # a captura dos eventos reais
            capturados = raiz / f"capturados-{executavel}"
            passos = [agente("front"), antes(servidor("front", "ler"), {"caminho": "src/telas/inicio.js"}),
                      {"gancho": "chat.message", "entrada": {"sessionID": "s1", "agent": "front"}, "saida": {"message": {}, "parts": [{"type": "text", "text": "x"}]}}]
            rodar_o_plugin(caminho, passos)
            conferir(rotulo + "sem DELTA11_CAPTURAR_EVENTOS nada é guardado", not capturados.exists())
            rodar_o_plugin(caminho, passos, ambiente={"DELTA11_CAPTURAR_EVENTOS": str(capturados)})
            guardados = sorted(capturados.glob("*.json")) if capturados.is_dir() else []
            conferir(rotulo + "com a variável, cada gancho guarda o que o Kilo mandou, um arquivo por evento (tool.execute.before, chat.params, chat.message)",
                     len(guardados) == 3 and {a.name.split("-")[1] for a in guardados} == {"tool.execute.before", "chat.params", "chat.message"}
                     and any(json.loads(a.read_text(encoding="utf-8")).get("entrada", {}).get("tool") == servidor("front", "ler") for a in guardados), str([a.name for a in guardados]))
            r = rodar_o_plugin(caminho, [agente("front"), antes(servidor("front", "escrever"), {"caminho": ".delta-11/cofre/novo.txt", "conteudo": "x"})],
                               ambiente={"DELTA11_CAPTURAR_EVENTOS": str(capturados)})[1:]
            conferir(rotulo + "a captura não muda a decisão: o pedido barrado continua barrado", r[1]["ok"] is False)
            arquivo_no_lugar = raiz / "arquivo-no-lugar-da-pasta"
            arquivo_no_lugar.write_text("x", encoding="utf-8")
            r = rodar_o_plugin(caminho, [agente("front"), antes(servidor("front", "ler"), {"caminho": "src/telas/inicio.js"})], ambiente={"DELTA11_CAPTURAR_EVENTOS": str(arquivo_no_lugar / "dentro")})[1:]
            conferir(rotulo + "pasta de captura que não dá para criar não atrapalha o plugin", r[1]["ok"] is True, str(r[1]))
            shutil.rmtree(copia)

        # ---------- o que se gera para o Kilo: páginas e kilo.jsonc ----------
        PORTA_DO_KILO = carregar("porta_do_kilo_do_pulso", MOTOR / "ferramentas" / "porta_do_kilo.py")

        def chama_agentes(papel: str) -> bool:
            return bool(PORTA_DO_KILO._kimi().papeis_chamados(papel, ROTAS_DA_TABELA))

        ferramentas_do_servidor = {f["name"] for f in SERVIDOR.ferramentas_do_servidor(False, True)}
        paginas = {papel: regras_da_pagina((PORTA / "agents" / f"{papel}.md").read_text(encoding="utf-8")) for papel in papeis}
        conferir("há uma página do Kilo para cada papel de agentes.md, e só para eles", {a.stem for a in (PORTA / "agents").glob("*.md")} == set(papeis), str(papeis))
        conferir("o ATLAS é o agente principal; os outros só se chamam pelo `task` (subagent)", paginas["atlas"][0]["mode"] == "primary" and all(paginas[p][0]["mode"] == "subagent" for p in papeis if p != "atlas"))
        conferir("o `\"*\": deny` é a primeira regra de cada página (a última que casa vence: ele só derruba o que vem antes)", all(paginas[p][1][0] == ("*", "*", "deny") for p in papeis))
        todas = sorted({f"delta11-{p}_{f}" for p in papeis for f in ferramentas_do_servidor} | {"bash", "read", "edit", "write", "glob", "grep", "list", "webfetch", "websearch", "todowrite", "question",
                                                                                              "skill", "lsp", "apply_patch", "invalid", "github_create_issue", "list_mcp_resources", "read_mcp_resource",
                                                                                              "task", "cron_create", "cron_list", "cron_delete"})
        erradas = []
        for agente_da_tabela in AGENTES_DA_TABELA:
            papel = agente_da_tabela["nome"]
            visiveis = {f for f in todas if not ferramenta_escondida(f, paginas[papel][1])}
            esperadas = set(PORTA_DO_KILO.ferramentas_do_papel(agente_da_tabela, MONTADOR.USAM_A_TELA))
            esperadas |= {"task"} if chama_agentes(papel) else set()
            esperadas |= {PORTA_DO_KILO.AGENDAMENTOS_DO_KILO[a] for a in PORTA_DO_KILO.AGENDAMENTOS_DO_KILO if a in PORTA_DO_KILO._kimi().nomes_das_ferramentas(agente_da_tabela)}
            if visiveis != esperadas:
                erradas.append((papel, sorted(visiveis ^ esperadas)))
        conferir("de tudo que o Kilo mostraria ao modelo, cada papel vê só as ferramentas do servidor dele, o `task` de quem chama e o agendamento do ATLAS (as nativas e as de outros papéis somem)", not erradas, str(erradas[:2]))
        quem_chama = {r["quem"] for r in mapa["rotas"] if r["jeito"] not in ("mensagem", "pela resposta")}
        conferir("`task` só nas páginas de quem chama, e só para os papéis das rotas de rotas.md",
                 all((("task" in {r[0] for r in paginas[p][1]}) == (p in quem_chama)) for p in papeis)
                 and all({r[1] for r in paginas[p][1] if r[0] == "task" and r[2] == "allow"} == {c for r in mapa["rotas"] if r["quem"] == p and r["jeito"] not in ("mensagem", "pela resposta") for c in r["chama"]}
                         for p in papeis if p in quem_chama))
        conferir("nenhuma página tem `deny` explícito de ferramenta (só o catch-all e o `task`): o Kilo o copiaria para o agente chamado",
                 all(r[2] == "allow" or r[:2] == ("*", "*") or (r[0] == "task" and r[1] == "*") for p in papeis for r in paginas[p][1]))
        conferir("só o ATLAS agenda (cron_*)", all(({r[0] for r in paginas[p][1]} & {"cron_create", "cron_list", "cron_delete"} != set()) == (p == "atlas") for p in papeis))
        conferir("nenhuma página tem cor (o Kilo só aceita `#rrggbb` ou nome do tema), `{env:` ou `{file:`",
                 all("color" not in paginas[p][0] and "{env:" not in (PORTA / "agents" / f"{p}.md").read_text(encoding="utf-8") and "{file:" not in (PORTA / "agents" / f"{p}.md").read_text(encoding="utf-8") for p in papeis))
        conferir("o nome de toda ferramenta cabe nos 64 caracteres que os provedores aceitam", all(len(f"delta11-{p}_{f}") <= 64 for p in papeis for f in ferramentas_do_servidor))
        corpo_do_front = (PORTA / "agents" / "front.md").read_text(encoding="utf-8")
        corpo_do_atlas = (PORTA / "agents" / "atlas.md").read_text(encoding="utf-8")
        conferir("a página do Kilo diz as ferramentas do servidor, que o relógio é pedido, e não manda o SendMessage",
                 "## Neste programa (Kilo Code)" in corpo_do_front and "`delta11-front_<ferramenta>`" in corpo_do_front and "chame `relogio`" in corpo_do_front and "SendMessage" not in corpo_do_front.split("## Neste programa")[1].split("## Onde")[0])
        conferir("a página do ATLAS diz que o `Agent` é o `task`, que `background: true` é o `run_in_background`, e que o Kilo não tem TaskStop",
                 "ferramenta `task`" in corpo_do_atlas and "`background: true`" in corpo_do_atlas and "não tem `TaskStop`" in corpo_do_atlas)
        configuracao = json.loads((PORTA / "kilo.jsonc").read_text(encoding="utf-8").split("\n", 1)[1])
        conferir("o kilo.jsonc começa com o aviso do instalador, e o ATLAS é o agente padrão", (PORTA / "kilo.jsonc").read_text(encoding="utf-8").startswith("// delta-11 (arquivo do instalador")
                 and configuracao["default_agent"] == "atlas")
        servidores = configuracao["mcp"]
        conferir("o kilo.jsonc tem um servidor por papel, com o papel fixo na linha de comando (nunca o agente o escolhe) e sem carimbo",
                 set(servidores) == {f"delta11-{p}" for p in papeis} and all(servidores[f"delta11-{p}"]["command"][-2:] == ["--papel", p] and "--carimbo" not in servidores[f"delta11-{p}"]["command"]
                                                                          and servidores[f"delta11-{p}"]["type"] == "local" and servidores[f"delta11-{p}"]["enabled"] is True for p in papeis))
        conferir("o tempo das ferramentas passa do que o servidor deixa um comando rodar (600 s): sem isso o Kilo desiste aos 60 s",
                 all(servidores[s]["timeout"] > SERVIDOR.TEMPO_MAXIMO * 1000 for s in servidores))
        conferir("os agentes principais que o Kilo traz ficam sem nenhuma ferramenta, a conversa não é compartilhada e a profundidade das chamadas chega a 4 (ATLAS, CRONOS, Selador, leitor)",
                 all(configuracao["agent"][n] == {"permission": {"*": "deny"}} for n in ("code", "plan", "debug", "orchestrator", "ask")) and configuracao["share"] == "disabled"
                 and configuracao["subagent_depth"] >= 4)
        conferir("o `command` do servidor é o do Mac e do Linux (`python3`) para o instalador trocar, e o caminho do servidor é relativo à pasta do produto",
                 all(servidores[s]["command"][:4] == ["python3", "-I", "-B", ".claude/hooks/delta-11/servidor-mcp.py"] for s in servidores))
        gerados, _ = PORTA_DO_KILO.gerar(MONTADOR_NS, AGENTES_DA_TABELA, LUGARES_DA_TABELA, ROTAS_DA_TABELA)
        conferir("o que está em porta-de-entrada/kilo/ é o que o gerador gera hoje (nada à mão, nada de sobra)",
                 all((PORTA / caminho).is_file() and (PORTA / caminho).read_text(encoding="utf-8") == texto for caminho, texto in gerados.items())
                 and {a.relative_to(PORTA).as_posix() for a in (PORTA / "agents").glob("*.md")} == {c for c in gerados if c.startswith("agents/")})
        original = PORTA_DO_KILO.trecho_do_kilo
        PORTA_DO_KILO.trecho_do_kilo = lambda *argumentos: original(*argumentos) + "\n{env:SEGREDO}"
        try:
            PORTA_DO_KILO.pagina_do_kilo(MONTADOR_NS, AGENTES_DA_TABELA[0], LUGARES_DA_TABELA, ROTAS_DA_TABELA)
            recusou = False
        except ValueError as erro:
            recusou = "{env:" in str(erro)
        finally:
            PORTA_DO_KILO.trecho_do_kilo = original
        conferir("o gerador recusa uma página que traria `{env:` (o Kilo a trocaria ao ler)", recusou)

        # ---------- os atalhos ----------
        atalho = (PORTA / "delta11-kilo").read_text(encoding="utf-8")
        cmd = (PORTA / "delta11-kilo.cmd").read_bytes()
        minima = re.search(r'VERSAO_MINIMA="(\d+)\.(\d+)\.(\d+)"', atalho).groups()
        conferir("os atalhos ligam as duas variáveis do Kilo (instruções pessoais fora; chamadas em segundo plano), tiram o que desfaria a configuração e abrem o ATLAS",
                 "KILO_DISABLE_CLAUDE_CODE=true" in atalho and "KILO_EXPERIMENTAL_BACKGROUND_SUBAGENTS=true" in atalho and "unset KILO_PURE" in atalho and "exec kilo --agent atlas" in atalho
                 and b'set "KILO_DISABLE_CLAUDE_CODE=true"' in cmd and b'set "KILO_EXPERIMENTAL_BACKGROUND_SUBAGENTS=true"' in cmd and b'set "KILO_PURE="' in cmd and b"kilo --agent atlas %*" in cmd)
        conferir("o atalho do Windows é só ASCII, com CRLF, e a versão mínima é a mesma do atalho do Mac",
                 all(b < 128 for b in cmd) and cmd.count(b"\r\n") == cmd.count(b"\n") and all(f'VERSAO_MINIMA_{i + 1}={n}'.encode() in cmd for i, n in enumerate(minima)))
        if os.name != "nt":
            produto_do_atalho = raiz / "produto-do-atalho"
            for arquivo in (".delta-11/motor/VERSAO", ".kilo/kilo.jsonc", ".kilo/plugins/delta11-trava.js", ".claude/hooks/delta-11/trava.py", ".claude/hooks/delta-11/servidor-mcp.py"):
                (produto_do_atalho / arquivo).parent.mkdir(parents=True, exist_ok=True)
                (produto_do_atalho / arquivo).write_text("{}\n", encoding="utf-8")
            shutil.copy2(PORTA / "delta11-kilo", produto_do_atalho / "delta11-kilo")
            (produto_do_atalho / "delta11-kilo").chmod(0o755)
            de_mentira = raiz / "kilo-de-mentira"
            de_mentira.mkdir()
            registro = raiz / "o-que-o-kilo-viu.txt"

            def kilo_falso(versao: str) -> None:
                (de_mentira / "kilo").write_text(f'#!/bin/sh\nif [ "$1" = "--version" ]; then echo "{versao}"; exit 0; fi\n'
                                                 f'{{ echo "CLAUDE=$KILO_DISABLE_CLAUDE_CODE"; echo "SEGUNDO_PLANO=$KILO_EXPERIMENTAL_BACKGROUND_SUBAGENTS"; echo "PURE=$KILO_PURE"; echo "CONFIG=$KILO_CONFIG_CONTENT";'
                                                 f' echo "PASTA=$(pwd -P)"; echo "ARGS=$*"; }} > "{registro}"\n', encoding="utf-8")
                (de_mentira / "kilo").chmod(0o755)

            def abrir(caminho_dos_programas: str, ambiente: dict | None = None) -> subprocess.CompletedProcess:
                return subprocess.run(["/bin/sh", str(produto_do_atalho / "delta11-kilo"), "--continue"], capture_output=True, text=True, encoding="utf-8", cwd=raiz,
                                      env={"PATH": caminho_dos_programas, "HOME": str(raiz), **(ambiente or {})})

            kilo_falso(".".join(minima))
            feito = abrir(f"{de_mentira}:/usr/bin:/bin", {"KILO_PURE": "1", "KILO_CONFIG_CONTENT": "{}"})
            visto = dict(l.split("=", 1) for l in registro.read_text(encoding="utf-8").splitlines()) if registro.is_file() else {}
            conferir("o atalho com a versão mínima abre o Kilo na pasta do produto, como ATLAS, com as duas variáveis ligadas e o que desfaria a configuração tirado",
                     feito.returncode == 0 and visto.get("CLAUDE") == "true" and visto.get("SEGUNDO_PLANO") == "true" and visto.get("PURE") == "" and visto.get("CONFIG") == ""
                     and visto.get("ARGS") == "--agent atlas --continue" and Path(visto.get("PASTA", "")).resolve() == produto_do_atalho.resolve(), f"{feito.stderr} {visto}")
            kilo_falso("7.8.26")
            feito = abrir(f"{de_mentira}:/usr/bin:/bin")
            conferir("a versão um ponto abaixo da mínima: o atalho recusa e diz como atualizar", feito.returncode == 1 and "antigo demais" in feito.stderr and "kilo upgrade" in feito.stderr, feito.stderr)
            kilo_falso("8.0.0")
            conferir("uma versão maior (8.0.0) passa", abrir(f"{de_mentira}:/usr/bin:/bin").returncode == 0)
            (de_mentira / "kilo").unlink()
            feito = abrir("/usr/bin:/bin")
            conferir("sem o Kilo instalado: o atalho recusa e diz", feito.returncode == 1 and "não está instalado" in feito.stderr, feito.stderr)
            kilo_falso(".".join(minima))
            for falta in (".kilo/plugins/delta11-trava.js", ".kilo/kilo.jsonc", ".claude/hooks/delta-11/trava.py", ".claude/hooks/delta-11/servidor-mcp.py"):
                (produto_do_atalho / falta).rename(produto_do_atalho / (falta + ".guardado"))
                feito = abrir(f"{de_mentira}:/usr/bin:/bin")
                conferir(f"sem {falta}: o atalho recusa (o Kilo abriria sem trava)", feito.returncode == 1 and f"Falta {falta}" in feito.stderr, feito.stderr)
                (produto_do_atalho / (falta + ".guardado")).rename(produto_do_atalho / falta)
            (produto_do_atalho / ".delta-11/motor/VERSAO").unlink()
            feito = abrir(f"{de_mentira}:/usr/bin:/bin")
            conferir("o atalho fora de um produto do Delta-11 recusa", feito.returncode == 1 and "pasta de um produto" in feito.stderr, feito.stderr)

        # ---------- a IA de cada papel (--ia): fornecedor/modelo nas páginas do Kilo ----------
        perfis = json.loads((MOTOR / "agentes" / "perfis-de-ia.json").read_text(encoding="utf-8"))
        for antigo, novo_nome in perfis.pop("_apelidos", {}).items():  # os nomes antigos (deepseek, minimax, kimi, glm) são apelidos dos de agora
            if not antigo.startswith("_"):
                perfis[antigo] = perfis[novo_nome]
        conferir("os perfis de fornecedor dizem o fornecedor no Kilo (o nome que o catálogo do Kilo usa), e o claude e o gateway não dizem",
                 {n: perfis[n].get("fornecedor_no_kilo") for n in ("deepseek", "minimax", "kimi", "glm")} == {"deepseek": "deepseek", "minimax": "minimax", "kimi": "moonshotai", "glm": "zai"}
                 and not any("fornecedor_no_kilo" in perfis[n] for n in ("claude", "gateway")))
        for perfil, nivel, esperado in (("minimax", "opus", "minimax/MiniMax-M3.1-Flash"), ("minimax", "sonnet", "minimax/MiniMax-M3.1-Flash"), ("deepseek", "opus", "deepseek/deepseek-v4-pro"),
                                        ("deepseek", "sonnet", "deepseek/deepseek-flash"), ("deepseek", "haiku", "deepseek/deepseek-flash"), ("kimi", "opus", "moonshotai/kimi-k3"),
                                        ("kimi", "haiku", "moonshotai/kimi-k2.7-code"), ("glm", "opus", "zai/glm-5.3"), ("glm", "haiku", "zai/glm-5.3-flash"),
                                        ("claude", "opus", ""), ("gateway", "opus", ""), ("minimax", "nivel-que-nao-existe", ""), ("perfil-que-nao-existe", "opus", "")):
            obtido = PORTA_DO_KILO.modelo_no_kilo(perfis, perfil, nivel)
            conferir(f"o modelo no Kilo: {perfil} / {nivel} = {esperado or '(nenhum)'}", obtido == esperado, obtido)
        ia_do_pulso = raiz / "paginas-com-ia"
        shutil.copytree(PORTA / "agents", ia_do_pulso)
        originais = {a.name: a.read_text(encoding="utf-8") for a in ia_do_pulso.glob("*.md")}
        com_modelo = PORTA_DO_KILO.aplicar_a_ia(ia_do_pulso, MOTOR / "agentes", "deepseek", perfis)
        paginas_da_ia = {a.name: a.read_text(encoding="utf-8") for a in ia_do_pulso.glob("*.md")}
        niveis = {a["nome"]: PORTA_DO_KILO.nivel_do_papel(MOTOR / "agentes", a["nome"]) for a in AGENTES_DA_TABELA}
        conferir("com a IA deepseek, cada um dos 16 papéis ganha uma só linha `model:`, logo depois de `mode:`, pelo nível dele (forte: deepseek-v4-pro; médio: deepseek-flash)",
                 len(com_modelo) == 16 and all(texto.count("\nmodel: ") == 1 and f"\nmode: {'primary' if n == 'atlas.md' else 'subagent'}\nmodel: " in texto for n, texto in paginas_da_ia.items())
                 and all(f"\nmodel: {PORTA_DO_KILO.modelo_no_kilo(perfis, 'deepseek', niveis[n.removesuffix('.md')])}\n" in paginas_da_ia[n] for n in paginas_da_ia)
                 and {niveis[n] for n in niveis} <= {"opus", "sonnet", "haiku"} and "model: deepseek/deepseek-v4-pro\n" in paginas_da_ia["atlas.md"], str(niveis))
        conferir("a página com modelo é a mesma de antes mais essa linha (permissões, corpo e o resto não mudam), e ainda se lê como página do Kilo",
                 all("\n".join(l for l in paginas_da_ia[n].split("\n") if not l.startswith("model: ")) == originais[n] for n in originais)
                 and all(regras_da_pagina(paginas_da_ia[n])[1] == regras_da_pagina(originais[n])[1] for n in originais)
                 and regras_da_pagina(paginas_da_ia["atlas.md"])[0].get("model") == "deepseek/deepseek-v4-pro")
        PORTA_DO_KILO.aplicar_a_ia(ia_do_pulso, MOTOR / "agentes", "deepseek", perfis)
        conferir("aplicar a mesma IA de novo não muda nada (nem acumula `model:`)", {a.name: a.read_text(encoding="utf-8") for a in ia_do_pulso.glob("*.md")} == paginas_da_ia)
        PORTA_DO_KILO.aplicar_a_ia(ia_do_pulso, MOTOR / "agentes", "minimax", perfis)
        conferir("trocar para minimax troca o modelo de todos os papéis", all("\nmodel: minimax/MiniMax-M3.1-Flash\n" in a.read_text(encoding="utf-8") and a.read_text(encoding="utf-8").count("\nmodel: ") == 1
                                                                          for a in ia_do_pulso.glob("*.md")))
        sem_modelo = PORTA_DO_KILO.aplicar_a_ia(ia_do_pulso, MOTOR / "agentes", "claude", perfis)
        conferir("voltar ao claude (ou ir ao gateway, que não tem fornecedor no Kilo) tira o `model:` e devolve as páginas como o motor as gera",
                 sem_modelo == [] and {a.name: a.read_text(encoding="utf-8") for a in ia_do_pulso.glob("*.md")} == originais)
        (ia_do_pulso / "agente-do-dono.md").write_text("---\ndescription: o meu\nmode: subagent\nmodel: do-dono/modelo\n---\nMARCA-DO-DONO\n", encoding="utf-8")
        (ia_do_pulso / "papel-que-nao-existe.md").write_text(f"---\ndescription: x\nmode: subagent\n---\n{PORTA_DO_KILO.MARCA_DA_PAGINA}\n", encoding="utf-8")
        a_do_dono = {n: (ia_do_pulso / n).read_text(encoding="utf-8") for n in ("agente-do-dono.md", "papel-que-nao-existe.md")}
        PORTA_DO_KILO.aplicar_a_ia(ia_do_pulso, MOTOR / "agentes", "deepseek", perfis)
        PORTA_DO_KILO.aplicar_a_ia(ia_do_pulso, MOTOR / "agentes", "claude", perfis)
        conferir("a troca de IA não toca num agente do dono que está na pasta (nem no `model:` dele), nem numa página de um papel que o motor não tem",
                 {n: (ia_do_pulso / n).read_text(encoding="utf-8") for n in a_do_dono} == a_do_dono)
        conferir("o motor gera as páginas sem `model:` (o modelo é da IA do produto, escolhida na instalação)", not any("\nmodel:" in t_ for t_ in originais.values()))
        conferir("o `task` do Kilo não pode escolher outro modelo (o tradutor o barra), então o `--ia` não se desfaz no meio da conversa",
                 TRADUTOR.traduzir(evento("task", {"prompt": "p", "subagent_type": "back", "model": "outro/modelo"}, agente="atlas"))["papel"] == "")

        # ---------- o servidor: a chave de uma IA não chega ao terminal do agente ----------
        ambiente_cheio = {"PATH": "/usr/bin", "MINIMAX_API_KEY": "SEGREDO-DA-IA", "ANTHROPIC_API_KEY": "outro-segredo", "KILO_API_KEY": "mais-um", "DEEPSEEK_API_KEY": "d", "MOONSHOT_API_KEY": "m",
                          "ZHIPU_API_KEY": "z", "OPENAI_API_KEY": "o", "OPENROUTER_API_KEY": "r", "STRIPE_API_KEY": "do-produto", "NODE_ENV": "test"}
        limpo = SERVIDOR.sem_chaves_de_ia(dict(ambiente_cheio))
        conferir("as chaves das IAs somem do ambiente do comando, e o resto (inclusive a chave do próprio produto) fica",
                 all(v not in limpo for v in ("MINIMAX_API_KEY", "ANTHROPIC_API_KEY", "KILO_API_KEY", "DEEPSEEK_API_KEY", "MOONSHOT_API_KEY", "ZHIPU_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY"))
                 and limpo["STRIPE_API_KEY"] == "do-produto" and limpo["NODE_ENV"] == "test" and limpo["PATH"] == "/usr/bin")
        if SISTEMAS.qual() == "mac":
            os.environ["MINIMAX_API_KEY"] = "SEGREDO-DA-IA"
            cliente = SERVIDOR_DO_PULSO.Cliente(p, "--papel", "front")
            try:
                cliente.pedir("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "pulso", "version": "0"}})
                deu_erro, saida = cliente.chamar("terminal", {"comando": "env"})
                conferir("o terminal do FRONT, pelo servidor dele, roda dentro da caixa e não vê a chave da IA que estava no ambiente do Kilo", not deu_erro and "PATH=" in saida and "SEGREDO-DA-IA" not in saida, saida[:200])
                deu_erro, saida = cliente.chamar("terminal", {"comando": "echo gravado > .delta-11/novo.txt"})
                conferir("e a caixa do papel o impede de gravar em .delta-11/", deu_erro and not (p / ".delta-11" / "novo.txt").exists(), saida)
            finally:
                cliente.encerrar()
                del os.environ["MINIMAX_API_KEY"]
        else:
            print("  pulado — o terminal do servidor só roda no Mac (a caixa de lá ainda não existe): a prova do ambiente fica no teste da função acima")

        # ---------- as listas do mapa e o git ----------
        conferir("o mapa da trava: o terminal não grava os atalhos do Kilo e não lê o login nem a configuração pessoal do Kilo",
                 {"delta11-kilo", "delta11-kilo.cmd", ".kilo"} <= set(mapa["lugares_que_o_terminal_nao_grava"])
                 and {"~/.local/share/kilo", "~/.config/kilo", "~/.kilocode", "~/.kilo"} <= set(mapa["lugares_que_o_terminal_nao_le"]))
        # ---------- o git guarda o atalho do Windows ----------
        regras_do_git = (MOTOR.parent.parent / ".gitattributes").read_text(encoding="utf-8") if (MOTOR.parent.parent / ".gitattributes").is_file() else ""
        conferir("o git guarda o atalho do Windows do Kilo como está (CRLF)", "v7/03-motor/porta-de-entrada/kilo/delta11-kilo.cmd -text" in regras_do_git or not regras_do_git)

    if falhas:
        print(f"\nBLOQUEADO — {len(falhas)} caso(s) com o resultado errado.")
        return 1
    print("\nOK — a porta do Kilo Code se comporta como o plano diz.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
