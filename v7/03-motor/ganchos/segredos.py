#!/usr/bin/env python3
"""A procura de segredos do Delta-11 v7: um lugar só para a esteira, o guardador do registro e a caixa do produto (19/12).

Por programa, nunca por uma IA achando: os valores do cofre e do `.env` do produto (um deles escrito num arquivo é um segredo de
verdade, sem adivinhar) e os formatos conhecidos de chave. Quem acha diz o arquivo e a linha, nunca o segredo.
Usos:
- a esteira, antes de gravar cada entrega e antes de todo envio ao GitHub (o primeiro também: o histórico inteiro);
- o guardador do registro, antes de pôr `.delta-11/` no commit e antes de enviar;
- a caixa do produto, que troca na saída dos testes cada valor do cofre e do `.env` por `[segredo]` (Mac e Linux).
Python puro, sem nada de um sistema só: vale no Mac, no Linux e no Windows, no Claude Code e no Codex.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

# A lista dos formatos (com este nome: o `defeitos_do_delta_11.py` a lê pelo texto, sem rodar nada). A ordem importa: o primeiro que
# bate dá o nome (a da OpenRouter antes da da OpenAI, que a cobre).
FORMATOS_DE_SEGREDO = [
    ("chave da Anthropic", r"sk-ant-[A-Za-z0-9_-]{20,}"),
    ("chave da OpenRouter", r"\bsk-or-v1-[A-Za-z0-9]{32,}"),
    ("chave da OpenAI", r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,}"),
    ("token do GitHub", r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})"),
    ("token do GitLab", r"\bglpat-[A-Za-z0-9_-]{20,}"),
    ("chave da AWS", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("chave do Google", r"\bAIza[0-9A-Za-z_-]{35}\b"),
    ("segredo de login do Google", r"\bGOCSPX-[A-Za-z0-9_-]{20,}"),
    ("chave do Stripe", r"\b[sr]k_live_[0-9A-Za-z]{20,}"),
    ("segredo de aviso do Stripe", r"\bwhsec_[A-Za-z0-9]{24,}"),
    ("chave secreta do Supabase", r"\bsb_secret_[A-Za-z0-9_-]{20,}"),
    ("token do Hugging Face", r"\bhf_[A-Za-z0-9]{30,}\b"),
    ("token do npm", r"\bnpm_[A-Za-z0-9]{36,}\b"),
    ("token da DigitalOcean", r"\bdo[por]_v1_[a-f0-9]{64}\b"),
    ("chave da Groq", r"\bgsk_[A-Za-z0-9]{40,}"),
    ("chave da xAI", r"\bxai-[A-Za-z0-9]{40,}"),
    ("chave da Perplexity", r"\bpplx-[A-Za-z0-9]{40,}"),
    ("token da Netlify", r"\bnfp_[A-Za-z0-9]{36,}"),
    ("token da Vercel", r"\bvc[pikar]_[A-Za-z0-9]{24,}"),  # vcp, vci, vca, vcr, vck (a Vercel, 09/02/2026)
    ("token da Shopify", r"\bshp(?:at|ca|pa|ss)_[a-fA-F0-9]{32}\b"),
    ("chave da Twilio", r"\bSK[0-9a-f]{32}\b"),
    ("token de robô do Telegram", r"\b\d{8,10}:AA[A-Za-z0-9_-]{33}\b"),
    ("endereço de aviso do Discord", r"https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9_-]{50,}"),
    ("token de robô do Discord", r"\b[MNO][A-Za-z0-9_-]{23,25}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,38}\b"),
    ("token do Slack", r"\bxox[abposr]-[0-9A-Za-z-]{10,}"),
    ("chave privada", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("chave da Resend", r"\bre_[A-Za-z0-9]{8,}_[A-Za-z0-9_]{12,}"),
    ("chave da SendGrid", r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"),
    ("chave do Mercado Pago", r"\b(?:APP_USR|TEST)-\d{8,}-\d{6}-[0-9a-f]{32}-\d{6,}"),
    ("chave do Asaas", r"\$aact_[A-Za-z0-9_=+/-]{20,}"),
    # 08/12: uma chave de um serviço fora desta lista, escrita direto no código, passou por tudo e só o Inspetor viu. Um valor escrito
    # numa variável com nome de segredo (`RESEND_API_KEY = "re_..."`) também barra; ler do ambiente (`process.env.X`) não é valor escrito.
    ("valor escrito numa variável de segredo", r"\b[A-Za-z0-9_]*(?i:api_?key|secret|token|password|senha|chave)[A-Za-z0-9_]*[\"']?\s*[:=]\s*[\"']"
                                              r"(?=[^\"']*\d)(?=[^\"']*[A-Z])(?=[^\"']*[a-z])[A-Za-z0-9_\-./+=]{20,}[\"']"),  # com dígito, maiúscula e minúscula: cara de chave
    ("senha dentro de um endereço", r"\b[a-z][a-z0-9+.-]*://[^/\s:@'\"]+:[^/\s@'\"]{3,}@(?!localhost\b|127\.0\.0\.1\b|0\.0\.0\.0\b|example\.)[^\s/'\"]+"),
]
# Um JWT (três partes em base64) cujo conteúdo diz `service_role`: a chave do Supabase que passa por cima das regras do banco. A chave
# `anon` também é JWT e pode ir ao navegador (com as regras do banco ligadas): por isso se lê o conteúdo, não só o formato.
JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.(eyJ[A-Za-z0-9_-]{10,})\.[A-Za-z0-9_-]{10,}")
TAMANHO_MAX = 2000000  # bytes: arquivo maior não é lido (não é código)
VALOR_MIN = 8  # caracteres: valor menor do cofre ou do `.env` não é segredo (`true`, `3000`)
COMPILADOS = [(tipo, re.compile(formato)) for tipo, formato in FORMATOS_DE_SEGREDO]


def cofre(raiz: Path | str) -> dict[str, str]:
    """Os segredos do cofre (`.delta-11/cofre/`): um arquivo por nome (o valor inteiro, também de várias linhas, como uma chave PEM), ou
    linhas NOME=valor. 08/12: um segredo de várias linhas num arquivo com o nome dele era lido linha a linha, como NOME=valor, e se perdia."""
    valores: dict[str, str] = {}
    pasta = Path(raiz) / ".delta-11" / "cofre"
    for caminho in sorted(pasta.iterdir()) if pasta.is_dir() else []:
        nome = caminho.name
        if nome.startswith(".") or not caminho.is_file():
            continue
        bruto = caminho.read_text(encoding="utf-8", errors="replace")
        linhas = [l.strip() for l in bruto.splitlines() if l.strip() and not l.strip().startswith("#")]
        de_nomes = [l for l in linhas if re.match(r"[A-Za-z_][A-Za-z0-9_]*\s*=", l)]
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nome) and len(linhas) == 1 and "=" not in linhas[0]:
            valores[nome] = linhas[0]
        elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nome) and linhas and not de_nomes:
            valores[nome] = bruto.strip()  # várias linhas, nenhuma NOME=valor: o valor é o arquivo inteiro
        else:
            for l in linhas:
                if "=" in l:
                    chave, valor = l.split("=", 1)
                    valores[chave.strip()] = valor.strip().strip('"').strip("'")
    return valores


def arquivos_de_ambiente(raiz: Path | str) -> list[Path]:
    """O `.env` e todo `.env.*` da raiz do produto (`.env.local`, `.env.production`...), menos o `.env.example`, que só tem os nomes."""
    pasta = Path(raiz)
    try:
        nomes = sorted(os.listdir(pasta))
    except OSError:
        return []
    return [pasta / n for n in nomes if (n == ".env" or n.startswith(".env.")) and n.lower() != ".env.example" and (pasta / n).is_file()]


def valores_do_produto(raiz: Path | str) -> set[str]:
    """Os valores do cofre e dos arquivos de ambiente, com 8 caracteres ou mais."""
    valores = {v for v in cofre(raiz).values() if len(v) >= VALOR_MIN}
    for caminho in arquivos_de_ambiente(raiz):
        try:
            texto = caminho.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for linha in texto.splitlines():
            if "=" in linha and not linha.lstrip().startswith("#"):
                valor = linha.split("=", 1)[1].strip().strip('"').strip("'")
                if len(valor) >= VALOR_MIN:
                    valores.add(valor)
    return valores


def pedacos(valores) -> set[str]:
    """Um valor de várias linhas (uma chave PEM) se procura por linha: cada pedaço dele é segredo (as marcas BEGIN e END, não)."""
    return {p.strip() for v in valores for p in str(v).splitlines() if len(p.strip()) >= 16 and not p.strip().startswith("-----")} | {
        str(v) for v in valores if v and "\n" not in str(v)}


def jwt_de_servico(linha: str) -> bool:
    for achado in JWT.finditer(linha):
        meio = achado.group(1)
        try:
            conteudo = base64.urlsafe_b64decode(meio + "=" * (-len(meio) % 4)).decode("utf-8", "replace")
        except (ValueError, TypeError):
            continue
        if re.search(r'"role"\s*:\s*"service_role"', conteudo):
            return True
    return False


def achar(texto: str, valores=(), procurados: set[str] | None = None) -> list[tuple[int, str]]:
    """[(linha, o tipo)] dos segredos no texto: os valores do produto e os formatos conhecidos. Nunca devolve o segredo."""
    procurados = pedacos(valores) if procurados is None else procurados
    achados = []
    for n, linha in enumerate(texto.splitlines(), 1):
        if any(v in linha for v in procurados):
            achados.append((n, "um segredo do cofre ou do .env"))
            continue
        for tipo, formato in COMPILADOS:
            if formato.search(linha):
                achados.append((n, tipo))
                break
        else:
            if "eyJ" in linha and jwt_de_servico(linha):
                achados.append((n, "chave de serviço do Supabase (service_role)"))
    return achados


def mascarar(dados: bytes, valores) -> bytes:
    """Troca cada valor do cofre e do `.env` por `[segredo]` (o mais longo antes, para um valor dentro de outro não sobrar pela metade)."""
    for valor in sorted(pedacos(valores), key=len, reverse=True):
        dados = dados.replace(valor.encode("utf-8"), b"[segredo]")
    return dados


def impressao(dados: bytes | None) -> str:
    """A impressão do conteúdo exato de um arquivo (a mesma da esteira): o aval vale só para ela."""
    return "apagado" if dados is None else hashlib.sha256(dados).hexdigest()[:12]


def avais_de_todos_os_quadros(raiz: Path | str) -> set[str]:
    """As impressões liberadas com `Aval: <arquivo> <impressão>`, em qualquer quadro (camada ou pedido, aberto ou fechado: a impressão prende
    o aval ao conteúdo exato). Vale o do SHIELD e o do Revisor (que dá o aval de um teste do próprio SHIELD): quem pode dar qual aval a
    esteira já conferiu na entrega; aqui é a segunda rede, para o que entrou no histórico por outro caminho."""
    quadro = Path(raiz) / ".delta-11" / "quadro"
    quem = ["shield", "revisor"]
    liberadas = set()
    for nome in quem:
        for linha_do_agente in sorted(quadro.glob(f"*/linhas/{nome}-*.md")) if quadro.is_dir() else []:
            if not re.fullmatch(re.escape(nome) + r"-\d+\.md", linha_do_agente.name):
                continue
            for linha in linha_do_agente.read_text(encoding="utf-8", errors="replace").splitlines():
                achado = re.match(r"^\W*aval\s*:(.*)$", linha.strip(), re.IGNORECASE)
                if achado:
                    partes = re.sub(r"\([^)]*\)", " ", achado.group(1).replace("`", "")).split()
                    if len(partes) >= 2:
                        liberadas.add(partes[1].rstrip(".,;:"))
    return liberadas


def _git(raiz, *args: str, entrada: bytes | None = None, env=None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(raiz), input=entrada, capture_output=True, env=env, timeout=600)


def no_envio(raiz: Path | str, ate: str, valores=(), liberadas=frozenset(), contra: str = "--remotes=origin", env=None) -> list[tuple[str, int, str, str]]:
    """O que iria ao remoto e ele ainda não tem (no primeiro envio, o histórico inteiro): [(arquivo, linha, tipo, impressão)] de cada
    arquivo com segredo, um achado por arquivo. Só texto, até 2 MB. O que tem aval (pela impressão) passa. Sem o git, levanta OSError."""
    lista = _git(raiz, "rev-list", "--objects", ate, "--not", contra, env=env)
    if lista.returncode != 0:
        raise OSError("não consegui listar o que vai ao remoto: " + lista.stderr.decode("utf-8", "replace").strip())
    caminhos: dict[str, str] = {}
    for linha in lista.stdout.decode("utf-8", "replace").splitlines():
        partes = linha.split(" ", 1)
        if len(partes) == 2 and partes[1]:
            caminhos.setdefault(partes[0], partes[1])
    if not caminhos:
        return []
    tipos = _git(raiz, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)", entrada="\n".join(caminhos).encode() + b"\n", env=env)
    blobs = []
    for linha in tipos.stdout.decode("utf-8", "replace").splitlines():
        partes = linha.split()
        if len(partes) == 3 and partes[1] == "blob" and int(partes[2]) <= TAMANHO_MAX:
            blobs.append(partes[0])
    if not blobs:
        return []
    conteudos = _git(raiz, "cat-file", "--batch", entrada="\n".join(blobs).encode() + b"\n", env=env).stdout
    procurados = pedacos(valores)
    achados = []
    posicao = 0
    while posicao < len(conteudos):
        fim_do_cabecalho = conteudos.index(b"\n", posicao)
        cabecalho = conteudos[posicao:fim_do_cabecalho].decode("utf-8", "replace").split()
        tamanho = int(cabecalho[2])
        dados = conteudos[fim_do_cabecalho + 1:fim_do_cabecalho + 1 + tamanho]
        posicao = fim_do_cabecalho + 1 + tamanho + 1
        if b"\0" in dados[:8000]:
            continue  # um arquivo que não é texto (uma imagem)
        marca = impressao(dados)
        if marca in liberadas:
            continue
        for linha, tipo in achar(dados.decode("utf-8", "replace"), procurados=procurados)[:1]:
            achados.append((caminhos[cabecalho[0]], linha, tipo, marca))
    return sorted(achados)


def frase_do_envio(achados: list[tuple[str, int, str, str]]) -> str:
    """A recusa do envio, igual na esteira e no guardador: o arquivo, a linha, o tipo e a impressão; nunca o segredo."""
    partes = ["%s, linha %d, tem %s (impressão %s)" % a for a in achados[:3]]
    mais = " e mais %d" % (len(achados) - 3) if len(achados) > 3 else ""
    return ("nada foi enviado ao GitHub: o que iria tem segredo: %s%s. Se já está num commit, a chave tem de ser trocada no serviço (a velha "
            "conta como vazada); o ATLAS conta ao dono. Depois da troca, o SHIELD libera com `Aval: <arquivo> <impressão>` na linha dele, e o "
            "próximo envio sobe" % ("; ".join(partes), mais))


if __name__ == "__main__":  # para conferir à mão: `python3 -I -B segredos.py <raiz> <ramo>` diz o que iria ao remoto com segredo
    import sys
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):  # no Windows, um acento quebraria quem lê
            fluxo.reconfigure(encoding="utf-8")
    raiz = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    print(json.dumps(no_envio(raiz, sys.argv[2] if len(sys.argv) > 2 else "HEAD", valores_do_produto(raiz), avais_de_todos_os_quadros(raiz)),
                     ensure_ascii=False))
