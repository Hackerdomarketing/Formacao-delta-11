"""O carimbo do Delta-11 v7: o código assinado que prova ao servidor de qual papel é um pedido.

Um programa de agentes (o Codex, na etapa 1) chama a ferramenta do servidor pelo nome dela, e o vigia dele, antes da
chamada, confere o pedido na trava e o reescreve com um carimbo. O servidor só trabalha com um carimbo válido.

O carimbo é a frase `<papel>:<nonce>:<assinatura>`:
  - o nonce é `<segundos>-<texto aleatório>` e vale uma vez só (o servidor guarda os que viu) e por `VALIDADE_SEGUNDOS`;
  - a assinatura é o HMAC-SHA256, em hexadecimal, do JSON canônico de {papel, ferramenta, argumentos sem o carimbo, nonce}:
    chaves em ordem, sem espaços, em UTF-8. Mudar uma letra do pedido, o papel ou a ferramenta invalida a assinatura.

A chave mora FORA da pasta do produto, em `~/.delta-11/chaves/<id-do-produto>` (o `id` está em `.delta-11/motor/VERSAO`),
com permissão 600: o editor do Codex só grava dentro da pasta e não a alcança, e a caixa do papel esconde `~/.delta-11`.
O servidor a lê uma vez, ao subir. Só biblioteca padrão.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

CAMPO = "carimbo"
VALIDADE_SEGUNDOS = 600
BYTES_DA_CHAVE = 32
MARCA_DA_CASA_DE_MENTIRA = ".pulso-de-mentira"


class CarimboInvalido(Exception):
    """O pedido não traz um carimbo que valha (o texto diz por quê)."""


class ChaveIndisponivel(Exception):
    """A chave do produto não está onde deveria, ou está com a permissão aberta."""


def casa() -> Path:
    """A pasta pessoal onde fica `.delta-11/`. Os pulsos põem uma casa de mentira em DELTA11_PULSO_CASA, e só valem se ela tem a marca
    `.pulso-de-mentira`: nunca se grava na casa de verdade durante um pulso, e a variável sozinha não muda nada."""
    falsa = os.environ.get("DELTA11_PULSO_CASA")
    if falsa and (Path(falsa) / MARCA_DA_CASA_DE_MENTIRA).is_file():
        return Path(falsa)
    return Path.home()


def pasta_das_chaves() -> Path:
    return casa() / ".delta-11" / "chaves"


def armazem_de_bibliotecas() -> Path:
    """O armazém único das bibliotecas (23/12): fica na fábrica (a pasta do Delta-11 na casa do dono), nunca dentro do produto. Nasce
    vazio e enche por demanda: cada produto, e cada cópia dele, pede a biblioteca ao pnpm, que a baixa uma vez para cá e só a liga na
    pasta de quem pediu. Apagada daqui, o pnpm a baixa de novo no pedido seguinte. Este é o único lugar que diz onde ele fica.
    No Mac e no Linux, dentro da pasta do Delta-11 (a caixa do produto reabre só ele). No Windows, numa pasta irmã: lá o comando roda
    como outra conta do Windows, e a pasta do Delta-11 inteira é fechada para ela; um furo ali dentro obrigaria a mexer nessa tranca."""
    if os.name == "nt":
        return casa() / ".delta-11-armazem-de-bibliotecas"
    return casa() / ".delta-11" / "armazem-de-bibliotecas"


VARIAVEL_DO_ARMAZEM = "PNPM_CONFIG_STORE_DIR"  # o nome que o pnpm lê para saber onde guardar as bibliotecas
VARIAVEL_DA_MEMORIA_DO_PNPM = "PNPM_CONFIG_CACHE_DIR"  # o nome que o pnpm lê para saber onde guardar as fichas das bibliotecas


def memoria_do_pnpm(armazem: Path | None = None) -> Path:
    """As fichas das bibliotecas (a lista de versões de cada uma, com a data), que o pnpm consulta em TODA instalação para conferir a
    idade de cada versão: ficam dentro do armazém, o lugar que a caixa do produto deixa gravar nos três sistemas. No lugar padrão do pnpm
    (`~/.cache/pnpm` no Linux) a caixa só grava se a pasta já existia antes; sem a ficha guardada, a instalação seguinte sem internet para
    com `ERR_PNPM_NO_OFFLINE_META` mesmo com a biblioteca inteira no armazém (a prova de 23/12 no Linux do GitHub). Nada nasce antes: o
    pnpm cria a pasta quando guarda a primeira ficha."""
    return (armazem or armazem_de_bibliotecas()) / "memoria-do-pnpm"


def id_do_produto(raiz: Path) -> str:
    """O `id` que o instalador grava em `.delta-11/motor/VERSAO` (vazio se não há)."""
    try:
        valor = json.loads((raiz / ".delta-11" / "motor" / "VERSAO").read_text(encoding="utf-8")).get("id")
    except (OSError, ValueError, AttributeError):
        return ""
    return valor if isinstance(valor, str) and valor.replace("-", "").isalnum() else ""


def caminho_da_chave(id_do_produto: str) -> Path:
    if not id_do_produto or not id_do_produto.replace("-", "").isalnum():
        raise ChaveIndisponivel("o produto não tem `id` em .delta-11/motor/VERSAO")
    return pasta_das_chaves() / id_do_produto


def criar_chave(id_do_produto: str) -> tuple[Path, bool]:
    """Cria a chave do produto, com permissão 600 (a pasta, 700), se ainda não existe. Devolve o caminho e se criou agora.
    Nunca imprime nem devolve a chave."""
    arquivo = caminho_da_chave(id_do_produto)
    if arquivo.is_file():
        return arquivo, False
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(arquivo.parent, 0o700)
    descritor = os.open(arquivo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descritor, "w", encoding="utf-8") as f:
        f.write(secrets.token_hex(BYTES_DA_CHAVE) + "\n")
    os.chmod(arquivo, 0o600)
    return arquivo, True


def ler_chave(id_do_produto: str) -> bytes:
    """A chave do produto. Recusa (ChaveIndisponivel) se não existe, se é curta demais ou se outro usuário consegue lê-la."""
    arquivo = caminho_da_chave(id_do_produto)
    try:
        estado = arquivo.stat()
        texto = arquivo.read_text(encoding="utf-8").strip()
    except OSError:
        raise ChaveIndisponivel(f"a chave do produto não está em {arquivo}")
    if os.name == "posix" and estado.st_mode & 0o077:
        raise ChaveIndisponivel(f"a chave {arquivo} tem permissão aberta (precisa ser 600)")
    try:
        chave = bytes.fromhex(texto)
    except ValueError:
        raise ChaveIndisponivel(f"a chave {arquivo} não está no formato certo")
    if len(chave) < BYTES_DA_CHAVE:
        raise ChaveIndisponivel(f"a chave {arquivo} é curta demais")
    return chave


def canonico(papel: str, ferramenta: str, argumentos: dict, nonce: str) -> bytes:
    """O JSON que se assina: {papel, ferramenta, argumentos sem o carimbo, nonce}, chaves em ordem, sem espaços, UTF-8."""
    sem_o_carimbo = {k: v for k, v in argumentos.items() if k != CAMPO}
    return json.dumps({"papel": papel, "ferramenta": ferramenta, "argumentos": sem_o_carimbo, "nonce": nonce},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def novo_nonce(agora: float | None = None) -> str:
    return f"{int(time.time() if agora is None else agora)}-{secrets.token_hex(12)}"


def carimbar(chave: bytes, papel: str, ferramenta: str, argumentos: dict, nonce: str | None = None) -> str:
    """O carimbo de um pedido: `<papel>:<nonce>:<assinatura>`. A trava (etapa 1) o põe no pedido que ela liberou."""
    nonce = nonce or novo_nonce()
    assinatura = hmac.new(chave, canonico(papel, ferramenta, argumentos, nonce), hashlib.sha256).hexdigest()
    return f"{papel}:{nonce}:{assinatura}"


def conferir_carimbo(chave: bytes, carimbo: object, ferramenta: str, argumentos: dict, usados: set, agora: float | None = None) -> str:
    """O papel que o carimbo confirma, ou CarimboInvalido. Cada nonce vale uma vez só (`usados` guarda os que já valeram)."""
    if not isinstance(carimbo, str) or carimbo.count(":") != 2:
        raise CarimboInvalido("o carimbo não está no formato <papel>:<nonce>:<assinatura>")
    papel, nonce, assinatura = carimbo.split(":")
    if not papel or not nonce or not assinatura:
        raise CarimboInvalido("o carimbo está incompleto")
    esperada = hmac.new(chave, canonico(papel, ferramenta, argumentos, nonce), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(esperada.encode("ascii"), assinatura.encode("utf-8", "replace")):
        raise CarimboInvalido("a assinatura do carimbo não bate com este pedido (outro papel, outra ferramenta ou outros argumentos)")
    segundos = nonce.split("-", 1)[0]
    if not segundos.isdigit():
        raise CarimboInvalido("o nonce do carimbo não traz a hora")
    if abs((time.time() if agora is None else agora) - int(segundos)) > VALIDADE_SEGUNDOS:
        raise CarimboInvalido("o carimbo venceu (vale por 10 minutos)")
    if nonce in usados:
        raise CarimboInvalido("este carimbo já foi usado: cada pedido leva o seu")
    usados.add(nonce)
    if len(usados) > 2000:  # os vencidos nunca mais valem (a hora vencida já é recusada acima): saem da lista
        vencidos = {n for n in usados if not n.split("-", 1)[0].isdigit() or int(n.split("-", 1)[0]) < (time.time() if agora is None else agora) - 2 * VALIDADE_SEGUNDOS}
        usados.difference_update(vencidos)
    return papel
