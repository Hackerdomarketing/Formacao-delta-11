"""Executa uma cópia de testes em máquina descartável. Este arquivo viaja sozinho, sem credenciais."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

LIMITE = 32 * 1024 * 1024
ETAPAS = ("instalar", "montar", "conferir-tipos", "testar", "capturas", "fluxo-principal")


def relativo(nome):
    if not isinstance(nome, str) or len(nome) > 1000 or re.search(r"[:\\\x00-\x1f]", nome):
        raise ValueError("Caminho inválido na cópia.")
    partes = nome.split("/")
    if any(p in ("", ".", "..") or p.endswith((" ", ".")) or p.casefold() in (".git", ".delta-11")
           or p.casefold().startswith(".env") for p in partes) or Path(nome).is_absolute():
        raise ValueError("Caminho fora da cópia.")
    if os.name == "nt" and any(os.path.isreserved(p) if hasattr(os.path, "isreserved")
                               else Path(p).is_reserved() for p in partes):
        raise ValueError("Nome reservado.")
    return Path(*partes)


def descompactar(dados, pasta):
    executaveis = set(dados.get("executaveis", []))
    nomes = set()
    for nome, conteudo in dados["arquivos"].items():
        alvo = pasta / relativo(nome)
        if alvo in nomes or alvo.exists():
            raise ValueError("Arquivo repetido.")
        nomes.add(alvo)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        with alvo.open("xb") as saida:
            saida.write(base64.b64decode(conteudo, validate=True))
        if nome in executaveis:
            alvo.chmod(0o700)


def pasta_de_fotos(pasta):
    raiz = pasta / "test-results" / "capturas"
    if any(p.is_symlink() or p.resolve() != p.absolute() for p in (raiz.parent, raiz)):
        raise ValueError("Pasta de capturas inválida.")
    return raiz


def fotos(pasta):
    raiz = pasta_de_fotos(pasta)
    total, arquivos = 0, {}
    if raiz.is_dir():
        for p in raiz.rglob("*"):
            if p.is_symlink() or p.resolve() != p.absolute():
                raise ValueError("Captura com ligação para outro arquivo.")
            if p.is_dir():
                continue
            if not p.is_file() or p.stat().st_nlink != 1:
                raise ValueError("Captura inválida.")
            total += p.stat().st_size
            if total > LIMITE or len(arquivos) >= 5000:
                raise ValueError("Capturas excederam o limite.")
            nome = p.relative_to(raiz).as_posix()
            relativo(nome)
            arquivos[nome] = base64.b64encode(p.read_bytes()).decode("ascii")
    return arquivos


def rodar(comando, pasta, casa, prazo, etapa):
    if not isinstance(comando, str) or not comando.strip() or "\x00" in comando:
        raise ValueError("Comando inválido.")
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "SYSTEMROOT", "COMSPEC", "WINDIR",
                                      "PATHEXT", "LANG", "LC_ALL") if k in os.environ}
    env.update(HOME=str(casa), USERPROFILE=str(casa), TEMP=str(casa), TMP=str(casa), TMPDIR=str(casa),
               CI="true", GIT_TERMINAL_PROMPT="0")
    if etapa == "capturas":
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            env["PORTA_DAS_CAPTURAS"] = str(s.getsockname()[1])
    if etapa == "vermelho":
        env["DELTA11_VERMELHO"] = "vermelho-" + secrets.token_hex(16)
    # O comando pertence ao próprio produto. Roda somente na conta isolada do destino.
    # Não emitir a saída dos comandos em logs nem interpretá-la como comandos do serviço.
    with tempfile.TemporaryFile() as saida:
        espera = prazo - time.monotonic()
        if espera <= 0:
            return False
        if os.name == "nt":
            programa = shutil.which("powershell") or shutil.which("pwsh")
            if not programa:
                raise ValueError("PowerShell ausente no destino.")
            roteiro = ("[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)\n"
                       "$OutputEncoding = [Console]::OutputEncoding\n$ProgressPreference='SilentlyContinue'\n"
                       + comando + "\nif (-not $?) { if ($LASTEXITCODE) { exit $LASTEXITCODE } else { exit 1 } }\n"
                       "if ($LASTEXITCODE) { exit $LASTEXITCODE }")
            codificado = base64.b64encode(roteiro.encode("utf-16-le")).decode("ascii")
            comando = [programa, "-NoProfile", "-NonInteractive", "-OutputFormat", "Text", "-EncodedCommand", codificado]
        r = subprocess.run(comando, cwd=pasta, env=env, shell=os.name != "nt", stdin=subprocess.DEVNULL,
                           stdout=saida, stderr=subprocess.STDOUT, timeout=espera)
        if etapa != "vermelho":
            return r.returncode == 0
        saida.seek(0)
        return r.returncode != 0 and env["DELTA11_VERMELHO"].encode() in saida.read(8 * 1024 * 1024)


def executar(pacote):
    if not isinstance(pacote, bytes) or len(pacote) > 64 * 1024 * 1024:
        raise ValueError("Tamanho inválido.")
    dados = json.loads(pacote)
    comandos = dados["comandos"]
    if not re.fullmatch("[0-9a-f]{32}", dados["id"]) or not comandos.get("testar"):
        raise ValueError("Teste ou identificação ausente.")
    if set(comandos).difference((*ETAPAS, "vermelho", "sonda-solto", "sondas-navegador")):
        raise ValueError("Etapa fora dos testes.")
    if not isinstance(comandos.get("sondas-navegador", []), list):
        raise ValueError("Lista de testes de navegador inválida.")
    resultado = dict(id=dados["id"], sha256=hashlib.sha256(pacote).hexdigest(), ok=False, capturas={})
    with tempfile.TemporaryDirectory(prefix="prova-") as tmp:
        casa = Path(tmp).resolve()
        pasta = casa / "produto"
        pasta.mkdir()
        descompactar(dados, pasta)
        prazo = time.monotonic() + 2700
        guardadas = {}
        for etapa in ETAPAS:
            itens = comandos.get(etapa, [])
            resultado["etapa"] = etapa
            if etapa == "testar" and "sonda-solto" in comandos:
                if rodar(comandos["sonda-solto"], pasta, casa, prazo, "sonda-solto"):
                    resultado["etapa"] = "sonda-solto"
                    return json.dumps(resultado).encode()
            if etapa == "capturas" and itens:
                antigas = pasta_de_fotos(pasta)
                if antigas.exists():
                    antigas.rename(casa / ("descartadas-" + secrets.token_hex(16)))
            for comando in itens if isinstance(itens, list) else [itens]:
                if not rodar(comando, pasta, casa, prazo, etapa):
                    return json.dumps(resultado).encode()
                if etapa == "testar" and comandos.get("vermelho"):
                    resultado["etapa"] = "vermelho"
                    if not rodar(comandos["vermelho"], pasta, casa, prazo, "vermelho"):
                        return json.dumps(resultado).encode()
            if etapa == "testar" and "sondas-navegador" in comandos:
                resultado["navegador-fora"] = [i for i, sonda in enumerate(comandos["sondas-navegador"])
                                              if not rodar(sonda, pasta, casa, prazo, "sondas-navegador")]
            if etapa == "capturas" and itens:
                guardadas = fotos(pasta)
                if not guardadas:
                    return json.dumps(resultado).encode()
        resultado["capturas"] = guardadas
        resultado.pop("etapa", None)
        resultado["ok"] = True
    return json.dumps(resultado).encode()

