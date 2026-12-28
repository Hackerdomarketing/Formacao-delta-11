"""A opção do ATLAS para testar a mesa do quadro ou a cópia da entrega em outro computador."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import stat
import tempfile
import time
from pathlib import Path

import segredos

CONFIGURACAO = ".testes-remotos.json"
AUTORIZACAO = ".autoriza-testes.json"
PRAZO = 5 * 60
PACOTE_MAX = 64 * 1024 * 1024
CAPTURAS_MAX = 32 * 1024 * 1024
CHAVES = segredos.CHAVES_DOS_TESTES_REMOTOS
ETAPAS = ("instalar", "montar", "conferir-tipos", "testar", "vermelho", "capturas", "fluxo-principal")
USO = ("Use testes estado, local, ssh usuario@computador --pode, github dono/repositorio --pode, "
       "ubicloud dono/repositorio projeto --pode ou autorizar --pode. Nunca passe a chave na linha de comando.")
FALTA_AUTORIZAR = ("Essa rodada pode ter custo. O ATLAS precisa do sim do dono agora para autorizar uma tentativa "
                   "com testes autorizar --pode.")


class RecusaRemota(Exception):
    """Só frases do motor. Nenhuma resposta do serviço ou do produto entra no relato."""


def preparar_github(config, chaves):
    import provedores_remotos
    provedores_remotos.preparar_github(config, chaves)


def enviar_github(config, chaves, pacote, revalidar=None):
    import provedores_remotos
    return provedores_remotos.enviar_github(config, chaves, pacote, revalidar=revalidar)


def enviar_ssh(config, chaves, pacote):
    import provedores_remotos
    return provedores_remotos.enviar_ssh(config, chaves, pacote)


def _pasta(caminho):
    if not stat.S_ISDIR(segredos.estado_sem_ligacao(caminho).st_mode):
        raise RecusaRemota("Falta uma pasta dos testes. O ATLAS precisa conferir a cópia e o cofre.")


def _cofre(raiz):
    pasta = Path(raiz) / ".delta-11" / "cofre"
    for parte in (Path(raiz), pasta.parent, pasta):
        try:
            _pasta(parte)
        except FileNotFoundError:
            return None
    return pasta


def _gravar(caminho, dados):
    # Arquivos ocultos não entram nas variáveis do produto. Um leitor só vê o arquivo inteiro.
    descritor, nome = tempfile.mkstemp(dir=caminho.parent, prefix=".testes-")
    try:
        with os.fdopen(descritor, "wb") as aberto:
            aberto.write(json.dumps(dados).encode("utf-8"))
        os.replace(nome, caminho)
    finally:
        Path(nome).unlink(missing_ok=True)


def _unicos(pares):
    dados = dict(pares)
    if len(dados) != len(pares):
        raise RecusaRemota("Informação repetida no arquivo de testes. A entrega não passou.")
    return dados


def _ajustes(destino, alvo, projeto=None):
    if not isinstance(alvo, str):
        raise RecusaRemota(USO)
    if destino == "ssh":
        rotulo = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
        if len(alvo.partition("@")[2]) > 253 or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,63}@" + rotulo + r"(?:\." + rotulo + ")*", alvo):
            raise RecusaRemota(USO)
    elif destino in ("github", "ubicloud"):
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,99}", alvo):
            raise RecusaRemota(USO)
    else:
        raise RecusaRemota(USO)
    config = {"destino": destino, "alvo": alvo}
    if destino == "ubicloud":
        if not isinstance(projeto, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", projeto):
            raise RecusaRemota(USO)
        config["projeto"] = projeto
    elif projeto is not None:
        raise RecusaRemota(USO)
    return config


def _configuracao(raiz):
    pasta = _cofre(raiz)
    if pasta is None:
        return None, ""
    try:
        bruto = segredos.ler_sem_ligacao(pasta / CONFIGURACAO, 4096)
    except FileNotFoundError:
        return None, ""
    dados = json.loads(bruto.decode("utf-8"), object_pairs_hook=_unicos)
    config = dados["config"]
    if _ajustes(**config) != config or not re.fullmatch("[0-9a-f]{32}", dados["versao"]):
        raise RecusaRemota("A configuração dos testes está inválida. O ATLAS precisa refazê-la.")
    # Uma troca, até para o mesmo destino, invalida a permissão e o resultado da configuração anterior.
    return config, hashlib.sha256(bruto).hexdigest()


def chave(raiz):
    try:
        return _configuracao(raiz)[1]
    except Exception:
        raise RecusaRemota("Não consegui conferir o destino dos testes. O ATLAS precisa verificar o cofre.") from None


def _chaves(pasta, config):
    valores = segredos.cofre(pasta.parent.parent)
    exigidas = CHAVES[config["destino"]]
    faltam = [nome for nome in exigidas if segredos.e_enfeite(valores.get(nome, ""))]
    if faltam:
        raise RecusaRemota("O ATLAS precisa cadastrar no cofre do produto " + ", ".join(faltam) + ". Nunca envie o valor na conversa.")
    return {nome: valores[nome] for nome in exigidas}


def _consumir(pasta, versao):
    # Duas esteiras podem chegar juntas. Só a que conseguir mover o arquivo ganha a vez.
    usada = pasta / (".usada-" + os.urandom(16).hex())
    try:
        os.replace(pasta / AUTORIZACAO, usada)
    except FileNotFoundError:
        raise RecusaRemota(FALTA_AUTORIZAR) from None
    try:
        dados = json.loads(segredos.ler_sem_ligacao(usada, 4096).decode("utf-8"), object_pairs_hook=_unicos)
        if dados["versao"] != versao or type(dados["ate"]) is not int or not 0 < dados["ate"] - time.time() <= PRAZO:
            raise RecusaRemota(FALTA_AUTORIZAR)
        return dados["ate"]
    finally:
        usada.unlink(missing_ok=True)


def _porta(raiz, args):
    pasta = _cofre(raiz)
    if args == ["local"]:
        if pasta:
            for nome in (AUTORIZACAO, CONFIGURACAO):
                (pasta / nome).unlink(missing_ok=True)
        print("Testes do quadro e da entrega neste computador.")
        return
    if args == ["estado"]:
        config, _ = _configuracao(raiz)
        if not config:
            print("Testes do quadro e da entrega neste computador.")
            return
        print("Destino dos testes do quadro e da entrega:", config["destino"])
        _chaves(pasta, config)
        if config["destino"] != "ssh":
            print("Cada tentativa exige autorização de gasto do dono.")
        return
    if args == ["autorizar", "--pode"]:
        config, versao = _configuracao(raiz)
        if not config or config["destino"] == "ssh":
            raise RecusaRemota("Só os testes no GitHub ou Ubicloud usam autorização de gasto.")
        _chaves(pasta, config)
        _gravar(pasta / AUTORIZACAO, {"versao": versao, "ate": int(time.time()) + PRAZO})
        print("Uma tentativa autorizada pelos próximos cinco minutos. Se falhar, outra tentativa exige um novo sim.")
        return
    if len(args) not in (3, 4) or args[-1] != "--pode":
        raise RecusaRemota(USO)
    config = _ajustes(*args[:-1])
    if not pasta:
        raise RecusaRemota("Falta o cofre do produto. O ATLAS precisa cadastrar " + ", ".join(CHAVES[config["destino"]]) + ".")
    chaves = _chaves(pasta, config)
    if os.name != "nt":
        pasta.chmod(0o700)
    if config["destino"] != "ssh":
        preparar_github(config, chaves)
    (pasta / AUTORIZACAO).unlink(missing_ok=True)
    _gravar(pasta / CONFIGURACAO, {"config": config, "versao": os.urandom(16).hex()})
    print("Destino configurado para os testes do quadro e da entrega:", config["destino"])
    if config["destino"] != "ssh":
        print(FALTA_AUTORIZAR)


def porta(raiz, args):
    try:
        _porta(raiz, args)
        return 0
    except RecusaRemota as erro:
        print("Recusou.", erro)
    except Exception:
        print("Recusou. O ATLAS precisa conferir a configuração, as chaves do cofre e o acesso ao destino.")
    return 1


FORA_NA_RAIZ = {".agents", "referencias"}
FORA = segredos.PASTAS_QUE_A_BUSCA_PULA | {
    ".github", ".codex", ".ssh", ".aws", ".azure", ".docker", ".config", ".rascunho", "test-results",
    "esteira", "esteira-comandos.txt", "claude.md", "claude.local.md", "agents.md", ".mcp.json", ".worktreeinclude",
}
NOME_RESERVADO = re.compile(r"(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\..*)?", re.I)
SEGREDO = "Achei uma possível credencial na cópia ou no comando de teste. O ATLAS precisa verificar antes do envio."


def _partes(nome):
    partes = nome.split("/")
    if (len(nome) > 1000 or re.search(r'[<>:"\\|?*\x00-\x1f]', nome) or
            any(not p or p.endswith((" ", ".")) or NOME_RESERVADO.fullmatch(p) for p in partes)):
        raise RecusaRemota("Nome de arquivo inválido na cópia ou nas capturas. A entrega não passou.")
    return partes


def _comandos(comandos, procurados, quadro=False):
    aprovados = {}
    etapas = ("instalar", "testar", "sonda-solto", "sondas-navegador") if quadro else ETAPAS
    for etapa in etapas:
        if etapa == "fluxo-principal" and comandos.get("publicar"):
            continue
        valor = comandos.get(etapa)
        if not valor and etapa != "testar":
            continue
        repetivel = etapa == "conferir-tipos" or quadro and etapa in ("testar", "sondas-navegador")
        itens = valor if repetivel and isinstance(valor, list) else [valor]
        if not itens or (etapa == "sondas-navegador" and not isinstance(valor, list)):
            raise RecusaRemota("Falta um comando válido nos testes do quadro.")
        for linha in itens:
            if not isinstance(linha, str) or not linha.strip() or "\0" in linha:
                raise RecusaRemota("Falta um comando válido nos testes da entrega.")
            if segredos.comando_com_credencial(linha) or segredos.achar_com_a_regra_fina(linha, procurados=procurados):
                raise RecusaRemota(SEGREDO)
        aprovados[etapa] = valor
    return aprovados


def _origens(copia, mesa=None):
    # A mesa traz só os nomes que o Git conhece, inclusive os novos. Nunca percorrer uma pasta ignorada.
    filhos = {}
    if mesa is not None:
        for nome in mesa:
            pai = copia
            for parte in _partes(nome):
                filhos.setdefault(pai, set()).add(parte)
                pai = pai / parte

    def visitar(pasta):
        _pasta(pasta)
        caminhos = pasta.iterdir() if mesa is None else (pasta / n for n in filhos.get(pasta, ()))
        for caminho in sorted(caminhos):
            nome = caminho.relative_to(copia).as_posix()
            parte = segredos.dobrar(caminho.name)
            if pasta == copia and parte in FORA_NA_RAIZ:
                continue
            try:
                estado = segredos.estado_sem_ligacao(caminho)
            except FileNotFoundError:
                if mesa is None:
                    raise
                continue  # Um arquivo apagado ainda consta no índice do Git.
            if mesa is None and parte == "test-results" and os.path.lexists(caminho / "capturas"):
                raise RecusaRemota("A cópia já tem capturas. A entrega precisa de uma cópia limpa.")
            if parte in FORA or parte.startswith(".env") or segredos.proibido_no_ar(nome):
                continue
            _partes(nome)
            if stat.S_ISDIR(estado.st_mode):
                yield from visitar(caminho)
            elif mesa is None or nome in mesa:
                yield nome, caminho, estado
    yield from visitar(copia)


def arquivos_do_quadro(raiz, nomes):
    """Usar o mesmo filtro para escolher os testes e para enviá-los."""
    try:
        return {nome for nome, _, _ in _origens(Path(raiz), nomes)}
    except OSError:
        raise RecusaRemota("A mesa tem uma ligação ou um arquivo que não pude conferir para o teste.") from None


def _pacote(copia, comandos, procurados, mesa=None):
    arquivos, executaveis, vistos = {}, [], set()
    tamanho = 0
    for nome, caminho, estado in _origens(copia, mesa):
        normal = segredos.dobrar(nome)
        if normal in vistos:
            raise RecusaRemota("Dois arquivos teriam o mesmo nome em outro computador.")
        vistos.add(normal)
        if segredos.achar(nome, procurados=procurados):
            raise RecusaRemota(SEGREDO)
        dados = segredos.ler_sem_ligacao(caminho, (PACOTE_MAX - tamanho) * 3 // 4)
        if dados.startswith((b"PK\x03\x04", b"\x1f\x8b")):
            raise RecusaRemota("A cópia tem um arquivo compactado. A esteira não envia conteúdo que não pôde conferir.")
        if segredos._achar_nos_dados(dados, procurados):
            raise RecusaRemota(SEGREDO)
        # A busca padrão no binário procura só os valores conhecidos. Procure formatos de chave no texto embutido também.
        if b"\0" in dados[:8000] and any(segredos.achar(t[0].decode("ascii")) for t in re.finditer(rb"[ -~]{8,}", dados)):
            raise RecusaRemota(SEGREDO)
        arquivos[nome] = base64.b64encode(dados).decode("ascii")
        tamanho += len(arquivos[nome]) + len(nome)
        if estado.st_mode & 0o111:
            executaveis.append(nome)
    if mesa is not None and arquivos.keys() != mesa:
        raise RecusaRemota("A mesa mudou durante a preparação dos testes. Rode o teste do quadro de novo.")
    if not arquivos:
        raise RecusaRemota("A cópia não contém arquivos do produto para testar.")
    identificador = os.urandom(16).hex()
    pacote = json.dumps(dict(id=identificador, arquivos=arquivos, comandos=comandos, executaveis=executaveis),
                        ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(pacote) > PACOTE_MAX:
        raise RecusaRemota("A cópia para testes ultrapassou 64 MiB. O ATLAS precisa verificar o que vai no pacote.")
    return identificador, pacote


def _capturas(copia, fotos, esperadas, procurados):
    if not isinstance(fotos, dict) or len(fotos) > 5000 or bool(fotos) != esperadas:
        raise RecusaRemota("As capturas devolvidas não correspondem ao teste pedido.")
    if not fotos:
        return
    # Valida o conjunto inteiro antes da primeira escrita. A esteira junta os nomes das subpastas com hífen.
    validadas, vistos, total = [], set(), 0
    for nome, valor in fotos.items():
        partes = _partes(nome)
        final = segredos.dobrar("-".join(partes))
        if (any(p.startswith(".") for p in partes) or not nome.endswith((".json", ".png")) or final in vistos
                or not isinstance(valor, str) or segredos.achar(nome, procurados=procurados)):
            raise RecusaRemota("A captura tem nome ou formato inválido.")
        vistos.add(final)
        dados = base64.b64decode(valor, validate=True)
        total += len(dados)
        if total > CAPTURAS_MAX:
            raise RecusaRemota("As capturas da rodada ultrapassaram 32 MiB.")
        if nome.endswith(".json"):
            json.loads(dados.decode("utf-8"), object_pairs_hook=_unicos)
        elif not dados.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RecusaRemota("A imagem recebida não é uma captura válida.")
        if segredos._achar_nos_dados(dados, procurados):
            raise RecusaRemota("A captura pode conter uma credencial. A entrega não passou.")
        validadas.append((partes, dados))
    _pasta(copia)
    resultados = copia / "test-results"
    resultados.mkdir(mode=0o700, exist_ok=True)
    _pasta(resultados)
    pasta = resultados / "capturas"
    # Uma candidata limpa não traz capturas da rodada anterior. Nunca gravar por cima de outro arquivo.
    pasta.mkdir(mode=0o700)
    for partes, dados in validadas:
        pai = pasta
        for parte in partes[:-1]:
            pai = pai / parte
            pai.mkdir(mode=0o700, exist_ok=True)
            _pasta(pai)
        with (pai / partes[-1]).open("xb") as alvo:
            alvo.write(dados)


def _conferir(resposta, identificador, pacote, copia, comandos, procurados):
    if not isinstance(resposta, bytes) or not 0 < len(resposta) <= PACOTE_MAX:
        raise RecusaRemota("O destino não devolveu uma prova válida.")
    prova = json.loads(resposta.decode("utf-8"), object_pairs_hook=_unicos)
    if prova["id"] != identificador or prova["sha256"] != hashlib.sha256(pacote).hexdigest():
        raise RecusaRemota("A resposta do destino não corresponde a esta rodada e a esta cópia.")
    if prova["ok"] is not True:
        etapa = prova.get("etapa")
        if etapa == "sonda-solto" and etapa in comandos:
            raise RecusaRemota("O comando de teste aceitou um arquivo inexistente. Não dá para confirmar o teste solto.")
        if etapa in ETAPAS:
            raise RecusaRemota("O teste em outro computador reprovou na etapa " + etapa + ".")
        raise RecusaRemota("O outro computador não confirmou que os testes passaram.")
    sondas = comandos.get("sondas-navegador", [])
    fora = prova.get("navegador-fora", None if sondas else [])
    if (not isinstance(fora, list) or len(fora) > len(sondas)
            or any(type(i) is not int or not 0 <= i < len(sondas) for i in fora) or len(set(fora)) != len(fora)):
        raise RecusaRemota("Não consegui conferir quais testes de navegador rodaram.")
    _capturas(copia, prova["capturas"], "capturas" in comandos, procurados)
    return fora


def executar(raiz, copia, comandos, esperada=None, *, mesa=None):
    """Devolve False no modo local, True na entrega remota ou os índices dos testes de navegador fora do quadro."""
    try:
        config, versao = _configuracao(raiz)
        if esperada is not None and esperada != versao:
            raise RecusaRemota("O destino mudou antes dos testes. Entregue de novo.")
        if not config:
            return False
        pasta = _cofre(raiz)
        ssh = config["destino"] == "ssh"
        ate = None if ssh else _consumir(pasta, versao)
        chaves = _chaves(pasta, config)
        valores = segredos.valores_do_produto(raiz) | set(chaves.values())
        procurados = segredos.procurados_de(valores)
        selecionados = _comandos(comandos, procurados, quadro=mesa is not None)
        identificador, pacote = _pacote(Path(copia), selecionados, procurados, mesa)
    except RecusaRemota:
        raise
    except Exception:
        raise RecusaRemota("A esteira não conseguiu preparar o pacote. O ATLAS precisa conferir a cópia e o cofre.") from None

    def revalidar():
        if chave(raiz) != versao:
            raise RecusaRemota("O destino mudou durante a preparação dos testes. Tente de novo.")
        if ate is not None and not 0 < ate - time.time() <= PRAZO:
            raise RecusaRemota(FALTA_AUTORIZAR)

    try:
        revalidar()
        resposta = (enviar_ssh(config, chaves, pacote) if ssh else
                    enviar_github(config, chaves, pacote, revalidar=revalidar))
    except RecusaRemota:
        raise
    except Exception as erro:
        rodada = getattr(erro, "rodada", None)
        if not ssh and type(rodada) is int and 0 < rodada < 10**20:
            raise RecusaRemota("A prova não passou. Confira a execução %d no GitHub." % rodada) from None
        raise RecusaRemota("Não consegui confirmar os testes no destino. O ATLAS deve conferir a conexão, as chaves "
                           "e a situação da rodada antes de tentar de novo.") from None
    try:
        if chave(raiz) != versao:
            raise RecusaRemota("O destino mudou durante os testes. Tente de novo.")
        fora = _conferir(resposta, identificador, pacote, Path(copia), selecionados, procurados)
    except RecusaRemota:
        raise
    except Exception:
        raise RecusaRemota("Não consegui validar a resposta ou guardar as capturas dos testes.") from None
    return True if mesa is None else fora
