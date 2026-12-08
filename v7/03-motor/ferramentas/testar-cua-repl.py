#!/usr/bin/env python3
"""Pulso do cua_repl: pedidos reais à trava em processos separados, sem tocar a tela.

Uso: python3 -B ferramentas/testar-cua-repl.py
O diretório temporário tem a cópia dos ganchos e do mapa. Nenhuma sessão real é usada.
"""
from __future__ import annotations

from datetime import datetime, timedelta
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid

MOTOR = Path(__file__).resolve().parent.parent


def main() -> int:
    erros = []
    total = 0
    with tempfile.TemporaryDirectory(prefix="delta11-cua-") as tmp:
        raiz = Path(tmp).resolve()
        ganchos = raiz / ".claude/hooks/delta-11"
        shutil.copytree(MOTOR / "ganchos", ganchos, ignore=shutil.ignore_patterns("vivos", "__pycache__"))
        shutil.copytree(MOTOR / "sistemas", ganchos / "sistemas", ignore=shutil.ignore_patterns("__pycache__"))  # como o instalador: a trava acha a gaveta do Windows aqui
        mapa = json.loads((MOTOR / "agentes/lugares.json").read_text(encoding="utf-8"))
        mapa["ferramentas_de_fora"]["servidores"]["cua_repl"] = ["atlas"]
        (ganchos / "lugares.json").write_text(json.dumps(mapa))
        estado = raiz / ".delta-11/estado"
        estado.mkdir(parents=True)
        selo = estado / "camada-1.md"
        janela = raiz / ".delta-11/tela-liberada.md"

        def selar():
            selo.write_text("Selada.\n", encoding="utf-8")
            janela.unlink(missing_ok=True)

        def abrir():
            selo.unlink(missing_ok=True)
            janela.unlink(missing_ok=True)

        def hora(delta):
            selar()
            janela.write_text("Até: " + (datetime.now() + timedelta(minutes=delta)).strftime("%Y-%m-%d %H:%M") + "\n", encoding="utf-8")  # o "Até" com acento, como o ATLAS grava

        def pedir(code=None, *, dados=None, nome="js", papel="atlas", sessao="sessao-a", agente="", ferramenta=None,
                  resposta_tool=None, sem_post=False):
            pedido = {"papel": papel, "sessao": sessao, "agente_id": agente, "pasta": str(raiz), "arquivos": [],
                      "ferramenta": ferramenta or "mcp__cua_repl__" + nome,
                      "dados": dados if dados is not None else ({"code": code} if code is not None else {}), "tool_use_id": str(uuid.uuid4())}
            if ferramenta == "Write":
                pedido["arquivos"] = [pedido["dados"]["file_path"]]
            pedido["evento"] = "antes"
            resposta = resposta_tool if resposta_tool is not None else {"isError": False, "content": [{"type": "text", "text": "Concluído."}]}
            # Um processo por chamada prova que a memória vem da área protegida, não de variável global de teste.
            codigo = ("import json,sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); import trava\n"
                      "p=json.loads(sys.argv[2]); r=Path(sys.argv[3]); recusa=trava.conferir(p,r)\n"
                      "if recusa is None and sys.argv[4]=='post' and p['ferramenta'].startswith('mcp__cua_repl__'):\n"
                      " import cua_repl; p['evento']='depois'; p['tool_response']=json.loads(sys.argv[5])\n"
                      " if hasattr(cua_repl,'registrar_resultado'): cua_repl.registrar_resultado(p,r,Path(sys.argv[1]))\n"
                      "print(json.dumps(recusa))")
            feito = subprocess.run([sys.executable, "-I", "-B", "-c", codigo, str(ganchos), json.dumps(pedido), str(raiz),
                                    "sem-post" if sem_post else "post", json.dumps(resposta)],
                                   text=True, capture_output=True)
            if feito.returncode:
                raise RuntimeError(feito.stderr)
            return json.loads(feito.stdout)

        def caso(descricao, esperado, *args, **kwargs):
            nonlocal total
            total += 1
            resposta = pedir(*args, **kwargs)
            certo = (resposta is None) == esperado
            print(f"  {'ok' if certo else 'ERRADO'} — {descricao}" + (f" ({resposta})" if not certo else ""))
            if not certo:
                erros.append(descricao)

        selar()
        caso("regressão: ATLAS observa após Camada 1 selada", True, "await cua.getState();")
        for code in ("await cua.listApps();", "await cua.listBrowsers();", "await cua.listTabs({browser: 'chrome'});",
                     "await cua.rewriteDocumentation();"):
            caso("inventário/documentação é observação: " + code, True, code)
        caso("getApp pode lançar app e exige hora", False, 'let app = await cua.getApp("Safari");')
        for papel in ("front", "cronos", "revisor", "scout"):
            caso("só ATLAS usa cua_repl: " + papel, False, "await cua.getState();", papel=papel)
        caso("resumo sem código é seguro", True, dados={"completion_summary": "Conferiu a página aberta"})
        caso("reset é seguro", True, nome="js_reset")
        caso("nome desconhecido não vira leitura", False, nome="anything")
        caso("code ausente sem resumo é recusado", False, dados={"title": "Verificando"})
        caso("resumo não encobre código", False, dados={"completion_summary": "Conferiu", "code": "process.exit();"})
        caso("campo de identidade autoalegado é recusado", False, dados={"code": "await cua.getState();", "sessao": "sessao-a"})
        caso("sem sessão confiável recusa", False, "await cua.getState();", sessao="")
        abrir()
        caso("getApp literal seguro cria referência no Dia 1", True, 'let app = await cua.getApp("Safari");')
        caso("referência persiste entre processos", True, "await app.click(42); await app.getAXState();")
        caso("objeto de click não pode trocar alvo", False, "await app.click({windowId:42, app:'Terminal'});")
        caso("drag sem coordenadas documentadas recusa", False, "await app.drag(1,2);")
        for codigo in ("await app.click([20,30]);", "await app.drag([20,30],[40,50]);",
                       "await app.scroll(42,'down');", "await app.scroll([20,30],'u',2);",
                       "await app.setValue(42,'texto');", "await app.selectText(42,'texto');",
                       "await app.performSecondaryAction(42,'AXShowMenu');", "await app.typeText('texto',42);"):
            caso("argumentos reais de App: " + codigo, True, codigo)
        for codigo in ("await app.click([20]);", "await app.click([20,30,40]);", "await app.click([20,true]);",
                       "await app.click(42,{key:'super'});", "await app.click(-1);", "await app.drag([20,30],42);",
                       "await app.scroll(42,'unknown');", "await app.scroll(42,'down',0);",
                       "await app.scroll(42,'down',{windowId:1});", "await app.setValue(null,'texto');",
                       "await app.setValue(42,{value:'texto'});", "await app.selectText(42,'texto',{prefix:'x'});",
                       "await app.performSecondaryAction({windowId:1},'AXShowMenu');",
                       "await app.typeText(42,'texto');", "await app.paste('texto',{app:'Terminal'});"):
            caso("argumentos/opções não permitidos de App: " + codigo, False, codigo)
        caso("imagem CUA pode ser emitida", True, "await nodeRepl.emitImage(await app.getScreenshot());")
        caso("resultado CUA pode ser escrito", True, "let estado = await app.getAXState(); nodeRepl.write(estado);")
        caso("texto não é interpretado como código", True, "nodeRepl.write('eval require process Terminal app.click(42)');")
        caso("comentário não é interpretado como ação", True, "/* await app.click(42); eval(x); */ await cua.getState(); // process.exit()")
        caso("literal contém aspas e comentário", True, 'nodeRepl.write("\\\"; process.exit(); //");')
        caso("conteúdo digitado não é JavaScript do interpretador", True, "await app.typeText('const process = require(\"x\");');")
        caso("tecla local simples continua permitida", True, "await app.pressKey('ENTER');")
        for tecla in ("CMD+L", "super+l", "Control+Shift+I", "META+ALT+J", "F12", "super+space", {"key": "F12"}):
            caso("atalho global/devtools é recusado: " + str(tecla), False, "await app.pressKey(" + json.dumps(tecla) + ");")
        for url in ("javascript:alert(1)", " file:///etc/passwd", "data:text/html,x", "vscode://file/a", "chrome://extensions"):
            caso("endereço executável/local não entra pela digitação: " + url, False, "await app.typeText(" + json.dumps(url) + ");")
        selar()
        for metodo in ("getAXState", "getScreenshot", "getAXStateAndScreenshot"):
            caso("observa referência anterior após selo: " + metodo, True, f"await app.{metodo}();")
        caso("leitura e ação juntas exigem hora", False, "await app.getAXState(); await app.click(42);")
        caso("comentários não escondem ação", False, "await app./* comentário */click(42);")
        hora(-5)
        caso("hora expirada não permite agir", False, "await app.click(42);")
        hora(30)
        caso("hora válida permite agir", True, "await app.click(42);")
        caso("hora válida permite selecionar novo app", True, 'let calculadora = await cua.getApp("Calculator");')
        abrir()
        for alvo in ("Terminal", "iTerm2", "com.apple.Terminal", "/System/Applications/Utilities/Terminal.app", "Warp",
                     "Visual Studio Code", "com.microsoft.VSCode", "/Applications/Visual Studio Code.app", "Code", "Cursor", "Orca",
                     "com.orca.app", "TextEdit", "com.apple.TextEdit", "Script Editor", "MeuEditor", "safari", "Safari.app"):
            caso("app proibido ou identidade não comprovada: " + alvo, False, "let proibido = await cua.getApp(" + json.dumps(alvo) + ");")
        caso("escape Unicode não oculta Terminal", False, r'let proibido = await cua.getApp("\u0054erminal");')
        caso("windowId não comprova identidade", False, "let desconhecido = await cua.getApp({windowId: 42});")
        caso("referência de outra sessão é recusada", False, "await app.click(42);", sessao="sessao-b")
        caso("referência de outro agente é recusada", False, "await app.click(42);", agente="atlas-filho")
        caso("referência inventada é recusada", False, "await browser.click(42);")
        for code in ("eval('x');", "await import('fs');", "require('fs');", "process.exit();", "await app['click'](42);",
                     'await app[`click`](42);', "await app.getAXState.constructor('return process')();", "app = cua;",
                     "app.click = cua.getState;", "Object.setPrototypeOf(app, cua);", "for (;;) { await app.click(42); }",
                     "await app.click(42) || process.exit();", "if (true) await app.click(42);", "await app.click(...[42]);",
                     "let x = {get y(){return process;}};", "let x = {__proto__: cua};", "let x = {constructor: cua};",
                     "const cua = app;", "const nodeRepl = app;", "let nome='Safari'; let novo=await cua.getApp(nome);",
                     "let app = await cua.getApp('Calculator');", "await nodeRepl.emitImage('/etc/passwd');",
                     "await nodeRepl.emitImage({path:'/etc/passwd'});", "await nodeRepl.emitImage({bytes:[1,2]});",
                     "await app.unknown();", "await app.getAXState(); process.exit();", "await app.click(42)\nprocess.exit();",
                     "await cua.getState()\n[process.exit()]", "await cua.getState(); /process/.test('x');",
                     "await cua.getState(); \\u0065val('x');", "let x=await app.getAXState(); x.constructor();"):
            caso("JavaScript fora do subconjunto: " + code[:90], False, code)
        caso("recusa de bloco inteiro não cria binding", False, 'let parcial = await cua.getApp("Safari"); process.exit();')
        caso("binding de bloco recusado não existe", False, "await parcial.click(42);")
        caso("Pre permite declaração, Post registra falha", True, 'let falhou = await cua.getApp("Safari");',
             resposta_tool={"isError": True, "content": [{"type": "text", "text": "Identifier already declared"}]})
        caso("falha não promove binding preexistente", False, "await falhou.click(42);")
        caso("nome de chamada falhada permanece reservado", False, 'let falhou = await cua.getApp("Calculator");')
        caso("resposta desconhecida não comprova execução", True, 'let incerto = await cua.getApp("Safari");', resposta_tool={"anything": True})
        caso("resposta desconhecida não promove binding", False, "await incerto.click(42);")
        caso("falta de Post não promove binding", True, 'let sempost = await cua.getApp("Safari");', sem_post=True)
        caso("binding só previsto pelo Pre é recusado", False, "await sempost.click(42);")
        caso("inventário continua mesmo com binding pendente", True, "await cua.getState();")
        caso("reset com erro mantém referências revogadas", True, nome="js_reset", resposta_tool={"isError": True, "content": []})
        caso("app antigo é recusado após reset falhado", False, "await app.click(42);")
        caso("inventário continua após reset falhado", True, "await cua.getState();")
        caso("reset falhado não permite recriar nome antigo", False, 'let app = await cua.getApp("Safari");')
        caso("reset com Post confirmado recupera estado", True, nome="js_reset")
        caso("app é selecionado depois do reset", True, 'let app = await cua.getApp("Safari");')
        caso("browser explícito seguro", True, 'let browser = await cua.getBrowser({id: "chrome"});')
        caso("browser documentação observa", True, "await browser.documentation();")
        caso("browser desconhecido recusa", False, 'let outro = await cua.getBrowser({id: "orca"});')
        caso("browser escolhido por URL sem identidade recusa", False, 'let outro = await cua.getBrowser({url: "https://example.com"});')
        caso("MCP apps podem incluir editor", False, 'let outro = await cua.getBrowser({id: "mcpapps"});')
        caso("aba por ID com browser explícito", True, 'let tab = await cua.getTab("42", {browser: "chrome"});')
        caso("aba por URL com browser explícito", True, 'let tab2 = await cua.getTab({url: "https://example.com"}, {browser: "chrome"});')
        caso("aba sem browser não comprova alvo", False, 'let outro = await cua.getTab("42");')
        caso("aba por menção desconhecida recusa", False, 'let outro = await cua.getTab({mention:"plugin://unknown"});')
        caso("aba nova em browser seguro", True, 'let nova = await cua.createBrowserTab("chrome", "https://example.com", {sessionName:"Teste"});')
        for codigo in ("await tab.click([20,30]);", "await tab.scroll(42,'down',1);", "await tab.setValue(42,'texto');",
                       "await tab.selectText(42,'texto');", "await tab.typeText(42,'texto');", "await tab.typeText(null,'texto');",
                       "await tab.paste(42,'texto');", "await tab.paste(null,'texto');", "await tab.pressKey(42,'ENTER');",
                       "await tab.pressKey(null,'TAB');"):
            caso("argumentos reais de Tab: " + codigo, True, codigo)
        for codigo in ("await tab.typeText('texto');", "await tab.paste('texto');", "await tab.pressKey('ENTER');",
                       "await tab.typeText('texto',42);", "await tab.typeText({windowId:1},'texto');",
                       "await tab.pressKey(null,'F12');", "await tab.pressKey(null,'super+l');",
                       "await tab.typeText(null,'javascript:alert(1)');", "await tab.paste(null,'file:///a');",
                       "await tab.paste(42,'texto',{key:'super'});", "await tab.typeCharacters('texto');"):
            caso("argumentos/opções não permitidos de Tab: " + codigo, False, codigo)
        for url in ("javascript:alert(1)", "file:///etc/passwd", "chrome://extensions", "data:text/html,<script>"):
            caso("URL ativa ou local recusa: " + url, False, "await tab.goto(" + json.dumps(url) + ");")
        caso("DOM/evaluate sem prova recusa", False, 'await tab.playwright.evaluate("process.exit()");')
        selar()
        caso("aba permite observar sem hora", True, "await tab.getAXState();")
        caso("aba nova exige hora", False, 'let bloqueada = await cua.createBrowserTab("chrome", "https://example.com");')
        caso("navegar exige hora", False, 'await tab.goto("https://example.com");')
        caso("reset limpa esta sessão", True, nome="js_reset")
        caso("binding deixou de existir após reset", False, "await app.getAXState();")
        abrir()
        caso("reset permite recriar nome", True, 'let app = await cua.getApp("Safari");')
        caso("outra sessão tem referência própria", True, 'let app = await cua.getApp("Calculator");', sessao="sessao-b")
        caso("reset de outra sessão não apaga esta", True, nome="js_reset", sessao="sessao-b")
        caso("referência desta sessão continua", True, "await app.getAXState();")
        for papel in ("atlas", "front", "cronos"):
            caso("estado protegido contra escrita: " + papel, False, papel=papel, ferramenta="Write",
                 dados={"file_path": str(ganchos / "vivos/cua-repl/fraude.json"), "content": "{}"})

    print(f"PULSO CUA_REPL {'FALHOU' if erros else 'OK'} — {total - len(erros)}/{total} casos.")
    return 1 if erros else 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main())
