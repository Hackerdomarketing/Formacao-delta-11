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
import stat
import subprocess
import sys
import unicodedata
from collections import namedtuple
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
    ("chave da Twilio", r"\bSK[0-9a-fA-F]{32}\b"),
    ("token de robô do Telegram", r"\b\d{8,10}:AA[A-Za-z0-9_-]{33}\b"),
    ("endereço de aviso do Discord", r"https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9_-]{50,}"),
    ("token de robô do Discord", r"\b[MNO][A-Za-z0-9_-]{23,25}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,38}\b"),
    ("token do Slack", r"\bxox[abposr]-[0-9A-Za-z-]{10,}"),
    ("endereço de aviso do Slack", r"https://hooks\.slack\.com/services/[A-Z0-9]+/[A-Z0-9]+/[A-Za-z0-9]{16,}"),
    ("chave privada", r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----"),
    ("chave da Resend", r"\bre_[A-Za-z0-9]{8,}_[A-Za-z0-9_]{12,}"),
    ("chave da SendGrid", r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"),
    ("chave do Mercado Pago", r"\b(?:APP_USR|TEST)-\d{8,}-\d{6}-[0-9a-f]{32}-\d{6,}"),
    ("chave do Asaas", r"\$aact_[A-Za-z0-9_=+/-]{20,}"),
    # 24/12: os formatos que faltavam (conferidos contra a lista das técnicas de segurança): cada um tem caso no testar-esteira.py.
    ("conta de serviço do Google", r"[\"']private_key_id[\"']\s*:\s*[\"'][0-9a-f]{40}[\"']"),
    ("chave do Azure Storage", r"DefaultEndpointsProtocol=https?;AccountName=[^;\s]+;AccountKey=[A-Za-z0-9+/=]{60,}"),
    ("chave da Brevo", r"\bxkeysib-[a-f0-9]{64}-[A-Za-z0-9]{16}\b"),
    ("chave da Mailgun", r"\bkey-[0-9a-f]{32}\b"),
    ("chave do Mailchimp", r"\b[0-9a-f]{32}-us\d{1,2}\b"),
    # 25/12: os repetidores têm limite: sem ele, o tempo cresce com o quadrado do tamanho (um pacote minificado parecia travar).
    # 27/12: os que faltavam no desenho do .env (a Cloudflare, a chave de teste do Stripe, a secreta da AWS).
    ("token da Cloudflare", r"\bcf(?:k|ut|at|oat)_[A-Za-z0-9_-]{30,}"),
    ("chave de teste do Stripe", r"\b[sr]k_test_[0-9A-Za-z]{20,}"),
    ("chave secreta da AWS", r"(?i:aws_?secret_?access_?key)[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+])"),
    # 28/12: só formato de fornecedor, que é certeza. A suspeita (um valor com cara de chave, uma senha num endereço) só avisa.
    ("token do PyPI", r"\bpypi-AgE[A-Za-z0-9_-]{50,}"),
    ("token de organização do Sentry", r"\bsntrys_eyJ[A-Za-z0-9+/]{20,}={0,2}_[A-Za-z0-9+/=]{43,}"),
    ("chave secreta do age", r"AGE-SECRET-KEY-1[QPZRY9X8GF2TVDW0S3JN54KHCE6MUA7L]{58}"),
    ("token do GitLab", r"\bgloas-[0-9a-f]{64}\b"),
    ("token do GitLab", r"\bgl(?:dt|rt)-[A-Za-z0-9_-]{20,}"),
    ("token do Terraform", r"\b[a-z0-9]{14}\.atlasv1\.[A-Za-z0-9_=-]{60,}"),
    ("chave secreta do Mapbox", r"(?<![A-Za-z0-9])sk\.eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}"),
    ("chave pessoal do PostHog", r"\bphx_[A-Za-z0-9]{40,}"),
    ("chave da OneSignal", r"\bos_v2_app_[a-z2-7]{100,}"),
    ("chave privada VAPID", r"(?i:vapid[A-Za-z0-9_]*private[A-Za-z0-9_]*|private[A-Za-z0-9_]*vapid[A-Za-z0-9_]*)[\"']?\s*[:=]\s*[\"']?"
                            r"[A-Za-z0-9_-]{43}(?![A-Za-z0-9_-])"),
]
# Um JWT (três partes em base64) cujo conteúdo diz `service_role`: a chave do Supabase que passa por cima das regras do banco. A chave
# `anon` também é JWT e pode ir ao navegador (com as regras do banco ligadas): por isso se lê o conteúdo, não só o formato.
JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.(eyJ[A-Za-z0-9_-]{10,})\.[A-Za-z0-9_-]{10,}")
TAMANHO_MAX = 2000000  # bytes: na entrega e no envio, arquivo maior não é lido (não é código); o que vai ao ar se lê inteiro
VALOR_MIN = 8  # caracteres: valor menor do cofre ou do `.env` não é segredo (`true`, `3000`)
# O Vite, o Next e os parecidos põem de propósito no que vai ao ar o valor das variáveis com estes começos de nome.
PREFIXOS_PUBLICOS = ("NEXT_PUBLIC_", "VITE_", "PUBLIC_", "EXPO_PUBLIC_", "REACT_APP_", "NUXT_PUBLIC_", "GATSBY_", "VUE_APP_")
PALAVRAS_DE_SEGREDO = ("SECRET", "PASSWORD", "PASSWD", "SENHA", "PRIVATE", "SERVICE_ROLE")
COMPILADOS = [(tipo, re.compile(formato)) for tipo, formato in FORMATOS_DE_SEGREDO]


# ---------------------------------------------------------------------------------------------------------------------------------------
# "Que arquivo é este?": uma resposta só, para todos (25/12). Antes, cada programa comparava o nome do seu jeito, e o disco do Mac e o do
# Windows abrem o mesmo `.env` escrito de outra forma (`.ENV`, `.env.`, `sub\\.env`, o nome curto do Windows, um atalho, um link duro).
SEGREDO, REGISTRADO, LIVRE, NAO_SEI = "SEGREDO", "REGISTRADO", "LIVRE", "NÃO SEI"  # NÃO SEI vale como recusa para quem protege
Decisao = namedtuple("Decisao", "resposta qual motivo")  # `qual`: o que o padrão devolveu (SEGREDO) ou a chave do registrado (REGISTRADO)
# Os sinais que não aparecem na tela e que o git também ignora ao comparar com `.git` (o disco do Mac já os ignorou nos nomes).
INVISIVEIS = dict.fromkeys([0x200B, *range(0x200C, 0x2010), *range(0x202A, 0x202F), *range(0x206A, 0x2070), 0xFEFF])
# O nome curto que o Windows dá ao que nasce com ponto (`ENV~1`, `ENV~1.LOC`, `GIT~1`). Só o do `.env` tem terminação, de até 3 letras.
NOME_CURTO = re.compile(r"(?:(env)~\d+(?:\.(.{0,3}))?|(git|claude|delta-?)~\d+)")
# Terminações comuns que não são o começo de nenhum `.env.*` usual: sem uma pasta a consultar, `env~1.png` não levanta suspeita.
NAO_E_NOME_CURTO_DE_ENV = frozenset("png jpg gif svg ico mp3 mp4 mov wav pdf htm css js ts ttf otf".split())
DO_NOME_CURTO = {"git": ".git", "claude": ".claude", "delta": ".delta-11", "delta-": ".delta-11"}

# Os nomes das pastas de quadro (`.delta-11/quadro/<nome>/`, 27/12): a lista única que a trava (a pasta nova só nasce com um nome
# daqui) e a esteira (`--testar-quadro` escolhe os testes por ela) usam. As camadas juntas só valem reabertas e já existentes.
QUADROS_DE_NOME_FIXO = ("luz", "producao", "ataque")  # o quadro da Luz, o da produção (INSPETOR e SCOUT) e o da cópia de ataque
FORMAS_DE_QUADRO = ("camada-<N> (1 a 7), a reaberta camada-<N>-r<n>, funcionalidade-<nome>, pedido-<nome> (letras minúsculas, "
                    "números e hífens), a auditoria avulsa auditoria-<n>, " + ", ".join(QUADROS_DE_NOME_FIXO))
QUADRO_DE_CAMADA = re.compile(r"camada-([1-7])(?:-r[1-9][0-9]*)?")
QUADRO_DE_CAMADAS_JUNTAS = re.compile(r"camada-([1-7])-([1-7])-r[1-9][0-9]*")  # a reaberta de um produto antigo: uma até a 4 com outra de cima
QUADRO_DE_FUNCIONALIDADE = re.compile(r"funcionalidade-[a-z0-9]+(?:-[a-z0-9]+)*")
QUADRO_DE_PEDIDO = re.compile(r"pedido-[a-z0-9]+(?:-[a-z0-9]+)*")
QUADRO_DE_AUDITORIA = re.compile(r"auditoria-[1-9][0-9]*")  # a auditoria avulsa, pela habilidade auditoria-de-seguranca (a mesma forma da esteira)


def tipo_do_quadro(nome: str) -> tuple[str, int]:
    """O tipo da pasta de quadro pelo nome, com o número da camada (a menor, nas juntas; 0 fora das camadas): "camada",
    "camadas-juntas", "funcionalidade", "pedido", "auditoria", "fixo" ou "" (nome fora da lista)."""
    if achado := QUADRO_DE_CAMADA.fullmatch(nome):
        return "camada", int(achado[1])
    if achado := QUADRO_DE_CAMADAS_JUNTAS.fullmatch(nome):
        menor, maior = sorted((int(achado[1]), int(achado[2])))
        return ("camadas-juntas", menor) if menor <= 4 < maior else ("", 0)
    if QUADRO_DE_FUNCIONALIDADE.fullmatch(nome):
        return "funcionalidade", 0
    if QUADRO_DE_PEDIDO.fullmatch(nome):
        return "pedido", 0
    if QUADRO_DE_AUDITORIA.fullmatch(nome):
        return "auditoria", 0
    return ("fixo", 0) if nome in QUADROS_DE_NOME_FIXO else ("", 0)


def quadro_que_nasce(nome: str) -> bool:
    """A pasta de quadro nova só nasce com um nome da lista; a que junta camadas nunca nasce (cada camada tem a pasta dela)."""
    return tipo_do_quadro(nome)[0] in ("camada", "funcionalidade", "pedido", "auditoria", "fixo")


def no_windows() -> bool:
    return os.name == "nt"


def dobrar(texto: str) -> str:
    """O texto sem o que os discos do Mac e do Windows não distinguem: a caixa das letras, a forma do acento e os sinais invisíveis."""
    decompor = lambda t: unicodedata.normalize("NFD", t)
    return decompor(decompor(texto.translate(INVISIVEIS)).casefold())


def partes_estritas(partes) -> tuple[str, ...]:
    """Cada parte do caminho na forma em que se compara com um nome protegido. O Windows ainda aceita ponto e espaço no fim, a barra invertida e o
    fluxo alternativo (`arquivo:fluxo`). Vale igual em todo sistema: só serve para recusar a mais, nunca a menos."""
    pedacinhos = (p.split(":", 1)[0] for parte in partes for p in parte.replace("\\", "/").split("/"))
    return tuple(p for p in (dobrar(p).rstrip(". ") for p in pedacinhos) if p)


def e_ambiente(partes: tuple[str, ...]) -> bool:
    """O último nome é o `.env` ou um `.env.*` (o `.env.example` também)."""
    return bool(partes) and (partes[-1] == ".env" or partes[-1].startswith(".env."))


def e_ambiente_com_valor(partes: tuple[str, ...]) -> bool:
    """O mesmo, menos o `.env.example`, que só tem os nomes das variáveis."""
    return e_ambiente(partes) and partes[-1] != ".env.example"


def e_arquivo_de_segredo(partes: tuple[str, ...]) -> bool:
    """O que nunca entra no git, em qualquer pasta: o ambiente com valor, a chave em arquivo e as credenciais de um serviço."""
    return e_ambiente_com_valor(partes) or (bool(partes) and (partes[-1].endswith((".pem", ".key")) or partes[-1] == "credentials.json"))


def e_do_git_ou_do_cofre(partes: tuple[str, ...]) -> bool:
    """Na raiz do produto: o `.git` e o cofre."""
    return partes[:1] == (".git",) or (partes[:1] == (".delta-11",) and partes[1:2] != () and partes[1].startswith("cofre"))


def nome_por_extenso(parte: str) -> str:
    """O nome protegido que `parte` pode abreviar (`env~1.loc` pode ser o `.env.local`: devolve `.env.loc`), ou vazio."""
    curto = NOME_CURTO.fullmatch(parte)
    if not curto or curto[2] in NAO_E_NOME_CURTO_DE_ENV:
        return ""
    return DO_NOME_CURTO[curto[3]] if curto[3] else ".env" + (f".{curto[2]}" if curto[2] else "")


def _na_listagem(pasta: str, nome: str) -> bool:
    """A listagem da pasta traz este nome (sem olhar a caixa)? Ela nunca mostra o nome curto: se traz, é o nome de verdade de um arquivo."""
    try:
        return dobrar(nome) in {dobrar(n) for n in os.listdir(pasta)}
    except OSError:
        return False


def _abaixo_da_raiz(real: str, raiz: str) -> tuple[str, list[str]]:
    """A pasta de onde partem os pedaços do caminho, e eles: da raiz para dentro (a pasta de cima do produto pode ter qualquer nome); fora da raiz,
    o caminho inteiro."""
    partes, aqui = [], real
    while True:
        try:
            if os.path.samefile(aqui, raiz):
                return raiz, partes[::-1]
        except OSError:
            pass
        de_cima, nome = os.path.split(aqui)
        if de_cima == aqui or not nome:
            return aqui, partes[::-1]
        partes.append(nome)
        aqui = de_cima


def _distingue_a_caixa(pasta: str) -> bool | None:
    """O disco desta pasta separa `a` de `A`? Pergunta ao disco, sem escrever nada; None quando não dá para saber."""
    while not os.path.isdir(pasta):
        de_cima = os.path.dirname(pasta)
        if de_cima == pasta:
            return None
        pasta = de_cima
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return None
    for nome in nomes:
        outro = "".join(c.swapcase() if c.isascii() else c for c in nome)
        if outro != nome:
            return outro in nomes or not os.path.lexists(os.path.join(pasta, outro))
    return None


def _ausentes_iguais(um: str, outro: str) -> bool | None:
    """Nenhum dos dois existe: o disco os trataria como o mesmo arquivo? None quando não dá para saber."""
    if um == outro:
        return True
    if no_windows():
        um, outro = ("/".join(p.rstrip(" .") or p for p in t.replace("\\", "/").split("/")) for t in (um, outro))
        if um == outro:
            return True
    if dobrar(um) != dobrar(outro):
        return False
    um_composto, outro_composto = (unicodedata.normalize("NFC", t) for t in (um, outro))
    if um_composto == outro_composto:
        return True if sys.platform == "darwin" else None
    distingue = _distingue_a_caixa(os.path.dirname(um))
    if distingue:
        return False
    return True if distingue is False and um_composto.lower() == outro_composto.lower() else None


def _pelo_nome(partes: list[str], padrao, pasta: str | None, nomes_verdadeiros: bool) -> Decisao | None:
    """O que o texto do nome já decide. `pasta`: de onde as partes partem no disco (None: não há disco a consultar)."""
    estritas = partes_estritas(partes)
    achado = padrao(estritas)
    if achado:
        return Decisao(SEGREDO, achado, "o nome")
    if nomes_verdadeiros or not any(nome_por_extenso(p) for p in estritas):
        return None
    por_extenso = []
    for parte in partes:
        daqui = partes_estritas([parte])
        if not (pasta and _na_listagem(pasta, parte)):
            daqui = tuple(nome_por_extenso(p) or p for p in daqui)
        por_extenso.extend(daqui)
        pasta = os.path.join(pasta, parte) if pasta else None
    achado = padrao(tuple(por_extenso))
    return Decisao(NAO_SEI, achado, "pode ser o nome curto que o Windows dá a um arquivo protegido") if achado else None


def nao_se_deixou_olhar(erro: OSError) -> bool:
    """O erro de quem não teve licença (ou outra falha do disco). O que não existe, ou sumiu no meio, foi olhado: não há segredo ali."""
    return not isinstance(erro, (FileNotFoundError, NotADirectoryError))


def _identidades_dos_segredos(raiz: str, padrao) -> tuple[set[tuple[int, int]], bool]:
    """({(st_dev, st_ino)} dos arquivos embaixo de `raiz` que são segredo pelo nome, se deu para olhar tudo). O que sumiu no meio não conta como não olhado;
    a pasta ou o arquivo sem licença, sim. Percorre a pasta toda: quem pergunta por muitos arquivos passa a lista pronta."""
    achadas, sem_olhar = set(), []

    def anotar(erro: OSError) -> None:
        if nao_se_deixou_olhar(erro):
            sem_olhar.append(erro)

    for pasta, _, nomes in os.walk(raiz, onerror=anotar):
        for nome in nomes:
            caminho = os.path.join(pasta, nome)
            if padrao(partes_estritas([os.path.relpath(caminho, raiz)])):
                try:
                    estado = os.stat(caminho)
                except OSError as erro:
                    anotar(erro)
                    continue
                achadas.add((estado.st_dev, estado.st_ino))
    return achadas, not sem_olhar


def o_que_e(entrada, raiz: Path | str | None = None, *, padrao=e_arquivo_de_segredo, registrados=(), descritor: int | None = None,
            identidades_secretas=None, lista_completa: bool = True, nomes_verdadeiros: bool = False) -> Decisao:
    """Que arquivo é este nome: SEGREDO, REGISTRADO, LIVRE ou NÃO SEI. Quem protege só deixa passar o que não é SEGREDO nem NÃO SEI.
    - `padrao(partes)`: recebe as partes do caminho já na forma estrita, da raiz para dentro, e devolve algo verdadeiro se é segredo para quem pergunta;
    - `raiz`: a pasta de onde o nome parte. Sem ela, decide só pelo texto (o nome vem do git, ou da listagem de uma pasta);
    - `registrados`: caminhos a partir da raiz; a resposta traz a chave como ela está escrita ali;
    - `descritor`: o arquivo já aberto por quem pergunta: tem de ser o mesmo do nome;
    - `identidades_secretas`: {(st_dev, st_ino)} dos segredos que existem, para o link duro com nome inocente. Sem a lista, um arquivo
      com mais de um nome é comparado com o que `padrao` acusa embaixo da raiz, e é NÃO SEI se alguma pasta não se deixou olhar;
    - `lista_completa`: falso quando quem montou `identidades_secretas` não conseguiu olhar alguma pasta: o arquivo com mais de um nome que
      não está na lista é NÃO SEI;
    - `nomes_verdadeiros`: o nome veio de uma listagem (da pasta ou do git), que nunca traz o nome curto do Windows."""
    try:
        texto = os.fsdecode(os.fspath(entrada))
    except (TypeError, ValueError):
        return Decisao(NAO_SEI, None, "não é um caminho")
    if not texto or "\0" in texto:
        return Decisao(NAO_SEI, None, "caminho vazio ou com byte nulo")
    if raiz is None:
        pelo_nome = _pelo_nome([texto], padrao, None, nomes_verdadeiros)
        if pelo_nome:
            return pelo_nome
        if no_windows() and ":" in os.path.splitdrive(texto)[1]:
            return Decisao(NAO_SEI, None, "fluxo alternativo do Windows")
        return Decisao(LIVRE, None, "o nome não é de segredo")
    raiz = os.path.realpath(raiz)
    pedido = texto if os.path.isabs(texto) else os.path.join(raiz, texto)
    dentro = _abaixo_da_raiz(os.path.normpath(texto), raiz)[1] if os.path.isabs(texto) else [p for p in texto.split("/") if p not in ("", ".")]
    achado = padrao(partes_estritas(dentro))
    if achado:
        return Decisao(SEGREDO, achado, "o nome pedido")
    if no_windows() and ":" in os.path.splitdrive(pedido)[1]:
        return Decisao(NAO_SEI, None, "fluxo alternativo do Windows")
    try:
        real = os.path.realpath(pedido)
        estado = os.fstat(descritor) if descritor is not None else os.stat(pedido)
    except (FileNotFoundError, NotADirectoryError):
        estado = None
    except (OSError, ValueError) as erro:
        return Decisao(NAO_SEI, None, f"não deu para olhar ({type(erro).__name__})")
    de_onde, dentro = _abaixo_da_raiz(real, raiz)
    pelo_nome = _pelo_nome(dentro, padrao, de_onde, nomes_verdadeiros)
    if pelo_nome:
        return pelo_nome
    if estado is None:
        if no_windows() and any("~" in p for p in dentro):
            return Decisao(NAO_SEI, None, "pode ser o nome curto de um arquivo que não existe")
        duvida = None
        for chave in registrados:
            caminho = os.path.realpath(os.path.join(raiz, chave))
            igual = False if os.path.lexists(caminho) else _ausentes_iguais(real, caminho)
            if igual:
                return Decisao(REGISTRADO, chave, "não existe, e o nome é o mesmo neste disco")
            duvida = chave if igual is None else duvida
        return Decisao(NAO_SEI, duvida, "não existe, e o disco não diz se os dois nomes são o mesmo") if duvida else Decisao(LIVRE, None, "não existe")
    if estado.st_ino == 0:
        return Decisao(NAO_SEI, None, "o disco não dá identidade aos arquivos")
    tem_outro_nome = estado.st_nlink > 1 and not stat.S_ISDIR(estado.st_mode)  # numa pasta, o número conta as pastas de dentro
    if identidades_secretas is None:
        identidades_secretas, lista_completa = _identidades_dos_segredos(raiz, padrao) if tem_outro_nome else ((), True)
    if (estado.st_dev, estado.st_ino) in identidades_secretas:
        return Decisao(SEGREDO, None, "é o mesmo arquivo de um segredo")
    if not lista_completa and tem_outro_nome:
        return Decisao(NAO_SEI, None, "o arquivo tem mais de um nome, e uma pasta sem licença pode guardar o segredo que ele é")
    if descritor is not None:
        try:
            do_nome = os.path.samestat(estado, os.stat(real))
        except OSError:
            do_nome = False
        if not do_nome:
            return Decisao(NAO_SEI, None, "o arquivo aberto não é o do nome pedido")
    for chave in registrados:
        try:
            if os.path.samestat(estado, os.stat(os.path.join(raiz, chave))):
                return Decisao(REGISTRADO, chave, "é o mesmo arquivo")
        except OSError:
            continue
    return Decisao(LIVRE, None, "existe e não é protegido")


CHAVES_DOS_TESTES_REMOTOS = {
    "ssh": ("DELTA11_SSH_CHAVE", "DELTA11_SSH_HOST"),
    "github": ("DELTA11_GITHUB_TOKEN",),
    "ubicloud": ("DELTA11_GITHUB_TOKEN", "DELTA11_UBICLOUD_TOKEN"),
}
NOMES_DOS_TESTES_REMOTOS = frozenset(nome for chaves in CHAVES_DOS_TESTES_REMOTOS.values() for nome in chaves)


def estado_sem_ligacao(caminho: Path):
    """Só uma pasta ou um arquivo comum com um único nome. No Windows, recusar também a junção de pastas."""
    estado = caminho.lstat()
    if stat.S_ISLNK(estado.st_mode) or getattr(estado, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise OSError("Há uma ligação no caminho de um arquivo protegido.")
    if not stat.S_ISDIR(estado.st_mode) and (not stat.S_ISREG(estado.st_mode) or estado.st_nlink != 1):
        raise OSError("O arquivo protegido não é um arquivo comum de um só nome.")
    return estado


def ler_sem_ligacao(caminho: Path, limite: int | None = None) -> bytes:
    antes = estado_sem_ligacao(caminho)
    if not stat.S_ISREG(antes.st_mode):
        raise OSError("Esperava um arquivo comum.")
    modo = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(caminho, modo), "rb") as aberto:
        agora = os.fstat(aberto.fileno())
        if not os.path.samestat(antes, agora) or not stat.S_ISREG(agora.st_mode) or agora.st_nlink != 1:
            raise OSError("Um arquivo mudou durante a leitura.")
        if limite is not None and agora.st_size > limite:
            raise ValueError("O arquivo excede o tamanho aceito.")
        dados = aberto.read(agora.st_size + 1)
        if len(dados) != agora.st_size:
            raise OSError("Um arquivo mudou durante a leitura.")
        return dados


def cofre(raiz: Path | str) -> dict[str, str]:
    """Os segredos do cofre (`.delta-11/cofre/`): um arquivo por nome (o valor inteiro, também de várias linhas, como uma chave PEM), ou
    linhas NOME=valor. 08/12: um segredo de várias linhas num arquivo com o nome dele era lido linha a linha, como NOME=valor, e se perdia."""
    valores: dict[str, str] = {}
    pasta = Path(raiz) / ".delta-11" / "cofre"
    try:
        for parte in (pasta.parent, pasta):
            if not stat.S_ISDIR(estado_sem_ligacao(parte).st_mode):
                raise OSError("O cofre precisa ser uma pasta.")
    except FileNotFoundError:
        return valores
    for caminho in sorted(pasta.iterdir()):
        nome = caminho.name
        if nome.startswith(".") or stat.S_ISDIR(estado_sem_ligacao(caminho).st_mode):
            continue
        bruto = ler_sem_ligacao(caminho).decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        if nome.upper() in NOMES_DOS_TESTES_REMOTOS:
            # Estes arquivos têm um valor só. Uma linha da chave em base64 pode terminar em '='.
            valores[nome.upper()] = bruto.strip()
            continue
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
    """O `.env` e todo `.env.*` da raiz do produto (`.env.local`, `.env.production`...), escrito em qualquer caixa (o disco do Mac e o do Windows
    abrem o `.ENV` como `.env`), menos o `.env.example`, que só tem os nomes."""
    pasta = Path(raiz)
    try:
        nomes = sorted(os.listdir(pasta))
    except OSError:
        return []
    return [pasta / n for n in nomes if o_que_e(n, padrao=e_ambiente_com_valor, nomes_verdadeiros=True).resposta != LIVRE and (pasta / n).is_file()]


# ---------------------------------------------------------------------------------------------------------------------------------------
# A leitura do `.env` (27/12): um leitor só, como o dotenv lê. Antes, cada linha era partida no `=`, e um comentário na linha, um valor
# de várias linhas entre aspas ou um arquivo em UTF-16 (o `>` do PowerShell antigo) faziam o valor de verdade sumir da busca.
_LINHA_DO_ENV = re.compile(r"[ \t]*(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_.-]*)[ \t]*=[ \t]*")
_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\", "$": "$"}


def _texto_do_env(texto) -> str:
    """O texto do arquivo: UTF-8 (com ou sem BOM) ou UTF-16 com BOM. Outro jeito levanta ValueError (nunca vira "vazio" em silêncio)."""
    if isinstance(texto, (bytes, bytearray)):
        dados = bytes(texto)
        if dados[:2] in (b"\xff\xfe", b"\xfe\xff"):
            texto = dados.decode("utf-16")
        else:
            texto = dados.decode("utf-8")  # UnicodeDecodeError é um ValueError
    return texto.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


def _pares_do_env(texto) -> list[tuple[str, str]]:
    texto = _texto_do_env(texto)
    pares, posicao = [], 0
    while posicao < len(texto):
        fim_da_linha = texto.find("\n", posicao)
        fim_da_linha = len(texto) if fim_da_linha < 0 else fim_da_linha
        achado = _LINHA_DO_ENV.match(texto, posicao, fim_da_linha)
        if not achado or texto[posicao:fim_da_linha].lstrip().startswith("#"):
            posicao = fim_da_linha + 1
            continue
        nome, i = achado.group(1), achado.end()
        aspa = texto[i:i + 1]
        if aspa in ('"', "'", "`"):
            valor, j = [], i + 1
            while j < len(texto) and texto[j] != aspa:
                if aspa == '"' and texto[j] == "\\" and j + 1 < len(texto):
                    valor.append(_ESCAPES.get(texto[j + 1], "\\" + texto[j + 1]))
                    j += 2
                    continue
                valor.append(texto[j])
                j += 1
            if j >= len(texto):  # aspas sem fechar: vale a linha, como o dotenv
                pares.append((nome, texto[i:fim_da_linha].strip()))
                posicao = fim_da_linha + 1
                continue
            pares.append((nome, "".join(valor)))
            fim = texto.find("\n", j)
            posicao = len(texto) if fim < 0 else fim + 1
            continue
        valor = texto[i:fim_da_linha]
        comentario = re.search(r"(?:^|[ \t])#", valor)
        pares.append((nome, (valor[:comentario.start()] if comentario else valor).strip()))
        posicao = fim_da_linha + 1
    return pares


def ler_env(texto) -> dict[str, str]:
    """{nome: valor} de um `.env` (texto ou bytes), como o dotenv lê: `export`, comentário fora das aspas, aspas com escape, valor de
    várias linhas, BOM, CRLF e UTF-16. Chave repetida: vale a última (`avisos_do_env` avisa)."""
    return dict(_pares_do_env(texto))


def avisos_do_env(texto) -> list[str]:
    """Os avisos sobre o `.env`, com o nome e nunca o valor (a chave repetida, por exemplo)."""
    vistos, avisos = set(), []
    for nome, _ in _pares_do_env(texto):
        if nome in vistos:
            avisos.append(f"a variável {nome} aparece mais de uma vez: vale a última")
        vistos.add(nome)
    return avisos


# Os arquivos com valores do ambiente, em qualquer pasta do produto: o `.env*` e o do Cloudflare (`.dev.vars`).
PASTAS_QUE_A_BUSCA_PULA = frozenset({".git", "node_modules", ".delta-11", ".claude", ".venv", "venv", "__pycache__"})


def _e_arquivo_com_valores(nome: str) -> bool:
    estrito = partes_estritas([nome])
    return bool(estrito) and (e_ambiente_com_valor(estrito) or estrito[-1] == ".dev.vars")


def todos_os_arquivos_de_ambiente(raiz: Path | str) -> list[Path]:
    """O `.env`, todo `.env.*` (menos o `.env.example`) e o `.dev.vars`, na raiz e em qualquer subpasta (`apps/web/.env`). Um `.env` que é
    pasta, ou uma pasta que não se deixa olhar, levanta OSError: o que não se leu não vira "sem segredos"."""
    achados, erros = [], []
    for pasta, pastas, nomes in os.walk(str(raiz), onerror=erros.append):
        for nome in pastas:
            if _e_arquivo_com_valores(nome):
                raise OSError(f"{os.path.join(pasta, nome)} é uma pasta com nome de arquivo de ambiente: não dá para saber o que ela guarda")
        pastas[:] = sorted(p for p in pastas if p not in PASTAS_QUE_A_BUSCA_PULA)
        achados.extend(Path(pasta) / n for n in sorted(nomes) if _e_arquivo_com_valores(n))
    erros = [e for e in erros if nao_se_deixou_olhar(e)]
    if erros:
        raise OSError(f"não consegui olhar os arquivos de ambiente: {erros[0]}")
    return achados


def pares_do_produto(raiz: Path | str) -> list[tuple[str, str]]:
    """[(nome, valor)] do cofre e de todos os arquivos de ambiente. Um arquivo que não se lê levanta (OSError ou ValueError)."""
    pares = list(cofre(raiz).items())
    for caminho in todos_os_arquivos_de_ambiente(raiz):
        pares.extend(_pares_do_env(caminho.read_bytes()))
    return pares


def _expandir(valor: str, conhecidos: dict[str, str]) -> str:
    return re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)", lambda a: conhecidos.get(a[1] or a[2], a[0]), valor)


def valores_do_produto(raiz: Path | str, sem_os_publicos: bool = False) -> set[str]:
    """Os valores do cofre e dos arquivos de ambiente (o `${A}` também expandido), com 8 caracteres ou mais. `sem_os_publicos` (o que vai
    ao ar): sai o valor que uma variável pública guarda, a não ser que o nome dela seja de segredo (`VITE_SERVICE_TOKEN`) ou que uma
    variável com palavra de segredo no nome guarde o mesmo. Um arquivo de ambiente que não se lê levanta: nunca "sem segredos" em silêncio."""
    brutos = pares_do_produto(raiz)
    conhecidos = dict(brutos)
    pares = []
    for nome, valor in brutos:
        nome = nome.strip().upper()
        pares.append((nome, valor))
        if "$" in valor:
            pares.append((nome, _expandir(valor, conhecidos)))
    pares = [(nome, valor) for nome, valor in pares if len(valor) >= VALOR_MIN]
    valores = {valor for _, valor in pares}
    if sem_os_publicos:
        publicos = {valor for nome, valor in pares if nome.startswith(PREFIXOS_PUBLICOS) and
                    (not nome_publico_perigoso(nome) or _publico_pelo_formato(valor))}
        valores -= publicos - {valor for nome, valor in pares if not nome.startswith(PREFIXOS_PUBLICOS) and any(p in nome for p in PALAVRAS_DE_SEGREDO)}
    return valores


_DSN_DO_SENTRY = re.compile(r"https://[0-9a-f]{32}@[A-Za-z0-9.-]*\.?sentry\.io/[0-9]+")


def _publico_pelo_formato(valor: str) -> bool:
    """O valor se diz público pelo formato (Mapbox `pk.`, `phc_`, `pk_`, `sb_publishable_`, `AIza`, o DSN do Sentry)."""
    return valor.startswith(("pk_", "pk.", "phc_", "sb_publishable_")) or bool(re.fullmatch(r"AIza[0-9A-Za-z_-]{35}", valor)) or bool(
        _DSN_DO_SENTRY.fullmatch(valor))


def pedacos(valores) -> set[str]:
    """Um valor de várias linhas (uma chave PEM) se procura por linha: cada pedaço dele é segredo (as marcas BEGIN e END, não)."""
    return {p.strip() for v in valores for p in str(v).splitlines() if len(p.strip()) >= 16 and not p.strip().startswith("-----")} | {
        str(v) for v in valores if v and "\n" not in str(v)}


def formas_codificadas(valor: str) -> set[str]:
    """O valor como ele aparece codificado num arquivo ou numa saída: base64 (o comum e o de endereço, nos três alinhamentos, para o valor
    dentro de um `Basic usuario:valor`), hex, o de endereço (`%2F`), o `\\u0041` e o JSON com `\\/`. Só formas de 12 caracteres ou mais."""
    dados = valor.encode("utf-8")
    formas = {binascii_hex(dados), binascii_hex(dados).upper(), urllib_quote(valor, ""), urllib_quote(valor, "/"),
              "".join("\\u%04x" % ord(c) for c in valor), "".join("\\u%04X" % ord(c) for c in valor), valor.replace("/", "\\/")}
    for codificar in (base64.b64encode, base64.urlsafe_b64encode):
        formas.add(codificar(dados).decode().rstrip("="))
        for antes in (1, 2):
            inteiro = codificar(b"\0" * antes + dados).decode().rstrip("=")
            formas.add(inteiro[4:])  # o começo mistura o que vem antes
        for antes in (0, 1, 2):
            inteiro = codificar(b"\0" * antes + dados).decode()
            sem_fim = inteiro[4 if antes else 0:len(inteiro) - 4]  # o fim mistura o que vem depois
            formas.add(sem_fim)
    return {f for f in formas if len(f) >= 12 and f != valor}


def binascii_hex(dados: bytes) -> str:
    return dados.hex()


def urllib_quote(valor: str, seguros: str) -> str:
    import urllib.parse
    return urllib.parse.quote(valor, safe=seguros)


def procurados_de(valores) -> set[str]:
    """Os pedaços e as formas codificadas de cada valor: o que a busca procura."""
    pedaco = pedacos(valores)
    return pedaco | {f for p in pedaco for f in formas_codificadas(p)}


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


# O valor de exemplo das instruções (a chave `...EXAMPLE` da AWS, `xxxx`, `0000`, `your_key`, `changeme`) não é segredo. Olha-se só o
# trecho que bateu com o formato: um comentário "example" na mesma linha não esconde a chave de verdade ao lado.
_PALAVRAS_DE_EXEMPLO = re.compile(r"(?i)example|your_?key|changeme|replace_with")


def _de_exemplo(trecho: str) -> bool:
    if _PALAVRAS_DE_EXEMPLO.search(trecho):
        return True
    fim = re.search(r"[A-Za-z0-9]{8,}$", trecho)
    return bool(fim) and len(set(fim[0].lower())) <= 2


def _formato_da_linha(linha: str) -> str:
    for tipo, formato in COMPILADOS:
        if any(not _de_exemplo(a[0]) for a in formato.finditer(linha)):
            return tipo
    return ""


# A lista de liberação (seção 9 do plano de 28/12): a isca de senha que o dono pediu, registrada pelo valor exato e pelo arquivo. Fica
# fora do cofre (o cofre conta como senha real) e fora do git. Nunca guarda o valor, só a impressão (SHA-256).
ARQUIVO_DE_LIBERACOES = ".delta-11/liberacoes/liberacoes.txt"
_SEPARADORES_DE_TRECHO = re.compile(r"[\s\"'`=,;:()\[\]{}<>]+")


def impressao_do_valor(valor: str) -> str:
    """O SHA-256 em hex do valor em UTF-8: o que a lista de liberação guarda no lugar do valor."""
    return hashlib.sha256(valor.encode("utf-8")).hexdigest()


def _impressoes_do_arquivo(arquivo, liberacoes) -> set[str]:
    if not arquivo or not liberacoes:
        return set()
    return {imp for imp, liberado in liberacoes if liberado == arquivo}


def _apagar_liberados(texto: str, impressoes: set[str]) -> str:
    """Troca por espaços só o trecho cujo valor exato está liberado; o resto da linha continua sendo lido."""
    def apagar_na_linha(linha: str) -> str:
        trechos = [a for a in re.finditer(r"[^\s\"'`=,;:()\[\]{}<>]+", linha) if impressao_do_valor(a[0]) in impressoes]
        trechos += [a for _, f in COMPILADOS for a in f.finditer(linha) if impressao_do_valor(a[0]) in impressoes]
        for a in sorted(trechos, key=lambda a: a.start(), reverse=True):
            linha = linha[:a.start()] + " " * (a.end() - a.start()) + linha[a.end():]
        return linha
    return "\n".join(apagar_na_linha(l) for l in texto.splitlines())


def _caminho_liberavel(raiz: Path, arquivo: str) -> bool:
    if not arquivo or not arquivo.strip() or any(c in arquivo for c in "*?[") or arquivo.endswith(("/", "\\")):
        return False
    caminho = arquivo.replace("\\", "/")
    if caminho.startswith("/") or re.match(r"^[A-Za-z]:", caminho) or ".." in caminho.split("/"):
        return False
    return not (Path(raiz) / caminho).is_dir()


def registrar_liberacao(raiz: Path | str, valor: str, arquivo: str, motivo: str, quem_aprovou: str) -> str:
    """Registra uma isca (o valor exato num arquivo só) com o "sim" de quem aprovou; devolve a impressão. Recusa (ValueError, sem gravar)
    valor do cofre ou do `.env`, quem aprovou vazio e arquivo largo (`*`, `?`, pasta, fora do produto)."""
    import datetime
    raiz = Path(raiz)
    if not valor or not (quem_aprovou or "").strip():
        raise ValueError("a liberação pede o valor e quem aprovou")
    if not _caminho_liberavel(raiz, arquivo):
        raise ValueError("a liberação vale para um arquivo só, dentro do produto (nunca pasta, tipo de arquivo ou `*`)")
    if valor in valores_do_produto(raiz):
        raise ValueError("este valor é um segredo do cofre ou do .env: nunca se libera")
    limpo = lambda t: re.sub(r"[\t\r\n]+", " ", t).strip()
    impressao = impressao_do_valor(valor)
    lista = raiz / ARQUIVO_DE_LIBERACOES
    lista.parent.mkdir(parents=True, exist_ok=True)
    with open(lista, "a", encoding="utf-8", newline="\n") as saida:
        saida.write("\t".join((impressao, limpo(arquivo), limpo(motivo or ""), datetime.date.today().isoformat(), limpo(quem_aprovou))) + "\n")
    ignorar = raiz / ".gitignore"
    atual = ignorar.read_text(encoding="utf-8") if ignorar.is_file() else ""
    if ".delta-11/liberacoes/" not in atual.splitlines():
        ignorar.write_text(atual + ("" if not atual or atual.endswith("\n") else "\n") + ".delta-11/liberacoes/\n", encoding="utf-8")
    return impressao


def ler_liberacoes(raiz: Path | str) -> frozenset:
    """frozenset de (impressão, arquivo). Linha torta (impressão que não é SHA-256, `*`, pasta, sem quem aprovou) não libera nada."""
    lista = Path(raiz) / ARQUIVO_DE_LIBERACOES
    try:
        texto = lista.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return frozenset()
    pares = set()
    for linha in texto.splitlines():
        partes = linha.split("\t")
        if len(partes) < 5 or not partes[4].strip():
            continue
        impressao, arquivo = partes[0].strip(), partes[1].strip()
        if re.fullmatch(r"[0-9a-f]{64}", impressao) and _caminho_liberavel(Path(raiz), arquivo):
            pares.add((impressao, arquivo))
    return frozenset(pares)


def _com_liberacoes(achar_sem_lista):
    """A lista de liberação vale só para o arquivo dela; a regra dos valores do cofre e do `.env` vem antes e não se libera."""
    import functools

    @functools.wraps(achar_sem_lista)
    def achar(texto: str, valores=(), procurados: set[str] | None = None, *, arquivo=None, liberacoes=frozenset()):
        impressoes = _impressoes_do_arquivo(arquivo, liberacoes)
        if not impressoes:
            return achar_sem_lista(texto, valores, procurados)
        procurados = procurados_de(valores) if procurados is None else procurados
        pelo_valor = {n for n, linha in enumerate(texto.splitlines(), 1) if any(v in linha for v in procurados)}
        resto = {n: tipo for n, tipo in achar_sem_lista(_apagar_liberados(texto, impressoes), (), set())}
        linhas = sorted(pelo_valor | set(resto))
        return [(n, "um segredo do cofre ou do .env" if n in pelo_valor else resto[n]) for n in linhas]
    return achar


@_com_liberacoes
def achar(texto: str, valores=(), procurados: set[str] | None = None) -> list[tuple[int, str]]:
    """[(linha, o tipo)] dos segredos de certeza no texto: os valores do produto (também codificados) e os formatos de fornecedor. Nunca
    devolve o segredo. A suspeita (um nome de segredo recebendo um valor, uma senha num endereço) só avisa: `possiveis_segredos`."""
    procurados = procurados_de(valores) if procurados is None else procurados
    achados = []
    for n, linha in enumerate(texto.splitlines(), 1):
        if any(v in linha for v in procurados):
            achados.append((n, "um segredo do cofre ou do .env"))
            continue
        if tipo := _formato_da_linha(linha):
            achados.append((n, tipo))
        elif "eyJ" in linha and jwt_de_servico(linha):
            achados.append((n, "chave de serviço do Supabase (service_role)"))
    return achados


# ---------------------------------------------------------------------------------------------------------------------------------------
# A suspeita só avisa (28/12): pergunta ao dono se quer mudar, tirar ou manter, e nunca impede. Quem avisa diz o arquivo,
# a linha e o tipo, nunca o valor.
AVISO_GENERICO = "valor escrito numa variável de segredo"
AVISO_DE_ENDERECO = "senha dentro de um endereço"
AVISO_DO_GOOGLE = "chave do Google que pede restrição"
AVISO_DO_ALGOLIA = "chave do Algolia que pede conferência"
_CHAVE_DO_GOOGLE = re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")
_HEX_32 = re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{32}(?![0-9a-fA-F])")
_ENDERECO_COM_SENHA = re.compile(r"\b[a-z][a-z0-9+.-]{0,31}://([^/\s:@'\"]+):([^/\s@'\"]{3,})@([^\s/'\"?#]+)")
SENHAS_DE_ENFEITE = frozenset("password pass passwd pwd senha secret segredo changeme mypassword minhasenha suasenha xxx xxxx xxxxxx *** ****".split())
DOMINIOS_DE_EXEMPLO = ("example.com", "example.org", "example.net")
FINAIS_DE_EXEMPLO = (".example", ".test", ".invalid")

# O nome tem de terminar na palavra de segredo (`token_url` e `monkeyKeyboard` não terminam); o valor não pode ser uma referência
# (`${X}`, `process.env.X`, uma chamada, `a?.b`) nem vazio, e tem de ter dígito ou símbolo.
VALOR_ATRIBUIDO = re.compile(r"(?i)(?<![A-Za-z0-9])([A-Za-z0-9_.-]{0,48}?(?:api_?key|access_?key|secret(?:_?key)?|token|password|passwd|pwd|senha|chave))"
                             r"[\"']?[ \t]*[:=][ \t]*([\"']?)([^\s\"'`,;(){}\[\]<>$\\]{12,200})\2(?![A-Za-z0-9_\-./+=!#%&*@^~])")
_REFERENCIA = re.compile(r"[A-Za-z_$][\w$]*(?:(?:\?\.|!\.|\.|::|->)[A-Za-z_$][\w$]*)+")
_PEDACOS_DE_TESTE = frozenset("test teste testing exemplo example dummy fake mock sample placeholder changeme demo".split())
_COMECOS_PUBLICOS = ("pk_", "pk.", "phc_", "sb_publishable_")
# O `<fornecedor>_live_` sem formato conhecido (Paddle, Pagar.me) é chave de produção em qualquer nome de variável (`PADDLE_KEY`).
_CHAVE_DE_PRODUCAO = re.compile(r"(?<![A-Za-z0-9])[a-z]{2,8}_live_[A-Za-z0-9_]{20,}")


def _valor_suspeito(achado: re.Match, linha: str) -> bool:
    nome, aspas, valor = achado.group(1), achado.group(2), achado.group(3)
    depois = linha[achado.end():]
    if valor.lower().startswith(("http://", "https://", "env.", "process.", "os.", "import.")):
        return False
    if valor.startswith(_COMECOS_PUBLICOS) or "mixpanel" in nome.lower():
        return False
    if JWT.fullmatch(valor) and not jwt_de_servico(valor):
        return False
    if not aspas:
        if _REFERENCIA.fullmatch(valor) or valor.endswith("?.") or depois[:1] in ("(", "[", "<"):
            return False
        if valor.endswith("!") and depois[:1] in (";", ")", ",", "."):
            return False
    if re.fullmatch(r"[a-z]+(?:[-_][a-z]+)+", valor):  # palavras com hífen (`coloque-aqui`): o lugar do valor, não um valor
        return False
    if re.fullmatch(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", valor) and _PEDACOS_DE_TESTE & set(re.split(r"[-_]", valor)):
        return False
    if re.search(r"[0-9]", valor) or re.search(r"[^A-Za-z0-9]", valor):
        return not re.fullmatch(r"[A-Za-z_]+", valor)
    maiusculas, minusculas = sum(c.isupper() for c in valor), sum(c.islower() for c in valor)
    return len(valor) >= 20 and maiusculas * 4 >= len(valor) and minusculas * 4 >= len(valor)


def _senha_de_endereco_suspeita(achado: re.Match) -> bool:
    senha, hospedeiro = achado.group(2), achado.group(3)
    if senha.startswith(("${", "{", "<", "%(", "$", "[")) or senha.lower() in SENHAS_DE_ENFEITE:
        return False
    hospedeiro = hospedeiro.rsplit(":", 1)[0].lower().rstrip(".") if ":" in hospedeiro else hospedeiro.lower().rstrip(".")
    if any(hospedeiro == d or hospedeiro.endswith("." + d) for d in DOMINIOS_DE_EXEMPLO) or hospedeiro.endswith(FINAIS_DE_EXEMPLO):
        return False
    return True


def _aviso_da_linha(linha: str) -> str:
    if _CHAVE_DO_GOOGLE.search(linha):
        return AVISO_DO_GOOGLE
    if "algolia" in linha.lower() and _HEX_32.search(linha):
        return AVISO_DO_ALGOLIA
    if "://" in linha and any(_senha_de_endereco_suspeita(a) for a in _ENDERECO_COM_SENHA.finditer(linha)):
        return AVISO_DE_ENDERECO
    if any(_valor_suspeito(a, linha) for a in VALOR_ATRIBUIDO.finditer(linha)):
        return AVISO_GENERICO
    if any(not c[0].startswith(_COMECOS_PUBLICOS) for c in _CHAVE_DE_PRODUCAO.finditer(linha)):
        return AVISO_GENERICO
    return ""


def possiveis_segredos(texto: str, *, arquivo=None, liberacoes=frozenset()) -> list[tuple[int, str]]:
    """[(linha, o tipo)] do que parece segredo sem ser certeza: só avisa, nunca recusa. No máximo um aviso por linha; nunca o valor."""
    impressoes = _impressoes_do_arquivo(arquivo, liberacoes)
    if impressoes:
        texto = _apagar_liberados(texto, impressoes)
    avisos = []
    for n, linha in enumerate(texto.splitlines(), 1):
        if len(linha) < 100000 and (tipo := _aviso_da_linha(linha)):
            avisos.append((n, tipo))
    return avisos


def achar_com_a_regra_fina(texto: str, procurados: set[str] | None = None) -> list[tuple[int, str]]:
    """O de certeza mais o nome de segredo recebendo um valor: para um comando (os testes remotos) e o registro do Delta-11, onde não há
    dono do produto a quem perguntar e o valor escrito ali nunca é código do produto."""
    achados = dict(achar(texto, procurados=procurados))
    for n, linha in enumerate(texto.splitlines(), 1):
        if n not in achados and len(linha) < 100000 and any(_valor_suspeito(a, linha) for a in VALOR_ATRIBUIDO.finditer(linha)):
            achados[n] = AVISO_GENERICO
    return sorted(achados.items())


AVISOS_SEM_RESPOSTA = ".delta-11/avisos-sem-resposta.md"
_LINHA_DE_AVISO = re.compile(r"^-\s+(.+?), linha (\d+): (.+)$")
_AVAL_DO_AVISO = re.compile(r"^\W*Aval\s*:\s*`?(.+?)`?, linha (\d+)\b", re.IGNORECASE)


def avisos_sem_resposta(raiz: Path | str) -> list[tuple[str, int, str]]:
    """[(arquivo, linha, tipo)] dos avisos dos quadros que o dono ainda não respondeu: a resposta é a linha `Aval: <arquivo>, linha <n>`
    no mesmo `avisos.md` (manter de propósito); tirar ou mudar o trecho some com o aviso na entrega seguinte."""
    quadro = Path(raiz) / ".delta-11" / "quadro"
    arquivos = sorted(quadro.glob("*/avisos.md")) + [quadro / "avisos.md"] if quadro.is_dir() else []
    pendentes = set()
    for caminho in arquivos:
        try:
            linhas = caminho.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        avisos, respondidos = {}, set()
        for linha in linhas:
            if achado := _AVAL_DO_AVISO.match(linha.strip()):
                respondidos.add((achado.group(1).strip(), int(achado.group(2))))
            elif achado := _LINHA_DE_AVISO.match(linha.strip()):
                avisos[(achado.group(1).strip(), int(achado.group(2)))] = achado.group(3).strip()
        pendentes.update((a, n, tipo) for (a, n), tipo in avisos.items() if (a, n) not in respondidos)
    unicos = {}
    for a, n, tipo in sorted(pendentes):
        unicos.setdefault((a, n), tipo)
    return [(a, n, tipo) for (a, n), tipo in sorted(unicos.items())]


def gravar_avisos_sem_resposta(raiz: Path | str, avisos) -> None:
    """A lista que o ATLAS lê para perguntar ao dono se tira, muda ou mantém cada trecho. Sem aviso, a lista sai."""
    caminho = Path(raiz) / AVISOS_SEM_RESPOSTA
    if not avisos:
        caminho.unlink(missing_ok=True)
        return
    caminho.parent.mkdir(parents=True, exist_ok=True)
    corpo = ["# Avisos sem resposta", "",
             "O ATLAS pergunta ao dono, um por um, se quer tirar, mudar ou manter o trecho. Manter: `Aval: <arquivo>, linha <n> — o motivo`"
             " no avisos.md do quadro. Nenhum aviso trava a entrega.", ""]
    corpo += ["- %s, linha %d: %s" % (a, n, tipo) for a, n, tipo in avisos]
    caminho.write_text("\n".join(corpo) + "\n", encoding="utf-8")


_CODIGO_DE_COR = re.compile(rb"\x1b\[[0-9;?]*[A-Za-z]")


def mascarar(dados: bytes, valores) -> bytes:
    """Troca cada valor do cofre e do `.env` por `[segredo]`: o valor, as formas codificadas, o UTF-16 e cada linha de um valor de várias
    linhas (até a curta). O mais longo antes, para um valor dentro de outro não sobrar pela metade. Um código de cor no meio do valor sai."""
    trocas = set()
    for valor in valores:
        valor = str(valor)
        if not valor:
            continue
        trocas.add(valor)
        trocas.update(l.strip() for l in valor.splitlines() if len(l.strip()) >= 4 and not l.strip().startswith("-----"))
    for pedaco in list(trocas):
        if len(pedaco) >= VALOR_MIN:
            trocas.update(formas_codificadas(pedaco))
    alvos = set()
    for troca in trocas:
        alvos.add(troca.encode("utf-8"))
        if len(troca) >= VALOR_MIN:
            alvos.add(troca.encode("utf-16-le"))
    alvos = sorted((a for a in alvos if a), key=len, reverse=True)
    if b"\x1b[" in dados:
        sem_cor = _CODIGO_DE_COR.sub(b"", dados)
        if any(a in sem_cor for a in alvos):
            dados = sem_cor
    for alvo in alvos:
        dados = dados.replace(alvo, b"[segredo]")
    return dados


class Mascara:
    """A máscara de uma saída que chega aos pedaços: segura o fim de cada pedaço (o tamanho do maior segredo) até chegar o resto, para um
    valor partido entre dois pedaços sair mascarado. `passar(pedaco)` devolve o que já pode sair; `fim()`, o resto."""

    def __init__(self, valores):
        self.valores = [str(v) for v in valores if v]
        maior = 0
        for v in self.valores:
            maior = max([maior, len(v.encode("utf-8")) * 2] + [len(f) for f in formas_codificadas(v)] if len(v) >= VALOR_MIN else [maior, len(v.encode())])
        self.janela = maior + 16 if self.valores else 0
        self.guardado = b""

    def passar(self, pedaco: bytes) -> bytes:
        dados = mascarar(self.guardado + pedaco, self.valores)
        if len(dados) <= self.janela:
            self.guardado = dados
            return b""
        corte = len(dados) - self.janela
        self.guardado = dados[corte:]
        return dados[:corte]

    def fim(self) -> bytes:
        dados, self.guardado = mascarar(self.guardado, self.valores), b""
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


def _jeito_utf16(dados: bytes) -> str:
    """"utf-16" (com BOM), "utf-16-le" ou "utf-16-be" (sem BOM, pelo zero alternado do texto comum), ou "" (não parece UTF-16)."""
    if dados[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return "utf-16"
    amostra = dados[:8000]
    pares = len(amostra) // 2
    if pares < 2:
        return ""
    zeros_impares = amostra[1:pares * 2:2].count(0)
    zeros_pares = amostra[0:pares * 2:2].count(0)
    if zeros_impares >= pares * 0.6 and zeros_pares <= pares * 0.1:
        return "utf-16-le"
    if zeros_pares >= pares * 0.6 and zeros_impares <= pares * 0.1:
        return "utf-16-be"
    return ""


def _texto_de(dados: bytes) -> str:
    """O texto de um arquivo para a busca: UTF-16 (com ou sem BOM), ou UTF-8 (o que não for, trocado)."""
    jeito = _jeito_utf16(dados)
    return dados.decode(jeito, "replace") if jeito else dados.decode("utf-8", "replace")


def _texto_ou_nada(dados) -> str | None:
    """O texto exato do arquivo (UTF-8 ou UTF-16, com ou sem BOM), ou None quando ele não se lê: quem protege trata o ilegível como recusa."""
    if isinstance(dados, str):
        return dados
    jeito = _jeito_utf16(dados)
    try:
        return dados.decode(jeito) if jeito else dados.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _no_binario(dados: bytes, procurados) -> bool:
    """Um arquivo que não é texto (um banco sqlite, um .wasm): procura só os valores, crus e em UTF-16 (o formato daria alarme falso no lixo)."""
    return any(p.encode("utf-8") in dados or p.encode("utf-16-le") in dados for p in procurados if len(p) >= VALOR_MIN)


def _achar_nos_dados(dados: bytes, procurados, arquivo=None, liberacoes=frozenset()) -> list[tuple[int, str]]:
    if b"\0" in dados[:8000] and not _jeito_utf16(dados):
        return [(0, "um segredo do cofre ou do .env")] if _no_binario(dados, procurados) else []
    return achar(_texto_de(dados), procurados=procurados, arquivo=arquivo, liberacoes=liberacoes)


def _remotos(raiz, env) -> set[str]:
    feito = _git(raiz, "remote", env=env)
    return set(feito.stdout.decode("utf-8", "replace").split()) if feito.returncode == 0 else set()


def _contra_de_verdade(raiz, contra: str, env) -> list[str]:
    """O que o remoto já tem, só de um remoto que existe: uma referência `refs/remotes/origin/...` sem o remoto configurado é falsa (o
    agente pode criá-la com `update-ref`) e não esconde commit nenhum."""
    remotos = _remotos(raiz, env)
    if contra == "--remotes":
        return [f"--remotes={r}" for r in sorted(remotos)]
    achado = re.fullmatch(r"--remotes=([^/*?\[]+)(.*)", contra)
    if achado:
        return [contra] if achado[1] in remotos else []
    return [contra]


# 28/12: os arquivos de credencial pelo nome, no envio ao GitHub. Não entram em `e_arquivo_de_segredo`: ela é a trava do caminho do agente.
_NUNCA_NO_GIT_PELO_NOME = frozenset({".netrc", ".git-credentials", ".pypirc", ".envrc", ".dev.vars", "id_rsa", "id_ed25519", "id_ecdsa",
                                     "id_dsa", "id_ed25519_sk", "keystore.properties", ".htpasswd", ".pgpass", ".my.cnf", "local.settings.json",
                                     "terraform.tfvars", ".vault-token", ".s3cfg", "rclone.conf"})
_NUNCA_NO_GIT_PELA_TERMINACAO = (".p8", ".p12", ".pfx", ".jks", ".keystore", ".tfstate", ".tfstate.backup", ".ppk", ".env", ".auto.tfvars",
                                 ".kdbx")
_NUNCA_NO_GIT_PELO_FIM_DO_CAMINHO = ((".aws", "credentials"), (".kube", "config"), (".streamlit", "secrets.toml"), (".docker", "config.json"))
# O `.npmrc` e o `.yarnrc.yml` são configuração comum: só barram com o token escrito (o `${NPM_TOKEN}` lido do ambiente passa).
_TOKEN_NO_NPMRC = re.compile(r"(?m)(?:_authToken|_auth|_password)\s*=\s*(?!\$\{)\S")
_TOKEN_NO_YARNRC = re.compile(r"(?m)npmAuthToken\s*:\s*[\"']?(?!\$\{)[^\s\"']")


def _proibido_no_historico(caminho: str, conteudo=None) -> bool:
    """O arquivo nunca vai ao git? Pelo nome, e pelo conteúdo no `.pem` (só a chave privada; o ilegível também), no `.npmrc` e no
    `.yarnrc.yml` (só com o token escrito). Sem o conteúdo, esses três barram."""
    partes = partes_estritas([caminho])
    if not partes:
        return False
    ultimo = partes[-1]
    if ultimo.endswith(".pem"):
        texto = None if conteudo is None else _texto_ou_nada(conteudo)
        return texto is None or "PRIVATE KEY" in texto
    if ultimo in (".npmrc", ".yarnrc.yml"):
        texto = None if conteudo is None else _texto_ou_nada(conteudo)
        return texto is None or bool((_TOKEN_NO_NPMRC if ultimo == ".npmrc" else _TOKEN_NO_YARNRC).search(texto))
    if e_arquivo_de_segredo(partes) or set(partes) & PASTAS_DE_ESTADO_DA_HOSPEDAGEM or partes[:2] == (".delta-11", "liberacoes"):
        return True
    return (ultimo in _NUNCA_NO_GIT_PELO_NOME or ultimo.endswith(_NUNCA_NO_GIT_PELA_TERMINACAO)
            or any(partes[-2:] == fim for fim in _NUNCA_NO_GIT_PELO_FIM_DO_CAMINHO))


_DECIDIDOS_PELO_CONTEUDO = (".pem", ".npmrc", ".yarnrc.yml")


def _decidido_pelo_conteudo(caminho: str) -> bool:
    partes = partes_estritas([caminho])
    return bool(partes) and partes[-1].endswith(_DECIDIDOS_PELO_CONTEUDO)


def no_envio(raiz: Path | str, ate: str, valores=(), liberadas=frozenset(), contra: str = "--remotes=origin", env=None) -> list[tuple[str, int, str, str]]:
    """O que iria ao remoto e ele ainda não tem (no primeiro envio, o histórico inteiro): [(arquivo, linha, tipo, impressão)] de cada
    arquivo com segredo (o mesmo conteúdo em dois caminhos sai nos dois), de qualquer tamanho, também binário (pelos valores). Também o
    arquivo de segredo pelo nome (`.env`, a pasta da hospedagem), o segredo no nome do arquivo e na mensagem do commit. O que tem aval
    (pela impressão) passa. Sem o git, ou numa cópia rasa (o histórico não está todo aqui), levanta OSError."""
    raso = _git(raiz, "rev-parse", "--is-shallow-repository", env=env)
    if raso.returncode != 0:
        raise OSError("não consegui olhar o repositório: " + raso.stderr.decode("utf-8", "replace").strip())
    if raso.stdout.strip() == b"true":
        raise OSError("a cópia é rasa: o histórico que iria ao remoto não está todo aqui para ser conferido")
    excluir = _contra_de_verdade(raiz, contra, env)
    liberacoes = ler_liberacoes(raiz)
    faixa = [ate] + (["--not", *excluir] if excluir else [])
    lista = _git(raiz, "-c", "core.quotepath=false", "rev-list", "--objects", *faixa, env=env)
    if lista.returncode != 0:
        raise OSError("não consegui listar o que vai ao remoto: " + lista.stderr.decode("utf-8", "replace").strip())
    procurados = procurados_de(valores)
    achados = []
    caminhos: dict[str, list[str]] = {}
    for linha in lista.stdout.decode("utf-8", "replace").splitlines():
        partes = linha.split(" ", 1)
        if len(partes) == 2 and partes[1]:
            caminhos.setdefault(partes[0], [])
            if partes[1] not in caminhos[partes[0]]:
                caminhos[partes[0]].append(partes[1])
    if caminhos:  # o rev-list dá um caminho só por conteúdo: o mesmo conteúdo em outro caminho sai pela árvore de cada commit
        commits = _git(raiz, "rev-list", *faixa, env=env).stdout.decode("utf-8", "replace").split()
        for commit in commits:
            arvore = _git(raiz, "-c", "core.quotepath=false", "ls-tree", "-r", "-z", commit, env=env).stdout.decode("utf-8", "replace")
            for item in arvore.split("\0"):
                cabeca, _, nome = item.partition("\t")
                partes = cabeca.split()
                if len(partes) == 3 and partes[2] in caminhos and nome not in caminhos[partes[2]]:
                    caminhos[partes[2]].append(nome)
    mensagens = _git(raiz, "log", "--format=%H%x00%B%x01", *faixa, env=env)
    if mensagens.returncode != 0:
        raise OSError("não consegui ler as mensagens dos commits: " + mensagens.stderr.decode("utf-8", "replace").strip())
    for bloco in mensagens.stdout.decode("utf-8", "replace").split("\x01"):
        if "\0" in bloco:
            sha, texto = bloco.strip("\n").split("\0", 1)
            for linha, tipo in achar(texto, procurados=procurados)[:1]:
                achados.append((f"mensagem do commit {sha[:12]}", linha, tipo, impressao(texto.encode())))
    if not caminhos:
        return sorted(achados)
    tipos = _git(raiz, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)", entrada="\n".join(caminhos).encode() + b"\n", env=env)
    blobs = []
    for linha in tipos.stdout.decode("utf-8", "replace").splitlines():
        partes = linha.split()
        if len(partes) == 3 and partes[1] == "blob":
            blobs.append(partes[0])
    for objeto, nomes in caminhos.items():
        for nome in nomes:
            pelo_nome = not _decidido_pelo_conteudo(nome) and _proibido_no_historico(nome)
            no_nome = achar(nome, procurados=procurados)
            if pelo_nome or no_nome:
                marca = "nome:" + impressao(nome.encode())
                if marca not in liberadas:
                    achados.append((nome, 0, "arquivo que nunca vai ao git" if pelo_nome else "segredo no nome do arquivo: " + no_nome[0][1], marca))
    if not blobs:
        return sorted(set(achados))
    conteudos = _git(raiz, "cat-file", "--batch", entrada="\n".join(blobs).encode() + b"\n", env=env).stdout
    posicao = 0
    while posicao < len(conteudos):
        fim_do_cabecalho = conteudos.index(b"\n", posicao)
        cabecalho = conteudos[posicao:fim_do_cabecalho].decode("utf-8", "replace").split()
        tamanho = int(cabecalho[2])
        dados = conteudos[fim_do_cabecalho + 1:fim_do_cabecalho + 1 + tamanho]
        posicao = fim_do_cabecalho + 1 + tamanho + 1
        for nome in caminhos[cabecalho[0]]:
            if _decidido_pelo_conteudo(nome) and _proibido_no_historico(nome, dados) and "nome:" + impressao(nome.encode()) not in liberadas:
                achados.append((nome, 0, "arquivo que nunca vai ao git", "nome:" + impressao(nome.encode())))
        marca = impressao(dados)
        if marca in liberadas:
            continue
        for nome in caminhos[cabecalho[0]]:
            for linha, tipo in _achar_nos_dados(dados, procurados, nome, liberacoes)[:1]:
                achados.append((nome, linha, tipo, marca))
    return sorted(set(achados))


def nos_arquivos(raiz: Path | str, arquivos: list[Path], valores=(), liberadas=frozenset()) -> list[tuple[str, int, str, str]]:
    """Os segredos em arquivos da pasta, como os que vão ao ar: [(arquivo, linha, tipo, impressão)], um achado por arquivo, nunca o
    segredo. De qualquer tamanho, em UTF-8 ou UTF-16; o que não é texto (tem byte nulo) se procura só pelos valores. O que tem aval (pela
    impressão) passa, como no envio. Um arquivo que não se lê levanta OSError."""
    procurados = procurados_de(valores)
    liberacoes = ler_liberacoes(raiz)
    achados = []
    for caminho in map(Path, arquivos):
        dados = caminho.read_bytes()
        if impressao(dados) in liberadas:
            continue
        relativo = caminho.relative_to(raiz).as_posix()
        for linha, tipo in _achar_nos_dados(dados, procurados, relativo, liberacoes)[:1]:
            achados.append((relativo, linha, tipo, impressao(dados)))
    return sorted(achados)


# ---------------------------------------------------------------------------------------------------------------------------------------
# Os nomes de credencial (27/12): a palavra inteira do nome, nunca um pedaço (`KEYBOARD_LAYOUT`, `AUTHOR` e `TOKENIZER_PATH` não são).
# `api` e `access` só qualificam (`API_URL` é um endereço; `API_KEY` e `access_token` são credencial pela outra palavra).
PALAVRAS_DE_CREDENCIAL = ("access", "auth", "api", "credential", "creds", "key", "passwd", "password", "pwd", "secret", "token")
_SO_QUALIFICAM = frozenset({"access", "api"})
_PALAVRAS_FORTES = frozenset(PALAVRAS_DE_CREDENCIAL) - _SO_QUALIFICAM | {"apikey", "accesskey", "secretkey", "credentials", "senha", "chave",
                                                                         "private", "privatekey", "tokens", "keys", "secrets", "passphrase"}
# Os nomes de segredo curto (um PIN tem 4 dígitos): o valor é segredo mesmo abaixo de 8 caracteres.
_PALAVRAS_DE_SEGREDO_CURTO = frozenset({"pin", "otp", "cvv", "cvc"})
PASTAS_DE_ESTADO_DA_HOSPEDAGEM = frozenset({".vercel", ".netlify", ".wrangler"})


def palavras_do_nome(nome: str) -> list[str]:
    """As palavras de um nome de variável: `STRIPE_SECRET_KEY`, `stripeSecretKey` e `stripe-secret-key` dão as mesmas."""
    separado = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", nome)
    return [p for p in re.split(r"[^A-Za-z0-9]+", separado.lower()) if p]


def nome_de_credencial(nome: str) -> bool:
    """O nome é de uma credencial (`NPM_TOKEN`, `DB_PASSWORD`, `AWS_ACCESS_KEY_ID`)? Pela palavra inteira."""
    return any(p in _PALAVRAS_FORTES for p in palavras_do_nome(nome))


def nome_publico_perigoso(nome: str) -> bool:
    """Um nome com prefixo público (`VITE_`, `NEXT_PUBLIC_`) e nome de segredo: o valor iria ao navegador. A chave `anon` e a
    `publishable` são públicas de propósito."""
    maiusculo = nome.upper()
    prefixo = next((p for p in PREFIXOS_PUBLICOS if maiusculo.startswith(p)), None)
    if not prefixo:
        return False
    resto = maiusculo[len(prefixo):]
    palavras = set(palavras_do_nome(resto))
    if any(p in resto for p in PALAVRAS_DE_SEGREDO):
        return True
    if palavras & {"anon", "publishable", "public"}:
        return False
    return nome_de_credencial(resto)


# ---------------------------------------------------------------------------------------------------------------------------------------
# O que nunca vai ao ar (27/12): em qualquer pasta da saída do build.
_NUNCA_NO_AR_PELO_NOME = frozenset({".dev.vars", ".envrc", ".npmrc", ".pypirc", ".netrc", ".git-credentials", "credentials.json",
                                    "keystore.properties", "id_rsa", "id_ed25519", "id_ecdsa", "id_ed25519_sk", "id_ecdsa_sk", "id_dsa",
                                    ".htpasswd", ".pgpass", ".my.cnf", "local.settings.json", "terraform.tfvars", ".vault-token", ".s3cfg",
                                    "rclone.conf"})
_NUNCA_NO_AR_PELA_TERMINACAO = (".env", ".key", ".p8", ".p12", ".pfx", ".jks", ".keystore", ".tfstate", ".tfstate.backup", ".dump", ".map",
                                ".sqlite-journal", ".auto.tfvars", ".kdbx", ".ppk")
_NUNCA_NO_AR_PELO_FIM_DO_CAMINHO = ((".streamlit", "secrets.toml"), (".docker", "config.json"), (".aws", "credentials"), (".kube", "config"))
_PASTAS_QUE_NUNCA_VAO_AO_AR = PASTAS_DE_ESTADO_DA_HOSPEDAGEM | {".git", ".delta-11", ".claude"}


def proibido_no_ar(caminho, conteudo: bytes | None = None) -> bool:
    """O arquivo nunca pode ir ao ar? O `.env*` (menos o `.env.example`), a chave em arquivo, as credenciais, o estado da hospedagem, o
    `.git`, o cofre e o mapa do código. O `.pem` só passa com o conteúdo dito e sem chave privada (o certificado público passa)."""
    partes = partes_estritas([os.fsdecode(os.fspath(caminho))])
    if not partes:
        return False
    ultimo = partes[-1]
    if set(partes[:-1]) & _PASTAS_QUE_NUNCA_VAO_AO_AR or ultimo in _PASTAS_QUE_NUNCA_VAO_AO_AR:
        return True
    minusculas = [p.lower() for p in partes]
    if e_ambiente_com_valor(partes) or minusculas[-1] in _NUNCA_NO_AR_PELO_NOME or minusculas[-1].endswith(_NUNCA_NO_AR_PELA_TERMINACAO):
        return True
    if any(tuple(minusculas[-len(fim):]) == fim for fim in _NUNCA_NO_AR_PELO_FIM_DO_CAMINHO):
        return True
    if minusculas[-1].endswith(".pem"):
        texto = None if conteudo is None else _texto_ou_nada(conteudo)
        return texto is None or "PRIVATE KEY" in texto
    return False


# ---------------------------------------------------------------------------------------------------------------------------------------
# O contrato das variáveis é o `.env.example`: os nomes, nunca os valores.
NOMES_QUE_NUNCA_SE_EXIGEM = frozenset({"NODE_ENV", "PORT", "CI", "HOST", "MODE", "DEV", "PROD", "SSR", "BASE_URL", "TZ"})
ENFEITE = re.compile(r"(?i)\s*(?:x{3,}|\*{3,}|\.{3}|changeme|change[-_ ]me|todo|tbd|placeholder|<[^>]*>|\[[^\]]*\]|\{[^}]*\}|"
                     r"your[-_ ].*|sua[-_ ].*|seu[-_ ].*|coloque.*|preencha.*|insira.*|replace[-_ ]?me.*)\s*")


def contrato_do_exemplo(raiz: Path | str) -> list[str]:
    """Os nomes do `.env.example`, na ordem (lista vazia sem ele)."""
    caminho = Path(raiz) / ".env.example"
    return list(ler_env(caminho.read_bytes())) if caminho.is_file() else []


def conferir_o_exemplo(raiz: Path | str) -> list[tuple[str, str]]:
    """[(nome, motivo)] do `.env.example` com valor de segredo (ele vai ao git). Diz o nome, nunca o valor."""
    caminho = Path(raiz) / ".env.example"
    if not caminho.is_file():
        return []
    problemas = []
    for nome, valor in ler_env(caminho.read_bytes()).items():
        if not valor.strip() or ENFEITE.fullmatch(valor):
            continue
        if achar(f"{nome}={valor}") and not achar(f"{nome}=") or achar(valor):
            problemas.append((nome, "o .env.example tem um valor com formato de chave: ele vai ao git, deixe só o nome"))
        elif nome_de_credencial(nome) or any(p in nome.upper() for p in PALAVRAS_DE_SEGREDO):
            problemas.append((nome, "o .env.example tem um valor num nome de segredo: ele vai ao git, deixe só o nome"))
    return problemas


_USO_DE_VARIAVEL = re.compile(r"process\.env\.([A-Za-z_][A-Za-z0-9_]*)|process\.env\[\s*[\"'`]([A-Za-z_][A-Za-z0-9_]*)[\"'`]\s*\]|"
                              r"import\.meta\.env\.([A-Za-z_][A-Za-z0-9_]*)|Deno\.env\.get\(\s*[\"'`]([A-Za-z_][A-Za-z0-9_]*)[\"'`]|"
                              r"(?<![\w.])env\.([A-Z_][A-Z0-9_]*)\b|os\.environ(?:\.get\(|\[)\s*[\"']([A-Za-z_][A-Za-z0-9_]*)[\"']|"
                              r"os\.getenv\(\s*[\"']([A-Za-z_][A-Za-z0-9_]*)[\"']")
_CODIGO = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts", ".vue", ".svelte", ".astro", ".py")
_PASTAS_DE_SAIDA = frozenset({"dist", "build", "out", ".next", ".output", ".svelte-kit", ".astro", "coverage"})


def nomes_usados_no_codigo(raiz: Path | str) -> set[str]:
    usados = set()
    for pasta, pastas, nomes in os.walk(str(raiz)):
        pastas[:] = [p for p in pastas if p not in PASTAS_QUE_A_BUSCA_PULA and p not in _PASTAS_DE_SAIDA]
        for nome in nomes:
            if nome.endswith(_CODIGO):
                try:
                    texto = Path(pasta, nome).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                usados.update(next(g for g in achado.groups() if g) for achado in _USO_DE_VARIAVEL.finditer(texto))
    return usados


def nomes_usados_fora_do_contrato(raiz: Path | str) -> list[str]:
    """Os nomes que o código lê do ambiente e o `.env.example` não tem (os do próprio sistema, como NODE_ENV, nunca)."""
    return sorted(nomes_usados_no_codigo(raiz) - set(contrato_do_exemplo(raiz)) - NOMES_QUE_NUNCA_SE_EXIGEM)


def _opcionais_do_exemplo(raiz: Path | str) -> set[str]:
    caminho = Path(raiz) / ".env.example"
    if not caminho.is_file():
        return set()
    texto = _texto_do_env(caminho.read_bytes())
    return {a[1] for a in re.finditer(r"(?im)^[ \t]*(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_.-]*)[ \t]*=[^\n]*#[^\n]*\b(?:opcional|optional)\b", texto)}


def e_enfeite(valor: str) -> bool:
    return not valor.strip() or bool(ENFEITE.fullmatch(valor))


def faltam_no_cofre(raiz: Path | str) -> list[str]:
    """Os nomes do contrato que o cofre não tem, ou tem vazio, só de espaços ou com um enfeite (`xxx`, `changeme`, `<sua chave>`). O opcional
    (`# opcional` na linha do exemplo) e os do sistema (NODE_ENV, PORT, CI) nunca se exigem."""
    guardados = cofre(raiz)
    opcionais = _opcionais_do_exemplo(raiz)
    return [nome for nome in contrato_do_exemplo(raiz)
            if nome not in NOMES_QUE_NUNCA_SE_EXIGEM and nome not in opcionais and e_enfeite(guardados.get(nome, ""))]


def e_de_teste(nome: str) -> bool:
    return "_DE_TESTE" in nome.upper()


def sem_as_de_teste(valores: dict) -> dict:
    """Os valores sem as variáveis `_DE_TESTE`: a publicação nunca as recebe."""
    return {nome: valor for nome, valor in valores.items() if not e_de_teste(nome)}


_DE_PRODUCAO = re.compile(r"(?i)(?:^|[^a-z0-9])(?:sk|rk|pk)_live_|^live_|_live_")


def problemas_das_de_teste(valores: dict, contrato=None) -> list[tuple[str, str]]:
    """[(nome, motivo)] das `_DE_TESTE`: a do contrato que falta (nunca se cai para a de produção), a igual à de produção e a com prefixo de
    produção. Diz o nome, nunca o valor."""
    problemas = []
    for nome in contrato or ():
        if e_de_teste(nome) and e_enfeite(str(valores.get(nome, ""))):
            problemas.append((nome, "falta a variável de teste: o teste nunca usa a de produção no lugar dela"))
    for nome, valor in valores.items():
        if not e_de_teste(nome) or not valor:
            continue
        de_producao = re.sub(r"(?i)_DE_TESTE", "", nome, count=1)
        if de_producao in valores and valores[de_producao] == valor:
            problemas.append((nome, f"a variável de teste tem o mesmo valor de {de_producao}: o teste mexeria na conta de verdade"))
        elif _DE_PRODUCAO.search(str(valor)):
            problemas.append((nome, "a variável de teste tem uma chave de produção (live)"))
    return problemas


def valores_curtos(raiz: Path | str) -> list[str]:
    """Os nomes de segredo com valor curto demais para a busca pelo valor (um PIN de 4 dígitos): o aviso diz o nome, nunca o valor."""
    curtos = set()
    for nome, valor in pares_do_produto(raiz):
        palavras = set(palavras_do_nome(nome))
        segredo = nome_de_credencial(nome) or palavras & _PALAVRAS_DE_SEGREDO_CURTO or any(p in nome.upper() for p in PALAVRAS_DE_SEGREDO)
        if valor.strip() and len(valor.strip()) < VALOR_MIN and segredo:
            curtos.add(nome)
    return sorted(curtos)


def trecho_seguro(segredo: str) -> str:
    """O que se pode mostrar de um segredo na tela: o começo que diz o tipo (até 8 caracteres) e os 4 últimos."""
    segredo = str(segredo)
    if len(segredo) < 16:
        return "[segredo]"
    return segredo[:min(8, len(segredo) // 4)] + "…" + segredo[-4:]


_CREDENCIAL_NO_COMANDO = re.compile(r"(?i)(?:^|\s)--?(?:token|auth|api-?key|password|passwd|secret|access-token|key)(?:=|\s+)(?!-)\S+|"
                                    r"(?:^|\s)--env(?:=|\s+)[A-Za-z_][A-Za-z0-9_]*=|(?:^|\s)-e\s+[A-Za-z_][A-Za-z0-9_]*=\S")


_USUARIO_E_SENHA = re.compile(r"(?:^|\s)(?:-u|--user)(?:=|\s+)[^\s:-][^\s:]*:\S+")
_SENHA_COLADA = re.compile(r"(?:^|\s)-p(?![0-9]+(?::[0-9]+)*(?:\s|$))[^\s-]\S*")
_SSHPASS_COM_SENHA = re.compile(r"(?:^|[\s;&|])sshpass\s+(?:-\S+\s+)*?-p(?:\s+|(?=\S))(?!-)\S+")
_PAR_NO_COMECO = re.compile(r"\s*([A-Za-z_][A-Za-z0-9_]*)=(\S*)")


def _par_de_segredo_no_comeco(comando: str) -> bool:
    posicao = 0
    while par := _PAR_NO_COMECO.match(comando, posicao):
        nome, valor = par.group(1), par.group(2)
        if valor and (nome_de_credencial(nome) or any(p in nome.upper() for p in PALAVRAS_DE_SEGREDO)):
            return True
        posicao = par.end()
    return False


def comando_com_credencial(comando: str) -> bool:
    """A linha de comando leva uma credencial (`--token X`, `--env K=V`, `curl -u usuario:senha`, `mysql -p<senha>`, `sshpass -p X`,
    `PGPASSWORD=X psql`)? Ela ficaria na lista de processos e no registro."""
    if _CREDENCIAL_NO_COMANDO.search(comando) or _USUARIO_E_SENHA.search(comando) or _SSHPASS_COM_SENHA.search(comando):
        return True
    if _SENHA_COLADA.search(comando) and re.search(r"(?:^|[\s;&|/])(?:mysql|mysqldump|mariadb|mariadb-dump)\b", comando):
        return True
    return any(_par_de_segredo_no_comeco(pedaco) for pedaco in re.split(r"&&|\|\||[;|]", comando))


def _palavras_do_comando(comando: str) -> list[str]:
    import shlex
    try:
        return shlex.split(comando)
    except ValueError:
        return comando.split()


def comando_que_remonta(comando: str) -> bool:
    """O publicar monta o produto de novo (sem `--no-build` na Netlify, sem `--prebuilt` na Vercel)? O comando monta uma vez e
    envia o que foi montado."""
    palavras = [os.path.basename(p) for p in _palavras_do_comando(comando)]
    if "netlify" in palavras and "deploy" in palavras:
        return "--no-build" not in palavras
    if "vercel" in palavras:
        return "--prebuilt" not in palavras and not ({"env", "link", "pull", "login", "logout", "whoami", "ls", "list", "inspect"} & set(palavras))
    return False


# ---------------------------------------------------------------------------------------------------------------------------------------
# A varredura da pasta que vai ao ar (27/12): cada arquivo inteiro, de qualquer tamanho, dentro do `.zip` e do `.gz` também, e o atalho
# que aponta para fora da pasta.
def _dentro_do_pacote(nome: str, dados: bytes, procurados, achados: list, profundidade: int = 0, liberacoes=frozenset(), prefixo="") -> None:
    import gzip
    import io
    import zipfile
    if profundidade > 3:
        return
    if dados[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(dados)) as pacote:
                for membro in pacote.infolist():
                    if membro.is_dir():
                        continue
                    dentro = f"{nome}!{membro.filename}"
                    conteudo = pacote.read(membro)
                    if proibido_no_ar(membro.filename, conteudo):
                        achados.append((dentro, 0, "arquivo que nunca vai ao ar", impressao(conteudo)))
                        continue
                    _dentro_do_pacote(dentro, conteudo, procurados, achados, profundidade + 1, liberacoes, prefixo)
            return
        except (zipfile.BadZipFile, OSError, RuntimeError, ValueError, NotImplementedError):
            achados.append((nome, 0, "pacote que não se deixou abrir", impressao(dados)))
            return
    if dados[:2] == b"\x1f\x8b":
        try:
            _dentro_do_pacote(nome, gzip.decompress(dados), procurados, achados, profundidade + 1, liberacoes, prefixo)
            return
        except (OSError, EOFError, ValueError):
            achados.append((nome, 0, "pacote que não se deixou abrir", impressao(dados)))
            return
    for linha, tipo in _achar_nos_dados(dados, procurados, prefixo + nome, liberacoes)[:1]:
        achados.append((nome, linha, tipo, impressao(dados)))


def varrer_a_pasta(pasta, valores=(), fora=(), liberacoes=frozenset(), prefixo="") -> list[tuple[str, int, str, str]]:
    """[(arquivo, linha, tipo, impressão)] do que não pode ir ao ar na pasta de envio: o arquivo proibido pelo nome, o segredo no conteúdo
    (também dentro do `.zip` e do `.gz`, de qualquer tamanho, o binário pelos valores) e o atalho que sai da pasta. Nunca o segredo.
    Pasta que não existe, vazia ou que não se deixa olhar levanta OSError: zero arquivos olhados nunca é verde. `liberacoes` valem pelo
    caminho no produto: `prefixo` é a pasta de envio dentro dele (`dist/`)."""
    pasta = Path(pasta)
    if not pasta.is_dir():
        raise OSError(f"a pasta de envio não existe: {pasta}")
    real = os.path.realpath(pasta)
    procurados = procurados_de(valores)
    achados, erros, olhados = [], [], 0
    for de_onde, pastas, nomes in os.walk(str(pasta), onerror=erros.append):
        if fora and os.path.samefile(de_onde, str(pasta)):  # `fora`: pastas do topo que não se olham (o produto sem `publicado:`: o `.git`, as dependências)
            pastas[:] = [p for p in pastas if p not in fora]
        for nome in sorted(pastas) + sorted(nomes):
            caminho = os.path.join(de_onde, nome)
            relativo = os.path.relpath(caminho, str(pasta)).replace(os.sep, "/")
            if os.path.islink(caminho):
                alvo = os.path.realpath(caminho)
                if alvo != real and not alvo.startswith(real + os.sep):
                    achados.append((relativo, 0, "atalho que aponta para fora da pasta de envio", "atalho"))
                    continue
                if os.path.isdir(alvo):
                    continue
            if nome in pastas:
                if partes_estritas([nome])[-1:] and partes_estritas([nome])[-1] in _PASTAS_QUE_NUNCA_VAO_AO_AR:
                    achados.append((relativo, 0, "pasta que nunca vai ao ar", "pasta"))
                continue
            olhados += 1
            with open(caminho, "rb") as arquivo:
                dados = arquivo.read()
            if proibido_no_ar(relativo, dados):
                achados.append((relativo, 0, "arquivo que nunca vai ao ar", impressao(dados)))
                continue
            _dentro_do_pacote(relativo, dados, procurados, achados, liberacoes=liberacoes, prefixo=prefixo)
    if erros:
        raise OSError(f"uma pasta da saída não se deixou olhar: {erros[0]}")
    if not olhados and not achados:
        raise OSError(f"a pasta de envio está vazia: {pasta}")
    return sorted(set(achados))


# ---------------------------------------------------------------------------------------------------------------------------------------
# O pedido com credencial que não a leva no redirecionamento (cartão segredos-e-chaves, 27/12): o urllib copia o `Authorization` para
# qualquer endereço do `Location`.
def _cabecalho_de_credencial(nome: str) -> bool:
    baixo = nome.lower()
    return baixo in ("authorization", "cookie", "proxy-authorization") or nome_de_credencial(nome) or "api-key" in baixo


def pedir_sem_vazar(url: str, cabecalhos: dict | None = None, tempo: float = 10) -> tuple[int, bytes]:
    """(situação, corpo) de um GET. Num redirecionamento para outro esquema, servidor ou porta, a credencial (`Authorization`, `Cookie`,
    os cabeçalhos com nome de credencial) não vai junto."""
    import urllib.error
    import urllib.parse
    import urllib.request

    def origem(endereco: str):
        partes = urllib.parse.urlsplit(endereco)
        return partes.scheme, partes.hostname, partes.port or {"http": 80, "https": 443}.get(partes.scheme)

    class SemVazar(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            novo = super().redirect_request(req, fp, code, msg, headers, newurl)
            if novo is not None and origem(newurl) != origem(req.full_url):
                for nome in list(novo.headers) + list(getattr(novo, "unredirected_hdrs", {})):
                    if _cabecalho_de_credencial(nome):
                        novo.headers.pop(nome, None)
                        getattr(novo, "unredirected_hdrs", {}).pop(nome, None)
            return novo

    pedido = urllib.request.Request(url, headers=dict(cabecalhos or {}))
    abridor = urllib.request.build_opener(SemVazar)
    try:
        with abridor.open(pedido, timeout=tempo) as resposta:
            return resposta.status, resposta.read()
    except urllib.error.HTTPError as erro:
        return erro.code, erro.read()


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
