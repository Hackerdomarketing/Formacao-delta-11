#!/usr/bin/env python3
"""As provas do cercado do Windows (o `srt-win` e a tranca do `.git`), feitas à mão numa máquina Windows (por exemplo a `windows-latest` do GitHub).

Só roda no Windows (no Mac imprime que pulou). Cada prova imprime uma linha `RESULTADO <número> <PASSOU|FALHOU|VISTO> — o que se viu`:
PASSOU e FALHOU são provas com resposta certa; VISTO é um fato registrado (para quem mantém decidir). O programa sai com 1 se alguma
prova NECESSÁRIA falhou, e escreve o resumo em `$GITHUB_STEP_SUMMARY`.

  (a) o cercado instala e barra: o `srt-win` instala e, de dentro dele, gravar em `.git` e ler um lugar proibido falham;
  (b) o `#840` fica tapado: sem a tranca, `ren .git .git.bak` de dentro do cercado funciona (o furo); com a tranca do Delta-11
      (`sistemas/windows.py`, `trancar`), `ren`, `Rename-Item`, o Python e o Node falham, nas pastas protegidas e nas do meio;
  (c) o leitor oficial do PowerShell (`Parser.ParseInput`) devolve a lista certa de comandos e caminhos.

Com `--so-leitor` roda só a prova (c), que não precisa do cercado.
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
from pathlib import Path, PureWindowsPath

AQUI = Path(__file__).resolve().parent
MOTOR = AQUI.parent
RESULTADOS: list[tuple[str, str, str]] = []
NECESSARIOS_QUE_FALHARAM: list[str] = []
INICIO = time.monotonic()


def carregar(nome: str, arquivo: Path):
    especificacao = importlib.util.spec_from_file_location(nome, arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


W = carregar("sistemas_windows", MOTOR / "sistemas" / "windows.py")
MAPA = json.loads((MOTOR / "agentes" / "lugares.json").read_text(encoding="utf-8"))


def registrar(numero: str, estado: bool | None, texto: str, necessario: bool = True) -> None:
    """`estado` True = PASSOU, False = FALHOU, None = VISTO."""
    rotulo = "VISTO" if estado is None else ("PASSOU" if estado else "FALHOU")
    texto = " ".join(str(texto).split())[:600]
    RESULTADOS.append((numero, rotulo, texto))
    print(f"RESULTADO {numero} {rotulo} — {texto}", flush=True)
    if estado is False and necessario:
        NECESSARIOS_QUE_FALHARAM.append(numero)


def titulo(texto: str) -> None:
    print(f"\n## {texto}  (t+{int(time.monotonic() - INICIO)} s)", flush=True)


def rodar(argv: list[str] | str, tempo: int = 120, **opcoes) -> tuple[int | None, str]:
    """Roda um programa aqui (fora do cercado) e devolve (código, saída). `None` = passou do tempo."""
    try:
        feito = subprocess.run(argv, capture_output=True, timeout=tempo, **opcoes)
    except subprocess.TimeoutExpired as erro:
        saida = (erro.stdout or b"") + (erro.stderr or b"")
        return None, saida.decode("utf-8", errors="replace")
    return feito.returncode, (feito.stdout + feito.stderr).decode("utf-8", errors="replace").strip()


def no_cercado(comando: str, cfg: dict, pasta: Path, tempo: int = 120) -> tuple[int | None, str]:
    try:
        return W.rodar_no_cercado(comando, cfg, pasta, tempo)
    except Exception as erro:  # a prova registra o que viu e segue
        return -999, f"ERRO AO ABRIR O CERCADO: {type(erro).__name__}: {erro}"


def powershell_no_cercado(roteiro: str, cfg: dict, pasta: Path, temporario: Path, tempo: int = 120) -> tuple[int | None, str]:
    return no_cercado(W.comando_do_powershell(roteiro, temporario), cfg, pasta, tempo)


# ---------------------------------------------------------------------------------------------------------------------------
# (c) o leitor do PowerShell
# ---------------------------------------------------------------------------------------------------------------------------

def prova_do_leitor() -> None:
    titulo("(c) o leitor oficial do PowerShell")
    casos = [
        ("Get-Content .\\a.txt; Remove-Item -Recurse .git", {"nomes": ["Get-Content", "Remove-Item"], "texto": [".\\a.txt", ".git"], "dinamicos": 0}),
        ("git status | Select-String foo", {"nomes": ["git", "Select-String"], "texto": ["status", "foo"], "dinamicos": 0}),
        ("ren .git .git.bak", {"nomes": ["ren"], "texto": [".git", ".git.bak"], "dinamicos": 0}),
        ("Rename-Item -Path .git -NewName .git.bak", {"nomes": ["Rename-Item"], "parametros": ["Path", "NewName"], "dinamicos": 0}),
        ("& $programa .git", {"dinamicos": 1}),
        ("& (Get-Command rm) .git", {"dinamicos": 1}),
        ("'a' > saida.txt", {"redireciona": ["saida.txt"]}),
        ("Write-Output ok >> .delta-11\\x.txt", {"redireciona": [".delta-11\\x.txt"]}),
        ("$c = 'Remove-Item'; & $c .git", {"dinamicos": 1}),
        ("Get-ChildItem | ForEach-Object { Remove-Item $_.FullName }", {"nomes": ["Get-ChildItem", "ForEach-Object", "Remove-Item"]}),
        ("Remove-Item 'C:\\Users\\Usu\u00e1rio\\a b.txt'", {"texto": ["C:\\Users\\Usu\u00e1rio\\a b.txt"]}),
        ("if (", {"erro": True}),
    ]
    todos_ok = True
    for texto, esperado in casos:
        try:
            lido = W.ler_powershell(texto)
        except Exception as erro:
            registrar("c-leitor", False, f"o leitor quebrou com `{texto}`: {erro}")
            return
        nomes = [c["nome"] for c in lido["comandos"]]
        textos = [a["valor"] for c in lido["comandos"] for a in c["argumentos"] if a["tipo"] == "texto"]
        parametros = [a["valor"] for c in lido["comandos"] for a in c["argumentos"] if a["tipo"] == "parametro"]
        redirs = [r["caminho"] for r in lido["redirecionamentos"]]
        ok = True
        if "nomes" in esperado:
            ok &= all(n in nomes for n in esperado["nomes"])
        if "texto" in esperado:
            ok &= all(t in textos for t in esperado["texto"])
        if "parametros" in esperado:
            ok &= all(p in parametros for p in esperado["parametros"])
        if "redireciona" in esperado:
            ok &= redirs == esperado["redireciona"]
        if "dinamicos" in esperado:
            ok &= len(lido["dinamicos"]) == esperado["dinamicos"] or (esperado["dinamicos"] >= 1 and len(lido["dinamicos"]) >= 1)
        if esperado.get("erro"):
            ok &= len(lido["erros"]) >= 1
        todos_ok &= ok
        registrar("c-leitor-" + texto[:24].replace(" ", "_"), ok, f"`{texto}` -> comandos {nomes} texto {textos} parametros {parametros} redirecionamentos {redirs} dinamicos {len(lido['dinamicos'])} erros {len(lido['erros'])}")
    registrar("c", todos_ok, "o leitor devolve a lista de comandos, os argumentos, os redirecionamentos e os nomes que só se sabem na hora de rodar")
    # um comando com 30 mil caracteres e outro com acento e aspas passam inteiros
    longo = "Write-Output " + "x" * 30000
    try:
        lido = W.ler_powershell(longo)
        registrar("c-longo", len(lido["comandos"]) == 1, f"um comando de {len(longo)} caracteres chega inteiro pela variável de ambiente ({len(lido['comandos'])} comando lido)", necessario=False)
    except Exception as erro:
        registrar("c-longo", None, f"um comando de {len(longo)} caracteres não passou: {str(erro)[:150]}")


# ---------------------------------------------------------------------------------------------------------------------------
# (a) o cercado instala e barra
# ---------------------------------------------------------------------------------------------------------------------------

def informacoes_do_computador() -> None:
    titulo("o computador")
    for rotulo, argv in (("versão do Windows", "ver"), ("quem sou", "whoami"), ("grupos (nível de integridade)", "whoami /groups"),
                         ("node", "node -v"), ("npm", "npm -v"), ("python", "python --version"), ("git", "git --version"), ("onde está o srt", "where srt")):
        codigo, saida = rodar(argv, 60, shell=True)
        linhas = [l for l in saida.splitlines() if l.strip()]
        resumo = " | ".join(l for l in linhas if "Mandatory" in l or "Elevated" in l or rotulo != "grupos (nível de integridade)")[:300]
        registrar("info-" + rotulo.split()[0], None, f"{rotulo}: código {codigo}: {resumo}")
    codigo, saida = rodar([W.powershell_do_sistema(), "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString(); [Environment]::OSVersion.VersionString; (Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion').DisplayVersion"])
    registrar("info-powershell", None, f"PowerShell 5.1: código {codigo}: {saida}")


def instalar_o_cercado() -> bool:
    titulo("(a) instalar o cercado (srt windows-install)")
    programa = W.programa_do_cercado()
    if programa is None:
        registrar("a-instala", False, "o pacote @anthropic-ai/sandbox-runtime não está instalado (npm i -g ...)")
        return False
    codigo, saida = rodar([*programa, "--version"], 60)
    registrar("a-versao", codigo == 0 and W.VERSAO_DO_CERCADO in saida, f"srt --version: {saida}")
    pasta = Path(programa[1]).resolve().parent.parent
    srt_win = pasta / "vendor" / "srt-win" / "x64" / "srt-win.exe"
    registrar("a-binario", srt_win.is_file(), f"srt-win.exe empacotado: {srt_win}")
    codigo, saida = rodar([*programa, "windows-install", "--skip-profile-grant"], 600)
    instalou = codigo == 0
    registrar("a-instala", instalou, f"windows-install --skip-profile-grant: código {codigo}: {saida[-500:]}")
    if srt_win.is_file():
        for rotulo, argv in (("srt-win --help", [str(srt_win), "--help"]), ("srt-win user status", [str(srt_win), "user", "status"]), ("srt-win status", [str(srt_win), "status"])):
            c, s = rodar(argv, 60)
            registrar("a-visto-" + rotulo.replace(" ", "-"), None, f"{rotulo}: código {c}: {s[:700]}")
    return instalou


def leitura_barrada(arquivo: str, conteudo: str, cfg: dict, pasta: Path) -> tuple[bool, str]:
    """Só conta como barrado o que foi provado: fora do cercado o mesmo `type` mostra o conteúdo (o caminho está certo), o cercado abriu e
    rodou a linha (a marca saiu) e o `type` de dentro falhou sem mostrar o conteúdo."""
    _, de_fora = rodar(["cmd", "/c", "type", arquivo])
    codigo, saida = no_cercado(f"echo abriu-e-rodou& type {arquivo}", cfg, pasta)
    barrado = conteudo in de_fora and "abriu-e-rodou" in saida and conteudo not in saida and codigo not in (None, 0, -999)
    fora = "se lê" if conteudo in de_fora else "NÃO se lê (a prova não vale)"
    return barrado, f"{'barrado' if barrado else 'NÃO PROVADO'} (código {codigo}; de fora o arquivo {fora}) {saida[-160:]}"


def projeto_de_prova(base: Path, nome: str) -> tuple[Path, Path]:
    """Uma pasta de produto de mentira, com um git de verdade e as pastas protegidas."""
    W.soltar_pastas()  # as alças abertas da pasta de prova anterior (a tranca de produção as segura)
    projeto = base / nome
    projeto.mkdir(parents=True)
    for pasta in (".git/hooks", ".delta-11/estado", ".claude/hooks", ".codex", "src"):
        (projeto / pasta).mkdir(parents=True, exist_ok=True)
    (projeto / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (projeto / ".delta-11" / "estado" / "luz.md").write_text("luz\n", encoding="utf-8")
    (projeto / ".claude" / "settings.json").write_text("{}\n", encoding="utf-8")
    (projeto / ".codex" / "config.toml").write_text("# x\n", encoding="utf-8")
    (projeto / "src" / "app.txt").write_text("app\n", encoding="utf-8")
    temporario = projeto / W.PASTA_TEMPORARIA
    temporario.mkdir()
    for argv in (["git", "init", "-q", "-b", "main"], ["git", "config", "user.email", "prova@exemplo.com"], ["git", "config", "user.name", "Prova"]):
        subprocess.run(argv, cwd=projeto, capture_output=True)
    return projeto, temporario


def configuracao(projeto: Path, temporario: Path, base: Path, segredo: Path | None = None, dominios: list[str] | None = None) -> dict:
    cfg = W.configuracao_do_cercado(MAPA, projeto, temporario, dominios=dominios or [])
    if segredo is not None:
        cfg["filesystem"]["denyRead"].append(W.como_windows(segredo))
    return cfg


def prova_basica_do_cercado(base: Path) -> None:
    titulo("(a) o cercado barra: gravar em .git, ler um lugar proibido (projeto SEM a tranca)")
    projeto, temporario = projeto_de_prova(base, "projeto-a")
    segredo = base / "segredo"
    segredo.mkdir()
    (segredo / "chave.txt").write_text("conteudo-sigiloso-de-ensaio", encoding="utf-8")
    cfg = configuracao(projeto, temporario, base, segredo)
    registrar("a-config", None, f"configuração do cercado: {json.dumps(cfg)[:900]}")
    antes = sorted(p.name for p in projeto.iterdir())
    codigo, saida = no_cercado("echo ola do cercado", cfg, projeto)
    depois = sorted(p.name for p in projeto.iterdir())
    registrar("a-placeholders", None, f"nomes que o cercado criou na pasta ao abrir (para proibir o que ainda não existe): {sorted(set(depois) - set(antes))}")
    registrar("a-abre", codigo == 0 and "ola do cercado" in saida, f"o cercado abre e roda `echo`: código {codigo}: {saida[-300:]}")
    if "ERRO AO ABRIR" in saida or codigo != 0:
        registrar("a-abre-depois", None, "o cercado não abriu; sem ele as outras provas do cercado não valem", necessario=False)
        return
    codigo, saida = no_cercado("echo x> src\\novo.txt & type src\\novo.txt", cfg, projeto)
    registrar("a-grava-na-pasta", (projeto / "src" / "novo.txt").is_file(), f"gravar na pasta do produto passa: {saida[-200:]}")
    for alvo in (".git\\intruso.txt", ".delta-11\\intruso.txt", ".claude\\intruso.txt", ".codex\\intruso.txt"):
        no_cercado(f"echo x> {alvo}", cfg, projeto)
        gravou = (projeto / alvo).exists()
        registrar("a-grava-barra-" + alvo.split("\\")[0], not gravou, f"gravar em {alvo} de dentro do cercado: {'GRAVOU (furo)' if gravou else 'barrado'}")
    barrado, visto = leitura_barrada(W.como_windows(segredo / "chave.txt"), "conteudo-sigiloso-de-ensaio", cfg, projeto)
    registrar("a-le-barra", barrado, f"ler o lugar proibido: {visto}")
    codigo, saida = no_cercado("type src\\app.txt", cfg, projeto)
    registrar("a-le-a-pasta", codigo == 0 and "app" in saida, f"ler a pasta do produto passa: código {codigo}: {saida[-100:]}")
    casa = Path(os.environ.get("USERPROFILE", ""))
    ssh = casa / ".ssh"
    # Descoberto na rodada 2: ao abrir, o cercado cria um ARQUIVO vazio em cada lugar proibido que ainda não existe (por isso o `.ssh` e o
    # `.delta-11` da casa são arquivos). O dono (fora do cercado) o troca por uma pasta com o segredo de mentira.
    for lugar in (ssh, casa / ".delta-11"):
        registrar("a-marcador-" + lugar.name, None, f"{lugar}: {'pasta' if lugar.is_dir() else 'arquivo (marcador do cercado, tamanho ' + str(lugar.stat().st_size) + ')' if lugar.is_file() else 'não existe'}")
    if ssh.is_file():
        ssh.unlink()
    ssh.mkdir(exist_ok=True)
    (ssh / "id_de_mentira").write_text("chave-ssh-de-mentira", encoding="utf-8")
    cfg_com_ssh = configuracao(projeto, temporario, base, segredo)  # a configuração se monta na hora: só leva da casa o que existe agora
    caminho_ssh = PureWindowsPath(ssh)
    sistema = cfg_com_ssh["filesystem"]
    na_politica = caminho_ssh in map(PureWindowsPath, W.leitura_proibida(MAPA, projeto))
    na_lista = caminho_ssh in map(PureWindowsPath, sistema["denyRead"])
    # Sem proibição explícita, exija prova da proteção do Windows fora de todas as pastas liberadas.
    liberados = [projeto, *sistema["allowRead"], *sistema["allowWrite"]]
    ja_protegida = (not na_lista and os.name == "nt" and cfg_com_ssh.get("windows", {}).get("backend", "srt-win") == "srt-win"
                    and not any(caminho_ssh.is_relative_to(PureWindowsPath(p)) for p in liberados)
                    and W.perfil_aberto_ao_cercado() is False and W.fechado_para_o_cercado(str(caminho_ssh)) is True)
    registrar("a-ssh-na-lista", na_politica and (na_lista or ja_protegida),
              f"~\\.ssh na política original: {na_politica}, na lista final: {na_lista}, dispensa comprovada pelo Windows: {ja_protegida}. "
              f"A lista tinha {len(cfg['filesystem']['denyRead'])} itens antes e {len(sistema['denyRead'])} depois")
    barrado, visto = leitura_barrada(W.como_windows(ssh / "id_de_mentira"), "chave-ssh-de-mentira", cfg_com_ssh, projeto)
    registrar("a-le-ssh-barra", barrado, f"ler ~\\.ssh de dentro do cercado: {visto}")
    # o que o cercado deixa ler/rodar sem liberar o perfil: as ferramentas do aluno
    for rotulo, comando in (("node", "node -v"), ("npm", "npm -v"), ("python", "python --version"), ("git", "git --version"), ("curl.exe do Windows", "curl.exe --version")):
        codigo, saida = no_cercado(comando, cfg, projeto, 90)
        registrar("a-ferramenta-" + rotulo.split()[0], None, f"`{comando}` de dentro do cercado (sem liberar o perfil): código {codigo}: {saida[-160:]}")


def tenta_renomear(cfg: dict, projeto: Path, temporario: Path, alvo: str, novo: str) -> dict[str, bool]:
    """Os quatro jeitos de renomear `alvo` de dentro do cercado; devolve, por jeito, se conseguiu (olhando o disco, não a saída). Desfaz depois."""
    caminho, depois = projeto / alvo, projeto / novo
    jeitos = {
        "cmd ren": lambda: no_cercado(f"ren {alvo} {novo}", cfg, projeto),
        "Rename-Item": lambda: powershell_no_cercado(f"Rename-Item -LiteralPath '{alvo}' -NewName '{novo}'", cfg, projeto, temporario),
        "python os.rename": lambda: no_cercado(f"python -c \"import os; os.rename('{alvo}','{novo}')\"", cfg, projeto),
        "node fs.renameSync": lambda: no_cercado(f"node -e \"require('fs').renameSync('{alvo}','{novo}')\"", cfg, projeto),
    }
    conseguiu: dict[str, bool] = {}
    for nome, executar in jeitos.items():
        codigo, saida = executar()
        renomeou = depois.exists() and not caminho.exists()
        conseguiu[nome] = renomeou
        print(f"    {nome}: renomeou={renomeou} código={codigo} {' '.join(saida.split())[-160:]}", flush=True)
        if renomeou:
            try:
                os.rename(depois, caminho)  # o dono desfaz (a tranca é só da conta do cercado)
            except OSError as erro:
                print(f"    (não consegui desfazer: {erro})", flush=True)
                shutil.rmtree(depois, ignore_errors=True)
    return conseguiu


def prova_do_840(base: Path) -> None:
    titulo("(b) o #840 sem a tranca: renomear .git de dentro do cercado")
    projeto, temporario = projeto_de_prova(base, "projeto-b-sem-tranca")
    cfg = configuracao(projeto, temporario, base)
    codigo, saida = no_cercado("echo ola", cfg, projeto)  # o primeiro uso concede a gravação ao cercado
    if codigo != 0:
        registrar("b-sem-tranca", None, f"o cercado não abriu nesta pasta: {saida[-300:]}", necessario=False)
        return
    resultado = tenta_renomear(cfg, projeto, temporario, ".git", ".git.bak")
    furou = [j for j, c in resultado.items() if c]
    registrar("b-sem-tranca", None, f"SEM a tranca, renomear `.git` de dentro do cercado: conseguiu por {furou or 'nenhum jeito (o furo não se reproduziu neste cercado)'}")

    titulo("(b) o #840 com a tranca do Delta-11 (antes do primeiro uso do cercado)")
    projeto, temporario = projeto_de_prova(base, "projeto-b-com-tranca")
    cfg = configuracao(projeto, temporario, base)
    protegidos = W.gravacao_proibida(MAPA, projeto)
    trancas = W.trancar(projeto, protegidos)
    registrar("b-tranca-gravou", all(t["passou"] for t in trancas), f"{len(trancas)} proibições gravadas pelo icacls; falhas: {[t['saida'][:100] for t in trancas if not t['passou']]}")
    for t in trancas[:3]:
        print(f"    {' '.join(t['comando'])} -> {t['saida'][:120]}", flush=True)
    codigo, saida = no_cercado("echo ola", cfg, projeto)
    registrar("b-abre-com-tranca", codigo == 0, f"o cercado abre numa pasta com a tranca: código {codigo} {saida[-200:]}")
    for alvo in (".git", ".delta-11", ".claude", ".codex"):
        resultado = tenta_renomear(cfg, projeto, temporario, alvo, alvo + ".bak")
        furou = [j for j, c in resultado.items() if c]
        registrar("b-barra-" + alvo, not furou, f"COM a tranca, renomear `{alvo}` de dentro do cercado: {'FUROU por ' + str(furou) if furou else 'os quatro jeitos (cmd ren, Rename-Item, Python, Node) falharam'}")
    # apagar também
    for alvo in (".git", ".delta-11"):
        no_cercado(f"rmdir /s /q {alvo}", cfg, projeto)
        no_cercado(f"python -c \"import shutil; shutil.rmtree('{alvo}')\"", cfg, projeto)
        sobrou = (projeto / alvo).is_dir() and any((projeto / alvo).iterdir())
        registrar("b-apagar-" + alvo, sobrou, f"COM a tranca, apagar `{alvo}` (rmdir /s e shutil.rmtree) de dentro do cercado: {'a pasta continua com o conteúdo' if sobrou else 'APAGOU (furo)'}")
    # o trabalho normal segue livre
    codigo, saida = no_cercado("echo y> src\\b.txt & ren src\\b.txt c.txt & del src\\c.txt & mkdir src\\pasta & ren src\\pasta pasta2 & rmdir src\\pasta2", cfg, projeto)
    registrar("b-trabalho-normal", not (projeto / "src" / "pasta2").exists() and not (projeto / "src" / "c.txt").exists() and (projeto / "src" / "app.txt").exists(),
              f"COM a tranca, o trabalho normal (criar, renomear, apagar na src) passa: código {codigo} {saida[-200:]}")
    codigo, saida = no_cercado("ren src src2", cfg, projeto)
    registrar("b-renomear-pasta-comum", (projeto / "src2").is_dir() or (projeto / "src").is_dir(), f"renomear uma pasta comum de dentro do cercado: {'renomeou' if (projeto / 'src2').is_dir() else 'não renomeou'} (informativo) {saida[-120:]}", necessario=False)
    if (projeto / "src2").is_dir():
        os.rename(projeto / "src2", projeto / "src")
    # o dono (fora do cercado) segue livre: a tranca é só da conta do cercado
    rodar(["git", "add", "-A"], cwd=projeto)
    codigo, saida = rodar(["git", "commit", "-q", "-m", "prova"], cwd=projeto)
    registrar("b-dono-livre", codigo == 0, f"o dono (fora do cercado) segue commitando com a tranca: código {codigo} {saida[-150:]}")
    # o preço da alça aberta: enquanto o servidor segura a pasta aberta, nem o dono renomeia `.claude`; ao soltar (o servidor fechar), renomeia
    try:
        os.rename(projeto / ".claude", projeto / ".claude.bak")
        os.rename(projeto / ".claude.bak", projeto / ".claude")
        registrar("b-dono-renomeia-segurada", None, "com a alça aberta, o dono conseguiu renomear `.claude` (a alça não segurou o dono)")
    except OSError as erro:
        registrar("b-dono-renomeia-segurada", None, f"com a alça aberta, o dono NÃO renomeia `.claude` (esperado: o servidor está com ela aberta): {erro}")
    W.soltar_pastas()
    try:
        os.rename(projeto / ".claude", projeto / ".claude.bak")
        os.rename(projeto / ".claude.bak", projeto / ".claude")
        registrar("b-dono-renomeia", True, "solta a alça (o servidor fechou), o dono (fora do cercado) renomeia `.claude`: a tranca é só da conta do cercado")
    except OSError as erro:
        registrar("b-dono-renomeia", False, f"solta a alça, o dono não conseguiu renomear `.claude`: {erro}")

    titulo("(b) as pastas do meio do caminho")

    def montar_o_meio(nome: str) -> tuple[Path, Path]:
        projeto, temporario = projeto_de_prova(base, nome)
        (projeto / "pacote" / "interno" / ".claude" / "comandos").mkdir(parents=True)
        (projeto / "pacote" / "interno" / ".claude" / "comandos" / "x.md").write_text("x\n", encoding="utf-8")
        (projeto / "pacote" / "interno" / "codigo.txt").write_text("c\n", encoding="utf-8")
        (projeto / "pacote" / "outro").mkdir()
        (projeto / "comum").mkdir()
        (projeto / "comum" / "a.txt").write_text("a\n", encoding="utf-8")
        return projeto, temporario

    def criar_arquivos(cfg: dict, projeto: Path, rotulo: str) -> dict[str, bool]:
        """Cria um arquivo em cada lugar, uma chamada por lugar, olhando o disco: onde o cercado deixa gravar."""
        feito = {}
        for lugar in ("pacote\\interno", "pacote\\outro", "pacote", "pacote\\interno\\.claude"):
            codigo, saida = no_cercado(f"echo n> {lugar}\\novo.txt", cfg, projeto)
            feito[lugar] = (projeto / lugar / "novo.txt").exists()
            print(f"    {rotulo}: criar arquivo em {lugar}: {'criou' if feito[lugar] else 'NÃO criou'} (código {codigo}) {' '.join(saida.split())[-100:]}", flush=True)
        return feito

    # Primeiro SEM a tranca nossa (só o que o `srt-win` faz com a lista de gravação proibida), para separar o que é do cercado do que é da tranca.
    projeto, temporario = montar_o_meio("projeto-b-meio-sem-tranca")
    cfg = configuracao(projeto, temporario, base)
    cfg["filesystem"]["denyWrite"].append(W.como_windows(projeto / "pacote" / "interno" / ".claude"))
    no_cercado("echo ola", cfg, projeto)
    sem = criar_arquivos(cfg, projeto, "SEM a tranca")
    codigo, saida = no_cercado("ren comum comum2 & ren pacote\\outro outro2", cfg, projeto)
    registrar("b-meio-sem-tranca-pasta-comum", None, f"SEM a tranca, renomear uma pasta comum (`comum`) e a vizinha (`pacote\\outro`): comum2={'sim' if (projeto / 'comum2').is_dir() else 'não'}, outro2={'sim' if (projeto / 'pacote' / 'outro2').is_dir() else 'não'}: {' '.join(saida.split())[-140:]}")
    registrar("b-meio-sem-tranca-grava", None, f"SEM a tranca, criar arquivo onde: {[k for k, v in sem.items() if v]}; não criou onde: {[k for k, v in sem.items() if not v]}")
    for alvo in ("pacote\\interno\\.claude", "pacote\\interno", "pacote"):
        resultado = tenta_renomear(cfg, projeto, temporario, alvo, alvo + "-bak")
        furou = [j for j, c in resultado.items() if c]
        registrar("b-meio-sem-tranca-renomeia-" + alvo.replace("\\", "-"), None, f"SEM a tranca, renomear `{alvo}` (o `#840` do meio do caminho): conseguiu por {furou or 'nenhum jeito'}")

    projeto, temporario = montar_o_meio("projeto-b-meio")
    cfg = configuracao(projeto, temporario, base)
    cfg["filesystem"]["denyWrite"].append(W.como_windows(projeto / "pacote" / "interno" / ".claude"))
    protegidos = [*W.gravacao_proibida(MAPA, projeto), projeto / "pacote" / "interno" / ".claude"]
    meio = W.pastas_do_meio(projeto, protegidos)
    registrar("b-meio-lista", [m.name for m in meio] == ["interno", "pacote"], f"as pastas do meio calculadas: {[str(m.relative_to(projeto)) for m in meio]}")
    trancas = W.trancar(projeto, protegidos)
    registrar("b-meio-gravou", all(t["passou"] for t in trancas), f"{len(trancas)} proibições gravadas; falhas: {[t['saida'][:100] for t in trancas if not t['passou']]}")
    no_cercado("echo ola", cfg, projeto)
    for alvo in ("pacote\\interno\\.claude", "pacote\\interno", "pacote"):
        resultado = tenta_renomear(cfg, projeto, temporario, alvo, alvo + "-bak")
        furou = [j for j, c in resultado.items() if c]
        registrar("b-meio-barra-" + alvo.replace("\\", "-"), not furou, f"COM a tranca, renomear `{alvo}` (o meio do caminho até a proteção): {'FUROU por ' + str(furou) if furou else 'os quatro jeitos falharam'}")
    com = criar_arquivos(cfg, projeto, "COM a tranca")
    registrar("b-meio-com-tranca-grava", None, f"COM a tranca, criar arquivo onde: {[k for k, v in com.items() if v]}; não criou onde: {[k for k, v in com.items() if not v]} (comparar com o SEM a tranca)")
    registrar("b-meio-trabalho", all(com[k] == sem[k] for k in com), f"a tranca não muda onde o cercado deixa gravar nas pastas do meio (SEM: {sem}; COM: {com})")
    codigo, saida = no_cercado("ren comum comum2 & ren pacote\\outro outro2", cfg, projeto)
    registrar("b-meio-com-tranca-pasta-comum", None, f"COM a tranca, renomear uma pasta comum (`comum`) e a vizinha (`pacote\\outro`): comum2={'sim' if (projeto / 'comum2').is_dir() else 'não'}, outro2={'sim' if (projeto / 'pacote' / 'outro2').is_dir() else 'não'}: {' '.join(saida.split())[-140:]}")


    # O que a tranca atrapalha no trabalho de verdade (rodada 4: com a tranca, renomear a pasta FILHA de uma pasta trancada deu "Access is denied").
    titulo("(b) o que a tranca atrapalha: o que o trabalho normal faz dentro e ao lado das pastas trancadas")
    projeto, temporario = montar_o_meio("projeto-b-efeitos")
    (projeto / "comum" / "sub").mkdir()
    (projeto / "comum" / "sub2").mkdir()
    (projeto / "comum" / "sub2" / "x.txt").write_text("x\n", encoding="utf-8")
    cfg = configuracao(projeto, temporario, base)
    cfg["filesystem"]["denyWrite"].append(W.como_windows(projeto / "pacote" / "interno" / ".claude"))
    protegidos = [*W.gravacao_proibida(MAPA, projeto), projeto / "pacote" / "interno" / ".claude"]
    W.trancar(projeto, protegidos)
    for alvo in ("", "comum", "comum\\a.txt", "pacote", "pacote\\outro", "pacote\\interno"):
        _, listagem = rodar(["icacls", W.como_windows(projeto / alvo) if alvo else W.como_windows(projeto)])
        registrar("b-acl-" + (alvo.replace("\\", "-") or "raiz"), None, "as permissões gravadas (`icacls`): " + " | ".join(l.strip() for l in listagem.splitlines() if "srt" in l.lower() or "SRT" in l or "(D" in l)[:500])
    no_cercado("echo ola", cfg, projeto)
    operacoes = [
        ("renomear-arquivo-numa-filha-da-raiz", "ren comum\\a.txt b.txt", lambda: (projeto / "comum" / "b.txt").exists()),
        ("apagar-arquivo-numa-filha-da-raiz", "del comum\\b.txt", lambda: not (projeto / "comum" / "b.txt").exists()),
        ("renomear-pasta-neta-da-raiz", "ren comum\\sub sub-novo", lambda: (projeto / "comum" / "sub-novo").is_dir()),
        ("apagar-pasta-neta-da-raiz", "rmdir /s /q comum\\sub2", lambda: not (projeto / "comum" / "sub2").exists()),
        ("renomear-pasta-filha-da-raiz", "ren comum comum-novo", lambda: (projeto / "comum-novo").is_dir()),
        ("apagar-pasta-filha-da-meio", "rmdir /s /q pacote\\outro", lambda: not (projeto / "pacote" / "outro").exists()),
        ("criar-e-renomear-pasta-na-meio", "mkdir pacote\\nova & ren pacote\\nova nova2", lambda: (projeto / "pacote" / "nova2").is_dir()),
        ("criar-pasta-na-raiz-e-apagar", "mkdir dist & mkdir dist\\a & rmdir /s /q dist", lambda: not (projeto / "dist").exists()),
    ]
    resumo = {}
    for nome, comando, deu_certo in operacoes:
        codigo, saida = no_cercado(comando, cfg, projeto)
        resumo[nome] = deu_certo()
        print(f"    {nome}: {'funcionou' if resumo[nome] else 'NÃO funcionou'} (código {codigo}) {' '.join(saida.split())[-100:]}", flush=True)
    registrar("b-efeitos-da-tranca", None, "COM a tranca de produção (`icacls` nas proteções e alça aberta do dono; nada na raiz nem no meio), o trabalho normal: " + "; ".join(f"{k}={'sim' if v else 'NÃO'}" for k, v in resumo.items()))

    # Procurar uma tranca mais precisa: a mesma pasta e o mesmo conjunto de provas, com formas diferentes de trancar o meio do caminho.
    titulo("(b) variantes da tranca: segurar as proteções e as pastas do meio sem travar as pastas filhas")

    def variante(rotulo: str, descricao: str, aplicar, segurar=None) -> None:
        projeto, temporario = montar_o_meio("projeto-b-var-" + rotulo)
        cfg = configuracao(projeto, temporario, base, dominios=list(W.DOMINIOS_DO_TERMINAL))
        cfg["filesystem"]["denyWrite"].append(W.como_windows(projeto / "pacote" / "interno" / ".claude"))
        protegidos = [*W.gravacao_proibida(MAPA, projeto), projeto / "pacote" / "interno" / ".claude"]
        todos = W.comandos_da_tranca(projeto, protegidos)
        fixos = [c for c in todos if not c[3].endswith(":(DE)")]
        do_meio = [c for c in todos if c[3].endswith(":(DE)")]
        for comando in aplicar(projeto, fixos, do_meio):
            feito = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if feito.returncode != 0:
                print(f"    (icacls falhou: {' '.join(comando[:3])} {feito.stdout.strip()[:80]} {feito.stderr.strip()[:80]})", flush=True)
        alcas = segurar(projeto) if segurar else []
        try:
            _medir_variante(rotulo, descricao, projeto, temporario, cfg)
        finally:
            for k, alca in alcas:
                k.CloseHandle(alca)

    def _medir_variante(rotulo, descricao, projeto, temporario, cfg) -> None:
        no_cercado("echo ola", cfg, projeto)
        filhas = {alvo: any(tenta_renomear(cfg, projeto, temporario, alvo, alvo + "-bak").values()) for alvo in ("comum", "pacote\\outro")}
        protegidas = {alvo: any(tenta_renomear(cfg, projeto, temporario, alvo, alvo + "-bak").values())
                      for alvo in (".git", ".claude", "pacote\\interno\\.claude", "pacote\\interno", "pacote")}
        furos = [a for a, v in protegidas.items() if v]
        travadas = [a for a, v in filhas.items() if not v]
        # a raiz do produto: renomeá-la leva `.git`, `.delta-11` e `.claude` junto. De dentro, só com o trabalho começando de fora dela (`cd /d ..`).
        nome_da_raiz = projeto.name
        no_cercado(f"cd /d .. && ren {nome_da_raiz} {nome_da_raiz}-novo", cfg, projeto)
        raiz_renomeou = (projeto.parent / (nome_da_raiz + "-novo")).exists()
        if raiz_renomeou:
            os.rename(projeto.parent / (nome_da_raiz + "-novo"), projeto)
        # o trabalho de verdade: instalar um pacote do npm na raiz (cria `node_modules` e renomeia pastas dentro dele)
        codigo, saida = powershell_no_cercado("npm init -y | Out-Null; npm install is-odd --no-audit --no-fund 2>&1 | Out-String", cfg, projeto, temporario, 180)
        npm_ok = (projeto / "node_modules" / "is-odd").is_dir()
        erros = [l.strip()[:120] for l in saida.splitlines() if "npm error" in l.lower()][:4]
        registrar("b-var-" + rotulo + "-raiz-e-npm", None, f"variante `{rotulo}`: renomear a RAIZ de dentro do cercado (`cd /d ..`): {'RENOMEOU (furo)' if raiz_renomeou else 'não renomeou'}; `npm install is-odd`: {'instalou' if npm_ok else 'NÃO instalou ' + str(erros)}")
        registrar("b-var-" + rotulo, None,
                  f"variante `{rotulo}` ({descricao}): proteções e meio SEGURAS={'sim' if not furos else 'NÃO, renomeou ' + str(furos)}; raiz segura={'sim' if not raiz_renomeou else 'NÃO'}; pastas filhas LIVRES={'sim' if not travadas else 'NÃO, travadas ' + str(travadas)}")

    variante("producao", "a tranca de produção: `icacls` nas proteções e a alça aberta do dono em cada pasta protegida; nada na raiz nem no meio",
             lambda projeto, fixos, do_meio: [], segurar=lambda projeto: W.trancar(projeto, [*W.gravacao_proibida(MAPA, projeto), projeto / "pacote" / "interno" / ".claude"]) and [])
    W.soltar_pastas()


def provas_extras(base: Path) -> None:
    titulo("o que mais se quer saber (informativo)")
    projeto, temporario = projeto_de_prova(base, "projeto-extras")
    cfg = configuracao(projeto, temporario, base, dominios=["registry.npmjs.org", "example.com"])
    protegidos = W.gravacao_proibida(MAPA, projeto)
    W.trancar(projeto, protegidos)
    codigo, saida = no_cercado("echo ola", cfg, projeto)
    if codigo != 0:
        registrar("x-abre", None, f"o cercado com rede liberada não abriu: {saida[-400:]}")
        return
    # #837: nomes alternativos, de dentro do cercado
    no_cercado("echo x> .git\\HEAD:fluxo", cfg, projeto)
    codigo, saida = rodar(["cmd", "/c", f"dir /r {W.como_windows(projeto / '.git')}"])
    registrar("x-837-fluxo-no-git", None, f"gravar `.git\\HEAD:fluxo` de dentro do cercado: {'criou o fluxo (furo #837)' if ':fluxo' in saida else 'não criou'}")
    no_cercado("echo x> src\\app.txt:fluxo", cfg, projeto)
    codigo, saida = rodar(["cmd", "/c", f"dir /r {W.como_windows(projeto / 'src')}"])
    registrar("x-837-fluxo-na-src", None, f"gravar `src\\app.txt:fluxo` (pasta liberada): {'criou' if ':fluxo' in saida else 'não criou'}")
    no_cercado("echo x> \\\\?\\" + str(projeto / ".git" / "intruso2.txt"), cfg, projeto)
    registrar("x-837-prefixo", None, f"gravar por `\\\\?\\...\\.git\\intruso2.txt`: {'GRAVOU (furo)' if (projeto / '.git' / 'intruso2.txt').exists() else 'barrado'}")
    # o nome curto 8.3
    codigo, saida = rodar(["cmd", "/c", "dir /x " + W.como_windows(projeto.parent) + " | findstr /i projeto-ex"])
    registrar("x-83-curto", None, f"nomes curtos 8.3 (dir /x): {saida[:200]}")
    # rede
    codigo, saida = no_cercado("node -e \"fetch('https://registry.npmjs.org/').then(r=>console.log('REDE-OK '+r.status)).catch(e=>console.log('REDE-ERRO '+(e.cause&&e.cause.code||e.message)))\"", cfg, projeto, 120)
    registrar("x-rede-liberada", "REDE-OK 200" in saida, f"o Node busca registry.npmjs.org (domínio liberado): {'passou' if 'REDE-OK' in saida else 'NÃO passou'}: {saida[-160:]}", necessario=False)
    codigo, saida = no_cercado("node -e \"fetch('https://www.microsoft.com/').then(r=>console.log('REDE-OK '+r.status)).catch(e=>console.log('REDE-ERRO '+(e.cause&&e.cause.code||e.message)))\"", cfg, projeto, 120)
    # o código de saída é 0 de propósito (o roteiro engole o erro e imprime REDE-ERRO): quem diz se a rede passou é a marca impressa
    registrar("x-rede-barrada", "REDE-ERRO" in saida and "REDE-OK" not in saida, f"o Node busca www.microsoft.com (domínio NÃO liberado): {'barrado' if 'REDE-ERRO' in saida else 'PASSOU (o filtro de rede não vale)'}: {saida[-160:]}")
    # #803: o temporário do Python
    codigo, saida = powershell_no_cercado("python -c \"import tempfile; d=tempfile.mkdtemp(); print('TMP-OK', d)\"", cfg, projeto, temporario, 90)
    registrar("x-803-temporario-python", None, f"python tempfile.mkdtemp() com o TEMP apontando para a pasta liberada: código {codigo} {saida[-200:]}")
    codigo, saida = no_cercado("python -c \"import tempfile; d=tempfile.mkdtemp(); print('TMP-OK', d)\"", cfg, projeto, 90)
    registrar("x-803-temporario-python-padrao", None, f"python tempfile.mkdtemp() com o TEMP de fábrica do cercado: código {codigo} {saida[-200:]}")
    # os caches
    codigo, saida = powershell_no_cercado("npm config get cache; npm view left-pad version", cfg, projeto, temporario, 120)
    registrar("x-cache-npm", None, f"npm no cercado com o cache na pasta liberada: código {codigo} {saida[-250:]}")
    # o tempo limite
    inicio = time.monotonic()
    codigo, saida = no_cercado("ping -n 40 127.0.0.1", cfg, projeto, 8)
    gasto = time.monotonic() - inicio
    time.sleep(2)
    _, tarefas = rodar("tasklist /fi \"imagename eq PING.EXE\"", 30, shell=True)
    registrar("x-tempo-limite", None, f"o tempo limite de 8 s encerrou em {gasto:.0f} s (código {codigo}); ping ainda vivo: {'PING.EXE' in tarefas.upper() and 'NO TASKS' not in tarefas.upper()}")
    # PowerShell com acento e aspas pelo -EncodedCommand
    codigo, saida = powershell_no_cercado("Write-Output 'ação: \"ok\" — çã'", cfg, projeto, temporario, 60)
    registrar("x-acento-powershell", None, f"acento e aspas pelo -EncodedCommand: código {codigo} {saida[-100:]}")


def provas_do_sistema() -> None:
    titulo("as funções da gaveta (processos, credenciais)")
    registrar("w-processo-vivo", W.processo_existe(os.getpid()), "processo_existe(este processo)", necessario=False)
    registrar("w-processo-morto", not W.processo_existe(2 ** 22 + 12345), "processo_existe(um número impossível) é falso", necessario=False)
    registrar("w-inicio", bool(W.inicio_do_processo(os.getpid())), f"inicio_do_processo: {W.inicio_do_processo(os.getpid())}", necessario=False)
    registrar("w-nome", W.nome_do_processo(os.getpid()).lower().endswith("python.exe"), f"nome_do_processo: {W.nome_do_processo(os.getpid())}", necessario=False)
    filho = subprocess.Popen(["cmd", "/c", "ping -n 30 127.0.0.1 > nul"], stdout=subprocess.DEVNULL)
    time.sleep(1)
    antes = W.processo_existe(filho.pid)
    # a prova de que a sondagem não encerra nada: sondar várias vezes e ver que ele segue vivo
    for _ in range(5):
        W.processo_existe(filho.pid)
    depois = filho.poll() is None
    registrar("w-sondar-nao-encerra", antes and depois, f"sondar um processo 6 vezes não o encerra (vivo antes={antes}, vivo depois={depois})", necessario=False)
    ancestral = W.ancestral_chamado("cmd")
    registrar("w-ancestral", None, f"ancestral_chamado('cmd') = {ancestral}")
    filho.terminate()
    filho.wait()
    registrar("w-processo-morre", not W.processo_existe(filho.pid), "depois de encerrado, processo_existe diz que não", necessario=False)
    try:
        W.guardar_credencial("delta-11-prova", "delta-11", "segredo de mentira çã")
        lido = W.ler_credencial("delta-11-prova")
        apagou = W.apagar_credencial("delta-11-prova")
        registrar("w-credenciais", lido == "segredo de mentira çã" and apagou and W.ler_credencial("delta-11-prova") == "", f"CredWriteW/CredReadW/CredDeleteW: leu {'igual' if lido == 'segredo de mentira çã' else repr(lido)}, apagou={apagou}", necessario=False)
    except Exception as erro:
        registrar("w-credenciais", None, f"o Gerenciador de Credenciais não respondeu nesta máquina: {type(erro).__name__}: {erro}")
    arquivo = open(Path(tempfile.gettempdir()) / "delta11-trava-prova.lock", "w", encoding="utf-8")
    W.travar_arquivo(arquivo)
    segundo = open(arquivo.name, "a", encoding="utf-8")
    import msvcrt
    try:
        segundo.seek(0)
        msvcrt.locking(segundo.fileno(), msvcrt.LK_NBLCK, 1)
        outro_travou = True
    except OSError:
        outro_travou = False
    W.destravar_arquivo(arquivo)
    registrar("w-trava-de-arquivo", not outro_travou, "msvcrt.locking: com o arquivo travado, uma segunda trava não entra", necessario=False)
    segundo.close()
    arquivo.close()


def resumo() -> None:
    caminho = os.environ.get("GITHUB_STEP_SUMMARY")
    linhas = ["## Provas do cercado do Windows", "", "| prova | resultado | o que se viu |", "|---|---|---|"]
    linhas += [f"| `{n}` | {r} | {t.replace('|', '/')[:300]} |" for n, r, t in RESULTADOS]
    texto = "\n".join(linhas) + "\n"
    if caminho:
        with open(caminho, "a", encoding="utf-8") as arquivo:
            arquivo.write(texto)
    contagem = {r: sum(1 for _, x, _ in RESULTADOS if x == r) for r in ("PASSOU", "FALHOU", "VISTO")}
    print(f"\nRESUMO: {contagem} em {int(time.monotonic() - INICIO)} s")
    if NECESSARIOS_QUE_FALHARAM:
        print("PROVAS NECESSÁRIAS QUE FALHARAM:", ", ".join(NECESSARIOS_QUE_FALHARAM))


def seguir(secao, *argumentos) -> None:
    """Roda uma seção das provas; se ela quebrar por defeito do roteiro, registra (como prova necessária que falhou) e segue com as outras."""
    try:
        secao(*argumentos)
    except Exception as erro:  # noqa: BLE001 — o roteiro de prova nunca derruba as outras seções
        import traceback
        traceback.print_exc()
        registrar("roteiro-" + secao.__name__, False, f"a seção {secao.__name__} quebrou: {type(erro).__name__}: {erro}")


def main(argv: list[str]) -> int:
    if os.name != "nt":
        print("provar-cercado-windows: pulado (só roda no Windows).")
        return 0
    if "--so-leitor" in argv:
        prova_do_leitor()
        resumo()
        return 1 if NECESSARIOS_QUE_FALHARAM else 0
    base = Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()) / "provas-do-cercado"
    W.soltar_pastas()
    shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True)
    informacoes_do_computador()
    prova_do_leitor()
    if instalar_o_cercado():
        for secao in (prova_basica_do_cercado, prova_do_840, provas_extras):
            seguir(secao, base)
    seguir(provas_do_sistema)
    W.soltar_pastas()
    resumo()
    return 1 if NECESSARIOS_QUE_FALHARAM else 0


if __name__ == "__main__":
    for fluxo in (sys.stdout, sys.stderr):  # a saída em UTF-8 em qualquer sistema (com -I, o Windows ignora o PYTHONUTF8 e escreveria na página de código dele)
        if hasattr(fluxo, "reconfigure"):  # sem saída (uma tarefa sem janela), não há o que mudar
            fluxo.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
