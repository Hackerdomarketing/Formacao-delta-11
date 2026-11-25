#!/usr/bin/env python3
"""Instala o motor do Delta-11 v7 numa pasta de produto, ou atualiza uma pasta que já tem o v7.

Uso: python3 instalar.py <pasta-do-produto>               (produto novo, ou produto que já existe sem o v7)
     python3 instalar.py --atualizar <pasta-do-produto>   (troca agentes, travas, esteira, modelos e configuração; mantém o modelo de IA que o projeto escolheu para cada agente)
     python3 instalar.py --passar-do-v6 <pasta> [--ensaio] [--criar-git] [--guardar-copias]   (projeto que já tem o Delta-11 antigo (v6): passa para o v7
                          sem perder nada e com volta atrás; --ensaio só mostra o que faria, sem mudar nada; detalhes em passagem_do_v6.py)
     --motor <programa>   o programa de agentes que roda o produto: claude-code (o padrão; na atualização, o que a pasta já tem).
                          Fica gravado em .delta-11/motor/VERSAO e no fim do comando de cada gancho: o motor nunca o adivinha.
     --portas <lista>     as portas por onde programas de agentes entram no produto, separadas por vírgula (`claude-code`, `codex`, `kimi`, `kilo` e `minimax`, as cinco por padrão;
                          na atualização, as que a pasta já tem; para acrescentar uma: --atualizar --portas claude-code,codex,kimi,kilo,minimax). Ficam em
                          .delta-11/motor/VERSAO (campo portas). A do Codex escreve `.codex/` (fora do git) e grava a impressão digital do produto;
                          pede o Codex 0.170.0 ou mais (recusa um mais velho só quando a porta foi pedida aqui). A do Kimi Code põe `.kimi-code/`,
                          os atalhos `delta11-kimi` e a casa ~/.delta-11/kimi. A do Kilo Code põe `.kilo/` (páginas, kilo.jsonc e o plugin da trava)
                          e os atalhos `delta11-kilo`; pede o Kilo 7.8.27 ou mais (como o Codex: recusa um mais velho só quando a porta foi pedida aqui).
                          A do MiniMax (`minimax`) é o Codex com o MiniMax como cérebro, sem o Claude Code e sem o Kilo: põe os atalhos `delta11-minimax` e a casa
                          ~/.delta-11/codex-minimax (o CODEX_HOME do atalho: o config.toml com o fornecedor MiniMax e o caminho do ajudante que tira a chave; a chave
                          nunca vai para lá). Precisa da porta do Codex: pedida sem ela, o instalador acrescenta a do Codex, com aviso; pede o Codex 0.170.0 ou mais
                          (recusa um mais velho quando a porta foi pedida aqui). Quem paga o MiniMax é o campo `ia` da VERSAO (minimax-assinatura ou minimax-api).
     --automacao          o modo de automação: grava `automacao: sim` na VERSAO e instala o fluxo da esteira do repositório (.github/workflows/esteira.yml).
                          Só nele a caixa do produto aceita uma pasta instalada em outro sistema (a automação do repositório roda, num Linux sem `sandbox-exec`,
                          um produto instalado no Mac). Sem ele, a divergência de sistema recusa. Na atualização, a pasta mantém o modo que já tem.
     --sem-automacao      (só com --atualizar) desliga o modo de automação de uma pasta que o tinha: tira `automacao: sim` da VERSAO. O fluxo
                          .github/workflows/esteira.yml, que já está no git do produto, fica; apague-o se não o quer mais.
     --ia <perfil>        a IA (o "cérebro") do produto, pela assinatura ou pela chave da API (agentes/perfis-de-ia.json): claude (o padrão: o login
                          do próprio Claude Code, que aceita a assinatura ou a conta do Console), minimax-assinatura ou minimax-api, kimi-assinatura
                          ou kimi-api, glm-assinatura, deepseek-api ou gateway (os nomes antigos minimax, kimi, glm e deepseek continuam valendo).
                          A chave fica em ~/.delta-11/chaves-das-ias.env, fora dos produtos (chave-do-cofre.py --guardar <NOME>).
                          Escreve a IA em .claude/settings.local.json (fora do git; a chave vem na hora do arquivo de chaves do Delta-11, fora do produto) e o
                          perfil em .delta-11/motor/VERSAO (campo ia). Na atualização, sem --ia, a pasta mantém a IA que já tem.
                          O gateway pede também --endereco, --modelo-forte, --modelo-medio e --modelo-leve (e, se quiser, --entrada-do-cofre).
                          Para trocar a IA de um produto já instalado, sem atualizar o motor: ferramentas/trocar-ia.py.

Nunca toca na fonte da v6.4.1, na fonte do v7, nem numa subpasta de outro repositório. Junta a configuração que a
pasta já tiver (guardando uma cópia), em vez de mantê-la sem a trava. Só instala agentes, trava e esteira que passaram
na conferência e no pulso. A esteira é do motor: vai para a raiz do produto no commit da instalação; os comandos do
produto (esteira-comandos.txt, do BACK) nunca são trocados.
"""
from __future__ import annotations

import datetime
import fnmatch
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import unicodedata
import uuid
from pathlib import Path

MOTOR = Path(__file__).resolve().parent.parent
V7 = MOTOR.parent
REGRAS = V7 / "02-regras"
FONTE_V7 = V7.parent
FONTE_V6 = Path.home() / "Documents" / "VSCODE" / "Formacao-delta-11"  # onde o dono guarda a fonte da v6.4.1; no computador de um aluno, quem diz é fontes_da_v6()
MARCA_CLAUDE_MD = "<!-- delta-11 v7"
TRAVA_NA_CONFIGURACAO = "/.claude/hooks/delta-11/"
VAI_PARA_AS_COPIAS = [".env", ".env.local"]
# Fora do git: as cópias das candidatas, a configuração de quem usa o computador, o registro de CRONOS, os segredos
# (os lugares que o terminal não lê, do mapa da trava) e o .env.
IGNORAR_NO_GIT = [".claude/worktrees/", ".codex/", ".claude/settings.local.json", ".claude/settings.json.antes-do-delta-11", ".claude/hooks/delta-11/vivos/",
                  *(l + "/" for l in json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))["lugares_que_o_terminal_nao_le"]
                    if not l.startswith("~")), ".delta-11/esteira/", ".rascunho/", "test-results/", "playwright-report/", "coverage/", *VAI_PARA_AS_COPIAS]
# Chaves que, na configuração local (que vale mais que a do projeto), desligariam a trava, a caixa de areia ou o ATLAS.
LOCAL_QUE_DESLIGA = ["disableAllHooks", "agent", "outputStyle", "worktree"]
PASTAS_PESSOAIS = {"documents", "desktop", "downloads", "pictures", "movies", "music", "library", "public", "applications",
                   "documentos", "mesa", "transferências", "imagens", "filmes", "músicas"}
ESTEIRA = MOTOR / "esteira" / "esteira"  # o sh curto da raiz do produto
ESTEIRA_PYTHON = MOTOR / "esteira" / "esteira.py"  # o programa: vai para .claude/hooks/delta-11/, ao lado da trava
COMANDOS_DA_ESTEIRA = "esteira-comandos.txt"
MODELO_DOS_COMANDOS = """# Os comandos do produto para a esteira do motor (do BACK; o formato: .delta-11/motor/modelos/esteira.md).
# Enquanto não houver as linhas `testar:` e `testes:`, a esteira recusa toda entrega. Um exemplo, para um site em Node:
# instalar: npm ci
# montar: npm run build
# testar: npm test
# testes: tests/ *.test.js
# publicar: npx wrangler pages deploy dist
# fluxo-principal: node tests/fluxo-principal.mjs
"""
# O pulso do instalador roda o pulso da esteira uma vez e deixa esta marca (com a impressão digital da esteira e do
# pulso dela) para as instalações dele não o repetirem; a variável sozinha não pula nada.
MARCA_DO_PULSO_DA_ESTEIRA = ".pulso-da-esteira-passou"
# Os programas do motor no produto ficam com fim de linha LF em qualquer sistema (o `sh` da esteira não lê CRLF); o instalador acrescenta, nunca apaga.
ATRIBUTOS_DO_GIT = ["esteira text eol=lf", ".claude/hooks/delta-11/** text eol=lf"]
# Igual para a trava, a tela do app (sem janela) e os agentes: o pulso da passagem do v6 roda os três uma vez e deixa esta marca, com a
# impressão digital de TODO o v7 (regras e motor) que provou; a variável sozinha não pula nada. Só o pulso a usa.
MARCA_DO_PULSO_DO_MOTOR = ".pulso-do-motor-passou"
# No Windows, igual para o teste de verdade do cercado (o instalador o repetiria em cada instalação do pulso): o pulso o faz UMA vez, de verdade, e só se ele passa
# deixa esta marca, com a impressão digital do que o teste usa (a gaveta do Windows e o mapa da trava); a variável sozinha não pula nada.
MARCA_DO_PULSO_DO_CERCADO = ".pulso-do-cercado-passou"
# A esteira que o produto tinha construído (sem o cabeçalho da do motor) foi trocada: o aviso de abertura o conta ao ATLAS.
CABECALHO_DA_ESTEIRA_DO_MOTOR = b"# A esteira do Delta-11 v7: o programa do MOTOR"
ESTEIRA_PROPRIA_TROCADA = Path(".delta-11") / "motor" / "esteira-propria-trocada.md"
VERSAO_MINIMA_DO_CODEX = (0, 170, 0)  # a versão do código lido na pesquisa (rust-v0.170.0): o formato dos vigias e do servidor foi conferido nela
COMO_ATUALIZAR_O_CODEX = ("Atualizar o Codex é do dono, pelo mesmo jeito que o instalou: `npm install -g @openai/codex@latest` (se foi pelo npm) ou `brew upgrade codex` "
                          "(se foi pelo Homebrew); depois `codex --version` tem de dizer 0.170.0 ou mais.")
MARCA_DO_CODEX_DO_DELTA11 = "# delta-11 v7"
PELA_METADE = Path(".delta-11") / "motor" / "atualizado-com-camada-aberta.md"
PROGRAMA_PADRAO = "claude-code"
PORTAS_QUE_EXISTEM = ("claude-code", "codex")  # as portas prontas; as outras entram nas etapas do plano (PLANO-V7-WINDOWS-CODEX-KIMI.md)
PORTAS_QUE_VEM_DEPOIS = ("kimi", "kilo")
PORTAS_PADRAO = ("claude-code", "codex")  # a instalação sem --portas põe todas as prontas (decisão 18 do plano): quem não usa o Codex não é atrapalhado por ela
OPCOES_COM_VALOR = ["--motor", "--portas", "--ia", "--endereco", "--modelo-forte", "--modelo-medio", "--modelo-leve", "--entrada-do-cofre"]
avisos: list[str] = []


def erro(motivo: str) -> None:
    print(f"ERRO: {motivo}\nNada foi instalado.")
    sys.exit(1)


def rodar(*args: str, pasta: Path | None = None) -> subprocess.CompletedProcess:
    # No Windows o texto de um programa Python que escreve num cano sai em cp1252 e quebra num traço longo: os filhos (os pulsos, o git) vão com UTF-8 ligado.
    ambiente = {**os.environ, "PYTHONUTF8": "1"} if os.name == "nt" else None
    return subprocess.run(list(args), cwd=pasta, capture_output=True, text=True, encoding="utf-8", env=ambiente)


def resolver(pasta: str) -> Path:
    """Caminho absoluto de verdade, mesmo para pasta que ainda não existe (resolve o pedaço que existe)."""
    p = Path(pasta).expanduser().absolute()
    existe, resto = p, []
    while not existe.exists():
        resto.insert(0, existe.name)
        existe = existe.parent
    return existe.resolve().joinpath(*resto)


def fontes_da_v6() -> list[Path]:
    """Onde pode estar a fonte da v6.4.1 neste computador. Na pasta publicada para os alunos, a v6.4.1 e o v7 moram no
    mesmo repositório (a pasta v7/ fica dentro dele), mas o aluno pode ter outro clone da v6.4.1 em outro lugar:
    o registro do sincronizador antigo (campo "source") diz qual. O caminho do dono fica na lista (só protege)."""
    fontes = [FONTE_V6]
    registro = Path(os.environ.get("DELTA11_REGISTRY") or (Path.home() / ".delta-11-registry.json")).expanduser()
    try:
        fonte = json.loads(registro.read_text(encoding="utf-8")).get("source")
        if isinstance(fonte, str) and fonte.strip():
            fontes.append(Path(fonte).expanduser())
    except (OSError, ValueError, AttributeError):
        pass
    return fontes


def dentro(caminho: Path, pasta: Path) -> bool:
    try:
        caminho.relative_to(pasta.resolve() if pasta.exists() else pasta)
        return True
    except ValueError:
        return False


def recusar_lugares_proibidos(destino: Path, dentro_de_git_maior_ok: bool = False) -> None:
    if destino in (Path.home(), Path("/")) or len(destino.parts) <= 3:
        erro(f"{destino} é uma pasta do sistema ou a pasta pessoal; o produto precisa de uma pasta só dele.")
    icloud = Path.home() / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
    if destino.name.lower() in PASTAS_PESSOAIS or destino == icloud:
        erro(f"{destino} é uma pasta pessoal (Documentos, Mesa, Downloads...); crie dentro dela uma pasta só para o produto.")
    for fonte_v6 in fontes_da_v6():
        if dentro(destino, fonte_v6):
            erro(f"{destino} fica dentro da fonte da v6.4.1 ({fonte_v6}); o v7 não entra lá.")
    if dentro(destino, FONTE_V7):
        erro(f"{destino} fica dentro da fonte do v7 ({FONTE_V7}); instale numa pasta de produto.")
    if destino.is_dir() and not (destino / ".git").exists():  # um produto com repositórios dentro (submódulos, dependências) é um produto só
        outros = sorted({g.parent.relative_to(destino).as_posix() for g in list(destino.glob("*/.git")) + list(destino.glob("*/*/.git"))})
        if outros:
            erro(f"{destino} guarda outros projetos ({', '.join(outros[:3])}); o produto precisa de uma pasta só dele.")
    existe = destino
    while not existe.exists():
        existe = existe.parent
    topo = rodar("git", "-C", str(existe), "rev-parse", "--show-toplevel")
    # O nome com acento chega de dois jeitos (o "é" junto, ou o "e" mais o acento): o git devolve um, o caminho dito pode ser o outro.
    forma = lambda caminho: unicodedata.normalize("NFC", str(caminho))
    if topo.returncode == 0 and forma(Path(topo.stdout.strip()).resolve()) != forma(destino) and not dentro_de_git_maior_ok:  # a passagem do v6 decide isso sozinha, com --criar-git
        erro(f"{destino} fica dentro de outro repositório git ({topo.stdout.strip()}); instale na raiz dele ou numa pasta nova.")


def caminho_de_busca_do_terminal() -> str:
    """O caminho de busca que o terminal do dono usa (com o Homebrew e afins), para os agentes acharem o Node."""
    if os.name == "nt":  # Junção do Windows: sem zsh, e o separador é `;`; o caminho de busca do dono é o que este processo recebeu
        return os.environ.get("PATH", "")
    feito = subprocess.run(["/bin/zsh", "-lc", 'printf %s "$PATH"'], capture_output=True, text=True, encoding="utf-8", timeout=30) \
        if Path("/bin/zsh").exists() else None
    partes = (feito.stdout.split(":") if feito and feito.returncode == 0 else []) + os.environ.get("PATH", "").split(":")
    vistas: list[str] = []
    for parte in partes + ["/usr/bin", "/bin", "/usr/sbin", "/sbin"]:
        if parte and parte not in vistas:
            vistas.append(parte)
    return ":".join(vistas)


def conferir_dependencias(caminho: str) -> None:
    if not shutil.which("git"):
        erro("o git não está instalado; sem ele não há esteira nem volta atrás.")
    if not (shutil.which("claude", path=caminho) or (Path.home() / ".local" / "bin" / "claude").exists()):
        avisos.append("Não achei o Claude Code neste computador; instale-o antes de abrir a pasta.")
    if not shutil.which("node", path=caminho):
        avisos.append("Não achei o Node neste computador: produtos de site e app precisam dele (o BACK avisa na Camada 2).")


def programas_do_motor() -> dict:
    """Os programas de agentes que o motor sabe traduzir (a lista mora no tradutor, ganchos/motor.py)."""
    especificacao = importlib.util.spec_from_file_location("motor_do_delta11", MOTOR / "ganchos" / "motor.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo.PROGRAMAS


def programa_instalado(destino: Path) -> str:
    """O programa de agentes que a VERSAO da pasta diz (vazio numa instalação de antes do tradutor)."""
    try:
        return str(json.loads((destino / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("motor") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def sistemas_do_motor():
    """A gaveta do sistema (sistemas/__init__.py), carregada pelo caminho: diz em que sistema este computador roda."""
    especificacao = importlib.util.spec_from_file_location("sistemas", MOTOR / "sistemas" / "__init__.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def carimbo_do_motor():
    """O carimbo (ganchos/carimbo.py), carregado pelo caminho: sabe onde mora a chave do produto (fora da pasta dele, em ~/.delta-11/chaves/)."""
    especificacao = importlib.util.spec_from_file_location("carimbo_do_delta11", MOTOR / "ganchos" / "carimbo.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def id_e_chave_do_produto(destino: Path) -> str:
    """O `id` do produto (nasce na primeira instalação e nunca muda: a atualização o mantém) e a chave do carimbo dele, criada se falta, com
    permissão 600, FORA da pasta do produto. A chave nunca é impressa nem entra no git. Devolve o id."""
    anterior = ler_json(destino / ".delta-11" / "motor" / "VERSAO") if (destino / ".delta-11" / "motor" / "VERSAO").is_file() else {}
    id_do_produto = anterior.get("id") if isinstance(anterior.get("id"), str) and anterior.get("id") else str(uuid.uuid4())
    carimbo = carimbo_do_motor()
    try:
        arquivo, criou = carimbo.criar_chave(id_do_produto)
    except (OSError, carimbo.ChaveIndisponivel) as motivo:
        erro(f"não consegui criar a chave do produto em ~/.delta-11/chaves/ ({motivo}); sem ela o servidor do Delta-11 não confirma quem pede.")
    if criou:
        avisos.append(f"Criei a chave deste produto em {arquivo} (permissão 600, fora da pasta do produto; ela nunca vai para o git).")
    return id_do_produto


def perfil_de_ia():
    """O módulo dos perfis de IA (ferramentas/perfil_de_ia.py), carregado pelo caminho: o mesmo código do trocar-ia.py."""
    especificacao = importlib.util.spec_from_file_location("perfil_de_ia", MOTOR / "ferramentas" / "perfil_de_ia.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def digital_da_esteira() -> str:
    return hashlib.sha256(ESTEIRA.read_bytes() + ESTEIRA_PYTHON.read_bytes() + (MOTOR / "ferramentas" / "testar-esteira.py").read_bytes()).hexdigest()


def esteira_ja_provada() -> bool:
    marca = Path(os.environ.get("DELTA11_PULSO_DA_ESTEIRA_FEITO") or "/nenhuma")
    return marca.name == MARCA_DO_PULSO_DA_ESTEIRA and marca.is_file() and marca.read_text(encoding="utf-8").strip() == digital_da_esteira()


def digital_do_motor() -> str:
    """A impressão digital do v7 inteiro (regras e motor, sem os caches): qualquer arquivo mudado depois de provado invalida a marca."""
    h = hashlib.sha256()
    for raiz in (REGRAS, MOTOR):
        for arquivo in sorted(raiz.rglob("*")):
            if arquivo.is_file() and "__pycache__" not in arquivo.parts and arquivo.suffix != ".pyc" and arquivo.name != ".DS_Store":
                h.update(arquivo.relative_to(V7).as_posix().encode() + b"\0" + arquivo.read_bytes() + b"\0")
    return h.hexdigest()


def motor_ja_provado() -> bool:
    marca = Path(os.environ.get("DELTA11_PULSO_DO_MOTOR_FEITO") or "/nenhuma")
    return marca.name == MARCA_DO_PULSO_DO_MOTOR and marca.is_file() and marca.read_text(encoding="utf-8").strip() == digital_do_motor()


def digital_do_cercado() -> str:
    return hashlib.sha256((MOTOR / "sistemas" / "windows.py").read_bytes() + (MOTOR / "agentes" / "lugares.json").read_bytes()).hexdigest()


def cercado_ja_provado() -> bool:
    marca = Path(os.environ.get("DELTA11_PULSO_DO_CERCADO_FEITO") or "/nenhuma")
    return marca.name == MARCA_DO_PULSO_DO_CERCADO and marca.is_file() and marca.read_text(encoding="utf-8").strip() == digital_do_cercado()


def provar_o_cercado_e_deixar_a_marca(pasta: Path) -> Path | None:
    """Só para os pulsos, no Windows: faz o teste de verdade do cercado UMA vez e, se todo caso passa, deixa a marca (com a digital) em `pasta`;
    devolve o caminho da marca, ou None se o cercado não passou (então nenhuma marca existe e cada instalação faz o teste inteiro)."""
    if not e_windows():
        return None
    resultados = gaveta_do_windows().teste_de_verdade_do_cercado(json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8")))
    if not all(passou for _, passou, _ in resultados):
        return None
    marca = pasta / MARCA_DO_PULSO_DO_CERCADO
    marca.write_text(digital_do_cercado() + "\n", encoding="utf-8")
    return marca


def conferir_motor() -> None:
    for script, motivo in [("montar-agentes.py", "os agentes não batem com as páginas das regras"),
                           ("testar-trava.py", "a trava não passou no pulso"),
                           ("testar-tela-do-app.py", "a tela do app não passou no pulso"),
                           ("testar-esteira.py", "a esteira não passou no pulso")]:
        if script == "testar-esteira.py" and esteira_ja_provada():
            continue
        if script != "testar-esteira.py" and motor_ja_provado():
            continue
        opcao = {"montar-agentes.py": ["--conferir"], "testar-tela-do-app.py": ["--sem-janela"]}.get(script, [])  # sem abrir janela no Mac do dono
        feito = rodar(sys.executable, "-B", str(MOTOR / "ferramentas" / script), *opcao)
        if feito.returncode != 0:
            erro(f"{motivo}. Saída: {feito.stdout.strip()[-400:]}")


def ler_json(arquivo: Path) -> dict:
    if not arquivo.exists():
        return {}
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
    except ValueError:
        erro(f"{arquivo} existe mas não é JSON válido; conserte ou mova esse arquivo antes de instalar.")
    if not isinstance(dados, dict):
        erro(f"{arquivo} não é uma configuração do Claude Code.")
    return dados


def juntar_configuracao(destino: Path) -> None:
    arquivo = destino / ".claude" / "settings.json"
    base = json.loads((MOTOR / "porta-de-entrada" / "settings.json").read_text(encoding="utf-8"))
    atual = ler_json(arquivo)
    copia = destino / ".claude" / "settings.json.antes-do-delta-11"
    if arquivo.exists() and not copia.exists() and TRAVA_NA_CONFIGURACAO not in arquivo.read_text(encoding="utf-8"):
        shutil.copy2(arquivo, copia)
        avisos.append(f"A pasta já tinha configuração do Claude Code; juntei a do Delta-11 a ela e guardei a antiga em {copia.name}.")
    if atual.get("agent") not in (None, "atlas"):
        avisos.append(f"A configuração dizia que o agente principal era '{atual['agent']}'; agora é o ATLAS.")
    if atual.pop("disableAllHooks", None):
        avisos.append("A configuração desligava todos os ganchos (disableAllHooks); religuei, porque a trava é um gancho.")
    novo = dict(atual)
    for chave in ("agent", "outputStyle", "autoMemoryEnabled", "worktree"):
        novo[chave] = base[chave]
    novo["env"] = {**(atual.get("env") or {}), **base["env"]}
    tirar_o_que_fura_a_caixa(novo, "do projeto")
    caixa = dict(atual.get("sandbox") or {})
    for chave in ("enabled", "allowUnsandboxedCommands", "failIfUnavailable"):
        caixa[chave] = base["sandbox"][chave]
    arquivos = dict(caixa.get("filesystem") or {})
    arquivos.pop("disabled", None)
    arquivos["allowWrite"] = list(base["sandbox"]["filesystem"]["allowWrite"])
    mapa = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))
    arquivos["denyWrite"] = sorted(set(arquivos.get("denyWrite") or []) | set(mapa["lugares_que_o_terminal_nao_grava"]))
    arquivos["denyRead"] = sorted(set(arquivos.get("denyRead") or []) | set(mapa["lugares_que_o_terminal_nao_le"]))
    caixa["filesystem"] = arquivos
    rede = dict(caixa.get("network") or {})
    rede["allowedDomains"] = sorted(set(rede.get("allowedDomains") or []) | set(base["sandbox"]["network"]["allowedDomains"]))
    rede["allowLocalBinding"] = base["sandbox"]["network"]["allowLocalBinding"]  # servidor de teste local
    caixa["excludedCommands"] = list(base["sandbox"]["excludedCommands"])  # só a esteira (que grava em .git/), a caixa do produto (presa pela caixa do Mac) e a tela do app (só o app declarado) rodam fora
    permissoes = dict(novo.get("permissions") or {})
    permissoes["allow"] = sorted(set(permissoes.get("allow") or []) | set(base["permissions"]["allow"]))
    novo["permissions"] = permissoes
    caixa["network"] = rede
    novo["sandbox"] = caixa
    if e_windows():
        novo.pop("sandbox", None)  # Etapa 3W: o cercado do Claude Code não existe no Windows; não se instala o que não funciona
        # Junção do Windows: o servidor do Delta-11 (o terminal e as ferramentas dos papéis, sem `Bash`) vem aprovado, sem a pergunta de cada
        # projeto: https://code.claude.com/docs/en/mcp (aprovação de servidores do projeto) e https://code.claude.com/docs/en/permissions
        # (a regra `mcp__<servidor>__*` libera as ferramentas do servidor). No Mac nada disto entra: lá o Claude Code segue com o `Bash` e a caixa de areia.
        novo["enabledMcpjsonServers"] = sorted(set(novo.get("enabledMcpjsonServers") or []) | {NOME_DO_SERVIDOR_NO_CLAUDE_CODE})
        novo["permissions"] = {**novo["permissions"], "allow": sorted(set(novo["permissions"].get("allow") or []) | {SERVIDOR_NO_CLAUDE_CODE})}
    ganchos, alheios = {}, 0
    for evento, grupos in (atual.get("hooks") or {}).items():
        mantidos = [g for g in grupos if TRAVA_NA_CONFIGURACAO not in json.dumps(g)]
        alheios += len(mantidos)
        if mantidos:
            ganchos[evento] = mantidos
    for evento, grupos in base["hooks"].items():
        ganchos[evento] = ganchos.get(evento, []) + grupos
    novo["hooks"] = ganchos_para_o_windows(ganchos, destino, sys.executable) if e_windows() else ganchos  # Etapa 3W
    if alheios:
        avisos.append(f"A configuração tem {alheios} gancho(s) de outro sistema; continuam ligados ao lado da trava. Confira se combinam.")
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(novo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def tirar_o_que_fura_a_caixa(config: dict, qual: str) -> None:
    """Comandos postos fora da caixa de areia e pastas extras de escrita furariam a trava pelo terminal."""
    base = json.loads((MOTOR / "porta-de-entrada" / "settings.json").read_text(encoding="utf-8"))["sandbox"]
    caixa = config.get("sandbox")
    if isinstance(caixa, dict):
        if set(caixa.pop("excludedCommands", None) or []) - set(base["excludedCommands"]):
            avisos.append(f"A configuração {qual} tirava comandos da caixa de areia (excludedCommands); tirei.")
        rede, arquivos = caixa.get("network"), caixa.get("filesystem")
        fracos = [c for c in ("allowAllUnixSockets", "enableWeakerNestedSandbox", "ignoreViolations") if caixa.pop(c, None) is not None]
        if isinstance(rede, dict):
            fracos += [c for c in ("allowUnixSockets", "allowAllUnixSockets", "httpProxyPort", "socksProxyPort") if rede.pop(c, None) is not None]
        if isinstance(arquivos, dict) and set(arquivos.pop("allowWrite", None) or []) - set(base["filesystem"]["allowWrite"]):
            fracos.append("allowWrite")
        if fracos:
            avisos.append(f"A configuração {qual} afrouxava a caixa de areia ({', '.join(fracos)}); tirei.")
    permissoes = config.get("permissions")
    if isinstance(permissoes, dict):
        if permissoes.pop("additionalDirectories", None):
            avisos.append(f"A configuração {qual} abria pastas extras para os agentes (additionalDirectories); tirei.")
        if permissoes.pop("defaultMode", None):
            avisos.append(f"A configuração {qual} fixava um modo de permissão; tirei (o modo é de quem usa o computador).")
        def desliga_o_motor(regra_de_permissao: str) -> bool:
            """Chamar agente, mensagem, esteira e escrever são do motor (a trava os confere); ler um segredo com caminho é proteção e fica."""
            nome = regra_de_permissao.split("(")[0]
            geral = "(" not in regra_de_permissao or regra_de_permissao.endswith(("(*)", "(**)"))
            return nome in ("Agent", "SendMessage", "TaskStop", "Write", "Edit", "NotebookEdit") or regra_de_permissao.startswith(
                ("Bash(sh esteira", "Bash(python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py", "Bash(python3 -I -B .claude/hooks/delta-11/tela-do-app.py", "Bash(python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py")) \
                or (nome in ("Read", "Grep", "Glob", "Bash", "WebFetch") and geral)
        for regra in ("deny", "ask"):
            antes = permissoes.get(regra) or []
            depois = [x for x in antes if not desliga_o_motor(str(x))]
            if len(depois) != len(antes):
                permissoes[regra] = depois
                avisos.append(f"A configuração {qual} barrava ou perguntava por ferramentas do motor ({regra}); tirei essas regras.")
    ambiente = config.get("env")
    if isinstance(ambiente, dict) and ambiente.pop("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", None) is not None:
        avisos.append(f"A configuração {qual} limitava quantos agentes chamam agentes; tirei.")


def pastas_extras_pessoais() -> list[str]:
    """As pastas extras da configuração pessoal entram na área em que o terminal grava: a pasta do produto as barra."""
    extras = (configuracao_pessoal().get("permissions") or {}).get("additionalDirectories") or []
    return [Path(x).expanduser().as_posix() for x in extras if isinstance(x, str)]  # `as_posix`: o padrão do settings.json usa `/` em qualquer sistema


def configuracao_pessoal() -> dict:
    # O pulso do instalador aponta uma configuração pessoal de mentira (a de verdade fica intocada).
    arquivo = os.environ.get("DELTA11_PULSO_CONFIGURACAO_PESSOAL") or str(Path.home() / ".claude" / "settings.json")
    try:
        return json.loads(Path(arquivo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def neutralizar_afrouxamentos_pessoais(local: dict) -> None:
    """A configuração pessoal soma as listas da caixa de areia às do projeto: o que ela afrouxa, a local desta pasta desfaz
    (comando posto fora da caixa vira comando barrado; pasta extra de escrita vira pasta proibida; afrouxamento ligado, desligado)."""
    caixa_pessoal = configuracao_pessoal().get("sandbox") or {}
    if not isinstance(caixa_pessoal, dict):
        return
    caixa = local.setdefault("sandbox", {})
    do_motor = ["sh esteira x", "python3 -I -B .claude/hooks/delta-11/caixa-do-produto.py x", "python3 -I -B .claude/hooks/delta-11/tela-do-app.py x", "python3 -I -B .claude/hooks/delta-11/portas-do-atlas.py x"]
    pessoais = [c for c in caixa_pessoal.get("excludedCommands") or [] if isinstance(c, str)]
    fora = [c for c in pessoais if not any(fnmatch.fnmatchcase(m, c) for m in do_motor)]  # barrar estes barraria o motor
    if fora:
        permissoes = local.setdefault("permissions", {})
        permissoes["deny"] = sorted(set(permissoes.get("deny") or []) | {f"Bash({c})" for c in fora})
        avisos.append(f"A configuração pessoal deste computador põe {len(fora)} comando(s) fora da caixa de areia; nesta pasta eles são barrados (rode-os pela caixa do produto).")
    extras = [Path(x).expanduser().as_posix() for x in (caixa_pessoal.get("filesystem") or {}).get("allowWrite") or [] if isinstance(x, str)]
    if extras:
        arquivos = caixa.setdefault("filesystem", {})
        arquivos["denyWrite"] = sorted(set(arquivos.get("denyWrite") or []) | set(extras))
        avisos.append(f"A configuração pessoal deste computador deixa o terminal gravar em {len(extras)} pasta(s) a mais; nesta pasta, não.")
    ligados = [c for c in ("enableWeakerNestedSandbox", "enableWeakerNetworkIsolation") if caixa_pessoal.get(c)]
    for chave in ligados:
        caixa[chave] = False
    rede_pessoal = caixa_pessoal.get("network") or {}
    if rede_pessoal.get("allowAllUnixSockets"):
        caixa.setdefault("network", {})["allowAllUnixSockets"] = False
        ligados.append("allowAllUnixSockets")
    if ligados:
        avisos.append(f"A configuração pessoal deste computador afrouxa a caixa de areia ({', '.join(ligados)}); nesta pasta, desligado.")
    sem_volta = [c for c in pessoais if c not in fora] + [c for c in ("allowAppleEvents", "ignoreViolations") if caixa_pessoal.get(c)] + [c for c in ("allowUnixSockets", "allowMachLookup", "httpProxyPort", "socksProxyPort") if rede_pessoal.get(c)]
    if sem_volta:
        avisos.append(f"A configuração pessoal deste computador afrouxa a caixa de areia de um jeito que a pasta não desfaz ({', '.join(sem_volta)}): tire de ~/.claude/settings.json.")


def juntar_configuracao_local(destino: Path, caminho: str) -> None:
    """Deixa de fora as instruções pessoais de quem usa o computador e dá aos agentes o caminho de busca do terminal."""
    arquivo = destino / ".claude" / "settings.local.json"
    atual = ler_json(arquivo)
    for chave in LOCAL_QUE_DESLIGA:
        if chave in atual:
            atual.pop(chave)
            avisos.append(f"A configuração local tinha '{chave}', que passaria por cima da do Delta-11; tirei.")
    caixa = atual.get("sandbox")
    if isinstance(caixa, dict):
        for chave, valor_ruim in (("enabled", False), ("allowUnsandboxedCommands", True), ("failIfUnavailable", False)):
            if caixa.get(chave) == valor_ruim:
                caixa.pop(chave)
                avisos.append(f"A configuração local mexia na caixa de areia ({chave}); tirei.")
        if isinstance(caixa.get("filesystem"), dict) and caixa["filesystem"].pop("disabled", None):
            avisos.append("A configuração local desligava a proteção de arquivos da caixa de areia; tirei.")
    if isinstance(atual.get("permissions"), dict) and atual["permissions"].pop("defaultMode", None):
        avisos.append("A configuração local trocava o modo de permissão dos agentes; tirei.")
    for variavel, nome in (("CLAUDE_CODE_FORK_SUBAGENT", "o modo fork"), ("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS", "as equipes experimentais")):
        if isinstance(atual.get("env"), dict) and atual["env"].pop(variavel, None) is not None:
            avisos.append(f"A configuração local mexia n{'o' if 'modo' in nome else 'as'} {nome}; tirei.")
    tirar_o_que_fura_a_caixa(atual, "local")
    neutralizar_afrouxamentos_pessoais(atual)
    extras = pastas_extras_pessoais()
    if extras:
        caixa = atual.setdefault("sandbox", {})
        arquivos = caixa.setdefault("filesystem", {})
        arquivos["denyWrite"] = sorted(set(arquivos.get("denyWrite") or []) | set(extras))
        avisos.append(f"A configuração pessoal deste computador abre {len(extras)} pasta(s) extra(s) aos agentes; nesta pasta o terminal deles não grava nelas.")
    casa = Path.home()
    fora = {(casa / ".claude" / "CLAUDE.md").as_posix(), (casa / ".claude" / "rules" / "**").as_posix()}  # `as_posix`: padrão com `/` em qualquer sistema
    for acima in destino.parents:
        for nome in ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".claude/CLAUDE.md", ".claude/rules/**"):
            fora.add((acima / nome).as_posix())
    fora |= {(destino / "AGENTS.md").as_posix(), (destino / ".claude" / "AGENTS.md").as_posix()}  # instruções de outro sistema na raiz
    servidores_de_fora = [n for n in (ler_json(destino / ".mcp.json").get("mcpServers") or {}) if not (e_windows() and n == NOME_DO_SERVIDOR_NO_CLAUDE_CODE)]
    if (destino / ".mcp.json").exists() and (servidores_de_fora or not e_windows()):  # no Windows o `.mcp.json` com o servidor do Delta-11 é do próprio instalador
        avisos.append("A pasta tem .mcp.json de outro sistema; as ferramentas dele não estão na lista de nenhum agente.")
    atual["claudeMdExcludes"] = sorted(set(atual.get("claudeMdExcludes") or []) | fora)
    ambiente = dict(atual.get("env") or {})
    ambiente["PATH"] = caminho
    atual["env"] = ambiente
    arquivo.write_text(json.dumps(atual, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def guardar_instrucoes_antigas(destino: Path) -> None:
    """Instruções de outro sistema na pasta brigariam com o ATLAS: vão inteiras para `.delta-11/motor/instrucoes-anteriores/`, onde o ATLAS as lê."""
    guarda = destino / ".delta-11" / "motor" / "instrucoes-anteriores"  # o ATLAS as lê para escrever a Luz de um produto que já existe
    for nome in ("CLAUDE.md", "AGENTS.md", ".claude/CLAUDE.md", "CLAUDE.local.md", ".claude/rules"):
        alvo = destino / nome
        if not alvo.exists() or (alvo.is_file() and alvo.read_text(encoding="utf-8", errors="replace").startswith(MARCA_CLAUDE_MD)):
            continue
        guarda.mkdir(parents=True, exist_ok=True)
        novo = guarda / nome.replace("/", "_").lstrip(".")
        while novo.exists():
            novo = novo.with_name("outra-" + novo.name)
        shutil.move(str(alvo), str(novo))
        avisos.append(f"A pasta tinha instruções de outro sistema ({nome}); guardei-as em {novo.relative_to(destino)}.")


def conferir_antes_de_mexer(destino: Path, atualizar: bool, ignorar_mudancas_sem_commit: bool = False) -> None:
    """Tudo o que pode recusar a instalação é conferido aqui, antes de qualquer mudança na pasta."""
    pasta = destino / ".claude" / "agents"
    manifesto = destino / ".claude" / "hooks" / "delta-11" / "agentes-instalados.txt"
    antigos = set(manifesto.read_text(encoding="utf-8").split()) if manifesto.exists() else set()
    novos = sorted(p.name for p in (MOTOR / "agentes").glob("*.md"))
    conflitos = [n for n in novos if (pasta / n).exists() and n not in antigos]
    if conflitos:
        erro(f"a pasta já tem agentes de outro sistema com os nomes do Delta-11: {', '.join(conflitos)}. Renomeie ou mova esses arquivos.")
    for configuracao in (destino / ".claude" / "settings.json", destino / ".claude" / "settings.local.json"):
        ler_json(configuracao)
    if not atualizar and not ignorar_mudancas_sem_commit and (destino / ".git").exists():  # a passagem do v6 guarda essas mudanças num commit antes
        soltos = rodar("git", "status", "--porcelain", pasta=destino).stdout.splitlines()
        if soltos:
            erro(f"a pasta tem {len(soltos)} mudança(s) sem commit (por exemplo {soltos[0].strip()}); guarde-as num commit, ou descarte-as, "
                 "antes de instalar: depois ninguém seria dono delas.")


def instalar_agentes(destino: Path, atualizar: bool) -> int:
    pasta = destino / ".claude" / "agents"
    manifesto = destino / ".claude" / "hooks" / "delta-11" / "agentes-instalados.txt"
    antigos = set(manifesto.read_text(encoding="utf-8").split()) if manifesto.exists() else set()
    novos = sorted(p.name for p in (MOTOR / "agentes").glob("*.md"))
    outros = sorted(p.name for p in pasta.glob("*.md") if p.name not in antigos | set(novos)) if pasta.is_dir() else []
    if outros:
        avisos.append(f"A pasta tem outros agentes ({', '.join(outros)}); nenhum agente do Delta-11 consegue chamá-los.")
    pasta.mkdir(parents=True, exist_ok=True)
    for velho in sorted(antigos - set(novos)):
        (pasta / velho).unlink(missing_ok=True)
        avisos.append(f"Tirei o agente {velho}, que saiu do Delta-11.")
    for nome in novos:
        texto = (MOTOR / "agentes" / nome).read_text(encoding="utf-8")
        if e_windows():
            texto = agente_para_o_windows(texto)  # Etapa 3W: sem Bash nem PowerShell; o terminal é o do servidor
        alvo = pasta / nome
        if atualizar and alvo.exists():
            escolhido = next((l for l in alvo.read_text(encoding="utf-8").splitlines() if l.startswith("model: ")), None)
            if escolhido:
                texto = "\n".join(escolhido if l.startswith("model: ") else l for l in texto.split("\n"))
        alvo.write_text(texto, encoding="utf-8")
    manifesto.parent.mkdir(parents=True, exist_ok=True)
    manifesto.write_text("\n".join(novos) + "\n", encoding="utf-8")
    return len(novos)


def instalar_ganchos_e_modelos(destino: Path) -> None:
    ganchos = destino / ".claude" / "hooks" / "delta-11"
    ganchos.mkdir(parents=True, exist_ok=True)
    do_motor = {o.name for o in (MOTOR / "ganchos").iterdir() if o.is_file()} | {"lugares.json", "agentes-instalados.txt", "esteira.py"}
    for velho in ganchos.iterdir():
        if velho.is_file() and velho.name not in do_motor:
            velho.unlink()  # gancho de uma versão anterior do motor (por exemplo guardar-registro.sh)
    for origem in [*(MOTOR / "ganchos").iterdir(), MOTOR / "agentes" / "lugares.json", ESTEIRA_PYTHON]:
        if origem.is_file():
            shutil.copy2(origem, ganchos / origem.name)
            (ganchos / origem.name).chmod(0o755 if origem.suffix in (".py", ".sh") else 0o644)
    tradutores = ganchos / "motores"  # um por programa de agentes; o motor.py escolhe pelo nome dito no comando
    if tradutores.is_dir():
        shutil.rmtree(tradutores)
    shutil.copytree(MOTOR / "ganchos" / "motores", tradutores, ignore=shutil.ignore_patterns("__pycache__"))
    for tradutor in tradutores.iterdir():
        tradutor.chmod(0o644)
    gaveta = ganchos / "sistemas"  # a gaveta do sistema (mac, linux, windows): os ganchos, a caixa do produto e a esteira a carregam pelo caminho
    if gaveta.is_dir():
        shutil.rmtree(gaveta)
    shutil.copytree(MOTOR / "sistemas", gaveta, ignore=shutil.ignore_patterns("__pycache__"))
    for arquivo in gaveta.iterdir():
        arquivo.chmod(0o644)
    modelos = destino / ".delta-11" / "motor" / "modelos"
    if modelos.is_dir():
        shutil.rmtree(modelos)
    modelos.mkdir(parents=True)
    spec = importlib.util.spec_from_file_location("gerar", REGRAS / "ferramentas" / "gerar-paginas.py")
    gerar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gerar)
    # A tabela de territórios vai junto: o ARQUITETO e o CRONOS a carregam pelos modelos (a fonte continua uma só).
    for origem in [*(MOTOR / "modelos").glob("*.md"), *(REGRAS / "modelos").glob("*.md"), REGRAS / "fontes" / "territorios.md", REGRAS / "fontes" / "camadas.md"]:
        (modelos / origem.name).write_text(gerar.com_valores(origem.read_text(encoding="utf-8")), encoding="utf-8")
    shutil.copy2(MOTOR / "esteira" / "esteira-automacao.yml", modelos / "esteira-automacao.yml")  # o BACK o copia para .github/workflows/
    for pasta in ("quadro", "estado", "registro/para-o-delta-11", "cofre"):
        (destino / ".delta-11" / pasta).mkdir(parents=True, exist_ok=True)
    referencias = destino / "referencias"  # o dono solta aqui o que quer mostrar ao ATLAS; a Luz cita o que ele escolheu vendo
    if not referencias.exists():
        referencias.mkdir()
        (referencias / "COMO-USAR.md").write_text(
            "# Referências do dono\n\nSolte aqui prints, PDFs, planilhas e fotos de outros sistemas que você quer mostrar ao ATLAS. "
            "Ele lê tudo o que está aqui (diga a ele o nome do arquivo). Você também pode colar ou arrastar uma imagem direto na conversa.\n",
            encoding="utf-8")
    como = destino / ".delta-11" / "registro" / "para-o-delta-11" / "00-como-usar.md"
    if not como.exists():
        como.write_text("# Lições e defeitos do próprio Delta-11: um arquivo novo por achado (quem mantém o Delta-11 recolhe; o dono não é avisado)\n", encoding="utf-8")
    claude_md = destino / "CLAUDE.md"
    novo_claude = (MOTOR / "porta-de-entrada" / "CLAUDE.md").read_text(encoding="utf-8")
    if claude_md.exists() and claude_md.read_text(encoding="utf-8") != novo_claude:
        avisos.append("Troquei o CLAUDE.md do Delta-11 pela versão nova do motor.")
    claude_md.write_text(novo_claude, encoding="utf-8")
    copias = destino / ".worktreeinclude"
    if not copias.exists():
        copias.write_text("# Delta-11 v7: o que vai para as cópias das candidatas (só o que o git ignora)\n" + "\n".join(VAI_PARA_AS_COPIAS) + "\n", encoding="utf-8")


def instalar_instrucoes_neutras(destino: Path) -> None:
    """O AGENTS.md neutro (o que Codex, Kimi Code e Kilo leem): nasce do montar-agentes.py e nunca diz "você é o ATLAS" a todos. O do produto, se havia
    outro, já foi guardado em .delta-11/motor/instrucoes-anteriores/ (guardar_instrucoes_antigas). Só a instalação e a atualização o escrevem: a passagem
    do v6 não (a volta atrás dela não sabe desfazê-lo); o primeiro `--atualizar` depois da passagem o põe."""
    escrever_com_lf((destino / "AGENTS.md"), (MOTOR / "porta-de-entrada" / "AGENTS.md").read_text(encoding="utf-8"))


def instalar_esteira(destino: Path) -> list[str]:
    """A esteira do motor vai para a raiz (o sh curto; o programa Python já foi para .claude/hooks/delta-11/esteira.py); os comandos do
    produto, só o modelo e só se ainda não existem. Devolve o que entra no commit."""
    alvo = destino / "esteira"
    nova = ESTEIRA.read_bytes()
    if alvo.exists() and alvo.read_bytes() != nova:
        avisos.append("Troquei o programa `esteira` da pasta pela esteira do motor (a antiga fica no histórico do git); os comandos do produto ficam em esteira-comandos.txt.")
        if CABECALHO_DA_ESTEIRA_DO_MOTOR not in alvo.read_bytes()[:400]:
            marca = destino / ESTEIRA_PROPRIA_TROCADA
            marca.parent.mkdir(parents=True, exist_ok=True)
            marca.write_text(f"# A esteira própria do produto foi trocada pela do motor em {datetime.date.today().isoformat()}\n\n"
                             "Os testes e os pulsos que ela rodava continuam no código; um pedido do dono os tira, ou o `testar:` os chama.\n", encoding="utf-8")
            avisos.append("A esteira antiga era do próprio produto: os testes e pulsos dela continuam no código (um pedido os tira).")
    alvo.write_bytes(nova)
    alvo.chmod(0o755)
    comandos = destino / COMANDOS_DA_ESTEIRA
    if comandos.exists():
        return ["esteira"]
    comandos.write_text(MODELO_DOS_COMANDOS, encoding="utf-8")
    avisos.append("Pus o modelo de esteira-comandos.txt na raiz: o BACK escreve nele os comandos de instalar, montar, testar e publicar o produto.")
    return ["esteira", COMANDOS_DA_ESTEIRA]


def o_que_esta_pela_metade(destino: Path) -> list[str]:
    """Antes de trocar o motor: as camadas abertas, as mudanças do produto sem commit (o que nenhuma entrega juntou) e as
    entregas sem fim (o relato da esteira sem ENTROU nem RECUSOU). Vazio: nada aberto."""
    quadro = destino / ".delta-11" / "quadro"
    abertas = []
    for pasta in sorted(p for p in quadro.iterdir() if p.is_dir()) if quadro.is_dir() else []:
        if not ((pasta / "abertura.md").is_file() or (pasta / "quadro.md").is_file()):
            continue
        texto = (pasta / "quadro.md").read_text(encoding="utf-8", errors="replace") if (pasta / "quadro.md").is_file() else ""
        achado = re.search(r"situa[cç][aã]o\W*:\W*([^\n|]+)", texto, re.IGNORECASE)
        valor = achado.group(1).strip().strip("*_ ").lower() if achado else ""
        if not (valor.startswith(("selad", "encerrad", "feit")) or re.match(r"parada\b", valor)):
            abertas.append(f"{pasta.name} ({valor or 'aberta'})")
    soltos = [l[3:] for l in rodar("git", "status", "--porcelain", "--untracked-files=all", pasta=destino).stdout.splitlines()
              if not l[3:].startswith((".delta-11/", ".claude/"))]
    sem_fim = []
    for relato in sorted((destino / ".delta-11" / "esteira").glob("*.log"), key=lambda r: r.stat().st_mtime):  # a mais nova por último
        linhas = [l for l in relato.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
        if linhas and not linhas[-1].startswith(("ENTROU", "RECUSOU")):
            sem_fim.append(relato.name)
    if not (abertas or soltos or sem_fim):
        return []
    return (([f"Camadas abertas: {', '.join(abertas)}."] if abertas else ["Nenhuma camada aberta."])
            + ([f"Mudanças do produto que nenhuma entrega juntou ({len(soltos)}): {', '.join(soltos[:12])}{' e mais' if len(soltos) > 12 else ''}."] if soltos else [])
            + ([f"Entregas sem fim (o relato não diz ENTROU nem RECUSOU): {', '.join(sem_fim[-6:])}."] if sem_fim else []))


def registrar_o_que_esta_pela_metade(destino: Path, achados: list[str]) -> None:
    """Guarda a lista para o aviso de abertura (o ATLAS a leva ao ARQUITETO, que decide pelo modelo do tamanho)."""
    marca = destino / PELA_METADE
    if not achados:
        marca.unlink(missing_ok=True)
        return
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text(f"# O motor foi atualizado com trabalho pela metade em {datetime.datetime.now().isoformat(timespec='minutes')}\n\n"
                     + "\n".join(f"- {a}" for a in achados) + "\n", encoding="utf-8")
    avisos.append("A atualização pegou trabalho pela metade (o ATLAS o leva ao ARQUITETO): " + " ".join(achados))


def portas_da_pasta(destino: Path) -> list[str]:
    """As portas que a VERSAO da pasta diz (vazio numa instalação de antes delas)."""
    try:
        valor = json.loads((destino / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("portas")
    except (OSError, ValueError, AttributeError):
        return []
    return [x for x in valor if isinstance(x, str)] if isinstance(valor, list) else []


def conferir_as_portas(pedido: str, programa: str, atualizar: bool, destino: Path) -> list[str]:
    """As portas do produto: as pedidas, ou (na atualização) as que a pasta já tem, ou só a do programa de agentes. Recusa a que ainda não existe."""
    portas = [x.strip() for x in pedido.split(",") if x.strip()] if pedido else (portas_da_pasta(destino) if atualizar else []) or list(dict.fromkeys([programa, *PORTAS_PADRAO]))
    for porta in portas:
        if porta in PORTAS_QUE_VEM_DEPOIS:
            erro(f"a porta '{porta}' ainda não existe: ela entra na etapa dela do plano. Portas prontas: {', '.join(PORTAS_QUE_EXISTEM)}.")
        if porta not in PORTAS_QUE_EXISTEM:
            erro(f"não conheço a porta '{porta}'. Portas prontas: {', '.join(PORTAS_QUE_EXISTEM)}.")
    return list(dict.fromkeys(portas))


# ---------- Etapa 1 — Codex: a porta, a configuração dele no produto e a conferência do que vem de fora ----------
def versao_do_codex() -> tuple[str, tuple[int, ...] | None]:
    """(onde está, a versão) do Codex deste computador; só roda `codex --version`. ("", None) se ele não está instalado; (caminho, None) se não disse a versão."""
    onde = shutil.which("codex") or shutil.which("codex", path=caminho_de_busca_do_terminal())
    if not onde:
        return "", None
    try:
        feito = subprocess.run([onde, "--version"], capture_output=True, text=True, encoding="utf-8", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return onde, None
    achado = re.search(r"(\d+)\.(\d+)\.(\d+)", feito.stdout + feito.stderr)
    return onde, tuple(int(x) for x in achado.groups()) if achado else None


def conferir_o_codex(pediu_a_porta: bool) -> None:
    """A versão mínima. Sem o Codex instalado, só avisa (a porta fica pronta). Mais velho que o mínimo: recusa quando o dono PEDIU a porta (`--portas ...codex`);
    na instalação padrão só avisa, para não travar quem usa só o Claude Code por causa de um Codex velho que nem usa."""
    onde, versao = versao_do_codex()
    minima = ".".join(str(x) for x in VERSAO_MINIMA_DO_CODEX)
    if not onde:
        avisos.append(f"Não achei o Codex neste computador: a porta dele ficou pronta; instale o Codex {minima} ou mais novo para usá-la.")
    elif versao is None:
        avisos.append(f"O Codex ({onde}) não disse a versão: confira que é a {minima} ou mais nova. {COMO_ATUALIZAR_O_CODEX}")
    elif versao < VERSAO_MINIMA_DO_CODEX:
        frase = f"O Codex deste computador é o {'.'.join(str(x) for x in versao)} e o Delta-11 foi conferido na {minima}: os vigias e o servidor podem não funcionar nele. {COMO_ATUALIZAR_O_CODEX}"
        if pediu_a_porta:
            erro(frase)
        avisos.append(frase)


def trocar_modelos(valor, produto: str, python: str):
    """Troca `{{PASTA_DO_PRODUTO}}` e `{{PYTHON}}` (os modelos de porta-de-entrada/codex/) dentro de um valor lido do JSON ou do TOML."""
    if isinstance(valor, str):
        return valor.replace("{{PASTA_DO_PRODUTO}}", produto).replace("{{PYTHON}}", python)
    if isinstance(valor, list):
        return [trocar_modelos(v, produto, python) for v in valor]
    if isinstance(valor, dict):
        return {k: trocar_modelos(v, produto, python) for k, v in valor.items()}
    return valor


def codex_com_command_windows(hooks: dict, destino: Path, python: str | None = None) -> dict:
    """Junção do Windows: cada vigia do Codex ganha `commandWindows` (a linha que o Codex roda no Windows, pelo `cmd`), com o caminho inteiro do Python e do vigia em
    barras invertidas (sistemas/windows.py, `comando_do_codex_no_windows`). O `command` (com barras normais) fica: é o que o Codex lê nos outros sistemas e o que o
    instalador reconhece como vigia do Delta-11 ao juntar com o `hooks.json` do dono. FATO: https://learn.chatgpt.com/docs/hooks (`commandWindows` é um comando só do Windows)."""
    win = gaveta_do_windows()
    padrao = re.compile(r'delta-11/(?P<vigia>[\w.-]+\.py)" (?P<programa>[\w-]+)$')

    def troca(valor):
        if isinstance(valor, list):
            return [troca(v) for v in valor]
        if isinstance(valor, dict):
            novo = {k: troca(v) for k, v in valor.items()}
            achado = padrao.search(str(valor.get("command", ""))) if valor.get("type") == "command" else None
            if achado and achado["programa"] == "codex":
                novo["commandWindows"] = win.comando_do_codex_no_windows(achado["vigia"], destino, python)
            return novo
        return valor
    return troca(hooks)


def toml_de_dicionario(dado: dict, caminho: tuple = ()) -> str:
    """Escreve um dicionário como TOML (só o que a configuração do Codex usa: textos, números, booleanos, listas, tabelas e tabelas em linha). Os comentários do
    arquivo do dono não sobrevivem a isso: o instalador guarda a cópia original antes."""
    def chave(nome: str) -> str:
        return nome if re.fullmatch(r"[A-Za-z0-9_-]+", nome) else json.dumps(nome, ensure_ascii=False)

    def valor(v) -> str:
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            return repr(v)
        if isinstance(v, str):
            return json.dumps(v, ensure_ascii=False)
        if isinstance(v, (datetime.datetime, datetime.date, datetime.time)):
            return v.isoformat()
        if isinstance(v, list):
            return "[" + ", ".join(valor(x) for x in v) + "]"
        if isinstance(v, dict):
            return "{" + ", ".join(f"{chave(k)} = {valor(x)}" for k, x in v.items()) + "}"
        raise ValueError(f"valor de TOML que não sei escrever: {type(v).__name__}")
    simples = [f"{chave(k)} = {valor(v)}" for k, v in dado.items() if not isinstance(v, dict)]
    texto = "\n".join(simples)
    for k, v in dado.items():
        if isinstance(v, dict):
            texto += ("\n\n" if texto else "") + f"[{'.'.join(chave(x) for x in (*caminho, k))}]\n" + toml_de_dicionario(v, (*caminho, k))
    return texto


def juntar_dicionarios(dono: dict, nosso: dict) -> dict:
    """O que o dono já tinha, mais o nosso (o nosso vale onde os dois dizem a mesma chave)."""
    saida = dict(dono)
    for k, v in nosso.items():
        saida[k] = juntar_dicionarios(saida[k], v) if isinstance(v, dict) and isinstance(saida.get(k), dict) else v
    return saida


def guardar_copia_do_dono(destino: Path, arquivo: Path, nome: str) -> Path:
    guarda = destino / ".delta-11" / "motor" / "instrucoes-anteriores"
    guarda.mkdir(parents=True, exist_ok=True)
    novo = guarda / nome
    while novo.exists():
        novo = novo.with_name("outra-" + novo.name)
    shutil.copy2(arquivo, novo)
    return novo


def instalar_a_configuracao_do_codex(destino: Path) -> None:
    """Copia os modelos de porta-de-entrada/codex/ para `.codex/` do produto, com o caminho do produto e o Python deste computador, juntando com o que o dono já
    tinha (a cópia do que muda vai para .delta-11/motor/instrucoes-anteriores/). `.codex/` fica fora do git (tem o caminho desta pasta)."""
    modelos = MOTOR / "porta-de-entrada" / "codex"
    produto, python = destino.as_posix(), sistemas_do_motor().comando_do_python()
    pasta = destino / ".codex"
    (pasta / "agents").mkdir(parents=True, exist_ok=True)
    # hooks.json: os vigias do Delta-11 trocados, os do dono mantidos.
    nosso = trocar_modelos(json.loads((modelos / "hooks.json").read_text(encoding="utf-8")), produto, python)
    if e_windows():  # Junção do Windows: o `commandWindows` de cada vigia (no Mac e no Linux o arquivo fica como era)
        nosso = codex_com_command_windows(nosso, destino, python)
    alvo = pasta / "hooks.json"
    do_dono: dict = {}
    if alvo.is_file():
        try:
            do_dono = json.loads(alvo.read_text(encoding="utf-8"))
            if not isinstance(do_dono, dict) or not isinstance(do_dono.get("hooks", {}), dict):
                raise ValueError("formato")
        except ValueError:
            copia = guardar_copia_do_dono(destino, alvo, "codex-hooks.json")
            avisos.append(f"O .codex/hooks.json da pasta não era um JSON que eu entenda; guardei-o em {copia.relative_to(destino).as_posix()} e escrevi o do Delta-11.")
            do_dono = {}
    juntos = {k: v for k, v in do_dono.items() if k != "hooks"} | {"description": nosso["description"], "hooks": {}}
    do_dono_mantido = 0
    for evento in dict.fromkeys([*do_dono.get("hooks", {}), *nosso["hooks"]]):
        mantidos = []
        for grupo in do_dono.get("hooks", {}).get(evento, []):
            # Um grupo pode misturar vigias do motor e do dono. Trocar o grupo inteiro apagava os do dono.
            outros = [h for h in grupo.get("hooks", [])
                      if not (isinstance(h, dict) and "/.claude/hooks/delta-11/" in str(h.get("command", "")).replace("\\", "/"))]
            if outros:
                mantidos.append({**grupo, "hooks": outros})
        do_dono_mantido += len(mantidos)
        juntos["hooks"][evento] = mantidos + nosso["hooks"].get(evento, [])
    if do_dono_mantido:
        avisos.append("Mantive os vigias que a pasta já tinha em .codex/hooks.json e acrescentei os do Delta-11.")
    alvo.write_text(json.dumps(juntos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # config.toml: o do Delta-11 sozinho, ou juntado com o do dono.
    modelo_toml = (modelos / "config.toml").read_text(encoding="utf-8")
    # O programa do servidor é um texto do TOML: com as aspas e as barras invertidas do caminho do Windows, escrito como o JSON escreve (que o TOML lê igual).
    # No Mac `"{{PYTHON}}"` vira `"python3"`, o mesmo de antes.
    texto_nosso = modelo_toml.replace('"{{PYTHON}}"', json.dumps(python.strip('"'))).replace("{{PASTA_DO_PRODUTO}}", produto).replace("{{PYTHON}}", python)
    alvo = pasta / "config.toml"
    escrito = texto_nosso
    existente = alvo.read_text(encoding="utf-8") if alvo.is_file() else ""
    ja_juntado = existente.startswith(MARCA_DO_CODEX_DO_DELTA11) and "juntada" in existente.splitlines()[0]  # uma atualização: o que o dono tinha já está dentro, e a cópia original já foi guardada
    if existente:
        copia = guardar_copia_do_dono(destino, alvo, "codex-config.toml") if not ja_juntado else destino / ".delta-11" / "motor" / "instrucoes-anteriores" / "codex-config.toml"
        try:
            tomllib = leitor_de_toml()
            fundido = juntar_dicionarios(tomllib.loads(alvo.read_text(encoding="utf-8")), tomllib.loads(texto_nosso))
            escrito = MARCA_DO_CODEX_DO_DELTA11 + ": a configuração do Delta-11 juntada com a que a pasta já tinha (a cópia original está em .delta-11/motor/instrucoes-anteriores/); o --atualizar a refaz.\n" + toml_de_dicionario(fundido) + "\n"
            tomllib.loads(escrito)  # confere que o que escrevi se lê de volta
            if not ja_juntado:
                avisos.append(f"A pasta já tinha .codex/config.toml: juntei o do Delta-11 ao seu (a cópia está em {copia.relative_to(destino).as_posix()}; comentários não passam para o arquivo juntado).")
        except Exception as motivo:
            escrito = texto_nosso
            avisos.append(f"A pasta já tinha .codex/config.toml e não consegui juntá-lo ({type(motivo).__name__}); guardei o seu em {copia.relative_to(destino).as_posix()} e escrevi só o do Delta-11.")
    alvo.write_text(escrito, encoding="utf-8")
    # agents/*.toml: os 16 papéis (os arquivos do dono com outro nome ficam; um do dono com o mesmo nome vai para a pasta de cópias).
    novos = {m.name for m in (modelos / "agents").glob("*.toml")}
    for antigo in (pasta / "agents").glob("*.toml"):
        e_nosso = antigo.read_text(encoding="utf-8", errors="replace").startswith(MARCA_DO_CODEX_DO_DELTA11)
        if e_nosso and antigo.name not in novos:
            antigo.unlink()
            avisos.append(f"Tirei o agente do Codex {antigo.name}, que saiu do Delta-11.")
        elif not e_nosso and antigo.name in novos:
            copia = guardar_copia_do_dono(destino, antigo, f"codex-agente-{antigo.name}")
            avisos.append(f"A pasta tinha um agente do Codex chamado {antigo.name}; guardei-o em {copia.relative_to(destino).as_posix()} e pus o do Delta-11.")
    for modelo in sorted((modelos / "agents").glob("*.toml")):
        (pasta / "agents" / modelo.name).write_text(modelo.read_text(encoding="utf-8").replace("{{PASTA_DO_PRODUTO}}", produto).replace("{{PYTHON}}", python), encoding="utf-8")


def vigias_de_fora_que_casam_tudo() -> list[str]:
    """Vigias do dono ou do sistema (`~/.codex/hooks.json`, `/etc/codex/hooks.json`, e o `[hooks]` do `~/.codex/config.toml`) que casam com todas as ferramentas antes
    delas (PreToolUse sem filtro, ou com `*`): se devolverem outro `updatedInput`, apagam o carimbo e o servidor do Delta-11 recusa tudo. Só LÊ esses arquivos."""
    casa = carimbo_do_motor().casa()
    verdadeira = casa == Path.home()
    inicio = Path(os.environ["CODEX_HOME"]).expanduser() if verdadeira and os.environ.get("CODEX_HOME") else casa / ".codex"
    sistema = Path("/etc/codex") if verdadeira else casa / "etc-codex"
    achados = []

    def casa_tudo(grupos) -> bool:
        return isinstance(grupos, list) and any(isinstance(g, dict) and str(g.get("matcher") or "*") in ("*", ".*", ".+", "^.*$") and g.get("hooks") for g in grupos)
    for arquivo in (inicio / "hooks.json", sistema / "hooks.json"):
        try:
            if casa_tudo((json.loads(arquivo.read_text(encoding="utf-8")).get("hooks") or {}).get("PreToolUse")):
                achados.append(arquivo.as_posix())
        except (OSError, ValueError, AttributeError):
            continue
    try:
        tomllib = leitor_de_toml()
        configuracao = tomllib.loads((inicio / "config.toml").read_text(encoding="utf-8"))
        if casa_tudo((configuracao.get("hooks") or {}).get("PreToolUse")):
            achados.append((inicio / "config.toml").as_posix())
    except Exception:
        pass
    return achados


def avisar_do_codex(destino: Path, pediu_a_porta: bool) -> list[str]:
    """Tudo que o instalador confere e diz sobre o Codex; devolve os dois passos únicos do dono (o que não dá para o instalador fazer por ele)."""
    for arquivo in vigias_de_fora_que_casam_tudo():
        avisos.append(f"{arquivo} tem um vigia do Codex que casa com todas as ferramentas (PreToolUse): se ele devolver outro `updatedInput`, o carimbo do Delta-11 se perde e o "
                      "servidor recusa tudo. Confira o resultado real antes de alterar: vigias de notificação podem coexistir. Só ajuste o vigia adicional se ele de fato substituir os argumentos carimbados.")
    return ["Para usar o Codex nesta pasta, confira duas aprovações (o instalador não as concede):",
            "  1. Abrir a pasta no Codex e responder que confia nela (sem isso o Codex ignora toda a configuração do Delta-11).",
            "  2. Digitar /hooks no terminal interativo do Codex e revisar somente os vigias novos ou alterados. No chat do Orca, use Continuar no terminal: /hooks não é comando desse chat.",
            "A aprovação vale para a configuração do Codex em uso. Outra casa do Codex ou definição de vigia alterada pode pedir nova revisão. Abra uma sessão nova para conferir o aviso inicial."]


def gravar_a_impressao_digital(destino: Path) -> None:
    """A foto do que a trava protege, fora da pasta (ganchos/impressao_digital.py): o instalador é a autoridade, então cada instalação e cada atualização a regrava."""
    especificacao = importlib.util.spec_from_file_location("impressao_digital_do_delta11", MOTOR / "ganchos" / "impressao_digital.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    try:
        modulo.gravar_base(destino)
    except (ValueError, OSError, TimeoutError) as motivo:
        avisos.append(f"Não consegui gravar a impressão digital do produto ({motivo}): o aviso de mudança fora da trava não funciona até rodar `--atualizar` de novo.")


def automacao_da_pasta(destino: Path) -> bool:
    """A VERSAO da pasta está em modo de automação (`automacao: sim`)?"""
    try:
        return json.loads((destino / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("automacao") == "sim"
    except (OSError, ValueError, AttributeError):
        return False


FLUXO_DA_AUTOMACAO = Path(".github") / "workflows" / "esteira.yml"


def instalar_o_fluxo_da_automacao(destino: Path) -> list[str]:
    """No modo de automação, o modelo da esteira do repositório (esteira/esteira-automacao.yml) vai para .github/workflows/esteira.yml. Se o produto já tem
    esse arquivo (o BACK pode ter acrescentado os passos que instalam as ferramentas dele), fica como está. Devolve o que entra no commit."""
    alvo = destino / FLUXO_DA_AUTOMACAO
    if alvo.exists():
        return [FLUXO_DA_AUTOMACAO.as_posix()]
    alvo.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(MOTOR / "esteira" / "esteira-automacao.yml", alvo)
    avisos.append(f"Modo de automação: instalei o fluxo da esteira em {FLUXO_DA_AUTOMACAO.as_posix()}; a VERSAO diz `automacao: sim`, o que deixa a caixa do produto aceitar, no repositório, um produto instalado em outro sistema.")
    return [FLUXO_DA_AUTOMACAO.as_posix()]


def marcar_versao(destino: Path, atualizar: bool, programa: str, ia: str, portas: list[str] | None = None, automacao: bool = False, sem_automacao: bool = False) -> None:
    commit = rodar("git", "-C", str(FONTE_V7), "rev-parse", "--short", "HEAD").stdout.strip() or "sem-git"
    sujo = bool(rodar("git", "-C", str(FONTE_V7), "status", "--porcelain", "--", "v7").stdout.strip())
    if sujo:
        avisos.append("O motor tinha mudança não guardada no git quando instalei; a marca da versão diz isso.")
    # `sistema` é o sistema em que a pasta foi instalada (ou atualizada): serve só para comparar. O sistema de verdade é detectado a cada chamada;
    # se a pasta foi copiada para outro sistema, os dois discordam e a caixa do produto recusa, mandando rodar o instalador com --atualizar.
    marca = {"delta11": "v7", "id": id_e_chave_do_produto(destino), "motor": programa, "portas": portas or [programa], "ia": ia, "sistema": sistemas_do_motor().qual(), "motor_commit": commit, "motor_com_mudanca_nao_guardada": sujo, "fonte": str(FONTE_V7),
             "instalado_em": datetime.datetime.now().isoformat(timespec="seconds"), "atualizacao": atualizar}
    if automacao or (atualizar and automacao_da_pasta(destino) and not sem_automacao):  # só o dono, na instalação, liga o modo; a atualização o mantém (`--sem-automacao` o desliga)
        marca["automacao"] = "sim"
    (destino / ".delta-11" / "motor" / "VERSAO").write_text(json.dumps(marca, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def preparar_git(destino: Path) -> None:
    if not (destino / ".git").exists():
        rodar("git", "init", "-q", "-b", "main", pasta=destino)
    if not rodar("git", "config", "user.email", pasta=destino).stdout.strip():
        rodar("git", "config", "user.name", "Dono do produto", pasta=destino)
        rodar("git", "config", "user.email", "dono@produto.invalid", pasta=destino)
        avisos.append("O git deste computador não tem nome e e-mail; usei 'Dono do produto' só nesta pasta.")
    ignorar = destino / ".gitignore"
    atuais = ignorar.read_text(encoding="utf-8").splitlines() if ignorar.exists() else []
    # Pasta que já ignorava .delta-11/ ou .claude/: o motor e o registro precisam entrar no git (as exceções vêm antes do bloco do Delta-11).
    ignorados = [p for p in (".delta-11/motor/VERSAO", ".delta-11/luz.md", ".claude/agents/atlas.md", "CLAUDE.md", "AGENTS.md")
                 if rodar("git", "check-ignore", "-q", "--no-index", p, pasta=destino).returncode == 0]
    if ignorados and "!.delta-11/" not in atuais:
        with ignorar.open("a", encoding="utf-8") as f:
            f.write(("\n" if atuais and atuais[-1] else "") + "# Delta-11 v7: o motor e o registro entram no git\n!.delta-11/\n!.delta-11/**\n!.claude/\n!.claude/**\n!CLAUDE.md\n!AGENTS.md\n")
        avisos.append("O .gitignore desta pasta ignorava .delta-11/ ou .claude/; acrescentei as exceções para o motor entrar no git.")
        atuais = ignorar.read_text(encoding="utf-8").splitlines()
    # Depois de uma exceção (`!.delta-11/**`), o bloco do Delta-11 vem de novo inteiro: no .gitignore vale a última linha que bate.
    depois_da_excecao = atuais[max(i for i, l in enumerate(atuais) if l.startswith("!.delta-11")) + 1:] if any(l.startswith("!.delta-11") for l in atuais) else atuais
    faltam = [l for l in IGNORAR_NO_GIT if l not in depois_da_excecao]
    if faltam:
        with ignorar.open("a", encoding="utf-8") as f:
            f.write(("\n" if atuais and atuais[-1] else "") + "# Delta-11 v7: fora do git\n" + "\n".join(faltam) + "\n")
    atributos = destino / ".gitattributes"
    ja_tem = atributos.read_text(encoding="utf-8").splitlines() if atributos.exists() else []
    sem_atributo = [l for l in ATRIBUTOS_DO_GIT if l not in ja_tem]
    if sem_atributo:
        with atributos.open("a", encoding="utf-8", newline="\n") as f:
            f.write(("\n" if ja_tem and ja_tem[-1] else "") + "# Delta-11 v7: o motor com fim de linha LF em qualquer sistema\n" + "\n".join(sem_atributo) + "\n")


def guardar_no_git(destino: Path, atualizar: bool, da_esteira: list[str]) -> None:
    # Na atualização, só o motor: o trabalho em andamento no quadro não entra com a mensagem da instalação.
    caminhos = [".gitignore", ".gitattributes", "CLAUDE.md", "AGENTS.md", ".worktreeinclude", ".claude/agents", ".claude/hooks/delta-11", ".claude/settings.json",
                *da_esteira, ".delta-11/motor" if atualizar else ".delta-11"]
    for nome in ("CLAUDE.md", "AGENTS.md", ".claude/CLAUDE.md", "CLAUDE.local.md", ".claude/rules"):
        if rodar("git", "ls-files", "--error-unmatch", nome, pasta=destino).returncode == 0:
            caminhos.append(nome)  # instrução antiga que saiu do lugar: o commit registra a mudança
    if (destino / "referencias" / "COMO-USAR.md").is_file():
        caminhos.append("referencias/COMO-USAR.md")  # só o que o instalador põe; o que o dono solta ali, ele mesmo guarda
    # -f: o motor entra mesmo numa pasta que já ignorava .claude/ (o que é de fora do git continua fora pelo .gitignore do Delta-11).
    adicionado = rodar("git", "add", "-A", "-f", "--", *[c for c in caminhos if c != ".delta-11" and c != ".delta-11/motor"], pasta=destino)
    rodar("git", "reset", "-q", "--", ".claude/hooks/delta-11/vivos", ".claude/hooks/delta-11/__pycache__", ".claude/hooks/delta-11/motores/__pycache__",
          ".claude/hooks/delta-11/sistemas/__pycache__", pasta=destino)  # nunca entram
    if adicionado.returncode == 0:
        adicionado = rodar("git", "add", "-A", "--", ".delta-11/motor" if atualizar else ".delta-11", pasta=destino)
    if adicionado.returncode != 0:
        erro(f"o git não aceitou os arquivos instalados: {adicionado.stderr.strip()}")
    if rodar("git", "diff", "--cached", "--quiet", "--", *caminhos, pasta=destino).returncode != 0:
        feito = rodar("git", "commit", "-q", "-m", ("Delta-11 v7 atualizado" if atualizar else "Delta-11 v7 instalado") + "\n\nDelta-11: instalado", "--", *caminhos, pasta=destino)
        if feito.returncode != 0:
            erro(f"o git não guardou a instalação: {feito.stderr.strip()}")


# ----------------------------------------------------------------------------------------------------------------------------
# Etapa 3W — Windows direto: o que o instalador faz só no Windows (o Mac e o Linux não passam por nada daqui)
# ----------------------------------------------------------------------------------------------------------------------------
NODE_MINIMO_DO_CERCADO = (22, 12, 0)
CLAUDE_CODE_MINIMO_NO_WINDOWS = (2, 1, 310)
FERRAMENTAS_DO_TERMINAL = ("Bash", "PowerShell")
SERVIDOR_NO_CLAUDE_CODE = "mcp__delta11__*"
NOME_DO_SERVIDOR_NO_CLAUDE_CODE = "delta11"


def e_windows() -> bool:
    return platform.system() == "Windows"


def gaveta_do_windows():
    """A gaveta do Windows (sistemas/windows.py), carregada pelo caminho."""
    especificacao = importlib.util.spec_from_file_location("sistemas_windows", MOTOR / "sistemas" / "windows.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def partir_a_lista_de_ferramentas(texto: str) -> list[str]:
    """`Read, Bash, Agent(a, b)` -> ['Read', 'Bash', 'Agent(a, b)']: a vírgula dentro de parênteses não separa."""
    itens, fundo, atual = [], 0, ""
    for letra in texto:
        if letra == "(":
            fundo += 1
        elif letra == ")":
            fundo -= 1
        if letra == "," and fundo == 0:
            itens.append(atual.strip())
            atual = ""
        else:
            atual += letra
    if atual.strip():
        itens.append(atual.strip())
    return itens


def agente_para_o_windows(texto: str) -> str:
    """A página de um agente para o Claude Code no Windows: `Bash` e `PowerShell` saem da lista de ferramentas (a lista é de permitidas) e,
    se o papel tinha terminal, `mcp__delta11__*` entra no lugar (o terminal do servidor do Delta-11, dentro do cercado). Quem não tinha
    terminal fica como estava."""
    linhas = texto.split("\n")
    for posicao, linha in enumerate(linhas):
        if not linha.startswith("tools: "):
            continue
        itens = partir_a_lista_de_ferramentas(linha[len("tools: "):])
        tinha_terminal = any(i in FERRAMENTAS_DO_TERMINAL for i in itens)
        itens = [i for i in itens if i not in FERRAMENTAS_DO_TERMINAL]
        if tinha_terminal and SERVIDOR_NO_CLAUDE_CODE not in itens:
            itens.append(SERVIDOR_NO_CLAUDE_CODE)
        linhas[posicao] = "tools: " + ", ".join(itens)
        break
    return "\n".join(linhas)


def ganchos_para_o_windows(ganchos: dict, destino: Path, python: str | None = None) -> dict:
    """Cada vigia da configuração em forma de argumentos (`command` = o Python, `args` = o vigia e o programa dito; sem shell, sem `$CLAUDE_PROJECT_DIR`, sem
    Git Bash): o caminho com espaço, acento ou barra invertida passa inteiro (https://code.claude.com/docs/en/hooks, "Exec form and shell form")."""
    win = gaveta_do_windows()
    padrao = re.compile(r'^python3 -B "\$CLAUDE_PROJECT_DIR"/\.claude/hooks/delta-11/(?P<vigia>[\w.-]+\.py) (?P<programa>[\w-]+)$')
    pronto = {}
    for evento, grupos in ganchos.items():
        novos = []
        for grupo in grupos:
            copia = json.loads(json.dumps(grupo))
            for gancho in copia.get("hooks", []):
                achado = padrao.match(gancho.get("command", ""))
                if achado:
                    gancho["command"], gancho["args"] = win.vigia_em_forma_de_argumentos(achado["programa"], achado["vigia"], destino, python=python)
            novos.append(copia)
        pronto[evento] = novos
    return pronto


def versao_do_texto(texto: str) -> tuple[int, ...]:
    achado = re.search(r"(\d+)\.(\d+)\.(\d+)", texto or "")
    return tuple(int(x) for x in achado.groups()) if achado else ()


def outros_usuarios_com_o_cercado(pasta_dos_usuarios: Path, usuario_de_agora: str) -> list[str]:
    """O `#834`: a conta do cercado é uma por computador. Devolve os outros usuários do Windows que têm o pacote do cercado instalado."""
    achados = []
    if not pasta_dos_usuarios.is_dir():
        return achados
    for usuario in sorted(pasta_dos_usuarios.iterdir()):
        if usuario.name.lower() in (usuario_de_agora.lower(), "public", "default", "default user", "all users"):
            continue
        if (usuario / "AppData" / "Roaming" / "npm" / "node_modules" / "@anthropic-ai" / "sandbox-runtime").is_dir():
            achados.append(usuario.name)
    return achados


def conferir_o_windows(perguntar=input, rodar_programa=None) -> None:
    """O Windows pode receber o Delta-11 se o cercado de verdade funciona: confere o Node, o Claude Code e o cercado, pede cada permissão com
    uma frase simples, e faz o teste de verdade (gravar em `.git` e ler um lugar proibido de dentro do cercado têm de falhar). Recusa antes de
    mexer na pasta se algo não passar."""
    win = gaveta_do_windows()
    rodar_programa = rodar_programa or (lambda argv, tempo=120: subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=tempo))
    node = shutil.which("node")
    if not node:
        erro("falta o Node.js (o programa que o cercado usa). Instale a versão 22.12 ou mais nova em nodejs.org e rode o instalador de novo.")
    if versao_do_texto(rodar_programa([node, "--version"]).stdout) < NODE_MINIMO_DO_CERCADO:
        erro("o Node.js deste computador é velho para o cercado: instale a versão 22.12 ou mais nova em nodejs.org e rode o instalador de novo.")
    claude = shutil.which("claude")
    if claude and versao_do_texto(rodar_programa([claude, "--version"]).stdout) < CLAUDE_CODE_MINIMO_NO_WINDOWS:
        erro("o Claude Code deste computador é velho para o Delta-11: atualize para a versão 2.1.310 ou mais nova e rode o instalador de novo.")
    if win.programa_do_cercado() is None:
        if perguntar("O Delta-11 precisa instalar o cercado da Anthropic (um programa que impede os agentes de mexer no que não é deles). Posso instalar? [s/n] ").strip().lower() not in ("s", "sim"):
            erro("sem o cercado o Delta-11 não instala neste computador.")
        feito = rodar_programa(["npm", "install", "-g", f"@anthropic-ai/sandbox-runtime@{win.VERSAO_DO_CERCADO}"], 600)
        if feito.returncode != 0 or win.programa_do_cercado() is None:
            erro(f"não consegui instalar o cercado: {feito.stderr.strip()[-300:]}")
    resultados = [("o teste de verdade do cercado, feito de verdade uma vez por este pulso", True, "")] if cercado_ja_provado() else win.teste_de_verdade_do_cercado(json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8")))
    if not all(passou for _, passou, _ in resultados):
        if perguntar("O Windows vai pedir a sua senha de dono do computador uma vez, para criar a conta do cercado (a conta onde os agentes trabalham, sem acesso às suas senhas). Posso pedir? [s/n] ").strip().lower() not in ("s", "sim"):
            erro("sem a autorização do dono do computador o Delta-11 não instala aqui.")
        programa = win.programa_do_cercado()
        feito = rodar_programa([*programa, "windows-install", "--skip-profile-grant"], 600)
        if feito.returncode != 0:
            erro(f"o Windows não liberou a conta do cercado: {(feito.stdout + feito.stderr).strip()[-300:]}")
        resultados = win.teste_de_verdade_do_cercado(json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8")))
    falhou = [o_que for o_que, passou, _ in resultados if not passou]
    if falhou:
        erro("o cercado deste computador não segurou o teste de verdade (" + "; ".join(falhou) + "): o Delta-11 não instala com um cercado que não funciona.")
    outros = outros_usuarios_com_o_cercado(Path(os.environ.get("SystemDrive", "C:") + "/Users"), os.environ.get("USERNAME", ""))
    if outros:
        avisos.append(f"Outro usuário deste computador ({', '.join(outros)}) também tem o cercado; a conta dele é uma só por computador. O Delta-11 é de um dono por computador.")


def preparar_o_windows(destino: Path) -> None:
    """Depois da instalação, só no Windows: o temporário e os caches fora do git, e o servidor do Delta-11 ligado ao Claude Code (o terminal
    dos papéis). A ligação do carimbo pelo vigia vem na junção com a Etapa 1."""
    win = gaveta_do_windows()
    exclusao = destino / ".git" / "info" / "exclude"
    if exclusao.parent.is_dir():
        atual = exclusao.read_text(encoding="utf-8") if exclusao.exists() else ""
        if win.PASTA_TEMPORARIA not in atual:
            exclusao.write_text(atual + ("" if atual.endswith("\n") or not atual else "\n") + win.PASTA_TEMPORARIA + "/\n", encoding="utf-8")
    (destino / win.PASTA_TEMPORARIA).mkdir(exist_ok=True)
    mcp = ler_json(destino / ".mcp.json")
    servidores = dict(mcp.get("mcpServers") or {})
    servidores["delta11"] = {"command": win.comando_do_python().strip('"'), "args": ["-I", "-B", win.como_windows(destino / ".claude" / "hooks" / "delta-11" / "servidor-mcp.py"), "--carimbo"]}
    mcp["mcpServers"] = servidores
    (destino / ".mcp.json").write_text(json.dumps(mcp, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def recusar_sistema_sem_caixa() -> None:
    """Só o Mac, o Linux e o Windows têm cercado. No Windows (Etapa 3W) o cercado é o do Delta-11, conferido por
    `conferir_o_windows`; outro sistema recusa antes de mexer em qualquer coisa."""
    if platform.system() not in ("Darwin", "Linux", "Windows"):
        erro("o v7 não roda neste sistema: ele roda no Mac, no Linux e no Windows. Neste computador, continue no Delta-11 v6.4.1 "
             "(`bash novo-projeto.sh <pasta>`, na pasta da Formação).")


# ---------- Etapa 2 — Kimi Code ----------
# A porta do Kimi Code: as páginas dos papéis e o mcp.json no produto (.kimi-code/), os dois atalhos na raiz, e a casa do Delta-11 para o Kimi
# (~/.delta-11/kimi: o vigia e o config.toml, que é a JUNÇÃO do que o dono já tinha com o do Delta-11; o login do Kimi que estiver lá nunca é lido nem apagado).
# O Kimi não é um `--motor`: os ganchos do produto continuam sendo os do Claude Code; o Kimi entra pela porta e tem os próprios, na casa dele.
PORTAS_QUE_EXISTEM = (*PORTAS_QUE_EXISTEM, "kimi")
PORTAS_QUE_VEM_DEPOIS = tuple(p for p in PORTAS_QUE_VEM_DEPOIS if p != "kimi")
PROGRAMAS_QUE_SO_ENTRAM_COMO_PORTA = ("kimi",)
PORTA_DO_KIMI = MOTOR / "porta-de-entrada" / "kimi"
VERSAO_MINIMA_DO_KIMI = "2.6.3"


def casa_do_kimi() -> Path:
    """A casa do Delta-11 para o Kimi (KIMI_CODE_HOME dos atalhos): ~/.delta-11/kimi (num pulso, a casa de mentira)."""
    return carimbo_do_motor().casa() / ".delta-11" / "kimi"


def conferir_a_casa_do_kimi() -> str:
    """Junta o config.toml da casa do Kimi com o do Delta-11 e devolve o texto novo, SEM gravar: se o arquivo do dono não deixa a junção fazer-se
    com segurança, a instalação para aqui, antes de mexer em qualquer coisa."""
    especificacao = importlib.util.spec_from_file_location("config_do_kimi", MOTOR / "ferramentas" / "config_do_kimi.py")
    juncao = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(juncao)
    existente = casa_do_kimi() / "config.toml"
    vigia = f'{sistemas_do_motor().comando_do_python()} -I -B "{casa_do_kimi() / "vigia.py"}"'
    try:
        # newline="": o fim de linha do dono (LF ou CRLF) chega como está; a junção o mantém.
        with open(existente, encoding="utf-8", newline="") as arquivo:
            do_dono = arquivo.read()
    except FileNotFoundError:
        do_dono = ""
    except (OSError, UnicodeDecodeError) as motivo:
        erro(f"não consegui ler o config.toml da casa do Kimi ({existente}): {motivo}")
    try:
        return juncao.juntar(do_dono, (PORTA_DO_KIMI / "config-modelo.toml").read_text(encoding="utf-8"), vigia)
    except juncao.ConfigRecusada as recusa:
        erro(f"{recusa} ({existente})")
    return ""


def instalar_a_porta_do_kimi(destino: Path, config_pronta: str) -> list[str]:
    """Põe a porta do Kimi no produto e na casa dele. Devolve o que entra no commit do produto."""
    paginas = destino / ".kimi-code" / "agents"
    paginas.mkdir(parents=True, exist_ok=True)
    novas = {p.name for p in (PORTA_DO_KIMI / "agents").glob("*.md")}
    for velha in paginas.glob("*.md"):
        if velha.name not in novas:
            velha.unlink()  # página de um papel que o motor não tem mais
    for pagina in sorted((PORTA_DO_KIMI / "agents").glob("*.md")):
        escrever_com_lf((paginas / pagina.name), pagina.read_text(encoding="utf-8"))
    # O mcp.json: os servidores do Delta-11 (um por papel) com o programa de Python deste sistema; o que o dono já tinha de outros servidores fica.
    do_motor = json.loads((PORTA_DO_KIMI / "mcp.json").read_text(encoding="utf-8"))
    python = sistemas_do_motor().comando_do_python().strip('"')  # Etapa 3W: o `command` é UM programa, sem as aspas que o Windows põe quando o caminho tem espaço
    for servidor in do_motor["mcpServers"].values():
        servidor["command"] = python
    alvo = destino / ".kimi-code" / "mcp.json"
    do_dono = {}
    if alvo.is_file():
        try:
            lido = json.loads(alvo.read_text(encoding="utf-8"))
            do_dono = {nome: valor for nome, valor in (lido.get("mcpServers") or {}).items() if not nome.startswith("delta11-")}
        except (ValueError, AttributeError):
            avisos.append("O .kimi-code/mcp.json da pasta não era um JSON válido; troquei pelo do Delta-11 (o antigo fica no histórico do git, se estava guardado).")
    escrever_com_lf(alvo, json.dumps({"mcpServers": {**do_dono, **do_motor["mcpServers"]}}, ensure_ascii=False, indent=2) + "\n")
    for atalho in ("delta11-kimi", "delta11-kimi.cmd"):
        shutil.copyfile(PORTA_DO_KIMI / atalho, destino / atalho)  # em bytes: o .cmd fica com CRLF
        (destino / atalho).chmod(0o755 if atalho == "delta11-kimi" else 0o644)
    casa = casa_do_kimi()
    primeira_vez = not (casa / "config.toml").is_file()
    casa.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PORTA_DO_KIMI / "vigia.py", casa / "vigia.py")
    (casa / "vigia.py").chmod(0o644)
    temporario = casa / "config.toml.novo-do-delta-11"
    with open(temporario, "w", encoding="utf-8", newline="") as arquivo:
        arquivo.write(config_pronta)
    os.replace(temporario, casa / "config.toml")  # troca inteira: nunca fica um config.toml pela metade
    if primeira_vez:
        avisos.append(f"Criei a casa do Delta-11 para o Kimi Code em {casa}. O Kimi guarda o login dentro dela, uma vez por computador: pela assinatura, "
                      f"`KIMI_CODE_HOME={casa} kimi login`; pela chave da API da Moonshot, abra o atalho `delta11-kimi`, digite `/login` e escolha "
                      f"\"Kimi Platform (API key · platform.kimi.ai)\" (a chave fica nessa casa, fora dos produtos, onde o terminal dos agentes não lê); "
                      f"depois, é só abrir o atalho `delta11-kimi` da pasta do produto (o Kimi precisa estar na versão {VERSAO_MINIMA_DO_KIMI} ou mais nova: `kimi upgrade`).")
    avisos.append("O Kimi Code não tem caixa de areia: a proteção dele é a trava (o vigia, o servidor de cada papel) e as ferramentas nativas desligadas, "
                  "e quem o abre fora do atalho `delta11-kimi` abre sem trava.")
    return [".kimi-code", "delta11-kimi", "delta11-kimi.cmd"]


# Etapa 3-nova — o Linux sai. O Delta-11 v7 roda no Mac e no Windows (direto, fora do WSL). Num Linux, no WSL1 ou no WSL2 o instalador recusa, antes de mexer
# em qualquer coisa. A recusa vale só para INSTALAR: a automação do repositório (esteira-automacao.yml) roda numa máquina Linux do GitHub, mas não chama este
# programa; ela roda `sh esteira --automacao` num produto que o dono instalou no Mac, e isso segue como está.
FRASE_DO_LINUX = "o Delta-11 v7 roda no Mac e no Windows; neste computador (Linux), ele não instala."
FRASE_DO_WSL = ("o Delta-11 v7 roda no Mac e no Windows; neste computador (WSL{versao}), ele não instala. No Windows, o Delta-11 roda direto no Windows, "
                "fora do WSL: instale e abra o produto pelo Windows, não por dentro do WSL.")


def recusar_linux_e_wsl() -> None:
    """Recusa o Linux, o WSL1 e o WSL2 com uma frase simples, antes de mexer em qualquer coisa. Não toca no Windows nem no Mac."""
    sistema = sistemas_do_motor().qual()
    if sistema == "linux":
        erro(FRASE_DO_LINUX)
    if sistema in ("wsl1", "wsl2"):
        erro(FRASE_DO_WSL.format(versao=sistema[-1]))
# ---------- Etapa 4 — Kilo ----------
# A porta do Kilo Code: as páginas dos papéis (cada uma com o modelo da IA do produto), o kilo.jsonc e o plugin da trava em .kilo/, e os dois atalhos na raiz.
# O login do Kilo e a chave da IA são do dono e moram na casa do Kilo (~/.local/share/kilo): o instalador nunca os lê nem os escreve. O Kilo não é um `--motor`:
# os ganchos do produto continuam sendo os do Claude Code; o Kilo entra pela porta e tem o plugin dele, dentro do produto.
PORTAS_QUE_EXISTEM = (*PORTAS_QUE_EXISTEM, "kilo")
PORTAS_QUE_VEM_DEPOIS = tuple(p for p in PORTAS_QUE_VEM_DEPOIS if p != "kilo")
PORTA_DO_KILO = MOTOR / "porta-de-entrada" / "kilo"
VERSAO_MINIMA_DO_KILO = (7, 8, 27)  # a do código lido (tag v7.8.27): o plugin, o `task` e o servidor de cada papel foram conferidos nela
COMO_ATUALIZAR_O_KILO = "Atualizar o Kilo é do dono: `kilo upgrade` (ou `npm install -g @kilocode/cli@latest`, se foi pelo npm); depois `kilo --version` tem de dizer 7.8.27 ou mais."
MARCA_DAS_PAGINAS_DO_KILO = "## Neste programa (Kilo Code)"  # só as páginas que o motor gerou têm esta seção: o instalador só troca ou apaga o que é dele


def porta_do_kilo():
    """O gerador do Kilo (ferramentas/porta_do_kilo.py), carregado pelo caminho: as funções do modelo da IA e da página moram nele."""
    especificacao = importlib.util.spec_from_file_location("porta_do_kilo", MOTOR / "ferramentas" / "porta_do_kilo.py")
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def versao_do_kilo() -> tuple[str, tuple[int, ...] | None]:
    """(onde está, a versão) do Kilo deste computador; só roda `kilo --version`. ("", None) se ele não está instalado; (caminho, None) se não disse a versão."""
    onde = shutil.which("kilo") or shutil.which("kilo", path=caminho_de_busca_do_terminal())
    if not onde:
        return "", None
    try:
        feito = subprocess.run([onde, "--version"], capture_output=True, text=True, encoding="utf-8", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return onde, None
    achado = re.search(r"(\d+)\.(\d+)\.(\d+)", feito.stdout + feito.stderr)
    return onde, tuple(int(x) for x in achado.groups()) if achado else None


def conferir_o_kilo(pediu_a_porta: bool) -> None:
    """A versão mínima, como a do Codex: sem o Kilo instalado, só avisa (a porta fica pronta); mais velho que o mínimo, recusa quando o dono PEDIU a porta e, na
    instalação padrão, só avisa (quem usa só o Claude Code não é travado por um Kilo velho que nem usa)."""
    onde, versao = versao_do_kilo()
    minima = ".".join(str(x) for x in VERSAO_MINIMA_DO_KILO)
    if not onde:
        avisos.append(f"Não achei o Kilo Code (o comando `kilo`) neste computador: a porta dele ficou pronta; instale o Kilo {minima} ou mais novo para usá-la.")
    elif versao is None:
        avisos.append(f"O Kilo ({onde}) não disse a versão: confira que é a {minima} ou mais nova. {COMO_ATUALIZAR_O_KILO}")
    elif versao < VERSAO_MINIMA_DO_KILO:
        frase = (f"O Kilo deste computador é o {'.'.join(str(x) for x in versao)} e o Delta-11 foi conferido na {minima}: o plugin e o `task` podem não funcionar nele. "
                 f"{COMO_ATUALIZAR_O_KILO}")
        if pediu_a_porta:
            erro(frase)
        avisos.append(frase)


def instalar_a_porta_do_kilo(destino: Path, ia: str) -> list[str]:
    """Põe a porta do Kilo no produto: as páginas (com o modelo da IA `ia`), o kilo.jsonc e o plugin em `.kilo/`, e os atalhos na raiz. O que o dono já tinha com o mesmo nome
    é guardado antes de ser trocado; as páginas dele com outro nome ficam. Devolve o que entra no commit do produto."""
    modulo = porta_do_kilo()
    python = sistemas_do_motor().comando_do_python().strip('"')  # Etapa 3W: o `command` e o programa do plugin são UM programa, não uma linha de shell (no Windows, com espaço no caminho, vêm entre aspas)
    paginas = destino / ".kilo" / "agents"
    paginas.mkdir(parents=True, exist_ok=True)
    novas = {p.name for p in (PORTA_DO_KILO / "agents").glob("*.md")}
    for velha in paginas.glob("*.md"):
        if velha.name not in novas and MARCA_DAS_PAGINAS_DO_KILO in velha.read_text(encoding="utf-8", errors="replace"):
            velha.unlink()  # página de um papel que o motor não tem mais
    for pagina in sorted((PORTA_DO_KILO / "agents").glob("*.md")):
        alvo = paginas / pagina.name
        if alvo.is_file() and MARCA_DAS_PAGINAS_DO_KILO not in alvo.read_text(encoding="utf-8", errors="replace"):
            guardada = guardar_copia_do_dono(destino, alvo, f"kilo-agente-{alvo.name}")
            avisos.append(f"A pasta já tinha um agente do Kilo chamado {alvo.name}; guardei a cópia em {guardada.relative_to(destino)} e pus o do Delta-11.")
        escrever_com_lf(alvo, pagina.read_text(encoding="utf-8"))
    perfis = porta_do_kilo_dos_perfis()
    com_modelo = modulo.aplicar_a_ia(paginas, MOTOR / "agentes", ia, perfis)
    if ia != "claude" and not com_modelo:
        avisos.append(f"O perfil de IA '{ia}' não tem fornecedor no Kilo: os papéis ficam com o modelo que o dono escolheu dentro do Kilo.")
    configuracao = destino / ".kilo" / "kilo.jsonc"
    texto_da_configuracao = (PORTA_DO_KILO / "kilo.jsonc").read_text(encoding="utf-8")
    if configuracao.is_file() and not configuracao.read_text(encoding="utf-8", errors="replace").startswith(modulo.INICIO_DO_ARQUIVO):
        guardada = guardar_copia_do_dono(destino, configuracao, "kilo.jsonc")
        avisos.append(f"A pasta já tinha um .kilo/kilo.jsonc que não era do Delta-11; guardei a cópia em {guardada.relative_to(destino)}. O Kilo junta os arquivos de configuração da pasta: "
                      "o que estava lá e não aparece no do Delta-11 você refaz a partir da cópia.")
    comeco, corpo = texto_da_configuracao.split("\n", 1)
    do_motor = json.loads(corpo)
    for servidor in do_motor["mcp"].values():
        servidor["command"][0] = python
    escrever_com_lf(configuracao, comeco + "\n" + json.dumps(do_motor, ensure_ascii=False, indent=2) + "\n")
    plugins = destino / ".kilo" / "plugins"
    plugins.mkdir(parents=True, exist_ok=True)
    plugin = (PORTA_DO_KILO / "delta11-trava.js").read_text(encoding="utf-8")
    escrever_com_lf((plugins / "delta11-trava.js"), plugin.replace("{{PYTHON}}", json.dumps(python)[1:-1]))  # o texto de dentro das aspas de um texto do JavaScript
    for atalho in ("delta11-kilo", "delta11-kilo.cmd"):
        shutil.copyfile(PORTA_DO_KILO / atalho, destino / atalho)  # em bytes: o .cmd fica com CRLF
        (destino / atalho).chmod(0o755 if atalho == "delta11-kilo" else 0o644)
    return [".kilo/agents", ".kilo/kilo.jsonc", ".kilo/plugins/delta11-trava.js", "delta11-kilo", "delta11-kilo.cmd"]


def porta_do_kilo_dos_perfis() -> dict:
    """Os perfis de IA (agentes/perfis-de-ia.json), os mesmos do `--ia` do Claude Code: o Kilo lê deles o fornecedor e os nomes dos modelos."""
    return perfil_de_ia().carregar_perfis()


def passos_do_kilo(ia: str) -> list[str]:
    """O que só o dono faz, uma vez, para o Kilo abrir este produto: o que o instalador não pode fazer por ele (instalar o programa, entrar com a conta e a chave)."""
    onde, versao = versao_do_kilo()
    minima = ".".join(str(x) for x in VERSAO_MINIMA_DO_KILO)
    perfil = porta_do_kilo_dos_perfis().get(ia) or {}
    fornecedor = perfil.get("fornecedor_no_kilo", "")
    passos = ["Para abrir pelo Kilo Code: rode o atalho `delta11-kilo` desta pasta (no Windows, `delta11-kilo.cmd`). O `kilo` solto também lê a trava do produto, mas sem o atalho "
              "o ATLAS não liga o CRONOS em segundo plano e o prompt pode levar as instruções pessoais do dono."]
    do_dono = []
    if not onde or versao is None or versao < VERSAO_MINIMA_DO_KILO:
        do_dono.append(f"Instale o Kilo Code {minima} ou mais novo (`npm install -g @kilocode/cli`).")
    do_dono.append("Abra o atalho `delta11-kilo`, digite `/connect` e escolha " + (perfil.get("nome", fornecedor) if fornecedor else "a IA que vai usar") + ", e cole a chave dela"
                   + (f" (ou, fora do Kilo: `kilo auth login -p {fornecedor}`)" if fornecedor else "") + ". A chave fica na casa do Kilo, nunca no produto.")
    passos += [f"  {n}. (só o dono{', uma vez' if 'connect' in p else ''}) {p}" for n, p in enumerate(do_dono, 1)]
    return passos


# ---------- Etapa 5 — a porta do MiniMax (o Codex com o MiniMax como cérebro) ----------
# O MiniMax direto, sem o Claude Code e sem o Kilo: o programa é o Codex, que aceita o MiniMax como fornecedor (`model_provider`). Como o fornecedor não pode vir do
# `.codex/config.toml` do produto, o atalho abre o `codex` com um CODEX_HOME próprio, a casa ~/.delta-11/codex-minimax: o config.toml dela (a JUNÇÃO do que o Codex já gravou
# ali, como a confiança nas pastas, com o bloco do Delta-11) e o `ajudante-do-cofre.txt` (o Python e o caminho do chave-do-cofre.py deste motor: o atalho vai para o git
# do produto e não leva caminho desta máquina). A chave NUNCA vai para a casa nem para o produto: o atalho a tira do arquivo de chaves na hora. O resto é a porta do Codex.
PORTAS_QUE_EXISTEM = (*PORTAS_QUE_EXISTEM, "minimax")
PORTA_DO_MINIMAX = MOTOR / "porta-de-entrada" / "minimax"
ATALHOS_DO_MINIMAX = ("delta11-minimax", "delta11-minimax.cmd")


def escrever_com_lf(caminho: Path, texto: str) -> None:
    """Grava o texto com o fim de linha LF em qualquer sistema (no Windows, o padrão seria CRLF). É o `write_text(..., newline="\\n")`, que só existe
    a partir do Python 3.10: o `python3` que vem no Mac é o 3.9."""
    with open(caminho, "w", encoding="utf-8", newline="\n") as arquivo:
        arquivo.write(texto)


def leitor_de_toml():
    """O leitor de TOML: o `tomllib` do Python 3.11 ou mais; no 3.9 e no 3.10 (o `python3` que vem no Mac é o 3.9), o `tomli` de ferramentas/bibliotecas-de-terceiros/,
    a mesma biblioteca antes de entrar no Python."""
    try:
        import tomllib
    except ModuleNotFoundError:
        terceiros = str(MOTOR / "ferramentas" / "bibliotecas-de-terceiros")
        if terceiros not in sys.path:
            sys.path.insert(0, terceiros)
        import tomli as tomllib
    return tomllib


def casa_do_minimax() -> Path:
    """A casa do Delta-11 para o Codex com o MiniMax (CODEX_HOME do atalho): ~/.delta-11/codex-minimax (num pulso, a casa de mentira)."""
    return carimbo_do_motor().casa() / ".delta-11" / "codex-minimax"


def conferir_a_casa_do_minimax() -> str:
    """Junta o config.toml da casa do MiniMax com o bloco do Delta-11 e devolve o texto novo, SEM gravar: se o arquivo não deixa a junção fazer-se com segurança,
    a instalação para aqui, antes de mexer em qualquer coisa."""
    especificacao = importlib.util.spec_from_file_location("config_do_minimax", MOTOR / "ferramentas" / "config_do_minimax.py")
    juncao = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(juncao)
    existente = casa_do_minimax() / "config.toml"
    try:
        # newline="": o fim de linha que já havia (LF ou CRLF) chega como está; a junção o mantém.
        with open(existente, encoding="utf-8", newline="") as arquivo:
            do_dono = arquivo.read()
    except FileNotFoundError:
        do_dono = ""
    except (OSError, UnicodeDecodeError) as motivo:
        erro(f"não consegui ler o config.toml da casa do MiniMax ({existente}): {motivo}")
    try:
        return juncao.juntar(do_dono)
    except juncao.ConfigRecusada as recusa:
        erro(f"{recusa} ({existente})")
    return ""


def instalar_a_porta_do_minimax(destino: Path, config_pronta: str) -> list[str]:
    """Põe os atalhos do MiniMax na raiz do produto e cria ou junta a casa dele. Devolve o que entra no commit do produto."""
    for atalho in ATALHOS_DO_MINIMAX:
        shutil.copyfile(PORTA_DO_MINIMAX / atalho, destino / atalho)  # em bytes: o .cmd fica com CRLF
        (destino / atalho).chmod(0o755 if atalho == "delta11-minimax" else 0o644)
    casa = casa_do_minimax()
    primeira_vez = not (casa / "config.toml").is_file()
    casa.mkdir(parents=True, exist_ok=True)
    temporario = casa / "config.toml.novo-do-delta-11"
    with open(temporario, "w", encoding="utf-8", newline="") as arquivo:
        arquivo.write(config_pronta)
    os.replace(temporario, casa / "config.toml")  # troca inteira: nunca fica um config.toml pela metade
    python = sistemas_do_motor().comando_do_python().strip('"')  # a linha 1 é UM programa, sem as aspas que o Windows põe quando o caminho tem espaço
    ajudante = casa / "ajudante-do-cofre.txt"
    with open(casa / "ajudante-do-cofre.txt.novo-do-delta-11", "w", encoding="utf-8", newline="\n") as arquivo:
        arquivo.write(f"{python}\n{MOTOR / 'ferramentas' / 'chave-do-cofre.py'}\n")  # só o Python e o caminho do ajudante: nunca a chave
    os.replace(casa / "ajudante-do-cofre.txt.novo-do-delta-11", ajudante)
    if primeira_vez:
        avisos.append(f"Criei a casa do Delta-11 para o MiniMax em {casa}: o Codex guarda nela a confiança nas pastas e a aprovação dos vigias, à parte da casa do Codex normal.")
    return [*ATALHOS_DO_MINIMAX]


def passos_do_minimax(ia: str) -> list[str]:
    """O que só o dono faz para abrir o produto pelo MiniMax (o que o instalador não pode fazer por ele), e o aviso de que a IA do produto não é a do MiniMax."""
    perfis = perfil_de_ia().carregar_perfis()
    entrada = (perfis.get(ia) or {}).get("entrada_do_cofre", "") if ia.startswith("minimax") else ""
    python = sistemas_do_motor().comando_do_python()  # no Windows, `python3` abre a loja da Microsoft: o caminho do Python desta instalação
    entradas = f"{entrada}" if entrada else "ASSINATURA_MINIMAX (a assinatura, o M Plan) ou API_MINIMAX (a chave paga por uso)"
    passos = ["Para abrir pelo MiniMax (o Codex com o MiniMax como cérebro): rode o atalho `delta11-minimax` desta pasta (no Windows, `delta11-minimax.cmd`); o `codex` solto "
              "abre com a configuração pessoal do dono, sem o MiniMax. Só na primeira vez (o instalador não pode fazer por você):",
              "  1. Abrir o atalho e responder que confia na pasta (a casa do MiniMax guarda isso à parte: o que você já confirmou no Codex normal não vale aqui).",
              "  2. Digitar /hooks e aprovar os vigias que aparecem como novos.",
              f"  3. Ter a chave do MiniMax no arquivo ~/.delta-11/chaves-das-ias.env, numa linha {entrada or 'ENTRADA'}=a-sua-chave"
              f" (ou guardá-la com `{python} {MOTOR / 'ferramentas' / 'chave-do-cofre.py'} --guardar {entrada or 'ENTRADA'}`). A entrada é: {entradas}."]
    if not ia.startswith("minimax"):
        passos.append(f"  Atenção: a IA deste produto é '{ia}', e o atalho só abre com minimax-assinatura ou minimax-api: troque com "
                      f"`{python} {MOTOR / 'ferramentas' / 'trocar-ia.py'} <pasta> minimax-assinatura` (ou minimax-api).")
    return passos


def main() -> int:
    for fluxo in (sys.stdout, sys.stderr):  # as frases têm acento e traço longo: a saída é UTF-8 seja qual for o idioma do sistema (no Windows, num cano, o padrão é cp1252)
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    recusar_sistema_sem_caixa()
    recusar_linux_e_wsl()  # Etapa 3-nova — o Linux sai
    if "--passar-do-v6" in args or "--ensaio" in args or "--criar-git" in args or "--guardar-copias" in args:
        # A passagem de um projeto do v6 para o v7 mora em passagem_do_v6.py; só ela entende estas opções.
        if "--passar-do-v6" not in args or "--atualizar" in args:
            print(__doc__)
            return 2
        especificacao = importlib.util.spec_from_file_location("passagem_do_v6", Path(__file__).resolve().parent / "passagem_do_v6.py")
        passagem = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(passagem)
        return passagem.executar(args, sys.modules[__name__])
    atualizar = "--atualizar" in args
    automacao = "--automacao" in args
    sem_automacao = "--sem-automacao" in args  # Etapa 3-nova — o Linux sai (a opção veio do trabalho cancelado do Linux; vale para todos os sistemas)
    args = [a for a in args if a not in ("--atualizar", "--automacao", "--sem-automacao")]
    if sem_automacao and (automacao or not atualizar):
        erro("--sem-automacao só vale junto de --atualizar, e não junto de --automacao (ele desliga o modo de automação de uma pasta que já o tinha).")
    pedidos: dict[str, str] = {}
    for opcao in OPCOES_COM_VALOR:
        if opcao in args:
            posicao = args.index(opcao)
            if posicao + 1 >= len(args) or args[posicao + 1].startswith("-"):
                print(__doc__)
                return 2
            pedidos[opcao] = args[posicao + 1]
            del args[posicao:posicao + 2]
    pedido_de_programa = pedidos.get("--motor", "")
    pedido_de_portas = pedidos.get("--portas", "")
    if len(args) != 1 or args[0].startswith("-"):
        print(__doc__)
        return 2
    destino = resolver(args[0])
    recusar_lugares_proibidos(destino)
    marca = destino / ".delta-11" / "motor" / "VERSAO"
    tem_v7 = marca.is_file() and '"delta11": "v7"' in marca.read_text(encoding="utf-8", errors="replace") \
        and (destino / ".claude" / "hooks" / "delta-11" / "agentes-instalados.txt").is_file()
    if atualizar and not tem_v7:
        erro("--atualizar só vale para pasta que já tem o v7 instalado.")
    if not atualizar and tem_v7:
        erro("esta pasta já tem o v7; para trocar pela versão nova, use --atualizar.")
    if not atualizar and (destino / ".delta-11").exists():
        erro("a pasta já tem .delta-11/ de outra versão do Delta-11 (v6 ou anterior); instale o v7 numa pasta nova.")
    # O programa de agentes é dito aqui, nunca adivinhado: o pedido, ou (na atualização) o que a pasta já tem, ou o padrão.
    programa = pedido_de_programa or (programa_instalado(destino) if atualizar else "") or PROGRAMA_PADRAO
    conhecidos = programas_do_motor()
    if programa not in conhecidos:
        erro(f"o motor ainda não sabe falar com o programa de agentes '{programa}' (os que ele conhece: {', '.join(conhecidos)}).")
    portas = conferir_as_portas(pedido_de_portas, programa, atualizar, destino)
    if programa == "kilo":  # Etapa 4 — Kilo
        erro("'kilo' não é um --motor: os ganchos do produto são os do Claude Code, e o Kilo entra pela porta (--portas), com o plugin dele dentro do produto (.kilo/plugins/).")
    if programa in PROGRAMAS_QUE_SO_ENTRAM_COMO_PORTA:  # Etapa 2 — Kimi Code
        erro(f"'{programa}' não é um --motor: os ganchos do produto são os do Claude Code, e o {programa} entra pela porta (--portas), com os ganchos dele na casa do Delta-11.")
    if not pedido_de_portas and not atualizar:  # Etapa 2 — Kimi Code: sem --portas, uma instalação nova leva todas as portas prontas
        portas = [*portas, *[p for p in PORTAS_QUE_EXISTEM if p not in portas]]
    if "minimax" in portas and "codex" not in portas:  # Etapa 5 — MiniMax: a porta dele é o Codex com o MiniMax como cérebro, e precisa da porta do Codex
        portas.insert(portas.index("minimax"), "codex")
        avisos.append("A porta 'minimax' é o Codex com o MiniMax como cérebro e precisa da porta 'codex' (os vigias, os agentes e o servidor do Delta-11 são dela): acrescentei a do Codex.")
    pediu_o_codex = bool({x.strip() for x in pedido_de_portas.split(",")} & {"codex", "minimax"})  # Etapa 5 — MiniMax: pedir a porta dele é pedir o Codex
    if "codex" in portas:  # Etapa 1 — Codex: a versão mínima, antes de qualquer mudança na pasta (a porta pedida com um Codex velho recusa sem criar nada)
        conferir_o_codex(pediu_o_codex)
    if "kilo" in portas:  # Etapa 4 — Kilo: a versão mínima, antes de qualquer mudança na pasta (a porta pedida com um Kilo velho recusa sem criar nada)
        conferir_o_kilo("kilo" in pedido_de_portas)
    # A IA do produto: a pedida, ou (na atualização) a que a pasta já tem, ou o Claude. O pedido é conferido aqui (perfil conhecido, o que o
    # gateway pede, a chave no cofre), antes de qualquer mudança na pasta.
    modulo_de_ia = perfil_de_ia()
    ia_pedida = pedidos.get("--ia", "")
    ia_da_pasta = modulo_de_ia.ia_instalada(destino) if atualizar else ""
    ia = ia_pedida or ia_da_pasta or modulo_de_ia.PERFIL_PADRAO
    argumentos_da_ia = (pedidos.get("--endereco", ""), pedidos.get("--modelo-forte", ""), pedidos.get("--modelo-medio", ""),
                        pedidos.get("--modelo-leve", ""), pedidos.get("--entrada-do-cofre", ""))
    if ia_pedida or any(argumentos_da_ia):
        try:
            modulo_de_ia.preparar_perfil(ia, *argumentos_da_ia)
        except modulo_de_ia.RecusaDePerfil as recusa:
            erro(str(recusa))
    caminho = caminho_de_busca_do_terminal()
    conferir_dependencias(caminho)
    conferir_motor()
    if e_windows():
        conferir_o_windows()  # Etapa 3W: o teste de verdade do cercado, antes de mexer em qualquer coisa
    config_do_kimi_pronta = conferir_a_casa_do_kimi() if "kimi" in portas else ""  # Etapa 2 — Kimi Code: a junção é conferida antes de mexer em qualquer coisa
    config_do_minimax_pronta = conferir_a_casa_do_minimax() if "minimax" in portas else ""  # Etapa 5 — MiniMax: idem
    if destino.exists():
        conferir_antes_de_mexer(destino, atualizar)
    if atualizar:
        rodando = destino / ".delta-11" / "esteira" / "rodando"
        vivas = []
        for sinal in rodando.glob("*") if rodando.is_dir() else []:
            pid = sinal.name.rsplit("-", 1)[-1]
            linhas = sinal.read_text(encoding="utf-8", errors="replace").splitlines()
            comeco = sistemas_do_motor().gaveta().inicio_do_processo(pid) if pid.isdigit() else ""
            if comeco and len(linhas) > 1 and linhas[1].strip() == comeco:
                vivas.append(sinal.name)
        if vivas:
            erro(f"uma entrega está rodando agora ({', '.join(vivas)}): espere a esteira terminar antes de atualizar o motor.")
    pela_metade = o_que_esta_pela_metade(destino) if atualizar else []
    destino.mkdir(parents=True, exist_ok=True)
    preparar_git(destino)
    guardar_instrucoes_antigas(destino)
    quantos = instalar_agentes(destino, atualizar)
    instalar_ganchos_e_modelos(destino)
    instalar_instrucoes_neutras(destino)
    passos_do_codex = []
    if "codex" in portas:  # Etapa 1 — Codex
        instalar_a_configuracao_do_codex(destino)
        passos_do_codex = avisar_do_codex(destino, "codex" in pedido_de_portas)
    da_esteira = instalar_esteira(destino)
    if "kimi" in portas:  # Etapa 2 — Kimi Code
        da_esteira = [*da_esteira, *instalar_a_porta_do_kimi(destino, config_do_kimi_pronta)]
    if "kilo" in portas:  # Etapa 4 — Kilo
        da_esteira = [*da_esteira, *instalar_a_porta_do_kilo(destino, ia)]
    if "minimax" in portas:  # Etapa 5 — MiniMax
        da_esteira = [*da_esteira, *instalar_a_porta_do_minimax(destino, config_do_minimax_pronta)]
    if atualizar:
        registrar_o_que_esta_pela_metade(destino, pela_metade)
    juntar_configuracao(destino)
    juntar_configuracao_local(destino, caminho)
    # O perfil claude é a instalação de sempre (não escreve nada). Outra IA, ou a volta ao Claude numa pasta que tinha outra, escreve (ou tira)
    # as variáveis e o comando da chave; sem --ia, a atualização deixa a IA da pasta como está (a configuração local sobrevive à junção acima).
    if ia_pedida and (ia_pedida != modulo_de_ia.PERFIL_PADRAO or ia_da_pasta not in ("", modulo_de_ia.PERFIL_PADRAO)):
        try:
            resumo_da_ia = modulo_de_ia.aplicar_perfil_de_ia(destino, ia, *argumentos_da_ia)
        except modulo_de_ia.RecusaDePerfil as recusa:
            erro(f"{recusa} (a pasta já tinha sido mexida; rode de novo)")
        avisos.extend(resumo_da_ia["avisos"])
        if ia != modulo_de_ia.PERFIL_PADRAO:
            avisos.append(f"A IA deste produto é {resumo_da_ia['nome']}: a chave vem na hora do arquivo de chaves do Delta-11 (~/.delta-11/chaves-das-ias.env, entrada {resumo_da_ia['entrada_do_cofre']}), fora do produto, e nada dela foi gravado no produto. "
                          + modulo_de_ia.LEMBRETE_DO_LIMITE)
    if e_windows():
        preparar_o_windows(destino)  # Etapa 3W
        da_esteira = [*da_esteira, ".mcp.json"]  # Junção do Windows: o servidor do Delta-11 para o Claude Code entra no commit, como o `mcp.json` do Kimi
    desligou_a_automacao = sem_automacao and automacao_da_pasta(destino)  # Etapa 3-nova — o Linux sai
    marcar_versao(destino, atualizar, programa, ia, portas, automacao, sem_automacao)
    if desligou_a_automacao:
        avisos.append("Desliguei o modo de automação (a VERSAO não diz mais `automacao: sim`). O fluxo .github/workflows/esteira.yml continua no git do produto; apague-o se não o quer mais.")
    if "codex" in portas or e_windows():  # no Windows a foto vale para o produto de qualquer programa (Junção do Windows)
        gravar_a_impressao_digital(destino)  # depois da VERSAO: a foto guarda também o `id` do produto
    if automacao or (atualizar and automacao_da_pasta(destino)):
        da_esteira = [*da_esteira, *instalar_o_fluxo_da_automacao(destino)]
    guardar_no_git(destino, atualizar, da_esteira)
    print(f"OK — Delta-11 v7 {'atualizado' if atualizar else 'instalado'} em {destino} ({quantos} agentes, trava, esteira e aviso de abertura ligados;"
          f" programa de agentes: {programa}; portas: {', '.join(portas)}; ia: {ia}{'; modo de automação' if automacao_da_pasta(destino) else ''}).")
    for aviso in avisos:
        print(f"  Aviso: {aviso}")
    for passo in passos_do_codex:
        print(passo)
    if "kimi" in portas:  # Etapa 2 — Kimi Code
        print("Para abrir pelo Kimi Code: rode o atalho `delta11-kimi` desta pasta (no Windows, `delta11-kimi.cmd`); abrir o `kimi` solto abre sem a trava do Delta-11.")
    if "kilo" in portas:  # Etapa 4 — Kilo
        for passo in passos_do_kilo(ia):
            print(passo)
    if "minimax" in portas:  # Etapa 5 — MiniMax
        for passo in passos_do_minimax(ia):
            print(passo)
    if "claude-code" in portas:
        print("Para abrir pelo Claude Code: abra esta pasta no VSCode, abra o painel do Claude e aceite a pergunta de confiança na pasta, se aparecer.")
    print("Abra uma conversa nova pelo programa escolhido para carregar a instalação atualizada. Quem responde é o ATLAS. "
          "Deixe o computador ligado e a conversa aberta enquanto uma camada anda.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
