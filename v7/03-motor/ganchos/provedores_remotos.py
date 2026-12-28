"""Transporte dos testes do produto. As credenciais ficam neste computador."""
from __future__ import annotations

import base64
import hashlib
import http.client
import io
import json
import os
import re
import ssl
import subprocess
import tempfile
import textwrap
import time
import urllib.parse
import zipfile
from pathlib import Path

FLUXO = ".github/workflows/delta11.yml"
MAXIMO = 64 * 1024 * 1024
EXECUTOR = Path(__file__).resolve().with_name("executor_remoto.py")
GITHUB = "https://api.github.com/repos/"
UBICLOUD = "https://api.ubicloud.com/project/"
MAQUINAS = {"github": "ubuntu-24.04", "ubicloud": "ubicloud-standard-2"}


def exigir(condicao, mensagem):
    if not condicao:
        raise ValueError(mensagem)


def requisicao(metodo, url, token, corpo=None, limite=4 * 1024 * 1024):
    alvo = urllib.parse.urlsplit(url)
    host = alvo.hostname or ""
    exigir(alvo.scheme == "https" and alvo.netloc == host and not alvo.fragment,
           "Endereço de serviço inválido.")
    if token:
        exigir(host in ("api.github.com", "api.ubicloud.com"), "Destino da credencial inválido.")
    else:
        exigir(host.endswith((".blob.core.windows.net", ".actions.githubusercontent.com",
                               ".githubusercontent.com")), "Destino do arquivo inválido.")
    cabecalhos = {"User-Agent": "delta11-testes", "Accept": "application/json"}
    if token:
        cabecalhos["Authorization"] = "Bearer " + token
    if host == "api.github.com":
        cabecalhos.update({"X-GitHub-Api-Version": "2026-03-10", "Accept": "application/vnd.github+json"})
    if corpo is not None:
        cabecalhos["Content-Type"] = "application/json"
    conexao = http.client.HTTPSConnection(host, timeout=60, context=ssl.create_default_context())
    try:
        conexao.request(metodo, alvo.path + ("?" + alvo.query if alvo.query else ""), corpo, cabecalhos)
        r = conexao.getresponse()
        dados = r.read(limite + 1)
        exigir(len(dados) <= limite, "Resposta do serviço acima do limite.")
        return r.status, r.getheader("Location"), dados
    except (OSError, http.client.HTTPException, UnicodeError, ValueError):
        raise RuntimeError("O serviço não respondeu como esperado. Confira a conexão e a rodada.") from None
    finally:
        conexao.close()


def api(metodo, url, token, dados=None):
    exigir(isinstance(token, str) and token.strip(), "Falta a chave do serviço no cofre.")
    status, _, corpo = requisicao(metodo, url, token, json.dumps(dados).encode() if dados is not None else None)
    if status not in (200, 201, 204):
        raise RuntimeError("O serviço devolveu HTTP %d. Confira o acesso e a configuração." % status)
    try:
        obj = json.loads(corpo) if corpo else {}
    except (ValueError, UnicodeError):
        raise RuntimeError("Resposta ilegível do serviço.") from None
    exigir(isinstance(obj, dict), "Resposta inesperada do serviço.")
    return obj


def baixar_artefato(url, token, digest):
    status, endereco, bruto = requisicao("GET", url, token, limite=MAXIMO)
    if status == 302 and endereco:
        # Nunca reenviar o cabeçalho de autorização à URL assinada do armazenamento.
        status, _, bruto = requisicao("GET", endereco, None, limite=MAXIMO)
    exigir(status == 200 and digest == "sha256:" + hashlib.sha256(bruto).hexdigest(),
           "Não pude conferir o arquivo da rodada.")
    return bruto


def fluxo():
    # A cópia só ganha acesso ao diretório do teste. Roda sem o usuário e os privilégios do serviço.
    programa = EXECUTOR.read_text(encoding="utf-8")
    return """name: Prova do produto
on:
  workflow_dispatch:
    inputs:
      id:
        required: true
        type: string
      sha256:
        required: true
        type: string
      maquina:
        required: true
        type: choice
        options: [ubuntu-24.04, ubicloud-standard-2]
permissions:
  contents: read
jobs:
  prova:
    if: github.event.repository.private && startsWith(github.ref, 'refs/heads/delta11-')
    runs-on: ${{ inputs.maquina == 'ubicloud-standard-2' && 'ubicloud-standard-2' || 'ubuntu-24.04' }}
    timeout-minutes: 50
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false
          sparse-checkout-cone-mode: false
          sparse-checkout: /pacote.json
      - uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce
        with:
          node-version: "24"
          package-manager-cache: false
      - name: Testar a entrega
        env:
          PROVA_ID: ${{ inputs.id }}
          PROVA_SHA: ${{ inputs.sha256 }}
        shell: bash
        run: |
          set -euo pipefail
          [[ "$PROVA_ID" =~ ^[a-f0-9]{32}$ && "$PROVA_SHA" =~ ^[a-f0-9]{64}$ ]]
          test "$GITHUB_REF_NAME" = "delta11-$PROVA_ID"
          test "$(sha256sum pacote.json | cut -d' ' -f1)" = "$PROVA_SHA"
          test -f pacote.json && test ! -L pacote.json
          usuario="teste-${PROVA_ID:0:12}"
          sudo useradd -m -s /bin/bash "$usuario"
          pasta=$(mktemp -d)
          trap 'sudo userdel -f -r "$usuario" >/dev/null 2>&1 || true' EXIT
          cat > "$pasta/executar.py" <<'FIM_PY'
""" + textwrap.indent(programa.rstrip(), "          ") + """
          import sys
          sys.stdout.buffer.write(executar(sys.stdin.buffer.read()))
          FIM_PY
          sudo install -o root -g root -m 644 "$pasta/executar.py" "/home/$usuario/executar.py"
          node_bin=$(dirname "$(command -v node)")
          usar_pnpm=$(python3 -I -B - <<'FIM_PNPM'
          import json, re
          with open("pacote.json", encoding="utf-8") as entrada:
              comandos = json.load(entrada)["comandos"]
          print("sim" if re.search(r"(?<![a-zA-Z0-9_-])pnpm(?![a-zA-Z0-9_-])", json.dumps(comandos)) else "nao")
          FIM_PNPM
          )
          sudo -H -u "$usuario" /bin/bash -ec '
            cd "$HOME"
            export PATH="$1:$PATH"
            if [ "$2" = sim ]; then
              npm install --global --prefix "$HOME/ferramentas" --ignore-scripts --no-audit --no-fund pnpm@11 </dev/null >&2
              export PATH="$HOME/ferramentas/bin:$PATH"
              pnpm --version </dev/null >&2
            fi
            exec python3 -I -B executar.py
          ' bash "$node_bin" "$usar_pnpm" < pacote.json > "$RUNNER_TEMP/recibo.json"
          python3 -I -B - <<'FIM_VERIFICAR'
          import json, os
          from pathlib import Path
          resposta = json.loads((Path(os.environ["RUNNER_TEMP"]) / "recibo.json").read_bytes())
          if resposta.get("ok") is not True:
              raise SystemExit("A entrega não passou nos testes.")
          FIM_VERIFICAR
      - uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: prova-${{ inputs.id }}
          path: ${{ runner.temp }}/recibo.json
          if-no-files-found: error
          retention-days: 1
"""


def preparar_github(config, segredos, *, cadastrar=True):
    repo = config["alvo"]
    exigir(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][\w.-]{0,99}", repo, re.ASCII),
           "Repositório inválido.")
    base = GITHUB + repo
    token = segredos["DELTA11_GITHUB_TOKEN"]
    dados = api("GET", base, token)
    exigir(dados.get("private") is True and dados.get("visibility") == "private" and
           not dados.get("archived") and not dados.get("fork") and
           dados.get("full_name", "").casefold() == repo.casefold(), "Use um repositório privado dedicado aos testes.")
    dono, nome = repo.lower().split("/")
    if config["destino"] == "ubicloud":
        projeto = config["projeto"]
        exigir(re.fullmatch(r"[a-z0-9-]{1,64}", projeto), "Projeto do Ubicloud inválido.")
        vinculados = api("GET", UBICLOUD + projeto + "/github/" + dono + "/repository",
                         segredos["DELTA11_UBICLOUD_TOKEN"])
        exigir(any(str(v.get("installation_name")).lower() == dono and str(v.get("name")).lower() in (nome, repo.lower())
                   for v in vinculados.get("items", [])), "Autorize o repositório no aplicativo do Ubicloud.")
    workflows = api("GET", base + "/actions/workflows", token)
    if cadastrar and workflows.get("total_count") == 0 and dados.get("size") == 0:
        # O PUT sem sha cria o arquivo em um repositório vazio e recusa substituir um existente.
        api("PUT", base + "/contents/" + FLUXO, token,
            {"message": "Preparar os testes do produto", "content": base64.b64encode(fluxo().encode()).decode()})
        dados = api("GET", base, token)
        for _ in range(8):
            workflows = api("GET", base + "/actions/workflows", token)
            if workflows.get("total_count"):
                break
            time.sleep(2)
    exigir(workflows.get("total_count") == 1 and len(workflows.get("workflows", [])) == 1 and
           workflows["workflows"][0].get("path") == FLUXO and workflows["workflows"][0].get("state") == "active",
           "Use um repositório de testes vazio ou com apenas o fluxo do Delta-11 ativo.")
    principal = dados["default_branch"]
    exigir(re.fullmatch(r"[\w.-]{1,100}", principal, re.ASCII), "Ramo principal inesperado.")
    sha = api("GET", base + "/git/ref/heads/" + principal, token)["object"]["sha"]
    exigir(re.fullmatch("[a-f0-9]{40}", sha), "Versão inválida do fluxo.")
    remoto = api("GET", base + "/contents/" + FLUXO + "?ref=" + sha, token)
    exigir(remoto.get("type") == "file" and remoto.get("encoding") == "base64" and
           base64.b64decode(remoto["content"]) == fluxo().encode(), "O fluxo de testes mudou. Confira a instalação.")
    return sha

def conferir_execucao(run, identificador, repo, ramo, sha):
    exigir(type(identificador) is int and identificador > 0 and type(run.get("id")) is int
           and type(run.get("run_attempt")) is int, "Identificador de execução inválido.")
    exigir(run.get("id") == identificador and run.get("head_branch") == ramo and run.get("head_sha") == sha
           and run.get("repository", {}).get("full_name", "").casefold() == repo.casefold()
           and run.get("path") == FLUXO and run.get("event") == "workflow_dispatch" and run.get("run_attempt") == 1,
           "A resposta do GitHub é de outra prova.")
    if run.get("status") in ("in_progress", "queued", "requested", "waiting", "pending") and not run.get("conclusion"):
        return False
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        erro = ValueError("A prova não passou. Confira a execução %d no GitHub." % identificador)
        erro.rodada = identificador
        raise erro
    return True


def ler_prova(base, token, run_id, prova):
    itens = api("GET", base + "/actions/runs/%d/artifacts" % run_id, token)
    exigir(itens.get("total_count") == 1 and len(itens.get("artifacts", [])) == 1, "Faltou a prova da execução.")
    item = itens["artifacts"][0]
    exigir(item.get("workflow_run", {}).get("id") == run_id and item.get("name") == "prova-" + prova
           and item.get("expired") is False and type(item.get("id")) is int, "Arquivo de outra rodada.")
    url = base + "/actions/artifacts/%d/zip" % item["id"]
    exigir(item.get("archive_download_url", "").casefold() == url.casefold(), "O endereço da prova não confere.")
    conteudo = baixar_artefato(url, token, item["digest"])
    try:
        with zipfile.ZipFile(io.BytesIO(conteudo)) as arq:
            exigir(arq.namelist() == ["recibo.json"] and arq.getinfo("recibo.json").file_size <= MAXIMO,
                   "Formato da prova inválido.")
            return arq.read("recibo.json")
    except (OSError, zipfile.BadZipFile, NotImplementedError):
        raise RuntimeError("Não pude abrir a prova.") from None


def enviar_github(config, segredos, pacote, *, revalidar=None):
    prova = json.loads(pacote)["id"]
    exigir(re.fullmatch("[a-f0-9]{32}", prova), "Identificador de prova inválido.")
    inicial = preparar_github(config, segredos, cadastrar=False)
    token = segredos["DELTA11_GITHUB_TOKEN"]
    base = GITHUB + config["alvo"]
    ramo = "delta11-" + prova
    ref = api("POST", base + "/git/refs", token, {"ref": "refs/heads/" + ramo, "sha": inicial})
    exigir(ref.get("ref") == "refs/heads/" + ramo and ref.get("object", {}).get("sha") == inicial,
           "O ramo de testes não foi confirmado.")
    try:
        if revalidar is not None:
            revalidar()
        commit = api("PUT", base + "/contents/pacote.json", token,
                     {"branch": ramo, "message": "Conferir a entrega", "content": base64.b64encode(pacote).decode()})
        sha = commit["commit"]["sha"]
        exigir(re.fullmatch("[a-f0-9]{40}", sha), "Código da entrega inválido.")
        entradas = {"id": prova, "sha256": hashlib.sha256(pacote).hexdigest(), "maquina": MAQUINAS[config["destino"]]}
        if revalidar is not None:
            revalidar()
        saida = api("POST", base + "/actions/workflows/delta11.yml/dispatches", token, {"ref": ramo, "inputs": entradas})
        rodada = saida.get("workflow_run_id")
        exigir(type(rodada) is int and rodada > 0, "Faltou o número da execução. Não repita sem conferir o GitHub.")
        url = base + "/actions/runs/%d" % rodada
        prazo = time.monotonic() + 3300
        while time.monotonic() < prazo:
            if conferir_execucao(api("GET", url, token), rodada, config["alvo"], ramo, sha):
                return ler_prova(base, token, rodada, prova)
            time.sleep(10)
        try:
            api("POST", url + "/cancel", token)
        except (ValueError, RuntimeError):
            raise RuntimeError("Prazo esgotado. Confira se a execução %d ainda está ativa." % rodada) from None
        raise RuntimeError("Prazo esgotado. Pedi o cancelamento da execução %d." % rodada)
    finally:
        # Somente a referência temporária confirmada acima. O serviço pode reter os objetos.
        api("DELETE", base + "/git/refs/heads/" + ramo, token)


def enviar_ssh(config, segredos, pacote):
    alvo = config["alvo"]
    exigir(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,63}@[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}", alvo),
           "Informe o usuário e o endereço do computador.")
    conhecido = segredos["DELTA11_SSH_HOST"].strip()
    exigir("\n" not in conhecido and "\r" not in conhecido and conhecido.split(" ", 1)[0].lower() == alvo.split("@")[1].lower(),
           "O servidor não é o registrado no cofre.")
    # Comando fixo no destino, inclusive quando o shell de entrada é o do Windows.
    programa = EXECUTOR.read_bytes() + b"\nimport sys\nsys.stdout.buffer.write(executar(base64.b64decode(b'" \
        + base64.b64encode(pacote) + b"')))\n"
    ambiente = {k: os.environ[k] for k in ("PATH", "SystemRoot", "WINDIR", "TEMP", "TMP", "LANG") if k in os.environ}
    with tempfile.TemporaryDirectory(prefix="teste-ssh-") as tmp:
        pasta = Path(tmp)
        for nome, valor in [("chave", segredos["DELTA11_SSH_CHAVE"]), ("host", conhecido)]:
            with os.fdopen(os.open(str(pasta / nome), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),
                           "w", encoding="utf-8", newline="\n") as f:
                f.write(valor.strip() + "\n")
        comando = ["ssh", "-T", "-F", "none", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
                   "-o", "IdentityAgent=none", "-o", "PasswordAuthentication=no", "-o", "ForwardAgent=no",
                   "-o", "ClearAllForwardings=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=15",
                   "-o", "GlobalKnownHostsFile=none", "-o", "UserKnownHostsFile=host", "-i", "chave", alvo, "python3 -I -B -"]
        try:
            r = subprocess.run(comando, input=programa, cwd=tmp, env=ambiente, capture_output=True, timeout=3000)
        except (OSError, subprocess.SubprocessError):
            raise RuntimeError("Não foi possível concluir a sessão SSH. Confira o servidor e o Python.") from None
        exigir(r.returncode == 0 and 0 < len(r.stdout) <= MAXIMO,
               "O computador de testes não confirmou o resultado por SSH.")
        return r.stdout

