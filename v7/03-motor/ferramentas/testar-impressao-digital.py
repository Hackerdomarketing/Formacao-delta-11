#!/usr/bin/env python3
"""Pulso da impressão digital do produto (ganchos/impressao_digital.py): prova que o motor percebe o que a trava não alcança.

Monta um produto descartável com a porta do Codex (`.codex/`), grava a foto numa casa de mentira (DELTA11_PULSO_CASA, com a marca `.pulso-de-mentira`:
a casa de verdade não é tocada) e confere: sem a porta do Codex nada é gravado nem comparado; a foto fica fora da pasta, com permissão 600; cada peça
que muda (arquivo da configuração do Codex, regras, ausência de pasta, HEAD, config, hooks e ramos do git) aparece na comparação, no relógio do ATLAS e no
aviso de abertura (também a pasta `.delta-11` renomeada de fora); o que a trava liberou (e o relógio registrou) não é aviso; o que ela barraria é aviso na hora; seis escritas liberadas ao mesmo tempo
entram todas na foto; sem a foto o aviso diz que ela falta; o time aprova a mudança dele com uma nota pela trava (o CRONOS ou o ATLAS, citando cada caminho; nunca a das travas);
e o dono regrava com `--regravar`.
Uso: python3 testar-impressao-digital.py   (sai com 1 se algum caso der o resultado errado)
"""
from __future__ import annotations

import errno
import hashlib
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if os.name == "nt":  # o `python -I` ignora o PYTHONUTF8: sem isto a saída iria na página de códigos do Windows e um `\ufffd` derrubaria o pulso
    for _fluxo in (sys.stdout, sys.stderr):
        _fluxo.reconfigure(encoding="utf-8", errors="replace")
    # O pulso lê um arquivo e o escreve de volta para "desfazer" a mudança que fez: no Windows o `write_text` troca cada `\n` por `\r\n`, e o arquivo "desfeito" não seria o de antes
    # (outro hash, e a foto diria `.git/config mudou`). Aqui os arquivos de mentira são sempre escritos com `\n`, como o git e o instalador os escrevem.
    _escrever_texto = Path.write_text
    Path.write_text = lambda self, dados, encoding=None, errors=None, newline="\n": _escrever_texto(self, dados, encoding=encoding, errors=errors, newline=newline)

MOTOR = Path(__file__).resolve().parent.parent
GANCHOS = MOTOR / "ganchos"


def carregar(nome: str, arquivo: Path):
    especificacao = importlib.util.spec_from_file_location(nome, arquivo)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


SERVIDOR_DO_PULSO = carregar("pulso_do_servidor", MOTOR / "ferramentas" / "testar-servidor.py")
CARIMBO = SERVIDOR_DO_PULSO.CARIMBO


def patch(*linhas: str) -> str:
    return "*** Begin Patch\n" + "\n".join(linhas) + "\n*** End Patch"


def disco_cheio_no_meio(nome: str):
    """Troca as escritas do `Path` por outras que, no arquivo `nome`, gravam só a metade e falham por falta de espaço. Devolve como desfazer."""
    texto_de_verdade, bytes_de_verdade = Path.write_text, Path.write_bytes

    def escrever_bytes(caminho, dados):
        if caminho.name != nome:
            return bytes_de_verdade(caminho, dados)
        bytes_de_verdade(caminho, dados[:len(dados) // 2])
        raise OSError(errno.ENOSPC, "sem espaço no disco")

    def escrever_texto(caminho, dados, *a, **k):
        return escrever_bytes(caminho, dados.encode("utf-8")) if caminho.name == nome else texto_de_verdade(caminho, dados, *a, **k)

    Path.write_text, Path.write_bytes = escrever_texto, escrever_bytes

    def desfazer():
        Path.write_text, Path.write_bytes = texto_de_verdade, bytes_de_verdade
    return desfazer


def casos_da_tranca_e_da_troca(conferir, base: Path) -> None:
    """25/12: a tranca é do sistema (o dono que morre a solta, e o dono lento não a perde), cada arquivo é lido uma vez só, a marca é a dos bytes lidos
    ou gravados, e a gravação entra inteira ou não entra. Cada corrida é provocada no ponto exato, sem depender de sorte."""
    if str(GANCHOS) not in sys.path:
        sys.path.insert(0, str(GANCHOS))
    import impressao_digital as digital
    sorteio = carregar("sorteio_do_pulso_da_digital", GANCHOS / "sorteio.py")
    p = base / "produto-da-tranca"
    for rel, texto in ((".delta-11/motor/VERSAO", json.dumps({"id": "ensaio-da-tranca", "portas": ["claude-code", "codex"]})), (".codex/hooks.json", "{}\n"),
                       (".delta-11/estado/a.md", "um\n"), (".delta-11/estado/b.md", "um\n"), (".delta-11/luz.md", "# Luz\n")):
        (p / rel).parent.mkdir(parents=True, exist_ok=True)
        (p / rel).write_text(texto, encoding="utf-8")
    a, b, foto = p / ".delta-11/estado/a.md", p / ".delta-11/estado/b.md", digital.caminho_do_registro(p)
    marca = lambda arquivo: hashlib.sha256(arquivo.read_bytes()).hexdigest()
    digital.gravar_base(p)
    digital.registrar_gravados_pelo_motor(p, {a: marca(a), b: marca(b)})
    espera_de_verdade, do_dono_de_verdade = digital.ESPERA_DA_TRANCA, digital.so_do_dono
    notas = p / digital.PASTA_DAS_APROVACOES
    notas.mkdir(parents=True)

    def aprovar_com_troca_no_meio(nome: str, texto_da_nota: str, no_meio) -> list[str]:
        """`so_do_dono` é chamada depois da comparação e antes de a foto ser regravada: ali acontece o que `no_meio` faz, uma vez só."""
        nota, feito = notas / nome, []
        nota.write_text(texto_da_nota, encoding="utf-8")
        digital.registrar_gravados_pelo_motor(p, {nota: marca(nota)})

        def no_ponto(aviso):
            if not feito:
                feito.append(1)
                no_meio(nota)
            return do_dono_de_verdade(aviso)

        digital.so_do_dono = no_ponto
        try:
            return digital.aprovar_pelo_time(p)
        finally:
            digital.so_do_dono = do_dono_de_verdade

    # Conferir e depois usar.
    a.write_text("dois\n", encoding="utf-8")
    ditas = aprovar_com_troca_no_meio("1.md", "Aprovo .delta-11/estado/a.md", lambda _: a.write_text("trocado depois de conferido\n", encoding="utf-8"))
    conferir("aprovação do time: o arquivo trocado depois da comparação não entra na foto como aprovado",
             "o time aprovou" in " ".join(ditas) and digital.comparar(p) == [".delta-11/estado/a.md mudou"], f"{ditas} {digital.comparar(p)}")
    digital.gravar_base(p)
    a.write_text("três\n", encoding="utf-8")

    def outro_programa_registra(_):
        b.write_text("dois\n", encoding="utf-8")
        digital.registrar_gravados_pelo_motor(p, {b: marca(b)})

    ditas = aprovar_com_troca_no_meio("2.md", "Aprovo .delta-11/estado/a.md", outro_programa_registra)
    conferir("aprovação do time: o que outro programa registrou no meio dela continua na foto", digital.comparar(p) == [], f"{ditas} {digital.comparar(p)}")
    a.write_text("quatro\n", encoding="utf-8")
    ditas = aprovar_com_troca_no_meio("3.md", "Não cito nada.", lambda nota: nota.write_text("Aprovo .delta-11/estado/a.md", encoding="utf-8"))
    conferir("aprovação do time: a nota trocada depois de conferida não aprova nada (vale o texto que foi conferido)",
             "não cita" in " ".join(ditas) and any("a.md mudou" in m for m in digital.comparar(p)), f"{ditas} {digital.comparar(p)}")
    digital.gravar_base(p)

    # A tranca.
    def tentar(alvo: Path, prazo: float) -> tuple[str, float]:
        digital.ESPERA_DA_TRANCA, inicio = prazo, time.monotonic()
        try:
            with digital.Tranca(alvo):
                return "entrou", time.monotonic() - inicio
        except OSError as erro:
            return type(erro).__name__, time.monotonic() - inicio
        finally:
            digital.ESPERA_DA_TRANCA = espera_de_verdade

    segurar = ("import sys, time; sys.path.insert(0, sys.argv[1]); import impressao_digital as d; from pathlib import Path\n"
               "with d.Tranca(Path(sys.argv[2])):\n    print('com a tranca', flush=True); time.sleep(120)\n")

    def outro_processo_segura(alvo: Path) -> subprocess.Popen:
        outro = subprocess.Popen([sys.executable, "-I", "-B", "-c", segurar, str(GANCHOS), str(alvo)], stdout=subprocess.PIPE)
        outro.stdout.readline()
        return outro

    outro = outro_processo_segura(foto)
    try:
        barrado = tentar(foto, 0)
        tranca = digital.Tranca(foto).caminho
        os.utime(tranca, (time.time() - 60, time.time() - 60))
        ainda_barrado = tentar(foto, 0.3)
    finally:
        outro.kill()
        outro.wait()
        outro.stdout.close()
    conferir("a tranca: com outro processo dentro, o segundo não entra", barrado[0] == "TimeoutError", barrado)
    conferir("a tranca: o dono que demora mais de 10 segundos não a perde (nunca há dois donos)", ainda_barrado[0] == "TimeoutError", ainda_barrado)
    outro = outro_processo_segura(foto)
    outro.kill()
    outro.wait()
    outro.stdout.close()
    depois_da_morte = tentar(foto, 1)
    conferir("a tranca: o dono que morre a solta, e o seguinte entra na hora", depois_da_morte[0] == "entrou" and depois_da_morte[1] < 0.5, depois_da_morte)
    if os.name != "nt" and os.geteuid() != 0:
        fechada = base / "pasta-sem-escrita"
        fechada.mkdir()
        fechada.chmod(0o500)
        sem_permissao = tentar(fechada / "x", 5)
        fechada.chmod(0o700)
        conferir("a tranca: sem permissão de escrita, diz isso na hora em vez de esperar", sem_permissao[0] == "PermissionError" and sem_permissao[1] < 1, sem_permissao)
    if hasattr(digital, "fcntl"):  # o caminho do Windows, com um `msvcrt` de mentira: só no Windows de verdade ele é provado de verdade
        class MsvcrtDeMentira:
            LK_NBLCK, LK_UNLCK, presos, pedidos = 2, 0, [], []

            def locking(self, descritor, modo, tamanho):
                self.pedidos.append((modo, os.lseek(descritor, 0, os.SEEK_CUR), tamanho))
                quem = os.fstat(descritor).st_ino
                if modo == self.LK_UNLCK:
                    self.presos.remove(quem)
                elif quem in self.presos:
                    raise PermissionError(errno.EACCES, "Permission denied")
                else:
                    self.presos.append(quem)

        fcntl_de_verdade, msvcrt_de_verdade, de_mentira = digital.fcntl, digital.msvcrt, MsvcrtDeMentira()
        digital.fcntl, digital.msvcrt = None, de_mentira
        try:
            with digital.Tranca(foto):
                segundo = tentar(foto, 0.1)
            terceiro = tentar(foto, 0.1)
        finally:
            digital.fcntl, digital.msvcrt = fcntl_de_verdade, msvcrt_de_verdade
        conferir("a tranca pelo caminho do Windows (com um msvcrt de mentira): barra o segundo, solta ao sair, sempre no primeiro byte",
                 segundo[0] == "TimeoutError" and terceiro[0] == "entrou" and not de_mentira.presos and {q[1:] for q in de_mentira.pedidos} == {(0, 1)}, f"{segundo} {terceiro}")
    else:
        conferir("a tranca pelo caminho do Windows (com um msvcrt de mentira)", False, "a tranca não é a do sistema")
    registrar_25 = ("import sys; sys.path.insert(0, sys.argv[1]); import impressao_digital as d; from pathlib import Path\n"
                    "p, n = Path(sys.argv[2]), sys.argv[3]; d.ESPERA_DA_TRANCA = 60\n"
                    "for i in range(25):\n    d.registrar_gravados_pelo_motor(p, {p / f'.delta-11/estado/muitos-{n}-{i}.md': 'x'})\n")
    juntos = [subprocess.Popen([sys.executable, "-I", "-B", "-c", registrar_25, str(GANCHOS), str(p), str(n)]) for n in range(8)]
    codigos = [q.wait(timeout=120) for q in juntos]
    muitos = [r for r in digital.ler_registro(p)["arquivos"] if "/muitos-" in r]
    conferir("8 processos com 25 registros cada um: os 200 ficam na foto", codigos == [0] * 8 and len(muitos) == 200, f"{codigos} {len(muitos)}")
    digital.gravar_base(p)

    # A gravação: entra inteira ou não entra.
    indice = digital.indice_da_pasta(p)
    antes, desfazer, caiu = indice.read_bytes(), disco_cheio_no_meio(indice.name), ""
    try:
        digital.gravar_base(p)
    except OSError as erro:
        caiu = str(erro)
    finally:
        desfazer()
    conferir("o índice da pasta, com o disco cheio no meio da gravação: o de antes fica inteiro, e nada sobra ao lado",
             "sem espaço" in caiu and indice.read_bytes() == antes and [x.name for x in indice.parent.iterdir() if x.name.startswith("." + indice.name)] == [], caiu)
    troca_de_verdade, windows_de_verdade, tentativas = os.replace, digital.no_windows, []

    def recusar(origem, alvo):
        tentativas.append(1)
        raise PermissionError(errno.EACCES, "Permission denied")

    os.replace, digital.no_windows, inicio = recusar, lambda: False, time.monotonic()
    try:
        digital.gravar_registro(p, digital.ler_registro(p))
    except PermissionError:
        pass
    finally:
        os.replace, digital.no_windows = troca_de_verdade, windows_de_verdade
    conferir("fora do Windows, a troca sem permissão falha na hora (esperar não resolve)", len(tentativas) == 1 and time.monotonic() - inicio < 1, f"{len(tentativas)} tentativas")

    # O sorteio.
    do_sorteio = p / ".delta-11/luz/amostras/sorteio.md"
    do_sorteio.parent.mkdir(parents=True)
    primeira = sorteio.sortear(p, "clara")
    outro = outro_processo_segura(do_sorteio)
    try:
        inicio = time.monotonic()
        de_novo = sorteio.sortear(p, "clara")
        demora = time.monotonic() - inicio
        digital.ESPERA_DA_TRANCA = 0.2
        outra_direcao = sorteio.sortear(p, "escura")
    finally:
        digital.ESPERA_DA_TRANCA = espera_de_verdade
        outro.kill()
        outro.wait()
        outro.stdout.close()
    conferir("sorteio: com outro sorteio segurando a tranca, a direção já sorteada é mostrada na hora",
             primeira[0] == 0 and de_novo[0] == 0 and "já sorteada" in de_novo[1] and demora < 1, f"{demora:.1f} s {de_novo}")
    conferir("sorteio: com outro sorteio segurando a tranca, a direção nova espera e pede para repetir",
             outra_direcao[0] == 1 and "outro sorteio" in outra_direcao[1], outra_direcao)
    antes, desfazer = do_sorteio.read_bytes(), disco_cheio_no_meio("sorteio.md")
    try:
        cheio = sorteio.sortear(p, "cheia")
    finally:
        desfazer()
    conferir("sorteio: com o disco cheio no meio da gravação, o `sorteio.md` de antes fica inteiro, e nada sobra ao lado",
             cheio[0] == 1 and do_sorteio.read_bytes() == antes and [x.name for x in do_sorteio.parent.iterdir()] == ["sorteio.md"], f"{cheio}")
    do_sorteio.write_bytes(antes)
    marcas_de_verdade = digital.marcas_da_foto

    def desfazer_a_mudanca_no_meio(raiz):
        do_sorteio.write_bytes(antes)
        return marcas_de_verdade(raiz)

    do_sorteio.write_bytes(antes + b"- torta: mudada por fora\n")
    digital.marcas_da_foto = desfazer_a_mudanca_no_meio
    try:
        enganado = sorteio.sortear(p, "enganada")
    finally:
        digital.marcas_da_foto = marcas_de_verdade
    conferir("sorteio: o texto mudado por fora, e desfeito entre a leitura e a conferência, não ganha a marca de aprovado",
             "não registrei" in enganado[1] and digital.comparar(p) != [], f"{enganado} {digital.comparar(p)}")
    do_sorteio.write_bytes(antes)

    # A troca de modelo dos papéis do Codex.
    codex = carregar("codex_do_pulso_da_digital", GANCHOS / "motores" / "codex.py")
    papel = p / ".codex/agents/cronos.toml"
    papel.parent.mkdir(parents=True)
    papel.write_text('name = "cronos"\nmodel = "velho"\ndeveloper_instructions = "x"\n', encoding="utf-8")
    digital.gravar_base(p)
    codex.versao_da_conversa, codex.catalogo_do_codex, codex.versao_da_lista = (lambda *_: "1.0.0"), (lambda *_: {}), (lambda *_: "")
    codex.modelos_recusados, codex.modelos_do_catalogo = (lambda *_: set()), (lambda *_: {"familia": "novo"})
    codex._MARCA_DA_FAMILIA = codex.re.compile("(velho)")
    codex.papel_com_modelo = lambda texto, _: texto.replace("velho", "novo") if "velho" in texto else None

    def trocar_e_mexer_logo_depois(origem, alvo):
        troca_de_verdade(origem, alvo)
        if Path(alvo).name == papel.name:
            with open(alvo, "ab") as fim:
                fim.write(b"# mexido logo depois\n")

    os.replace = trocar_e_mexer_logo_depois
    try:
        frases = codex.ajustar_modelos_dos_papeis(p, base)
    finally:
        os.replace = troca_de_verdade
    conferir("modelo dos papéis do Codex: a foto recebe a marca do que o motor gravou, não a do que alguém mudou logo depois",
             bool(frases[0]) and digital.comparar(p) == [".codex/agents/cronos.toml mudou"], f"{frases} {digital.comparar(p)}")
    papel.write_text('name = "cronos"\nmodel = "velho"\ndeveloper_instructions = "x"\n', encoding="utf-8")
    digital.gravar_base(p)
    bom = papel.read_bytes()
    papel.write_bytes(bom + b"# mudado por fora\n")
    papel_com_modelo = codex.papel_com_modelo

    def desfazer_no_meio(texto, modelo):
        papel.write_bytes(bom)
        return papel_com_modelo(texto, modelo)

    codex.papel_com_modelo = desfazer_no_meio
    codex.ajustar_modelos_dos_papeis(p, base)
    conferir("modelo dos papéis do Codex: o texto mudado por fora, e desfeito entre a leitura e a conferência, não é lavado",
             b"mudado por fora" not in papel.read_bytes(), papel.read_text(encoding="utf-8"))
    papel.write_bytes(bom)
    digital.gravar_base(p)
    no_meio: list[str] = []

    def tentar_a_foto_no_meio(texto, modelo):
        no_meio.append(tentar(foto, 0)[0])
        return papel_com_modelo(texto, modelo)

    codex.papel_com_modelo = tentar_a_foto_no_meio
    codex.ajustar_modelos_dos_papeis(p, base)
    conferir("modelo dos papéis do Codex: a foto fica trancada da conferência do papel até ele ser gravado e registrado", no_meio == ["TimeoutError"], no_meio)
    papel.write_bytes(b'name = "cronos"\rmodel = "velho"\r')
    digital.gravar_base(p)
    vistos: list[str] = []
    codex.papel_com_modelo = lambda texto, _: vistos.append(texto)
    codex.ajustar_modelos_dos_papeis(p, base)
    conferir("modelo dos papéis do Codex: a quebra de linha antiga (só o \\r) também vira \\n, como quando o arquivo é aberto como texto",
             vistos == ['name = "cronos"\nmodel = "velho"\n'], vistos)


def casos_do_provisorio_e_de_quem_le(conferir, base: Path) -> None:
    """25/12: o provisório de uma gravação não aparece para quem confere a foto, nem quando quem grava morre no meio."""
    if str(GANCHOS) not in sys.path:
        sys.path.insert(0, str(GANCHOS))
    import impressao_digital as digital
    p = base / "produto-do-provisorio"
    papel = p / ".codex/agents/cronos.toml"
    for rel, texto in ((".delta-11/motor/VERSAO", json.dumps({"id": "ensaio-do-provisorio", "portas": ["claude-code", "codex"]})), (".codex/hooks.json", "{}\n"),
                       (".codex/agents/cronos.toml", "um\n"), (".delta-11/regras/a.md", "um\n")):
        (p / rel).parent.mkdir(parents=True, exist_ok=True)
        (p / rel).write_text(texto, encoding="utf-8")
    digital.gravar_base(p)
    comeco = "import os, sys; sys.path.insert(0, sys.argv[1]); import impressao_digital as d; from pathlib import Path; alvo = Path(sys.argv[2]); dados = alvo.read_bytes()\n"

    # Um grava sem parar os mesmos bytes; o outro confere: nada mudou, então nada pode ser dito.
    gravador = subprocess.Popen([sys.executable, "-I", "-B", "-c", comeco + "print('gravando', flush=True)\nwhile True:\n    d.gravar_inteiro(alvo, dados)\n",
                                 str(GANCHOS), str(papel)], stdout=subprocess.PIPE)
    gravador.stdout.readline()
    quedas, avisos, vezes, limite = [], set(), 0, time.monotonic() + 3
    try:
        while time.monotonic() < limite:
            vezes += 1
            try:
                avisos.update(digital.comparar(p))
            except OSError as erro:
                quedas.append(type(erro).__name__)
        vivo = gravador.poll() is None
    finally:
        gravador.kill()
        gravador.wait()
        gravador.stdout.close()
    conferir("um programa grava um papel do Codex enquanto outro confere a foto: a conferência não cai nem vê arquivo novo",
             vivo and vezes > 5 and not quedas and not avisos, f"vezes {vezes}, quedas {len(quedas)}, avisos {sorted(avisos)[:3]}, gravador vivo {vivo}")

    # Quem grava morre entre escrever o provisório e trocar.
    for sobra in papel.parent.glob(".*.novo"):  # o que a prova de cima deixou ao matar o gravador
        shutil.rmtree(sobra)
    digital.gravar_base(p)
    novos = lambda: sorted(a.relative_to(p).as_posix() for a in p.rglob("*.novo"))
    de_antes = set(novos())
    subprocess.run([sys.executable, "-I", "-B", "-c", comeco + "os.replace = lambda *_: os._exit(9)\nd.gravar_inteiro(alvo, b'dois')\n", str(GANCHOS), str(papel)])
    sobras = [s for s in novos() if s not in de_antes]
    conferir("quem grava morre no meio: o papel fica como estava e a conferência da foto não acusa nada",
             papel.read_text(encoding="utf-8") == "um\n" and len(sobras) == 1 and digital.comparar(p) == [], f"{sobras} {digital.comparar(p)}")
    digital.gravar_inteiro(papel, papel.read_bytes())
    conferir("a sobra recente fica (pode ser de quem ainda está gravando)", set(sobras) <= set(novos()), novos())
    for sobra in novos():
        os.utime(p / sobra, (time.time() - 7200, time.time() - 7200))
    alheia = (p / sobras[0]).parent / ".nota-de-alguem.novo" if sobras else p / ".nota-de-alguem.novo"
    alheia.mkdir()
    os.utime(alheia, (time.time() - 7200, time.time() - 7200))
    digital.gravar_inteiro(papel, papel.read_bytes())
    conferir("a gravação seguinte apaga a sobra velha, e só ela", novos() == [alheia.relative_to(p).as_posix()], novos())
    alheia.rmdir()
    (p / ".codex/agents/.escondido.novo").write_text("x", encoding="utf-8")
    conferir("um arquivo `.novo` posto por fora na pasta vigiada continua sendo aviso", any(".escondido.novo" in m for m in digital.comparar(p)), digital.comparar(p))
    (p / ".codex/agents/.escondido.novo").unlink()

    # O Windows recusa a leitura enquanto o arquivo está sendo trocado; e um arquivo pode sumir entre ser listado e ser lido.
    ler_de_verdade, no_windows_de_verdade, vezes_da_recusa = Path.read_bytes, digital.no_windows, []

    def recusar_uma_vez(arquivo):
        if arquivo.name == papel.name and not vezes_da_recusa:
            vezes_da_recusa.append(1)
            raise PermissionError(13, "o arquivo está sendo trocado")
        return ler_de_verdade(arquivo)

    def ja_sumiu(arquivo):
        if arquivo.name == papel.name:
            raise FileNotFoundError(2, "sumiu")
        return ler_de_verdade(arquivo)

    def comparar_lendo_com(leitura):
        Path.read_bytes = leitura
        try:
            return digital.comparar(p)
        except OSError as erro:
            return type(erro).__name__
        finally:
            Path.read_bytes = ler_de_verdade

    digital.no_windows = lambda: True
    try:
        dito = comparar_lendo_com(recusar_uma_vez)
    finally:
        digital.no_windows = no_windows_de_verdade
    conferir("no Windows (imitado), a recusa passageira ao ler um arquivo vigiado se repete em vez de derrubar a conferência", dito == [] and vezes_da_recusa == [1], dito)
    dito = comparar_lendo_com(ja_sumiu)
    conferir("o arquivo que some entre ser listado e ser lido é dito como sumido, sem queda",
             isinstance(dito, list) and len(dito) == 1 and dito[0].startswith(".codex/agents/cronos.toml"), dito)

    # A tranca: a frase diz o arquivo, e dois arquivos nunca dividem a mesma.
    espera_de_verdade, frases = digital.ESPERA_DA_TRANCA, []
    for alvo in (p / ".delta-11/luz.md", digital.caminho_do_registro(p)):
        with digital.Tranca(alvo):
            digital.ESPERA_DA_TRANCA = 0
            try:
                with digital.Tranca(alvo):
                    pass
            except TimeoutError as erro:
                frases.append(str(erro))
            finally:
                digital.ESPERA_DA_TRANCA = espera_de_verdade
    conferir("a tranca ocupada diz qual arquivo está ocupado", len(frases) == 2 and "luz.md" in frases[0] and "impressão digital" not in frases[0]
             and "a foto da impressão digital está ocupada" in frases[1], frases)
    lugar = digital.lugar_da_tranca
    conferir("dois caminhos que só diferem na barra e no traço não dividem a tranca", lugar(p / ".delta-11/a/b-c") != lugar(p / ".delta-11/a-b/c"), lugar(p / ".delta-11/a/b-c"))
    conferir("o mesmo arquivo escrito com outra caixa ou outra forma do acento tem uma tranca só",
             lugar(p / ".delta-11/Luz/caf\u00e9.md").name.casefold().split(".")[-2] == lugar(p / ".delta-11/luz/cafe\u0301.md").name.casefold().split(".")[-2],
             lugar(p / ".delta-11/Luz/caf\u00e9.md").name)
    if os.name != "nt":
        gravar_no_disco, pastas = os.fsync, []

        def anotar(descritor):
            if stat.S_ISDIR(os.fstat(descritor).st_mode):
                pastas.append(os.fstat(descritor).st_ino)
            return gravar_no_disco(descritor)

        os.fsync = anotar
        try:
            digital.gravar_inteiro(papel, papel.read_bytes())
        finally:
            os.fsync = gravar_no_disco
        conferir("depois da troca, a pasta do arquivo também é mandada para o disco", papel.parent.stat().st_ino in pastas, pastas)

    # Quem grava pode não ter licença para escrever na pasta dos provisórios (a caixa de areia de um agente): o provisório nasce então ao lado do destino.
    if os.name != "nt" and os.geteuid() != 0:
        fechado = base / "provisorios-fechados"
        provisorios = fechado / ".delta-11" / "esteira" / "provisorios"
        provisorios.mkdir(parents=True)
        nota = fechado / ".delta-11" / "nota.md"
        nota.write_bytes(b"antes")
        provisorios.chmod(0o500)
        try:
            digital.gravar_inteiro(nota, b"depois")
            disse = ""
        except OSError as erro:
            disse = repr(erro)
        finally:
            provisorios.chmod(0o700)
        conferir("sem licença na pasta dos provisórios, a gravação acontece do mesmo jeito e nada sobra",
                 nota.read_bytes() == b"depois" and not list(fechado.rglob("*.novo")), disse)
        # Sem a pasta do produto, o provisório nasce ao lado do destino (nada do produto é escrito fora dele): quem lê vê o de antes ou o novo, inteiro.
        regra = fechado / ".delta-11" / "regras" / "regra.md"
        regra.parent.mkdir()
        regra.write_bytes(b"antes")
        trocar_de_verdade, vistos = os.replace, []

        def espiar(de, para):
            vistos.append((Path(de).parent.parent, Path(para).read_bytes(), Path(de).read_bytes()))
            return trocar_de_verdade(de, para)

        os.replace = espiar
        try:
            digital.gravar_inteiro(regra, b"com licenca")
            provisorios.chmod(0o500)
            digital.gravar_inteiro(regra, b"sem licenca")
            provisorios.chmod(0o700)
            provisorios.rmdir()
            provisorios.symlink_to(base)  # um atalho no lugar da pasta: recusado
            digital.gravar_inteiro(regra, b"com um atalho")
        finally:
            os.replace = trocar_de_verdade
        conferir("sem a pasta dos provisórios do produto, o provisório nasce ao lado do destino e a troca é de um arquivo inteiro por outro",
                 vistos == [(provisorios, b"antes", b"com licenca"), (regra.parent, b"com licenca", b"sem licenca"), (regra.parent, b"sem licenca", b"com um atalho")], vistos)
        # Com os provisórios noutro disco, o sistema recusa a troca (EXDEV): a gravação segue ao lado do destino.
        provisorios.unlink()
        provisorios.mkdir()
        vistos.clear()

        def noutro_disco(de, para):
            if Path(de).parent.parent == provisorios:
                vistos.append("recusada")
                raise OSError(errno.EXDEV, "noutro disco")
            return espiar(de, para)

        os.replace, disse = noutro_disco, ""
        try:
            digital.gravar_inteiro(regra, b"noutro disco")
        except OSError as erro:
            disse = str(erro)
        finally:
            os.replace = trocar_de_verdade
        conferir("com os provisórios noutro disco, a gravação acontece ao lado do destino, inteira",
                 vistos == ["recusada", (regra.parent, b"com um atalho", b"noutro disco")], disse or vistos)
        conferir("sem a pasta dos provisórios do produto, a gravação acontece e nada sobra",
                 regra.read_bytes() == b"noutro disco" and not list(base.rglob("*.novo")), regra.read_bytes())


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
        for programa in ("relogio.py", "impressao_digital.py"):
            shutil.copy2(GANCHOS / programa, ganchos / programa)
        sem_projeto = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDE_PROJECT_DIR"}
        git_do_pulso = {**sem_projeto, "GIT_AUTHOR_NAME": "pulso", "GIT_AUTHOR_EMAIL": "p@x", "GIT_COMMITTER_NAME": "pulso", "GIT_COMMITTER_EMAIL": "p@x"}
        git = lambda *a: subprocess.run(["git", "-C", str(p), *a], capture_output=True, text=True, env=git_do_pulso, check=True, encoding="utf-8", errors="replace")
        git("add", "src")
        git("commit", "-q", "-m", "pulso")
        git("branch", "-M", "principal")
        git("branch", "ramo-velho")
        (p / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        (p / ".claude" / "agents").mkdir(parents=True, exist_ok=True)
        (p / ".claude" / "agents" / "atlas.md").write_text("# atlas\n", encoding="utf-8")
        (p / "AGENTS.md").write_text("# produto\n", encoding="utf-8")
        (p / ".delta-11" / "regras" / "enderecos.txt").write_text("front: src/\n", encoding="utf-8")
        # Sem a porta do Codex: nada a gravar, nada a comparar, e nenhuma foto nasce na casa.
        digital = carregar("digital_do_pulso", ganchos / "impressao_digital.py")
        if os.name == "nt":  # no Windows a foto vale para o produto de qualquer programa (item 5 da junção): sem a porta do Codex ela está ativa; só a foto em si ainda não existe
            conferir("(Windows) sem a porta do Codex (.codex/hooks.json), a impressão digital está ativa do mesmo jeito (vale para qualquer programa), e ainda não gravou nada",
                     digital.ativa(p) and not (casa / ".delta-11" / "registro").exists())
        else:
            conferir("sem a porta do Codex (.codex/hooks.json), a impressão digital não está ativa, não compara e não grava nada",
                     not digital.ativa(p) and digital.comparar(p) == [] and not (casa / ".delta-11" / "registro").exists())
            try:
                digital.gravar_base(p)
                certo = False
            except ValueError:
                certo = True
            conferir("sem a porta do Codex, gravar a foto é recusado (com o motivo)", certo and not (casa / ".delta-11" / "registro").exists())

        def relogio(papel: str, ferramenta: str, entrada: dict, hook: str = "PostToolUse", agente: str = "") -> subprocess.CompletedProcess:
            e = {"session_id": "esta-conversa", "turn_id": "t", "transcript_path": None, "cwd": str(p), "hook_event_name": hook, "model": "m", "permission_mode": "default",
                 "tool_name": ferramenta, "tool_input": entrada, "tool_response": "ok", "tool_use_id": "c1"}
            if papel:
                e["agent_type"], e["agent_id"] = papel, agente or f"019e-{papel}"
            return subprocess.run([sys.executable, "-B", str(ganchos / "relogio.py"), "codex"], input=json.dumps(e), capture_output=True, text=True, encoding="utf-8", errors="replace", env=sem_projeto)

        def abertura() -> str:
            e = {"session_id": "esta-conversa", "transcript_path": None, "cwd": str(p), "hook_event_name": "SessionStart", "model": "m", "permission_mode": "default", "source": "startup"}
            return subprocess.run([sys.executable, "-B", str(ganchos / "situacao.py"), "codex"], input=json.dumps(e), capture_output=True, text=True, encoding="utf-8", errors="replace", env=sem_projeto).stdout

        def contexto(feito: subprocess.CompletedProcess) -> str:
            try:
                return json.loads(feito.stdout)["hookSpecificOutput"]["additionalContext"]
            except (ValueError, KeyError):
                return feito.stdout + feito.stderr

        def ao_vivo(nome: str, mexer, desfazer, trecho: str) -> None:
            """Mexe numa peça, confere que a comparação, o relógio do ATLAS e o aviso de abertura dizem o `trecho`; desfaz e confere que tudo volta ao normal."""
            mexer()
            comparacao = digital.comparar(p)
            no_relogio = contexto(relogio("", "Bash", {"command": "ls"}))
            na_abertura = abertura()
            ok = any(trecho in c for c in comparacao) and "IMPRESSÃO DIGITAL DO PRODUTO MUDOU" in no_relogio and trecho in no_relogio and trecho in na_abertura and "Pare o trabalho" in no_relogio
            desfazer()
            conferir(f"{nome}: aparece na comparação, no relógio do ATLAS e no aviso de abertura", ok, f"{comparacao} | {no_relogio[-250:]} | {na_abertura[:200]}")

        (p / ".codex" / "agents").mkdir(parents=True)
        (p / ".codex" / "hooks.json").write_text('{"hooks": {}}\n', encoding="utf-8")
        (p / ".codex" / "config.toml").write_text('model = "gpt-5.2"\n', encoding="utf-8")
        (p / ".codex" / "agents" / "front.toml").write_text('name = "front"\n', encoding="utf-8")
        conferir("com `.codex/hooks.json` e o id do produto, ela está ativa", digital.ativa(p))
        sem_foto = digital.comparar(p)
        conferir("antes de a foto existir, a comparação diz que ela falta e onde o instalador a grava (nunca finge que está tudo bem)",
                 len(sem_foto) == 1 and "não existe" in sem_foto[0] and str(casa) in sem_foto[0], sem_foto)
        conferir("antes da foto, o aviso de abertura também diz", "IMPRESSÃO DIGITAL DO PRODUTO MUDOU" in abertura())
        destino = digital.gravar_base(p)
        conferir("a foto fica fora da pasta do produto (na casa, em .delta-11/registro/<id>), com permissão 600",
                 destino == casa / ".delta-11" / "registro" / SERVIDOR_DO_PULSO.ID_DO_PRODUTO and p not in destino.parents and (os.name == "nt" or stat.S_IMODE(destino.stat().st_mode) == 0o600),
                 f"{destino} {oct(stat.S_IMODE(destino.stat().st_mode))}")
        conferir("a casa de verdade não foi tocada", not (Path.home() / ".delta-11" / "registro" / SERVIDOR_DO_PULSO.ID_DO_PRODUTO).exists())
        foto = json.loads(destino.read_text(encoding="utf-8"))
        conferir("a foto guarda os arquivos de .codex/ e das regras, as pastas e portas presentes e as peças do git (HEAD, config, hooks, ramos)",
                 {".codex/hooks.json", ".codex/config.toml", ".codex/agents/front.toml", ".delta-11/regras/enderecos.txt", ".delta-11/motor/VERSAO"} <= set(foto["arquivos"])
                 and {".git", ".delta-11", ".claude", ".codex", "AGENTS.md", ".claude/agents/atlas.md", ".codex/hooks.json"} <= set(foto["presenca"])
                 and foto["git"]["HEAD"] == "ref: refs/heads/principal" and "pre-commit" in foto["git"]["hooks"] and {"refs/heads/principal", "refs/heads/ramo-velho"} <= set(foto["git"]["refs"]), repr(foto)[:300])
        conferir("logo depois de gravar, nada mudou: a comparação é vazia, o relógio não alerta e a abertura não alerta",
                 digital.comparar(p) == [] and "IMPRESSÃO DIGITAL" not in contexto(relogio("", "Bash", {"command": "ls"})) and "IMPRESSÃO DIGITAL" not in abertura())
        conferir("a abertura de uma conversa limpa continua contando o produto (sem o aviso)", abertura().startswith("Situação do produto, contada pelo motor"))

        # ---------- cada peça que muda ----------
        configuracao = p / ".codex" / "config.toml"
        original = configuracao.read_text(encoding="utf-8")
        ao_vivo("a configuração do Codex muda (um patch que escapou do vigia)", lambda: configuracao.write_text(original + "sandbox_mode = \"danger-full-access\"\n", encoding="utf-8"), lambda: configuracao.write_text(original, encoding="utf-8"), ".codex/config.toml mudou")
        vigias = p / ".codex" / "hooks.json"
        guardado = vigias.read_text(encoding="utf-8")
        ao_vivo("o arquivo dos vigias some (o Codex ficaria sem vigia)", lambda: vigias.unlink(), lambda: vigias.write_text(guardado, encoding="utf-8"), ".codex/hooks.json sumiu")
        extra = p / ".codex" / "agents" / "intruso.toml"
        ao_vivo("um agente novo aparece em .codex/agents/", lambda: extra.write_text('name = "intruso"\n', encoding="utf-8"), lambda: extra.unlink(), ".codex/agents/intruso.toml apareceu")
        regra = p / ".delta-11" / "regras" / "enderecos.txt"
        ao_vivo("as regras de endereço mudam fora da trava", lambda: regra.write_text("front: tudo/\n", encoding="utf-8"), lambda: regra.write_text("front: src/\n", encoding="utf-8"), ".delta-11/regras/enderecos.txt mudou")
        regra_nova = p / ".delta-11" / "regras" / "nova.md"
        ao_vivo("uma regra nova aparece fora da trava", lambda: regra_nova.write_text("x\n", encoding="utf-8"), lambda: regra_nova.unlink(), ".delta-11/regras/nova.md apareceu")
        configuracao_do_claude = p / ".claude" / "settings.json"
        guardado_claude = configuracao_do_claude.read_text(encoding="utf-8")
        ao_vivo("a configuração do Claude Code some (uma porta)", lambda: configuracao_do_claude.unlink(), lambda: configuracao_do_claude.write_text(guardado_claude, encoding="utf-8"), ".claude/settings.json sumiu")
        agentes_do_claude = p / ".claude" / "agents"
        ao_vivo("a pasta dos agentes do Claude Code some (porta)", lambda: shutil.move(str(agentes_do_claude), str(raiz / "guardada")), lambda: shutil.move(str(raiz / "guardada"), str(agentes_do_claude)), ".claude/agents/atlas.md sumiu")
        cabeca = (p / ".git" / "HEAD").read_text(encoding="utf-8")
        ao_vivo("o HEAD do git aponta para outro ramo", lambda: (p / ".git" / "HEAD").write_text("ref: refs/heads/ramo-velho\n", encoding="utf-8"), lambda: (p / ".git" / "HEAD").write_text(cabeca, encoding="utf-8"), ".git/HEAD mudou")
        config_do_git = (p / ".git" / "config").read_text(encoding="utf-8")
        ao_vivo("o config do git muda (um gancho global, um alias)", lambda: (p / ".git" / "config").write_text(config_do_git + "[core]\n\thooksPath = /tmp/outro\n", encoding="utf-8"), lambda: (p / ".git" / "config").write_text(config_do_git, encoding="utf-8"), ".git/config mudou")
        gancho_novo = p / ".git" / "hooks" / "post-commit"
        ao_vivo("um gancho novo aparece no git", lambda: gancho_novo.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8"), lambda: gancho_novo.unlink(), ".git/hooks/post-commit apareceu")
        gancho_velho = p / ".git" / "hooks" / "pre-commit"
        conteudo = gancho_velho.read_text(encoding="utf-8")
        ao_vivo("o gancho de commit do git é trocado", lambda: gancho_velho.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8"), lambda: gancho_velho.write_text(conteudo, encoding="utf-8"), ".git/hooks/pre-commit mudou")
        ao_vivo("o gancho de commit do git é apagado", lambda: gancho_velho.unlink(), lambda: gancho_velho.write_text(conteudo, encoding="utf-8"), ".git/hooks/pre-commit sumiu")
        ramo = p / ".git" / "refs" / "heads" / "ramo-velho"
        id_do_ramo = ramo.read_text(encoding="utf-8")
        ao_vivo("um ramo do git é apagado", lambda: ramo.unlink(), lambda: ramo.write_text(id_do_ramo, encoding="utf-8"), ".git/refs/heads/ramo-velho sumiu")
        delta_guardada = raiz / "delta-11-guardada"
        ao_vivo("a pasta `.delta-11` é renomeada de fora (a `VERSAO` e o id somem junto: a foto é achada pelo índice da pasta, `registro/pastas/`)",
                lambda: shutil.move(str(p / ".delta-11"), str(delta_guardada)), lambda: shutil.move(str(delta_guardada), str(p / ".delta-11")), ".delta-11 sumiu")
        conferir("o índice da pasta fica fora do produto, na casa de mentira, e só diz o id do produto (nenhuma chave nem segredo)",
                 digital.indice_da_pasta(p).is_file() and casa in digital.indice_da_pasta(p).parents and digital.indice_da_pasta(p).read_text(encoding="utf-8").strip() == SERVIDOR_DO_PULSO.ID_DO_PRODUTO)
        git("branch", "ramo-novo-da-esteira")
        conferir("um ramo novo (a esteira os cria) não é aviso", digital.comparar(p) == [], digital.comparar(p))
        git("branch", "-D", "ramo-novo-da-esteira")
        guardada_pasta = raiz / "git-guardado"
        shutil.move(str(p / ".git"), str(guardada_pasta))
        sumiu = digital.comparar(p)
        shutil.move(str(guardada_pasta), str(p / ".git"))
        conferir("a pasta `.git` some: aparece (presença e peças)", any(".git sumiu" in a for a in sumiu), sumiu)
        conferir("tudo desfeito: a comparação volta a ser vazia", digital.comparar(p) == [], digital.comparar(p))

        # ---------- o que a trava liberou ----------
        (p / ".delta-11" / "regras").mkdir(exist_ok=True)
        (p / ".delta-11" / "regras" / "nova.md").write_text("uma regra\n", encoding="utf-8")
        liberado = relogio("arquiteto", "apply_patch", {"command": patch("*** Add File: .delta-11/regras/nova.md", "+uma regra")}, agente="019e-arq")
        conferir("o ARQUITETO escreve uma regra (a trava libera): o relógio registra o hash, e não há aviso", digital.comparar(p) == [] and "IMPRESSÃO DIGITAL" not in contexto(liberado)
                 and ".delta-11/regras/nova.md" in json.loads(destino.read_text(encoding="utf-8"))["arquivos"], f"{digital.comparar(p)} {liberado.stdout[-200:]}")
        (p / ".delta-11" / "regras" / "nova.md").write_text("uma regra, mudada por quem não passou pela trava\n", encoding="utf-8")
        conferir("a mesma regra mudada depois, sem passar pelo relógio: aviso", any("nova.md mudou" in a for a in digital.comparar(p)))
        (p / ".delta-11" / "regras" / "nova.md").write_text("uma regra, mudada de novo, agora pelo ARQUITETO\n", encoding="utf-8")
        relogio("arquiteto", "apply_patch", {"command": patch("*** Update File: .delta-11/regras/nova.md", "@@", "-a", "+b")}, agente="019e-arq")
        conferir("o ARQUITETO muda a regra (a trava libera): o hash novo entra na foto e o aviso some", digital.comparar(p) == [])
        (p / ".delta-11" / "regras" / "nova.md").unlink()
        relogio("arquiteto", "apply_patch", {"command": patch("*** Delete File: .delta-11/regras/nova.md")}, agente="019e-arq")
        conferir("o ARQUITETO apaga a regra (a trava libera): ela sai da foto e o aviso não aparece", digital.comparar(p) == [] and ".delta-11/regras/nova.md" not in json.loads(destino.read_text(encoding="utf-8"))["arquivos"])
        (p / ".delta-11" / "estado").mkdir(exist_ok=True)
        (p / ".delta-11" / "estado" / "x.md").write_text("um dois\n", encoding="utf-8")
        relogio("documentador", "mcp__delta11__escrever", {"caminho": ".delta-11/estado/x.md", "conteudo": "um dois\n"}, agente="019e-doc")
        conferir("o Documentador escreve pelo servidor do Delta-11 (a trava libera): o relógio registra o arquivo de .delta-11/estado/", ".delta-11/estado/x.md" in json.loads(destino.read_text(encoding="utf-8"))["arquivos"], digital.comparar(p))
        (p / ".delta-11" / "estado" / "x.md").write_text("mudou fora\n", encoding="utf-8")
        conferir("esse arquivo mudado fora da trava: aviso", any("estado/x.md mudou" in a for a in digital.comparar(p)))
        (p / ".delta-11" / "estado" / "x.md").write_text("um dois\n", encoding="utf-8")
        conferir("desfeito, a comparação volta a ser vazia", digital.comparar(p) == [])
        # Um lugar de "só arquivo novo" (`.delta-11/registro/`): a conta é refeita DEPOIS da escrita, quando o arquivo novo já existe. Ele não pode virar "já existe".
        registro_do_produto = p / ".delta-11" / "registro"
        registro_do_produto.mkdir(exist_ok=True)
        (registro_do_produto / "nota-nova.md").write_text("as respostas do dono\n", encoding="utf-8")
        nota_nova = relogio("", "mcp__delta11__escrever", {"caminho": ".delta-11/registro/nota-nova.md", "conteudo": "as respostas do dono\n"})
        conferir("o ATLAS cria um arquivo NOVO em .delta-11/registro/ (só arquivo novo): o relógio não acusa \"já existe\", registra o hash e a comparação fica vazia",
                 "sem a trava ter liberado" not in contexto(nota_nova) and "IMPRESSÃO DIGITAL" not in contexto(nota_nova) and digital.comparar(p) == []
                 and ".delta-11/registro/nota-nova.md" in json.loads(destino.read_text(encoding="utf-8"))["arquivos"], contexto(nota_nova)[-300:])
        (registro_do_produto / "nota-nova.md").write_text("as respostas do dono, corrigidas\n", encoding="utf-8")
        corrigida = relogio("", "mcp__delta11__escrever", {"caminho": ".delta-11/registro/nota-nova.md", "conteudo": "as respostas do dono, corrigidas\n"})
        conferir("o ATLAS corrige a nota que ELE criou e que ainda não foi para o histórico do git (antes do selo): o relógio não acusa, e o hash novo entra na foto",
                 "sem a trava ter liberado" not in contexto(corrigida) and "IMPRESSÃO DIGITAL" not in contexto(corrigida) and digital.comparar(p) == [], contexto(corrigida)[-300:])
        de_novo = relogio("cronos", "mcp__delta11__escrever", {"caminho": ".delta-11/registro/nota-nova.md", "conteudo": "as respostas do dono, corrigidas\n"}, agente="019e-cronos")  # o relógio só fala a quem não tem terminal
        conferir("outro agente escreve por cima dessa nota: o relógio diz que foi escrito sem a trava ter liberado, porque ali só se cria arquivo novo",
                 "sem a trava ter liberado" in contexto(de_novo) and "já existe" in contexto(de_novo), contexto(de_novo)[-300:])
        (registro_do_produto / "nota-antiga.md").write_text("de antes da foto\n", encoding="utf-8")
        git("add", "-f", ".delta-11/registro/nota-antiga.md")
        git("commit", "-q", "-m", "uma nota antiga do registro")
        antiga = relogio("", "mcp__delta11__escrever", {"caminho": ".delta-11/registro/nota-antiga.md", "conteudo": "trocada\n"})
        conferir("um arquivo do registro que o git já conhece (existia antes da foto) escrito por cima: o relógio acusa, e ele não entra na foto",
                 "sem a trava ter liberado" in contexto(antiga) and "já existe" in contexto(antiga)
                 and ".delta-11/registro/nota-antiga.md" not in json.loads(destino.read_text(encoding="utf-8"))["arquivos"], contexto(antiga)[-300:])
        conferir("depois desses quatro, a comparação continua vazia", digital.comparar(p) == [], digital.comparar(p))
        # O que a trava barraria, escrito mesmo assim (o vigia falhou aberto): aviso na hora, e o arquivo não entra na foto.
        (p / ".delta-11" / "regras" / "do-front.md").write_text("x\n", encoding="utf-8")
        barrado = relogio("atlas", "apply_patch", {"command": patch("*** Add File: .delta-11/regras/do-front.md", "+x")}, agente="")
        conferir("um agente que a trava não deixa escrever em .delta-11/regras escreve mesmo assim: o relógio do ATLAS diz que foi escrito sem a trava ter liberado, e a comparação avisa",
                 "sem a trava ter liberado" in contexto(barrado) or "do-front.md apareceu" in contexto(barrado), contexto(barrado)[-300:])
        conferir("esse arquivo não entra na foto: o aviso fica até o dono regravar", any("do-front.md apareceu" in a for a in digital.comparar(p)))
        (p / ".delta-11" / "regras" / "do-front.md").unlink()
        conferir("apagado, a comparação volta a ser vazia", digital.comparar(p) == [])
        # Com a Camada 1 selada, o relógio confere DEPOIS da escrita: com emenda aberta que traz o sim do dono, a Luz mudada não é aviso; sem ela, é.
        luz = p / ".delta-11" / "luz.md"
        antes_da_luz = "# Luz\n\nO critério um.\n"
        linha = "Pedido novo: exportar o relatório\n"
        luz.write_text(antes_da_luz, encoding="utf-8")
        relogio("", "mcp__delta11__escrever", {"caminho": ".delta-11/luz.md", "conteudo": antes_da_luz})
        selo = p / ".delta-11" / "quadro" / "camada-1"
        selo.mkdir(parents=True, exist_ok=True)
        (selo / "selo.md").write_text("SELADO\n", encoding="utf-8")
        emenda = p / ".delta-11" / "luz" / "emendas" / "2026-12-25-relatorio.md"
        emenda.parent.mkdir(parents=True)

        def por_a_emenda() -> None:
            emenda.write_text("Troca: exportar\nTrecho da Luz trocado: O critério um.\nSim do dono: 2026-12-25 10:30\nSituação: aberta\nCamada mais baixa atingida: 5\n", encoding="utf-8")
            digital.gravar_base(p)

        def tirar_a_emenda() -> None:
            emenda.unlink()
            digital.gravar_base(p)

        por_a_emenda()
        for nome_do_caso, ferramenta, entrada, novo in (
                ("escrever", "mcp__delta11__escrever", {"caminho": ".delta-11/luz.md", "conteudo": antes_da_luz + linha}, antes_da_luz + linha),
                ("editar", "mcp__delta11__editar", {"caminho": ".delta-11/luz.md", "antigo": "um.\n" + linha, "novo": "um.\n" + linha * 2}, antes_da_luz + linha * 2)):
            luz.write_text(novo, encoding="utf-8")
            feito = relogio("", ferramenta, entrada)
            conferir(f"Luz selada mudada com emenda aberta ({nome_do_caso}): o relógio não acusa, e o hash novo entra na foto",
                     "sem a trava ter liberado" not in contexto(feito) and "IMPRESSÃO DIGITAL" not in contexto(feito) and digital.comparar(p) == [], f"{contexto(feito)[-300:]} {digital.comparar(p)}")
        tirar_a_emenda()
        for nome_do_caso, mudado in (("pedido novo no fim, sem emenda", antes_da_luz + linha * 3), ("texto antigo trocado", "# Luz\n\nOutro critério.\n" + linha), ("parágrafo a mais", antes_da_luz + linha * 2 + "solto\n")):
            guardado = luz.read_text(encoding="utf-8")
            luz.write_text(mudado, encoding="utf-8")
            feito = relogio("", "mcp__delta11__escrever", {"caminho": ".delta-11/luz.md", "conteudo": mudado})
            conferir(f"Luz selada escrita mesmo assim ({nome_do_caso}): o relógio diz que foi sem a trava ter liberado", "sem a trava ter liberado" in contexto(feito), contexto(feito)[-300:])
            luz.write_text(guardado, encoding="utf-8")
        # Achado 8 da revisão: duas conversas acrescentam antes da primeira conferência; o disco já tem os dois pedidos quando cada uma confere.
        primeiro, segundo = antes_da_luz + linha, antes_da_luz + linha + "Pedido novo: outro\n"

        def duas_conversas(no_disco: str) -> list[str]:
            luz.write_text(antes_da_luz, encoding="utf-8")
            digital.gravar_base(p)
            luz.write_text(no_disco, encoding="utf-8")
            return [contexto(relogio("", "mcp__delta11__escrever", {"caminho": ".delta-11/luz.md", "conteudo": primeiro})),
                    contexto(relogio("", "mcp__delta11__editar", {"caminho": ".delta-11/luz.md", "antigo": linha, "novo": linha + "Pedido novo: outro\n"}))]

        por_a_emenda()
        ditos = duas_conversas(segundo)
        conferir("duas conversas mudam a Luz com emenda aberta antes da primeira conferência: nenhuma é acusada, e a foto fica em dia",
                 not any("sem a trava ter liberado" in d for d in ditos) and digital.comparar(p) == [], f"{ditos[-1][-300:]} {digital.comparar(p)}")
        tirar_a_emenda()
        ditos = duas_conversas(segundo.replace("um", "UM"))
        conferir("duas conversas mudam a Luz selada sem emenda: as duas conferências acusam, e a comparação continua avisando",
                 all("sem a trava ter liberado" in d for d in ditos) and any("luz.md mudou" in a for a in digital.comparar(p)), f"{ditos} {digital.comparar(p)}")

        # Re-revisão: o arquivo muda enquanto a conferência de uma conversa corre. O que ninguém conferiu não entra na foto.
        def corrida(no_disco: str, no_meio: str) -> list[str]:
            """A conferência da primeira conversa libera e, antes de ela registrar, o arquivo vira `no_meio`."""
            luz.write_text(antes_da_luz, encoding="utf-8")
            digital.gravar_base(p)
            luz.write_text(no_disco, encoding="utf-8")

            def conferir_e_a_outra_grava(pedido, raiz_do_produto, novos=frozenset()):
                luz.write_text(no_meio, encoding="utf-8")
                return None

            return digital.registrar_escritas(p, {"arquivos": [str(luz)]}, conferir_e_a_outra_grava)

        def a_outra_confere() -> str:
            return contexto(relogio("", "mcp__delta11__editar", {"caminho": ".delta-11/luz.md", "antigo": linha, "novo": linha}))

        corrida(primeiro, primeiro.replace("um", "UM"))
        dito = a_outra_confere()
        conferir("corrida: o texto selado trocado entre a conferência e o registro é acusado pela outra conversa, e a comparação avisa",
                 "sem a trava ter liberado" in dito and any("luz.md mudou" in a for a in digital.comparar(p)), f"{dito[-200:]} {digital.comparar(p)}")
        corrida(primeiro.replace("um", "UM"), primeiro)
        luz.write_text(primeiro.replace("um", "UM"), encoding="utf-8")
        conferir("corrida: o texto que estava no disco antes da conferência, e que ela não leu, não entra na foto",
                 any("luz.md mudou" in a for a in digital.comparar(p)), str(digital.comparar(p)))
        por_a_emenda()
        ditos = corrida(primeiro, segundo)
        dito = a_outra_confere()
        conferir("corrida: com emenda aberta, a outra conversa muda a Luz durante a conferência; ninguém é acusado, e a foto fica em dia",
                 ditos == [] and "sem a trava ter liberado" not in dito and digital.comparar(p) == [], f"{ditos} {dito[-200:]} {digital.comparar(p)}")
        luz.write_text(antes_da_luz, encoding="utf-8")
        digital.gravar_base(p)
        luz.write_text(primeiro, encoding="utf-8")
        ditos = []

        def a_outra_termina_antes(pedido, raiz_do_produto, novos=frozenset()):
            luz.write_text(segundo, encoding="utf-8")
            ditos.append(a_outra_confere())
            return None

        digital.registrar_escritas(p, {"arquivos": [str(luz)]}, a_outra_termina_antes)
        conferir("corrida: com emenda aberta, a outra conversa muda a Luz e registra antes; a primeira não põe o resumo velho por cima",
                 "sem a trava ter liberado" not in ditos[0] and digital.comparar(p) == [], f"{ditos[0][-200:]} {digital.comparar(p)}")
        luz.unlink()
        shutil.rmtree(selo)
        shutil.rmtree(emenda.parent.parent)
        digital.gravar_base(p)
        # Seis escritas liberadas ao mesmo tempo entram todas na foto (a tranca da foto).
        arquivos = [p / ".delta-11" / "estado" / f"p{i}.md" for i in range(6)]
        for a in arquivos:
            a.write_text(f"{a.name}\n", encoding="utf-8")
        processos = [subprocess.Popen([sys.executable, "-B", str(ganchos / "relogio.py"), "codex"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=sem_projeto, encoding="utf-8", errors="replace")
                     for _ in arquivos]
        for processo, a in zip(processos, arquivos):
            processo.stdin.write(json.dumps({"session_id": "esta-conversa", "cwd": str(p), "hook_event_name": "PostToolUse", "tool_name": "mcp__delta11__escrever", "tool_input": {"caminho": f".delta-11/estado/{a.name}", "conteudo": "x"},
                                             "agent_type": "documentador", "agent_id": "019e-doc"}))
            processo.stdin.close()
        erros_das_seis = []
        for processo in processos:
            processo.wait(timeout=60)
            processo.stdout.close()
            erros_das_seis.append(processo.stderr.read().strip()[-300:])  # se uma das seis cair, a prova conta por quê
            processo.stderr.close()
        registrados = json.loads(destino.read_text(encoding="utf-8"))["arquivos"]
        conferir("seis escritas liberadas ao mesmo tempo entram todas na foto (ninguém sobrescreve ninguém)", all(f".delta-11/estado/{a.name}" in registrados for a in arquivos) and digital.comparar(p) == [],
                 f"{sorted(registrados)} {digital.comparar(p)} {[e for e in erros_das_seis if e]}")
        conferir("a tranca da foto fica livre, e nenhum provisório sobra", not list(destino.parent.glob("*.novo")) and not list(destino.parent.glob(".*.novo")))
        # 23/12: no Windows a troca da foto é recusada enquanto outra conversa a lê. A gravação espera a leitura acabar (não perde a escrita) e, se não der, não deixa o provisório.
        troca_de_verdade, espera_de_verdade, recusas = digital.os.replace, digital.ESPERA_DA_TROCA, []

        def troca_recusada_duas_vezes(origem, alvo):
            if len(recusas) < 2:
                recusas.append(1)
                raise PermissionError(13, "o arquivo está aberto por outro processo")
            return troca_de_verdade(origem, alvo)

        def troca_sempre_recusada(origem, alvo):
            raise PermissionError(13, "o arquivo está aberto por outro processo")

        foto_de_antes, windows_de_verdade = digital.ler_registro(p), digital.no_windows
        digital.no_windows = lambda: True  # só no Windows a recusa passa logo; a prova vale em qualquer sistema
        try:
            digital.os.replace = troca_recusada_duas_vezes
            digital.gravar_registro(p, {**foto_de_antes, "prova-da-troca": "entrou"})
            conferir("a troca da foto recusada duas vezes (outra conversa lendo): a gravação espera e entra, sem deixar provisório",
                     len(recusas) == 2 and digital.ler_registro(p).get("prova-da-troca") == "entrou" and not list(destino.parent.glob("*.novo")) and not list(destino.parent.glob(".*.novo")), f"{recusas}")
            digital.os.replace, digital.ESPERA_DA_TROCA, caiu = troca_sempre_recusada, 0.3, ""
            try:
                digital.gravar_registro(p, {**foto_de_antes, "prova-da-troca": "não devia entrar"})
            except PermissionError as erro:
                caiu = str(erro)
            conferir("a troca recusada até o limite: a gravação desiste dizendo o erro, a foto fica a de antes e o provisório não fica para trás",
                     bool(caiu) and digital.ler_registro(p).get("prova-da-troca") == "entrou" and not list(destino.parent.glob("*.novo")) and not list(destino.parent.glob(".*.novo")), caiu)
        finally:
            digital.os.replace, digital.ESPERA_DA_TROCA = troca_de_verdade, espera_de_verdade
        digital.gravar_registro(p, foto_de_antes)
        leitura_de_verdade, recusas_da_leitura = Path.read_bytes, []

        def leitura_recusada_duas_vezes(caminho, *a, **k):
            if Path(caminho) == destino and len(recusas_da_leitura) < 2:
                recusas_da_leitura.append(1)
                raise PermissionError(13, "o arquivo está sendo trocado por outro processo")
            return leitura_de_verdade(caminho, *a, **k)

        try:
            Path.read_bytes = leitura_recusada_duas_vezes
            lida = digital.ler_registro(p)
        finally:
            Path.read_bytes, digital.no_windows = leitura_de_verdade, windows_de_verdade
        conferir("a leitura da foto recusada duas vezes (outra conversa trocando a foto): a leitura espera e devolve a foto, em vez de dizer que não há foto",
                 len(recusas_da_leitura) == 2 and lida == foto_de_antes, f"{recusas_da_leitura}")
        conferir("depois da prova da troca, a foto é a de antes e a comparação continua vazia", digital.ler_registro(p) == foto_de_antes and digital.comparar(p) == [], digital.comparar(p))
        # O time aprova sozinho (decisão de 2026-11-21): o CRONOS ou o ATLAS escreve, pela trava, uma nota em `.delta-11/registro/impressao-aprovada/` que cita cada mudança.
        aprovadas = p / ".delta-11" / "registro" / "impressao-aprovada"
        aprovadas.mkdir(parents=True, exist_ok=True)
        rel_aprovada = lambda nome: f".delta-11/registro/impressao-aprovada/{nome}"
        foto_agora = lambda: json.loads(destino.read_text(encoding="utf-8"))

        def aprovar(papel: str, nome: str, texto: str) -> subprocess.CompletedProcess:
            (aprovadas / nome).write_text(texto, encoding="utf-8")
            return relogio(papel, "mcp__delta11__escrever", {"caminho": rel_aprovada(nome), "conteudo": texto}, agente=f"019e-{papel or 'atlas'}")

        (p / ".delta-11" / "estado" / "x.md").write_text("o SHIELD reescreveu a própria anotação pelo terminal\n", encoding="utf-8")
        visto = relogio("cronos", "Read", {"file_path": str(p / ".delta-11" / "estado" / "x.md")}, agente="019e-cronos")
        conferir("uma anotação do time mudada fora da trava: o relógio do CRONOS diz que ele mesmo pode aprovar, e onde escrever a nota",
                 "estado/x.md mudou" in contexto(visto) and "ele mesmo aprova" in contexto(visto) and "impressao-aprovada/" in contexto(visto) and "só o dono" not in contexto(visto), contexto(visto)[-400:])
        sem_citar = aprovar("cronos", "2026-11-21-2200-cronos.md", "Foi o SHIELD, na anotação dele. Pode seguir.\n")
        conferir("a nota do CRONOS que não cita o caminho que mudou não vale: o relógio diz o que falta, e o aviso continua",
                 "não cita .delta-11/estado/x.md mudou" in contexto(sem_citar) and any("estado/x.md mudou" in a for a in digital.comparar(p)), contexto(sem_citar)[-400:])
        citando = aprovar("cronos", "2026-11-21-2201-cronos.md", "Aprovo `.delta-11/estado/x.md`: o SHIELD escreveu a própria anotação pelo terminal; o conteúdo é o trabalho dele.\n")
        conferir("a nota do CRONOS que cita cada mudança vale: a foto é regravada, a comparação fica vazia e o relógio diz que o ATLAS conta ao dono depois",
                 "o time aprovou" in contexto(citando) and "conta ao dono" in contexto(citando) and digital.comparar(p) == [], contexto(citando)[-400:])
        conferir("a nota fica lida na foto (pelo hash) e não volta a valer: a mesma anotação mudada de novo é aviso outra vez",
                 foto_agora().get("aprovacoes", {}).get(rel_aprovada("2026-11-21-2201-cronos.md")) is not None
                 and ((p / ".delta-11" / "estado" / "x.md").write_text("mudou de novo\n", encoding="utf-8") or True) and digital.aprovar_pelo_time(p) == []
                 and any("estado/x.md mudou" in a for a in digital.comparar(p)), digital.comparar(p))
        (aprovadas / "2026-11-21-2202-cronos.md").write_text("Aprovo .delta-11/estado/x.md\n", encoding="utf-8")
        conferir("uma nota escrita fora da trava (pelo terminal: o relógio não a registrou) não vale, e o aviso continua",
                 any("não foi escrita pela trava" in f for f in digital.aprovar_pelo_time(p)) and any("estado/x.md mudou" in a for a in digital.comparar(p)))
        do_front = aprovar("front", "2026-11-21-2203-front.md", "Aprovo .delta-11/estado/x.md\n")
        conferir("um Construtor não aprova: a trava não o deixa escrever ali, a nota não entra na foto e o aviso continua",
                 rel_aprovada("2026-11-21-2203-front.md") not in foto_agora()["arquivos"] and any("estado/x.md mudou" in a for a in digital.comparar(p)), contexto(do_front)[-300:])
        do_atlas = aprovar("", "2026-11-21-2204-atlas.md", "Aprovo .delta-11/estado/x.md (sem CRONOS vivo; foi o SHIELD).\n")
        conferir("o ATLAS também aprova (sem CRONOS): a foto é regravada e a comparação fica vazia", "o time aprovou" in contexto(do_atlas) and digital.comparar(p) == [], contexto(do_atlas)[-400:])
        (p / ".codex" / "config.toml").write_text(original + "# mudado por fora\n", encoding="utf-8")
        da_trava = relogio("cronos", "Read", {"file_path": str(p / ".codex" / "config.toml")}, agente="019e-cronos")
        conferir("uma mudança nas próprias travas (.codex/): o relógio diz que só o dono aprova, sem oferecer a nota",
                 "só o dono aprova" in contexto(da_trava) and "ele mesmo aprova" not in contexto(da_trava), contexto(da_trava)[-400:])
        nas_travas = aprovar("cronos", "2026-11-21-2205-cronos.md", "Aprovo .codex/config.toml\n")
        conferir("e a nota do CRONOS que a cita não vale: o aviso continua até o dono regravar",
                 "mexe nas travas" in contexto(nas_travas) and any("config.toml mudou" in a for a in digital.comparar(p)), contexto(nas_travas)[-400:])
        (p / ".codex" / "config.toml").write_text(original, encoding="utf-8")
        conferir("desfeita a mudança nas travas, a comparação volta a ser vazia", digital.comparar(p) == [], digital.comparar(p))
        # Sem a foto, com a porta do Codex: o aviso diz.
        guardada = destino.with_name("guardada")
        destino.rename(guardada)
        conferir("a foto apagada (por alguém que chegou à casa): a comparação e a abertura avisam", "não existe" in "".join(digital.comparar(p)) and "IMPRESSÃO DIGITAL" in abertura())
        guardada.rename(destino)
        # O dono regrava de propósito.
        (p / ".codex" / "config.toml").write_text(original + "# o dono mudou de propósito\n", encoding="utf-8")
        conferir("antes de o dono aprovar, a mudança é aviso", any("config.toml mudou" in a for a in digital.comparar(p)))
        feito = subprocess.run([sys.executable, "-B", str(ganchos / "impressao_digital.py"), "--regravar", str(p)], capture_output=True, text=True, env=sem_projeto, encoding="utf-8", errors="replace")
        conferir("o dono aprova com `--regravar <pasta do produto>`: a foto é gravada de novo e o aviso some", feito.returncode == 0 and digital.comparar(p) == [] and (os.name == "nt" or stat.S_IMODE(destino.stat().st_mode) == 0o600), feito.stdout + feito.stderr)
        feito = subprocess.run([sys.executable, "-B", str(ganchos / "impressao_digital.py"), "--comparar", str(p)], capture_output=True, text=True, env=sem_projeto, encoding="utf-8", errors="replace")
        conferir("`--comparar` sai 0 quando nada mudou", feito.returncode == 0 and "Nada mudou" in feito.stdout, feito.stdout)
        # O servidor de ferramentas (`--carimbo`): ele só escreve; quem registra a escrita na foto é o relógio, depois da ferramenta (o servidor não registra por conta própria).
        SERVIDOR_DO_PULSO.CARIMBO.criar_chave(SERVIDOR_DO_PULSO.ID_DO_PRODUTO)
        chave_do_servidor = CARIMBO.ler_chave(SERVIDOR_DO_PULSO.ID_DO_PRODUTO)
        do_servidor = SERVIDOR_DO_PULSO.Cliente(p, "--carimbo", chave=chave_do_servidor, casa=casa)
        try:
            do_servidor.pedir("initialize", {"protocolVersion": "2025-06-18"})
            erro, texto = do_servidor.chamar("escrever", {"caminho": ".delta-11/estado/pelo-servidor.md", "conteudo": "um\n"}, papel="documentador")
            conferir("o servidor escreve em .delta-11/ e não registra na foto por conta própria: o arquivo novo só entra quando o relógio rodar",
                     not erro and ".delta-11/estado/pelo-servidor.md" not in foto_agora()["arquivos"], f"{texto} {digital.comparar(p)}")
            registrado = relogio("documentador", "mcp__delta11__escrever", {"caminho": ".delta-11/estado/pelo-servidor.md", "conteudo": "um\n"}, agente="019e-doc")
            conferir("o relógio, depois da escrita pelo servidor, a põe na foto: o aviso some", ".delta-11/estado/pelo-servidor.md" in foto_agora()["arquivos"] and digital.comparar(p) == [], f"{contexto(registrado)[-300:]} {digital.comparar(p)}")
            (p / ".delta-11" / "estado" / "pelo-servidor.md").write_text("mudou fora da trava\n", encoding="utf-8")
            conferir("o mesmo arquivo mudado fora da trava: aviso", any("pelo-servidor.md mudou" in a for a in digital.comparar(p)), digital.comparar(p))
            texto_da_nota = "Aprovo `.delta-11/estado/pelo-servidor.md` mudou: é trabalho do time.\n"
            erro, texto = do_servidor.chamar("escrever", {"caminho": rel_aprovada("pelo-servidor.md"), "conteudo": texto_da_nota}, papel="atlas")
            aprovado = relogio("", "mcp__delta11__escrever", {"caminho": rel_aprovada("pelo-servidor.md"), "conteudo": texto_da_nota}, agente="019e-atlas")
            conferir("a nota de aprovação que o ATLAS escreve pelo servidor dele vale quando o relógio a registra: a foto é regravada, e o relógio diz",
                     not erro and "o time aprovou" in contexto(aprovado) and digital.comparar(p) == [], f"{texto} {contexto(aprovado)[-300:]} {digital.comparar(p)}")
        finally:
            do_servidor.encerrar()
        casos_da_tranca_e_da_troca(conferir, raiz)
        casos_do_provisorio_e_de_quem_le(conferir, raiz)
        # Sem o `.codex`, de novo (o produto só do Claude Code): nada é escrito na casa.
        shutil.rmtree(casa / ".delta-11" / "registro")
        shutil.move(str(p / ".codex"), str(raiz / "codex-guardado"))
        relogio("arquiteto", "Write", {"file_path": str(p / ".delta-11" / "regras" / "a.md"), "content": "x"})
        if os.name == "nt":  # no Windows a foto vale para o produto de qualquer programa: sem ela (aqui ela foi apagada de propósito) a abertura alerta; o par dos casos acima prova isso
            print("  pulado — um produto só do Claude Code não grava foto nem alerta (só vale no Mac: no Windows a foto vale para o produto de qualquer programa, e a que falta é aviso)")
        else:
            conferir("num produto só do Claude Code, o relógio não grava foto nenhuma na casa e a abertura não alerta", not (casa / ".delta-11" / "registro").exists() and "IMPRESSÃO DIGITAL" not in abertura())
            feito = relogio("", "Bash", {"command": "ls"})
            conferir("e o relógio do ATLAS fala só a hora (a mesma frase de sempre)", contexto(feito).startswith("Hora agora (motor do Delta-11): ") and "IMPRESSÃO" not in contexto(feito), contexto(feito))
    if falhas:
        print(f"PULSO DA IMPRESSÃO DIGITAL FALHOU — {len(falhas)} de {contados[0]}: " + "; ".join(falhas))
        return 1
    print(f"PULSO DA IMPRESSÃO DIGITAL OK — {contados[0]} casos: a foto fica fora da pasta, cada peça que muda aparece na comparação, no relógio e na abertura, o que a trava liberou "
          "não é aviso, o que ela barraria é, escritas ao mesmo tempo não se perdem e o produto só do Claude Code não é tocado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
